"""Unit, integration and seek checks for the optional 流光 theme."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import diagrams
import ember
import ink
import studio
import themes


class Trace(unittest.TestCase):
    def setUp(self):
        self.scene = dict(view="trace", headline="原本只买一杯", chapter="加购",
                          rows=[["实收", 10], ["成本", 6]], unit="元", signed=True,
                          op="-", result_label="贡献毛利变化",
                          lines=[{"text":"加一杯，多留四元。"}])

    def test_numbers_come_from_the_operands(self):
        for a, b, sign, answer in [(10, 6, "-", "+4"), (30, 40, "-", "-10"),
                                   (4, 3, "*", "+12"), (.1, .2, "+", "+0.3"),
                                   (1.2, .2, "-", "+1"), (0, 0, "-", "0")]:
            with self.subTest(a=a, b=b, sign=sign):
                scene = dict(self.scene, rows=[["甲", a], ["乙", b]], op=sign)
                diagrams.validate(scene)
                self.assertEqual(ember.numbers(scene)[2], answer)
        self.assertEqual(ember.numbers(dict(self.scene,signed=False))[2], "4")

    def test_bad_inputs_never_reach_the_painter(self):
        for change in [dict(op="/"), dict(motif="missing"), dict(count_unit="单"),
                       dict(result_unit="平方米"), dict(op="*",result_unit="平方厘米"),
                       dict(headline=""), dict(result=11), dict(signed=1),
                       dict(rows=[]), dict(rows=[["甲",1],["乙"]]),
                       dict(rows=[["甲", True],["乙",1]]),
                       dict(rows=[["甲", float("nan")],["乙",1]]),
                       dict(rows=[["甲", 1.2345678],["乙",1]]),
                       dict(rows=[["甲", 10**1000],["乙",1]]),
                       dict(lines=[{"beats":{"factor":{}}}]*2)]:
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    diagrams.validate({**self.scene, **change})

    def test_area_uses_the_product_unit(self):
        scene = dict(self.scene, op="*", rows=[["长",4], ["宽",3]], signed=False,
                     unit="米", count_unit="米", result_unit="平方米", result_label="面积")
        diagrams.validate(scene)
        timeline = dict(panels=[dict(start=0, end=120, lines=[dict(start=5,end=110)])])
        pixels, screen = ink.sheet(160,90)
        brush = ink.Brush(screen.getCanvas(), theme="ember")
        stage = ink.Stage(brush, timeline, 0, 110)
        for render in (ember.landscape, ember.portrait):
            with patch.object(ember, "_amount") as draw:
                render(brush, stage, scene)
                self.assertEqual([call.args[3:5] for call in draw.call_args_list],
                                 [("4","米"), ("3","米"), ("12","平方米")])
        del scene["result_unit"]
        with patch.object(ember, "_amount") as draw:
            ember.landscape(brush, stage, scene)
            self.assertEqual(draw.call_args.args[3:5], ("12","米"))

    def test_word_timing_has_priority(self):
        cue = dict(start=0, end=100, hit=10, beats={"factor":{"frame":30},"answer":{"frame":60}})
        timeline = dict(panels=[dict(start=0, end=105, lines=[cue])])
        stage = ink.Stage(None, timeline, 0, 30)
        self.assertEqual(ember._timing(stage), [0, -1])
        del cue["beats"]
        self.assertGreater(ember._timing(stage)[0], 0)

    def test_native_portrait_and_landscape_seek(self):
        with tempfile.TemporaryDirectory() as folder:
            for aspect in ("9:16", "16:9"):
                for motif in ("orbit", "latte", "flow"):
                    scene = deepcopy(self.scene)
                    if motif == "flow":
                        scene.update(view="flow",nodes=["杯数","成本","贡献"])
                    else:
                        scene.update(motif=motif)
                    raw = dict(title="试镜",aspect=aspect,theme="ember",scenes=[scene])
                    spec, views, _ = studio.compile_spec(raw,Path(folder))
                    self.assertIn(("portrait",scene["view"]), views)
                    line = dict(start=5,end=115,text=scene["lines"][0]["text"])
                    track = dict(panels=[dict(start=0,end=120,lines=[line],chapter="加购")],
                                 chapters=[dict(start=0,name="加购")],frames=120)
                    w,h = studio.dimensions(spec,270)
                    buf,screen = ink.sheet(w,h)
                    back = studio.background(w,h,spec)

                    def draw(frame):
                        studio.render_frame(screen,w,h,back,spec,track,0,frame,views)
                        return buf.copy()

                    with self.subTest(aspect=aspect, motif=motif):
                        finished = draw(104)
                        early = draw(3)
                        self.assertGreater(np.count_nonzero(early != finished), 800)
                        self.assertTrue(np.array_equal(draw(104), finished))

    def test_theme_is_opt_in(self):
        self.assertEqual(studio.background(160,90,{}).theme, "classic")
        self.assertEqual(themes.replacements("classic"), {})
        self.assertEqual(themes.get_theme("ember").accent, "#FFAE51")


if __name__ == "__main__":
    unittest.main()
