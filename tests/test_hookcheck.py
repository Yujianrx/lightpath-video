"""Exercise opening checks with short encoded movies, without TTS."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import hookcheck


@unittest.skipUnless(shutil.which("ffmpeg"), "需要 ffmpeg")
class HookTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.render = Path(tmp.name)
        self.beat = dict(word="剪视频", frame=30, source="manual",
                         box=[.4, .1, .94, .8], action="切片")
        self.line = dict(beats=dict(cut=self.beat))
        self.track = dict(fps=30, panels=[dict(lines=[self.line])])

    def clip(self, start=1, quiet=False, captions=False):
        video = "color=c=0x212335:s=320x180:d=3.5:r=30"
        if start is not None:
            y = 155 if captions else 56
            video += f",drawbox=x=166:y={y}:w=68:h=25:c=white:t=fill:enable='gte(t,{start})'"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi",
                        "-i", video, "-f", "lavfi", "-i", "anullsrc" if quiet else "sine",
                        "-t", "3.5", "-c:v", "libx264", "-preset", "ultrafast",
                        "-c:a", "aac", str(self.render/"episode.mp4")], check=True)
        r = hookcheck.inspect(self.render, self.track)
        json.dumps(r)
        return r

    def test_synced_and_outside_window(self):
        self.line["beats"]["later"] = dict(frame=90)
        r = self.clip()
        self.assertEqual(r["warnings"], [])
        self.assertEqual(len(r["events"]), 1)
        e = r["events"][0]
        self.assertTrue(e["audible"] and e["visible"])
        self.assertAlmostEqual(e["offset"], 0, delta=.05)
        self.assertEqual(r["seconds"], 3)

    def test_estimated_early_and_late(self):
        self.beat["source"] = "estimated"
        for start in (.6, 1.4):
            with self.subTest(start=start):
                r = self.clip(start)
                self.assertTrue(any("estimated" in s for s in r["limitations"]))
                self.assertAlmostEqual(r["events"][0]["offset"], start-1, delta=.06)
                self.assertTrue(any(("提前" if start < 1 else "滞后") in s for s in r["warnings"]))

    def test_missing_box_does_not_use_subtitle_motion(self):
        del self.beat["box"]
        r = self.clip(quiet=True, captions=True)
        self.assertFalse(r["events"][0]["visible"])
        self.assertFalse(r["events"][0]["audible"])
        self.assertTrue(r["warnings"])

    def test_legacy_and_missing_input(self):
        del self.line["beats"]
        self.assertTrue(hookcheck.inspect(self.render, self.track)["warnings"])
        r = self.clip(None)
        self.assertEqual(r["events"], [])
        self.assertTrue(any("没有动作词" in s for s in r["limitations"]))


if __name__ == "__main__":
    unittest.main()
