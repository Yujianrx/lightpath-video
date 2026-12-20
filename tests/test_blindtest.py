"""Offline clip, form navigation and manual grading regression tests."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import blindtest
import casebook


class Study(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project=Path(tmp.name)
        shutil.copy(ROOT/"assets/members/episode.json",self.project/"episode.json")
        self.args=SimpleNamespace(hook=1,bank=None)

    def test_public_page_does_not_include_key(self):
        with patch.object(blindtest,"_clip",return_value="abc"):
            blindtest.run(self.args,self.project)
        folder=self.project/"blindtest/hook-1"
        form=(folder/"答题.html").read_text(encoding="utf8")
        review=(folder/"汇总.html").read_text(encoding="utf8")
        self.assertIn('connect-src \'none\'',form)
        self.assertNotIn("评分参考",form)
        self.assertNotIn("从 25% 降至 20%",form)
        self.assertNotIn("新增 260 人",form)
        self.assertIn("从 25% 降至 20%",review)
        self.assertIn("vid.onended",form)
        self.assertIn("data:video/mp4;base64,",form)
        self.assertIn('id="followup" hidden',form)
        self.assertIn('id="reason" rows="2" maxlength="280"',form)
        self.assertIn('id="interest"',review)

    def test_custom_bank(self):
        self.args.bank=self.project/"bank.json"
        self.args.bank.write_text("{}",encoding="utf8")
        with self.assertRaises(ValueError):
            blindtest.run(self.args,self.project)
        self.assertNotIn("</script>",blindtest._json({"foo":"</script><i>"}))
        raw=json.loads((ROOT/"assets/launch/episode.json").read_text(encoding="utf8"))
        raw["data"]["fresh"]=201
        self.assertIn("799",blindtest.bank_for(casebook.resolve(raw))["mechanism"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"needs FFmpeg")
    def test_silent_sections(self):
        p=self.project
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                        "color=red:s=64x36:d=15:r=30","-f","lavfi","-i",
                        "sine=frequency=330:duration=15","-c:v","libx264",
                        "-pix_fmt","yuv420p","-c:a","aac",str(p/"in.mp4")],check=True)
        for start,n in [(0,90),(3,360)]:
            self.assertTrue(blindtest._clip(p/"in.mp4",p/"out.mp4",start,n))
        with self.assertRaises(ValueError):
            blindtest._clip(p/"out.mp4",p/"short.mp4",3,360)

    @unittest.skipUnless(shutil.which("node"),"needs Node for the browser-free JS checks")
    def test_anonymous_form_and_review(self):
        # Minimal DOM surface. Imports never carry manual grades.
        setup="""
        const assert=require('node:assert/strict');
        class El{
          constructor(){this.children=[];this.value=''}
          reportValidity(){return this.value.length>0}
          appendChild(k){this.children.push(k)}
          replaceChildren(){this.children=[]}
          setAttribute(){} setCustomValidity(){} play(){} click(){} remove(){}
        }
        const els=new Map(), window={scrollTo(){}};
        let choice={name:'will',value:'yes'};
        const document={
          getElementById(id){if(!els.has(id))els.set(id,new El());return els.get(id)},
          querySelector(){return choice},
          createElement(){return new El()},body:new El()
        };
        const batch='test',clips=['',''],transfer='new';
        """
        form=setup+blindtest.COMMON+blindtest.FORM+"""
        $('seat').value='01';$('start').onclick();
        assert.equal(vid.muted,true);
        assert.equal($('answer').hidden,true);
        vid.onended();assert.equal($('answer').hidden,false);
        $('reply').value='test';$('next').onclick();
        assert.equal($('answer').hidden,true);
        vid.onended();$('reply').value='two';$('next').onclick();
        assert.equal($('prompt').textContent,transfer);
        $('reply').value='three';$('next').onclick();
        assert.deepEqual(response,{batch,slot:'01',answers:['test','two','three'],intent:'yes'});
        assert.equal($('finish').hidden,false);
        """
        intent=setup+blindtest.COMMON+blindtest.FORM+"""
        $('seat').value='03';$('start').onclick();vid.onended();
        $('reply').value='杯子一样，价格不同。';
        choice=null;$('next').onclick();
        assert.equal(step,0);assert.equal(playing,false);
        function choose(value){
          choice={name:'will',value};
          $('intent').onchange({target:choice});
          assert.equal($('followup').hidden,false);
          assert.equal($('why').textContent,why[value]);
        }
        choose('yes');$('reason').value='不再选这个答案';
        choose('unsure');assert.equal($('reason').value,'');
        choose('no');$('reason').value='  已经知道结论了。 ';
        choose('yes');assert.equal($('reason').value,'不再选这个答案');
        choose('no');$('next').onclick();
        assert.equal(playing,true);assert.equal(step,1);
        assert.equal(response.intent,'no');
        assert.equal(response.reason,'已经知道结论了。');
        vid.onended();assert.equal($('intent').hidden,true);
        $('reply').value='two';$('next').onclick();
        $('reply').value='three';$('next').onclick();
        assert.deepEqual(response.answers,['杯子一样，价格不同。','two','three']);
        assert.equal(response.reason,'已经知道结论了。');
        """
        review=setup+blindtest.COMMON+"const guide={};"+blindtest.REVIEW+"""
        const row={batch,slot:'01',answers:['a','b','c'],intent:'yes',marks:[true,true,true]};
        assert.ok(accept({...row,batch:'other'}));
        assert.ok(accept({...row,slot:'06'}));
        assert.ok(accept({...row,answers:['','a','b']}));
        assert.ok(accept({...row,reason:42}));
        assert.ok(accept({...row,reason:'a'.repeat(281)}));
        assert.equal(accept(row),'');assert.ok(accept(row));
        assert.equal(replies.size,1);
        assert.equal(summarize().allCorrect,0);
        assert.equal('reason' in replies.get('01'),false);
        assert.equal(accept({...row,slot:'02',intent:'no',reason:'  <b>已猜到</b>  '}),'');
        for(const slot of ['03','04','05'])assert.equal(accept({...row,slot}),'');
        assert.equal(summarize().status,'待完成');
        assert.deepEqual(summarize().intentAmongUnderstood,{yes:0,no:0,unsure:0});
        for(const r of replies.values())r.marks=[true,true,true];
        replies.get('01').marks[1]=false;
        assert.equal(summarize().status,'四项均达标');
        assert.deepEqual(summarize().intentAmongUnderstood,{yes:4,no:1,unsure:0});
        render();
        assert.ok($('interest').textContent.includes('1 人不愿继续'));
        assert.ok($('rows').children[1].children.some(e=>e.textContent==='<b>已猜到</b>'));
        assert.equal(summarize().rows[1].reason,'<b>已猜到</b>');
        replies.get('02').marks[1]=false;
        assert.equal(summarize().status,'仍有项目低于 4/5');
        replies.get('02').marks[0]=false;
        replies.get('03').intent='unsure';
        assert.deepEqual(summarize().intentAmongUnderstood,{yes:3,no:0,unsure:1});
        """
        for js in (form,intent,review):
            subprocess.run(["node","-"],input=js.encode("utf8"),check=True)


if __name__=="__main__":
    unittest.main()
