"""Style hand-off never opens a previous project's executable files."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import identity
import series


def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8-sig")


def episode(**kw):
    return dict(title="这不是栏目名",scenes=[dict(chapter="开场",view="focus",headline="旧标题",
                lines=[dict(text="上月新增 300 份",audio="private.wav")])],**kw)


class SeriesTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.old=self.root/"上一期"
        self.new=self.root/"新 工程"
        self.profile=self.new/"series.json"

    def use(self,raw):
        save(self.old/"episode.json",raw)
        profile=series.extract(self.old)
        save(self.profile,profile)
        return profile

    def test_fresh_only_and_no_project_search(self):
        source=episode()
        save(self.root/"series.json",dict(version=1,style=dict(series="其他账号")))
        self.assertEqual(series.apply(source,self.new),source)
        self.assertFalse(series.report(source,self.new)["active"])
        baseline=series.apply(source,self.new,fresh=True)
        self.assertEqual(baseline["series"],"光迹科普")
        self.assertEqual(baseline["identity"],dict(logo="spark"))
        self.assertEqual(baseline["cover"],dict(kind="mark"))
        self.assertEqual(baseline["theme"],"classic")
        for key in ("voice_style","voice_engine","voice_ref","music","brand"):
            self.assertNotIn(key,baseline)
        baseline["scenes"].clear()
        self.assertEqual(source,episode())
        self.assertFalse(self.new.exists())

    def test_only_whitelisted_fields(self):
        raw=episode(series="经营小课",theme="ocean",accent="#1199AA",burn=True,chime=False,
                    brand=dict(name="门店",closing="下次见",sound=False),speed=1.08,
                    voice_engine="qwen3",voice_options=dict(speaker="Serena"),voice_seed=7,
                    speakers={"店长":dict(voice_style="自然女声",speed=1.11)},
                    identity=dict(logo="spark",actor=dict(idle="spark",speaker="店长"),
                                  music=dict(style="warm",gain=.03,duck=.4),sfx_gain=.09),
                    cover=dict(kind="members",lines=["上月"],portrait=dict(kind="launch",lines=["旧"])),
                    data={"customer":300},notes="隐私",hook=1,art="art.py",publish={"token":"secret"})
        profile=self.use(raw)
        expected={k:v for k,v in raw.items() if k not in
                  ("title","scenes","data","notes","hook","art","publish","cover")}
        expected["cover"]=dict(kind="members",portrait=dict(kind="launch"))
        self.assertEqual(profile,dict(version=1,style=expected,external=[]))
        target=episode(cover={"portrait":{"lines":["本期"]}},speakers={"店长":{"speed":1.2}})
        result=series.apply(target,self.new)
        self.assertEqual(result["speakers"]["店长"],dict(speed=1.2,voice_style="自然女声"))
        self.assertEqual(result["cover"]["portrait"],dict(kind="launch",lines=["本期"]))
        self.assertEqual(result,series.apply(result,self.new))
        self.assertEqual(series.report(target,self.new)["drift"],["speakers.店长.speed"])
        identity.resolve(result,self.new)

    def test_local_identity_and_rig_are_inlined_without_episode_moves(self):
        save(self.old/"settings"/"a.json",dict(theme="festival",series="门店培训",
                                             actor=False,logo="spark",music="bright"))
        save(self.old/"host.json",dict(model="robot",haircut="none",shirt="#448877",
                                      keyframes=[{"time":2,"expression":"neutral"}],yaw=-4))
        old=episode(series="旧",accent="#000000",identity=dict(profile="settings/a.json",music=False),
                    character="host.json")
        style=self.use(old)["style"]
        self.assertEqual(style,dict(series="门店培训",theme="festival",
                                   identity=dict(actor=False,logo="spark",music=False),
                                   character=dict(model="robot",haircut="none",shirt="#448877")))
        current=series.apply(episode(character=dict(model="host")),self.new)
        self.assertEqual(current["character"],dict(model="host"))
        self.assertEqual(series.apply(current,self.new),current)
        host=series.apply(episode(identity=dict(actor="spark")),self.new)
        self.assertNotIn("character",host)
        identity.resolve(host,self.new)

    def test_local_override_color_voice_and_brand_survive_reapply(self):
        self.use(episode(series="旧栏目",theme="classic",accent="#8855CC",voice_engine="qwen3",
                         voice_options={"speaker":"Serena"},voice_style="活泼",brand={"name":"旧"},
                         identity=dict(music="warm",logo="spark",actor="spark")))
        source=episode(theme="espresso",series="新栏目",voice_style="沉稳",character={},
                       identity=dict(logo=False,music=False))
        before=deepcopy(source)
        result=series.apply(source,self.new)
        self.assertEqual(source,before)
        self.assertEqual(result,source)
        identity.resolve(result,self.new)
        again=series.apply(result,self.new)
        self.assertEqual(result,again)
        report=series.report(source,self.new)
        self.assertTrue({"theme","series","brand","identity.logo","voice_style"}<=set(report["drift"]))
        self.assertEqual(report["reminders"],[])
        from_profile=series.apply(episode(identity="training"),self.new)
        active=identity.resolve(from_profile,self.new)
        self.assertEqual(active["theme"],"festival")
        self.assertEqual(active["series"],"门店实训")
        self.assertEqual(active["_identity"]["music"]["style"],"bright")
        self.assertNotIn("accent",from_profile)

    def test_external_files_bindings_and_paths_never_travel(self):
        profile=self.use(episode(series="{{customer}}",voice_ref="private.wav",
                         voice_style="C:\\Users\\Sandy\\secret.wav",
                         brand=dict(name="本品牌",closing="本月共300份"),
                         speakers={"店长":{"voice_ref":"private.wav","speed":1.1}},
                         identity=dict(actor={"idle":"people/host.png"},music={"file":"songs/secret.mp3"},
                                       logo="assets/private.gif"),cover=dict(kind="custom")))
        self.assertEqual(profile["style"],dict(brand={"name":"本品牌"},speakers={"店长":{"speed":1.1}}))
        self.assertEqual(set(profile["external"]),{"logo","actor","music","voice_ref","text","cover"})
        report=series.report(episode(),self.new)
        self.assertEqual(len(report["reminders"]),6)
        self.assertEqual(report["drift"],[])
        text=json.dumps((profile,report),ensure_ascii=False)
        for value in ("Sandy","secret","people","private","customer","300"):
            self.assertNotIn(value,text)
        save(self.root/"outside.json",{"series":"禁止读取"})
        outside=self.use(episode(identity="../outside.json",character="../outside.json"))
        self.assertEqual(outside["style"],{})
        self.assertEqual(outside["external"],["character","profile"])

    def test_reattach_authorized_reference_to_optional_engine(self):
        self.use(episode(voice_engine="indextts25",voice_options={"emotion_strength":.4},
                         voice_ref="old.wav"))
        current=episode(voice_ref="new.wav")
        result=series.apply(current,self.new)
        self.assertEqual(result["voice_ref"],"new.wav")
        self.assertEqual(result["voice_engine"],"indextts25")
        self.assertEqual(result["voice_options"],{"emotion_strength":.4})
        self.assertEqual(result,series.apply(result,self.new))
        other=series.apply(episode(voice_engine="voxcpm2",voice_ref="new.wav"),self.new)
        self.assertNotIn("voice_options",other)

    def test_untrusted_style_cannot_load_files_or_business_data(self):
        for item in ({"identity":"business"},{"identity":{"logo":"private.png"}},
                     {"character":"host.json"},{"identity":{"music":{"file":"track.mp3"}}},
                     {"voice_ref":"ref.wav"},{"brand":{"closing":"{{cost}}"}},{"theme":"unknown"},
                     {"accent":"garbage"},{"data":{"x":3}},{"scenes":[{}]},{"voice_seed":True},
                     {"speakers":{"role":{"voice_options":{"speaker":"C:/model.wav"}}}}):
            with self.subTest(item=item):
                save(self.profile,dict(version=1,style=item))
                with self.assertRaises(ValueError):series.apply(episode(),self.new,fresh=True)

    def test_cross_project_archive_is_data_only(self):
        raw=episode(identity="training")
        save(self.old/"episode.json",raw)
        expected=series.extract(self.old/"episode.json")
        self.assertEqual(expected["style"]["series"],"门店实训")
        for ext in (".lightpath",".zip"):
            bundle=self.root/("节目"+ext)
            with zipfile.ZipFile(bundle,"w") as archive:
                archive.write(self.old/"episode.json","cut/episode.json")
                archive.writestr("cut/art.py","raise RuntimeError('untrusted')")
                archive.writestr("engine/evil.py","raise RuntimeError('untrusted')")
            self.assertEqual(series.extract(bundle),{**expected,"external":["art"]})
        self.assertFalse(self.new.exists())

    def test_samples_and_nested_styles_preserve_explicit_settings(self):
        for path in (ROOT/"assets").glob("*/episode.json"):
            with self.subTest(source=path.parent.name):
                profile=series.extract(path)
                save(self.profile,profile)
                raw=json.loads(path.read_text(encoding="utf-8-sig"))
                copy=series.apply(raw,self.new)
                self.assertEqual(series.apply(copy,self.new),copy)
                self.assertFalse(series.report(copy,self.new)["drift"])
                save(self.new/"episode.json",raw)
                self.assertEqual(series.extract(self.new),profile)

    def test_cli_does_not_overwrite_or_rewrite_a_cut(self):
        save(self.old/"episode.json",episode(series="上期",theme="classic"))
        def run(*args):
            return subprocess.run([sys.executable,"-B","-X","utf8",str(ROOT/"scripts/series.py"),*args],
                                  env={**os.environ,"LIGHTPATH_USE_CURRENT":"1"},capture_output=True,
                                  encoding="utf-8")
        command=("extract",self.old,"--out",self.profile)
        export=run(*command)
        self.assertEqual(export.returncode,0,export.stderr)
        before=self.profile.read_bytes()
        self.assertNotEqual(run(*command).returncode,0)
        self.assertEqual(self.profile.read_bytes(),before)
        cut=self.new/"episode.json"
        save(cut,episode(series="最新",accent="#991144"))
        old=cut.read_bytes()
        result=run("check",self.new)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(set(json.loads(result.stdout)["drift"]),{"series","accent"})
        self.assertEqual(cut.read_bytes(),old)


if __name__=="__main__":
    unittest.main()
