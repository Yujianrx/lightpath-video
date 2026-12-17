"""Original store illustration and animated unit economics for the coffee episode."""
from ink import *
from diagrams import arrow
from math import sin,cos,pi
PURPLE="#7843EE"
DEEP="#191634"
FRAME="#C8BCFF"
STEEL="#706E93"

def validate(spec):
    if spec.get("data")!={"regular":20,"promo":16,"cost":12,"usualUnits":100,"dealUnits":150}:
        raise ValueError("本插画按咖啡案例绘制。换数据时请同步改旁白、图示和校验。")
    if [(i['view'],len(i['lines'])) for i in spec['scenes']]!=list(zip(VIEWS,[3,6,4,7,4,5])):
        raise ValueError("本片使用逐句分镜，调整句数时需要配套修改 art.py。")

def steam(d,x,y,t,r=1):
    for j in range(3):
        with d.pose(x+(j-1)*42*r,y,r,0,.84):
            b=sin(t*2+j*1.5)*13
            d.curve([(0,0),(29+b,-36),(-32+b,-48),(b*.8,-81-(j%2)*33-sin(t*2.2+j)*14)],PAPER,6,.81)
            
def bean(d,x,y,k,col=PAPER,shade=DEEP):
    with d.pose(x,y,k,33):
        d.oval(0,0,26,38,col)
        d.curve([(0,-38),(35,-6),(-33,6),(0,38)],shade,5)
        
def shop(d,x,y,z,t,accent=VIOLET):
    with d.pose(x,y,z):
        d.glow(0,-40,506,accent,.55)
        d.oval(4,240,398,34,"#3F3465",.54)
        d.oval(4,233,344,20,INK)
        d.line(-395,227,379,227,FRAME,4)
        for i in range(3):
            d.line(-338+30*i,242+10*i,-195+12*i,242+10*i,accent,3)
        # Shop window, entrance and steps.
        d.grad(-281,-170,562,373,"#30205E","#100F21",9,vertical=True)
        d.rect(-281,-170,562,373,FRAME,9,1,5)
        d.grad(-254,-87,321,227,"#151A34","#554393",6,vertical=True)
        d.rect(-254,-87,321,227,FRAME,6,1,4)
        d.rect(94,-92,153,293,"#12142B",5,1)
        d.rect(94,-92,153,293,FRAME,5,1,5)
        d.grad(110,-68,122,193,"#31275C","#55438B",5,vertical=True)
        d.line(121,108,121,57,PAPER,7)
        d.rect(103,137,135,44,FRAME,4,.5,3)
        for j in range(2):
            d.line(134+32*j,23,164+32*j,-13,PAPER,5,.36)
        for i in range(8):
            d.line(-232+i*38,155,-232+i*38,187,accent,4)
        d.rect(-301,196,602,25,"#37295F",9)
        d.rect(-301,196,602,25,FRAME,9,1,4)
        for xx in [-194,-67]:
            d.line(xx,-109,xx,-52,FRAME,3)
            d.glow(xx,-19,102,"#FFD898",.65+.1*sin(t*2))
            d.disc(xx,-20,11,"#FFE8BB")
            d.poly([(xx-31,-25),(xx-8,-52),(xx+8,-52),(xx+31,-25)],PAPER)
        d.rect(-248,108,308,27,"#211F3D",4)
        d.line(-251,107,61,107,FRAME,5)
        d.rect(-217,45,130,61,DEEP,6,1)
        d.rect(-217,45,130,61,LILAC,6,1,3)
        d.rect(-218,39,132,25,FRAME,4)
        for i in range(3):
            d.disc(-198+i*16,51,4,INK)
        d.rect(-170,78,40,26,PAPER,6)
        d.line(-149,66,-149,74,SEA,3)
        for j in range(3):
            for i in range(3-j):d.rect(-51+i*36+j*19,81-j*25,31,24,PAPER,7)
        # Neon storefront sign and scalloped canopy.
        d.rect(-295,-249,590,93,DEEP,11)
        d.rect(-295,-249,590,93,FRAME,11,1,5)
        d.txt(25,-208,"C O F F E E",59,PAPER,"center",num=True)
        bean(d,-125,-203,.68,SEA)
        for j in range(10):
            a=-285+j*57;b=-321+j*64.2
            h=accent if not j%2 else PAPER
            d.poly([(a,-158),(a+57,-158),(b+64.4,-84),(b,-84)],h)
            d.disc(b+32,-83,32,tone(h,INK,.22))
            d.rect(b,-88,64,11,tone(h,INK,.22))
            d.arc(b+32,-83,32,0,180,FRAME,2)
        d.line(-321,-84,321,-84,FRAME,3)
        # Sidewalk menu.
        with d.pose(262,138,1,-6):
            d.poly([(23,-42),(72,94),(64,94),(15,-42)],FRAME)
            d.rect(-54,-54,102,150,INK,8)
            d.rect(-54,-54,102,150,FRAME,8,1,5)
            bean(d,-4,-5,.68,d.key,INK)
            for i in range(2):d.line(-30,45+i*16,23-12*i,45+i*16,PAPER,4)
        # Hanging cup.
        d.line(281,-206,383,-206,FRAME,5)
        for u in [339,370]:d.line(u,-204,u,-151,FRAME,4)
        with d.pose(353,-130,1,4*sin(t*1.6)):
            d.disc(0,30,62,DEEP);d.disc(0,30,62,FRAME,1,5)
            d.disc(28,31,12,SEA,1,5)
            d.rect(-29,16,55,34,SEA,11)
            d.line(-32,56,31,56,PAPER,4);steam(d,0,6,t,.23)
        for j in range(7):
            a=(j-3)*.32+.05*sin(t*2+j)
            with d.pose(-290,152,1,math.degrees(a)):
                d.line(0,0,0,-86,SEA,3)
                d.oval(0,-85,12,40,SEA if j%2 else "#269786")
        d.poly([(-343,129),(-239,129),(-251,223),(-328,223)],DEEP)
        d.poly([(-343,129),(-239,129),(-251,223),(-328,223)],PAPER,4)
        d.rect(-351,125,120,20,LILAC,6)
        for i,(u,v,k) in enumerate([(-356,-211,22),(-390,-162,12),(298,-293,16),(408,78,17)]):
            d.star(u,v,k*(1+.24*sin(i+t*3)),SEA if i%2 else PAPER)
            
