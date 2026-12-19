"""A cup, its contribution and the number needed to get back to the baseline."""
from functools import partial
import math
import skia
from ink import PAPER, LILAC, SOFT, SEA, WARM, ease, mix, sat, measure

CREAM = "#FFF2CF"
GOLD = "#FFCE5D"
INK = "#241831"
COFFEE = "#6D301D"
AMBER = "#DE8539"
RULE = "#8272B3"
FIELDS = ("price cost discount before extra after new_price unit new_unit total "
          "new_total lost added delta target trial trial_delta").split()
COUNTS = {"before", "extra", "after", "target", "trial"}


def validate(v):
    """The visual ledger must add up, including fractional break-even volumes."""
    if v.get("view") not in VIEWS:
        return
    a = v.get("values")
    if not isinstance(a, dict):
        raise ValueError("咖啡案例缺少 values")
    for k in FIELDS:
        n = a.get(k)
        if type(n) not in (int, float) or not math.isfinite(n):
            raise ValueError(f"请提供有效数值 values.{k}")
        if k in COUNTS and n != int(n):
            raise ValueError(f"杯数须为整数，请核对 values.{k}")
        if k not in COUNTS and abs(round(n,2)-n)>1e-7:
            raise ValueError(f"金额请精确到分，请核对 values.{k}")
    if (a["before"] <= 0 or a["after"] < 0 or a["trial"] < 0 or a["cost"] < 0
            or a["unit"] <= 0 or a["new_unit"] <= 0):
        raise ValueError("本例需正的原销量与单杯贡献，成本、试算和调整后杯数不能为负")
    target = -(-round(a["total"]*100)//round(a["new_unit"]*100))
    expected = dict(after=a["before"]+a["extra"], new_price=a["price"]-a["discount"],
                    unit=a["price"]-a["cost"], new_unit=a["new_price"]-a["cost"],
                    total=a["before"]*a["unit"], new_total=a["after"]*a["new_unit"],
                    lost=a["before"]*a["discount"], added=a["extra"]*a["new_unit"],
                    delta=a["new_total"]-a["total"], target=target,
                    trial_delta=a["trial"]*a["new_unit"]-a["total"])
    for key, value in expected.items():
        if abs(a[key]-value)>1e-7:
            raise ValueError(f"请核对 values.{key}，按这组数应为 {_fmt(value)}")


def _fmt(value, signed=False):
    value = round(value, 2)
    if not value:
        return "0"
    return ("+" if signed and value>0 else "") + f"{value:.2f}".rstrip("0").rstrip(".")


def _color(n):
    return SEA if n > 0 else WARM if n < 0 else GOLD


def _amount(d, x, y, value, unit, size, width, color=PAPER, signed=False):
    text = _fmt(value, signed)
    width0 = measure(text,size,True) + .09*size + measure(unit,size*.44)
    scale = min(1, width/max(1,width0))
    with d.pose(x,y,scale):
        d.txt(-width0/2,0,text,size,color,num=True)
        d.txt(width0/2,size*.181,unit,size*.44,color,"right")


def _spark(d,x,y,w,q,color):
    pulse = math.sin(math.pi*sat(q))
    if pulse > .001:
        for j in range(8):
            t = j * math.pi/4
            u,v = math.cos(t), math.sin(t)
            r = w*(.43+q*.29)
            d.line(x+u*r,y+v*r,x+u*(r+.12*w*pulse),y+v*(r+.12*w*pulse),
                   color, max(3,w*.031), pulse)


def _bean(d,x,y,k,angle):
    with d.pose(x,y,k,angle):
        d.oval(0,3,22,14,"#3D1921")
        d.oval(0,0,22,13,"#97512C")
        d.curve([(-20,1),(-4,6),(2,-9),(20,0)],"#48201D",4)
        d.arc(0,0,10,218,59,"#F4A860",2)


def _cup(d,x,y,k,t,tilt=0,steam=True):
    """Small porcelain latte cup, designed for a 330 × 250 composition."""
    with d.pose(x,y,k,tilt):
        if steam:
            for j in (-1,0,1):
                u = (t*.55+j*.23)%1
                w = 11*math.sin(3*t+2*j)
                with d.pose(j*34,-88-45*u,.88,5*j,math.sin(u*math.pi)):
                    d.curve([(0,4),(18+w,-19),(-27+w,-35),(w,-62)],CREAM,6,.58)
        d.oval(-6,94,155,26,"#1A0C26",.76)
        d.oval(-7,86,155,32,"#AC90E8")
        d.oval(-7,81,155,32,CREAM)
        d.oval(-7,81,135,22,"#D5B9F5")
        d.oval(-7,82,105,15,"#50387B")
        d.oval(-10,71,65,18,"#DDD2FF")
        d.oval(108,-7,40,38,"#5B45AA",1,23)
        d.oval(107,-10,40,38,"#E0D1FF",1,15)
        d.oval(106,-7,30,28,"#9070D8",1,6)
        body=skia.Path()
        body.moveTo(-133,-58)
        body.cubicTo(-133,23,-92,82,-12,82)
        body.cubicTo(69,82,111,22,111,-58)
        body.close()
        d.c.save()
        d.c.clipPath(body,doAntiAlias=True)
        d.grad(-135,-59,249,145,"#B692FF","#6332CB")
        d.oval(-40,-32,128,93,"#9860FE")
        d.oval(-63,-50,86,98,"#AB7DFF")
        d.curve([(-111,-36),(-111,0),(-95,25),(-76,37)],PAPER,10,.42)
        d.c.restore()
        d.oval(-11,-58,122,40,"#D7BEF5")
        d.oval(-11,-61,122,40,CREAM)
        d.oval(-11,-60,108,33,COFFEE)
        d.oval(-11,-57,104,30,"#C47940")
        d.oval(-11,-56,90,25,"#A85228")
        # Milk rosetta, drawn in the plane of the coffee.
        with d.pose(-11,-56,1,-2):
            for j in range(4):
                for side in (-1,1):
                    with d.pose((30-5*j)*side,-9+6*j,1,9*side):
                        d.oval(0,0,31-4*j,4,CREAM)
            d.line(0,-11,0,21,CREAM,4)
            d.oval(0,-14,12,5,CREAM)
        d.star(-13,23,23,CREAM)
        d.star(10,8,7,CREAM)
        _bean(d,-118,80,.85,-16)
        _bean(d,-78,97,.78,29)


def _coin(d,x,y,k,t=0,angle=0):
    with d.pose(x,y,k,angle):
        d.disc(0,6,49,"#B4511D")
        d.disc(0,3,49,AMBER)
        d.disc(0,0,49,GOLD)
        d.disc(0,0,45,"#FFE69D")
        d.disc(0,0,39,"#CF6720")
        d.disc(1,2,37,"#FFB636")
        d.arc(0,0,45,192+12*math.sin(t),81,CREAM,6)
        for sign in (-1,1):
            d.line(0,-2,sign*14,-19,"#9E481D",6)
        d.line(0,-2,0,23,"#9E481D",6)
        for y0 in (0,11):
            d.line(-14,y0,14,y0,"#9E481D",6)
        d.star(34,-33,7+2*math.cos(4*t),CREAM)


def _stack(d,x,y,k,t):
    with d.pose(x,y,k):
        for i in range(4):
            x0,y0 = -20+3*math.cos(i*3),36-21*i
            d.rect(x0-64,y0,128,17,"#DE7926",4)
            d.oval(x0,y0+12,64,15,"#DE7926")
            for j in range(-4,5):
                d.line(x0+j*12,y0+3,x0+j*12,y0+19-j*j*.34,GOLD,3)
            d.oval(x0,y0,64,16,"#FFF193")
            d.oval(x0,y0,55,11,"#FFBF43")
        _coin(d,37,25,1.13,t,12)
        d.star(44,-53,13+4*math.cos(t*3),CREAM)


def emblem(d,kind,x,y,size,t=0):
    with d.pose(x,y,size/440):
        d.glow(0,0,220,d.key,.48)
        _cup(d,-14,14,1.12,t,-8)
        _coin(d,124,89,1.14,t,11)
        _coin(d,101,-106,.69,t,-23)
        d.star(-151,-111,21,CREAM)


def _arrow(d,x,y,span,dy,q,c):
    a = span/2
    d.line(x-a,y,x+a,y,d.palette.track,5)
    d.disc(x-a,y,7,c)
    angle=math.degrees(math.atan2(dy,span))
    n=math.hypot(dy,span)*q
    with d.pose(x-a,y,1,angle):
        tip = min(30,n*.46)
        d.line(0,0,max(0,n-tip*.51),0,c,10)
        d.poly([(n,0),(n-tip,-tip*.64),(n-tip,tip*.64)],c)


def _hook(d,st,v,vertical):
    a,t = v["values"],st.t
    for i,(first,last,change,unit) in enumerate((
            (a["before"],a["after"],a["extra"],"杯"),
            (a["total"],a["new_total"],a["delta"],"元"))):
        sign=(change>0)-(change<0)
        q=ease((t-i*.33)/.76)
        end=ease((t-.77-i*.51)/.42)
        c=_color(change)
        if vertical:
            x0,x1,mid,width=229,832,534,337
            y=(531,1125)[i]
            tip= -sign*82
            if not i:
                _cup(d,540,341,.86,t)
            else:
                _stack(d,540,820,1.08,t)
                d.txt(540,969,"贡献毛利",52,CREAM,"center")
        else:
            x0,x1,mid,width=578,1172,867,377
            y=(331,665)[i]
            tip= -sign*84
            if not i:
                _cup(d,247,318,.91,t)
            else:
                _stack(d,247,604,1.29,t)
                d.txt(247,771,"贡献毛利",46,CREAM,"center")
        _amount(d,x0,y,first,unit,142,width,PAPER)
        _arrow(d,mid,y,189,tip,.38+.62*q,c)
        with d.pose(x1,y+(.38+.62*q)*tip,.9+.1*q+.07*math.sin(q*math.pi)):
            _amount(d,0,0,last,unit,151,width,c)
        if vertical and not i:
            continue
        rx,ry=(540,1354) if vertical else (1617,y+tip*.25)
        scale=1+.15*math.sin(end*math.pi)
        with d.pose(rx,ry+18*(1-end),scale,opacity=end):
            d.glow(0,0,260,c,.18 if i else .08)
            _amount(d,0,0,change,unit,187 if i else 137,550 if vertical else 386,c,True)
            if i:
                d.curve([(-138,102),(-81,80),(29,82),(143,93)],c,8,.9)
                _spark(d,0,0,253,end,CREAM)



def _split(d,st,v,vertical):
    a,t=v["values"],st.t
    first = st.hit(0,.53)
    drop = st.hit(1,.74)
    reveal = st.hit(2,.5)
    width = max(a["price"],a["new_price"])
    if vertical:
        price_x,x,span,top,gap = 179,332,679,773,354
        _cup(d,539,378,1.27,t,-5*math.sin(math.pi*drop))
    else:
        price_x,x,span,top,gap = 621,817,944,385,333
        _cup(d,289,507,1.22,t,-5*math.sin(math.pi*drop))
    # Numbers have fixed columns. The two coloured portions below use the same yuan scale.
    k = span/width
    cost_w = k*a["cost"]
    head = top-143
    fixed = x+max(span*.207,min(span*.705,cost_w*.5))
    contribution = x+min(span*.788,max(span*.55,(cost_w+span)*.5))
    for pos,s in [(price_x,"售价"),(fixed,"变动成本"),(contribution,"单杯贡献")]:
        d.txt(pos,head,s,47 if vertical else 48,SOFT,"center",limit=span*.36)
    y_one=top+87
    # Both the left edge and the cost divider stay put while price changes.
    for xx in (x+cost_w, x+span):
        for j in range(1,12):
            u=y_one+20+j*(gap-34)/12
            d.line(xx,u,xx,u+7,RULE,3,.55*drop)
    for i in (0,1):
        p=drop if i else 1
        y=top+i*(gap+53*(1-p))
        price=a["new_price"] if i else a["price"]
        margin=mix(a["unit"],a["new_unit"],drop*i)
        q=(1 if i else first)
        c=GOLD if i else LILAC
        with d.pose(opacity=p):
            _amount(d,price_x,y,price,"元",105,226)
            with d.pose(opacity=first):
                _amount(d,fixed,y,a["cost"],"元",102,span*.34,SOFT)
            with d.pose(contribution,y,1+.15*math.sin(math.pi*reveal)*i,
                        opacity=reveal if i else first):
                _amount(d,0,0,margin,"元",116,span*.33,c)
            d.rect(x,y+65,span,45,d.palette.track,8,.48)
            d.rect(x,y+65,cost_w*q,45,"#8C88AD",8)
            d.grad(x+cost_w,y+65,k*margin*q,45,d.blend(c,INK,.21),c,8)
            d.line(x+cost_w,y+58,x+cost_w,y+117,PAPER,4,q)
    diff = -a["discount"]
    if diff:
        # Removed piece of the bar drops into the gap, without moving the cost side.
        length=abs(diff)*k*drop
        x0=x+span-length
        direction=1 if diff<0 else -1
        y0=top+gap-114+15*(1-drop)*direction
        with d.pose(opacity=drop):
            d.rect(x0,y0,length,36,_color(diff),7)
            _amount(d,x+span-101,y0-60,diff,"元",70,210,_color(diff),True)


def _ledger(d,cx,y,length,left,right,in1,in2,cancel,t):
    """Coin pairs travel equal distances before disappearing at zero."""
    same = left*right > 0
    common = min(abs(left),abs(right)) if left*right<0 else 0
    maximum = abs(left)+abs(right) if same else max(abs(left),abs(right))
    pixels = length/max(.01,maximum)
    d.line(cx-length,y,cx+length,y,d.palette.track,6)
    d.line(cx,y-78,cx,y+78,CREAM,5,.76)
    cents = math.gcd(round(abs(left)*100),round(abs(right)*100))
    # Only show countable coins if every whole coin has the same value on both sides.
    slots = round(maximum*100/cents) if cents else 0
    for j,(amount,entered) in enumerate(((left,in1),(right,in2))):
        if amount == 0:
            continue
        sign = 1 if amount>0 else -1
        unit = _color(amount)
        start = abs(left)*in1 if j and same else 0
        remaining = max(0,abs(amount)*entered-common*cancel)
        here = cx+sign*start*pixels
        end = here+sign*remaining*pixels
        d.rect(min(here,end),y-16,abs(here-end),32,unit,10,.88)
        if 1<=slots<=9 and length/slots>=49:
            stride=pixels*cents/100
            count=round(abs(amount)*100/cents)
            for i in range(count):
                pos = (i+.5)*stride-common*cancel*pixels
                visible = ease((pos/stride)*2) * ease((entered*count-i)*1.4)
                if visible<=0:
                    continue
                x=here+sign*pos
                k=min(1.08,stride/119)*visible
                d.disc(x,y,58*k,unit)
                _coin(d,x,y,k,t,sign*10-15*sign*cancel)
        elif entered and remaining:
            k=min(1,remaining*pixels/110)
            _coin(d,end-sign*52*k,y,k,t,sign*10)
    if common:
        _spark(d,cx,y,151,cancel,GOLD)
    d.signal(cx,y,8,CREAM)


def _bridge(d,st,v,vertical):
    a = v["values"]
    first,second,cancel = st.hit(0,.69),st.hit(1,.65),st.hit(2,.86)
    if vertical:
        cx,mid,spread,top,ledger,extent,bottom = 540,266,532,364,875,441,1230
    else:
        cx,mid,spread,top,ledger,extent,bottom = 960,544,832,215,542,733,762
    amounts = -a["lost"],a["added"]
    # Keep both source values visible after cancellation so the viewer can check the sum.
    for i,(amount,q) in enumerate(zip(amounts,(first,second))):
        x=mid+spread*i
        label = f"原来 {a['before']:.0f} 杯" if not i else (
            ("多卖 " if a["extra"]>=0 else "少卖 ")+f"{abs(a['extra']):.0f} 杯")
        mult=abs(a["discount"]) if not i else a["new_unit"]
        with d.pose(opacity=1 if i==0 else st.at(1,.24)):
            _cup(d,x-169 if not vertical else x,top-6 if not vertical else top-96,
                 .345 if not vertical else .45,st.t,steam=False)
            d.txt(x+(40 if not vertical else 0),top,label,54,PAPER,"center",limit=353)
            with d.pose(opacity=q):
                label = "每杯贡献 " if i else ("每杯少 " if amount<0 else "每杯多 " if amount>0 else "每杯相差 ")
                d.txt(x,top+73,label+_fmt(mult)+" 元",37,SOFT,"center",limit=331)
                _amount(d,x,top+(235 if vertical else 176),amount,"元",
                        150 if vertical else 140,422 if vertical else 502,_color(amount),True)
    _ledger(d,cx,ledger,extent,*amounts,first,second,cancel,st.t)
    q=ease((cancel-.45)/.54)
    with d.pose(cx,bottom,1+.13*math.sin(q*math.pi),opacity=q):
        c=_color(a["delta"])
        d.glow(0,0,256,c,.19)
        _amount(d,0,0,a["delta"],"元",195 if vertical else 159,575,c,True)
        if not a["delta"]:
            d.txt(0,-125,"持平",38,GOLD,"center")


def _target(d,st,v,vertical):
    a = v["values"]
    settle=st.hit(0,.42)
    first=st.hit(1,1.03)
    second=st.hit(2,.8)
    cursor=mix(mix(a["after"],a["target"],first),a["trial"],second)
    actual=round(cursor)
    goal = a["total"]/a["new_unit"]
    reach = max(1,*(abs(a[k]-goal) for k in ("after","target","trial")))
    exact = abs(a["target"]*a["new_unit"]-a["total"])<1e-7
    change = round(actual*a["new_unit"]-a["total"],2)
    if vertical:
        center,run,track,number,amount,icon = 540,278,825,350,1285,1.16
    else:
        center,run,track,number,amount,icon = 960,611,543,216,775,.79
    k = run/reach
    x = center+(cursor-goal)*k
    color=_color(change)
    # The old total is the zero of this ruler. It never moves with the cup.
    d.line(center-run-71,track,center+run+71,track,d.palette.track,9)
    if k>=14:
        for j in range(math.ceil(goal-reach),math.floor(goal+reach)+1):
            if j>=0:
                u=center+(j-goal)*k
                d.line(u,track-9,u,track+9,RULE,4)
    d.line(center,track-47,center,track+38,GOLD,5)
    d.line(center,track,x,track,color,10)
    d.signal(x,track,12,color)
    _spark(d,center,track,129,first,GOLD)
    # Lift the cup above its own tick; keep all numbers attached to the visible cup.
    lift = 21*math.sin(math.pi*first) + 29*math.sin(math.pi*second)
    _cup(d,x,track-157*icon-lift,icon,st.t,-7*math.sin(math.pi*second),steam=False)
    _amount(d,x,number,actual,"杯",149 if vertical else 123,451 if vertical else 491,PAPER)
    label = f"{a['target']:.0f} 杯追平" if exact else f"至少 {a['target']:.0f} 杯"
    label += "  " + _fmt(a["total"]) + " 元"
    d.txt(center,track+(135 if vertical else 95),label,58 if vertical else 51,GOLD,
          "center",limit=886)
    with d.pose(center,amount,1+.08*math.sin(math.pi*second),opacity=settle):
        d.glow(0,0,266,color,.16)
        if change:
            _amount(d,0,0,change,"元",191 if vertical else 151,606,color,True)
        else:
            d.txt(0,0,"刚好追平",105 if vertical else 86,color,"center")


_SHOTS = {"margin_hook":_hook,"margin_cup":_split,"margin_bridge":_bridge,"margin_target":_target}
VIEWS = {key:partial(fn,vertical=False) for key,fn in _SHOTS.items()}
PORTRAIT_VIEWS = {key:partial(fn,vertical=True) for key,fn in _SHOTS.items()}
