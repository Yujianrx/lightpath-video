"""Verify the portable final take index without model downloads."""
from contextlib import redirect_stdout
from copy import deepcopy
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import backends,voice


class Recordings(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.project=self.root/"original"
        self.cache=self.project/".voice-cache"
        self.cache.mkdir(parents=True)
        self.out=self.project/"render"
        self.lines=[dict(text="请看这里。",id="one",sync="这里")]
        self.spec=dict(title="试录",chime=False,scenes=[dict(chapter="变化",view="focus",lines=self.lines)])
        self.samples=.2*np.sin(2*np.pi*419*np.arange(voice.HZ)/voice.HZ)
        cm=redirect_stdout(io.StringIO())
        cm.__enter__()
        self.addCleanup(cm.__exit__,None,None,None)

    def test_old_vox_key_and_integrity(self):
        style,seed,steps,ref=voice.voice_settings(self.spec,self.project)
        req=voice.plan_delivery(self.spec)[0,0][0][0]
        key=hashlib.sha256(ref.read_bytes()).hexdigest() if ref else "design"
        params=["vox2-direction-1",voice.RELEASE,voice.MODEL_SHA,style,seed,steps,key,*req]
        filename=hashlib.sha256(json.dumps(params,ensure_ascii=False).encode()).hexdigest()+".wav"
        voice.save_wave(self.cache/filename,self.samples)
        with patch("voice.voice_ready",return_value=False):
            voice.build(self.spec,self.project,self.out)
            self.assertEqual(voice.recording_files(self.project,self.out,self.spec),[Path(".voice-cache")/filename])
            shutil.copyfile(self.out/"recordings.json",self.cache/"recordings.json")
            (self.cache/filename).write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError,"录音"):voice.recording_files(self.project,self.out,self.spec)
            with self.assertRaisesRegex(ValueError,"校验"):voice.build(self.spec,self.project,self.out)

    @unittest.skipUnless(shutil.which("ffmpeg"),"needs FFmpeg")
    def test_recorded_rough_silence_and_timing(self):
        self.lines[0]["audio"]="narration.wav"
        self.spec.update(brand=True,chime=True)
        voice.save_wave(self.project/"narration.wav",self.samples)
        track=voice.build(self.spec,self.project,self.out)
        rough=self.project/"rough"
        self.assertEqual(track,voice.build(self.spec,self.project,rough,True))
        self.assertFalse(voice.read_pcm(rough/"voice.wav").any())
        self.assertTrue(voice.read_pcm(self.out/"voice.wav").any())
        self.assertFalse((rough/"recordings.json").exists())
        self.assertEqual(voice.recording_files(self.project,self.out,self.spec),[Path("narration.wav")])
        record=json.loads((self.out/"recordings.json").read_text(encoding="utf8"))
        record["lines"][0]["files"]=["../secret.wav"]
        (self.out/"recordings.json").write_text(json.dumps(record),encoding="utf8")
        with self.assertRaises(ValueError):voice.recording_files(self.project,self.out,self.spec)

    def test_portable_optional_voices_and_parts(self):
        self.spec.update(voice_engine="qwen3",speakers={"店长":{"voice_engine":"indextts25"}})
        self.lines[0]["parts"]=[dict(read="请看",pause=.12),dict(read="这里。")]
        self.lines.extend([dict(text="请看这里。",speaker="店长"),"请看这里。"])
        def worker(profile,job,folder):
            for i,_ in enumerate(job["requests"]):
                voice.save_wave(folder/f"{i}.wav",self.samples*(i+1)/4)
        old={f"LIGHTPATH_{model}_{kind}":"/producer/private/"+kind
             for model in ("QWEN","INDEX") for kind in ("PYTHON","MODEL")}
        with patch.dict(os.environ,old),patch("backends.run_worker",side_effect=worker),\
                patch("voice.convert_generated",return_value=1):
            original=voice.build(self.spec,self.project,self.out)
        index=self.out/"recordings.json"
        record=json.loads(index.read_text(encoding="utf8"))
        self.assertNotIn("producer",index.read_text(encoding="utf8"))
        self.assertEqual(len(record["portable"]),4)
        self.assertEqual(len(record["lines"][0]["files"]),2)
        new=self.root/"new"
        (new/".voice-cache").mkdir(parents=True)
        with patch.dict(os.environ,{k:"/other/location" for k in old}),\
                patch("backends.run_worker",side_effect=FileNotFoundError("no local model")):
            for path in voice.recording_files(self.project,self.out,self.spec):
                shutil.copyfile(self.project/path,new/path)
            with self.assertRaises(FileNotFoundError):voice.build(self.spec,new,new/"render")
            shutil.copyfile(index,new/".voice-cache"/"recordings.json")
            self.assertEqual(original,voice.build(self.spec,new,new/"render"))
            self.assertEqual((self.out/"voice.wav").read_bytes(),(new/"render/voice.wav").read_bytes())
            self.assertEqual(index.read_bytes(),(new/"render/recordings.json").read_bytes())
            changed=deepcopy(self.spec)
            changed["scenes"][0]["lines"][-1]="请看明天。"
            with self.assertRaises(FileNotFoundError):voice.build(changed,new,new/"render")
            with patch.dict(os.environ,LIGHTPATH_MODEL_REVISION="changed"):
                with self.assertRaises(FileNotFoundError):voice.build(self.spec,new,new/"render")
            (new/record["lines"][1]["files"][0]).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"校验"):voice.build(self.spec,new,new/"render")

if __name__=="__main__":
    unittest.main()