def cup(d,x,y,z,t,accent=VIOLET,tilt=-7):
    with d.pose(x,y,z,tilt):
        d.glow(0,0,372,accent,.4)
        steam(d,0,-236,t,1.2)
        body=[(-156,-161),(156,-161),(109,197),(83,210),(-85,210),(-110,198)]
        d.poly(body,PAPER)
        d.poly([(94,-156),(156,-156),(109,197),(83,210),(55,210)],"#CEC7F0")
        d.line(-99,187,99,187,DEEP,4)
        d.rect(-159,-206,318,42,"#393056",15)
        d.rect(-159,-206,318,42,PAPER,15,1,5)
        d.rect(-182,-182,364,40,DEEP,14)
        d.rect(-182,-182,364,40,PAPER,14,1,5)
        d.line(-112,-166,85,-166,STEEL,4)
        d.poly([(-151,-81),(151,-81),(126,105),(-126,105)],accent)
        d.poly([(91,-81),(151,-81),(126,105),(69,105)],tone(accent,INK,.24))
        d.disc(0,9,71,DEEP)
        d.disc(0,9,64,PAPER,1,3)
        bean(d,0,8,1.11)
        for a in (-1,1):d.star(a*97,10,13,PAPER)

def cafe(d,st,v):
    r=.77+.23*st.enter(.67);p=st.at(1,.63,-.11);q=st.at(1,.87,.68);ask=st.at(2,.5,-.1)
    shop(d,1343+174*(1-r),512,.88+.14*r,st.t)
    with d.pose(144,303+22*(1-r),opacity=r):
        d.txt(0,0,"全场",124)
        d.txt(254,0,"八折",124,LILAC)
        d.line(6,102,12+614*p,102,d.key,6,p)
        d.txt(0,222,"销量",102,PAPER,a=p)
        d.txt(244,202,"+"+str(round(q*50))+"%",178,SEA,a=p,num=True)
        with d.pose(0,402+26*(1-ask),opacity=ask):
            d.txt(0,0,"划算吗？",115)
            d.star(541,6,25,LILAC)
            d.star(590,-37,11,SEA)

