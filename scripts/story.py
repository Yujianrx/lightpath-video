"""Local, non-generative script planning and proof checks for the writing agent.

A human supplies a topic in chat. Codex authors the creative work. The optional
story.json stays out of the film, subtitles and portable project.
"""
import argparse
from copy import deepcopy
from pathlib import Path
import json
import re
import casebook
import projects
import focus
import retention

# Each route proposes a DIFFERENT explanation to try, never a canned narration.
ROUTES={
 "contrast":("反直觉结果","并排保留原状态和新状态，让两个量朝不同方向移动。","把一个因素调回去，结果还成立吗？"),
 "mix":("总量与构成","固定总框，把份额从一组移到另一组。","各组表现不动，只改权重，总数怎么变？"),
 "net":("两笔账","画出被忽略的另一笔，再让两边按相同比例抵消。","增加到多少才能刚好补回原来的损失？"),
 "flow":("速度与积压","用同一批物体走完入口、等待和出口，保持时钟一致。","流入和流出相等时，原有的队伍会消失吗？"),
 "window":("同批比较","给每一批相同的起点、分母和观察窗口。","改用人数或比例，结论会反转吗？"),
 "procedure":("一次操作","先演一次容易做错的操作，再改动唯一的条件重放。","刚好达到条件和还差一点时，各自应该怎么做？"),
 "demo":("现场演示","跟随一个真实输入直到产物，保留改前和改后的同一个细节。","关掉介绍词，能看出工具实际改变了什么吗？"),
 "process":("过程回放","跟着一个具体对象走，找出它从哪一步开始变化。","换一组条件，观众怎样独立做判断？"),
 "boundary":("边界试验","停在即将改变结论的位置，向两侧各走一步。","在什么条件下，刚才的判断就不成立了？")
}
PATTERNS=[
 ("demo",r"升级|新版|功能|光迹科普.{0,4}(?:怎么用|能做)|产品演示|改版"),
 ("flow",r"排队|积压|队伍|堵|产能|瓶颈|人手|出餐"),
 ("mix",r"两家|各店|占比|整体|权重|总好评|结构|品类"),
 ("net",r"促销|降价|成本|利润|折扣|毛利|多卖|亏|少赚"),
 ("window",r"会员|回头客|留存|复购|同期|转化率|分母"),
 ("procedure",r"培训|步骤|教程|操作|如何使用|使用方法|收银员"),
 ("contrast",r"却|反而|竟然|怎么还|为什么|明明"),
 ("boundary",r"追平|临界|至少|门槛|够不够|多少才|打平")
]

def brief(text):
    if not isinstance(text,str) or not text.strip():raise ValueError("选题不能为空")
    topics=[k for k,p in PATTERNS if re.search(p,text)]
    # The requested task matters more than incidental context ("会员", "升级后").
    primary=None
    if re.search(r"培训|操作(?:流程|步骤|指南)|教(?:会)?收银员",text):
        primary="procedure"
    elif (re.search(r"复购率|留存率|转化率|回头客",text) and
          re.search(r"升高|上升|下降|下滑|反降|降低|跌|翻倍|涨|反而|却|为什么",text)):
        primary="window"
    elif re.search(r"新品",text) and re.search(r"总单量|总订单|一单.{0,3}没多|替代老品",text):
        primary="mix"
    if primary:topics.insert(0,primary)
    keys=list(dict.fromkeys(topics+["process","boundary","contrast"]))[:3]
    m=re.search(r"(?:约|大约|控制在)?\s*(\d{1,3}(?:\.\d+)?)\s*(秒钟?|分钟)(?:以内|左右|的|钟|竖|横|短片|视频|动画|$|[，。 、])",text)
    # Timing suggestions are advisory. An observed 30 second wait can be data.
    seconds=float(m.group(1))*(60 if m.group(2)=="分钟" else 1) if m else None
    aspect="9:16" if re.search(r"竖[屏版]|9[：:]16",text) else "16:9" if re.search(r"横[屏版]|16[：:]9",text) else None
    return dict(audience=focus.questions(keys[0]),attention=retention.suggest(retention.route(text,keys[0])),
                angles=[dict(key=k,name=ROUTES[k][0],action=ROUTES[k][1],test=ROUTES[k][2]) for k in keys],
                possible_seconds=seconds,possible_aspect=aspect,
                spoken_characters=[round(seconds*3.6),round(seconds*4.7)] if seconds else None)

