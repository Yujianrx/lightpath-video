"""Reusable explanatory shots. Geometry and values come from the same records."""
import math
from ink import *

def validate(v):
    kind=v["view"]
    if kind=="cafe":
        import cafestory
        cafestory.validate(v)
    if kind=="trace":
        import ember
        ember.validate(v)
    if kind=="rope":
        import geometry
        geometry.validate(v)
    count=lambda k,a,b: isinstance(v.get(k),list) and a<=len(v[k])<=b
    finite=lambda z: isinstance(z,(int,float)) and not isinstance(z,bool) and math.isfinite(z)
    if kind in ("bars","flow","stock","funnel","loop","focus") and not str(v.get("headline") or "").strip():
        raise ValueError(f"{kind} 需要 headline")
    if kind=="loop":
        if not count("nodes",3,6) or len(v.get("signs",""))!=len(v["nodes"]) or any(s not in "+-" for s in v["signs"]): raise ValueError("loop 需要 3–6 个节点及等量的 + 或 -")
        if any(type(j)!=int or not 0<=j<len(v["nodes"]) for j in v.get("lag",[])): raise ValueError("延迟边序号从 0 开始，不能超出节点数量")
    if kind in ("bars","funnel"):
        if not count("rows",2,5):raise ValueError("需提供 2–5 行数据")
        vals=[val for name,val in v["rows"]]
        if any(not finite(x) for x in vals):raise ValueError("图表数据须为有限数值，不含单位或逗号")
        if kind=="funnel" and (not vals[0]>0 or min(vals)<0 or vals!=sorted(vals,reverse=True)):raise ValueError("同一批用户的转化人数必须非负且不递增")
    if kind=="flow" and not count("nodes",2,5): raise ValueError("flow 需要 2–5 个节点")
    if kind=="stock":
        if not count("changes",1,8):raise ValueError("stock 需要 1–8 个时期的流入和流出")
        balance=v["initial"]
        if not finite(balance) or balance<0:raise ValueError("期初数必须是非负数值")
        for a,b in v["changes"]:
            if not finite(a) or not finite(b):raise ValueError("流量必须是有限数值")
            balance+=a-b
            if min(balance,a,b)<0: raise ValueError("存量或流量出现负数")
    if kind in ("flow","loop") and any(not isinstance(txt,str) or not txt.strip() for txt in v["nodes"]):
        raise ValueError("节点必须是非空文字")

def arrow(d,a,b,h=PAPER,w=4,q=1,flow=None):
    x,y=a;dx=b[0]-x;dy=b[1]-y
    theta=math.degrees(math.atan2(dy,dx))
    length=math.hypot(dx,dy)*sat(q)
    if length<2:return
    with d.pose(x,y,1,theta):
        d.line(0,0,max(1,length-6),0,h,w,.7)
        tip=min(length,17)
        d.poly([(length,0),(length-tip,-tip*.52),(length-tip,tip*.52)],h)
        if flow is not None: d.signal(length*(flow%1),0,7,h)

def heading(d,st,v):
    d.txt(114,185+23*(1-st.enter()),v.get("headline",""),66,limit=1660)
    d.rect(118,253,105*st.enter(),6,d.key,4)
    
def appear(st,k):
    return st.hit(k,.52,0,-.19) if k<len(st.lines) else st.enter(.6,.25*k)

def focus(d,st,v):
    p=st.enter(.7)
    d.glow(960,445,528,d.key,.24)
    badge(d,960,295,1.56+st.u*.12,st.t*.83)
    d.txt(960,483+40*(1-p),v["headline"],119,PAPER,"center",p,limit=1640)
    reveal=st.hit(0,.4) if "hit" in st.lines[0] else st.enter(.5,.45)
    d.txt(960,643,v.get("detail",""),55,LILAC,"center",reveal,limit=1610)

def bars(d,st,v):
    heading(d,st,v)
    rows=v["rows"];unit=v.get("unit","")
    vals=[float(val) for _,val in rows]
    lo=min(0,min(vals));hi=max(0,max(vals));k=1040/(hi-lo or 1)
    zero=486-lo*k;step=545/len(rows)
    d.line(zero,305,zero,850,SOFT,2,.55)
    for j,(name,val) in enumerate(rows):
        y=307+step*(j+.5);p=appear(st,j)
        col=WARM if val<0 else (SEA if j==len(rows)-1 else LILAC)
        length=val*k*p
        d.txt(108,y,name,41,limit=317)
        d.grad(min(zero,zero+length),y-30,abs(length),60,d.blend(INK,col,.56),col,8)
        d.txt(1810,y,f"{val:,}"+unit,51,col,"right",p,limit=259)
        
