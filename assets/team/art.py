"""A missing order number, an accumulating queue, and a testable intervention."""
from ink import *
from diagrams import loop
from portrait import loop as tall_loop
from math import sin,cos
STONE="#363052"
DARK="#121426"
VIO="#7B4CDC"

def form(d,x,y,k,ang,t,flag,ok):
    color=tone(WARM,SEA,ok)
    with d.pose(x,y,k,ang):
        d.glow(0,-46,460,VIO,.47)
        d.rect(-226,-275,452,550,"#282347",28)
        d.rect(-226,-275,452,550,LILAC,28,1,4)
        d.rect(-204,-254,408,505,PAPER,16)
        d.rect(-95,-295,190,71,VIO,19)
        d.rect(-95,-295,190,71,PAPER,19,1,3)
        d.line(-41,-259,41,-259,PAPER,8)
        d.txt(-154,-152,"退款申请",45,DARK)
        for j in range(3):
            d.rect(-154,-84+37*j,(243,316,171)[j],13,"#BFBCD4",7)
        d.txt(-155,62,"订单号",34,STONE)
        d.rect(-159,107,317,91,DARK,12)
        if not ok:
            for l in range(10): d.line(-130+l*27,173,-118+l*27,173,LILAC,3)
        d.glow(147,117,123,color,.49*flag)
        d.rect(-159,107,317,91,color,12,flag,7)
        with d.pose(157,105,.85+.15*flag,opacity=flag):
            d.disc(0,0,46,DARK)
            d.disc(0,0,39,color)
            d.line(0,-17,0,4,DARK,8,1-ok)
            d.disc(0,18,5,DARK,1-ok)
            d.poly([(-16,0),(-4,11),(17,-13)],DARK,7,ok,False)
        if ok:
            number="N037-0847"[:round(ok*9)]
            d.txt(-8,148,number,55,SEA,"center",num=True)
        for j in range(3):
            d.star(-288+j*32,-180-j*54,(13+6*sin(t*3+j))*flag,SEA if j%2 else LILAC)
            
def refund(d,st,v):
    p=st.at(1,.56,-.02);q=st.at(1,.63,.79)
    x=1325+65*(1-st.enter(.7))
    for r in (2,1):
        with d.pose(x+43*r,477-15*r,1,4+7*r,opacity=.38+.16*r):
            d.rect(-205,-259,410,518,DARK,32)
            d.rect(-205,-259,410,518,LILAC,32,1,4)
    form(d,x,500+11*sin(st.t*1.7),.92+.08*p,-7+p*5,st.t,q,0)
    d.txt(159,330,"客服为什么",97)
    d.txt(151,485,"总在救火？",128,LILAC)
    with d.pose(396,713+20*(1-p),opacity=.75+.25*st.enter(.35)):
        d.rect(-222,-71,491,127,"#242044",38)
        d.poly([(-178,49),(-137,49),(-195,94)],"#242044")
        d.disc(-147,-8,39,SEA)
        d.arc(-147,-7,21,16,151,DARK,4)
        for j in (-1,1):d.disc(-147+j*11,-16,4,DARK)
        d.txt(-75,-11,"退款到哪了？",47,PAPER)

def feedback(d,st,v):
    # Keep all links visible while giving the floor to the current cause.
    st.beat=min(st.beat,3)%3 if st.beat<4 else -1
    loop(d,st,v)
    d.txt(955,753,"几天后",34,SOFT,"center",st.at(2,.51)*(1-st.at(3,.55)))

def repair(d,st,v):
    auto=st.at(1,.86,.47);test=st.at(2,.61);rate=st.at(3,.66,-.09)
    form(d,453-25*test,513,.88,-7+9*auto,st.t,1,auto)
    with d.pose(842,497,opacity=1-test):
        p=st.at(1,.54)
        d.txt(0,-105,"先查常见原因",76,PAPER,a=1-p)
        d.txt(0,45,"漏填有多频繁？",102,WARM,a=1-p)
        d.txt(0,-105,"改一步流程",76,PAPER,a=p)
        d.txt(0,45,"自动带出订单号",98,SEA,a=p)
        d.line(3,177,51+560*auto,177,LILAC,7)
    with d.pose(1225,491+46*(1-test),opacity=test):
        d.txt(0,-215,"前后各看两周",78,PAPER,"center")
        d.txt(0,-67,"每千张申请的漏填数",49,SEA,"center",rate)
        with d.pose(0,90,opacity=rate):
            d.txt(-109,-36,"漏填订单号的申请数",43,PAPER,"center")
            d.line(-339,17,125,17,LILAC,4)
            d.txt(-109,74,"同期退款申请总数",43,PAPER,"center")
            d.txt(160,16,"× 1000",57,LILAC)
        for j in range(28):
            k=st.at(2,.22,.044*j)
            d.rect(-342+j*24+(j//7)*6,250,17,25*k,SEA if j>=14 else LILAC,4,k)

VIEWS={"refund":refund,"loop":feedback,"repair":repair}


def tall_refund(d,st,v):
    d.txt(540,304,"客服为什么",75,PAPER,"center")
    d.txt(540,448,"总在救火？",113,LILAC,"center")
    form(d,540,928,1.07,-9+10*st.at(1),st.t,st.at(1,.52,.7),0)
    d.txt(540,1369,"退款到哪了？",64,SEA,"center")


def tall_repair(d,st,v):
    auto=st.at(1,.72,.46)
    test=st.at(2)
    form(d,540,709,.97,-7+8*auto,st.t,1,auto)
    d.txt(540,272,"漏填有多频繁？",76,WARM,"center",1-auto)
    d.txt(540,272,"自动带出订单号",76,SEA,"center",auto)
    d.txt(540,1116,"前后各看两周",54,PAPER,"center",test)
    with d.pose(opacity=st.at(3)):
        d.txt(540,1237,"每千张申请的漏填数",62,SEA,"center")
        d.txt(540,1356,"漏填的申请数 ÷ 同期申请数 × 1000",42,PAPER,"center")


PORTRAIT_VIEWS={"refund":tall_refund,"loop":tall_loop,"repair":tall_repair}