def load(root):
    path=Path(root)/"story.json"
    if not projects._plain(path):return {}
    if not path.is_file() or path.stat().st_size>512*1024:
        raise ValueError("请使用工程内的小型 story.json 文件。")
    obj=json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(obj,dict):raise ValueError("story.json 必须是对象")
    return obj

def _units(s):
    return re.sub(r"[^\w]","",s.casefold())

def _pairs(s):
    s=_units(s)
    return {s[i:i+2] for i in range(len(s)-1)}

def _body(row):
    return row if isinstance(row,str) else row["text"]

def _opening(item,topic,core):
    text=_body(item)
    if not isinstance(text,str) or not text.strip() or "\n" in text:
        raise ValueError("备选开场应包含非空的单行文字")
    reasons=[]
    n=len(_units(text))
    score=0
    matched=sorted(_pairs(text)&_pairs(topic))
    if matched:
        score+=min(2,len(matched))
        reasons.append("与选题共享具体词")
    if re.search("为什么|怎么|哪[里个]|[？?]",text):
        score+=2;reasons.append("有待回答的问题")
    if re.search(r"[0-9一二两三四五六七八九十]+(?:家|杯|单|块|元|人|份|%|秒|个)",text):
        score+=2;reasons.append("可量化")
    if re.search("欢迎|大家好|在当今|今天.{0,5}(?:介绍|聊聊|分享)|众所周知|本期视频|随着时代",text):
        score-=7;reasons.append("开场有套话")
    if n>23:score-=5;reasons.append("第一句较长")
    reading=item.get("read",text) if isinstance(item,dict) else text
    if isinstance(reading,str):
        if re.search(r"别(?:急着)?划走|先点个关注|耐心看完|看到最后|最后有惊喜|看完你就知道|答案在最后|万万没想到",reading):
            score-=9;reasons.append("开场要求观众等待，先给可见的结果或冲突")
        elif re.match(r"^(?:嗯+|呃+|那个|首先呢|好的各位)[，、。… ]",reading):
            score-=3;reasons.append("试读时去掉开头口头禅，保留角色有意义的停顿")
    if n<5:score-=2
    if _pairs(text)&core:score+=1;reasons.append("正文接得上")
    return dict(text=text,score=score,reasons=reasons)

def _probe(raw,entry):
    if not isinstance(entry,dict) or not isinstance(entry.get("expect"),str):
        raise ValueError("试算需要 label 和 expect 数字条件。")
    label=entry.get("label","试算")
    changes=entry.get("set",{})
    if not isinstance(changes,dict):raise ValueError("试算 set 应是数据字段与数值的映射")
    other=casebook.variant(raw,[k+"="+json.dumps(v,allow_nan=False) for k,v in changes.items()])
    result=casebook.resolve(other)
    env=result.get("data",{})
    answer=casebook.calc(entry["expect"],env)
    if type(answer)!=bool:raise ValueError("试算 expect 应为比较或布尔条件")
    diff=casebook.diff(raw,other) if changes else {"invalidated":[],"changes":{}}
    invalid=list(dict.fromkeys([*result.get("_claims",[]),*diff["invalidated"]]))
    if not answer:raise ValueError("推演未通过「"+str(label)+"」，请核对口径和公式 "+entry["expect"])
    if "invalidate" in entry and (type(entry["invalidate"])!=bool or entry["invalidate"]!=bool(invalid)):
        raise ValueError("反例与原结论的预期不符「"+str(label)+"」")
    return dict(label=label,set=changes,expect=entry["expect"],invalidated=invalid,
                values={k:v for k,v in env.items() if k in changes or k in re.findall(r"\w+",entry["expect"])},
                changed=[k for k in diff["changes"] if not k.startswith("data.") and ".values." not in k][:24])

