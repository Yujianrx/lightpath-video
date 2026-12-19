"""Audience-first writing helpers. No network, generated copy or hidden prompt calls."""
import re
import casebook

LENSES={
 "demo":("还没听过产品的人，现在需要自己做哪一步？","把这一步省下来的动作或交付成品先演给他看。"),
 "net":("做决定的人想知道会多赚还是少赚？","同屏呈现销量和钱，指出改变决定的临界值。"),
 "window":("人数、比例和复购机会，观众最容易混淆哪两个？","换一批顾客，同时保留分母和观察期。"),
 "mix":("只看合计会做错什么判断？","固定各组的表现，改变混合比例让合计反向移动。"),
 "flow":("谁在等，或者哪一单会丢？","先给等待或损失，再沿队伍找瓶颈。"),
 "procedure":("照着哪条直觉做最容易出错？","先给需要当场做的选择，然后演纠正前和纠正后。"),
 "contrast":("哪两个事实一起出现最让人意外？","让观众先猜，再重放唯一变化的条件。"),
 "boundary":("观众要在哪个数值上改变决定？","跨过临界点前后各演一次。"),
 "process":("听众为什么想知道这件事？","从他们认得的结果倒推到关键一步。")
}

def questions(key):
    ask,show=LENSES[key]
    return dict(viewer=ask,demonstration=show,
                sequence=["只讲初次看到这条片的人最想要的一个结果，三秒内边说边演。",
                          "马上演示第一步怎么做、输入什么、会看到什么变化。",
                          "给出成果，再用例子解释关键原理、例外和细节。"],
                review="把品牌名遮住，陌生人还知道再看几秒能得到什么吗？能在哪一镜亲眼核对？")

def _norm(text):
    return re.sub(r"[^\w]","",text.casefold())

def validate(guide):
    obj=guide.get("focus")
    if obj is None:return {}
    if not isinstance(obj,dict) or any(not isinstance(obj.get(k),str) or not obj[k].strip()
                                      for k in ("audience","question","payoff")):
        raise ValueError("focus 需写明 audience、question 和 payoff。")
    terms=obj.get("signals")
    if (not isinstance(terms,list) or not 1<=len(terms)<=6 or
            any(not isinstance(group,list) or not 1<=len(group)<=12 or
                any(not isinstance(x,str) or not _norm(x) for x in group) for group in terms)):
        raise ValueError("signals 要分组填写首句应出现的概念，每组可列几种同义说法。")
    refs=obj.get("proof")
    if (not isinstance(refs,list) or not refs or any(not isinstance(k,str) or not k.strip() for k in refs)
            or len(set(refs))!=len(refs)):
        raise ValueError("proof 需要指向展示结果的台词 id，不能重复。")
    limit=obj.get("first_by")
    if limit is not None and (type(limit) not in (int,float) or not 0<limit<=86400):
        raise ValueError("first_by 是本片第一次给出证据的目标秒数。")
    if "steps" in obj:
        steps=obj["steps"]
        if (not isinstance(steps,list) or not steps or
            any(not isinstance(k,str) or not k.strip() for k in steps) or len(set(steps))!=len(steps)):
            raise ValueError("steps 需依次填写展示实际操作或判断方法的台词 id。")
    return obj

def prioritize(row,focus):
    """Concrete stakes outrank repeated title words. Semantic review stays with the author."""
    t=_norm(row["text"])
    generic=bool(re.search(r"(?:升级了?什么|有什么(?:更新|变化|新功能)|有哪些新功能|这次更新|全新升级|版本更新|又更新了|重磅来袭|全新发布)",t))
    benefit=bool(re.search(r"帮你|替你|你只要|你只需|只说一句|省下|省掉|不用.{1,5}就|自动.{1,7}(?:剪|做|生成|算|写|配|改)|少赚|多花|多等|来不及|打平|少卖|反而",t))
    if generic and (not benefit or re.search(r"升级了?什么|有什么(?:更新|新功能)|有哪些新功能",t)):
        row["score"]-=10
        row["reasons"].append("只问产品变化，观众还不知道与自己有什么关系")
    if benefit:
        row["score"]+=4
        row["reasons"].append("说出替观众做的事、代价或反差")
    if not focus:return
    groups=focus["signals"]
    row["missing"]=[g[0] for g in groups if not any(_norm(x) in t for x in g)]
    row["on_topic"]=not row["missing"]
    row["score"]+=round(12*(1-len(row["missing"])/len(groups)))
    if row["on_topic"]:row["reasons"].append("首句包含本期核心信息")
    else:row["reasons"].append("首句尚未提及 "+"、".join(row["missing"]))

