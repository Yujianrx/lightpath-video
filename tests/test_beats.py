"""Multiple independent actions on one performed line, plus first-viewer structure."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import focus,ink,quality,voice,studio

class Beats(unittest.TestCase):
    def setUp(self):
        self.read="一句话，AI 就能做出动画？"
        self.cue=dict(text=self.read,source="recording",start=3,end=84)
        self.beats=dict(one=dict(word="一句话",action="弹出需求"),
                        who=dict(word="AI",action="点亮",box=[.2,.1,.45,.8]),
                        film=dict(word="动画",at=2.1,action="开播"))
    def mark(self,words=None):
        quality.validate_beats(self.beats,self.read)
        self.cue["_beats"]=self.beats
        quality.annotate([(self.cue,"AI",[(self.read,0,2.7)],[])],words,30)
        return self.cue["beats"]
    def test_independent_alignment(self):
        m=self.mark([[dict(word="一句话",start=0),dict(word="AI",start=.8),dict(word="就能做出动画",start=1.21)]])
        self.assertEqual([v["frame"] for v in m.values()],[3,27,66])
        self.assertEqual(m["who"]["source"],"transcript")
        self.assertEqual(m["film"]["source"],"manual")
        self.assertEqual(self.cue["hit"],27)
        s=ink.Stage(None,dict(panels=[dict(start=0,end=100,lines=[self.cue])]),0,27)
        self.assertEqual(s.beat_at(0,"who"),0)
        self.assertEqual(s.beat_at(0,"one"),1)
        self.assertAlmostEqual(s.beat_time(0,"film"),-1.3)
        with self.assertRaisesRegex(ValueError,"缺少动作"):s.beat_at(0,"unknown")
    def test_estimate_labeled(self):
        m=self.mark()
        self.assertEqual(m["who"]["source"],"estimated")
        self.assertEqual(m["one"]["source"],"part")
    def test_invalid_words_and_boxes(self):
        for k,v in (("word","字幕"),("at",True),("at",-1),("at",float("nan")),("action",""),("box",[.3,.1,.3,.4]),("box",[0,0,2,1])):
            obj={"sample":dict(self.beats["who"],**{k:v})}
            with self.assertRaises(ValueError):quality.validate_beats(obj,self.read)
        with self.assertRaisesRegex(ValueError,"重复"):quality.validate_beats(self.beats,self.read+self.read)
        self.beats["film"]["at"]=8
        with self.assertRaisesRegex(ValueError,"超出"):self.mark()
    def test_real_voice_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            a=np.sin(np.arange(voice.HZ*3)/10)*.18
            voice.save_wave(p/"a.wav",a)
            line=dict(text=self.read,audio="a.wav",beats=self.beats)
            spec=dict(title="动作词",burn=True,scenes=[dict(view="focus",headline="片头",chapter="开场",lines=[line],lead=0)])
            spec,_,_=studio.compile_spec(spec,p)
            row=voice.build(spec,p,p/"out")["panels"][0]["lines"][0]
            self.assertEqual(row["beats"]["film"]["frame"],63)
            spec["scenes"][0]["lines"][0]["beats"]["film"]["take_hash"]=row["take_hash"]
            voice.build(spec,p,p/"out")
            voice.save_wave(p/"a.wav",.7*a)
            with self.assertRaisesRegex(ValueError,"录音已变"):voice.build(spec,p,p/"out")
    def test_first_viewer(self):
        lens=dict(audience="第一次做短片",question="一句话能做出什么",payoff="得到一条视频",
                  signals=[["动画"]],steps=["tool","prompt"],proof=["show"])
        focus.validate({"focus":lens})
        lines=[dict(id=x,text=x,start=n*72,end=n*72+65) for n,x in enumerate(["hook","tool","prompt","show"])]
        focus.verify(dict(scenes=[dict(lines=lines)]),lens)
        writing=dict(focus=lens,warnings=[])
        focus.timeline(writing,dict(panels=[dict(lines=lines)]))
        self.assertEqual(writing["steps"][0]["seconds"],2.4)
        self.assertEqual(writing["evidence"][0]["seconds"],7.2)
        lines.insert(1,dict(id="brand",text="先介绍栏目"))
        with self.assertRaisesRegex(ValueError,"顺序"):focus.verify(dict(scenes=[dict(lines=lines)]),lens)
if __name__=="__main__":unittest.main()
