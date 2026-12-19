"""Private Windows app bridge. The application owns the input pipe and local server."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading

os.environ["LIGHTPATH_DESKTOP"]="1"
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import projects
import codex_bridge as bridge

SAMPLES={"members":"会员复购","host":"3D 讲解员","launch":"新品销量","training":"收银培训",
         "counter":"柜台","coffee":"咖啡","team":"团队","starter":"新工程"}

def emit(**data):
    print(json.dumps(data,ensure_ascii=True),flush=True)

def source(sample,path,library):
    if not sample:return projects.open_source(path,library)
    library.mkdir(exist_ok=True,parents=True)
    root=Path(tempfile.mkdtemp(prefix=SAMPLES[sample]+"-",dir=library))
    shutil.copytree(HERE.parent/"assets"/sample,root,dirs_exist_ok=True)
    return projects.open_source(root,library)

def poster(entry):
    import base64,skia
    try:
        p=(Path(entry['source'])/'render' if entry.get('legacy') else Path(entry['project']).parent)/'shots/01.png'
        if p.is_symlink() or not p.is_file() or p.stat().st_size>4000000:return ''
        codec=skia.Codec.MakeFromData(p.read_bytes())
        if not codec or not (0<codec.getInfo().width()*codec.getInfo().height()<5000000):return ''
        img=skia.Image.open(str(p))
        w,h=img.width(),img.height()
        scale=min(460/w,270/h,1.0)
        img=img.resize(max(1,int(w*scale)),max(1,int(h*scale)),skia.SamplingOptions(skia.FilterMode.kLinear))
        return 'data:image/jpeg;base64,'+base64.b64encode(bytes(img.encodeToData(skia.kJPEG,81))).decode()
    except Exception:return ''

def linked_source(args):
    import film_library
    import hashlib
    matched=None
    path=args.open
    if path and path.suffix.casefold()=='.mp4':
        matched=film_library.resolve(path,args.root)
    elif path and path.suffix.casefold() in ('.zip','.lightpath') and projects._plain(path) and path.stat().st_size<=projects.MAX_ARCHIVE:
        with path.open('rb') as f:ref=hashlib.file_digest(f,'sha256').hexdigest()
        rows=[r for r in film_library.discover(args.root) if r.get('project_sha256')==ref]
        if len(rows)==1:matched=rows[0]
    if args.expected and (not matched or args.expected!=matched.get('sha256')):
        raise ValueError('成片或配套工程已变化，请刷新列表后再打开。')
    if matched:
        root=film_library.open_match(matched,args.library)
    else:
        root=source(args.sample,path,args.library)
    links=args.state/'links'
    prior=bridge.record(links,root)
    if matched:
        if prior.get('workspace')==matched.get('workspace') and prior.get('thread'):
            matched['thread']=prior['thread']
        if matched.get('source'):
            job=bridge.record(args.state/'jobs',matched['source'])
            if job.get('workspace')==matched.get('workspace'):matched.update(job)
        bridge.store_record(links,root,matched)
    else:
        matched=prior
        if not matched and path:
            if path.suffix.casefold() in ('.zip','.lightpath','.mp4'):
                package=projects._sidecar(path) if path.suffix.casefold()=='.mp4' else path
                matched={'project':str(package)}
                if path.suffix.casefold()=='.mp4':matched['path']=str(path)
            elif path.name.casefold()=='episode.json' or path.is_dir():
                for ws,areas in film_library._workspaces(args.root):
                    if root.is_relative_to(ws/'work') and root!=ws/'work':
                        matched={'source':str(root),'workspace':str(ws)}
                        break
            if matched:bridge.store_record(links,root,matched)
    movie=None
    if matched.get('path'):
        check=Path(matched['path'])
        if projects._plain(check) and check.is_file():
            if matched.get('sha256'):
                if film_library._digest(check)==matched['sha256']:movie=check
            else:
                projects._pair_check(root,check)
                movie=check
    elif path and path.suffix.casefold()=='.mp4':
        movie=path
    original=Path(matched['source']) if matched.get('source') else None
    return root,movie,original,bridge.clean_id(matched.get('thread'))

def main():
    p=argparse.ArgumentParser()
    op=p.add_mutually_exclusive_group(required=True)
    op.add_argument("--check",action="store_true")
    op.add_argument("--scan",action="store_true")
    op.add_argument("--codex",action="store_true")
    p.add_argument("--edit",type=Path)
    p.add_argument("--root",type=Path,action="append",default=[])
    p.add_argument("--state",type=Path)
    p.add_argument("--expected")
    op.add_argument("--sample",choices=SAMPLES)
    op.add_argument("--open",type=Path)
    p.add_argument("--library",type=Path)
    args=p.parse_args()
    import prepare
    if args.check:
        emit(ffmpeg=all(shutil.which(x) is not None for x in ("ffmpeg","ffprobe")),
             voice=prepare.voice_ready())
        return
    if not args.library:raise ValueError("请选择工程存放目录。")
    if not args.state:args.state=args.library/'.director'
    if args.scan:
        import film_library
        rows=film_library.discover(args.root)[:80]
        emit(films=[{**row,"poster":poster(row)} for row in rows])
        return
    if args.codex:
        bridge.run(args.state,args.library,args.edit)
        return
    import desk
    root,movie,original,tid=linked_source(args)
    session=desk.Desk(root,art=False)
    session.movie=movie
    session.original=original
    data=session.source()
    try:title=desk.casebook.resolve(data).get("title")
    except (TypeError,KeyError,ValueError):title=None
    if not all(isinstance(s,dict) and isinstance(s.get("lines"),list) and s["lines"] for s in data["scenes"]):
        raise ValueError("分镜不完整，请检查工程文件。")
    with desk.serve(session,0) as server:
        def watch():
            # The desktop window closes this pipe on navigation, shutdown or crash.
            try:sys.stdin.buffer.read(1)
            finally:server.shutdown()
        threading.Thread(target=watch,daemon=True).start()
        emit(url="http://127.0.0.1:"+str(server.server_port)+"/",
             path=str(root),title=str(title or root.name)[:150],
             thread=tid,linked=bool(bridge.record(args.state/'links',root).get('workspace')),notice="")
        server.serve_forever(poll_interval=.15)

if __name__=="__main__":
    try:main()
    except Exception as exc:
        emit(error=str(exc) or type(exc).__name__)
        raise SystemExit(1)
