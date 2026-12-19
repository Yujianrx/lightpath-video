"""Standalone cover rendering and project hand-off without the desktop app."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

import numpy as np
import skia

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import casebook,delivery,studio,voice


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()/"独立 工程"
        shutil.copytree(ROOT/"assets/members",self.root)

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
        cli=[sys.executable,"-B","-X","utf8",str(ROOT/"scripts/studio.py")]
        subprocess.run(cli+["deliver",str(self.root),"--height","540"],check=True)
        out=self.root/"render"
        before=delivery.checksum(out/"episode.mp4")
        subprocess.run(cli+["review",str(self.root)],check=True)
        self.assertEqual(before,delivery.checksum(out/"episode.mp4"))
        self.assertTrue((out/"inspection/review.json").exists())
        unpacked=self.root.parent/"重开工程"
        with zipfile.ZipFile(out/"project.zip") as archive:
            self.assertNotIn(".env",archive.namelist())
            self.assertIn("spoken.wav",archive.namelist())
            self.assertIn(".voice-cache/recordings.json",archive.namelist())
            self.assertIn("engine/scripts/studio.py",archive.namelist())
            for filename in ("desk.py","desk.js","desk.html","desktop.py","codex_bridge.py","film_library.py"):
                self.assertNotIn("engine/scripts/"+filename,archive.namelist())
            archive.extractall(unpacked)
        subprocess.run([sys.executable,"-B","-X","utf8","engine/scripts/studio.py","check","."],
                       check=True,cwd=unpacked)
        (out/"captions.srt").write_text("changed")
        spec,_,_=studio.compile_spec(raw,self.root)
        with self.assertRaisesRegex(ValueError,"变化"):delivery.package(self.root,out,spec,raw)


if __name__=="__main__":unittest.main()
