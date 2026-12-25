"""Explicit local queue for approved delivery to a folder or multipart receiver."""
import contextlib
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
from urllib.parse import urlsplit
from uuid import uuid4


FILES={
    "video":("episode.mp4","video/mp4"),
    "captions":("captions.srt","application/x-subrip"),
    "landscape":("covers/landscape.png","image/png"),
    "portrait":("covers/portrait.png","image/png"),
    "description":("description.md","text/markdown"),
}
SCHEMA="lightpath.publish.v1"
DEFAULT_FIELDS=("video","captions","landscape","portrait")


class EditionError(ValueError):
    def __init__(self):
        super().__init__("素材与 edition.json 不一致，请先执行 deliver，再重新登记。")


def add_arguments(ap):
    g=ap.add_argument_group("publish 发布与队列")
    g.add_argument("--publish-dir",type=Path,help="素材目录，默认 render")
    g.add_argument("--include",help="逗号分隔，简介仅在显式指定 description 时发送。可选 "+",".join(FILES))
    g.add_argument("--at",help="预约时间，ISO 8601 格式，须含时区")
    g.add_argument("--retries",type=int,help="临时错误自动重试次数，默认 2")
    g.add_argument("--token-env",help="保存 Bearer 令牌的环境变量名")
    action=g.add_mutually_exclusive_group()
    action.add_argument("--target-dir",type=Path,help="登记本地交付目录")
    action.add_argument("--endpoint-env",help="登记接收地址的环境变量名")
    action.add_argument("--confirm",metavar="JOB",help="批准任务，已到期则立即执行")
    action.add_argument("--status",nargs="?",const="all",metavar="JOB",help="查看任务")
    action.add_argument("--cancel",metavar="JOB",help="取消尚未执行的任务")
    action.add_argument("--retry",metavar="JOB",help="重试失败或中断的任务")
    action.add_argument("--run-due",action="store_true",help="执行所有已批准且到期的任务")
    action.add_argument("--watch",nargs="?",const=30,type=int,metavar="SECONDS",help="前台轮询已批准任务")


def _stamp(t):
    return datetime.fromtimestamp(t,timezone.utc).isoformat(timespec="seconds")


def _when(s):
    if s is None:return time.time()
    dt=datetime.fromisoformat(s)
    if dt.utcoffset() is None:raise ValueError("预约时间需要时区，例如 2027-01-02T09:00:00+08:00")
    return dt.timestamp()


def _secret(name):
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",name):
        raise ValueError("请提供环境变量名，勿直接输入地址或密钥")
    value=os.environ.get(name)
    if not value or not value.isascii() or any(ord(c)<33 or ord(c)>126 for c in value):
        raise ValueError("发布环境变量缺失或格式无效")
    return value


def _url(name):
    raw=_secret(name)
    try:
        url=urlsplit(raw)
        host=url.hostname
        port=url.port
        if not host or url.username is not None or url.fragment or "\\" in raw or port==0:
            raise ValueError()
        if url.scheme!="https" and not (url.scheme=="http" and host in {"localhost","127.0.0.1","::1"}):
            raise ValueError()
    except ValueError:
        raise ValueError("接收地址须为 HTTPS，HTTP 仅允许本机回环地址。请勿在地址中填写用户名和密码") from None
    return url,hashlib.sha256(raw.encode()).hexdigest()


def _target(a):
    if a.target_dir is not None:
        if a.token_env is not None:raise ValueError("本地目录无需令牌")
        dest=a.target_dir.resolve()
        if dest.exists() and not dest.is_dir():raise ValueError("目标目录无效")
        return dict(kind="local",path=str(dest))
    url,digest=_url(a.endpoint_env)
    if a.token_env is not None:_secret(a.token_env)
    return dict(kind="http",endpoint_env=a.endpoint_env,token_env=a.token_env,
                origin=url.scheme+"://"+url.netloc,fingerprint=digest)


def _file(root,field):
    if field not in FILES:raise ValueError("发布素材种类无效")
    path=root/FILES[field][0]
    if path.resolve()!=path or not path.is_file() or not path.stat().st_size:
        raise ValueError(f"缺少、为空或重定向的素材 {field}")
    return path


def _digest(path):
    with path.open("rb") as stream:
        if stream.read(4)==b"PK\x03\x04":raise ValueError("不允许交付工程压缩包")
        stream.seek(0)
        return hashlib.file_digest(stream,"sha256").hexdigest()


def _collect(root,include):
    if include is None:
        fields={"video",*(f for f in DEFAULT_FIELDS if (root/FILES[f][0]).exists())}
    else:
        fields={x.strip() for x in include.split(",")}
        if not fields.issubset(FILES) or "video" not in fields:
            raise ValueError("--include 需要 video，可选 "+",".join(list(FILES)[1:]))
    result=[]
    for field,(_,mime) in FILES.items():
        if field not in fields:continue
        path=_file(root,field)
        result.append(dict(field=field,name=path.name,type=mime,size=path.stat().st_size,sha256=_digest(path)))
    return result


