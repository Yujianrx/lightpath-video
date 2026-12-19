"""Original, data-driven shots for cohort rates and a two-product order mix.

The opening pair share their subject with the cover. Time comes from the
current frame or a spoken word, never from the previous rendered frame.
"""
from functools import partial
from math import ceil, cos, gcd, pi, sin

from ink import INK, PAPER, LILAC, SOFT, SEA, WARM, ease, mix, sat

GOLD = "#FFCF60"
CREAM = "#FFF4D8"
SKIN = "#FFB382"
NAVY = "#211932"
PLUM = "#583175"
CORAL = "#FF795A"
GREEN = "#66D091"


def validate(v):
    name = v["view"]
    if name not in VIEWS:
        return
    a = v.get("values")
    member = name.startswith("members_")
    keys = ("before now return_before return_now trial period target" if member
            else "orders classic fresh comparison").split()
    for key in keys:
        if not isinstance(a, dict) or type(a.get(key)) is not int or a[key] < 0:
            raise ValueError(f"{name} 需要 values.{key} 为非负整数")
    if member:
        if not (a["before"] >= max(1, a["return_before"]) and
                a["now"] >= max(1, a["return_now"], a["trial"]) and a["period"] > 0):
            raise ValueError("请核实每批会员、复购人数和观察天数")
        if a["target"] != ceil(a["return_before"] * a["now"] / a["before"]):
            raise ValueError("目标应为达到上批复购率所需的最少人数")
    elif not a["orders"] or a["orders"] != a["classic"] + a["fresh"]:
        raise ValueError("每单一份时，两款销量之和应等于总订单")


def _text(d, x, y, s, size, color=PAPER, width=None, alpha=1, digits=False):
    return d.txt(x, y, str(s), size, color, "center", alpha, digits, width)


def _percent(n):
    return f"{n:.1f}".rstrip("0").rstrip(".") + "%"


def _flash(d, x, y, t, color=GOLD):
    pulse = sin(pi * sat(t))
    if pulse:
        for angle in range(0, 360, 45):
            with d.pose(x, y, 1, angle):
                d.line(28 + 83*t, 0, 28 + 83*t + pulse*27, 0, color, 7, pulse)
        d.star(x, y, 56*pulse, PAPER)


def _card(d, x, y, k, angle, t, variant=0):
    """A 320 × 196 membership card, with an individual portrait."""
    with d.pose(x, y, k, angle):
        d.rect(-160, -86, 320, 196, NAVY, 25)
        d.grad(-160, -98, 320, 196, LILAC if not variant else SEA,
               d.key if not variant else "#279282", 25)
        d.rect(-160, -98, 320, 196, CREAM, 25, 1, 5)
        d.disc(-79, -1, 57, CREAM)
        with d.pose(-79, 0, 1, 3*sin(t*2)):
            d.rect(-39, -43, 78, 74 if not variant else 55, NAVY, 26)
            d.arc(0, 53, 25, 190, 160, CORAL if not variant else PLUM, 17)
            d.disc(0, -3, 32, SKIN)
            d.oval(-20, -25, 22, 11, NAVY)
            d.oval(20, -27, 25, 14, NAVY)
            for i in (-1, 1):
                d.oval(13*i, -2, 3, 5, NAVY)
                d.oval(23*i, 10, 5, 3, CORAL)
            d.arc(0, 7, 8, 17, 146, NAVY, 3)
        for j, w in enumerate((100, 72)):
            d.rect(1, -39 + 25*j, w, 10, CREAM, 5, 1-j*.45)
        for j in range(5):
            d.disc(10 + 23*j, 42, 7, CREAM, .84, 0 if j < 2 else 2)
        d.star(128, -58, 15 + 5*sin(4*t), CREAM)


