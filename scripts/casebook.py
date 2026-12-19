"""Small numeric model for an episode. No executable interpolation or eval."""
import ast
from copy import deepcopy
import hashlib
import json
import math
import operator
from pathlib import Path
import re
import tempfile

OPS = {ast.Add:operator.add, ast.Sub:operator.sub, ast.Mult:operator.mul,
       ast.Div:operator.truediv, ast.FloorDiv:operator.floordiv, ast.Mod:operator.mod,
       ast.Pow:operator.pow}
CMP = {ast.Eq:operator.eq, ast.NotEq:operator.ne, ast.Lt:operator.lt,
       ast.LtE:operator.le, ast.Gt:operator.gt, ast.GtE:operator.ge}
FUN = dict(min=min,max=max,abs=abs,round=round,ceil=math.ceil,floor=math.floor)
FIELD = re.compile(r"{{\s*([^\W\d]\w*)\s*(?::(cn|[+,]?[.,]?\d?[fg%]?))?\s*}}")
DIGITS = "零一二三四五六七八九"

def number(x):
    if type(x) not in (int,float) or abs(x)>10**15 or not math.isfinite(x):
        raise ValueError("只允许绝对值不超过 10¹⁵ 的有限数字")
    return x

def calc(expr, env):
    if not isinstance(expr,str) or len(expr)>512:
        raise ValueError("表达式应为不超过 512 字的字符串")
    def visit(n):
        if isinstance(n,ast.Constant):return number(n.value)
        if isinstance(n,ast.Name) and n.id in env:return number(env[n.id])
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd,ast.Not)):
            v=visit(n.operand)
            return not v if isinstance(n.op,ast.Not) else (-v if isinstance(n.op,ast.USub) else +v)
        if isinstance(n,ast.IfExp):return visit(n.body if visit(n.test) else n.orelse)
        if isinstance(n,ast.BoolOp):return (all if isinstance(n.op,ast.And) else any)(visit(i) for i in n.values)
        if isinstance(n,ast.Compare):
            left=visit(n.left)
            for op,r in zip(n.ops,n.comparators):
                right=visit(r)
                if type(op) not in CMP:raise ValueError("仅支持数值比较")
                if not CMP[type(op)](left,right):return False
                left=right
            return True
        if isinstance(n,ast.BinOp) and type(n.op) in OPS:
            a,b=visit(n.left),visit(n.right)
            if isinstance(n.op,ast.Pow) and abs(b)>12:raise ValueError("指数超出范围")
            return number(OPS[type(n.op)](a,b))
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in FUN and not n.keywords:
            args=[visit(i) for i in n.args]
            if n.func.id=="round" and len(args)>1 and abs(args[1])>10:raise ValueError("保留小数位数过多")
            return number(FUN[n.func.id](*args))
        raise ValueError("名称未定义或表达式不支持")
    try:
        root=ast.parse(expr,mode="eval")
        if sum(1 for _ in ast.walk(root))>120:raise ValueError("表达式过长")
        return visit(root.body)
    except (ArithmeticError,SyntaxError,TypeError,ValueError) as err:
        raise ValueError(f"计算失败「{expr}」 {err}") from err