def shortlist(rows,lens,env):
    """Return zero-based eligible indices. A match on keywords is not fact verification."""
    indices=range(1,len(rows)+1)
    approved=lens.get("approved")
    if "approved" in lens and (not isinstance(approved,list) or not approved or
            any(type(x)!=int or x not in indices for x in approved) or len(approved)!=len(set(approved))):
        raise ValueError("focus.approved 请用不重复的开场编号，1 为原句，2 起为备选。")
    guards=lens.get("guards",{})
    if not isinstance(guards,dict) or set(guards)-{str(i) for i in indices}:
        raise ValueError("focus.guards 请用开场编号作键，填写数字条件。")
    missed_all=lens and len(rows[0]["missing"])==len(lens["signals"])
    eligible=[]
    # Once saved, a chosen alternative occupies the first line too. Its original
    # condition must follow it when the author recomputes the cut with new data.
    matches=[i for i,row in enumerate(rows[1:],2) if row["text"]==rows[0]["text"]]
    repeated=matches[0] if len(matches)==1 else 1
    for i,row in enumerate(rows,1):
        key=str(repeated if i==1 and str(repeated) in guards else i)
        if key in guards:
            expr=guards[key]
            try:ok=casebook.calc(expr,env)
            except ValueError as exc:raise ValueError(f"focus.guards 第 {key} 句条件无效。") from exc
            if type(ok)!=bool:raise ValueError("focus.guards 必须为比较或布尔条件。")
            row["guard_passed"]=ok
            if not ok:row["reasons"].append("当前数据不满足这句的条件")
        if approved is not None:
            allowed=i in approved
            if not allowed:row["reasons"].append("未列入已核实的候选")
        elif lens and i>1:
            allowed=bool(missed_all and row["on_topic"] and
                         re.search(r"[?？]\s*$",row["text"]) and row["score"]>=0)
            if not allowed:row["reasons"].append("换句前请核实口径并在 focus.approved 标明编号")
        else:allowed=True
        row["eligible"]=allowed and row.get("guard_passed",True)
        if row["eligible"]:eligible.append(i-1)
    return eligible

def verify(spec,focus):
    if not focus:return
    ids=[x.get("id") if isinstance(x,dict) else None for s in spec["scenes"] for x in s["lines"]]
    steps=focus.get("steps",[])
    missing=[x for x in steps+focus["proof"] if ids.count(x)!=1]
    if missing:raise ValueError("请把讲解证据指向唯一的有效台词 id，检查 "+"、".join(missing))
    if steps and (ids[1:1+len(steps)]!=steps or min(ids.index(k) for k in focus["proof"])<=len(steps)):
        raise ValueError("先用第一句点出亮点，紧接着演示 steps，再展示 proof。请检查台词顺序。")

def timeline(writing,track,fps=30):
    """Use actual cut times, including any intro. A timestamp alone cannot prove understanding."""
    f=writing.get("focus")
    if not f:return
    cues=[(i,x) for i,p in enumerate(track["panels"],1) for x in p["lines"]]
    clips=[dict(id=x["id"],scene=i,seconds=round(x["start"]/fps,3),text=x["text"])
           for i,x in cues if x.get("id") in f["proof"]]
    if not clips:raise ValueError("成片未找到演示镜头，请核对台词编号。")
    writing["evidence"]=clips
    writing["opening_seconds"]=round(cues[0][1]["end"]/fps,3)
    notes=writing["warnings"]
    if f.get("first_by") and clips[0]["seconds"]>f["first_by"]:
        notes.append(f"示范要到第 {clips[0]['seconds']} 秒才开始，超过预定的 {f['first_by']} 秒，检查能否先给结果。")
    if f.get("steps"):
        writing["steps"]=[dict(id=x["id"],scene=i,seconds=round(x["start"]/fps,3),text=x["text"])
            for i,x in cues if x.get("id") in f["steps"]]
        if len(writing["steps"])!=len(f["steps"]):raise ValueError("成片缺少操作演示。")
        if writing["steps"][0]["seconds"]>4:
            notes.append("操作示范开始较晚，请复核第一句后的停顿或转场。")
    if writing["opening_seconds"]>3.0:
        notes.append("前三秒还没讲完第一句，请核对净画面能否先让人看见重点。")
