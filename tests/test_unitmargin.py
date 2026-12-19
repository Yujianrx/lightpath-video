"""Pure frame and arithmetic tests. Run with the same NumPy and Skia as studio."""
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import ink
import unitmargin


def values(before=100, extra=20, price=20, cost=10, discount=2):
    after = before+extra
    new_price = price-discount
    unit, new_unit = price-cost, new_price-cost
    total, new_total = before*unit, after*new_unit
    target = -(-round(total*100)//round(new_unit*100))
    return dict(before=before,extra=extra,after=after,price=price,cost=cost,discount=discount,
                new_price=new_price,unit=unit,new_unit=new_unit,total=total,new_total=new_total,
                lost=before*discount,added=extra*new_unit,delta=new_total-total,
                target=target,trial=target+1,trial_delta=(target+1)*new_unit-total)


class Brush(ink.Brush):
    def __init__(self, canvas):
        super().__init__(canvas)
        self.words = []

    def txt(self,x,y,txt,sz,h=ink.PAPER,align="left",a=1,num=False,limit=None):
        if a*self.op>.5:
            self.words.append(str(txt))
        return super().txt(x,y,txt,sz,h,align,a,num,limit)


class Margin(unittest.TestCase):
    def frame(self, key, data, n=267, vertical=False, offset=0):
        fn = unitmargin.PORTRAIT_VIEWS if vertical else unitmargin.VIEWS
        v = {"view":key,"values":data}
        unitmargin.validate(v)
        w,h = (270,480) if vertical else (480,270)
        pixels, surface = ink.sheet(w,h)
        canvas = surface.getCanvas()
        canvas.clear(0)
        canvas.scale(.25,.25)
        d = Brush(canvas)
        lines = [{"start":90*i,"end":90*(i+1),"hit":90*i+10+offset} for i in range(4)]
        panel = dict(view=key,start=0,end=375,lines=lines)
        st = ink.Stage(d,{"panels":[panel]},0,n)
        fn[key](d,st,v)
        self.assertTrue(pixels[:,:,3].any())
        self.assertFalse(pixels[:,[0,-1],3].any())
        self.assertFalse(pixels[[0,-1],:,3].any())
        return d.words

    def test_silent_open(self):
        for tall in [False, True]:
            for n in [0, 63, 89]:
                labels = self.frame("margin_hook",values(),n,tall)
                for text in ["100","120","1000","960","杯","元","贡献毛利"]:
                    self.assertIn(text,labels)
                if n:
                    self.assertIn("-40",labels)

    def test_sign_change(self):
        for tall in [False, True]:
            for extra,sign in [(20,"-40"),(25,"0"),(26,"+8"),(0,"-200"),(-10,"-280")]:
                a = values(extra=extra)
                labels = self.frame("margin_bridge",a,vertical=tall)
                self.assertIn(sign,labels)
                self.assertIn("-200",labels)
                self.assertIn(unitmargin._fmt(a["added"],True),labels)

    def test_motion_cues(self):
        for tall in [False, True]:
            a=values()
            cup = self.frame("margin_cup",a,vertical=tall)
            self.assertTrue({"20","18","8","-2","10"}.issubset(cup))
            self.assertNotIn("8",self.frame("margin_cup",a,178,tall))
            self.assertIn("刚好追平",self.frame("margin_target",a,154,tall))
            self.assertNotIn("刚好追平",self.frame("margin_target",a,121,tall,offset=26))
            for frame in [245,333]:
                labels=self.frame("margin_target",a,frame,tall)
                self.assertIn("126",labels)
                self.assertIn("+8",labels)

    def test_fractional_and_revised(self):
        a=values(before=101,extra=30)
        self.assertEqual(a["target"],127)
        labels=self.frame("margin_target",a,165)
        self.assertNotIn("刚好追平",labels)
        self.assertIn("+6",labels)
        for changes in [dict(price=20.5,cost=10.1,discount=2.3),dict(discount=-1),
                        dict(discount=0,extra=0),dict(before=1,price=15,cost=0,discount=14.99)]:
            for view in unitmargin.VIEWS:
                self.frame(view,values(**changes))

    def test_invalid(self):
        for bad in [dict(lost=201),dict(extra=3.5),dict(price=float("inf")),
                    dict(new_unit=0),dict(delta=40),dict(trial_delta=7),dict(target=124)]:
            with self.assertRaises(ValueError):
                unitmargin.validate({"view":"margin_hook","values":dict(values(),**bad)})
        unitmargin.validate({"view":"bars"})

if __name__ == "__main__":
    unittest.main()
