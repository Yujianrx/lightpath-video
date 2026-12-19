"""Render every layout into a real Skia surface and check text in device space."""
import sys
import unittest
from pathlib import Path
import skia as sk

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import ink,layouts


class Measured(ink.Brush):
    def __init__(self,canvas):
        super().__init__(canvas)
        self.boxes=[]

    def txt(self,x,y,txt,sz,h=ink.PAPER,align="left",a=1,num=False,limit=None):
        width=super().txt(x,y,txt,sz,h,align,a,num,limit)
        if width:
            size=sz*min(1,(limit or width)/max(1,ink.measure(txt,sz,num)))
            left=x-width*{"left":0,"center":.5,"right":1}[align]
            box=sk.Rect.MakeXYWH(left,y-.5*size,width,size)
            self.boxes.append((str(txt),self.c.getTotalMatrix().mapRect(box)))
        return width


class Layouts(unittest.TestCase):
    def paint(self,v,portrait,frame):
        w,h=(1080,1920) if portrait else (1920,1080)
        surf=sk.Surface(w//4,h//4)
        canvas=surf.getCanvas()
        canvas.scale(.25,.25)
        brush=Measured(canvas)
        panel=dict(start=0,end=150,lines=[dict(start=0,end=150,text="预演")])
        st=ink.Stage(brush,dict(panels=[panel]),0,frame)
        views=layouts.PORTRAIT_VIEWS if portrait else layouts.VIEWS
        views["layout"](brush,st,v)
        for idx,(label,r) in enumerate(brush.boxes):
            self.assertGreaterEqual(r.left()*4,24,label)
            self.assertGreaterEqual(r.top()*4,159 if portrait else 111,label)
            self.assertLessEqual(r.right()*4,w-24,label)
            self.assertLessEqual(r.bottom()*4,1460 if portrait else 875,label)
            for old,s in brush.boxes[:idx]:
                self.assertFalse(sk.Rect.Intersects(r,s),(old,label))
        return [label for label,r in brush.boxes]

    def test_all_presets(self):
        self.assertEqual(len(layouts.CATALOG),36)
        self.assertEqual(len({v["group"] for v in layouts.CATALOG.values()}),6)
        for name,v in layouts.CATALOG.items():
            layouts.validate(v)
            for vertical in (False,True):
                for n in (0,48,120,149):
                    with self.subTest(name=name,frame=n,portrait=vertical):
                        self.assertIn(v["headline"],self.paint(v,vertical,n))

    def test_custom_values(self):
        for vertical in (False,True):
            for key,nums,final in [
                ("receipt",[0,0,0],"0元"),("formula",[13,17],"-4元"),
                ("balance",[90,4,5],"89人"),("timer",[90],"0秒"),
                ("queue",[8,6,7],"14人"),("scale",[100,0],"100元"),
                ("cross",[99,99,99,99],"99元"),
                ("matrix",[0,100,0,100,0,100],"西店")]:
                v=dict(layouts.CATALOG[key],numbers=nums)
                layouts.validate(v)
                with self.subTest(name=key,portrait=vertical):
                    self.assertIn(final,self.paint(v,vertical,149))

    def test_reject_invalid_values(self):
        for key,nums in (("meter",[3,0]),("sieve",[1,2,3]),("orbit",[60,101]),
                         ("balance",[10,10,21]),("donut",[0,0,0]),("formula",[1,float("nan")])):
            with self.assertRaises(ValueError):
                layouts.validate(dict(layouts.CATALOG[key],numbers=nums))

if __name__=="__main__":
    unittest.main()
