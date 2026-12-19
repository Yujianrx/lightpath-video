"""No voice model is needed: synthetic audio tests the actual offline mix path."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import numpy as np
import skia
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import casebook, identity, ink, training, voice


class Identity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def test_profiles_and_images(self):
        # 1x1 GIF. The red frame lasts 100 ms and the green frame lasts 150 ms.
        gif = "47494638396101000100800000ff000000ff0021f904000a0000002c000000000100010000020244010021f904000f0000002c00000000010001000002024c01003b"
        (self.base/"mark.gif").write_bytes(bytes.fromhex(gif))
        surf = skia.Surface(40,40)
        surf.getCanvas().clear(0xff223344)
        surf.makeImageSnapshot().save(str(self.base/"body.png"),skia.kPNG)
        profile = {"theme":"festival","actor":{"idle":"body.png","talk":"body.png"},"logo":"mark.gif"}
        (self.base/"channel.json").write_text(json.dumps(profile))
        spec = identity.resolve({"identity":"channel.json","accent":"#FF0000","series":"门店"},self.base)
        self.assertEqual(spec["theme"],"festival")
        self.assertNotIn("series",identity.chrome(spec))
        self.assertNotIn("accent",spec)
        self.assertEqual({p.name for p in identity.files(spec,self.base)},{"channel.json","body.png","mark.gif"})
        def color(t):
            identity.logo(ink.Brush(surf.getCanvas()),spec,20,20,30,t)
            return tuple(surf.makeImageSnapshot().toarray()[20,20])
        self.assertNotEqual(color(0),color(.12))
        self.assertEqual(color(0),color(.26))

    def test_validation(self):
        for cfg in ({"logo":"../logo.png"},{"music":{"gain":4,"style":"warm"}},{"actor":{}},
                    {"profile":"https://example.com/x.json"},{"music":{}},{"theme":"other"}):
            with self.assertRaises((ValueError,FileNotFoundError)):
                identity.resolve({"identity":cfg},self.base)
        self.assertFalse(identity.resolve({},self.base)["_identity"].get("actor"))
        self.assertEqual(identity.resolve({},self.base,"training")["theme"],"festival")

    def test_training(self):
        spec = casebook.resolve(json.loads((ROOT/"assets/training/episode.json").read_text(encoding="utf8")))
        spec = identity.resolve(spec,self.base)
        training.validate(spec)
        timeline = voice.build(spec,self.base,self.base,True)
        identity.mix(self.base,timeline,spec,audition=True)
        self.assertFalse((self.base/"dry.wav").exists())
        for aspect in ("16:9","9:16"):
            surf = skia.Surface(1920,1920)
            d = ink.Brush(surf.getCanvas(),theme="festival")
            spec["aspect"] = aspect
            for i,panel in enumerate(timeline["panels"]):
                st = ink.Stage(d,timeline,i,panel["lines"][1]["hit"]+12)
                fn = training.VIEWS if aspect=="16:9" else training.PORTRAIT_VIEWS
                fn["training"](d,st,spec["scenes"][i])
                identity.draw(d,st,spec)

    def _mix(self, music):
        scene = {"values":{"a":6,"b":3},"lines":[{"text":"下降","sfx":{"change":["a","b"]}}]}
        spec = identity.resolve({"identity":{"actor":"spark","music":music},"scenes":[scene]},self.base)
        track = {"frames":90,"panels":[{"lines":[dict(start=30,end=60,hit=45,source="recording")]}]}
        raw = np.zeros(voice.STRIDE*90)
        raw[voice.HZ:2*voice.HZ] = .13*np.sin(np.arange(voice.HZ)*.14)
        voice.save_wave(self.base/"voice.wav",raw)
        original = (self.base/"voice.wav").read_bytes()
        identity.mix(self.base,track,spec)
        self.assertEqual((self.base/"dry.wav").read_bytes(),original)
        self.assertEqual(len((self.base/"voice.wav").read_bytes()),len(original))
        self.assertNotEqual((self.base/"voice.wav").read_bytes(),original)
        self.assertGreater(spec["_identity"]["_mouth"][49],.2)
        self.assertAlmostEqual(spec["_identity"]["_mouth"][12],0)
        report = json.loads((self.base/"mix.json").read_text(encoding="utf8"))
        self.assertEqual(report["events"],[{"frame":45,"tone":"down"}])
        curve = identity._duck(track,.28)
        self.assertAlmostEqual(curve[55],.28,places=5)
        self.assertEqual(curve[80],1)

    def test_score(self):
        self._mix("bright")

    @unittest.skipUnless(shutil.which("ffmpeg"),"needs FFmpeg")
    def test_loop_external(self):
        voice.save_wave(self.base/"bed.wav",np.sin(np.arange(11025)*.1)*.1)
        self._mix({"file":"bed.wav","gain":.02})


if __name__ == "__main__":
    unittest.main()
