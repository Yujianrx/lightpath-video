"""Silent rehearsal tests on disposable projects only."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import skia

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import casebook
import shotplan
import studio
import voice


ART = """
def nothing(d, st, v):
    pass

def still(d, st, v):
    d.disc(960, 470, 200, d.key)

def cup(d, st, v):
    d.disc(465 + 940*st.enter(1.5), 470, 200, d.key)
    d.txt(960, 790, '多卖 20 杯', 96, align='center')

VIEWS = {'blank':nothing, 'still':still, 'cup':cup}
"""


class ShotPlan(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/"art.py").write_text(ART, encoding="utf8")
        self.checks = self.root/"checks"
        self.source = dict(title="咖啡店", scenes=[dict(
            view="blank", chapter="降价", role="hook",
            alternatives=[dict(view=v) for v in ("blank", "still", "cup")],
            lines=["多卖 20 杯，怎么反而少赚了？"])])

    def plan(self, fresh=True):
        original = deepcopy(self.source)
        with patch.object(voice, "synthesize_roles", side_effect=AssertionError("unexpected TTS")):
            copy, report = shotplan.plan(self.source, self.root, self.checks, art=True, fresh=fresh)
        self.assertEqual(self.source, original)
        self.assertEqual(studio.load(self.checks/"shotplan.json"), report)
        self.assertFalse((self.root/"episode.json").exists())
        self.assertFalse((self.root/".voice-cache").exists())
        self.assertFalse(list(self.checks.glob("**/*.wav")))
        return copy, report

    def test_same_clock_no_background_credit(self):
        self.source["brand"] = True
        result, report = self.plan()
        self.assertEqual(result["hook"], 3)
        self.assertEqual(report["content_start"], 54)
        blank, still, cup = report["candidates"]
        self.assertIsNone(blank["first_visible_frame"])
        self.assertEqual(blank["motion_peak"], 0)
        self.assertGreater(cup["motion_peak"], still["motion_peak"])
        self.assertIn("20", cup["overlap"])
        for candidate in report["candidates"]:
            self.assertEqual([f["frame"] for f in candidate["frames"]], list(shotplan.SAMPLES))
        for name in ("openings.png", "beats.png"):
            self.assertTrue(skia.Image.open(str(self.checks/name)).height() > 200)

    def test_manual_and_legacy(self):
        for fresh, hook in ((False, None), (True, 2)):
            if hook:
                self.source["hook"] = hook
            result, report = self.plan(fresh)
            self.assertEqual(report["recommended"], 3)
            self.assertEqual(report["selected"], hook or 1)
            if not fresh:
                self.assertEqual(self.source, result)
                self.assertEqual(report["changes"], [])
        self.source["hook"] = 8
        with self.assertRaises(ValueError):
            self.plan()

    def test_direction_respects_existing_performance(self):
        scene = self.source["scenes"][0]
        scene.update(lead=.11, tail=.31, lines=[
            dict(text="上升了。", read="上涨了。", action_word="上涨"),
            dict(text="追平了。", sync=0, pause=0, delivery="落点"),
            dict(text="回来了。", delivery="提问", emphasis="回来"),
            dict(text="你猜呢？"), "每杯便宜 2 元，", "试试下一步。"])
        result, _ = self.plan()
        new = result["scenes"][0]
        self.assertEqual((new["lead"], new["tail"]), (.11, .31))
        lines = new["lines"]
        self.assertEqual(lines[0]["sync"], "上涨")
        self.assertEqual(lines[1:3], scene["lines"][1:3])
        self.assertGreater(lines[3]["pause"], lines[4]["pause"])
        self.assertEqual(lines[4]["sync"], "2 元")
        self.assertNotIn("sync", lines[5])

    def test_keep_formulas_live_and_ignore_broken_alternate(self):
        self.source["data"] = dict(n=20)
        self.source["aspect"] = "9:16"
        scene = self.source["scenes"][0]
        scene["alternatives"].append(dict(view="missing"))
        scene["lines"] = [dict(text="这周 {{n}} 杯。", read="这周{{n:cn}}杯。"),
                          dict(text={"$if": "n > 0", "then": "增加了。", "else": "没变。"})]
        result, report = self.plan()
        self.assertEqual(report["skipped"][0]["hook"], 4)
        for line in result["scenes"][0]["lines"]:
            self.assertNotIn("sync", line)
        result["data"]["n"] = 0
        self.assertEqual(casebook.resolve(result)["scenes"][0]["lines"][1]["text"], "没变。")

    def test_recorded_or_locked_blocks_retiming(self):
        scene = self.source["scenes"][0]
        scene["locked"] = True
        self.assertEqual(self.plan()[0], self.source)
        scene.pop("locked")
        sound = np.arange(voice.HZ, dtype=np.float32)
        voice.save_wave(self.root/"test.wav", .2*np.sin(sound*.07))
        scene["lines"] = [dict(text="多卖 20 杯。", audio="test.wav", sync=.25)]
        result, report = self.plan()
        self.assertEqual(result, self.source)
        self.assertEqual(report["beats"][0]["source"], "manual")
        self.assertEqual(report["beats"][0]["timing"], "recorded")

    def test_short_shot_does_not_borrow_motion(self):
        self.source["scenes"][0].update(lines=["好。"], lead=0, tail=0)
        self.source["scenes"].append(dict(view="cup", chapter="第二镜", lines=["下一镜很有趣。"]))
        _, report = self.plan()
        first = report["candidates"][0]
        self.assertEqual(first["motion_peak"], 0)
        self.assertTrue(any(f["scene"] == 2 and not f["scored"] for f in first["frames"]))

    def test_only_new_unpinned_draft_can_replace_invalid_first_choice(self):
        self.source["scenes"][0]["alternatives"][0]["view"] = "missing"
        result, report = self.plan()
        self.assertEqual(report["skipped"][0]["hook"], 1)
        self.assertEqual(result["hook"], 3)
        with self.assertRaises(ValueError):
            self.plan(fresh=False)
        self.source["hook"] = 1
        with self.assertRaises(ValueError):
            self.plan()

    def test_one_flash_is_not_continuous_motion(self):
        records = [dict(frame=f, coverage=.6 if f == 0 else 0, labels=[], small=0,
                        movement=.6 if f == 15 else 0) for f in shotplan.SAMPLES]
        report = shotplan._readiness(records, "")
        self.assertEqual(report["visible_frames"], [0])
        self.assertEqual(report["motion_peak"], 0)

    def test_beat_board_shows_result_and_motion(self):
        scene = self.source["scenes"][0]
        scene["lines"] = [dict(text="每杯便宜两元。", sync="便宜", sfx="tap"),
                          dict(text="还差四十元。", sync="还差")]
        _, report = self.plan()
        beat = report["beats"][0]
        self.assertEqual(beat["sync"], "还差")
        self.assertEqual([n-beat["frames"][0] for n in beat["frames"]], [0, 10, 26])


if __name__ == "__main__":
    unittest.main()
