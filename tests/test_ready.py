"""Read-only preflight. No speech model is invoked, even when one is installed."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import ready


OK=dict(ok=True,exists=True,path=sys.executable,error="")
NO=dict(ok=False,exists=False,path="missing",error="无此文件")
VIDEO=({"ok":True,"libx264":True,"aac":True},{"ok":True})
SPEECH={"ok":True,"name":"测试引擎","error":""}


class Environment(unittest.TestCase):
    def test_real_interpreter(self):
        status=ready._python(sys.executable)
        self.assertTrue(status["ok"],status)
        self.assertTrue(status["numpy"])
        self.assertTrue(status["skia"])

    def test_private_broken_despite_healthy_current(self):
        broken={**NO,"exists":True,"error":"无法启动"}
        with patch.object(ready,"_python",side_effect=[broken,OK]), \
             patch.object(ready,"_media",return_value=VIDEO), \
             patch.object(ready,"_engine",return_value=SPEECH):
            report=ready.check()
        self.assertFalse(report["ok"])
        self.assertIsNone(report["python"])
        self.assertTrue(report["current"]["ok"])
        self.assertIn("LIGHTPATH_HOME"," ".join(report["fixes"]))

    def test_missing_private_can_use_current(self):
        with patch.object(ready,"_python",side_effect=[NO,OK]), \
             patch.object(ready,"_media",return_value=VIDEO), \
             patch.object(ready,"_engine",return_value=SPEECH):
            report=ready.check(engine="qwen3")
        self.assertTrue(report["ok"])
        self.assertEqual(report["python"],sys.executable)
        self.assertEqual(report["audio"]["mode"],"new")
        self.assertIn("qwen3",report["engines"])

    def test_codec_names_must_match_exactly(self):
        with patch.object(shutil,"which",side_effect=lambda name:name), \
             patch.object(ready,"_run",side_effect=[" V....D libx264rgb h264\n A..... aac audio","ffprobe version 6"]):
            encoder,probe=ready._media()
        self.assertTrue(probe["ok"])
        self.assertTrue(encoder["aac"])
        self.assertFalse(encoder["ok"])
        self.assertFalse(encoder["libx264"])

    def test_missing_tools(self):
        with patch.object(shutil,"which",return_value=None), \
             patch.object(ready,"_python",return_value=OK), \
             patch.object(ready.prepare,"voice_ready",return_value=False):
            report=ready.check()
        self.assertFalse(report["ok"])
        self.assertFalse(report["ffprobe"]["ok"])
        self.assertEqual(len(report["missing"]),3)
        self.assertTrue(report["fixes"])
        self.assertIn("FFmpeg"," ".join(report["fixes"]))

    def test_optional_engine_configuration(self):
        with patch.dict(os.environ,{"LIGHTPATH_QWEN_PYTHON":""}):
            state=ready._engine("qwen3")
        self.assertFalse(state["ok"])
        self.assertIn("LIGHTPATH_QWEN_PYTHON",state["error"])
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            (p/"config.json").write_text("{}",encoding="utf8")
            (p/"model.safetensors").write_bytes(b"mock")
            with patch.object(ready.backends,"paths",return_value=(sys.executable,p)), \
                 patch.object(ready,"_child",return_value=[]):
                self.assertTrue(ready._engine("qwen3")["ok"])


class AudioPlan(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name).resolve()
        self.line={"text":"第一句。"}
        self.raw={"title":"就绪测试","scenes":[dict(chapter="检查",view="focus",lines=[self.line])]}
        self.save()

    def save(self):
        (self.p/"episode.json").write_text(json.dumps(self.raw),encoding="utf8")

    def test_absent_cache_does_not_create_files(self):
        before=list(self.p.iterdir())
        for name in ("voxcpm2","qwen3","indextts25"):
            with self.subTest(engine=name):
                status=ready._read_project(self.p,name)
                self.assertEqual(status["required"],{name:1},status)
                self.assertEqual(status["errors"],[])
                self.assertEqual(list(self.p.iterdir()),before)

    def test_audio_paths_and_selected(self):
        import takes,voice,numpy as np
        self.line["audio"]="a.wav"
        self.save()
        self.assertTrue(ready._read_project(self.p,"")["errors"])
        samples=np.sin(np.arange(voice.HZ)*.27)*.1
        voice.save_wave(self.p/"a.wav",samples)
        chosen={"id":"two","text":"第二句。"}
        self.raw["scenes"][0]["lines"].append(chosen)
        self.save()
        rows={"two":dict(versions=[],selected=None,locked=False)}
        takes._store(self.p,rows,"two",chosen,"导入",samples,[("第二句。",0,1)],[])
        rows["two"].update(selected=1,locked=True)
        takes._save(self.p,rows)
        before={p:p.read_bytes() for p in self.p.rglob("*") if p.is_file()}
        data=ready._read_project(self.p,"")
        self.assertEqual((data["recorded"],data["selected"],data["needs_synthesis"]),(1,1,0))
        self.assertEqual(before,{p:p.read_bytes() for p in self.p.rglob("*") if p.is_file()})

    def test_real_vox_cache_skips_model_and_detects_copy_change(self):
        import numpy as np
        import voice
        style,seed,steps,ref=voice.voice_settings(self.raw,self.p)
        req=voice.plan_delivery(self.raw)[0,0][0][0]
        key=hashlib.sha256(ref.read_bytes()).hexdigest() if ref else "design"
        params=["vox2-direction-1",voice.RELEASE,voice.MODEL_SHA,style,seed,steps,key,*req]
        name=hashlib.sha256(json.dumps(params,ensure_ascii=False).encode()).hexdigest()+".wav"
        cache=self.p/".voice-cache"
        cache.mkdir()
        voice.save_wave(cache/name,np.sin(np.arange(voice.HZ)*.27)*.1)
        with patch.object(ready,"_python",return_value=OK), \
             patch.object(ready,"_media",return_value=VIDEO), \
             patch.object(ready.prepare,"voice_ready",return_value=False):
            status=ready.check(self.p/"episode.json")
            self.assertTrue(status["ok"],status)
            self.assertEqual(status["audio"]["cached"],1)
            self.assertEqual(status["audio"]["mode"],"reuse")
            self.line["text"]="改词以后。"
            self.save()
            changed=ready.check(self.p)
        self.assertFalse(changed["ok"])
        self.assertEqual(changed["audio"]["needs_synthesis"],1)
        self.assertEqual(list(cache.iterdir()),[cache/name])

    def test_machine_readable_cli_with_no_site_packages_in_parent(self):
        env={**os.environ,"LIGHTPATH_HOME":str(self.p/"nowhere")}
        p=subprocess.run([sys.executable,"-I","-B","-S",str(ROOT/"scripts/ready.py"),
                          str(self.p),"--engine","qwen3"],
                         env=dict(env,LIGHTPATH_QWEN_PYTHON=""),capture_output=True)
        result=json.loads(p.stdout)
        self.assertEqual(p.returncode,1)
        self.assertTrue(result["missing"])
        self.assertFalse((self.p/"nowhere").exists())


if __name__=="__main__":
    unittest.main()