def plan(raw,root,*,fresh=False):
    """Select among authored, fact-equivalent openings, budget and test the argument."""
    draft=deepcopy(raw)
    guide=load(root)
    lens=focus.validate(guide)
    resolved=casebook.resolve(draft)
    scenes=resolved.get("scenes",[])
    if not scenes or not all(s.get("lines") for s in scenes):raise ValueError("请先完成有台词的分镜")
    topic=guide.get("brief") or str(resolved.get("title",""))
    ideas=brief(topic)
    notes=[]
    original=draft["scenes"][0]["lines"][0]
    choices=guide.get("openings",[])
    examples=guide.get("audio_examples",{})
    if not isinstance(choices,list):raise ValueError("openings 需要一个台词列表。")
    if not isinstance(examples,dict) or any(not isinstance(x,str) for x in examples.values()):
        raise ValueError("audio_examples 需要台词 id 与文字备注。")
    candidates=[scenes[0]["lines"][0],*choices]
    if len(candidates)>9:raise ValueError("开场最多比较九种写法")
    spoken=[_body(line) for s in scenes for line in s["lines"]]
    core=_pairs("".join(spoken[1:]))
    env=resolved.get("data",{})
    scored=[]
    for k,item in enumerate(candidates):
        if not isinstance(item,(str,dict)) or isinstance(item,dict) and "text" not in item:
            raise ValueError("开场需要文字或有 text 字段的台词")
        scored.append(_opening(casebook.expand(item,env) if k else item,topic,core))
        focus.prioritize(scored[-1],lens)
    eligible=focus.shortlist(scored,lens,env)
    recommended=max(eligible,key=lambda k:(scored[k].get("on_topic",False),scored[k]["score"]),default=None)
    chosen=0
    editable=fresh and not draft.get("locked") and not (Path(root)/"takes/index.json").exists()
    def fixed(row):
        return isinstance(row,dict) and (row.get("audio") or row.get("locked") or row.get("selected_take")
                                        or "sync" in row or "parts" in row or "beats" in row)
    protected=not editable or scenes[0].get("locked") or fixed(original) or (
        isinstance(original,dict) and "text" not in original)
    if not protected:
        chosen=recommended
        if "opening" in guide:
            pick=guide["opening"]
            if type(pick)!=int or not 1<=pick<=len(scored):raise ValueError("opening 从 1 开始指定写法")
            chosen=pick-1
            if "approved" in lens and pick not in lens["approved"]:
                raise ValueError("指定开场不在 focus.approved 核实名单。")
        if chosen is None or not scored[chosen].get("guard_passed",True):
            raise ValueError("没有满足当前数据条件的已核实开场，请检查 focus.guards 和 focus.approved。")
        if chosen:
            replacement=candidates[chosen]
            replacement={"text":replacement} if isinstance(replacement,str) else dict(replacement)
            if set(replacement)-{"text","read","delivery","emphasis","emotion","sync","beats","pause","action_word"}:
                raise ValueError("改写开场只允许台词、读法、同步与表演指令。")
            if isinstance(original,dict):
                for key in ("id","speaker","speed","sfx","gesture"):
                    if key in original:replacement[key]=original[key]
            draft["scenes"][0]["lines"][0]=replacement
            resolved=casebook.resolve(draft)
    else:
        # The chosen candidate becomes line 1 after a save. Recheck its own guard.
        matches=[k for k in range(1,len(scored)) if scored[k]["text"]==scored[0]["text"]]
        current=matches[0] if len(matches)==1 else 0
        if not scored[current].get("guard_passed",True):
            raise ValueError("已定稿的开场不满足当前数据，请核对 focus.guards 后再制作。")
        if "approved" in lens and current+1 not in lens["approved"]:
            notes.append("已定稿的开场未列入 focus.approved，请核实原句。")
    if resolved.get("_claims"):raise ValueError("当前结论失效，请先改写。"+"、".join(resolved["_claims"]))
    focus.verify(resolved,lens)
    if lens and not scored[chosen]["on_topic"]:
        if not protected and "opening" not in guide:
            raise ValueError("开场还没说到观众关心的重点，请改写首句、补充同义说法或核实 focus.approved。缺少 "+"、".join(scored[chosen]["missing"]))
        notes.append("首句被指定或已定稿，保留原文。请核对核心信息 "+"、".join(scored[chosen]["missing"]))
    rows=guide.get("checks",[])
    if not isinstance(rows,list) or len(rows)>32:raise ValueError("推演检查最多 32 项")
    probes=[_probe(draft,q) for q in rows]
    beats=[]
    seen=set()
    chars=0
    for i,scene in enumerate(resolved["scenes"]):
        position=i+1
        role=scene.get("role") or ("hook" if i==0 else "decision" if position==len(scenes) else "mechanism")
        chunk=[]
        if scene.get("headline") and scene["headline"]==resolved.get("title") and i:
            notes.append(f"第 {position} 镜又出现片名，可用动作替代。")
        for j,line in enumerate(scene["lines"]):
            item=dict(text=line) if isinstance(line,str) else line
            text=item["text"]
            read=item.get("read",text)
            if not isinstance(text,str) or not isinstance(read,str):raise ValueError("请检查台词 text 和 read。")
            key=_units(text)
            if key in seen and not item.get("audio"):notes.append(f"第 {position} 镜第 {j+1} 句已出现过，检查是否需要重复。")
            seen.add(key)
            if len(_units(read))>30:notes.append(f"第 {position} 镜第 {j+1} 句较长，可在转折处分句。")
            source=draft["scenes"][i]["lines"][j]
            if (editable and not scene.get("locked") and not fixed(item) and item.get("action_word")
                    and isinstance(source,dict) and "text" in source):
                word=item["action_word"]
                if not isinstance(word,str) or word not in read:raise ValueError("动作关键词须在实际读稿中。")
                draft["scenes"][i]["lines"][j]["sync"]=word
            chars+=len(_units(read))
            chunk.append(text)
        beats.append(dict(scene=position,role=role,chapter=scene.get("chapter",""),view=scene.get("view"),lines=chunk))
    if scored[chosen]["score"]<0:notes.append("检查开头是否能直接让观众看见问题。")
    if len(beats)>1 and len(set(x["view"] for x in beats))==1 and all(x["view"]=="focus" for x in beats):
        notes.append("全片都是文字聚焦镜头，请用物体变化展示至少一个关键关系。")
    limit=guide.get("seconds")
    if limit is not None:
        if type(limit) not in (int,float) or not 0<limit<=86400:raise ValueError("seconds 必须为正且不超过一天")
        if abs(chars/4.2-limit)>max(3,limit*.24):notes.append("按字数估计，片长与目标有差距，请优先删重复信息。")
    pull=retention.plan(guide,resolved,ideas["angles"][0]["key"])
    report=dict(angles=ideas["angles"],retention=pull,openings=scored,selected=chosen+1,
        recommended=None if recommended is None else recommended+1,
        protected=bool(protected),focus=lens,audio_examples=examples,takeaway=guide.get("takeaway",""),
        beats=beats,characters=chars,seconds=limit,checks=probes,warnings=notes)
    if "editorial" in guide:
        import editorial
        report["editorial"]=editorial.audit(guide,resolved,report)
    return draft,report

if __name__=="__main__":
    ap=argparse.ArgumentParser(description="为当前 Codex 对话准备不同讲法和画面验证问题。")
    import editorial
    ap.add_argument("topic",nargs="?")
    ap.add_argument("--domain",default="auto",choices=["auto",*editorial.DOMAINS])
    ap.add_argument("--goal",default="auto",choices=["auto",*editorial.GOALS])
    ap.add_argument("--rules",choices=["all",*editorial.GROUPS],help="查看整组动作、示例和检查项")
    ap.add_argument("--creator",type=Path,help="显式指定本地偏好与反馈目录，仅供策划参考")
    args=ap.parse_args()
    if args.rules:
        catalog=editorial.library()
        result=list(catalog.values()) if args.rules=="all" else catalog[args.rules]
    else:
        if not args.topic:ap.error("请提供选题或 --rules 组名")
        result=brief(args.topic)
        result["editorial"]=editorial.direction(args.topic,args.domain,args.goal)
        if args.creator:
            import creatorlog
            result["creator_reference"]=creatorlog.context(args.creator)
    print(json.dumps(result,indent=2,ensure_ascii=False))