def _bag(d, x, y, k, t):
    """Shopping bag and bread. Bounds fit in a 300 × 340 box."""
    with d.pose(x, y, k, 2*sin(2*t)):
        with d.pose(39, -48, 1, 21):
            d.rect(-34, -123, 68, 175, "#F18B36", 34)
            d.rect(-33, -122, 64, 170, CREAM, 32, 1, 4)
            for j in range(3):
                d.line(-16, -79+j*28, 8, -90+j*28, CREAM, 8)
        with d.pose(-57, -44, 1, -16):
            d.rect(-39, -64, 78, 117, CREAM, 11)
            d.rect(-39, -37, 78, 53, SEA, 4)
            d.rect(-43, -73, 86, 17, PLUM, 8)
        d.poly([(-120,-35), (123,-35), (113,146), (95,160), (-100,160)], NAVY)
        d.poly([(-120,-39), (123,-39), (111,140), (95,150), (-100,150)], "#EF7540")
        d.poly([(-120,-39), (87,-39), (82,150), (-100,150)], GOLD)
        d.line(-120, -39, 121, -39, CREAM, 7)
        d.arc(-16, -9, 53, 0, 180, NAVY, 8)
        d.disc(-13, 95, 34, PLUM)
        d.star(-13, 95, 27, CREAM)


def _rice(d, x, y, k, fresh, t, steam=False):
    """A rice bowl. Garnishes have a fixed order so the motif also scales to icons."""
    rim = CORAL if fresh else LILAC
    bowl = "#B73336" if fresh else d.key
    with d.pose(x, y, k):
        if steam:
            for j in (-1, 0, 1):
                phase = t*2.4 + j
                with d.pose(j*55, -111+12*cos(phase), .85):
                    d.curve([(0,-7), (44,-49), (-44,-70), (2,-120)], CREAM, 8, .34+.14*sin(phase))
        d.rect(-54, 103, 108, 29, rim, 9)
        d.arc(0, -36, 151, 4, 172, bowl, 9)
        d.poly([(-155,-30), (-139,34), (-99,89), (-51,119),
                (51,119), (99,89), (139,34), (155,-30)], bowl)
        d.oval(0, -26, 161, 61, rim)
        d.oval(0, -30, 153, 56, CREAM)
        d.oval(0, -30, 140, 45, "#F4C479")
        for j in range(9):
            d.disc(24*j-92, -42-22*sin(j*.42), 32, CREAM)
        if fresh:
            for px, py, r in [(-47,-70,33), (-89,-29,39), (83,-32,36)]:
                d.disc(px, py, r, "#E23D33")
                d.disc(px, py-4, r*.79, CORAL)
                d.arc(px, py-4, r*.52, 60, 185, GOLD, 7)
            for px, py, a in [(24,-63,19), (-14,-28,-17), (43,-9,9)]:
                with d.pose(px, py, 1, a):
                    d.rect(-35,-21,70,47,"#953E32",10)
                    d.rect(-35,-29,70,34,"#D57545",11)
                    d.line(-20,-17,1,-17,SKIN,5)
        else:
            with d.pose(-8, -51, 1, -22):
                d.rect(44,-8,73,21,CREAM,9)
                for dy in [-9, 11]:
                    d.disc(114,dy,13,CREAM)
                d.oval(-24,2,84,50,"#B4532D")
                d.oval(-28,-9,80,44,"#E9903A")
                d.arc(-49,-7,29,211,83,GOLD,10)
        for j in range(3):
            with d.pose(12, -82, 1, 10+j*40):
                d.oval(0, -29, 13, 31, GREEN if j!=1 else "#249B75")
        d.arc(0,-27,154,8,164,rim,10)
        d.curve([(-155,-23),(-110,42),(110,42),(155,-23)],CREAM,7)
        d.star(0, 68, 29, CREAM)
        for i in (-1,1):
            d.disc(55*i,63,6,CREAM)
            d.disc(82*i,55,4,CREAM)


