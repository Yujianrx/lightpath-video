"""Data changes must reach the drawing, the captions and the alternate opening."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import casebook, direction, ink, mechanisms as m, studio, voice


def sample(name):
    return json.loads((ROOT/"assets"/name/"episode.json").read_text(encoding="utf8"))


class Drawing(ink.Brush):
    def __init__(self,canvas):
        super().__init__(canvas)
        self.labels=[]

    def txt(self,x,y,txt,sz,h=ink.PAPER,align="left",a=1,num=False,limit=None):
        if a*self.op>.5:
            self.labels.append(str(txt))
        return super().txt(x,y,txt,sz,h,align,a,num,limit)


class Shots(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name)

    def render(self,spec,scene,line,tall=False):
        track=voice.build(spec,self.p,self.p,True)
        panel=track["panels"][scene]
        cue=panel["lines"][line]
        frame=cue["end"]-1
        w,h=(270,480) if tall else (480,270)
        data,surface=ink.sheet(w,h)
        c=surface.getCanvas()
        c.clear(0)
        c.scale(.25,.25)
        d=Drawing(c)
        v=spec["scenes"][scene]
        st=ink.Stage(d,track,scene,frame)
        views=m.PORTRAIT_VIEWS if tall else m.VIEWS
        views[v["view"]](d,st,v)
        self.assertTrue(data[:,:,3].any())
        self.assertFalse(data[:,[0,-1],3].any(),v["view"])
        self.assertFalse(data[[0,-1],:,3].any(),v["view"])
        return d.labels

    def test_variants(self):
        raw=sample("members")
        new=casebook.variant(raw,["return_now=50","trial=53"])
        report=casebook.diff(raw,new)
        self.assertEqual(len(report["invalidated"]),2)
        spec,_,_=studio.compile_spec(new,self.p)
        self.assertAlmostEqual(spec["data"]["rate_now"],100*50/260)
        self.assertIn("超过",spec["scenes"][1]["lines"][3]["text"])
        self.assertIn("五十人",spec["scenes"][1]["lines"][1]["read"])
        for tall in (False,True):
            self.assertIn("19.2%",self.render(spec,1,1,tall))
            self.assertIn("20.4%",self.render(spec,1,3,tall))
            self.assertEqual(self.render(spec,1,-1,tall).count("20%"),2)
        changed=casebook.variant(raw,["now=261"])
        spec=casebook.resolve(changed)
        self.assertEqual(spec["data"]["target"],53)
        self.assertNotIn("追平",spec["scenes"][1]["lines"][-1]["text"])

    def test_control_reversal(self):
        raw=sample("launch")
        new=casebook.variant(raw,["fresh=400","comparison=1040"])
        self.assertEqual(len(casebook.diff(raw,new)["invalidated"]),1)
        spec,_,_=studio.compile_spec(new,self.p)
        self.assertIn("400",spec["cover"]["lines"][0])
        self.assertIn("拖了后腿",spec["scenes"][2]["lines"][-2]["text"])
        for tall in (False,True):
            self.assertIn("新品  400 份",self.render(spec,1,-1,tall))
            self.assertIn("鸡腿饭  600 份",self.render(spec,1,-1,tall))
            self.assertIn("+40 单",self.render(spec,2,-1,tall))
        # Neither a fractional split nor a no-change comparison is an error.
        spec,_,_=studio.compile_spec(casebook.variant(raw,["fresh=333","comparison=1000"]),self.p)
        self.assertIn("鸡腿饭  667 份",self.render(spec,1,-1))
        self.assertEqual(self.render(spec,2,-1).count("持平"),2)

    def test_hooks_and_shots(self):
        for name in ("members","launch"):
            spec,views,_=studio.compile_spec(sample(name),self.p)
            alternate=direction.choose(spec,2)
            studio.check(alternate,views)
            for tall in (False,True):
                a=self.render(spec,0,-1,tall)
                b=self.render(alternate,0,-1,tall)
                self.assertNotEqual(a,b)
                self.render(spec,1,-1,tall)
                self.render(spec,2,-1,tall)

    def test_cover_bounds(self):
        data,surface=ink.sheet(400,400)
        d=ink.Brush(surface.getCanvas())
        for kind in ("members","launch"):
            for t in (0,.7,1.5,2.9):
                d.c.clear(0)
                m.emblem(d,kind,200,200,320,t)
                yy,xx=np.where(data[:,:,3])
                self.assertGreaterEqual(min(xx.min(),yy.min()),40)
                self.assertLess(max(xx.max(),yy.max()),360)

    def test_invalid(self):
        for name,key in (("members","target"),("launch","classic")):
            v=copy.deepcopy(casebook.resolve(sample(name))["scenes"][1])
            v["values"][key]+=1
            with self.assertRaises(ValueError):
                m.validate(v)
            del v["values"][key]
            with self.assertRaises(ValueError):
                m.validate(v)


if __name__=="__main__":
    unittest.main()
