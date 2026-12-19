"""No inference or network required."""
import argparse
import contextlib
import copy
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import takes, voice


class Takes(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.ap=argparse.ArgumentParser()
        takes.add_arguments(self.ap)
        self.lines=[dict(id="hook",text="三百份。",delivery="提问",sync="份"),"成交。"]
        self.spec=dict(title="试录",chime=False,scenes=[dict(view="focus",chapter="开篇",lines=self.lines)])
        self.file=self.root/"source.wav"
        tone=.2*np.sin(2*np.pi*440*np.arange(voice.HZ)/voice.HZ)
        voice.save_wave(self.file,tone)

    def cmd(self,*args,line="hook"):
        arg=self.ap.parse_args(["--line",line,*map(str,args)])
        with contextlib.redirect_stdout(io.StringIO()):
            return takes.run(arg,self.root,self.spec)

    def active(self):
        return takes.apply(self.root,self.spec)

    @unittest.skipUnless(shutil.which("ffmpeg"),"needs FFmpeg")
    def test_import_select_trim_retime_and_restore(self):
        original=copy.deepcopy(self.spec)
        self.cmd("--import-wav",self.file)
        self.assertEqual(self.active(),original)
        self.cmd("--select",1,line="1.1")
        self.cmd("--lock")
        self.cmd("--trim-tail",.3)
        for arg in [("--select",2),("--restore",)]:
            with self.assertRaises(ValueError):self.cmd(*arg)
        first=self.active()
        self.assertEqual(first["scenes"][0]["lines"][0]["pause"],.42)
        self.assertTrue(self.cmd("--audition").is_file())
        self.cmd("--unlock")
        self.cmd("--select",2)
        second=self.active()
        a=voice.build(first,self.root,self.root,True)["panels"][0]["lines"]
        b=voice.build(second,self.root,self.root,True)["panels"][0]["lines"]
        self.assertEqual(b[0]["take"]["number"],2)
        self.assertLess(b[0]["hit"],a[0]["hit"])
        self.assertLess(b[1]["start"],a[1]["start"])
        self.assertEqual(len(takes.selected_files(self.root,self.spec)),1)
        manifest=takes.manifest(self.root,self.spec)
        self.assertEqual(len(manifest["lines"]["hook"]["versions"]),1)
        (self.root/"takes/index.json").write_text(json.dumps(manifest),encoding="utf8")
        self.cmd("--select",2)
        self.assertEqual(second,self.active())
        self.cmd("--restore")
        self.assertEqual(self.active(),original)
        self.assertEqual(self.spec,original)

    @unittest.skipUnless(shutil.which("ffmpeg"),"needs FFmpeg")
    def test_stale_guards(self):
        self.cmd("--import-wav",self.file)
        self.cmd("--select",1)
        self.lines.reverse()
        self.assertIn("audio",self.active()["scenes"][0]["lines"][1])
        for key,value in (("text","四百份。"),("read","三百份！"),("speaker","女声"),("sync",1.5)):
            self.lines[1][key]=value
            with self.assertRaises(ValueError):self.active()
            self.lines[1].pop(key)
            self.lines[1]["text"]="三百份。"
        self.lines[1]["sync"]=.9
        with self.assertRaises(ValueError):self.cmd("--trim-tail",.3)
        (self.root/takes.selected_files(self.root,self.spec)[0]).write_bytes(b"changed")
        with self.assertRaises(ValueError):self.active()
        self.cmd("--restore")
        self.lines[0]={"id":"hook","text":"再来。"}
        with self.assertRaises(ValueError):self.active()

    def test_variations_parts_and_roles(self):
        self.spec["speakers"]={"host":{"voice_engine":"qwen3","voice_options":{"speaker":"Serena"}}}
        self.lines[0].update(speaker="host",parts=[dict(read="三百",pause=.2),dict(read="份。",emphasis="份")])
        self.lines[0].pop("sync")
        generated=[]
        def fake(spec,base,cache,plan,**kw):
            generated.append((spec.get("voice_engine"),kw.get("take_seed")))
            return {req:self.file for chunks in plan.values() for req,_ in chunks}
        with patch.object(voice,"synthesize",side_effect=fake):
            self.cmd("--generate",2,"--seed",7)
            self.cmd("--generate",1)
            self.cmd("--capture",line="1.2")
            self.assertEqual(generated,[("qwen3",7),("qwen3",8),("qwen3",2027),(None,2026)])
            generated.clear()
            voice.build(self.spec,self.root,self.root)
            self.assertEqual(generated,[("qwen3",None),(None,None)])
            self.cmd("--select",1)
            self.cmd("--select",1,line="1.2")
            generated.clear()
            cue=voice.build(self.active(),self.root,self.root)["panels"][0]["lines"][0]
            self.assertEqual(generated,[])
            self.assertEqual(cue["speaker"],"host")
            self.assertEqual(cue["hit"]-cue["start"],36)
        self.lines[0]["speaker"]="missing"
        with self.assertRaises(ValueError):voice.plan_delivery(self.spec)

if __name__=="__main__":
    unittest.main()