def emblem(d, kind, x, y, size, t=0):
    """Draw the cover subject inside a square centred on (x, y)."""
    if kind not in ("members", "launch"):
        raise ValueError("emblem 可选 members 或 launch")
    with d.pose(x, y, size / 720):
        d.glow(0, 0, 349, d.key, .36)
        with d.pose(0, 0, 1, -28):
            d.oval(0, 0, 340, 177, LILAC, .37, 3)
            theta = .47*t + 2.5
            d.star(340*cos(theta), 177*sin(theta), 19, SEA)
        for j, (px,py,r) in enumerate([(-279,97,18),(221,-204,28),(265,192,19),(-232,-242,26)]):
            d.star(px, py, r*(1+.17*sin(t*5+j)), (PAPER,GOLD)[j%2])
        d.oval(0, 282, 210, 17, INK, .54)
        if kind == "members":
            q = ease(t/.83)
            _card(d,-10+42*q,-93-63*q,1.15,5+8*q,t,1)
            _card(d,-78,-46-26*q+9*sin(t*3),1.21,-13-6*q,t)
            with d.pose(87,101+9*cos(t*2.8),1+.05*sin(t*3),8):
                _bag(d,0,0,1.19,t)
        else:
            with d.pose(89,-108,1,33+2*sin(t*3)):
                for i in (-1,1):
                    d.line(i*24,-256,i*8,87,NAVY,19)
                    d.line(i*24,-256,i*8,87,GOLD,13)
                    d.line(i*24,-252,i*22,-203,CORAL,14)
            with d.pose(0,46+9*sin(t*3),1,-7+2*cos(t*2)):
                _rice(d,0,0,1.63,True,t)
            for i in (-1,1):
                with d.pose(i*184,-151+8*sin(t*3+i),1,i*30):
                    d.oval(0,0,13,26,GREEN)
            d.disc(-72,-177+17*cos(t*2),38,CORAL)
            d.arc(-72,-177+17*cos(t*2),27,200,84,CREAM,6)
            d.star(-72,-206+17*cos(t*2),23,GREEN)


def _heading(d, tall, s, color=PAPER):
    _text(d, 540 if tall else 960, 284 if tall else 188, s, 69, color, 906 if tall else 1520)


def _pair(d, x, y, first, last, q, color, size):
    _text(d,x-225,y,first,size,PAPER,306,digits=True)
    d.line(x-51,y,x+49,y,SOFT,8)
    d.poly([(x+30,y-20),(x+54,y),(x+30,y+20)],SOFT,8,1,False)
    with d.pose(x+225, y+37*(1-q), 1+.14*sin(q*pi), opacity=ease((q-.28)/.65)):
        _text(d,0,0,last,size,color,306,digits=True)
    _text(d,x+225,y,"?",size,GOLD,alpha=1-ease(q/.28),digits=True)


def _hook(d, st, v, tall):
    a, t = v["values"], st.t
    member = v["view"] == "members_hook"
    q = ease((t-.14)/.86)
    r = ease((t-1.25)/.55)
    x, y, size = (540,560,700) if tall else (490,467,776)
    emblem(d, "members" if member else "launch", x,y,size,t)
    x, y = (540,935) if tall else (1320,225)
    col = SEA if member else WARM
    _text(d,x,y,"新会员" if member else "新品",61,PAPER)
    if member:
        change = (a["now"]-a["before"])*100/a["before"]
        label = ("+" if change > 0 else "") + _percent(change)
        col = SEA if change >= 0 else WARM
        counts = (a["return_before"],a["return_now"])
    else:
        label = str(a["fresh"])
        counts = (a["orders"],a["orders"])
    with d.pose(x,y+149,1+.07*sin(q*pi)):
        shift = 0 if member else -47
        width = _text(d,shift,9,label,242,d.blend(INK,col,.3),577,digits=True)
        _text(d,shift,0,label,242,col,577,digits=True)
        if not member:
            d.txt(shift+width/2+18,51,"份",67,col)
    d.line(x-285*q,y+285,x+285*q,y+285,d.key,4,.67)
    _text(d,x,y+356,"回来买第二次的人" if member else "全店总单量",53,PAPER)
    _pair(d,x,y+470,*counts,r,GOLD,142)
    _flash(d,x+370,y+417,(t-1.53)/.66)


def _tracks(d, st, v, tall):
    a, t = v["values"], st.t
    x, w = (141,804) if tall else (487,911)
    _heading(d,tall,"新会员里，谁又回来了？")
    for i, (n,ret) in enumerate(((a["before"],a["return_before"]),(a["now"],a["return_now"]))):
        y = (655+i*551) if tall else (399+i*300)
        q = ease((t-i*.26)/.71)
        r = ease((t-1.15-i*.38)/.45)
        s = (w-73)/max(a["now"],a["before"])
        col = (LILAC,SEA)[i]
        _card(d, x+120 if tall else x-235, y-133 if tall else y, .58, -8, t,i)
        _text(d,x+443 if tall else x+113,y-130 if tall else y-68,("上批  " if not i else "这批  ")+str(n)+" 人",57,col,402)
        d.rect(x,y+10,w,29,d.palette.track,15,.49)
        d.rect(x,y+10,n*s*(.15+.85*q),29,col,15)
        d.rect(x,y-10,ret*s*r,69,GOLD,10)
        for j in range(1,16):
            x1=x+w*j/16
            d.line(x1,y-7,x1,y+56,INK,3,.7)
        k = (r*1.09-.09 if r>.1 else 0)
        with d.pose(x+377 if tall else 1575,y+128 if tall else y,opacity=k):
            _bag(d,-34,0,.44,t)
            d.txt(38,0,f"{ret} 人",65,GOLD,limit=203)


