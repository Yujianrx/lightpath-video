"""1080 × 1920 layouts with their own text, progress and illustration areas."""
import math
import re
import themes
from ink import PAPER, SOFT, SEA, WARM, LILAC, INK, badge, measure, sat, ease
from diagrams import arrow, appear


_TOKEN = re.compile(r"[+$£¥−-]?[A-Za-z0-9]+(?:[-.'’][A-Za-z0-9]+|(?<=\d)[,:/]\d+)*[%‰]?")


def wrap(text, width, size):
    if measure(text,size) <= width:
        return [text]
    # Keep words, contractions and formatted numbers intact in both scripts.
    inside = {i for m in _TOKEN.finditer(text) for i in range(m.start()+1,m.end())}
    def allowed(i):
        if i in inside:
            return False
        left,right=text[:i].rstrip(),text[i:].lstrip()
        return (left and right and left[-1] not in "([{“‘（"
                and right[0] not in ",.!?:;%)]}”’）")
    cuts=[i for i in range(1,len(text)) if allowed(i)]
    if not cuts:
        return [text]  # The drawing code scales an unbreakable word to fit.
    # Prefer a balanced break at punctuation without orphaning units or digits.
    def penalty(i):
        left,right=text[:i].rstrip(),text[i:].lstrip()
        return (max(measure(left,size),measure(right,size))
                + (300 if right[0] in "，。？！、：；%元杯倍个）”" else 0)
                - (140 if left[-1] in "，。！？、；" else 0))
    i=min(cuts,key=penalty)
    return [text[:i].strip(),text[i:].strip()]


def chrome(d,st,spec):
    if spec.get("series"):
        badge(d,92,107,.76,st.n/38)
        d.txt(142,106,spec["series"],36,limit=475)
    d.txt(1014,106,spec.get("note",""),31,SOFT,"right",limit=360)
    cue=st.lines[st.beat]
    if spec.get("burn",True) and cue["start"]<=st.n<cue["end"]:
        lines=wrap(cue["text"],910,56)
        for i,s in enumerate(lines):
            y=1580+78*(i-(len(lines)-1)/2)
            if spec.get("theme")!="cream":
                d.txt(542,y+3,s,56,"#000000","center",limit=922)
            d.txt(540,y,s,56,PAPER,"center",limit=922)
    total=st.plan["panels"][-1]["end"]
    d.rect(84,1733,912,7,d.palette.track,4)
    p=(st.n+1)/total
    d.grad(84,1733,912*p,7,d.key,LILAC,4)
    d.signal(84+912*p,1736,7,LILAC)
    for chapter in st.plan["chapters"][1:]:
        d.rect(82+912*chapter["start"]/total,1731,5,11,INK)
    d.txt(540,1790,st.part["chapter"],38,PAPER,"center",limit=865)


def title(d,v):
    d.txt(540,284,v["headline"],74,PAPER,"center",limit=920)
    d.rect(474,375,132,6,d.key,3)


def focus(d,st,v):
    d.glow(540,820,550,d.key,.29)
    badge(d,540,575,2.75,st.t*.83)
    for i,s in enumerate(wrap(v["headline"],915,103)):
        d.txt(540,826+i*137,s,103,PAPER,"center",st.enter(),limit=926)
    reveal=st.hit(0,.4) if "hit" in st.lines[0] else st.enter(.5,.46)
    d.txt(540,1150,v.get("detail",""),55,LILAC,"center",reveal,limit=920)


def chart(d,st,v):
    title(d,v)
    rows=v["rows"]
    funnel=v["view"]=="funnel"
    vals=[b for a,b in rows]
    lo,hi=min(0,min(vals)),max(0,max(vals))
    factor=885/(hi-lo or 1)
    for i,(label,n) in enumerate(rows):
        y=410+(i+.5)*1010/len(rows)
        p=appear(st,i)
        col=WARM if n<0 else SEA if i==len(rows)-1 else LILAC
        d.txt(92,y-49,label,47,limit=412)
        value=f"{n:,}"+v.get("unit","")
        if funnel and i and vals[i-1]:
            value+=f"   {100*n/vals[i-1]:.1f}%"
        d.txt(979,y-49,value,49,col,"right",p,limit=448)
        d.rect(92,y+14,885,43,d.palette.track,8)
        zero=92-lo*factor
        length=n*factor*p
        d.grad(min(zero,zero+length),y+14,abs(length),43,d.blend(INK,col,.52),col,8)
        if lo<0: d.line(zero,y+4,zero,y+67,PAPER,3)
    if funnel:d.txt(976,388,"人数与上步转化率",29,SOFT,"right")


