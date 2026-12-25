"""A continuous set, four shot sizes and a cash register tied to spoken cues."""
import math
import skia
from ink import sat, mix, ease
from kinetics import cue, travel, stamp, contact
import creamcat
import sunnycafe as cafeset
import catlatte

INK="#492817"
PAPER="#FFFBEC"
HONEY="#FFA32C"
GREEN="#074F45"
MINT="#077562"
RED="#AD4233"


def validate(v):
    shot=v.get("shot")
    if shot not in ("offer","add","regular","threshold"):
        raise ValueError("cafe 应指定 offer、add、regular 或 threshold")
    if v.get("framing","counter") not in ("counter","macro"):
        raise ValueError("cafe 取景请选 counter 或 macro")
    if not creamcat.PACK.is_file():
        raise ValueError("请随光迹安装 assets/creamcat.zip 动作库")
    if not isinstance(v.get("headline"),str) or not v["headline"].strip():
        raise ValueError("cafe 需要标题")
    lines=v.get("lines",[])
    if len(lines)!=2 or not all(isinstance(li,dict) for li in lines):
        raise ValueError("cafe 每镜需要两条带动作的旁白")
    for i,li in enumerate(lines):
        names=(("factor",),("answer",)) if shot=="offer" else ((),("factor","answer"))
        if shot in ("offer","threshold"):
            if any(key not in li.get("beats",{}) for key in names[i]):
                raise ValueError("cafe 的落杯与结算需要 factor 和 answer 节拍")
        elif not li.get("sync"):
            raise ValueError("cafe 的小票需要两处 sync")
    a=v.get("values")
    keys="price cost half paid regular gain loss needed total".split()
    if not isinstance(a,dict) or any(type(a.get(k)) not in (int,float) or not 0<=a[k]<=20000 or int(a[k])!=a[k] for k in keys):
        raise ValueError("cafe 需要原价、成本及完整的整数试算数据")
    p,c=int(a["price"]),int(a["cost"])
    half=p//2
    gain=half-c
    if not 0<p<=10000 or p%2 or gain<=0:
        raise ValueError("cafe 原价须为正偶数，半价应高于变动成本")
    need=(half+gain-1)//gain
    if [a[k] for k in keys[2:]]!=[half,p+half,2*p,gain,half,need,need*gain]:
        raise ValueError("cafe 金额与原价、成本不一致，请重新试算")


def _cup(d,x,y,k,t,variant,dt=4):
    height,energy=contact(dt)
    with d.pose(x,y,k):
        for i in range(4):
            d.oval(12,-3,137+10*i,22+4*i,"#8B4622",(.19-.039*i)*(1-.78*height))
        if energy>.04:
            d.oval(0,-16,140+90*(1-energy),30+16*(1-energy),HONEY,energy*.93,4*energy)
        catlatte.draw(d,0,-183*height,1,t,variant=variant,impact=energy)
        if energy>.025:
            for j in range(5):
                dy=-(65+j*21)*math.sin((1-energy)*2.4)
                dx=(-1)**j*(129+(1-energy)*(56+8*j))
                d.star(dx,dy,energy*(16+j),PAPER,energy)


def _tag(d,x,y,value,bargain,time):
    k,a=stamp(time)
    with d.pose(x,y,k,-4 if bargain else 2,a):
        d.rect(-114,-40,228,94,"#913B0A",44,.48)
        h=HONEY if bargain else PAPER
        d.rect(-114,-47,228,94,h,44)
        d.rect(-114,-47,228,94,INK,44,.9,4)
        d.txt(0,-3,f"{value} 元",61,INK,"center",limit=173)


def _heading(d,v,y=229,x=540,limit=915):
    s=v["headline"]
    d.txt(x+2,y+6,s,86,PAPER,"center",limit=limit)
    d.txt(x,y,s,86,INK,"center",limit=limit)
    if v["shot"]=="offer" and s=="第二杯半价":
        d.txt(x+129,y,"半价",86,"#BC3D18","center")


def _paper(d,w,h):
    # Serrated thermal paper, a folded edge and brass ink.
    pts=[(-w/2,-h/2),(w/2,-h/2)]
    m=round(w/14)*2
    pts.extend((w/2-j*w/m,h/2-8*(j%2)) for j in range(m+1))
    for i in (3,2,1):
        d.rect(-w/2+i*3,-h/2+i*8,w,h-6,"#974A1C",10,.12)
    d.poly(pts,PAPER)
    d.grad(-w/2,-h/2,w,17,"#D5AA67","#FFFBE5",vertical=True)
    d.rect(-w/2,-h/2+17,w,5,"#E0BB83")
    d.line(-w*.38,-h/2+42,-28,-h/2+42,"#C19453",2)
    d.star(0,-h/2+42,13,"#BF7929")
    d.line(28,-h/2+42,w*.38,-h/2+42,"#C19453",2)


