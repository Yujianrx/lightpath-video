"""An overhead latte and a set of signed comparisons for the 8折 short."""
from math import cos, sin, pi
from ink import sat, ease, mix, PAPER, SOFT, SEA, WARM, LILAC, INK


def validate(spec):
    expected = {"regular":20, "promo":16, "cost":12, "usualUnits":100, "dealUnits":150}
    if spec.get("data") != expected or [(v["view"], len(v["lines"])) for v in spec["scenes"]] != list(zip(VIEWS,(2,2,5,3))):
        raise ValueError("短片的旁白、金额和动画按示例绑定，请同步修改数据、镜头和绘图。")


def bean(d,x,y,k,angle):
    with d.pose(x,y,k,angle):
        d.oval(4,8,27,40,"#130B06",.55)
        d.oval(0,0,27,40,"#94502C")
        d.oval(0,0,27,40,"#F4C79A",.74,2.4)
        d.curve([(-10,-37),(23,-7),(-21,4),(8,38)],"#441F16",7)
        d.curve([(0,-29),(10,-22),(10,-10),(9,-5)],"#F0BF95",2)


def latte(d,x,y,k,t):
    """Rotate the cup and the rosetta together; leave the lighting in place."""
    with d.pose(x,y,k):
        d.glow(0,0,470,d.key,.28)
        d.disc(11,22,294,"#070403",.5)
        d.disc(0,0,293,d.palette.shade)
        d.disc(0,0,292,LILAC,.95,4)
        d.disc(0,0,279,LILAC,.4,2)
        d.disc(0,0,228,INK)
        d.arc(0,0,260,-140,82,PAPER,6,.28)
        d.arc(0,0,260,23,64,d.key,8,.45)
        with d.pose(angle=30+4*sin(t*.72)):
            d.rect(165,-57,147,114,PAPER,52)
            d.rect(178,-30,109,60,d.palette.shade,29)
            d.rect(182,-30,105,60,d.key,29,.66,3)
        d.disc(0,8,220,"#050405",.72)
        d.disc(0,0,216,PAPER)
        d.disc(0,0,203,"#CFA682")
        d.disc(0,0,196,"#743711")
        d.disc(-3,-4,189,"#CB753A")
        d.disc(-6,-7,177,"#A35425")
        d.arc(0,1,184,-158,120,"#FFCF88",5,.9)
        d.arc(-4,-3,170,12,98,"#FFCE8B",4,.7)
        for i in range(41):
            a=i*2.4+t*.04
            radius=160+(i*37%23)
            d.disc(radius*cos(a),radius*sin(a),1.4+i%4,"#FFE4BA",.48)
        milk="#FFF2D4"
        with d.pose(angle=-23+3*sin(t*.72)):
            for j in range(7):
                width=131-j*12
                y0=120-j*26
                for sign in (-1,1):
                    # Tapered arcs of milk curve into the central pour.
                    pts=[]
                    for i in range(25):
                        u=i/24
                        pts.append((sign*width*sin(u*1.60), y0-99*u*u))
                    for i in range(24,-1,-1):
                        u=i/24
                        pts.append((sign*width*sin(u*1.60), y0-99*u*u-(19-j*.9)*sin(pi*u)**.55))
                    d.poly(pts,milk)
            d.curve([(0,-92),(-9,-35),(9,65),(0,138)],milk,6)
            heart=[(48*sin(i*pi/32)**3,
                    -98-2.7*(13*cos(i*pi/32)-5*cos(i*pi/16)-2*cos(3*i*pi/32)-cos(i*pi/8))) for i in range(64)]
            d.poly(heart,milk)


def store(d,st,v):
    show=st.enter(.6)
    ask=st.at(1,.47)
    step=st.hit(0,.52,fallback=.68)
    with d.pose(1355,494,.90+.10*show):
        for j in range(3):
            d.arc(0,0,361,-112+120*j+st.t*3,100*show,LILAC,2,.48)
        latte(d,0,0,1,st.t)
        for j,angle in enumerate([62,203,307]):
            a=angle*pi/180+st.t*.052
            bean(d,361*cos(a),361*sin(a),.65+j*.09,angle+st.t*5)
    with d.pose(154,245+24*(1-show),opacity=show):
        d.txt(2,0,"今天多卖了",70)
        d.txt(0,176,round(50*step),297,SEA,num=True)
        d.txt(290,234,"杯咖啡",88,SEA)
        d.line(4,361,660,361,SOFT,2,.4)
        d.txt(2,475,"八折，划算吗？",94,LILAC,a=ask)


def compare(d,st,v):
    d.txt(138,210,"从 100 杯到 150 杯",78)
    zero=1015
    d.line(zero,319,zero,809,SOFT,2,.7)
    for j,(name,before,after,change,col) in enumerate([
        ("营业额",2000,2400,400,SEA),("边际贡献",800,600,-200,WARM)]):
        y=433+249*j
        p=st.at(j,.4)
        q=st.hit(j,.42,fallback=.72 if not j else 1.32)
        with d.pose(0,y,opacity=p):
            d.txt(144,-34,name,61)
            d.txt(145,47,f"{before} → {after} 元",39,SOFT,a=q)
            end=zero+change*q
            d.grad(min(end,zero),-40,abs(change*q),80,
                   d.blend(INK,col,.42) if not j else col,
                   col if not j else d.blend(INK,col,.42),8)
            d.signal(end,0,9,col,q)
            sign="+" if not j else "−"
            d.txt(1775,-3,f"{sign}{abs(change)} 元",83,col,"right",q)