def split(d,st,v):
    cost=st.at(1,.78);margin=st.at(2,.68,-.06);drop=st.at(4,1,.08)
    h=tone(LILAC,WARM,drop);price=20-round(4*drop)
    d.oval(462,777,191,18,"#3E3065",.55)
    cup(d,460,539-13*sin(st.t*1.7),.85+st.enter()*.11,st.t,tone(PURPLE,"#C95959",drop),-7+drop*10)
    d.txt(873,224,"每杯售价",61)
    d.txt(1707,213,str(price),123,PAPER,"right",num=True)
    d.txt(1723,236,"元",50)
    for j in range(20):
        p=st.enter(.36,.02*j);x=876+j*45
        d.rect(x,363,37,147,"#1E1F34",6,p)
        if j>=price:continue
        col=tone(FRAME,STEEL,cost) if j<12 else tone(FRAME,h,margin)
        d.rect(x,363+147*(1-p),37,147*p,col,6)
        d.rect(x+4,369+147*(1-p),29,5,PAPER,3,.32)
    for j,(x,dx,value,name,col,a) in enumerate([(875,535,12,"变动成本",FRAME,cost),(1416,355-45*4*drop,price-12,"边际贡献",h,margin)]):
        with d.pose(x+dx/2,0,opacity=a):
            d.line(2-dx/2,540,dx/2-2,540,col,3)
            d.line(0,540,0,573,col,3)
            d.txt(0,622,name,42,PAPER,"center")
            d.txt(0,708,str(value)+" 元",64,col,"center")
    overhead=st.at(3,.42)*(1-st.at(4,.34))
    d.txt(1325,812,"先覆盖固定成本",37,SOFT,"center",overhead)
    d.txt(1318,812,"单杯贡献减半",40,WARM,"center",st.at(5,.46))
def result(d,st,v):
    a=st.enter(.71,.12);b=st.at(1,.63);c=st.at(2,.7,-.17);e=st.at(3,.64)
    d.txt(161,202,"一天的边际贡献",72)
    d.txt(1210,203,"营收 +20%",52,SEA,"center",b)
    d.txt(1618,203,"贡献 −25%",52,WARM,"center",c)
    for j,(label,n,per,h,p,bar) in enumerate([("原价",100,8,LILAC,a,a),("八折",150,4,WARM,b,c),("追平",200,4,SEA,e,e)]):
        y=364+j*193
        with d.pose(165,y,opacity=p):
            d.txt(0,0,label,49,h)
            d.txt(191,0,f"{n} 杯 × {per} 元",44)
            d.rect(555,-34,712,68,"#1A1A2C",9)
            length=n*per*712/800*bar
            d.grad(555,-34,length,68,tone(h,INK,.55),h,9)
            d.txt(1578,0,f"{n*per} 元",65,h,"right",bar)
            if j==1:
                for k in range(10):
                    d.rect(1098+k*17.1,-31,7,62,WARM,3,.36*e)
    d.line(1432,303,1432,452+e*363,SOFT,2,.66*a)
    d.signal(1432,363,7,LILAC,a)
    d.signal(1432,750,7,SEA,e)
    
def path(d,pts,t,h,p):
    if p<=0:return
    x0,y0=pts[0];x1,y1=pts[1];x2,y2=pts[2];x3,y3=pts[3]
    def coord(f):
        g=1-f
        return (x0*g**3+3*x1*g*g*f+3*x2*g*f*f+x3*f**3,y0*g**3+3*y1*g*g*f+3*y2*g*f*f+y3*f**3)
    with d.pose(opacity=sat(p*3)):
        points=[coord(p*i/40) for i in range(41)]
        d.poly(points,h,5,.81,False)
        a,b=points[-2:]
        with d.pose(*b,angle=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))):
            d.poly([(0,0),(-22,11),(-22,-11)],h)
        d.signal(*coord((t%1)*p),10,h)
        
