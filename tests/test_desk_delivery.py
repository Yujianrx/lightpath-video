"""Smoke tests for the local editor and the portable delivery boundary."""
from pathlib import Path
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch
import numpy as np
import skia
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import casebook,desk,delivery,studio,voice,projects

class DeskTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()/"独立 工程"
        shutil.copytree(ROOT/"assets/members",self.root)
        self.desk=desk.Desk(self.root)
    def test_save_reopen_and_revision(self):
        d=self.desk
        opened=d.handle({"op":"open"})
        raw=opened["raw"]
        raw["data"]["return_now"]=50
        state=d.handle(dict(op="inspect",raw=raw,scene=1,at=.75))
        self.assertIn("40",state["report"]["invalidated"][0])
        self.assertEqual(state["data"]["target"],52)
        self.assertTrue(state["frame"].startswith("data:image/jpeg"))
        req=dict(op="save",rev=opened["rev"],raw=raw)
        d.handle(req)
        self.assertEqual(d.source(),raw)
        with self.assertRaises(ValueError):d.handle(req)
        self.assertTrue(list((self.root/".history").glob("*.json")))
    def test_templates(self):
        d=self.desk
        for k in d.handle({"op":"open"})["catalog"]:
            self.assertGreater(len(d.handle({"op":"thumb","layout":k})["src"]),1500)
    def test_overlay_and_speakers(self):
        d=self.desk
        raw=d.source()
        raw["scenes"][0]["layers"]=[dict(type="arrow",x=.5,y=.4,keys=[dict(time=1,x=.3,y=.1)])]
        raw["character"]=dict(model="robot",position="left")
        for aspect in ("16:9","9:16"):
            raw["aspect"]=aspect
            self.assertIn("frame",d.handle(dict(op="inspect",raw=raw,scene=0,at=.5)))
    def test_preview_positions(self):
        d=self.desk
        raw=d.source()
        raw["scenes"][0]["layers"]=[dict(type="text",text="追平",keys=[dict(time=2),dict(time=1)])]
        with self.assertRaisesRegex(ValueError,"关键帧"):d.handle(dict(op="inspect",raw=raw))
    def test_covers(self):
        for name in ("members","launch","host","training","starter"):
            raw=studio.load(ROOT/"assets"/name/"episode.json")
            spec,_,_=studio.compile_spec(raw,self.root)
            delivery.covers(self.root,spec)
            for k,size in [("portrait",(1080,1920)),("landscape",(1920,1440))]:
                pic=skia.Image.MakeFromEncoded((self.root/"covers"/(k+".png")).read_bytes())
                self.assertEqual((pic.width(),pic.height()),size)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg")
    def test_new_delivery_and_package(self):
        raw={"title":"订单测试","scenes":[dict(chapter="试算",view="focus",headline="测试",
              lines=[dict(text="测试",audio="spoken.wav")])]}
        casebook.save(self.root/"episode.json",raw)
        voice.save_wave(self.root/"spoken.wav",np.sin(np.arange(22050)/18)*.3)
        (self.root/".env").write_text("PRIVATE")
        cli=[sys.executable,"-B",str(ROOT/"scripts/studio.py")]
        subprocess.run(cli+["deliver",str(self.root),"--height","540"],check=True)
        out=self.root/"render"
        before=delivery.checksum(out/"episode.mp4")
        subprocess.run(cli+["review",str(self.root)],check=True)
        self.assertEqual(before,delivery.checksum(out/"episode.mp4"))
        self.assertTrue((out/"inspection/review.json").exists())
        with zipfile.ZipFile(out/"project.zip") as archive:
            self.assertNotIn(".env",archive.namelist())
            self.assertIn("spoken.wav",archive.namelist())
            self.assertIn(".voice-cache/recordings.json",archive.namelist())
            self.assertNotIn("engine/scripts/desk.js",archive.namelist())
        imported=projects.open_source(out/"project.zip",self.root.parent/"重新打开")
        self.assertEqual(desk.Desk(imported).source(),raw)
        self.assertTrue((imported/"spoken.wav").is_file())
        self.assertFalse((imported/"engine").exists())
        (out/"captions.srt").write_text("changed")
        spec,_,_=studio.compile_spec(raw,self.root)
        with self.assertRaisesRegex(ValueError,"变化"):delivery.package(self.root,out,spec,raw)

if __name__=="__main__":unittest.main()
