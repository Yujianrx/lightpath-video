"""Vector drawing helpers for a 1920 x 1080 scene. All animation is time-addressable."""
from pathlib import Path
from functools import lru_cache
from contextlib import contextmanager
import math, random
import skia as s
import numpy as np
import themes

PAPER="#F4F4FF"
LILAC="#B69AFF"
VIOLET="#915DFF"
SEA="#64F0D0"
WARM="#FF957D"
SOFT="#ABA9C6"
INK="#070812"
FONTDIR=Path(__file__).resolve().parents[1]/"assets"
faces=[s.Typeface.MakeFromFile(str(FONTDIR/n)) for n in ("SourceHanSansCN-Bold.otf","BarlowCondensed-SemiBold.ttf")]
if not all(faces): raise FileNotFoundError("请检查 assets 中的中英文字体")
def sat(z):return min(1.,max(0.,z))
def ease(x):
    t=sat(x);return t*t*(3-2*t)
def mix(a,b,k):return a+(b-a)*k
def tone(a,b,k):
    return "#"+"".join(f"{round(mix(int(a[j:j+2],16),int(b[j:j+2],16),sat(k))):02x}" for j in (1,3,5))
@lru_cache(256)
def rgb(css):return int(css[1:],16)
def color(css,a=1):return rgb(css)|(int(sat(a)*255+.5)<<24)

@lru_cache(160)
def font(size,digits=False):
    f=s.Font(faces[int(digits)],size)
    f.setSubpixel(True);f.setHinting(s.FontHinting.kNone)
    f.setEdging(s.Font.Edging.kAntiAlias)
    return f

def measure(txt,sz,num=False):return font(round(sz,1),num).measureText(str(txt))
def sheet(w,h):
    data=np.empty((h,w,4),np.uint8)
    surface=s.Surface.MakeRasterDirect(s.ImageInfo.MakeN32Premul(w,h),data)
    return data,surface

