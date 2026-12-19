"""Short real H.264/AAC round trips, entirely local, with no voice model."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import skia

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import screencheck


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "需要 ffmpeg 和 ffprobe")
class ScreenCheckTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.render = self.root / "正式成片"
        self.render.mkdir()
        self.checks = self.root / "checks"
        self.movie = self.render / "episode.mp4"
        self.sub = self.render / "captions.srt"

    def movie_with(self, *, seconds=2, image="testsrc2=s=320x180", sound="sine=sample_rate=48000",
                   audio_offset=0, audio_length=None):
        filters = ["-f", "lavfi", "-i", f"{image}:r=20:d={seconds}"]
        if sound:
            filters += ["-itsoffset", str(audio_offset), "-f", "lavfi", "-i", sound]
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *filters, "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-c:a", "aac", "-t",
                        str(audio_length or seconds), str(self.movie)], check=True)
        self.track = dict(fps=20, frames=seconds * 20, panels=[
            dict(start=0, end=seconds * 20, lines=[dict(start=0, end=seconds * 20, text="这是测试。")])])
        self.sub.write_text(f"1\n00:00:00,000 --> 00:00:{seconds:02d},000\n这是测试。\n", encoding="utf-8-sig")

    def inspect(self, aspect="16:9"):
        r = screencheck.inspect(self.render, dict(aspect=aspect), self.track, self.checks)
        self.assertEqual(json.loads((self.checks / "screencheck.json").read_text(encoding="utf-8")), r)
        self.codes = {item["code"] for item in r["findings"]}
        return r

    def test_real_output_and_contact_sheet(self):
        for aspect, size in (("16:9", "320x180"), ("9:16", "180x320")):
            with self.subTest(aspect=aspect):
                self.movie_with(image=f"testsrc2=s={size}", sound="aevalsrc=0.12*sin(500*t)|-0.12*sin(500*t)")
                digest = hashlib.sha256(self.movie.read_bytes()).hexdigest()
                r = self.inspect(aspect)
                self.assertEqual(r["errors"] + r["warnings"], [])
                self.assertTrue(r["human"])
                self.assertEqual(r["captions"]["count"], 1)
                self.assertEqual(r["video"]["samples"], 8)
                self.assertGreater(r["audio"]["peak_dbfs"], -25)
                sheet = Path(r["sheet"])
                self.assertEqual(sheet, self.checks.resolve() / "contact-sheet.jpg")
                self.assertIsNotNone(skia.Image.MakeFromEncoded(sheet.read_bytes()))
                times = [s["seconds"] for s in r["samples"]]
                self.assertEqual(times, sorted(set(times)))
                self.assertTrue(0 <= times[0] < times[-1] < 2)
                self.assertEqual(hashlib.sha256(self.movie.read_bytes()).hexdigest(), digest)

    def test_dark_and_silent(self):
        self.movie_with(image="color=c=black:s=320x180", sound="anullsrc=r=48000")
        r = self.inspect()
        self.assertTrue(any("静音" in e for e in r["errors"]))
        self.assertIn("black", self.codes)
        self.assertNotIn("freeze", self.codes)
        self.assertTrue(any(t["label"] == "黑场" for t in r["samples"]))

    def test_long_static_and_overload_need_review(self):
        self.movie_with(seconds=7, image="color=c=red:s=320x180", sound="aevalsrc=1.25*sin(2000*t)")
        r = self.inspect()
        self.assertFalse(r["errors"])
        self.assertTrue({"freeze", "clip"} <= self.codes)
        self.assertTrue(any("爆音" in msg for msg in r["warnings"]))

    def test_local_silence_and_subtitle_problems(self):
        self.movie_with(seconds=4, sound=r"aevalsrc=if(between(t\,1\,3)\,0\,0.1*sin(2000*t))")
        self.sub.write_text("1\n00:00:00,500 --> 00:00:00,780\n这行字幕肯定读不完。\n\n"
                            "2\n00:00:00,750 --> 00:00:04,300\n字幕太晚了。\n\n"
                            "3\n时间损坏\n\n", encoding="utf-8")
        r = self.inspect()
        self.assertFalse(r["errors"])
        self.assertTrue({"gap", "srt_fast", "srt_overlap", "srt_outside", "srt_format",
                         "srt_sync", "srt_text", "srt_count"} <= self.codes)
        gap = next(item for item in r["findings"] if item["code"] == "gap")
        self.assertAlmostEqual(gap["start"], 1.0, delta=.1)
        self.assertAlmostEqual(gap["end"], 3.0, delta=.1)

    def test_late_audio_and_near_silence_are_advisory(self):
        self.movie_with(sound="aevalsrc=0.0001*sin(2000*t)", audio_offset=.5, audio_length=2.6)
        self.sub.unlink()
        r = self.inspect()
        self.assertFalse(r["errors"])
        self.assertTrue({"av_start", "av_end", "srt_missing", "quiet"} <= self.codes)

    def test_abrupt_audio_jump_on_scene_boundary(self):
        self.movie_with(sound=r"aevalsrc=if(between(t\,1\,1.001)\,0.98\,0.05*sin(2000*t)):s=48000")
        self.track["panels"][0]["end"] = 20
        self.track["panels"].append(dict(start=20, end=40, lines=[]))
        r = self.inspect()
        self.assertFalse(r["errors"])
        instant = next(item["start"] for item in r["findings"] if item["code"] == "splice")
        self.assertAlmostEqual(instant, 1.0, delta=.015)

    def test_broken_file_or_missing_stream(self):
        self.movie_with(sound=None)
        r = self.inspect()
        self.assertTrue(any("缺少音轨" in e for e in r["errors"]))
        self.movie.write_bytes(b"not a film")
        r = self.inspect()
        self.assertTrue(r["errors"])
        self.assertIsNone(r["sheet"])
        self.assertFalse((self.checks / "contact-sheet.jpg").exists())


if __name__ == "__main__":
    unittest.main()