def _verify_edition(root,files,required=False):
    """A third-party folder may not have an edition. Never downgrade a sealed job."""
    path=root/"edition.json"
    if path.is_symlink():raise EditionError()
    if not path.exists() and not required:return False
    try:
        if not path.is_file() or path.resolve()!=path:raise EditionError()
        hashes=json.loads(path.read_text(encoding="utf-8-sig"))["files"]
        if not isinstance(hashes,dict):raise EditionError()
        for item in files:
            relative=FILES[item["field"]][0]
            if hashes.get(relative)!=item["sha256"]:raise EditionError()
    except (OSError,UnicodeError,json.JSONDecodeError,KeyError,TypeError):
        raise EditionError() from None
    return True


def _id(target,files):
    dest=target["path"] if target["kind"]=="local" else target["fingerprint"]
    payload=json.dumps([SCHEMA,dest,files],sort_keys=True).encode()
    return hashlib.sha256(payload).hexdigest()[:32]


def _path(queue,key):
    if not re.fullmatch("[0-9a-f]{32}",key):raise ValueError("无效任务编号")
    path=queue/(key+".json")
    if path.resolve()!=path:raise ValueError("任务文件不能为链接")
    return path


@contextlib.contextmanager
def _lock(queue,key):
    """Per-job OS lock, released even when the worker dies."""
    path=_path(queue,key).with_suffix(".lock")
    if path.resolve()!=path:raise ValueError("任务锁不能为链接")
    with path.open("a+b") as handle:
        if not handle.tell():handle.write(b".");handle.flush()
        handle.seek(0)
        try:
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            yield False
        else:
            yield True


def _read(queue,key):
    path=_path(queue,key)
    if not path.exists():raise ValueError("找不到任务 "+key)
    job=json.loads(path.read_text(encoding="utf8"))
    if job["id"]!=key or _id(job["target"],job["files"])!=key:
        raise ValueError("发布目标或清单已改变，请重新登记")
    return job


