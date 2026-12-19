"""The first thing a viewer hears should explain why to keep watching."""
from copy import deepcopy
import sys
import tempfile
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import casebook,story,focus

class Writing(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.first=dict(id="open",speaker="n",text="光迹科普升级了什么？")
        self.second=dict(id="demo",text="一句话，自动剪好一条视频。",action_word="剪好")
        self.raw=dict(title=self.first["text"],scenes=[dict(view="demo",chapter="成片",lines=[self.first,self.second])])
        self.f=dict(audience="不会剪片的人",question="能替我省哪一步？",payoff="自动剪视频",
                    signals=[["AI","人工智能"],["剪视频","剪好视频"]],proof=["demo"],first_by=6)
        self.choice="AI 怎么自动帮你剪视频？"
        self.guide=dict(focus=self.f,openings=["今天聊聊光迹科普。",self.choice])
    def run_plan(self,fresh=True):
        casebook.save(self.root/"story.json",self.guide)
        return story.plan(self.raw,self.root,fresh=fresh)
    def test_start_with_value(self):
        old=deepcopy(self.raw)
        draft,report=self.run_plan()
        self.assertEqual(self.raw,old)
        self.assertEqual(report["selected"],3)
        self.assertEqual(draft["scenes"][0]["lines"][0],dict(id="open",speaker="n",text=self.choice))
        self.assertEqual(draft["scenes"][0]["lines"][1]["sync"],"剪好")
        self.assertEqual(report["openings"][0]["missing"],["AI","剪视频"])
    def test_repeating_title_without_focus(self):
        self.guide.pop("focus")
        self.assertEqual(self.run_plan()[1]["selected"],3)
    def test_other_product(self):
        self.f.update(signals=[["每月","一个月"],["花","多扣"]])
        self.guide["openings"]=["每月还会多扣多少钱？","功能很多，有哪些新功能？"]
        self.assertEqual(self.run_plan()[1]["selected"],2)
    def test_missing_promise(self):
        self.guide["openings"]=["大家好，一起来看看。"]
        with self.assertRaisesRegex(ValueError,"重点"):self.run_plan()
    def test_stale_evidence(self):
        self.f["proof"]=["missing"]
        with self.assertRaisesRegex(ValueError,"唯一"):self.run_plan()
    def test_late_evidence(self):
        report=self.run_plan()[1]
        track=dict(panels=[dict(lines=[dict(id="open",start=0,end=40,text=self.choice),
                                        dict(id="demo",start=240,end=320,text="现场演示")])])
        focus.timeline(report,track)
        self.assertEqual(report["evidence"][0]["seconds"],8)
        self.assertIn("超过预定",report["warnings"][0])
    def test_no_rewrite(self):
        self.assertEqual(self.run_plan(False)[0],self.raw)
        for k,v in (("sync",0),("audio","keep.wav"),("selected_take",1),("locked",True)):
            self.first[k]=v
            self.assertEqual(self.run_plan()[0]["scenes"][0]["lines"][0],self.first)
            del self.first[k]
        self.raw["scenes"][0]["locked"]=True
        self.assertEqual(self.run_plan()[0],self.raw)
        self.raw["scenes"][0].pop("locked")
        (self.root/"takes").mkdir()
        casebook.save(self.root/"takes/index.json",{})
        self.assertEqual(self.run_plan()[0],self.raw)
    def test_pinned(self):
        self.guide["opening"]=1
        self.second["sync"]=0
        draft,rep=self.run_plan()
        self.assertTrue(rep["warnings"])
        self.assertEqual(draft,self.raw)
    def test_template_and_reversal(self):
        self.raw.update(data=dict(count=20,unit=8),derive=dict(net="count*unit-200"),
                        conclusions=[dict(when="net<0",text="多卖 {{count}} 杯仍有缺口")])
        self.guide=dict(openings=[dict(text="多卖 {{count}} 杯，为什么还少赚？")],
                        checks=[dict(expect="net==-40"),dict(set=dict(count=25),expect="net==0",invalidate=True)])
        draft,rep=self.run_plan()
        self.assertIn("{{count}}",draft["scenes"][0]["lines"][0]["text"])
        self.assertIn("20",rep["openings"][1]["text"])
        self.assertEqual(rep["checks"][1]["invalidated"],["多卖 20 杯仍有缺口"])
        self.guide["checks"][1]["expect"]="net<0"
        with self.assertRaisesRegex(ValueError,"推演未通过"):self.run_plan()
    def test_preserve_conditionals(self):
        self.raw["data"]=dict(x=1)
        self.raw["scenes"][0]["lines"][0]={"$if":"x>0","then":"增加了","else":"没有增加"}
        self.guide={}
        self.assertIn("$if",self.run_plan()[0]["scenes"][0]["lines"][0])
    def test_topic(self):
        plan=story.brief("60 秒竖屏，为什么两家店的好评率都升，总好评率反而降了？")
        self.assertEqual(plan["possible_seconds"],60)
        self.assertEqual(plan["possible_aspect"],"9:16")
        self.assertEqual(plan["angles"][0]["key"],"mix")
        self.assertEqual(len({v["key"] for v in plan["angles"]}),3)
        self.assertIn("产品",story.brief("新版升级")["audience"]["viewer"])
    def test_two_distinct_business_decisions(self):
        root=Path(__file__).resolve().parents[1]/"assets"
        examples=[
            ("members","会员经营要看什么？","回来的人多了，复购率就一定更高吗？",
             [["回来的人"],["复购率"]],"members_compare",
             dict(set={"return_now":50},expect="return_now>return_before and rate_now<rate_before",invalidate=True)),
            ("margin","今天聊聊咖啡促销。","多卖 {{extra}} 杯咖啡，怎么反而少赚 {{amount}} 元？",
             [["多卖"],["少赚"]],"margin_balance",
             dict(set={"extra":25},expect="delta==0",invalidate=True))]
        import json
        for name,intro,hook,terms,evidence,check in examples:
            self.raw=json.loads((root/name/"episode.json").read_text(encoding="utf-8-sig"))
            self.raw["scenes"][0]["lines"][0]=dict(id="start",text=intro)
            self.f.update(signals=terms,proof=[evidence],audience="门店老板",question=intro,payoff=hook)
            self.guide.update(openings=[hook],checks=[check])
            draft,rep=self.run_plan()
            self.assertEqual(rep["selected"],2)
            self.assertTrue(rep["checks"][0]["invalidated"])
            self.assertEqual(draft["scenes"][0]["lines"][0]["text"],hook)

    def test_no_role_override(self):
        self.guide["openings"]=[dict(text=self.choice,speaker="bad")]
        with self.assertRaisesRegex(ValueError,"只允许"):self.run_plan()

    def test_matching_words_do_not_authorize_reversing_the_facts(self):
        examples=[
            ("新品卖了300份，为什么全店一单都没多？","mix","新品卖了300份，总单量没变。",
             "新品卖了300份，总单量反而多了300单。",[["新品"],["总单量","全店"]]),
            ("会员系统升级后，注册翻倍，为什么30天复购率却下降了？","window","注册翻倍，30天复购率却降了。",
             "升级会员系统，自动帮你提高30天复购率。",[["会员","注册"],["复购率"]]),
            ("给收银员做培训，会员满30元减5元，退款后只剩29元还能减吗？","procedure","退完只剩29元，满减还算吗？",
             "退完只剩29元，反而能再减5元。",[["29元"],["满减","减5元"]]),
            ("给新手介绍新版光迹科普，一句话就能拿到有配音的成片。","demo","一句话就能拿到带配音的成片。",
             "一句话做成片，自动写稿配音升级了什么？",[["一句话"],["配音"],["成片"]])]
        for brief,key,good,bad,terms in examples:
            with self.subTest(brief=brief):
                self.first["text"]=good
                self.f.update(signals=terms,question=brief,payoff=good)
                self.guide.update(brief=brief,openings=[bad])
                draft,rep=self.run_plan()
                self.assertEqual(rep["angles"][0]["key"],key)
                self.assertEqual(rep["recommended"],1)
                self.assertEqual(rep["selected"],1)
                self.assertTrue(rep["openings"][1]["on_topic"])
                self.assertFalse(rep["openings"][1]["eligible"])
                self.assertEqual(draft["scenes"][0]["lines"][0]["text"],good)

    def test_approval_and_timing(self):
        self.guide["openings"]=[dict(text="AI 能帮你剪视频。",beats=["剪视频"])]
        with self.assertRaisesRegex(ValueError,"approved"):self.run_plan()
        self.first.update(text="AI 怎么剪视频？")
        self.f["approved"]=[2]
        draft,rep=self.run_plan()
        self.assertEqual(rep["selected"],2)
        self.assertEqual(draft["scenes"][0]["lines"][0]["beats"],["剪视频"])
        self.first["beats"]=["剪视频"]
        self.assertEqual(self.run_plan()[0]["scenes"][0]["lines"][0],self.first)

    def test_guards_reject_wrong_direction_even_when_pinned(self):
        self.raw.update(data=dict(now=10,before=20),derive=dict(delta="now-before"))
        self.first.update(text="订单多了。")
        self.guide["openings"]=["订单少了。","订单持平。"]
        self.f.update(signals=[["订单"]],approved=[1,2,3],
                      guards={"1":"delta>0","2":"delta<0","3":"delta==0"})
        draft,rep=self.run_plan()
        self.assertEqual(rep["selected"],2)
        self.assertFalse(rep["openings"][0]["guard_passed"])
        self.guide["opening"]=1
        with self.assertRaisesRegex(ValueError,"guards"):self.run_plan()
        del self.guide["opening"]
        self.raw=draft
        self.assertTrue(self.run_plan(False)[1]["protected"])
        self.raw["data"]["now"]=20
        with self.assertRaisesRegex(ValueError,"guards"):self.run_plan(False)
        self.assertEqual(self.run_plan()[1]["selected"],3)
        self.raw["data"]["now"]=30
        with self.assertRaisesRegex(ValueError,"guards"):self.run_plan()

    def test_invalid_approvals_and_guards(self):
        for field,value in (("approved",[True]),("approved",[]),("approved",[2,2]),("approved",[9]),
                            ("guards",{"0":"1>0"}),("guards",{"1":"1"}),("guards",{"2":"bad"})):
            with self.subTest(value=value):
                self.f[field]=value
                with self.assertRaisesRegex(ValueError,field):self.run_plan()
                del self.f[field]
        self.f["approved"]=[3]
        self.guide["opening"]=1
        with self.assertRaisesRegex(ValueError,"approved"):self.run_plan()

if __name__=="__main__":unittest.main()