class Brush:
    def __init__(self,canvas,accent=VIOLET,theme="classic"):
        self.c=canvas;self.key=accent;self.op=1
        self.palette=themes.get_theme(theme)
        self._colours=themes.replacements(theme)
    def resolve(self,h):
        return self._colours.get(h,h)
    def blend(self,a,b,k):
        return tone(self.resolve(a),self.resolve(b),k)
    @contextmanager
    def pose(self,x=0,y=0,k=1,angle=0,opacity=1):
        before=self.op
        self.c.save();self.c.translate(x,y)
        if angle:self.c.rotate(angle)
        if k!=1:self.c.scale(k,k)
        self.op*=sat(opacity)
        try: yield self
        finally:self.c.restore();self.op=before
    def pen(self,h,a=1,w=0):
        p=s.Paint(AntiAlias=True,Color=color(self.resolve(h),a*self.op))
        if w:
            p.setStyle(s.Paint.kStroke_Style);p.setStrokeWidth(w);p.setStrokeCap(s.Paint.kRound_Cap);p.setStrokeJoin(s.Paint.kRound_Join)
        return p
    def line(self,x,y,u,v,h=PAPER,w=3,a=1):
        self.c.drawLine(x,y,u,v,self.pen(h,a,w))
    def rect(self,x,y,b,d,h,r=0,a=1,w=0):
        if b<=0 or d<=0:return
        self.c.drawRoundRect(s.Rect.MakeXYWH(x,y,b,d),r,r,self.pen(h,a,w))
    def disc(self,x,y,r,h=PAPER,a=1,w=0):
        if r>0:self.c.drawCircle(x,y,r,self.pen(h,a,w))
    def oval(self,x,y,rx,ry,h,a=1,w=0):
        self.c.drawOval(s.Rect.MakeLTRB(x-rx,y-ry,x+rx,y+ry),self.pen(h,a,w))
    def arc(self,x,y,r,fr,span,h=PAPER,w=4,a=1):
        self.c.drawArc(s.Rect.MakeXYWH(x-r,y-r,r*2,r*2),fr,span,False,self.pen(h,a,w))
    def poly(self,points,h,w=0,a=1,closed=True):
        path=s.Path();path.moveTo(*points[0])
        for pt in points[1:]:path.lineTo(*pt)
        if closed:path.close()
        self.c.drawPath(path,self.pen(h,a,w))
    def curve(self,pts,h=PAPER,w=3,a=1):
        path=s.Path();path.moveTo(*pts[0])
        for j in range(1,len(pts),3): path.cubicTo(*pts[j],*pts[j+1],*pts[j+2])
        self.c.drawPath(path,self.pen(h,a,w))
    def glow(self,x,y,r,h=VIOLET,a=.5):
        if r<=0 or a*self.op<.001:return
        h=self.resolve(h)
        p=s.Paint(AntiAlias=True)
        p.setShader(s.GradientShader.MakeRadial((x,y),r,[color(h,a*self.op*f) for f in [1,.37,.08,0]],[0,.38,.74,1]))
        self.c.drawCircle(x,y,r,p)
    def grad(self,x,y,b,d,h1,h2,r=0,a=1,vertical=False):
        if b<=0 or d<=0:return
        h1,h2=self.resolve(h1),self.resolve(h2)
        p=s.Paint(AntiAlias=True)
        p.setShader(s.GradientShader.MakeLinear([(x,y),(x,y+d) if vertical else (x+b,y)],[color(h1,a*self.op),color(h2,a*self.op)]))
        self.c.drawRoundRect(s.Rect.MakeXYWH(x,y,b,d),r,r,p)
    def txt(self,x,y,txt,sz,h=PAPER,align="left",a=1,num=False,limit=None):
        if txt is None or self.op*a<.001: return 0
        txt=str(txt)
        if limit: sz=min(sz,sz*limit/max(1,measure(txt,sz,num)))
        f=font(round(sz,1),num); width=f.measureText(txt)
        x-=width*{"left":0,"center":.5,"right":1}[align]
        self.c.drawString(txt,x,y+sz*(.35 if num else .37),f,self.pen(h,a))
        return width
    def star(self,x,y,r,h=PAPER,a=1):
        self.poly([(x,y-r),(x+r*.22,y-r*.21),(x+r,y),(x+r*.22,y+r*.21),(x,y+r),(x-r*.22,y+r*.21),(x-r,y),(x-r*.22,y-r*.21)],h,a=a)
    def signal(self,x,y,r=8,h=SEA,a=1):
        self.glow(x,y,r*4.5,h,a*.6);self.disc(x,y,r,h,a);self.disc(x,y,r*.55,PAPER,a)

class Stage:
    def __init__(self,p,timeline,index,n):
        self.p=p;self.plan=timeline;self.i=index; self.n=n
        self.part=timeline["panels"][index]
        self.t=(n-self.part["start"])/30
        self.len=(self.part["end"]-self.part["start"])/30
        self.lines=self.part["lines"]
        self.u=sat(self.t/self.len)
        self.beat=max(0,sum(n>=v["start"] for v in self.lines)-1)
    def since(self,k):
        if k>=len(self.lines):return -100
        return (self.n-self.lines[k]["start"])/30
    def at(self,k,duration=.52,delay=0):
        return ease((self.since(k)-delay)/duration)
    def hit(self,k,duration=.42,delay=0,fallback=0):
        """Start an animation at the sync word; fallback is relative to cue start."""
        if k>=len(self.lines):return 0
        cue=self.lines[k]
        at=cue.get("hit",cue["start"]+30*fallback)
        return ease(((self.n-at)/30-delay)/duration)
    def beat_time(self,k,name):
        """Signed seconds from a named action in one spoken line."""
        if not 0 <= k < len(self.lines) or name not in self.lines[k].get("beats",{}):
            raise ValueError(f"第 {k+1} 句缺少动作 {name}，请检查 beats。")
        return (self.n-self.lines[k]["beats"][name]["frame"])/30
    def beat_at(self,k,name,duration=.42,delay=0):
        if duration<=0:raise ValueError("动作时长需要大于零。")
        return ease((self.beat_time(k,name)-delay)/duration)
    def enter(self,duration=.55,delay=0): return ease((self.t-delay)/duration)
    def by(self,k):
        if k>=len(self.lines):return 0
        cue=self.lines[k]
        start=cue.get("hit",cue["start"])
        return sat((self.n-start)/max(1,cue["end"]-start))

