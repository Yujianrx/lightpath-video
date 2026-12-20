"""Editorial planning and review. These observations do not measure a viewer's attention."""
import re
import unicodedata

import casebook

# Show useful alternatives to the writer before a storyboard exists. A product
# demonstration has a different reason to watch from an exchange at a counter.
ROUTES = {
    "dialogue": ("动作切入", "原声开场", "话说一半",
        "从两个人对同一件事的不同反应切入。道具先露出矛盾，第一问越短越好。",
        "让对方先答一小半，随即让这句回答改变另一个人的决定。结尾用同一个动作检验决定。"),
    "demo": ("首帧封面", "声音先行", "进度承诺",
        "第一帧先看成品里最想要的结果，输入声牵出做法。",
        "马上让观众看到哪一步能复现，再改一个条件验证。步骤数要和实际演示一致。"),
    "procedure": ("定格圈注", "原声开场", "点名观众",
        "在最容易点错的那一下停住，用原操作声和一句岗位问题请观众选。",
        "示范正确动作，换一个刚好越过门槛的例子，让观众自己判断。"),
    "flow": ("动作切入", "鼓点卡切", "话说一半",
        "从堵住的出口切入，让同一批对象随两次节拍进、出。",
        "先给等待结果，再让观众找瓶颈。改变一个环节后重走一次。"),
    "process": ("遮挡转场", "声音先行", "进度承诺",
        "先给人认得的变化，用同一个对象掠过前景，顺势回到变化之前。",
        "跟着它看到决定结果的那一步，再用新条件复验。"),
    "contrast": ("首帧封面", "删除气口", "话说一半",
        "第一帧并排放两个不该同时出现的事实。删去寒暄，让第一句问到矛盾。",
        "先揭开一笔账，再问什么条件会反转结论。让观众亲眼看见临界点。"),
}

def route(topic, angle, dialogue=False):
    if dialogue or re.search(r"短剧|情景剧|对白|碰杯|对话",topic):
        angle="dialogue"
    elif angle not in ("procedure","demo") and re.search(
        r"(?:(?:天天|每天|经常).{0,4}(?:来|买|点单)|老顾客|常客|熟客)"
        r"[^。！？\n]{0,24}(?:贵|多付|多花|更便宜|没券|没优惠)",topic):
        angle="dialogue"
    return angle if angle in ROUTES else "contrast"

def suggest(key):
    visual,audio,reason,first,next_=ROUTES[key]
    return dict(visual=visual,sound=audio,reason=reason,first=first,then=next_)

def plan(guide,spec,key):
    obj=guide.get("retention",{})
    if not isinstance(obj,dict):raise ValueError("retention 需要对象。")
    lines=[x if isinstance(x,dict) else {"text":x} for s in spec["scenes"] for x in s["lines"]]
    ids=[x.get("id") for x in lines]
    people={x.get("speaker") for x in lines[:3] if isinstance(x.get("speaker"),str)}
    name=route(guide.get("brief") or str(spec.get("title","")),key,len(people)>1)
    visible=casebook.expand(obj.get("visible",[]),spec.get("data",{}))
    if not isinstance(visible,list) or len(visible)>6:raise ValueError("retention.visible 最多 6 组可见信息。")
    groups=[]
    for g in visible:
        if not isinstance(g,list) or not 1<=len(g)<=10 or any(
            type(v) not in (str,int,float) or not 1<=len(str(v).strip())<=80 for v in g):
            raise ValueError("visible 每组请写出画面实际显示的数字或文字及其不同写法。")
        groups.append([str(v).strip() for v in g])
    turns=obj.get("turns",[])
    if not isinstance(turns,list) or len(turns)>32:raise ValueError("retention.turns 最多 32 个问答。")
    seen=set()
    for t in turns:
        if not isinstance(t,dict):raise ValueError("turns 需要 ask、answer 两句的 id。")
        a,b=t.get("ask"),t.get("answer")
        if any(not isinstance(k,str) or not k.strip() or ids.count(k)!=1 for k in (a,b)):
            raise ValueError("turns 中每个 ask、answer 必须引用唯一有效的台词 id。")
        if ids.index(a)>=ids.index(b) or (a,b) in seen:
            raise ValueError("turns 中应先提出问题再给回答，且问答不能重复。")
        seen.add((a,b))
        if "by" in t and (type(t["by"]) not in (int,float) or not 0<t["by"]<=86400):
            raise ValueError("turns.by 是本次回答最迟出现的正秒数，从成片开头计时。")
        if "beat" in t:
            marks=lines[ids.index(b)].get("beats") or {}
            if not isinstance(t["beat"],str) or t["beat"] not in marks:
                raise ValueError("turns.beat 需要引用回答句的具名动作。")
    order=obj.get("try_order")
    if order is not None:
        if (not isinstance(order,list) or not 2<=len(order)<=8 or
                any(not isinstance(k,str) or not k.strip() or ids.count(k)!=1 for k in order)
                or len(set(order))!=len(order)):
            raise ValueError("retention.try_order 需要 2 到 8 个不重复的有效台词 id。")
    return dict(route=name,approach=suggest(name),visible=groups,turns=turns,try_order=order)