def unit(d,st,v):
    cost=st.at(1,.63,.98)
    reveal=st.hit(2,.35)
    drop=st.at(3,.69,.55)
    focus=st.hit(4,.33,fallback=.68)
    price=20-round(4*drop)
    margin=d.blend(LILAC,WARM,drop)
    latte(d,420,498,.83+st.u*.07,st.t)
    d.txt(841,227,"每杯售价",58)
    d.txt(1778,224,f"{price} 元",90,PAPER,"right",st.at(1))
    for i in range(20):
        x=843+i*47
        d.rect(x,365,38,132,d.palette.track,6)
        h=d.blend(LILAC,SOFT,cost) if i<12 else margin
        if i<price:
            p=st.at(1,.32,.017*i)
            d.rect(x,497-132*p,38,132*p,h,6)
    for x,w,name,val,col,p in [(843,555,"变动成本",12,SOFT,cost),
                               (1407,367-188*drop,"边际贡献",price-12,margin,reveal)]:
        with d.pose(x+w/2,0,opacity=p):
            d.line(1-w/2,531,w/2-1,531,col,3)
            d.line(0,531,0,560,col,3)
            d.txt(0,615,name,40,PAPER,"center")
            d.txt(0,710,f"{val} 元",74,col,"center")
    d.txt(1315,832,"单杯贡献减半",42,WARM,"center",focus)


def target(d,st,v):
    first=st.at(0,.62,.15)
    ask=st.at(1,.6)
    answer=st.hit(2,.4,fallback=.1)
    d.txt(136,207,"追平原来的边际贡献",74)
    d.txt(1760,202,"800 元",82,LILAC,"right",st.at(0,.4,1.1))
    for j,(title,amount,p) in enumerate([("原价",8,first),("八折",4,ask)]):
        with d.pose(140,430+256*j,opacity=p):
            d.txt(0,-33,title,58)
            d.txt(0,44,f"每杯贡献 {amount} 元",36,SOFT)
            for i in range(20):
                x=380+i*46
                level=sat(first*10-i) if not j else sat(answer*20-i)
                d.rect(x,-50,36,100,d.palette.track,7)
                d.rect(x,50-level*100,36,level*100,LILAC if not j else SEA,7)
            if j:
                d.txt(1620,-4,"？",105,SOFT,"right",1-answer)
            h=SEA if j else LILAC
            d.txt(1620,-4,"200 杯" if j else "100 杯",88,h,"right",answer if j else first)


VIEWS={"store":store,"compare":compare,"unit":unit,"target":target}


def vertical_store(d,st,v):
    step=st.hit(0,.52,fallback=.68)
    d.txt(540,285,"今天多卖了",61,PAPER,"center")
    d.txt(540,462,f"{round(50*step)} 杯咖啡",119,SEA,"center")
    latte(d,540,927,.88+.13*st.enter(.7),st.t)
    for a in (2.99,4.8,6.3):
        theta=a+st.t*.10
        bean(d,540+366*cos(theta),927+329*sin(theta),.74,theta*57)
    d.txt(540,1350,"八折，划算吗？",88,LILAC,"center",st.at(1,.4))


def vertical_compare(d,st,v):
    d.txt(540,270,"从 100 杯到 150 杯",74,PAPER,"center")
    for i,(name,sub,value,col) in enumerate([
        ("营业额","2000 → 2400 元","+400 元",SEA),
        ("边际贡献","800 → 600 元","−200 元",WARM)]):
        y=469+i*513
        p=st.hit(i,.42,fallback=.7 if not i else 1.32)
        with d.pose(0,y,opacity=st.at(i,.36)):
            d.txt(98,0,name,58)
            d.txt(980,0,value,89,col,"right",p)
            d.line(540,98,540,258,SOFT,3)
            length=(406 if i==0 else -203)*p
            d.rect(540+min(0,length),142,abs(length),72,col,8)
            d.signal(540+length,178,9,col,p)
            d.txt(540,307,sub,47,SOFT,"center",p)


def vertical_unit(d,st,v):
    cut=st.at(3,.69,.55)
    price=20-round(4*cut)
    col=d.blend(LILAC,WARM,cut)
    latte(d,540,518,.87,st.t)
    d.txt(540,904,f"每杯售价 {price} 元",73,PAPER,"center",st.at(1))
    for i in range(20):
        x=104+44*i
        d.rect(x,1023,36,107,d.palette.track,6)
        if i<price:
            d.rect(x,1023,36,107,d.blend(LILAC,SOFT,st.at(1,.63,.98)) if i<12 else col,6,st.at(1,.31,i*.017))
    d.txt(355,1226,"变动成本 12 元",48,SOFT,"center",st.at(1,.63,.98))
    d.txt(790,1226,f"贡献 {price-12} 元",56,col,"center",st.hit(2,.35))
    d.txt(540,1370,"单杯贡献减半",51,WARM,"center",st.hit(4,.33,fallback=.68))


def vertical_target(d,st,v):
    d.txt(540,301,"追平原来的边际贡献",75,PAPER,"center")
    d.txt(540,505,"800 元",137,LILAC,"center",st.at(0,.4,1.1))
    for i,(name,price,col) in enumerate([("原价",8,LILAC),("八折",4,SEA)]):
        p=st.hit(2,.4,fallback=.1) if i else st.at(0,.62,.15)
        with d.pose(98,757+367*i,opacity=st.at(i)):
            d.txt(0,0,f"{name} · 每杯贡献 {price} 元",48)
            if i:d.txt(877,0,"？",84,SOFT,"right",1-p)
            d.txt(877,0,"200 杯" if i else "100 杯",86,col,"right",p)
            for n in range(20):
                d.rect(44*n,101,36,115,d.palette.track,6)
                d.rect(44*n,101,36,115,col,6,sat(p*(20 if i else 10)-n))


PORTRAIT_VIEWS={"store":vertical_store,"compare":vertical_compare,"unit":vertical_unit,"target":vertical_target}