def flow(d,st,v):
    title(d,v)
    count=len(v["nodes"])
    step=1000/count
    for i,name in enumerate(v["nodes"]):
        y=408+(i+.5)*step
        p=appear(st,i)
        if i:
            if d.palette is themes.THEMES["ember"]:
                import ember
                ember.light(d,(210,y-step+72),(210,y-72),p,d.key,20)
            else:
                arrow(d,(210,y-step+72),(210,y-72),LILAC,4,p,st.t*.6)
        h=SEA if i==count-1 else LILAC
        d.arc(210,y,62,-90,p*360,h,5)
        d.txt(210,y-3,f"{i+1:02}",54,PAPER,"center",p,True)
        d.txt(338,y,name,56,PAPER,a=p,limit=634)


def loop(d,st,v):
    title(d,v)
    count=len(v["nodes"])
    signs=v["signs"]
    label="强化回路" if signs.count("-")%2==0 else "调节回路"
    d.txt(540,909,label,47,LILAC,"center")
    points=[(540+340*math.sin(2*math.pi*i/count),913-426*math.cos(2*math.pi*i/count))
            for i in range(count)]
    for i,(x,y) in enumerate(points):
        u,b=points[(i+1)%count]
        dx,dy=u-x,b-y
        k=min(.38,1/max(abs(dx)/145,abs(dy)/64))
        col=SEA if signs[i]=="+" else WARM
        p=st.enter(.56,.19*i)
        arrow(d,(x+k*dx,y+k*dy),(u-k*dx,b-k*dy),col,5,p,st.t*.7)
        with d.pose((x+u)/2,(y+b)/2,opacity=p):
            d.disc(0,0,26,INK)
            d.line(-14,0,14,0,col,5)
            if signs[i]=="+":d.line(0,-14,0,14,col,5)
            if i in v.get("lag",[]):
                with d.pose(angle=math.degrees(math.atan2(dy,dx))):
                    for j in (34,45):d.line(j,-13,j,13,col,4)
    for i,((x,y),name) in enumerate(zip(points,v["nodes"])):
        h=LILAC if st.beat%count==i else SOFT
        d.rect(x-137,y-52,274,104,d.palette.shade,50)
        d.rect(x-137,y-52,274,104,h,50,1,3)
        d.txt(x,y-3,name,42,PAPER,"center",limit=234)


def stock(d,st,v):
    title(d,v)
    steps=v["changes"]
    levels=[v["initial"]]
    for a,b in steps:levels.append(levels[-1]+a-b)
    if len(steps)==len(st.lines):
        i=st.beat
        p=st.by(i)
    else:
        t=sat((st.u-.06)/.82)*len(steps)
        i=min(len(steps)-1,int(t))
        p=t-i
    level=levels[i]+(levels[i+1]-levels[i])*ease(p/.58)
    h=346*level/max(1,max(levels))
    unit=v.get("unit","")
    d.rect(198,667,684,484,d.palette.shade,46)
    d.grad(212,1137-h,656,h,d.palette.glow,d.palette.track,36,vertical=True)
    d.rect(198,667,684,484,LILAC,46,1,5)
    d.txt(540,759,v.get("stock","存量"),41,SOFT,"center",limit=600)
    d.txt(540,930,f"{level:,.4f}".rstrip("0").rstrip(".")+unit,96,PAPER,"center",limit=600)
    d.txt(540,1070,f"第 {i+1} 期",37,PAPER,"center")
    for j,(key,default,col) in enumerate([("in","流入",SEA),("out","流出",WARM)]):
        n=steps[i][j]
        d.txt(540,491+839*j,f"{v.get(key,default)}   {n:,}{unit}",59,col,"center",limit=830)
        y=554+625*j
        arrow(d,(540,y),(540,y+86),col,6,1,st.t*.75 if n else None)


VIEWS={"focus":focus,"bars":chart,"funnel":chart,"flow":flow,"loop":loop,"stock":stock}


def custom(d,st,v,fn):
    # Preserve the whole illustrated scene, then use the free space for readable text.
    d.txt(540,377,v.get("headline") or st.part["chapter"],72,LILAC,"center",limit=920)
    with d.pose(18,628,1044/1920):
        fn(d,st,v)