def badge(d,x,y,scale=1,phase=0):
    with d.pose(x,y,scale,-30):
        d.oval(0,0,33,16,PAPER,.93,3)
        d.oval(0,0,17,33,LILAC,.95,3)
        d.disc(0,0,6,d.key)
        d.star(33*math.cos(phase),16*math.sin(phase),9,SEA)

class Background:
    def __init__(self,w,h,key,theme="classic"):
        self.w=w;self.h=h
        self.theme=theme
        self.key=key
        self.vw,self.vh=(1080,1920) if h>w else (1920,1080)
        surf=s.Surface(w,h);c=surf.getCanvas();c.scale(w/self.vw,h/self.vh)
        d=Brush(c,key,theme);c.clear(color(d.palette.background))
        if theme=="cream":
            d.grad(0,0,self.vw,self.vh,"#D7F6EC","#FFEFCE",vertical=True)
            self.bg=surf.makeImageSnapshot()
            return
        d.glow(1390*self.vw/1920,425*self.vh/1080,794,"#452784",.37)
        d.glow(285*self.vw/1920,795*self.vh/1080,660,"#132A4E",.32)
        if theme=="ember":
            # A single cached wash keeps the foreground motion legible.
            d.glow(.52*self.vw,.46*self.vh,580,d.palette.track,.21)
            self.bg=surf.makeImageSnapshot()
            return
        for j in range(1,40 if h>w else 22):
            for i in range(1,22 if h>w else 40):
                x=i*48;y=j*48
                d.disc(x,y,1.4,"#857FB4",.14+.18*((i+3*j)%5==0))
        self.bg=surf.makeImageSnapshot()
        rng=random.Random(1291)
        self.dust=[(rng.randrange(1900),rng.uniform(2,7),rng.randint(1,3)) for _ in range(24)]
    def draw(self,d,sec):
        d.c.save()
        d.c.scale(self.vw/self.w,self.vh/self.h)
        d.c.drawImage(self.bg,0,0)
        d.c.restore()
        if self.theme in ("ember","cream"):
            return
        wave=[[],[],[],[]]
        for i in range(85):
            x=i*24-38+((sec*8)%24)
            for j in range(7):
                y=self.vh-305+j*24+48*math.sin(x*.0038+j*.22+sec*.44)+10*math.sin(x*.014-sec*.5)
                wave[(i+2*j)%4].append((x,y))
        for b,points in enumerate(wave):
            d.c.drawPoints(s.Canvas.kPoints_PointMode,points,d.pen("#9A80F8",.12+b*.035,3.5))
        for x,rate,r in self.dust:
            d.disc((x+sec*rate)%self.vw,120+(x*53%(self.vh-370)),r,"#C8B9FA",.32+.16*math.sin(sec*1.22+x))

def chrome(d,st,spec):
    n=st.n;total=st.plan["panels"][-1]["end"]
    if spec.get("series"):
        badge(d,107,77,.8,n/38)
        d.txt(158,76,spec["series"],32,"#DBDAF4",limit=755)
    if spec.get("note"):
        d.txt(1830,77,spec["note"],29,SOFT,"right",limit=700)
    for cue in st.lines:
        if cue["start"]<=n<cue["end"]:
            text=cue["text"]
            if spec.get("burn",True):
                if spec.get("theme")!="cream":
                    d.txt(962,931,text,53,"#000000","center",limit=1680)
                d.txt(960,928,text,53,PAPER,"center",limit=1680)
            break
    parts=st.plan["chapters"]
    for i,c in enumerate(parts):
        b=parts[i+1]["start"] if i+1<len(parts) else total
        x=84+1752*c["start"]/total
        end=84+1752*b/total-9
        completion=sat((n+1-c["start"])/(b-c["start"]))
        on=c["start"]<=n<b
        width=end-x
        d.rect(x,994,width,5,"#34344C",3)
        d.grad(x,993,width*completion,7,d.key,"#CDBAFF",4)
        if on:d.signal(x+width*completion,996,6,LILAC)
        d.txt((x+end)/2,1030,c["name"],29,PAPER if on else SOFT,"center",1 if on else .79,limit=width-4)