def funnel(d,st,v):
    heading(d,st,v)
    rows=v["rows"];first=rows[0][1];step=562/len(rows)
    for i,(name,n) in enumerate(rows):
        y=288+(i+.5)*step;p=appear(st,i)
        width=925*n/first*p
        col=d.blend(LILAC,SEA,i/(len(rows)-1))
        d.txt(115,y,name,44,limit=335)
        d.rect(490,y-31,925,62,"#191929",7)
        d.grad(490,y-31,width,62,d.blend(INK,col,.5),col,7)
        d.txt(1470,y,f"{n:,}",45,PAPER,a=p,limit=176)
        rate="—" if i==0 or not rows[i-1][1] else f"{100*n/rows[i-1][1]:.1f}%"
        d.txt(1805,y,rate,39,col,"right",p,limit=154)
    d.txt(1805,249,"上步转化率",29,SOFT,"right")
    
def flow(d,st,v):
    heading(d,st,v);nodes=v["nodes"];dx=1680/len(nodes)
    for i,label in enumerate(nodes):
        x=120+dx*(i+.5);t=appear(st,i);h=SEA if i==len(nodes)-1 else LILAC
        if i:
            if d.palette is themes.THEMES["ember"]:
                import ember
                ember.light(d,(x-dx+79,486),(x-79,486),t,d.key,-27)
            else:
                arrow(d,(x-dx+79,486),(x-79,486),d.key,4,t,st.t*.74)
        d.glow(x,486,165,h,.32*t)
        d.disc(x,486,67,INK,1)
        d.arc(x,486,67,-90,t*360,h,5)
        d.txt(x,481,str(i+1).zfill(2),58,PAPER,"center",t,True)
        d.txt(x,644,label,44,PAPER,"center",t,limit=dx-27)

def loop(d,st,v):
    names=v["nodes"];count=len(names);sgn=v["signs"]
    center=(960,490)
    pts=[(960+620*math.sin(i*2*math.pi/count),490-291*math.cos(i*2*math.pi/count)) for i in range(count)]
    d.glow(*center,380,d.key,.21)
    d.txt(960,451,v.get("headline",""),59,PAPER,"center",limit=620 if count>3 else 465)
    d.txt(960,544,"强化回路" if sgn.count("-")%2==0 else "调节回路",36,LILAC,"center")
    for i,(x,y) in enumerate(pts):
        u,b=pts[(i+1)%count];dx=u-x;dy=b-y
        f=min(.38,1/max(abs(dx)/170,abs(dy)/62));p=st.enter(.62,.22*i+.32)
        h=SEA if sgn[i]=="+" else WARM
        arrow(d,(x+f*dx,y+f*dy),(u-f*dx,b-f*dy),h,4,p,st.t*.59)
        mid=((x+u)/2,(y+b)/2)
        with d.pose(*mid,opacity=p):
            d.disc(0,0,25,INK);d.line(-13,0,13,0,h,4)
            if sgn[i]=="+":d.line(0,-13,0,13,h,4)
            if i in v.get("lag",[]):
                offset=53/math.hypot(dx,dy)
                with d.pose(dx*offset,dy*offset,1,math.degrees(math.atan2(dy,dx))):
                    for z in (-6,6):d.line(z,-15,z,15,h,4)
    for i,(name,(x,y)) in enumerate(zip(names,pts)):
        hot=st.beat<0 or i==st.beat%count
        with d.pose(x,y,opacity=st.enter(.45,.22*i)):
            if hot:d.glow(0,0,177,d.key,.53)
            d.rect(-152,-52,304,104,"#27194A" if hot else "#111323",50)
            d.rect(-152,-52,304,104,LILAC if hot else SOFT,50,1,3)
            d.txt(0,-2,name,41,PAPER,"center",limit=264)
    
def stock(d,st,v):
    heading(d,st,v)
    balance=[v["initial"]];series=v["changes"];unit=v.get("unit","")
    for a,b in series:balance.append(balance[-1]+a-b)
    scale=322/max(1,max(balance))
    if len(st.lines)==len(series):
        key=st.beat
        progress=st.by(key)
    else:
        p=sat((st.u-.06)/.82)*len(series)
        key=min(len(series)-1,int(p));progress=p-key
    a,b=series[key];level=mix(balance[key],balance[key+1],ease(progress/.58))
    d.rect(610,347,700,434,"#101328",42)
    d.grad(628,763-scale*level,664,scale*level,"#875BEA","#2E206C",25,vertical=True)
    d.rect(610,347,700,434,LILAC,42,1,4)
    d.txt(960,419,v.get("stock","存量"),34,SOFT,"center")
    precision=max((len(str(num).split(".")[1]) if "." in str(num) else 0 for num in [v["initial"]]+[n for ab in series for n in ab]),default=0)
    d.txt(960,550,f"{level:,.{min(4,precision)}f}"+unit,98,PAPER,"center",limit=614)
    d.txt(960,824,f"第 {key+1} 期",32,SOFT,"center")
    for i,(x,tit,num,col) in enumerate([(304,v.get("in","流入"),a,SEA),(1616,v.get("out","流出"),b,WARM)]):
        d.txt(x,418,tit,42,PAPER,"center",limit=385)
        d.txt(x,527,f"{num:,}"+unit,56,col,"center",limit=390)
        arrow(d,(x-143,637),(x+143,637),col,7,1,st.t*.74 if num>0 else None)

VIEWS={"bars":bars,"flow":flow,"loop":loop,"funnel":funnel,"stock":stock,"focus":focus}