def _rates(d, st, v, tall):
    a,t = v["values"],st.t
    prev, now = a["before"],a["now"]
    base = a["return_before"]/prev
    scale = min(1, max(base, max(a[k] for k in ("return_now","trial","target"))/now, .01)*1.19)
    _heading(d,tall,f"入会后 {a['period']} 天内复购")
    trial, target = st.hit(2,.59), st.hit(4,.47)
    returned = round(mix(mix(a["return_now"],a["trial"],trial),a["target"],target))
    x,w = (120,839) if tall else (408,1050)
    for i,(n,count) in enumerate(((prev,a["return_before"]),(now,returned))):
        y=(669+548*i) if tall else (436+294*i)
        start = st.at(i,.32)
        q = st.hit(i,.49)
        c = (LILAC,SEA)[i]
        with d.pose(opacity=start):
            _card(d, x+98 if tall else 230,y-197 if tall else y-57,.59,-8,t,i)
            name = ("上批" if not i else ("试算" if trial else "这批"))
            _text(d,x+97 if tall else 230,y-68 if tall else y+57,name,49,c)
            xx = x+214 if tall else x
            d.txt(xx,y-67,str(count) if q else "?",93,GOLD,limit=178,num=True)
            d.txt(xx+188,y-67,f"/  {n} 人",57,PAPER,limit=220)
            value = count/n
            end = x+w*value*q/scale
            d.rect(x,y+21,w,38,d.palette.track,18)
            d.grad(x,y+21,end-x,38,d.blend(INK,c,.48),c,18)
            d.signal(end,y+40,14,c,q)
            # The same scale and a shared finish line reveal even a small rate gap.
            mark = x+w*base/scale
            if i:
                d.line(mark,y-8,mark,y+95,GOLD,5,start)
                _flash(d,mark,y+40,st.hit(4,.79,.33))
            else:
                d.line(mark,y+6,mark,y+74,GOLD,4,q)
            with d.pose(x+w if tall else 1640, y-184 if tall else y, 1+.11*sin(target*pi)*i, opacity=q):
                d.txt(0,0,_percent(value*100),134 if tall else 118,c,
                      "right" if tall else "center",num=True,limit=414 if tall else 303)


def _window(d, st, v, tall):
    period = v["values"]["period"]
    _heading(d,tall,"从各自入会那天算起")
    x, w = (100,628) if tall else (249,1022)
    for i in range(2):
        y = (610+552*i) if tall else (432+287*i)
        u = x+i*(196 if tall else 386)
        q = st.at(0,.61,i*.3)
        r = st.hit(1,.95,i*.22)
        k = st.hit(2,.53,i*.18)
        c = (LILAC,SEA)[i]
        with d.pose(opacity=q):
            d.line(u,y,u+w,y,SOFT,5,.5)
            d.line(u,y,u+r*w,y,c,10)
            ticks=min(period,42)
            for j in range(ticks+1):
                px=u+j*w/ticks
                d.line(px,y-14,px,y+14,c,3,.86)
            d.signal(u+r*w,y,13,c)
            _card(d,u+48 if tall else u,y-94 if tall else y-42,.55,-11,st.t,i)
            _text(d,u+w/2,y+86 if tall else y+63,str(period)+" 天",60,c,w,r)
            _bag(d,u+w-10,y-94,.48*k,st.t)


