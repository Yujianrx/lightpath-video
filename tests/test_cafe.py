"""Exercise the shipped example, synchronized stage and seekable art."""
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import studio
import ink
import voice
import creamcat
from kinetics import contact,stamp


class Cafe(unittest.TestCase):
    def setUp(self):
        self.src=ROOT/"assets/cafe"
        self.raw=studio.load(self.src/"episode.json")

    def compile(self):
        return studio.compile_spec(self.raw,self.src)[:2]

    def test_cat_voice_travels_with_the_example(self):
        spec,_=self.compile()
        style,seed,_,ref=voice.voice_settings(spec,self.src)
        self.assertEqual(ref,self.src/"creamcat.wav")
        self.assertNotEqual(style,voice.DEFAULT_STYLE)
        self.assertNotEqual(seed,2026)
        self.assertIn(Path("creamcat.wav"),studio.delivery.input_files(self.src,spec,False))
        samples,_=voice.recording(ref,wav_only=True)
        self.assertGreater(len(samples),voice.HZ)
        plan=voice.plan_delivery(spec)
        self.assertNotEqual(plan[1,1][0][0][1],plan[2,1][0][0][1])
        default=voice.voice_settings({},self.src)
        self.assertNotEqual(default[-1],ref)
        self.assertEqual(default[0],voice.DEFAULT_STYLE)
        spec["scenes"][0]["lines"][0]["audio"]="creamcat.wav"
        self.assertNotIn((0,0),voice.plan_delivery(spec))

    def test_unrelated_old_projects_unchanged(self):
        for sample in ("halfprice","perimeter"):
            root=ROOT/"assets"/sample
            original=studio.load(root/"episode.json")
            spec,views,_=studio.compile_spec(original,root)
            self.assertNotIn("cafe",views)
            self.assertTrue(all(s["view"] in views for s in spec["scenes"]))

    def test_break_even(self):
        for cost,need in ((0,1),(5,2),(6,3),(8,5),(9,10)):
            self.raw["data"]["cost"]=cost
            spec,_=self.compile()
            for v in spec["scenes"]:
                a=v["values"]
                self.assertEqual(a["needed"],need)
                self.assertLess(a["total"]-a["gain"],a["loss"])
                self.assertGreaterEqual(a["total"],a["loss"])
        self.raw["data"]["cost"]=10
        with self.assertRaises(ValueError):
            self.compile()

    def test_mismatched_money(self):
        for key in ("gain","loss","total","needed","half","regular","paid"):
            with self.subTest(key=key):
                spec,_=self.compile()
                spec["scenes"][0]["values"][key]+=1
                with self.assertRaises(ValueError):
                    studio.diagrams.validate(spec["scenes"][0])

    def test_action_contracts(self):
        for i,line,key in [(0,0,"beats"),(1,1,"sync"),(2,0,"sync"),(3,1,"beats")]:
            with self.subTest(shot=i):
                spec,_=self.compile()
                scene=spec["scenes"][i]
                del scene["lines"][line][key]
                with self.assertRaises(ValueError):
                    studio.diagrams.validate(scene)

    def test_matching_contact(self):
        self.assertEqual(contact(-.48),(1.,0.))
        self.assertEqual(contact(0),(0.,1.))
        self.assertLess(contact(.5)[1],.1)
        self.assertEqual(stamp(0),(1.,1.))
        with self.assertRaises(ValueError):
            contact(1,0)

    def test_every_rendered_action_decodes(self):
        self.assertEqual(len(creamcat._clips()),220)
        for i in range(220):
            img=creamcat._image(i)
            self.assertEqual((img.width(),img.height()),(488,488))
        self.assertLessEqual(creamcat._image.cache_info().currsize,3)

    def test_performance_cues_and_short_gaps(self):
        events=[(58,"right"),(115,"wonder")]
        self.assertEqual(creamcat.performance(58,events,150),66)
        self.assertEqual(creamcat.performance(115,events,150),154)
        for n in range(150):
            self.assertIn(creamcat.performance(n,events,150),range(220))
        self.assertEqual(creamcat.performance(0,[],1),0)
        self.assertEqual(creamcat.performance(33,[(15,"left")],40),121)

    def test_outro_uses_motion_and_honours_opt_out(self):
        spec,views=self.compile()
        w,h=studio.dimensions(spec,216)
        buf,surface=ink.sheet(w,h)
        back=studio.background(w,h,spec)
        track=dict(panels=[dict(start=0,end=40)],follow=spec["follow"])
        studio.render_frame(surface,w,h,back,spec,track,0,41,views)
        early=buf.copy()
        studio.render_frame(surface,w,h,back,spec,track,0,69,views)
        self.assertGreater(np.count_nonzero(early!=buf),600)
        self.assertIsNone(studio.branding.follow_text(dict(spec,follow=False)))

    def test_alternate_framing(self):
        spec,_=self.compile()
        self.raw["hook"]=2
        alt,_=self.compile()
        self.assertNotEqual(spec["scenes"][0]["framing"],alt["scenes"][0]["framing"])
        self.assertEqual(spec["scenes"][0]["lines"],alt["scenes"][0]["lines"])

    def test_native_views_seek_and_motion(self):
        with tempfile.TemporaryDirectory() as tmp:
            for aspect in ("9:16","16:9"):
                self.raw["aspect"]=aspect
                spec,views=self.compile()
                track=voice.build(spec,Path(tmp),Path(tmp),True)
                w,h=studio.dimensions(spec,216)
                buf,surface=ink.sheet(w,h)
                stage=studio.background(w,h,spec)
                for i,p in enumerate(track["panels"]):
                    def frame(n):
                        studio.render_frame(surface,w,h,stage,spec,track,i,n,views)
                        return buf.copy()
                    with self.subTest(aspect=aspect,i=i):
                        last=frame(p["end"]-4)
                        early=frame(p["start"]+1)
                        self.assertGreater(np.count_nonzero(early!=last),1500)
                        np.testing.assert_array_equal(frame(p["end"]-4),last)


if __name__=="__main__":
    unittest.main()
