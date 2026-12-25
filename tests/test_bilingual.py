"""Caption and draft timing regressions. No TTS model required."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import portrait
import voice
import screencheck
import studio


class Bilingual(unittest.TestCase):
    def test_language_specific_directions(self):
        self.assertEqual(voice.directed_text("Warm",("Wait","Bright","Wait",1)),
                         '(Warm, Bright, Emphasize "Wait")Wait.')
        self.assertEqual(voice.directed_text("",('She said, “Wait!”',"","",1)), 'She said, “Wait!”')
        self.assertEqual(voice.directed_text("温暖",("闪电","","闪电",1)), "(温暖，重读“闪电”)闪电。")
        self.assertEqual(screencheck.caption_units("<i>Light</i> 先到！"), 4.5)

    def test_two_languages_have_independent_voices_and_readings(self):
        root = Path(__file__).resolve().parents[1] / "assets" / "bilingual"
        spec, _, _ = studio.compile_spec(studio.load(root / "episode.json"), root, False)
        plan = voice.plan_delivery(spec)
        self.assertIn("先看到闪电", plan[0,0][0][0][0])
        self.assertIn("Why do we see lightning", plan[1,0][0][0][0])
        roles = voice.profiles(spec)
        for name, lang in (("en","English"), ("zh","普通话")):
            style, _, _, ref = voice.voice_settings(roles[name], root)
            self.assertIn(lang, style)
            self.assertIsNone(ref)

    def test_portrait_breaks_between_words(self):
        for text in (
            "The speed of sound depends on temperature.",
            "When the storm arrives, lightning strikes first.",
            "Don't miss the light-sensitive part of the experiment.",
            "The total is now $12,345.67 after taxes.",
        ):
            with self.subTest(text=text):
                lines = portrait.wrap(text, 910, 56)
                self.assertEqual(len(lines), 2)
                self.assertEqual(" ".join(lines), text)
                self.assertNotIn(lines[1][0], ",.!?;:")

    def test_unbreakable_words_and_numbers_scale_in_place(self):
        for text in ("lightning", "it’s", "ice-cold", "12,345.67%", "2026", "3:45"):
            self.assertEqual(portrait.wrap(text, 40, 56), [text])

    def test_chinese_and_mixed_captions(self):
        left, right = "今天卖出一杯咖啡，", "明天再卖出三杯咖啡。"
        self.assertEqual(portrait.wrap(left + right, 910, 56), [left, right])
        for token in ("12.5%", "lightning"):
            text = "这次试验中" + token + "需要看清楚。"
            lines = portrait.wrap(text, 400, 56)
            self.assertEqual(len(lines), 2)
            self.assertEqual("".join(lines), text)
            self.assertTrue(any(token in line for line in lines))

    def test_chinese_and_numeric_drafts_are_unchanged(self):
        for text in ("先看到闪电，再听到雷声。", "第二杯半价，少收了12.5元。", "2026", "一"):
            samples, _, _ = voice.assemble([((text, "", "", 1.04), 0)], None)
            self.assertEqual(len(samples), round(voice.HZ * max(.45, len(text) / (5 * 1.04))))

    def test_english_draft_uses_words_and_keeps_speed_and_pauses(self):
        text = "Why do we see lightning before we hear thunder? Light travels much faster than sound."
        chunks = [((text, "", "", 1), .25), ((text, "", "", 1.25), 0)]
        samples, spans, _ = voice.assemble(chunks, None)
        duration = spans[0][2]
        self.assertTrue(4 < duration < 7)
        self.assertAlmostEqual(spans[1][1], duration + .25)
        self.assertAlmostEqual(spans[1][2], duration / 1.25, places=4)
        self.assertFalse(samples.any())
        self.assertGreater(voice._draft_seconds("闪电 lightning 123", 1),
                           voice._draft_seconds("闪电 lightning", 1))


if __name__ == "__main__":
    unittest.main()