def _offer(d,st,a,wide):
    t=st.n/30
    drop=cue(st,0,"factor")
    pay=cue(st,1,"answer")
    u=ease((drop+.56)/.56)
    x1=339-30*u
    x2=767+482*(1-u)
    _cup(d,x1,1163,1.03,t,0)
    _cup(d,x2,1163,1.03,t,1,drop)
    if wide:
        return
    _tag(d,x1,1192,a["price"],False,4)
    _tag(d,x2,1192,a["half"],True,drop+.01)
    for x in (x1,x2):
        travel(d,(x,1238),(540,1335),sat(1+pay/.55),HONEY,31)
    p=ease(1+pay/.35)
    with d.pose(540,1350+61*(1-p),.88+.12*p,-2*(1-p),p):
        _paper(d,529,168)
        d.txt(-173,13,"实收",55,GREEN)
        d.txt(176,9,f'{a["paid"]} 元',74,INK,"right",limit=219)


def _receipt(d,st,a,reg,x,y,k=1):
    dt=cue(st,0)
    result=cue(st,1)
    p=ease(st.t/.58) if reg else ease((st.t-.48)/.4)
    inspect=st.at(1,.91,-.1)
    tilt=(-1 if reg else 1)*(5-3*inspect)+10*(1-p)+math.sin(3*st.t)*.38
    with d.pose(x+(1-p)*(-445 if reg else 445),y+99*(1-p)-30*inspect,
                k*(.89+.19*inspect),tilt,p):
        _paper(d,465,575)
        d.txt(0,-191,"同样两杯" if reg else "多卖一杯",46,GREEN,"center")
        d.line(-188,-143,188,-143,GREEN,3)
        for r in (0,1):
            sec=(st.since(1) if r else dt) if reg else (dt if r else st.since(0)-.33)
            appear=ease(1+sec/.24)
            price=(a["regular"],a["paid"])[r] if reg else (a["half"],a["cost"])[r]
            label=("原价","实收")[r] if reg else ("加收","成本")[r]
            value=str(price) if reg else ("+" if r==0 else "−")+str(price)
            with d.pose(0,-80+111*r+20*(1-appear),opacity=appear):
                d.txt(-177,0,label,47,INK)
                d.txt(176,-4,value,70,INK,"right",limit=225)
        if reg:
            p=ease((st.since(1)+.28)/.31)
            d.line(50,-56,50+144*p,-56-44*p,RED,7,p)
        for j in range(16):
            d.line(-185+24*j,96,-174+24*j,96,"#8D7047",3)
        color=RED if reg else GREEN
        travel(d,(143,67),(0,179),sat(1+result/.42),HONEY,61)
        scale,alpha=stamp(result)
        with d.pose(0,182,scale,-5 if not reg else 5,alpha):
            d.rect(-183,-66,366,132,color,14,1,6)
            d.rect(-174,-57,348,114,color,9,.6,2)
            s=("−"+str(a["loss"])) if reg else ("+"+str(a["gain"]))
            d.txt(0,-5,s+" 元",80,color,"center",limit=313)


def _orders(d,st,a,reg,wide):
    t=st.n/30
    if reg:
        _cup(d,595,1096,.89,t,0)
        _cup(d,845,1230,1.08,t,1)
    else:
        # The little glass is the original order, the close-up is the extra.
        p=ease((st.t-.12)/.57)
        _cup(d,180,1050,.75,t,0)
        # Enter from the side, below eye level. Keep the actor visible.
        _cup(d,379+955*(1-p),1245,(.84+.33*p),t,1,st.t-.69)
    if not wide:
        _receipt(d,st,a,reg,293 if reg else 791,1095)


def _coin(d,x,y,r,dt,value):
    if dt<-.42:
        return
    p=ease((dt+.42)/.42)
    height,energy=contact(dt,.42)
    with d.pose(x+50*(1-p),y-height*291,r/101,20*(1-p),ease(p*2.4)):
        d.oval(4,109,114,17,"#09131B",.5*p)
        d.c.scale(.98-.73*math.sin(p*math.pi)**2,1)
        d.disc(0,8,101,"#964A23")
        d.disc(0,0,101,"#FFE49A")
        d.disc(0,0,96,"#CB6C23")
        d.disc(0,0,91,HONEY)
        d.arc(0,0,85,191,115,"#FFF4CB",6)
        d.arc(0,0,86,15,107,"#E2892B",6)
        d.star(0,-58,13,PAPER)
        d.txt(0,0,"+"+str(value),70,"#70370E","center",limit=154)
        d.star(0,65,7,"#A35112")
        d.star(-71,-65,10+19*energy,PAPER)