def _mixrow(d, x, y, width, a, q, t, tall):
    # Use actual portions for fractional splits. Only draw countable bowls
    # when each equally sized slot fits wholly into one product category.
    orders, fresh = a["orders"], a["fresh"]
    share = fresh/orders
    parts = orders//gcd(orders,fresh)
    count = 10 if 10%parts==0 else parts
    step = width/count
    if count<=12:
        for j in range(count):
            remaining = (count-j-1)/count
            flip = ease((q*1.37-.37*remaining/share)/.96) if remaining<share else 0
            wave = sin(flip*pi)
            with d.pose(x+(j+.5)*step,y-48-wave*33,min(.39,step/355),-12*wave):
                d.c.scale(1-.95*wave,1)
                _rice(d,0,0,1,flip>.5,t)
    else:
        # A fractional boundary cannot be shown by flipping a whole bowl.
        # Retain the two illustrations as keys without simulating whole units.
        _rice(d,x+width*(.5-.26*q),y-52,.43*(1-q*share),False,t)
        if q:
            _rice(d,x+width*.76,y-52,.43*q,True,t)
    cut = width*(1-share*q)
    d.rect(x,y+24,width,35,LILAC,6)
    d.rect(x+cut,y+24,width-cut,35,CORAL,4)
    if count<=12:
        for j in range(1,count):
            d.line(x+step*j,y+22,x+step*j,y+61,INK,5)


def _mix(d, st, v, tall):
    a, t = v["values"],st.t
    short = v["view"]=="launch_swap"
    x, w = (107,866) if tall else (382,1086)
    q = ease((t-.39)/1.01) if short else st.hit(1,1.03)
    reveal = ease((t-1.48)/.47) if short else st.hit(3,.51)
    _heading(d,tall,"一单一份")
    for i in range(2):
        y = (699+539*i) if tall else (391+i*298)
        with d.pose(opacity=1 if short or not i else st.at(1,.39)):
            _text(d,x+89 if tall else 217,y-185 if tall else y-25,["上周","这周"][i],57)
            _mixrow(d,x,y,w,a,q*i,t,tall)
            with d.pose(x+w if tall else 1659,y-185 if tall else y-25,1+.12*sin(pi*reveal)*i):
                opacity=1 if not i else ease((reveal-.26)/.74)
                d.txt(0,0,f"{a['orders']} 单",82,SEA if i else PAPER,
                      "right" if tall else "center",opacity,limit=425 if tall else 316)
                if i:_text(d,-83 if tall else 0,0,"?",94,GOLD,alpha=1-ease(reveal/.26))
            if i:
                gone = q if short else st.hit(2,.43)
                _text(d,x+w*.238,y+122,f"鸡腿饭  {a['classic']} 份",51,LILAC,w*.455,gone)
                _text(d,x+w*.764,y+122,f"新品  {a['fresh']} 份",51,WARM,w*.46,q)
    _flash(d,839 if tall else 1744,995 if tall else 576,reveal)


def _control(d, st, v, tall):
    a,t=v["values"],st.t
    count, other = a["orders"],a["comparison"]
    change=other-count
    _heading(d,tall,"上新店和没上新的店")
    x,w=(113,848) if tall else (546,796)
    scale=w*.44/max(1,abs(change))
    for i in range(2):
        y=(596+542*i) if tall else (407+317*i)
        col=(SEA,LILAC)[i]
        q=st.hit(2,.74)
        delta=round(change*q)*i
        mid=x+.5*w
        with d.pose(opacity=1 if i==0 else st.hit(0,.45)):
            _text(d,x+133 if tall else 277,y-131 if tall else y-36,["上新店","没上新"][i],61,col)
            first=str(count) if not i or st.hit(1) else "?"
            last=str(count+delta) if not i or q else "?"
            with d.pose(x+601 if tall else x+400,y-125 if tall else y-77,.72 if tall else 1):
                _pair(d,0,0,first,last,1,col,91)
            d.rect(x,y+21,w,24,d.palette.track,12)
            d.line(mid,y-14,mid,y+69,PAPER,4,.8)
            d.rect(min(mid,mid+scale*delta),y+19,abs(scale*delta),28,col,8)
            d.signal(mid+delta*scale,y+33,14,col)
            _text(d,x+w/2 if tall else 1625,y+115 if tall else y,
                  f"{delta:+} 单" if delta else "持平",57,col,328,1 if not i else q)
    _text(d,540 if tall else 960,1427 if tall else 845,f"两店变化相差 {abs(change)} 单",
          57,GOLD,839,st.hit(3,.45))


_SHOTS = {"members_hook": _hook, "members_tracks": _tracks,
          "members_rates": _rates, "members_window": _window,
          "launch_hook": _hook, "launch_swap": _mix,
          "launch_mix": _mix, "launch_control": _control}
VIEWS = {name:partial(fn, tall=False) for name,fn in _SHOTS.items()}
PORTRAIT_VIEWS = {name:partial(fn, tall=True) for name,fn in _SHOTS.items()}
