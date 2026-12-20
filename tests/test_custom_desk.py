"""Desktop drafts use the matched original as reference. No custom code runs."""
import http.client
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import casebook
import desk
import projects


class CustomDesk(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve()
        self.root=base/"导入"
        self.original=base/"原始工程"
        self.movie=base/"原片.MP4"
        self.movie.write_bytes(bytes(range(64)))
        (self.original/"render").mkdir(parents=True)
        (self.root/"reference").mkdir(parents=True)
        casebook.save(self.root/projects.MARKER,dict(custom_art=True))
        self.record=dict(fps=30,frames=100,panels=[
            dict(view="handmade",chapter="钩子",start=0,end=100,lines=[
                dict(id="hook",start=1,end=87,text="只说一句话？",hit=18,
                     audio="private.wav",take_hash="private",delivery=[dict(read="private")])])])
        casebook.save(self.root/"reference/timing.json",self.record)
        casebook.save(self.root/"episode.json",dict(
            title="一杯咖啡",data=dict(extra=20),derive=dict(gap="200-extra*8"),
            claims=[dict(when="gap>0",message="原差额需重算")],
            rules=[dict(when="extra>0",message="请输入正数")],
            scenes=[dict(view="handmade",chapter="钩子",lines=[
                dict(id="hook",text="只说一句话？",sync="一句话",
                     beats=dict(talk=dict(word="一句话",action="拍板")))])]))
        self.app=desk.Desk(self.root)
        self.app.original=self.original
        self.app.movie=self.movie

    def test_edit_opaque_art_and_reopen(self):
        opened=self.app.handle(dict(op="open"))
        self.assertTrue(opened["custom"])
        self.assertEqual(opened["reference"]["frames"],100)
        self.assertNotIn("private",json.dumps(opened))
        self.assertNotIn(str(self.original),str(opened))
        raw=opened["raw"]
        raw["data"]["extra"]=21
        raw["scenes"][0]["lines"][0]["text"]="开口就能出片吗？"
        raw["follow"]="关注我，看新片"
        with patch("studio.views_for",side_effect=AssertionError("unexpected view import")):
            result=self.app.handle(dict(op="inspect",raw=raw))
            self.assertIsNone(result["frame"])
            self.assertEqual(result["data"]["gap"],32)
            self.assertEqual(result["follow"],raw["follow"])
            self.assertEqual(result["time"]["panels"][0]["lines"][0]["text"],"开口就能出片吗？")
            saved=self.app.handle(dict(op="save",rev=opened["rev"],raw=raw))
            self.assertNotEqual(saved["rev"],opened["rev"])
            with self.assertRaisesRegex(ValueError,"其他窗口"):
                self.app.handle(dict(op="save",rev=opened["rev"],raw=raw))
        reopened=desk.Desk(self.root).handle(dict(op="open"))
        self.assertEqual(reopened["raw"],raw)
        self.assertIn("beats",reopened["raw"]["scenes"][0]["lines"][0])
        self.assertEqual(reopened["reference"]["panels"][0]["lines"][0]["text"],"只说一句话？")
        self.assertEqual(self.movie.read_bytes(),bytes(range(64)))

    def test_draft_validation_and_local_render_guard(self):
        (self.root/projects.MARKER).unlink()
        (self.root/"art.py").write_text("raise RuntimeError('must not run')",encoding="utf8")
        app=desk.Desk(self.root,art=False)
        opened=app.handle(dict(op="open"))
        self.assertTrue(opened["custom"])
        raw,rev=opened["raw"],opened["rev"]
        self.assertIsNone(opened["movie"])
        with self.assertRaisesRegex(ValueError,"Codex"):
            app.handle(dict(op="run",rev=rev,job={"action":"render"}))
        raw["data"]["extra"]=25
        self.assertIn("原差额需重算",app.handle(dict(op="inspect",raw=raw))["claims"])
        raw["data"]["extra"]=-1
        with self.assertRaisesRegex(ValueError,"请输入正数"):
            app.handle(dict(op="save",rev=rev,raw=raw))
        raw["data"]["extra"]=22
        raw["follow"]="x"*21
        with self.assertRaisesRegex(ValueError,"follow"):
            app.handle(dict(op="save",rev=rev,raw=raw))
        self.assertEqual(app.revision(),rev)

    def test_bad_reference_uses_checked_fallback(self):
        ref=self.root/"reference/timing.json"
        casebook.save(ref,dict(self.record,frames=10))
        self.assertIsNone(self.app.handle(dict(op="open"))["reference"])
        casebook.save(self.original/"render/timing.json",self.record)
        self.assertEqual(self.app.handle(dict(op="open"))["reference"]["frames"],100)
        self.app.movie=ref
        self.assertIsNone(self.app.handle(dict(op="open"))["movie"])

    def test_only_one_pinned_movie_and_ranges(self):
        url=self.app.handle(dict(op="open"))["movie"]
        self.assertTrue(url.startswith("/original/"))
        with desk.serve(self.app) as server:
            thread=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":.02},daemon=True)
            thread.start()
            def request(path,method="GET",**headers):
                conn=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=4)
                try:
                    conn.request(method,path,headers=headers)
                    response=conn.getresponse()
                    return response.status,response.headers,response.read()
                finally:conn.close()
            try:
                self.assertEqual(request(url,"HEAD")[0],200)
                code,headers,body=request(url,Range="bytes=5-17")
                self.assertEqual((code,headers["Content-Type"],body),(206,"video/mp4",bytes(range(5,18))))
                self.assertEqual(request(url,Origin="https://example.invalid")[0],403)
                self.assertEqual(request("/original/episode.mp4")[0],404)
                self.assertEqual(request(url+"/../episode.json")[0],404)
                self.movie.write_bytes(b"other")
                self.assertEqual(request(url)[0],404)
                self.assertIsNone(self.app.handle(dict(op="open"))["movie"])
            finally:
                server.shutdown()
                thread.join(4)


if __name__=="__main__":
    unittest.main()
