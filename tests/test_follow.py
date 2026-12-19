"""Check the follow animation independently of speech synthesis and encoding."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import branding, ink, studio, voice


class FollowEnding(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.spec = dict(title="算一算", scenes=[
            dict(view="focus", chapter="验证", lines=["多卖二十五杯。", "正好打平。"])
        ])

    def build(self, **options):
        spec = {**self.spec, **options}
        return voice.build(spec, self.root, self.root, draft=True)

    def test_default_preserves_story_and_captions(self):
        plain = self.build(follow=False)
        srt = (self.root / "captions.srt").read_bytes()
        self.assertNotIn("follow", plain)
        self.assertEqual(plain["frames"], plain["panels"][-1]["end"])
        full = self.build()
        self.assertIn("关注", full["follow"])
        self.assertEqual(full["follow"], branding.follow_text({"follow": True}))
        self.assertEqual(full["frames"] - plain["frames"], branding.FOLLOW_FRAMES)
        self.assertEqual(full["panels"], plain["panels"])
        self.assertEqual(full["chapters"], plain["chapters"])
        self.assertEqual((self.root / "captions.srt").read_bytes(), srt)
        with wave.open(str(self.root / "voice.wav")) as sound:
            self.assertEqual(sound.getnframes(), full["frames"] * voice.STRIDE)

    def test_silent_storyboard_has_no_invitation(self):
        track = self.build(_silent_stage=True)
        self.assertNotIn("follow", track)
        self.assertEqual(track["frames"], track["panels"][-1]["end"])

    def test_custom_text_and_validation(self):
        text = "每天讲清一笔账"
        self.assertEqual(self.build(follow=text)["follow"], text)
        self.assertEqual(branding.follow_text({"follow": "字" * 20}), "字" * 20)
        for invalid in (0, 1, None, {}, [], "", "  ", "字" * 21, "甲\n乙", "甲\r乙"):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                branding.follow_text({"follow": invalid})

    def test_brand_uses_a_single_closing_slot(self):
        closing = "关注我，一起学经营"
        brand = dict(closing=closing)
        track = self.build(brand=brand)
        self.assertEqual(track["frames"] - track["panels"][-1]["end"], branding.OUT_FRAMES)
        self.assertEqual(track["follow"], closing)
        self.assertEqual(track["frames"], self.build(brand=brand, follow=False)["frames"])
        with patch.object(ink.Brush, "txt", autospec=True) as draw_text:
            self.render({**self.spec, "brand": brand}, track, track["frames"] - 12)
        self.assertEqual([call.args[3] for call in draw_text.call_args_list].count(closing), 1)

    def render(self, spec, track, n):
        width, height = studio.dimensions(spec, 270)
        pixels, surface = ink.sheet(width, height)
        back = studio.background(width, height, spec)
        # No scene painter should be required once the last shot has ended.
        studio.render_frame(surface, width, height, back, spec, track, 0, n, {})
        return pixels

    def test_invitation_appears_in_both_aspects(self):
        for aspect in ("16:9", "9:16"):
            with self.subTest(aspect=aspect):
                spec = {**self.spec, "aspect": aspect}
                track = self.build(aspect=aspect)
                start = track["panels"][-1]["end"]
                settled = (start + track["frames"]) // 2
                early = self.render(spec, track, start)
                late = self.render(spec, track, settled)
                self.assertGreater(np.count_nonzero(late[:, :, 1] > 200),
                                   np.count_nonzero(early[:, :, 1] > 200))
                other = self.render(spec, {**track, "follow": "下次见"}, settled)
                self.assertFalse(np.array_equal(late, other))


if __name__ == "__main__":
    unittest.main()
