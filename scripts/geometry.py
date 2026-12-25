"""Fixed-perimeter rectangle. Continuous geometry, discrete measurement stops."""
import math
from ink import PAPER, LILAC, SOFT, SEA, ease, sat, font


def validate(v):
    half = v.get("semiperimeter")
    if type(half) is not int or not 4 <= half <= 24:
        raise ValueError("围绳镜头需要 4 至 24 的整数半周长")
    for key in ("start_side","end_side"):
        if type(v.get(key)) is not int or not 0 < v[key] < half:
            raise ValueError("围绳镜头边长应为小于半周长的正整数")
    text = v.get("headline")
    if (not isinstance(text,str) or not 1<=len(text.strip())<=20
            or len(text.splitlines())!=1 or 0 in font(50).textToGlyphs(text)):
        raise ValueError("围绳镜头需要不超过20字的单行标题")


def sides(v, progress):
    h = v["start_side"] + (v["end_side"]-v["start_side"]) * ease(sat(progress))
    return v["semiperimeter"]-h, h


def draw(d,st,v,portrait):
    cx,cy = (540,793) if portrait else (702,515)
    half = v["semiperimeter"]
    w0, h0 = sides(v,0)
    w1, _ = sides(v,1)
    # Fit both endpoints once. Keep the scale of each grid cell fixed in motion.
    size = 730/(half-1) if portrait else min(810/(half-1),470/max(half/2,h0,v["end_side"]))
    delay = .38
    if "stretch" in st.lines[0].get("beats",{}):
        delay = st.t-st.beat_time(0,"stretch")-.09
    t = sat((st.t-delay)/min(1.45,max(.18,st.len-delay-.5)))
    w,h = sides(v,t)
    top = 242 if portrait else 163
    d.txt(540 if portrait else 960,top,v["headline"],79 if portrait else 70,PAPER,"center",
          limit=930 if portrait else 1540)
    mx,my = (540,1294) if portrait else (1470,470)
    d.txt(mx,my-62,"周长  "+str(2*half)+" 米",52,SOFT,"center")
    if t==0 or t==1 or w0==w1:
        d.txt(mx,my+52,f"{int(w*h)} 平方米",89,LILAC,"center",limit=618)
    else:
        d.txt(mx,my+52,"面积在变",65,LILAC,"center")
    x,y = cx-w*size/2, cy-h*size/2
    if t>0 and w0!=w1:
        d.rect(cx-w0*size/2,cy-h0*size/2,w0*size,h0*size,SOFT,0,.33,3)
    d.rect(x,y,w*size,h*size,SEA,0,.12)
    for i in range(1,math.ceil(w)):
        d.line(x+i*size,y,x+i*size,y+h*size,SEA,2,.57)
    for i in range(1,math.ceil(h)):
        d.line(x,y+i*size,x+w*size,y+i*size,SEA,2,.57)
    d.rect(x,y,w*size,h*size,SEA,0,1,5)
    # A marker traveling a constant distance per second along the actual boundary.
    points = [(x,y),(x+w*size,y),(x+w*size,y+h*size),(x,y+h*size),(x,y)]
    px,py = x,y
    distance = (st.t/3.4 % 1)*2*half*size
    for (ax,ay),(bx,by) in zip(points,points[1:]):
        length = math.hypot(bx-ax,by-ay)
        q = sat(distance/length)
        if distance>0:
            px,py = ax+q*(bx-ax),ay+q*(by-ay)
            d.line(ax,ay,px,py,LILAC,6)
        distance -= length
    d.signal(px,py,10,LILAC)
    if t==0 or t==1 or w0==w1:
        d.txt(cx,y-42,f"{int(w)} 米",46,PAPER,"center")
        d.txt(x+w*size+76,cy,f"{int(h)} 米",46,PAPER,"center",limit=130)


def landscape(d,st,v):
    draw(d,st,v,False)


def vertical(d,st,v):
    draw(d,st,v,True)


VIEWS = {"rope":landscape}
PORTRAIT_VIEWS = {"rope":vertical}