def cycle(d,st,v):
    goal,cut,win,loss,more,end=[st.at(k,.68,-.06) for k in range(1,7)]
    t=st.t*.42
    d.txt(960,169,"团队为什么又想打折？",59,PAPER,"center",1-goal)
    d.txt(960,165,"每日贡献目标   800 元",48,PAPER,"center",goal)
    arrow(d,(490,505),(1400,505),LILAC,5,cut,t)
    d.txt(936,452,"未达标就加码",39,LILAC,"center",cut)
    for j,(dy,h,p,sub) in enumerate([(-1,SEA,win,"缺口可能缩小"),(1,WARM,loss,"缺口可能扩大")]):
        y=505+dy*211
        factor=(1-.39*more if j==0 else 1)
        with d.pose(opacity=factor):
            path(d,[(1580,505+dy*104),(1580,y),(1420,y),(1115,y)],t,h,p)
            lp=st.at(3,.79,.68) if j==0 else st.at(5,.86,.08)
            path(d,[(793,y),(390,y),(318,y),(318,505+dy*104)],t+.5,h,lp)
            with d.pose(953,y,opacity=p):
                d.txt(0,-3,("销量增加" if not j else "单杯贡献下降"),45,h,"center")
                d.txt(-469,dy*60,sub,37,h,"center",lp)
    d.txt(957,483,"八折后只剩 600 元",61,PAPER,"center",st.enter(.48,.1)*(1-cut))
    for j,(x,title,sub,col,k) in enumerate([(317,"贡献缺口","200 元",WARM,goal),(1581,"加大折扣","下轮促销",LILAC,cut)]):
        with d.pose(x,505,opacity=k):
            d.glow(0,0,252+sin(t*8)*15,col,.37+.3*end)
            d.rect(-155,-90,310,180,INK,49)
            d.rect(-155,-90,310,180,col,49,1,4)
            d.txt(0,-30,title,47,PAPER,"center")
            d.txt(0,37,sub,41,col,"center",goal)
    d.txt(950,568,"销量补不上单杯损失",36,WARM,"center",more)
    with d.pose(952,505,opacity=end):
        d.signal(900*(st.since(6)*.67%1)-450,0,14,WARM)

def trial(d,st,v):
    r=st.at(1,.63,-.13);a=st.at(2,.66);b=st.at(3,.55)
    d.txt(960,188,"这次促销，值得继续吗？",68,PAPER,"center",1-r)
    d.txt(960,188,"相近门店配对，随机分组",64,PAPER,"center",r)
    for j in range(2):
        k=a if j==0 else b;h=d.key if not j else SEA
        x=960+(j*2-1)*(332+r*111)
        shop(d,x,498,.66+.089*r,st.t+j,tone(STEEL,h,k))
        with d.pose(x,775+42*(1-k),opacity=k):
            d.txt(0,0,"八折  ·  16 元" if not j else "原价  ·  20 元",56,LILAC if not j else SEA,"center")
    with d.pose(960,492,opacity=r):
        for j in (-1,1):d.line(j*56,0,j*110,0,LILAC,4)
        with d.pose(angle=45+270*a):
            d.rect(-41,-41,82,82,FRAME,14)
            for u,w in [(-20,-20),(20,20),(0,0)]:d.disc(u,w,7,INK)
    d.txt(960,613,"同期",37,SOFT,"center",b)

