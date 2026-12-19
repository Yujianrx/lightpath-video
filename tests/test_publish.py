"""Only a local test directory and a loopback HTTP server are used."""
import argparse
import contextlib
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import publish


class Receiver(BaseHTTPRequestHandler):
    def do_POST(self):
        data=self.rfile.read(int(self.headers["Content-Length"]))
        mime=BytesParser(policy=policy.default).parsebytes(
            b"Content-Type: "+self.headers["Content-Type"].encode()+b"\r\n\r\n"+data)
        fields={x.get_param("name",header="content-disposition"):x.get_payload(decode=True)
                for x in mime.iter_parts()}
        self.server.received.append((dict(self.headers),fields))
        self.send_response(self.server.codes.pop(0))
        self.send_header("Location","/another")
        self.end_headers()
        self.wfile.write(b"response-body-should-stay-private")

    def log_message(self,*_):
        pass


class Publish(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.out=self.root/"render"
        (self.out/"covers").mkdir(parents=True)
        self.video=self.out/"episode.mp4"
        for f,(name,_) in publish.FILES.items():
            (self.out/name).write_bytes(("mock-"+f).encode()*20)
        (self.out/"private.zip").write_bytes(b"PK\x03\x04")
        (self.root/"episode.json").write_text("{}",encoding="utf8")
        self.dest=self.root/"delivery"
        self.ap=argparse.ArgumentParser()
        publish.add_arguments(self.ap)
        self.log=io.StringIO()

    def local_server(self,*codes):
        server=HTTPServer(("127.0.0.1",0),Receiver)
        server.received=[]
        server.codes=list(codes)
        thread=threading.Thread(target=server.serve_forever,kwargs=dict(poll_interval=.02),daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.url=f"http://127.0.0.1:{server.server_port}/secret-path?key=secret-query"
        env=patch.dict("os.environ",LP_RECEIVER=self.url,LP_TOKEN="test-secret-token")
        env.start()
        self.addCleanup(env.stop)
        return server.received

    def cmd(self,*args):
        with contextlib.redirect_stdout(self.log):
            return publish.run(self.ap.parse_args(list(map(str,args))),self.root)

    def test_local_confirmation_cancel_idempotence_and_lock(self):
        draft=self.cmd("--target-dir",self.dest)
        key=draft["id"]
        self.cmd("--run-due")
        self.assertFalse(self.dest.exists())
        self.assertEqual(self.cmd("--status",key)["state"],"pending")
        self.assertEqual(self.cmd("--cancel",key)["state"],"cancelled")
        with self.assertRaises(ValueError):self.cmd("--confirm",key)
        self.cmd("--target-dir",self.dest)
        with publish._lock(self.root/".publish",key):
            with self.assertRaises(ValueError):self.cmd("--confirm",key)
        self.assertEqual(self.cmd("--confirm",key)["state"],"delivered")
        self.assertEqual({x.name for x in (self.dest/key).iterdir()},
                         {"episode.mp4","captions.srt","landscape.png","portrait.png"})
        self.assertEqual(self.cmd("--target-dir",self.dest)["state"],"delivered")
        self.assertEqual(len(self.cmd()),1)
        with self.assertRaises(ValueError):self.cmd("--retry",key)
        with self.assertRaises(ValueError):self.cmd("--cancel",key)

    def test_schedule_and_material_change(self):
        now=time.time()
        later=datetime.fromtimestamp(now+60,timezone.utc).isoformat()
        job=self.cmd("--target-dir",self.dest,"--at",later,"--include","video,portrait")
        self.assertEqual(self.cmd("--confirm",job["id"])["state"],"queued")
        self.cmd("--run-due")
        self.assertFalse(self.dest.exists())
        original=self.video.read_bytes()
        self.video.write_bytes(b"x"*len(original))
        with patch("publish.time.time",return_value=now+65):self.cmd("--run-due")
        self.assertEqual(self.cmd("--status",job["id"])["state"],"failed")
        self.assertFalse(self.dest.exists())
        self.video.write_bytes(original)
        self.assertEqual(self.cmd("--retry",job["id"])["state"],"delivered")
        self.assertEqual({p.name for p in (self.dest/job["id"]).iterdir()},{"episode.mp4","portrait.png"})
        with self.assertRaises(ValueError):self.cmd("--target-dir",self.dest,"--at","2027-01-02T09:00:00")
        with self.assertRaises(ValueError):self.cmd("--target-dir",self.dest,"--include","video,private.zip")
        self.video.write_bytes(b"PK\x03\x04hidden")
        with self.assertRaises(ValueError):self.cmd("--target-dir",self.dest)

    def test_http_multipart_retry_and_no_secret_leaks(self):
        requests=self.local_server(503,202)
        job=self.cmd("--endpoint-env","LP_RECEIVER","--token-env","LP_TOKEN",
                     "--include","video,captions,landscape,portrait,description")
        self.assertFalse(requests)
        key=job["id"]
        queued=self.cmd("--confirm",key)
        self.assertEqual(queued["state"],"queued")
        self.cmd("--run-due")
        self.assertEqual(len(requests),1)
        with patch("publish.time.time",return_value=queued["due"]+1):self.cmd("--run-due")
        self.cmd("--run-due")
        self.assertEqual(len(requests),2)
        self.assertEqual(self.cmd("--status",key)["state"],"accepted")
        for headers,fields in requests:
            self.assertEqual(headers["Idempotency-Key"],key)
            self.assertEqual(headers["Authorization"],"Bearer test-secret-token")
            self.assertEqual(set(fields),{"manifest",*publish.FILES})
            manifest=json.loads(fields["manifest"])
            self.assertEqual(manifest["idempotency_key"],key)
            self.assertEqual(manifest["files"],job["files"])
            for f,(name,_) in publish.FILES.items():
                self.assertEqual(fields[f],(self.out/name).read_bytes())
        saved=(self.root/".publish"/(key+".json")).read_text(encoding="utf8")
        for value in ("test-secret-token","secret-path","secret-query","response-body-should-stay-private"):
            self.assertNotIn(value,self.log.getvalue()+saved)

    def test_verified_edition_and_opt_in_description(self):
        received=self.local_server(202)
        path=self.out/"edition.json"
        hashes={name:publish._digest(self.out/name) for name,mime in publish.FILES.values()}
        hashes["description.md"]="private and unapproved"
        path.write_text(json.dumps({"files":hashes}),encoding="utf8")
        with self.assertRaisesRegex(ValueError,"deliver"):
            self.cmd("--endpoint-env","LP_RECEIVER","--include","video,description")
        job=self.cmd("--endpoint-env","LP_RECEIVER")
        self.assertTrue(job["sealed"])
        self.assertEqual(self.cmd("--confirm",job["id"])["state"],"accepted")
        self.assertEqual(set(received[0][1]),{"manifest","video","captions","landscape","portrait"})
        hashes["landscape.png"]=hashes.pop("covers/landscape.png")
        path.write_text(json.dumps({"files":hashes}),encoding="utf8")
        with self.assertRaisesRegex(ValueError,"deliver"):
            self.cmd("--target-dir",self.dest)
        pending=self.cmd("--target-dir",self.dest,"--include","video")
        path.unlink()
        failed=self.cmd("--confirm",pending["id"])
        self.assertEqual(failed["state"],"failed")
        self.assertIn("deliver",failed["detail"])
        self.assertFalse(self.dest.exists())

    def test_stale_or_malformed_edition(self):
        path=self.out/"edition.json"
        for content in ("{","[]","{}",'{"files": []}','{"files":{"episode.mp4":"stale"}}'):
            path.write_text(content,encoding="utf8")
            with self.assertRaisesRegex(ValueError,"deliver"):
                self.cmd("--target-dir",self.dest,"--include","video")
        path.write_text(json.dumps({"files":{"episode.mp4":publish._digest(self.video)}}),encoding="utf8")
        job=self.cmd("--target-dir",self.dest,"--include","video")
        self.video.write_bytes(b"replacement")
        failed=self.cmd("--confirm",job["id"])
        self.assertEqual(failed["state"],"failed")
        self.assertIn("deliver",failed["detail"])
        self.assertFalse(self.dest.exists())

    def test_bad_target_change_and_no_redirect(self):
        requests=self.local_server(307,401)
        with patch.dict("os.environ",LP_RECEIVER="http://example.invalid/"):
            with self.assertRaises(ValueError):self.cmd("--endpoint-env","LP_RECEIVER")
        job=self.cmd("--endpoint-env","LP_RECEIVER","--include","video")
        with patch.dict("os.environ",LP_RECEIVER=self.url+"changed"):
            self.assertEqual(self.cmd("--confirm",job["id"])["state"],"failed")
        self.assertFalse(requests)
        self.assertEqual(self.cmd("--retry",job["id"])["state"],"failed")
        self.assertEqual(len(requests),1)
        self.assertEqual(self.cmd("--retry",job["id"])["state"],"failed")
        self.cmd("--run-due")
        self.assertEqual(len(requests),2)
        self.assertEqual(set(requests[0][1]),{"manifest","video"})

if __name__=="__main__":
    unittest.main()
