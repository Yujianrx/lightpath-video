"""Offline tests with synthetic tones, no model downloads or inference."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import backends, branding, diagrams, ink, quality, studio, themes, voice


class Production(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.spec = json.loads((ROOT/"assets/starter/episode.json").read_text(encoding="utf8"))

    def test_default_and_new_themes(self):
        self.assertEqual(studio.dimensions(self.spec,1080),(1920,1080))
        self.assertEqual(studio.dimensions({"aspect":"9:16"},1080),(1080,1920))
        self.assertEqual(themes.replacements("classic"),{})
        for name,theme in themes.THEMES.items():
            self.assertEqual(studio.background(800,450,{"theme":name}).key,theme.accent)
        with self.assertRaises(ValueError):
            themes.get_theme("bad")

    def test_presets(self):
        self.assertEqual(backends.engine({}),"voxcpm2")
        for name in backends.ENGINES:
            self.assertEqual(backends.engine({"voice_engine":name}),name)
        with self.assertRaises(ValueError):
            backends.engine({"voice_engine":"unknown"})
        with self.assertRaises(ValueError):
            backends.engine({"voice_engine":"qwen3","voice_ref":"take.wav"})
        with self.assertRaises(ValueError):
            backends.engine({"voice_options":{"emotion_strength":2}})
        with patch.dict("os.environ",{},clear=True),self.assertRaises(FileNotFoundError):
            backends.paths(backends.ENGINES["indextts25"])

    def test_direction_overrides(self):
        for name in voice.DELIVERIES:
            line=voice.line_info({"text":"你好","delivery":name,"speed":1.1,"pause":0})
            self.assertEqual((line["speed"],line["pause"]),(1.1,0))
            self.assertTrue(line["emotion"])
        with self.assertRaises(ValueError):
            voice.line_info({"text":"好","delivery":"未知"})
        with self.assertRaises(ValueError):
            voice.line_info({"text":"好","sync":"错误"})

    def test_detect_audio(self):
        hz=voice.HZ
        rng=np.random.default_rng(50)
        hiss=rng.normal(0,.08,hz)
        self.assertIn("疑似宽带杂音",quality.diagnostics(hiss,hz))
        self.assertIn("疑似削波",quality.diagnostics(np.ones(hz),hz))
        burst=np.r_[hiss,np.zeros(hz//2),hiss[:hz//8]]
        self.assertIn("句尾有孤立短音",quality.diagnostics(burst,hz))

    def test_words(self):
        cue={"start":30,"end":90,"source":"recording"}
        words=[[{"word":"少了","start":.1},{"word":"两百","start":.6},{"word":"啊","start":1.1}]]
        quality.annotate([(cue,"两百",[("少了两百元。",0,2)],[])],words,30)
        self.assertEqual((cue["hit"],cue["hit_source"]),(48,"transcript"))
        self.assertTrue(cue["warnings"])
        for a,b,k in [("少了两百元","少了元","漏读"),("少了","少了啊","多读")]:
            _,warnings=quality.compare(a,[{"word":b,"start":0}],2)
            self.assertIn(k,warnings[0])
        with self.assertRaises(ValueError):
            quality.compare("一",[{"word":"一","start":-1}],1)
        with self.assertRaises(ValueError):
            quality.annotate([],words,30)

    def test_hits(self):
        cue={"source":"recording","start":32,"end":92}
        spans=[("少了",0,.7),("两百元",1,1)]
        quality.anchor(cue,"两百",spans,{},30)
        self.assertEqual((cue["hit_source"],cue["hit"]),("part",62))
        quality.anchor(cue,"百元",spans,{},30)
        self.assertEqual((cue["hit_source"],cue["hit"]),("estimated",72))
        quality.anchor(cue,.4,spans,{},30)
        self.assertEqual((cue["hit_source"],cue["hit"]),("manual",44))
        st=ink.Stage(None,{"panels":[{"start":0,"end":95,"lines":[cue]}]},0,44)
        self.assertEqual(st.hit(0),0)
        st.n+=15
        self.assertEqual(st.hit(0),1)

    def test_portrait(self):
        spec=copy.deepcopy(self.spec)
        spec.update(aspect="9:16",brand=True)
        spec["scenes"].extend([
            dict(chapter="试算",headline="贡献",view="bars",rows=[["原价",400],["促销",-200]],lines=["营业额上升","贡献下降"]),
            dict(chapter="试算",headline="转化",view="funnel",rows=[["到店",200],["复购",31]],lines=["到店","复购"]),
            dict(chapter="试算",headline="库存",view="stock",initial=50,changes=[[10,20]],lines=["存量四十"])])
        views=dict(diagrams.VIEWS)
        views.update({("portrait",k):v for k,v in studio.portrait.VIEWS.items()})
        studio.check(spec,views)
        with patch.object(voice,"synthesize",side_effect=AssertionError()):
            track=voice.build(spec,self.root,self.root,True)
        studio.review(self.root,spec,track,views)
        self.assertEqual(len(list((self.root/"shots").glob("*.png"))),8)
        self.assertEqual(track["chapters"][0]["start"],0)
        self.assertEqual(track["panels"][0]["start"],branding.IN_FRAMES)

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs FFmpeg")
    def test_imported_audio_and_brand(self):
        secs=np.arange(voice.HZ)/voice.HZ
        voice.save_wave(self.root/"take.wav",.1*np.sin(2*np.pi*430*secs))
        spec={"title":"试算","brand":True,"scenes":[dict(view="focus",headline="试算",chapter="试算",
               lines=[dict(text="少了两百元",audio="take.wav",sync="两百")])]}
        transcript=[[dict(word="少了",start=0),dict(word="两百元",start=.51)]]
        track=voice.build(spec,self.root,self.root,transcript=transcript)
        cue=track["panels"][0]["lines"][0]
        self.assertEqual(cue["hit"]-cue["start"],15)
        self.assertEqual(track["frames"]-track["panels"][-1]["end"],branding.OUT_FRAMES)
        with wave.open(str(self.root/"voice.wav")) as wav:
            self.assertEqual(wav.getnframes(),track["frames"]*voice.STRIDE)
            a=np.frombuffer(wav.readframes(wav.getnframes()),"<i2")
            self.assertTrue(a[:voice.HZ].any() and a[-2*voice.HZ:].any())

    def test_scene_cli(self):
        shutil.copytree(ROOT/"assets/counter",self.root,dirs_exist_ok=True)
        target=self.root/"render/voice.wav"
        target.parent.mkdir()
        target.write_bytes(b"untouched")
        cli=[sys.executable,str(ROOT/"scripts/studio.py"),"review",str(self.root),"--art","--rough",
             "--scene","2","--theme","ocean","--brand","--aspect","9:16"]
        subprocess.run(cli,check=True)
        output=self.root/"audition/02/portrait/rough"
        track=json.loads((output/"timing.json").read_text(encoding="utf8"))
        self.assertNotIn("brand",track)
        self.assertEqual(len(track["panels"]),1)
        self.assertEqual(track["panels"][0]["view"],"compare")
        self.assertEqual(target.read_bytes(),b"untouched")


if __name__=="__main__":
    unittest.main()