def finish(d,st,v):
    gap=st.at(1,.5,-.08);fee=st.at(1,.56,1.07);buy=st.at(2,.64,-.13);one=st.at(3,.61);two=st.at(4,.5,-.12)
    with d.pose(-270*buy,0,opacity=1-buy):
        d.txt(960,197,"每店每天，促销多带来多少？",64,PAPER,"center")
        for j,(x,col,text,sub,p) in enumerate([(424,LILAC,"八折组","日均贡献变化",st.enter(.56,.14)),(960,SEA,"原价组","日均贡献变化",st.enter(.56,.86)),(1496,WARM,"额外费用","每店每日分摊",fee)]):
            with d.pose(x,505,opacity=p):
                d.glow(0,0,276,col,.25)
                d.arc(0,0,184,-90,p*360,col,4)
                d.txt(0,-38,text,52,col,"center")
                d.txt(0,43,sub,39,PAPER,"center")
        for x,p in [(692,gap),(1228,fee)]:
            d.line(x-32*p,505,x+32*p,505,PAPER,9,p)
        d.txt(960,787,"变化 = 活动期 − 活动前",41,SOFT,"center",st.enter(.4,1.04))
    with d.pose(0,0,opacity=buy):
        x=1295+276*(1-buy);y=509
        d.glow(x,y,472,d.key,.35)
        d.oval(x,y,334,258,LILAC,.18,2)
        for i in range(2):
            with d.pose(x,y,1,st.t*24+i*180):
                h=SEA if i==0 else LILAC
                d.arc(0,0,302,8,149,h,4,.68)
                with d.pose(angle=157):
                    d.poly([(302,17),(289,-5),(315,-5)],h)
                d.star(302,0,15,h,.64)
                d.signal(0,302,9,h)
        cup(d,x,y+21-9*sin(st.t*2.2),.74,st.t,PURPLE,-8+12*two)
        with d.pose(173,482,opacity=1-one):
            d.txt(0,-113,"活动结束后",57,SOFT)
            d.txt(0,30,"原价复购率",111,SEA)
        with d.pose(179,460,opacity=one):
            d.txt(0,-54,"今天多卖一杯",82,PAPER)
            d.line(2,55,162+two*435,55,LILAC,5)
            d.txt(0,169+14*(1-two),"下次还会来吗？",95,SEA,a=two)

VIEWS={"cafe":cafe,"split":split,"result":result,"cycle":cycle,"trial":trial,"finish":finish}


def tall_cafe(d,st,v):
    shop(d,540,887,.96+.1*st.enter(.6),st.t,d.key)
    d.txt(540,297,"全场八折",106,LILAC,"center")
    gain=st.at(1,.77,.4)
    d.txt(540,478,f"销量 +{round(50*gain)}%",109,SEA,"center",st.at(1))
    d.txt(540,1342,"划算吗？",100,PAPER,"center",st.at(2))


def tall_split(d,st,v):
    change=st.at(4,.94,.08)
    price=20-round(4*change)
    h=d.blend(LILAC,WARM,change)
    cup(d,540,573-11*sin(st.t*1.6),.92,st.t,d.blend(d.key,WARM,change),-7+10*change)
    d.txt(540,907,f"每杯售价 {price} 元",72,PAPER,"center")
    for j in range(20):
        x=104+44*j
        d.rect(x,1010,36,96,d.palette.track,6)
        if j<price:
            col=d.blend(LILAC,SOFT,st.at(1)) if j<12 else h
            d.rect(x,1010,36,96,col,6,st.enter(.4,.019*j))
    d.txt(339,1208,"变动成本 12 元",51,SOFT,"center",st.at(1))
    d.txt(786,1208,f"贡献 {price-12} 元",55,h,"center",st.at(2))
    d.txt(540,1357,"先覆盖固定成本",46,PAPER,"center",st.at(3)*(1-change))
    d.txt(540,1357,"单杯贡献减半",50,WARM,"center",st.at(5))


def tall_result(d,st,v):
    d.txt(540,270,"一天的边际贡献",78,PAPER,"center")
    d.txt(310,412,"营收 +20%",53,SEA,"center",st.at(1))
    d.txt(767,412,"贡献 −25%",53,WARM,"center",st.at(2))
    for i,(label,n,amount,col,k) in enumerate([("原价",100,8,LILAC,0),("八折",150,4,WARM,2),("追平",200,4,SEA,3)]):
        p=st.hit(k,.58)
        with d.pose(90,604+i*292,opacity=st.at(1 if i==1 else k)):
            d.txt(0,0,label,54,col)
            d.txt(164,0,f"{n} 杯 × {amount} 元",46)
            d.txt(898,-3,f"{n*amount} 元",72,col,"right",p)
            d.rect(0,84,900,66,d.palette.track,8)
            d.grad(0,84,900*n*amount/800*p,66,d.blend(INK,col,.47),col,8)


