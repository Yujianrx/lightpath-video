"""Local production desk. Loopback only, one explicit project per process."""
import base64
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import math
from pathlib import Path
import os
import re
import secrets
import subprocess
import sys
import threading
import webbrowser
from urllib.parse import urlsplit
import skia
import casebook
import ink
import layouts
import projects
from projects import MAX_SPEC
import studio
import voice
import identity
import takes

HERE=Path(__file__).resolve().parent
JOBS={"pilot","review","preview","render","covers","deliver","blindtest","package"}
def estimate(spec):
    n=0
    panels=[];chapters=[]
    for scene in spec["scenes"]:
        start=n
        if not chapters or chapters[-1]["name"]!=scene["chapter"]:
            chapters.append(dict(name=scene["chapter"],start=n))
        n+=round(30*scene.get("lead",.25))
        lines=[]
        for line in scene["lines"]:
            row=voice.line_info(line)
            text=row.get("read",row["text"])
            size=max(16,round(6*len(text)/row.get("speed",spec.get("speed",1.04))))
            if row.get("selected_take"):size=math.ceil(row["selected_take"]["samples"]/voice.STRIDE)
            sync=row.get("sync",row.get("emphasis"))
            cue=dict(start=n,end=n+size,text=row["text"],speaker=row.get("speaker"))
            if sync is not None:
                offset=round(30*sync) if not isinstance(sync,str) else round(size*max(0,text.find(sync))/max(1,len(text)))
                cue["hit"]=n+min(size-1,offset)
            lines.append(cue)
            n+=size+round(30*row.get("pause",.15))
        n+=round(scene.get("tail",.38)*30)
        panels.append(dict(chapter=scene["chapter"],view=scene["view"],start=start,end=n,lines=lines))
    return dict(panels=panels,chapters=chapters,frames=n,fps=30)

def frame(spec,track,views,i,position,short=450):
    w,h=studio.dimensions(spec,short)
    buf,canvas=ink.sheet(w,h)
    back=studio.background(w,h,spec)
    part=track["panels"][i]
    n=part["start"]+round(ink.sat(position)*(part["end"]-1-part["start"]))
    studio.render_frame(canvas,w,h,back,spec,track,i,n,views)
    data=canvas.makeImageSnapshot().encodeToData(skia.kJPEG,91)
    return "data:image/jpeg;base64,"+base64.b64encode(bytes(data)).decode()

def reference_track(record):
    """Only expose the cues of the rendered cut, never paths, assets or raw delivery data."""
    frames=record["frames"]
    if record.get("fps")!=30 or type(frames)!=int or not 0<frames<=30*86400:
        raise ValueError("无效的原片时长")
    def span(row,start,end):
        a,b=row["start"],row["end"]
        if type(a)!=int or type(b)!=int or not start<=a<b<=end:
            raise ValueError("原片时间码超出范围")
        return a,b
    panels=[]
    previous=0
    for panel in record["panels"]:
        start,end=span(panel,previous,frames)
        lines=[]
        for cue in panel["lines"]:
            a,b=span(cue,start,end)
            if not isinstance(cue["text"],str):raise ValueError("无效的字幕")
            line=dict(text=cue["text"],start=a,end=b)
            if isinstance(cue.get("id"),str):line["id"]=cue["id"]
            if type(cue.get("hit"))==int and a<=cue["hit"]<b:line["hit"]=cue["hit"]
            lines.append(line)
        chapter=panel.get("chapter","")
        view=panel.get("view","")
        if not isinstance(chapter,str) or not isinstance(view,str):raise ValueError("无效的镜头")
        panels.append(dict(chapter=chapter,view=view,start=start,end=end,lines=lines))
        previous=end
    if not panels:raise ValueError("原片缺少分镜")
    return dict(fps=30,frames=frames,panels=panels)

def movie_id(info):
    return info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns

class Desk:
    def __init__(self,directory,art=False):
        self.root=directory.resolve()
        self.art=art
        self.busy=False
        self.status={"state":"idle"}
        self.thumbs={}
        self.results={}
        self.prepared=None
        self.movie=self.original=None
        self.movie_url="/original/"+secrets.token_urlsafe(28)
        self.movie_pin=None
        self.custom=not art and bool(projects.import_notice(self.root))

    def reference(self):
        for root in (self.root,self.original):
            if root is None:continue
            for directory in ("reference","render"):
                folder=root/directory
                try:
                    if not projects._plain(folder) or folder.resolve().parent!=root.resolve():continue
                    return reference_track(projects._json_file(folder/"timing.json"))
                except (OSError,TypeError,KeyError,ValueError,AttributeError,RecursionError):
                    continue
        return None

    def movie_file(self,pin=False):
        # The native host supplies one matched file. Requests never supply a path.
        path=self.movie
        try:
            if not path or path.suffix.lower()!=".mp4" or not projects._plain(path) or not path.is_file():return
            ident=path.resolve(),movie_id(path.stat())
            if pin and self.movie_pin is None:self.movie_pin=ident
            if self.movie_pin==ident:return ident[0]
        except (OSError,ValueError):pass

    def compile(self,raw):
        if not self.custom:return studio.compile_spec(raw,self.root,self.art)[:2]
        # Imported art is an opaque view name. Never load or invoke its Python.
        resolved=casebook.resolve(raw)
        spec=studio.direction.choose(identity.resolve(resolved,self.root),raw.get("hook",1))
        names={s["view"] for s in spec["scenes"] if isinstance(s.get("view"),str) and s["view"].strip()}
        # Preserve original anchors in episode.json for Codex. A draft's new words
        # may no longer match them, so ignore stale anchors for estimation only.
        for scene in spec["scenes"]:
            for line in scene.get("lines",[]):
                if not isinstance(line,dict):continue
                body=voice.quality.normalize(voice._body(line.get("read",line.get("text",""))))
                if isinstance(line.get("sync"),str) and voice.quality.normalize(line["sync"]) not in body:
                    del line["sync"]
                if isinstance(line.get("beats"),dict) and any(
                        isinstance(beat,dict) and isinstance(beat.get("word"),str)
                        and voice.quality.normalize(beat["word"]) not in body for beat in line["beats"].values()):
                    del line["beats"]
        studio.check(spec,names)
        return spec,None

    def source(self):
        return studio.load(self.root/"episode.json")

    def revision(self):
        return casebook.digest(self.source())

    def inspect(self,r):
        source=r["raw"]
        key=casebook.digest(source)
        if not self.prepared or self.prepared[0]!=key:
            spec,views=self.compile(source)
            report=casebook.diff(self.source(),source)
            timeline=estimate(spec)
            self.prepared=key,spec,views,report,timeline
        _,spec,views,report,timeline=self.prepared
        i=r.get("scene",0)
        stage={**spec,"_silent_stage":True,"burn":False} if r.get("clean") else spec
        image=None if self.custom else frame(stage,timeline,views,i,r.get("at",.75))
        cfg=spec.get("_identity",{})
        music=cfg.get("music") or {}
        return dict(frame=image,report=report,data=spec.get("data",{}),time=timeline,
                    series=spec.get("series",""),music=music.get("style","file" if music else ""),
                    title=spec["title"],cover=spec.get("cover"),theme=spec.get("theme","classic"),
                    follow=studio.branding.follow_text(spec),claims=spec.get("_claims",[]))

    def job(self,r):
        if self.custom:raise ValueError("自绘工程请保存后交给 Codex 重绘。")
        action=r["action"]
        if action in {"pilot","render","deliver","preview","review","blindtest"}:
            import shutil
            if not all(shutil.which(cmd) for cmd in ("ffmpeg","ffprobe")):
                raise ValueError("请先安装带 ffprobe 的 FFmpeg 并加入 PATH，然后重启导演台。现在仍可编辑、保存和预览分镜。")
        if action not in JOBS|{"takes"}:raise ValueError("未知操作")
        # Windows embedded ._pth interpreters ignore PYTHONIOENCODING.
        cmd=[sys.executable,"-B","-X","utf8","-u",str(HERE/"studio.py"),action,str(self.root)]
        if self.art:cmd+=["--art"]
        if action=="preview":cmd+=["--rough","--seconds","30"]
        if action=="takes":
            cmd+=["--line",str(r["line"])]
            op=r["op"]
            if op in ("lock","unlock","restore","capture","audition"):cmd.append("--"+op)
            elif op in ("select","generate","trim-tail"):
                n=r["value"]
                if op=="generate" and not 1<=int(n)<=6:raise ValueError("一次试录 1 到 6 版")
                cmd+=["--"+op,str(n)]
            else:raise ValueError("不支持的选录操作")
        elif action=="blindtest":cmd+=["--hook",str(self.source().get("hook",1))]
        self.results.clear()
        self.busy=True
        self.status={"state":"busy","action":action,"text":"准备中"}
        def worker():
            try:
                lines=deque(maxlen=7)
                with subprocess.Popen(cmd,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),
                        stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                        encoding="utf-8",errors="replace",env={**os.environ,"PYTHONIOENCODING":"utf-8"}) as p:
                    for line in p.stdout:
                        if line.strip():lines.append(line.strip()[-2048:])
                        self.status["text"]="\n".join(lines)
                    code=p.wait()
                if code:
                    if not lines:self.status["text"]=f"制作进程意外退出，返回码 {code}。"
                    self.status["state"]="error"
                else:
                    self.index_results(action)
                    self.status["state"]="ok"
            except Exception as e:
                self.status.update(state="error",text=str(e))
            finally:
                self.prepared=None
                self.busy=False
        threading.Thread(target=worker,daemon=True).start()
        return self.status

    def index_results(self,action):
        raw=self.source()
        path=self.root
        engine=raw.get("voice_engine","voxcpm2")
        if engine!="voxcpm2":path=path/engine
        if raw.get("aspect")=="9:16":path=path/"portrait"
        out=path/"render"
        if action in ("review","covers") and (out/"edition.json").exists():out=out/"inspection"
        if action=="pilot":out=path/"pilot"
        if action=="blindtest":out=path/"blindtest"/f"hook-{raw.get('hook',1)}"
        if action=="preview":out=path/"rough"
        items={"pilot":["pilot.mp4","opening-1.mp4","opening-2.mp4"],"preview":["preview.mp4"],
               "review":["voice.wav","captions.srt","review.json"],
               "blindtest":["答题.html","汇总.html"],"package":["project.lightpath","project.zip"],
               "deliver":["episode.mp4","project.lightpath","project.zip","captions.srt","description.md"],
               "render":["episode.mp4","captions.srt","description.md"]}.get(action,[])
        if action in ("covers","render","deliver"):items+=["covers/landscape.png","covers/portrait.png"]
        links=[]
        for name in items:
            file=(out/name).resolve()
            if file.is_file() and file.is_relative_to(self.root):
                url="/result/"+secrets.token_urlsafe(20)
                self.results[url]=file
                links.append(dict(name=file.name,url=url))
        self.status["links"]=links
        if links:self.status["text"]=str(out)

    def handle(self,r):
        op=r["op"]
        if op=="open":
            raw=self.source()
            movie=self.movie_url if self.movie_file(pin=True) else None
            return dict(raw=raw,rev=casebook.digest(raw),catalog=layouts.CATALOG,art=self.art,
                        custom=self.custom,movie=movie,reference=self.reference() if movie or self.custom else None)
        if op=="inspect":return self.inspect(r)
        if op=="thumb":
            k=r["layout"]
            if k not in self.thumbs:
                v=layouts.CATALOG[k]
                spec=dict(title=k,scenes=[dict(v,chapter=v["group"],lines=["案例预演。"] )],_silent_stage=True)
                views,_=studio.views_for(spec,self.root)
                self.thumbs[k]=frame(spec,estimate(spec),views,0,.86,180)
            return {"src":self.thumbs[k]}
        if op=="status":return dict(self.status)
        if op=="recordings":
            data=takes._load(self.root)
            return {"rows":data}
        if op=="audio":
            row=takes._load(self.root)[r["line"]]
            take=next(v for v in row["versions"] if v["number"]==r["number"])
            fp=takes._verified(self.root,take)
            return {"src":"data:audio/wav;base64,"+base64.b64encode(fp.read_bytes()).decode()}
        if self.busy:raise ValueError("制作期间不能保存或再次导出")
        old=self.source()
        if r.get("rev")!=casebook.digest(old):raise ValueError("分镜已被其他窗口修改，请重新加载")
        if op=="save":
            # Match casebook.save's UTF-8 formatting, including Windows line endings.
            saved=json.dumps(r["raw"],indent=2,ensure_ascii=False,allow_nan=False)+"\n"
            if len(saved.replace("\n",os.linesep).encode("utf8"))>MAX_SPEC:
                raise ValueError("分镜保存后将超过 8 MiB，请缩小数据再保存。")
            spec,views=self.compile(r["raw"])
            studio.commit(self.root,old,r["raw"])
            self.prepared=None
            return dict(rev=self.revision(),title=spec['title'])
        if op=="run":return self.job(r["job"])
        raise ValueError("未知操作")

