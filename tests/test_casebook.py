"""Model, narration and real revision commands. No synthesis or network."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import casebook as model


def load(p):
    return p.read_text(encoding="utf-8-sig")


def example(name):
    return json.loads(load(ROOT / "assets" / name / "episode.json"))


class Model(unittest.TestCase):
    def test_numeric_expressions_and_short_circuit(self):
        env={"n": 260, "m": 50, "成本": 12}
        for expr, expected in [
            ("ceil(n * 40 / 200)", 52),
            ("round(m * 100 / n, 1)", 19.2),
            ("max(abs(-成本), min(+n, 4))", 12),
            ("floor(3.9) + 11 // 4 + 11 % 4 - 2**3", 0),
            ("1 if 0 <= m <= n and not n == 0 else 1/0", 1),
            ("m > 0 or 1/0 > 1", True),
            ("m < 0 and 1/0 > 1", False)
        ]:
            with self.subTest(expr=expr):
                self.assertEqual(model.calc(expr,env),expected)

    def test_no_general_python_or_unbounded_numbers(self):
        for expr in ("n.foo", "n[0]", "sum([n])", "lambda: n", "print(n)",
                     "round(n,ndigits=1)", "False", "2 << n", "'12' * 3",
                     "(n := 2)", "n in (1,2)", "f'{n}'", "[n for n in []]",
                     "missing", "1/0", "n+", "9**13", "round(3.2,11)",
                     "1e99", "1e309", "(-1)**.5", "1000000000000000+1",
                     "n+"*52+"n", "1"*513, None):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                model.calc(expr,{"n":4})
        for val in (False, "2", None, float("inf"), float("nan"), 10**16):
            with self.subTest(val=val), self.assertRaises(ValueError):
                model.number(val)

    def test_cn(self):
        for n, expected in [
            (0,"零"), (10,"十"), (15,"十五"), (52,"五十二"), (110,"一百一十"),
            (-12.05,"负十二点零五"), (1040,"一千零四十"), (30006,"三万零六"),
            (100000005,"一亿零五"), (1000000001,"十亿零一"),
            (1.999999999999,"二")]:
            with self.subTest(n=n):
                self.assertEqual(model.cn(n),expected)
        for n in (10**12, 1e-13):
            with self.assertRaises(ValueError):
                model.cn(n)

    def test_expand_numeric_and_display_strings(self):
        env={"a":1234,"qty":40,"ratio":.152}
        out=model.expand(["{{a}}","{{a:,}} 元","{{ qty:cn }} 人",
                          "{{ratio:.1%}}","{{ratio:.2f}}","{{data}}"],env)
        self.assertEqual(out,[1234,"1,234 元","四十 人","15.2%","0.15",env])
        self.assertIs(type(out[0]),int)
        for bad in ("{{a + 1}}", "{{unknown}}", "{{a", "{{qty:foo}}",
                    {"$if":"a > 0","then":"yes"}):
            with self.assertRaises(ValueError):
                model.expand(bad,env)

    def test_conditional_without_other_tokens(self):
        raw={"data":{"n":4},"title":{"$if":"n > 3","then":"增长","else":"回落"}}
        self.assertEqual(model.resolve(raw)["title"],"增长")
        self.assertEqual(model.resolve(model.variant(raw,["n=2"]))["title"],"回落")
        self.assertIsInstance(raw["title"],dict)
        legacy={"data":[{"foo":"bar"}],"title":"旧工程"}
        self.assertEqual(model.resolve(legacy),legacy)

    def test_declared_order_and_shape(self):
        data={"data":{"n":4},"derive":{"square":"n**2", "gain":"square-n"}}
        self.assertEqual(model.resolve(data)["data"]["gain"],12)
        for broken in ({"derive":{"a":"b+1","b":"5"}}, {"derive":{"n":"2"}},
                       {"derive":{"a-b":"1"}}, {"derive":[]},
                       {"rules":[{"when":"1"}]}, {"claims":3},
                       {"conclusions":[{"text":"增长"}]}, {"data":[],"derive":{}}):
            with self.subTest(broken=broken),self.assertRaises(ValueError):
                model.resolve({**data,**broken})

    def test_trial_values_do_not_mutate_original(self):
        old=example("members")
        backup=copy.deepcopy(old)
        new=model.variant(old,["return_now=50", "trial=53"])
        current=model.resolve(new)
        self.assertEqual(old,backup)
        self.assertEqual(current["data"]["target"],52)
        self.assertIn("超过",current["scenes"][1]["lines"][3]["text"])
        self.assertIn("回来五十人",current["scenes"][1]["lines"][1]["read"])
        self.assertEqual(current["scenes"][1]["values"],current["data"])
        report=model.diff(old,new)
        self.assertEqual(report["changes"]["data.return_now"],[40,50])
        self.assertIn("两批回来的都是 40 人。",report["invalidated"])
        self.assertIn("试算 50 人还没有追平。",report["invalidated"])
        self.assertEqual(model.diff(new,new)["invalidated"],[])
        for args in (["now=10","now=15"],["target=51"],["fake=12"],["now"],
                     ["now=1+2"],["now=true"],["now=NaN"],["now=null"],["now=[]"]):
            with self.subTest(args=args),self.assertRaises(ValueError):
                model.variant(old,args)
        with self.assertRaisesRegex(ValueError,"复购人数"):
            model.resolve(model.variant(old,["return_now=300"]))

    def test_reversal_and_manual_recording_review(self):
        old=example("launch")
        line=old["scenes"][0]["lines"][0]
        line.update(audio="take.wav",sync=1.14)
        new=model.variant(old,["fresh=400","comparison=1040"])
        report=model.diff(old,new)
        self.assertEqual(report["invalidated"],["上新店订单变化优于对照店。"])
        self.assertTrue(any("录音" in x for x in report["review"]))
        self.assertTrue(any("落点" in x for x in report["review"]))
        self.assertEqual(report["changes"]["data.classic"],[700,600])
        self.assertIn("400",report["changes"]["cover.lines[1]"][1])


class RevisionCommand(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory=Path(tmp.name)/"case"
        shutil.copytree(ROOT/"assets/members",self.directory)
        self.src=self.directory/"episode.json"

    def revise(self,*args,ok=True):
        run=subprocess.run([sys.executable,"-B","-X","utf8",str(ROOT/"scripts/studio.py"),
                            "revise",str(self.directory),*args],
                           capture_output=True,encoding="utf8",errors="replace")
        self.assertEqual(run.returncode==0,ok,run.stdout+run.stderr)

    def test_dry_run_then_save_and_backup(self):
        old=json.loads(load(self.src))
        cmd=("--set","return_now=50","--set","trial=53")
        self.revise(*cmd)
        self.assertEqual(json.loads(load(self.src)),old)
        new=model.variant(old,["return_now=50","trial=53"])
        folder=self.directory/"changes"/model.digest(new)
        self.assertEqual(json.loads(load(folder/"episode.json")),new)
        self.assertEqual(len(json.loads(load(folder/"changes.json"))["invalidated"]),2)
        self.revise(*cmd,"--save")
        self.assertEqual(json.loads(load(self.src)),new)
        self.assertEqual(json.loads(load(self.directory/".history"/(model.digest(old)+".json"))),old)

    def test_claim_blocks_commit(self):
        raw=json.loads(load(self.src))
        raw["claims"]=[{"when":"return_now == return_before","message":"请改动人数相同的结论。"}]
        model.save(self.src,raw)
        self.revise("--set","return_now=50","--save",ok=False)
        self.assertEqual(json.loads(load(self.src)),raw)
        self.assertIn("blocked",json.loads(load(next(self.directory.glob("changes/*/changes.json")))))


if __name__=="__main__":
    unittest.main()
