"""Formal audio QA with short synthetic tones; no TTS model or video required."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import autoreview
import casebook
import quality
import studio
import takes
import voice


class VoiceQA(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.source=self.root/"episode.json"
        self.row=dict(id="hello",text="欢迎光临。")
        self.raw=dict(title="测试",speakers={"店长":{"voice_seed":704}},
                      scenes=[dict(view="focus",chapter="开场",headline="你好",lines=[self.row])])
        self.save()
        t=np.arange(voice.HZ)/voice.HZ
        self.clean=(.16*np.sin(2*np.pi*350*t)*np.sin(np.pi*t)**2).astype(np.float32)
        self.silent=np.zeros(voice.HZ,np.float32)
        self.clipped=np.clip(self.clean*72,-1,1)
        self.hiss=np.random.default_rng(43).normal(0,.11,voice.HZ).astype(np.float32)
        self.tail=np.r_[self.clean,self.silent[:voice.HZ//3],self.clean[17000:21000]]
        self.first=self.tail
        self.next=self.clean
        self.calls=[]
        def synth(profile,base,cache,plan,*,take_seed=None):
            self.calls.append((profile.get("voice_seed"),take_seed,list(plan)))
            if take_seed is not None and isinstance(self.next,Exception):
                raise self.next
            files={}
            for chunks in plan.values():
                for req,_ in chunks:
                    key=hashlib.sha256(repr((req,take_seed)).encode()).hexdigest()
                    file=cache/(key+".wav")
                    if not file.exists():
                        samples=self.clean if req[0]=="不用改。" else self.first if take_seed is None else self.next
                        voice.save_wave(file,samples)
                    files[req]=file
            return files
        mock=patch.object(voice,"synthesize",side_effect=synth)
        mock.start()
        self.addCleanup(mock.stop)

    def save(self):
        casebook.save(self.source,self.raw)

    def test_precise_retry_preserves_role_and_cache(self):
        self.row["speaker"]="店长"
        self.raw["scenes"][0]["lines"].append({"id":"other","speaker":"店长","text":"不用改。"})
        self.save()
        prior=self.source.read_bytes()
        report=autoreview.review(self.root)
        json.dumps(report,allow_nan=False)
        self.assertEqual((report["checked"],report["retried"],report["adopted"]),(2,1,1))
        self.assertEqual(self.calls,[(704,None,[(0,0),(0,1)]),(704,705,[(0,0)])])
        self.assertEqual(report["unresolved"],[])
        self.assertEqual(report["details"][0]["original_warnings"],["句尾有孤立短音"])
        self.assertEqual(prior,self.source.read_bytes())
        rows=takes._load(self.root)
        self.assertEqual(set(rows),{"hello"})
        self.assertEqual(rows["hello"]["selected"],2)
        versions=rows["hello"]["versions"]
        self.assertEqual([v["samples"] for v in versions],[len(self.tail),len(self.clean)])
        for entry in versions:
            takes._verified(self.root,entry)
        selected=studio.compile_spec(self.raw,self.root)[0]["scenes"][0]["lines"][0]
        self.assertEqual(selected["selected_take"]["number"],2)
        self.assertEqual(autoreview.review(self.root)["retried"],0)
        self.assertEqual(len(list((self.root/".voice-cache").glob("*.wav"))),3)
        self.assertFalse(any(self.root.rglob("*.mp4")))

    def test_still_bad_and_not_retried_on_next_review(self):
        self.next=self.hiss
        result=autoreview.review(self.root)
        self.assertEqual(result["adopted"],0)
        self.assertIn("疑似宽带杂音",result["unresolved"][0]["retry_warnings"])
        saved=(self.root/"takes/index.json").read_bytes()
        self.assertIsNone(takes._load(self.root)["hello"]["selected"])
        again=autoreview.review(self.root)
        self.assertEqual(again["retried"],0)
        self.assertEqual(len(again["unresolved"]),1)
        self.assertEqual(saved,(self.root/"takes/index.json").read_bytes())

    def test_mild_warning_only(self):
        self.first=np.sin(np.arange(voice.HZ)*.05)*.12
        result=autoreview.review(self.root)
        self.assertEqual(result["retried"],0)
        self.assertEqual(result["unresolved"],[])
        self.assertIn("持续高底噪或音量过于均匀",result["warnings"][0]["warnings"])
        self.assertFalse((self.root/"takes").exists())

    def test_clipped(self):
        self.first=self.clipped
        result=autoreview.review(self.root)
        self.assertEqual(result["adopted"],1)
        self.assertIn("疑似削波",result["details"][0]["original_warnings"])

    def test_silent_and_unavailable_engine(self):
        self.first=self.silent
        self.next=FileNotFoundError("本机未安装该引擎")
        result=autoreview.review(self.root)
        self.assertIn("近乎静音",result["unresolved"][0]["warnings"])
        self.assertIn("未安装",result["unresolved"][0]["reason"])
        self.assertEqual(result["adopted"],0)
        self.assertEqual(autoreview.review(self.root)["retried"],0)
        versions=takes._load(self.root)["hello"]["versions"]
        self.assertEqual(len(versions),1)
        self.assertEqual(versions[0]["samples"],len(self.silent))

    def test_revision_after_automated_retake(self):
        self.assertEqual(autoreview.review(self.root)["adopted"],1)
        original=takes._load(self.root)["hello"]["versions"]
        self.row["text"]="今天有新款。"
        self.save()
        revision=autoreview.review(self.root)
        self.assertEqual(revision["adopted"],1)
        state=takes._load(self.root)["hello"]
        self.assertEqual(state["versions"][:2],original)
        self.assertEqual(state["selected"],4)
        self.assertEqual(autoreview.review(self.root)["retried"],0)
        rows=takes._load(self.root)
        rows["hello"]["locked"]=True
        takes._save(self.root,rows)
        self.row["text"]="明天再见。"
        self.save()
        with self.assertRaisesRegex(ValueError,"读法或角色已改变"):autoreview.review(self.root)

    def test_imported_and_approved_audio_unchanged(self):
        self.row["audio"]="import.wav"
        voice.save_wave(self.root/"import.wav",self.tail)
        selected={"id":"ordered","text":"请坐。"}
        other={"id":"other","text":"请稍等。"}
        self.raw["scenes"][0]["lines"] += [selected,other]
        self.save()
        rows={key:dict(versions=[],locked=False,selected=None) for key in ("ordered","other")}
        for item in (selected,other):
            takes._store(self.root,rows,item["id"],item,"导入",self.tail,
                         [(item["text"],0,len(self.tail)/voice.HZ)],[])
        rows["ordered"].update(selected=1,locked=True)
        takes._save(self.root,rows)
        known={p:p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        with patch.object(voice,"recording",return_value=(self.tail,[])):
            result=autoreview.review(self.root)
        self.assertEqual(result["retried"],0)
        self.assertEqual(len(result["unresolved"]),3)
        self.assertEqual(self.calls,[(None,None,[(0,2)])])
        self.assertEqual(known,{p:p.read_bytes() for p in known})

    def test_sync_longer_than_retry(self):
        self.row["sync"]=1.2
        self.save()
        result=autoreview.review(self.root)
        self.assertEqual(result["adopted"],0)
        self.assertIn("sync",result["unresolved"][0]["reason"])
        self.assertIsNone(takes._load(self.root)["hello"]["selected"])

    def test_batch_failure_never_repeated(self):
        with patch.object(voice,"synthesize_roles",side_effect=RuntimeError("批次失败")) as batch:
            result=autoreview.review(self.root)
        batch.assert_called_once()
        self.assertEqual(result["retried"],0)
        self.assertIn("批次失败",result["unresolved"][0]["reason"])
        self.assertFalse((self.root/"takes").exists())


if __name__=="__main__":
    unittest.main()
