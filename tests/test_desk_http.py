"""Loopback-only integration tests for the Windows editor's local HTTP transport."""
from concurrent.futures import ThreadPoolExecutor
import http.client
import json
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import desk


class EditorHTTP(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()/"本机 工程"
        shutil.copytree(ROOT/"assets"/"launch",self.root)
        self.app=desk.Desk(self.root)
        self.path="/result/test"
        self.movie=self.root/"测试.mp4"
        self.movie.write_bytes(bytes(range(100)))
        self.app.results[self.path]=self.movie
        self.server=desk.serve(self.app)
        self.port=self.server.server_port
        thread=threading.Thread(target=self.server.serve_forever,kwargs={"poll_interval":.02},daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join,5)
        self.addCleanup(self.server.shutdown)
        _,_,html=self.request("GET","/")
        self.key=re.search(br'name="desk" content="([^"]+)"',html).group(1).decode()

    def request(self,method,path,headers=None,body=None):
        conn=http.client.HTTPConnection("127.0.0.1",self.port,timeout=6)
        try:
            conn.request(method,path,body=body,headers=headers or {})
            response=conn.getresponse()
            return response.status,response.headers,response.read()
        finally:conn.close()

    def api(self,**data):
        status,_,body=self.request("POST","/desk",{"X-Desk-Key":self.key},
                                   json.dumps(data,ensure_ascii=False).encode("utf8"))
        out=json.loads(body)
        self.assertEqual(status,200,out.get("error"))
        return out

    def test_media_ranges_and_guards(self):
        all_data=self.movie.read_bytes()
        for header,start,end in (("bytes=0-0",0,0),("bytes=64-",64,99),("bytes=-8",92,99),
                                 ("bytes=77-1000",77,99),("bytes=-777",0,99)):
            status,headers,body=self.request("GET",self.path,{"Range":header})
            self.assertEqual(status,206)
            self.assertEqual(headers["Content-Range"],f"bytes {start}-{end}/100")
            self.assertEqual(headers["Content-Length"],str(end-start+1))
            self.assertEqual(body,all_data[start:end+1])
        status,headers,body=self.request("HEAD",self.path)
        self.assertEqual((status,body,headers["Accept-Ranges"]),(200,b"","bytes"))
        self.assertEqual(self.request("GET",self.path)[2],all_data)
        for header in ("bytes=110-","bytes=32-21","bytes=-0","bytes=-","bytes=0-2,4-9"):
            status,headers,body=self.request("GET",self.path,{"Range":header})
            self.assertEqual((status,headers["Content-Range"],body),(416,"bytes */100",b""))
        self.assertEqual(self.request("GET",self.path,{"Origin":"http://other.invalid"})[0],403)
        self.assertEqual(self.request("HEAD",self.path,{"Host":"other.invalid"})[0],403)
        self.assertEqual(self.request("POST","/desk",body=b"{}")[0],403)
        self.assertEqual(self.request("GET","/result/unknown")[0],404)
        self.app.results[self.path]=ROOT/"SKILL.md"
        self.assertEqual(self.request("GET",self.path)[0],404)

    def test_paused_video_and_one_render_thread(self):
        with self.movie.open("wb") as stream:
            stream.truncate(12*1024*1024)
        with socket.socket() as paused:
            paused.settimeout(4)
            paused.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,2048)
            paused.connect(("127.0.0.1",self.port))
            paused.sendall(f"GET {self.path} HTTP/1.0\r\nHost: 127.0.0.1:{self.port}\r\n\r\n".encode())
            self.assertIn(b"200",paused.recv(1024))
            self.assertEqual(self.request("GET",self.path,{"Range":"bytes=0-6"})[2],bytes(7))
            ids=set()
            original=desk.frame
            def observed(*args,**kwargs):
                ids.add(threading.get_ident())
                return original(*args,**kwargs)
            with patch("desk.frame",side_effect=observed),ThreadPoolExecutor(max_workers=3) as pool:
                calls=[pool.submit(self.api,op="thumb",layout=k) for k in ("curve","matrix","balance")]
                for f in calls:self.assertTrue(f.result()["src"].startswith("data:image/jpeg"))
            self.assertEqual(len(ids),1)
            self.assertEqual(self.api(op="status")["state"],"idle")

    def test_large_edit_and_limit(self):
        data=self.api(op="open")
        raw=data["raw"]
        raw["description"]="a"*(desk.MAX_SPEC-12*1024)
        saved=self.api(op="save",raw=raw,rev=data["rev"])
        self.assertEqual(saved["rev"],self.app.revision())
        raw["description"]="a"*desk.MAX_SPEC
        with self.assertRaisesRegex(ValueError,"8 MiB"):
            self.app.handle(dict(op="save",raw=raw,rev=saved["rev"]))
        self.assertEqual(saved["rev"],self.app.revision())

    def test_job_uses_explicit_utf8_and_closed_stdin(self):
        with patch("desk.subprocess.Popen",wraps=subprocess.Popen) as popen:
            self.app.job(dict(action="takes",line="1.1",op="select",value=77))
            end=time.monotonic()+15
            while self.app.busy and time.monotonic()<end:time.sleep(.03)
            self.assertFalse(self.app.busy)
            self.assertEqual(self.app.status["state"],"error")
            self.assertIn("试录编号",self.app.status["text"])
            self.assertEqual(popen.call_args.args[0][1:5],["-B","-X","utf8","-u"])
            self.assertEqual(popen.call_args.kwargs["stdin"],subprocess.DEVNULL)
            self.assertEqual(popen.call_args.kwargs["creationflags"],getattr(subprocess,"CREATE_NO_WINDOW",0))

if __name__=="__main__":unittest.main()
