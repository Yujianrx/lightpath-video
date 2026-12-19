"""A production job must work without a UI, user profile, TTS download or network."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import autocut,casebook,studio,voice

class Automatic(unittest.TestCase):
    def test_margin_flip(self):
        root=ROOT/"assets/margin"
        old=studio.load(root/"episode.json")
        for extra,delta,expected in [(20,-40,"还差"),(25,0,"打平"),(26,8,"多了")]:
            raw=casebook.variant(old,[f"extra={extra}"])
            spec,_,_=studio.compile_spec(raw,root)
            self.assertEqual(spec["data"]["delta"],delta)
            self.assertIn(expected,spec["scenes"][2]["lines"][-1]["text"])
            self.assertEqual(spec["data"]["target"],125)
            if extra>20:
                self.assertTrue(casebook.diff(old,raw)["invalidated"])
                self.assertNotIn("少赚",str(spec["cover"]))
                self.assertNotIn("少赚",spec["title"])
        spec,_,_=studio.compile_spec(casebook.variant(old,["price=20.55","cost=9.05","discount=0.75"]),root)
        self.assertEqual(spec["data"]["target"],107)
        self.assertNotIn("000000000",str(spec["scenes"]))

    def test_failed_copy_and_untrusted_filename(self):
        self.assertEqual(autocut.filename("../.."),"光迹科普")
        self.assertEqual(autocut.filename("NUL.txt"),"光迹科普")
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/"交付"
            with self.assertRaises(FileNotFoundError):autocut.handoff(Path(d),dest,"../a",False)
            self.assertEqual(list(dest.iterdir()),[])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_isolated_make_continue_and_recover(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d).resolve()
            folder=base/"原创";folder.mkdir()
            dest=base/"成品"
            env=dict(os.environ,LIGHTPATH_HOME=str(base/"empty-profile"),PYTHONUTF8="1")
            def run(root,*args,success=True):
                proc=subprocess.run([sys.executable,"-B","-X","utf8",str(ROOT/"scripts/studio.py"),
                    "auto",str(root),"--output",str(dest),"--height","540",*args],env=env,cwd=base,
                    capture_output=True,text=True,encoding="utf8",timeout=100)
                self.assertEqual(proc.returncode==0,success,proc.stderr+proc.stdout)
                if success:return studio.load(root/"checks/report.json")
            spec=dict(title="快与慢",aspect="9:16",burn=True,
                scenes=[dict(chapter="等待",view="focus",headline="等待",
                    lines=[dict(id="one",text="还在等吗？",audio="原声.wav")])])
            casebook.save(folder/"episode.json",spec)
            voice.save_wave(folder/"原声.wav",np.sin(np.arange(voice.HZ)/20)*.2)
            first=run(folder,"--editable")
            output=Path(first["files"]["episode.mp4"])
            self.assertEqual(first["file"]["height"],960)
            self.assertEqual(first["file"]["width"],540)
            self.assertEqual(first["audio_review"]["retried"],0)
            self.assertTrue((folder/"checks/opening.png").is_file())
            self.assertTrue(output.with_suffix(".lightpath").is_file())
            old=output.read_bytes()
            newroot=base/"再剪"
            second=run(newroot,"--from-project",str(output))
            self.assertNotIn("project.lightpath",second["files"])
            self.assertNotEqual(str(output),second["files"]["episode.mp4"])
            self.assertEqual(studio.load(newroot/"episode.json"),spec)
            self.assertEqual((newroot/"原声.wav").read_bytes(),(folder/"原声.wav").read_bytes())
            self.assertFalse((base/"empty-profile").exists())
            run(newroot,"--sample","margin",success=False)
            bad=base/"缺录音";bad.mkdir()
            casebook.save(bad/"episode.json",spec)
            run(bad,success=False)
            self.assertEqual(len(list(dest.iterdir())),2)
            self.assertEqual(output.read_bytes(),old)

if __name__=="__main__":unittest.main()