def tall_cycle(d,st,v):
    goal,cut,win,loss,more,end=[st.at(k) for k in range(1,7)]
    d.txt(540,248,"团队为什么又想打折？",70,PAPER,"center",1-goal)
    d.txt(540,248,"每日贡献目标 800 元",65,PAPER,"center",goal)
    d.txt(540,743,"八折后只剩 600 元",73,WARM,"center",1-cut)
    with d.pose(opacity=cut):
        for y,name,h in [(467,"贡献缺口 200 元",WARM),(1107,"下一轮加大折扣",LILAC)]:
            d.glow(540,y,263,h,.24)
            d.rect(308,y-76,464,152,INK,55)
            d.rect(308,y-76,464,152,h,55,1,4)
            d.txt(540,y,name,50,h,"center")
        arrow(d,(540,550),(540,1021),LILAC,5,cut,st.t*.5)
        for j,(x,col,level,caption,sub) in enumerate([(140,SEA,win,"销量增加","缺口可能缩小"),(940,WARM,loss,"单杯贡献下降","缺口可能扩大")]):
            with d.pose(opacity=level*(1-.34*more if j==0 else 1)):
                path(d,[(540,1194),(540,1330),(x,1285),(x,1115)],st.t*.53,col,1)
                path(d,[(x,666),(x,455),(x,460),((298 if not j else 782),467)],st.t*.53,col,1)
                d.line(x,1116,x,940,col,5)
                cx=233 if not j else 847
                d.txt(cx,766,caption,48,col,"center")
                d.txt(cx,856,sub,40,col,"center")
        d.txt(540,1390,"销量补不上单杯损失",46,WARM,"center",more)
        if end:d.signal(540,550+471*(st.since(6)*.65%1),13,WARM,end)


def tall_trial(d,st,v):
    r=st.at(1)
    d.txt(540,258,"这次促销，值得继续吗？",69,PAPER,"center",1-r)
    d.txt(540,258,"相近门店配对，随机分组",66,PAPER,"center",r)
    for i,(name,col,price) in enumerate([("八折",LILAC,16),("原价",SEA,20)]):
        y=620+i*539
        p=st.at(i+2)
        shop(d,340,y,.636,st.t+i,d.blend(SOFT,col,p))
        d.txt(796,y-55,name,60,col,"center",p)
        d.txt(796,y+49,f"{price} 元",80,PAPER,"center",p)
    d.line(87,872,992,872,SOFT,2,.45*r)


def tall_finish(d,st,v):
    buy=st.at(2)
    with d.pose(opacity=1-buy):
        d.txt(540,280,"每店每天，促销多带来多少？",62,PAPER,"center")
        for i,(name,value,col,p) in enumerate([
                ("八折组","日均贡献变化",LILAC,st.enter()),
                ("原价组","日均贡献变化",SEA,st.enter(.5,.7)),
                ("额外费用","每店每日分摊",WARM,st.at(1,.48,.93))]):
            y=538+i*302
            with d.pose(opacity=p):
                d.txt(136,y,name,58,col)
                d.txt(942,y,value,47,PAPER,"right")
                if i:d.line(484,y-151,596,y-151,PAPER,8,st.at(1))
        d.txt(540,1360,"变化 = 活动期 − 活动前",48,SOFT,"center")
    with d.pose(opacity=buy):
        cup(d,540,785-11*sin(st.t*1.7),1.12,st.t,d.key,-7+10*st.at(4))
        d.txt(540,292,"活动结束后",60,SOFT,"center",1-st.at(3))
        d.txt(540,292,"今天多卖一杯",90,PAPER,"center",st.at(3))
        d.txt(540,1283,"原价复购率",90,SEA,"center",1-st.at(3))
        d.txt(540,1283,"下次还会来吗？",90,SEA,"center",st.at(4))


PORTRAIT_VIEWS={"cafe":tall_cafe,"split":tall_split,"result":tall_result,
                "cycle":tall_cycle,"trial":tall_trial,"finish":tall_finish}