def _byte_range(header,size):
    """Return half-open bounds for a single HTTP byte range."""
    if header is None:return 0,size
    match=re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})",header.strip(),re.IGNORECASE)
    if not match:raise ValueError("Invalid range")
    first,last=match.groups()
    if first:
        start=int(first)
        stop=min(int(last)+1,size) if last else size
    else:
        start=max(0,size-int(last or 0))
        stop=size
    if start>=stop:raise ValueError("Unsatisfiable range")
    return start,stop


def serve(desk,port=0):
    secret=secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        timeout=30
        def handle(self):
            # Scrubbing or refreshing may cancel an in-flight thumbnail fetch.
            try:super().handle()
            except (ConnectionError,TimeoutError):pass
        def log_message(self,*args):pass
        def send(self,status,mime,body):
            self.send_response(status)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; media-src data: 'self'; object-src 'none'; frame-ancestors 'none'")
            self.end_headers()
            try:self.wfile.write(body)
            except ConnectionError:pass
        def allowed(self):
            local="127.0.0.1:"+str(self.server.server_port)
            return self.headers.get("Host")==local and self.headers.get("Origin","http://"+local)=="http://"+local
        def media(self,file,original=False):
            file=file.resolve()
            if not original and not file.is_relative_to(desk.root):return self.send_error(404)
            if not file.is_file():return self.send_error(404)
            try:stream=file.open("rb")
            except OSError:return self.send_error(404)
            with stream:
                info=os.fstat(stream.fileno())
                if original and (file,movie_id(info))!=desk.movie_pin:return self.send_error(404)
                size=info.st_size
                header=self.headers.get("Range")
                try:start,stop=_byte_range(header,size)
                except ValueError:
                    self.send_response(416)
                    self.send_header("Content-Range",f"bytes */{size}")
                    self.send_header("Content-Length","0")
                    self.end_headers()
                    return
                kind={".mp4":"video/mp4",".wav":"audio/wav",".png":"image/png"}.get(file.suffix.lower(),"application/octet-stream")
                self.send_response(206 if header is not None else 200)
                self.send_header("Accept-Ranges","bytes")
                if header is not None:self.send_header("Content-Range",f"bytes {start}-{stop-1}/{size}")
                self.send_header("Content-Type",kind)
                self.send_header("Content-Length",str(stop-start))
                self.send_header("Cache-Control","no-store")
                self.send_header("Cross-Origin-Resource-Policy","same-origin")
                self.send_header("X-Content-Type-Options","nosniff")
                self.end_headers()
                if self.command=="HEAD":return
                stream.seek(start)
                left=stop-start
                while left:
                    part=stream.read(min(left,128*1024))
                    if not part:break
                    self.wfile.write(part)
                    left-=len(part)
        def do_HEAD(self):
            if not self.allowed():return self.send_error(403)
            path=urlsplit(self.path).path
            original=path==desk.movie_url
            file=desk.movie_file() if original else desk.results.get(path)
            if file is None:return self.send_error(404)
            return self.media(file,original)
        def do_GET(self):
            if not self.allowed():return self.send_error(403)
            files={"/":("desk.html","text/html; charset=utf-8"),"/desk.js":("desk.js","text/javascript; charset=utf-8")}
            path=urlsplit(self.path).path
            if path=="/favicon.ico":return self.send(204,"image/x-icon",b"")
            if path==desk.movie_url or path in desk.results:return self.do_HEAD()
            if path not in files:return self.send_error(404)
            file,mime=files[path]
            return self.send(200,mime,(HERE/file).read_bytes().replace(b"__KEY__",secret.encode()))
        def do_POST(self):
            if not self.allowed() or self.path!="/desk" or self.headers.get("X-Desk-Key")!=secret:return self.send_error(403)
            try:
                size=int(self.headers["Content-Length"])
                # The JSON envelope includes op, revision, cursor and scene metadata.
                if not 0<size<=MAX_SPEC+65536:raise ValueError("分镜请求过大，工程上限为 8 MiB")
                data=json.loads(self.rfile.read(size))
                result=self.server.editor.submit(desk.handle,data).result()
                body=json.dumps(result,ensure_ascii=False,allow_nan=False).encode()
                self.send(200,"application/json",body)
            except ConnectionError:return
            except Exception as err:
                self.send(400,"application/json",json.dumps(dict(error=str(err) or type(err).__name__)).encode())
    class FastServer(ThreadingHTTPServer):
        # Independent socket I/O, but all editing and rendering stays on one GL thread.
        request_queue_size=32
        def __init__(self,*args):
            super().__init__(*args)
            self.editor=ThreadPoolExecutor(max_workers=1,thread_name_prefix="desk")
        def server_close(self):
            super().server_close()
            if hasattr(self,"editor"):self.editor.shutdown(wait=True,cancel_futures=True)
    return FastServer(("127.0.0.1",port),Handler)

def run(directory,port,browse,art):
    desk=Desk(directory,art)
    desk.source()
    with serve(desk,port) as server:
        url="http://127.0.0.1:"+str(server.server_port)+"/"
        print(url,flush=True)
        if browse:webbrowser.open(url)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
