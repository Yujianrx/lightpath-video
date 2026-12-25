import base64
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import casebook, editorial, geometry, story, studio, webcut


class EditorialTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name)
        self.shop = ROOT/"assets"/"halfprice"
        self.raw = studio.load(self.shop/"episode.json")
        self.math = studio.load(ROOT/"assets"/"perimeter"/"episode.json")
        self.guide = story.load(self.shop)

    def test_presets(self):
        library = editorial.library()
        self.assertEqual(len(library),10)
        self.assertEqual([r["id"] for g in library.values() for r in g["rules"]],
                         [f"{j:02d}" for j in range(1,51)])
        self.assertTrue(all(r["action"] and r["check"] and r["example"]
                            for g in library.values() for r in g["rules"]))

    def test_routing_and_control(self):
        for text,field in [("奶茶第二杯半价","restaurant"),("圆的面积","math"),
                           ("植物细胞","science"),("历史考古","history"),
                           ("库存变化","business"),("吉他","general")]:
            result = editorial.direction(text)
            self.assertEqual(result["domain"],field)
            self.assertNotIn("conversion",result["groups"])
        self.assertEqual(editorial.direction("咖啡","history")["domain"],"history")
        self.assertEqual(editorial.direction("咖啡培训")["goal"],"teach")
        self.assertEqual(editorial.direction("竖屏")["goal"],"short")
        self.assertIn("conversion",editorial.direction("餐饮",goal="service")["groups"])
        with self.assertRaises(ValueError):
            editorial.direction("x",groups=["hook","hook"])

    def test_existing_project_untouched(self):
        initial = copy.deepcopy(self.raw)
        data,report = story.plan(initial,self.project)
        self.assertEqual(data,self.raw)
        self.assertNotIn("editorial",report)
        editorial.timeline(report,{})

    def test_authored_brief(self):
        original = copy.deepcopy(self.raw)
        _,report = story.plan(self.raw,self.shop,fresh=True)
        self.assertEqual(original,self.raw)
        self.assertEqual(report["editorial"]["opening_count"],5)
        self.assertEqual(report["selected"],1)
        self.assertEqual(len(report["editorial"]["evidence"]),4)
        self.assertEqual(len(report["editorial"]["review"]),10)

    def test_timeline_and_changed_cut(self):
        spec = casebook.resolve(self.raw)
        lines = [line for scene in spec["scenes"] for line in scene["lines"]]
        cues = [dict(id=row["id"],start=n*60,end=n*60+45,text=row["text"]) for n,row in enumerate(lines)]
        track = dict(fps=30,panels=[dict(lines=cues)])
        _,report = story.plan(self.raw,self.shop)
        editorial.timeline(report,track)
        self.assertEqual(report["editorial"]["evidence"][0]["start"],4)
        cues[2]["text"] = "录入了旧版"
        with self.assertRaisesRegex(ValueError,"实片证据"):
            editorial.timeline(report,track)

    def test_stale_claim_and_bad_math(self):
        for change in [dict(claim="错误版本"),dict(line="absent"),dict(expect="gain == 5")]:
            guide = copy.deepcopy(self.guide)
            guide["editorial"]["evidence"][1].update(change)
            casebook.save(self.project/"story.json",guide)
            with self.assertRaises(ValueError):
                story.plan(self.raw,self.project)

    def test_what_if(self):
        d = webcut.dataset(self.raw)["lab"]
        self.assertEqual(d["states"][d["initial"]]["values"],[3,4,10])
        self.assertEqual(d["states"][7]["values"],[5,2,10])
        other = casebook.variant(self.raw,["cost=8"])
        self.assertEqual(webcut.dataset(other)["lab"]["initial"],7)
        self.assertEqual(self.raw["data"]["cost"],6)
        story.plan(other,self.shop)

    def test_boundaries(self):
        for change in [dict(steps=[6]),dict(steps=[1,2]),dict(steps=[6,10]),
                       dict(steps=[6,6]),dict(steps=[False,6]),dict(steps=list(range(122))),
                       dict(input="gain"),dict(plot="rectangle"),dict(metrics=[])]:
            v = copy.deepcopy(self.raw)
            v["lab"].update(change)
            with self.assertRaises(ValueError):
                webcut.dataset(v)
        self.raw["claims"]=[dict(when="cost<8",message="旧结论失效")]
        with self.assertRaises(ValueError):
            webcut.dataset(self.raw)

    def test_public_projection(self):
        self.raw["title"] = "</script><script>alert(1)</script>@@VIDEO@@"
        self.raw["internal_memo"] = "PRIVATE-REVIEW"
        p = webcut.standalone(self.raw,self.project)
        webpage = p.read_text(encoding="utf8")
        self.assertNotIn("PRIVATE-REVIEW",webpage)
        self.assertNotIn("<script>alert",webpage)
        self.assertEqual(webpage.count("</script>"),1)
        self.assertNotEqual(webcut.standalone(self.raw,self.project),p)
        with self.assertRaises(FileExistsError):
            webcut.export(self.raw,p)

    def test_streamed_movie(self):
        movie = self.project/"sample.mp4"
        movie.write_bytes(bytes(range(256))*1027)
        track = dict(fps=30,chapters=[dict(name="首章",start=0)],panels=[])
        path = webcut.export(dict(title="示例"),self.project/"film.html",movie,track)
        payload = path.read_text(encoding="utf8").split("data:video/mp4;base64,")[1].split('"')[0]
        self.assertEqual(base64.b64decode(payload,validate=True),movie.read_bytes())
        with self.assertRaises(ValueError):
            webcut.standalone(dict(title="示例"),self.project)

    def test_rectangle_and_measurement(self):
        for aspect in ("9:16","16:9"):
            studio.compile_spec(dict(self.math,aspect=aspect),self.project)
        for scene in casebook.resolve(self.math)["scenes"]:
            for tick in range(61):
                w,h = geometry.sides(scene,tick/60)
                self.assertAlmostEqual(2*(w+h),20)
                self.assertLessEqual(w*h,25.000000001)
        states=webcut.dataset(self.math)["lab"]["states"]
        self.assertEqual([row["values"][1] for row in states],[9,16,21,24,25,24,21,16,9])
        with self.assertRaises(ValueError):
            geometry.validate(dict(self.math["scenes"][0],end_side=10))