def _settle(d,st,a,wide):
    # Compress long runs of identical transactions into one carried subtotal.
    # Even for a one-order break-even there is exactly one coin.
    n=a["needed"]
    last=cue(st,1,"factor")
    answer=cue(st,1,"answer")
    first=st.lines[0]["start"]/30
    span=st.n/30-last-first
    count=min(n,5)
    values=[(n-count+1)*a["gain"]]+[a["gain"]]*(count-1)
    total=0
    for j,value in enumerate(values):
        dt=last+max(0,span-.68)*(count-1-j)/max(1,count-1)
        pitch=min(258,934/count)
        x=540+(j-(count-1)/2)*pitch
        _coin(d,x,1020,min(98,pitch*.425),dt,value)
        total+=value*ease((dt+.08)/.25)
    x0,w=145,790
    y=1222
    stop=x0+w*a["loss"]/a["total"]
    d.rect(x0-6,y-6,w+12,44,INK,18)
    d.rect(x0,y,w,32,"#F4DEBB",16)
    reach=x0+w*min(total/a["total"],1)
    d.grad(x0,y,reach-x0,32,HONEY,MINT if total>=a["loss"] else HONEY,15)
    d.line(stop,y-24,stop,y+51,INK,5)
    d.txt(stop,y-60,f'{a["loss"]} 元',42,INK,"center",limit=188)
    d.glow(reach,y+15,69,HONEY,.6)
    d.star(reach,y+15,18,PAPER)
    if not wide:
        k,alpha=stamp(last)
        with d.pose(540,1360,k,opacity=alpha):
            d.txt(-26,0,f"至少 {n} 单",68,INK,"right",limit=376)
            p=ease(1+answer/.26)
            d.txt(17,12*(1-p),f'共多留 {a["total"]} 元',63,MINT,"left",p,limit=433)


def _set(d,st,v,wide=False):
    t=st.n/30
    a={key:int(v["values"][key]) for key in ("price","half","cost","regular","paid","gain","loss","needed","total")}
    shot=v["shot"]
    n=st.n-st.part["start"]
    span=st.part["end"]-st.part["start"]
    drift=ease(st.u)
    def mark(seconds):
        return n-round(30*seconds)
    if shot=="offer":
        drop=cue(st,0,"factor")
        close=v.get("framing")=="macro"
        k=1+.035*drift+(.18*(1-st.enter(1.2)) if close else 0)
        x,y,width=518-32*(1-st.enter(.75)),609,869
        actions=[(mark(drop),"right"),(mark(cue(st,1,"answer"))+20,"wonder")]
    elif shot=="threshold":
        k=1.05-.05*drift
        x,y,width=512,601,887
        actions=[(41,"wonder"),(mark(cue(st,1,"factor"))+4,"happy"),
                 (mark(cue(st,1,"answer"))+31,"right")]
    else:
        reg=shot=="regular"
        k=1.025+.039*(1-drift)
        x,y,width=(681 if reg else 361),599,811
        x+=(1 if reg else -1)*36*(1-st.enter(.65))
        actions=[(mark(cue(st,0)),"left" if reg else "right"),
                 (mark(cue(st,1)),"wonder" if reg else "happy")]
    # Distant planes travel more slowly. The glasses and receipts remain legible.
    with d.pose(540+(540-x)*.11,840,1+(k-1)*.48):
        d.c.translate(-540,-840)
        cafeset.room(d,t)
    with d.pose(540,840,k):
        d.c.translate(-540,-840)
        creamcat.draw(d,x,y,width,creamcat.performance(n,actions,span))
        cafeset.counter(d,t)
    if shot=="offer":
        _offer(d,st,a,wide)
    elif shot=="threshold":
        _settle(d,st,a,wide)
    else:
        _orders(d,st,a,shot=="regular",wide)


def portrait(d,st,v):
    _set(d,st,v)
    _heading(d,v)


def landscape(d,st,v):
    with d.pose(88,117,.67):
        d.c.clipRect(skia.Rect.MakeXYWH(0,0,1080,1098))
        with d.pose(0,-226):
            _set(d,st,v,True)
    a=v["values"]
    shot=v["shot"]
    _heading(d,v,232,1320,894)
    if shot in ("regular","add"):
        _receipt(d,st,a,shot=="regular",1320,574,.83)
    elif shot=="offer":
        _tag(d,1119,439,a["price"],False,4)
        _tag(d,1507,439,a["half"],True,cue(st,0,"factor"))
        with d.pose(1320,665,opacity=st.beat_at(1,"answer",.24,-.24)):
            _paper(d,542,190)
            d.txt(0,12,f'实收 {a["paid"]} 元',74,INK,"center",limit=464)
    else:
        d.txt(1320,454,f'至少 {a["needed"]} 单',102,INK,"center",st.beat_at(1,"factor",.24,-.24),limit=806)
        d.txt(1320,661,f'共多留 {a["total"]} 元',92,MINT,"center",st.beat_at(1,"answer",.24,-.24),limit=835)


def cover(d,x,y,size):
    with d.pose(x,y,size/806):
        creamcat.draw(d,-43,-166,1070,64)
        _cup(d,-250,387,1.04,.34,0)
        _cup(d,229,402,1.09,.34,1)


def farewell(d,f,portrait,label):
    x,y=(540,792) if portrait else (960,321)
    width=(972 if portrait else 656)*(.93+.07*ease(f/9))
    d.oval(x,y+width*.55,width*.24,width*.03,"#B4794F",.22)
    index=creamcat.performance(f,[(25,"happy")],66)
    creamcat.draw(d,x,y,width,index)
    d.txt(x,y+width*.70,label,66,INK,"center",ease(f/12),limit=937)


VIEWS={"cafe":landscape}
PORTRAIT_VIEWS={"cafe":portrait}