def cn(num):
    number(num)
    if num<0:return "负"+cn(-num)
    if num>=10**12:raise ValueError("中文读法支持万亿以下")
    if isinstance(num,float) and not num.is_integer():
        whole,frac=f"{num:.10f}".rstrip("0").split(".")
        if not frac:
            if not int(whole):raise ValueError("数值过小，请先换算单位再生成中文读法")
            return cn(int(whole))
        return cn(int(whole))+"点"+"".join(DIGITS[int(ch)] for ch in frac)
    value=int(num)
    def spell(x,top):
        if x<10:return DIGITS[x]
        for size,unit in [(10**8,"亿"),(10000,"万"),(1000,"千"),(100,"百"),(10,"十")]:
            if x>=size:
                a,b=divmod(x,size)
                start="" if size==10 and a==1 and top else spell(a,top)
                return start+unit+(("零" if b<size//10 else "")+spell(b,False) if b else "")
    return spell(value,True)

def expand(obj,env):
    if isinstance(obj,dict):
        if "$if" in obj:
            if set(obj)!={"$if","then","else"}:raise ValueError("$if 需要 then 和 else")
            return expand(obj["then" if calc(obj["$if"],env) else "else"],env)
        return {k:expand(v,env) for k,v in obj.items()}
    if isinstance(obj,list):return [expand(v,env) for v in obj]
    if not isinstance(obj,str) or "{{" not in obj:return obj
    if obj=="{{data}}":return dict(env)
    def token(m):
        k,fmt=m.groups()
        if k not in env:raise ValueError("未知变量 "+k)
        v=env[k]
        if fmt=="cn":return cn(v)
        if fmt:return format(number(v),fmt)
        return v
    m=FIELD.fullmatch(obj)
    if m:return token(m)
    val=FIELD.sub(lambda m:str(token(m)),obj)
    if "{{" in val:raise ValueError("模板未正确展开 "+val)
    return val

def resolve(raw):
    """Preserve arbitrary legacy data; formulas only access numeric inputs."""
    if not isinstance(raw,dict):raise ValueError("episode.json 须为对象")
    if not any(k in raw for k in ("derive","rules","claims","conclusions")):
        serialized=json.dumps(raw,ensure_ascii=False)
        if "{{" not in serialized and '"$if":' not in serialized:
            return deepcopy(raw)
    env=deepcopy(raw.get("data",{}))
    if not isinstance(env,dict):raise ValueError("data 应为对象")
    if not isinstance(raw.get("derive",{}),dict):raise ValueError("derive 应为对象")
    for field,label in (("rules","message"),("claims","message"),("conclusions","text")):
        rows=raw.get(field,[])
        if not isinstance(rows,list) or any(not isinstance(r,dict) or
                not isinstance(r.get("when"),str) or not (isinstance(r.get(label),str)
                or isinstance(r.get(label),dict) and "$if" in r[label])
                for r in rows):
            raise ValueError(f"{field} 应为数组，每项需提供 when 和 {label} 文字")
    for name,expr in raw.get("derive",{}).items():
        if name in env or not name.isidentifier():raise ValueError("变量重复或命名无效 "+name)
        env[name]=calc(expr,env)
    for rule in raw.get("rules",[]):
        if not calc(rule["when"],env):raise ValueError(expand(rule["message"],env))
    spec=expand({k:v for k,v in raw.items() if k not in ("derive","rules","claims","data")},env)
    spec["data"]=env
    alerts=[expand(r["message"],env) for r in raw.get("claims",[]) if not calc(r["when"],env)]
    if alerts:spec["_claims"]=alerts
    return spec

def variant(raw,overrides):
    value=deepcopy(raw)
    seen=set()
    for s in overrides or []:
        name,eq,txt=s.partition("=")
        if not eq or name not in raw.get("data",{}) or name in seen:raise ValueError("未知或重复的输入 "+s)
        seen.add(name)
        number(raw["data"][name])
        try:v=number(json.loads(txt))
        except (ValueError,TypeError):raise ValueError("请输入 name=数字，例如 now=260") from None
        value["data"][name]=v
    return value

def diff(raw,new):
    try:old=resolve(raw)
    except ValueError:old=raw
    spec=resolve(new)
    changes={}
    def walk(a,b,path):
        if isinstance(a,dict) and isinstance(b,dict):
            for k in sorted(a.keys()|b.keys()):walk(a.get(k),b.get(k),path+"."+k if path else k)
        elif isinstance(a,list) and isinstance(b,list):
            for i in range(max(len(a),len(b))):
                walk(a[i] if i<len(a) else None,b[i] if i<len(b) else None,f"{path}[{i+1}]")
        elif a!=b:changes[path]=[a,b]
    walk(old,spec,"")
    notes=list(spec.get("_claims",[]))
    for i,scene in enumerate(spec["scenes"],1):
        for j,line in enumerate(scene["lines"],1):
            ref=f"scenes[{i}].lines[{j}]"
            if isinstance(line,dict) and any(k in changes for k in (ref+".text",ref+".read")):
                if line.get("audio"):notes.append(f"第 {i} 镜第 {j} 句需核对原录音")
                if type(line.get("sync")) in (int,float):notes.append(f"第 {i} 镜第 {j} 句需校准手动落点")
                if line.get("beats"):notes.append(f"第 {i} 镜第 {j} 句需复核动作词和对应画面")
    if changes:
        if "title" not in changes:notes.append("标题未变，请核对原结论是否仍适用")
        if not any(k.startswith("cover") for k in changes):notes.append("请复核封面文案")
        if not any(k.startswith("scenes") for k in changes):notes.append("镜头未联动，请检查手写画面、读稿和口径")
    invalid=[]
    for rule in raw.get("conclusions",[]):
        try:
            was=calc(rule["when"],old.get("data",{}))
            now=calc(rule["when"],spec.get("data",{}))
        except ValueError as err:
            notes.append(str(err))
            continue
        if was and not now:
            text=expand(rule["text"],old.get("data",{}))
            invalid.append(text)
            notes.insert(0,"原结论已失效 · "+text)
    return {"changes":changes,"review":notes,"invalidated":invalid}

def digest(obj):
    return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True).encode()).hexdigest()[:12]

def save(path,obj):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",suffix=".tmp",encoding="utf8",dir=path.parent,delete=False) as f:
        json.dump(obj,f,indent=2,ensure_ascii=False,allow_nan=False)
        f.write("\n")
    Path(f.name).replace(path)
