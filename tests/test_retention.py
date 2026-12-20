"""No accounts, TTS or real viewer answers are required."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from copy import deepcopy

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import casebook,retention,screencheck,shotplan,story,trialcut,voice

class Retention(unittest.TestCase):
    def setUp(self):
        self.spec=dict(title="一杯多少钱",data=dict(price=18,paid=9),
            scenes=[dict(view="focus",headline="同款拿铁",chapter="拿铁",lines=[
                dict(id="q",text="这杯多少钱？",speaker="客人"),
                dict(id="a",text="九块。",speaker="店员",beats={"bill":dict(word="九块",action="举起小票")})])])
        self.guide=dict(retention=dict(visible=[["¥{{price}}"],["¥{{paid}}"]],
                    turns=[dict(ask="q",answer="a",beat="bill",by=2.1)]))
        self.track=dict(fps=30,frames=100,panels=[dict(start=0,end=100,lines=[
            dict(id='q',text="这杯多少钱？",start=0,end=40),
            dict(id='a',text="九块。",start=60,end=90,beats={'bill':dict(frame=65)})])])

    def test_dialogue_and_different_routes(self):
        self.assertEqual(retention.plan(self.guide,self.spec,"demo")["route"],"dialogue")
        self.assertNotEqual(story.brief('收银员培训')["attention"],story.brief("新版产品演示")["attention"])
        self.assertEqual(story.brief("天天来买咖啡，怎么反而贵了")["attention"]["sound"],"原声开场")

    def test_customer_comparison_and_intent(self):
        ask="天天来买咖啡，怎么比两个月没来的人贵？"
        self.assertEqual(story.brief(ask)["attention"],retention.suggest("dialogue"))
        self.assertEqual(story.brief("收银员培训，"+ask)["attention"],retention.suggest("procedure"))
        self.assertEqual(story.brief("咖啡豆成本变贵，为什么毛利还在涨")["attention"],retention.suggest("contrast"))

    def test_early_evidence_and_recalculation(self):
        p=retention.plan(self.guide,self.spec,"contrast")
        self.assertEqual(p["visible"],[["¥18"],["¥9"]])
        self.spec['data']['paid']=8
        self.assertEqual(retention.plan(self.guide,self.spec,"net")['visible'][1],["¥8"])
        rec=lambda f,labels:dict(frame=f,scored=True,labels=labels)
        marks=retention.evidence([rec(0,["¥18"]),rec(15,["¥9"]),rec(30,["￥18","¥9.5"])],p["visible"])
        self.assertIsNone(marks["first_together"])
        self.assertEqual(marks["missing"],[])
        self.assertFalse(retention._match("19","9"))
        self.assertFalse(retention._match("¥90","¥9"))
        self.assertFalse(retention._match("-9","9"))
        self.assertTrue(retention._match("实付 ￥ 9 元","¥9"))
        both=["¥18","¥9"]
        marks=retention.evidence([rec(0,both),rec(15,[]),rec(30,both),rec(55,both)],p["visible"])
        self.assertEqual(marks["repeated_from"],30)

    def test_no_bonus_for_unrelated_numbers(self):
        def rate(labels):
            return shotplan._readiness([dict(frame=f,coverage=.2,labels=labels,small=0,
                movement=.03) for f in (0,15,30)],'同款咖啡多少钱？')["score"]
        self.assertEqual(rate([]),rate(["订单","×1","2025"]))
        crowded=dict(hook=1,score=88,first_visible_frame=0,cautions=[],comparison={"repeated_from":None})
        clear=dict(hook=2,score=75,first_visible_frame=0,cautions=[],comparison={"repeated_from":15})
        self.assertEqual(shotplan._preferred([crowded,clear]),2)
        self.assertEqual(shotplan._preferred([crowded,{**clear,"crowded":True}]),1)
        clear['comparison']['repeated_from']=55
        self.assertEqual(shotplan._preferred([crowded,clear]),1)

    def test_real_beat_deadline(self):
        p=retention.plan(self.guide,self.spec,"net")
        r=retention.inspect(dict(retention=p),self.track,{}, {})
        self.assertAlmostEqual(r["turns"][0]["reveal"],2.167)
        self.assertEqual(r["turns"][0]["beat"],"bill")
        self.assertIn("目标",r["warnings"][0])
        self.assertIn("九块",r["questions"][0]["next"])
        self.assertNotIn("score",r)
        del self.track["panels"][0]["lines"][1]['beats']
        with self.assertRaisesRegex(ValueError,"动作"):retention.inspect(dict(retention=p),self.track,{}, {})

    def test_reject_stale_or_reversed_cues(self):
        for k,v in [('by',True),('ask','missing'),('answer','q'),('beat','gone')]:
            g=deepcopy(self.guide)
            g["retention"]["turns"][0][k]=v
            with self.assertRaises(ValueError):retention.plan(g,self.spec,"demo")
        for bad in [True, ["q"],["q","q"],["a","missing"]]:
            with self.assertRaises(ValueError):retention.plan({"retention":{"try_order":bad}},self.spec,"demo")

    def test_secondary_cuts_never_replace_user_copy(self):
        raw=deepcopy(self.spec)
        raw["scenes"][0]["lines"][0].update(locked=True,text="看到最后，你就知道这杯多少钱？")
        with tempfile.TemporaryDirectory() as d:
            casebook.save(Path(d)/"story.json",dict(openings=["这杯多少钱？"]))
            draft,r=story.plan(raw,Path(d),fresh=True)
        self.assertEqual(draft,raw)
        self.assertEqual(r["recommended"],2)
        self.assertEqual(r["selected"],1)

    def test_long_visual_hold_excludes_credits(self):
        self.assertFalse(screencheck._still_spans([False]+[True]*80,0,self.track))
        self.track['panels'][0]["lines"][-1]["end"]=300
        spans=screencheck._still_spans([False]+[True]*32,0,self.track)
        self.assertEqual(len(spans),1)
        self.assertEqual(spans[0]["start"],0)
        self.assertFalse(screencheck._still_spans(([False]+[True]*4)*12,0,self.track))

    def test_recut_uses_whole_lines(self):
        original=deepcopy(self.track)
        parts=trialcut.select(self.track,['a','q'])
        self.assertEqual(parts[0][:2],(59,93))
        self.assertEqual(parts[1][:2],(0,43))
        self.assertEqual(self.track,original)
        for malformed in [['q','q'],['bad','q'],['q']]:
            with self.assertRaises(ValueError):trialcut.select(self.track,malformed)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'ffmpeg')
    def test_real_auto_with_alternative(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'工程'
            p.mkdir()
            storyfile=self.guide["retention"]
            storyfile['try_order']=['a','q']
            storyfile['visible']=[["同款拿铁"]]
            for cue in self.spec['scenes'][0]['lines']:
                cue.pop("speaker")
                cue["audio"]=cue["id"]+".wav"
                voice.save_wave(p/cue["audio"],np.sin(np.arange(voice.HZ)/16)*.20)
            self.spec["identity"]={"open_sound":"tap","music":{"style":"warm","start":"after_first_line"}}
            casebook.save(p/'episode.json',self.spec)
            casebook.save(p/'story.json',self.guide)
            proc=subprocess.run([sys.executable,"-B","-X","utf8",str(ROOT/'scripts/studio.py'),"auto",str(p),
                "--height","540","--output",str(p.parent/'outputs')],capture_output=True,text=True,encoding="utf8",timeout=120)
            self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
            checks=p/"checks"
            read=lambda name:json.loads((checks/name).read_text(encoding="utf8"))
            review=read("retention.json")
            self.assertEqual(review,read("report.json")["retention"])
            self.assertEqual([x["id"] for x in review["trial"]["shots"]],['a','q'])
            self.assertEqual(read('story-report.json')['beats'][0]["lines"][0],"这杯多少钱？")
            self.assertTrue((checks/'trial.mp4').is_file())
            self.assertTrue((p/'render/episode.mp4').is_file())
            self.assertEqual(len(list((p.parent/'outputs').rglob("*.mp4"))),1)
            d=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(checks/"trial.mp4")]))
            self.assertEqual(len(d["streams"]),2)
            for stream in d["streams"]:
                self.assertAlmostEqual(float(stream["duration"]),review["trial"]["seconds"],delta=.04)