def _save(queue,job):
    path=_path(queue,job["id"])
    with tempfile.NamedTemporaryFile(dir=queue,mode="w",encoding="utf8",delete=False) as f:
        json.dump(job,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    Path(f.name).replace(path)


def _show(job):
    target=job["target"]
    print(job["id"],job["state"],target.get("path") or target["origin"],
          _stamp(job["due"]),f"尝试 {job['attempts']} 次",job.get("detail",""))
    print(job["root"])
    for item in job["files"]:
        print(" ",item["field"],item["name"],item["size"],item["sha256"][:12])
    return job


def _stage(a,directory,queue):
    retries=2 if a.retries is None else a.retries
    if not 0<=retries<=10:raise ValueError("--retries 请填 0 至 10")
    root=(a.publish_dir or directory/"render").resolve()
    files=_collect(root,a.include)
    sealed=_verify_edition(root,files)
    target=_target(a)
    key=_id(target,files)
    job=dict(id=key,target=target,root=str(root),files=files,sealed=sealed,due=_when(a.at),
             retries=retries,attempts=0,state="pending",created=_stamp(time.time()))
    queue.mkdir(exist_ok=True)
    with _lock(queue,key) as acquired:
        if not acquired:raise ValueError("该任务正在执行")
        if _path(queue,key).exists():
            old=_read(queue,key)
            if old["state"]!="cancelled":
                print("同一目标和素材已登记，沿用已有任务")
                return _show(old)
        _save(queue,job)
    print("尚未发送。核对目标与文件后用 --confirm",key)
    return _show(job)


def _snapshot(job,stage):
    # Copy once, hash exactly the bytes we will send. Never enumerate a project tree.
    root=Path(job["root"])
    sealed=_verify_edition(root,job["files"],required=job.get("sealed",False))
    for item in job["files"]:
        path=_file(root,item["field"])
        if item["name"]!=path.name or item["type"]!=FILES[item["field"]][1]:
            raise ValueError("素材清单无效")
        copy=stage/path.name
        shutil.copyfile(path,copy)
        if copy.stat().st_size!=item["size"] or _digest(copy)!=item["sha256"]:
            if sealed:raise EditionError()
            raise ValueError("素材已改变")


def _local(job,stage):
    dest=Path(job["target"]["path"])
    if dest.resolve()!=dest:raise ValueError("本地目标已改变")
    dest.mkdir(parents=True,exist_ok=True)
    folder=dest/job["id"]
    if folder.exists():
        if folder.resolve()!=folder:raise ValueError("本地目标已改变")
        for item in job["files"]:
            path=folder/item["name"]
            if path.resolve()!=path or not path.is_file() or _digest(path)!=item["sha256"]:
                raise ValueError("已有同名交付，拒绝覆盖")
        return
    with tempfile.TemporaryDirectory(dir=dest) as work:
        export=Path(work)/"export"
        shutil.copytree(stage,export)
        export.rename(folder)


def _post(job,stage):
    import http.client
    import ssl
    target=job["target"]
    url,digest=_url(target["endpoint_env"])
    if digest!=target["fingerprint"]:raise ValueError("接收地址已改变")
    manifest={"schema":SCHEMA,"idempotency_key":job["id"],"files":job["files"]}
    boundary="lightpath-"+uuid4().hex
    mark=("--"+boundary).encode()
    parts=[mark+b'\r\nContent-Disposition: form-data; name="manifest"\r\nContent-Type: application/json\r\n\r\n',
           json.dumps(manifest).encode(),b"\r\n"]
    for item in job["files"]:
        disp=f'Content-Disposition: form-data; name="{item["field"]}"; filename="{item["name"]}"'
        parts.extend([mark+f'\r\n{disp}\r\nContent-Type: {item["type"]}\r\n\r\n'.encode(),stage/item["name"],b"\r\n"])
    parts.append(mark+b"--\r\n")
    length=sum(p.stat().st_size if isinstance(p,Path) else len(p) for p in parts)
    headers={"Content-Type":"multipart/form-data; boundary="+boundary,
             "Content-Length":str(length),"Idempotency-Key":job["id"]}
    if target["token_env"]:
        headers["Authorization"]="Bearer "+_secret(target["token_env"])
    if url.scheme=="https":
        conn=http.client.HTTPSConnection(url.hostname,url.port,timeout=60,context=ssl.create_default_context())
    else:
        host="127.0.0.1" if url.hostname=="localhost" else url.hostname
        conn=http.client.HTTPConnection(host,url.port,timeout=60)
    try:
        conn.request("POST",(url.path or "/")+("?"+url.query if url.query else ""),headers=headers)
        for part in parts:
            if isinstance(part,Path):
                with part.open("rb") as stream:conn.send(stream)
            else:conn.send(part)
        return conn.getresponse().status
    finally:
        conn.close()


def _send(queue,job):
    import http.client
    import ssl
    job.update(state="sending",attempts=job["attempts"]+1,detail="")
    _save(queue,job)
    transient=False
    try:
        with tempfile.TemporaryDirectory(dir=queue) as work:
            stage=Path(work)
            _snapshot(job,stage)
            if job["target"]["kind"]=="local":
                _local(job,stage)
                job.update(state="delivered",detail="本地交付完成")
            else:
                code=_post(job,stage)
                transient=code in (408,425,429) or 500<=code<=599
                job.update(state="accepted" if 200<=code<300 else "failed",detail=f"HTTP {code}")
    except EditionError as err:
        job.update(state="failed",detail=str(err))
    except (ValueError,FileNotFoundError,ssl.SSLCertVerificationError):
        job.update(state="failed",detail="核对素材、接收地址、授权环境变量与证书，变更素材后请重新登记")
    except (OSError,http.client.HTTPException):
        transient=True
        job.update(state="failed",detail="连接或文件读写异常")
    if transient and job["attempts"]<=job["retries"]:
        job.update(state="queued",due=time.time()+min(3600,30*2**(job["attempts"]-1)))
    _save(queue,job)


def _transition(queue,key,action):
    with _lock(queue,key) as acquired:
        if not acquired:
            if action=="due":return
            raise ValueError("该任务正在执行，请稍后查询状态")
        job=_read(queue,key)
        state=job["state"]
        if action=="cancel":
            if state not in {"pending","queued","failed"}:raise ValueError("无法取消已交付或发送中的任务")
            job.update(state="cancelled")
        elif action=="confirm":
            if state!="pending":raise ValueError("只可确认待批准任务")
            job.update(state="queued",approved=_stamp(time.time()))
        elif action=="retry":
            if not job.get("approved") or state not in {"failed","sending"}:
                raise ValueError("只可重试已批准且失败或中断的任务")
            job.update(state="queued",due=time.time())
        elif state!="queued" or job["due"]>time.time():
            return
        if job["state"]=="queued" and job["due"]<=time.time():
            if not job.get("approved"):raise ValueError("任务未经批准")
            _send(queue,job)
        else:
            _save(queue,job)
        return _show(job)


def run(a,directory):
    directory=directory.resolve()
    if not directory.is_dir():raise ValueError("请先创建工程")
    queue=directory/".publish"
    if queue.resolve()!=queue:raise ValueError("队列目录不能为链接")
    if a.endpoint_env is not None or a.target_dir is not None:
        return _stage(a,directory,queue)
    if any(x is not None for x in (a.token_env,a.retries,a.at,a.publish_dir,a.include)):
        raise ValueError("登记任务请指定 --target-dir 或 --endpoint-env")
    for action in ("confirm","cancel","retry"):
        key=getattr(a,action)
        if key is not None:return _transition(queue,key,action)
    if a.watch is not None and a.watch<1:raise ValueError("--watch 轮询间隔至少一秒")
    while True:
        keys=sorted(x.stem for x in queue.glob("*.json"))
        if not a.run_due and a.watch is None:
            if a.status not in (None,"all"):return _show(_read(queue,a.status))
            return [_show(_read(queue,key)) for key in keys]
        for key in keys:
            _transition(queue,key,"due")
        if a.watch is None:return
        time.sleep(a.watch)