def _normalize(word):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC",str(word))).casefold()

def _match(label,target):
    # Never count 9 as 19, 90, or part of 9.5. Preserve the sign of a change.
    a,b=_normalize(label),_normalize(target)
    if not b:return False
    before=r"(?<![\d.+−-])" if b[0].isdigit() else ""
    after=r"(?!\d|\.\d)" if b[-1].isdigit() else ""
    return re.search(before+re.escape(b)+after,a) is not None

def evidence(records,groups):
    """Check one frame at a time. A different fact in each shot is not a comparison."""
    missing=set(range(len(groups)))
    spans=[]
    run=[]
    for r in records:
        if not r["scored"]:
            run=[]
            continue
        hits=[i for i,g in enumerate(groups) if any(_match(word,v) for v in g for word in r["labels"])]
        missing.difference_update(hits)
        r["visible_groups"]=[i+1 for i in hits]
        if len(hits)==len(groups):
            run.append(r["frame"])
            if len(run)==1:spans.append(run)
        else:run=[]
    kept=next((s for s in spans if len(s)>=2),[])
    return dict(first_together=spans[0][0] if spans else None,
                repeated_from=kept[0] if kept else None,
                missing=[groups[i][0] for i in sorted(missing)])

def inspect(writing,track,screen,opening,visual=None):
    plan=writing["retention"]
    fps=track["fps"]
    cues=[c for p in track["panels"] for c in p["lines"]]
    by_id={c["id"]:c for c in cues if isinstance(c.get("id"),str)}
    notes=[]
    pairs=[]
    for row in plan["turns"]:
        a,b=row["ask"],row["answer"]
        if a not in by_id or b not in by_id:
            raise ValueError("成片缺少已声明的问答台词。")
        first,last=by_id[a],by_id[b]
        frame=last["start"]
        beat=row.get("beat")
        if beat:
            marker=(last.get("beats") or {}).get(beat)
            if not marker:raise ValueError("成片缺少回答句的具名动作 "+beat)
            frame=marker["frame"]
        when=round(frame/fps,3)
        pairs.append(dict(ask=a,answer=b,question=first["text"],reply=last["text"],
                          start=round(first["start"]/fps,3),reveal=when,beat=beat,
                          wait=round((frame-first["end"])/fps,3),target=row.get("by")))
        if "by" in row and frame>row["by"]*fps:
            notes.append(f"「{first['text']}」要到 {when:g} 秒才开始兑现，目标 {row['by']:g} 秒。先给一处证据，再讲原因。")
    if visual and visual["repeated_from"] is None:
        if visual["first_together"] is not None:
            notes.append("前三秒仅一个采样点同时读到关键对照，复看能否看清再切。")
        elif visual["missing"]:
            notes.append("去字幕试镜未读到 "+"、".join(visual["missing"])+"。自绘路径和图片请看原图确认，避免额外贴字。")
        else:notes.append("去字幕试镜里关键对照分开出现，请核对是否能在同一眼看清。")
    # A useful audit needs pictures, not only the time between subtitles.
    quiet=screen.get("quiet_spans",[])
    for span in quiet[:3]:
        notes.append(f"{span['start']:g}–{span['end']:g} 秒「{span['lines'][0]}」附近主体变化很少。检查能否把下一步提前演出来，保留必要的阅读停顿。")
    questions=[]
    for i,c in enumerate(cues[:-1]):
        if c["text"].rstrip().endswith(("？","?")):
            nxt=cues[i+1]
            questions.append(dict(at=round(c["start"]/fps,3),text=c["text"],next=nxt["text"],
                                  pause=round((nxt["start"]-c["end"])/fps,3)))
    return dict(approach=plan["approach"],opening=opening,silent_comparison=visual,
                turns=pairs,questions=questions,quiet_spans=quiet,warnings=notes,
                limitation="问号只定位下句，问答由作者标记。实测时间、画面变化和意愿不能代替平台留存率。")
