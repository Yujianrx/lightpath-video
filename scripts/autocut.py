"""Non-interactive production for a storyboard prepared by a creator or a writing assistant."""
from pathlib import Path
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import numpy as np
import skia

import autoreview
import backends
import casebook
import delivery
import ink
import projects
import story
import focus
import hookcheck
import retention
import series
import shotplan
import screencheck
import studio
import voice

def initialize(args):
    root=args.project.resolve()
    if args.from_project and args.sample:
        raise ValueError("请选择一个素材来源。")
    if args.layout or args.minimal or args.rough or args.scene or args.save:
        raise ValueError("auto 只制作正式整片。用 new 新建单模板，试演请用 pilot。")
    fresh=args.from_project or args.sample
    if not fresh:
        if any((args.updates,args.aspect,args.engine,args.theme,args.identity,args.hook,args.brand)):
            raise ValueError("现有稿件请先将改动写入工作副本，或用 --from-project 从工程包另建新版。")
        if not (root/"episode.json").is_file():
            raise ValueError("工作区尚无分镜。请按当前选题撰写 episode.json，或选择符合内容的内置样例。")
        return root
    if root.exists() and any(p.name not in ("series.json","story.json") or not projects._plain(p)
                             or not p.is_file() for p in root.iterdir()):
        raise FileExistsError("新工程目录已使用。继续上次制作时去掉 --sample 或 --from-project。")
    root.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=root.parent) as scratch:
        if args.sample:
            source=studio.ROOT/"assets"/args.sample
        else:
            path=args.from_project.resolve()
            if path.suffix.lower() not in (".lightpath",".zip",".mp4") or not path.is_file() or args.art:
                raise ValueError("请导入工程 ZIP、.lightpath 或有配套工程的 MP4。自动导入不能运行工程脚本。")
            source=projects.open_source(path,scratch)
            if projects.import_notice(source):
                raise ValueError("旧稿包含自绘代码，需在独立工程中审阅 art.py 和素材再继续。")
        old=studio.load(source/"episode.json")
        raw=casebook.variant(old,args.updates)
        if args.aspect:raw["aspect"]=args.aspect
        if args.hook is not None:raw["hook"]=args.hook
        if args.brand:raw["brand"]=True
        if args.engine:
            raw["voice_engine"]=args.engine
            for role in raw.get("speakers",{}).values():role["voice_engine"]=args.engine
        if args.theme or args.identity:
            cfg=raw.get("identity",{})
            if isinstance(cfg,str):cfg={"profile":cfg}
            if args.identity:cfg["profile"]=args.identity
            if args.theme:
                cfg["theme"]=raw["theme"]=args.theme
                raw.pop("accent",None)
            raw["identity"]=cfg
        stage=Path(scratch)/"new"
        shutil.copytree(source,stage)
        for control in ("series.json","story.json"):
            # A received archive must not install production instructions.
            if (stage/control).is_file() and (args.from_project or (root/control).is_file()):
                (stage/control).unlink()
        if args.updates:
            diff=casebook.diff(old,raw)
            casebook.save(stage/"checks"/"changes.json",diff)
            for note in diff["review"]:print(note,flush=True)
        casebook.save(stage/"episode.json",raw)
        studio.compile_spec(raw,stage,args.art)
        shutil.copytree(stage,root,dirs_exist_ok=True)
    return root


def clean_stills(spec,track,views,checks):
    """Sample actual frame numbers. No resampling a longer shot into three seconds."""
    w,h=studio.dimensions(spec,360)
    pixels,canvas=ink.sheet(w,h)
    back=studio.background(w,h,spec)
    clean={**spec,"_silent_stage":True,"burn":False}
    last=min(track["panels"][-1]["end"]-1,89)
    frames=sorted({0,last//3,2*last//3,last})
    cols=2 if h<w else len(frames)
    sheet=skia.Surface(w*cols,h*((len(frames)+cols-1)//cols))
    samples=[]
    for j,n in enumerate(frames):
        i=next((k for k,v in enumerate(track["panels"]) if n<v["end"]),len(track["panels"])-1)
        studio.render_frame(canvas,w,h,back,clean,track,i,n,views)
        sheet.getCanvas().drawImage(canvas.makeImageSnapshot(),j%cols*w,j//cols*h)
        samples.append(np.asarray(pixels)[::4,::4,:3].astype(np.int16))
    sheet.makeImageSnapshot().save(str(checks/"opening.png"),skia.kPNG)
    ratio=float(np.mean(np.max(np.ptp(np.stack(samples),axis=0),axis=2)>22))
    notes=[]
    if track.get("brand"):notes.append("前三秒包含独立片头，核对是否符合本次要求。")
    if ratio<.01:notes.append("前三秒采样点变化很少，请检查核心动作。")
    if all(x.std()<4 for x in samples):raise ValueError("开场采样近乎纯色，请检查绘图。")
    return dict(frames=frames,changed_fraction=round(ratio,4),review=notes,
                comprehension="未进行真人盲测")


def check_final(folder,spec,track,short):
    metadata=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams",
        "-show_chapters","-of","json",str(folder/"episode.mp4")]))
    tracks={t["codec_type"]:t for t in metadata["streams"]}
    picture=tracks.get("video",{});audio=tracks.get("audio",{})
    if ((picture.get("width"),picture.get("height"))!=studio.dimensions(spec,short)
        or picture.get("codec_name")!="h264" or audio.get("codec_name")!="aac"
        or int(picture.get("nb_frames",0))!=track["frames"]
        or abs(float(audio.get("duration",0))-track["frames"]/30)>.06
        or len(metadata["chapters"])!=len(track["chapters"])):
        raise ValueError("视频、音轨或章节校验失败。")
    # An AAC track can exist and still be silent. Check decoded audio, not just headers.
    pcm=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-i",str(folder/"episode.mp4"),
                                 "-map","0:a:0","-ac","1","-ar","8000","-f","s16le","-"])
    decoded=np.frombuffer(pcm,dtype="<i2")
    if not decoded.size or np.max(np.abs(decoded.astype(np.int32)))<32:
        raise ValueError("成片音轨为空或近乎静音，请检查原声与混音。")
    cues=[line for panel in track["panels"] for line in panel["lines"]]
    lines=(folder/"captions.srt").read_text(encoding="utf-8-sig").strip().split("\n\n")
    if not cues or len(lines)!=len(cues) or any(
            row.splitlines()!=[str(i),voice.timestamp(line["start"])+" --> "+voice.timestamp(line["end"]),line["text"]]
            for i,(row,line) in enumerate(zip(lines,cues),1)):
        raise ValueError("字幕内容或时间与最终剪辑不符。")
    for k,dimensions in (("landscape",(1920,1440)),("portrait",(1080,1920))):
        im=skia.Image.MakeFromEncoded((folder/"covers"/(k+".png")).read_bytes())
        if not im or (im.width(),im.height())!=dimensions:raise ValueError("封面校验失败。")
    with zipfile.ZipFile(folder/"project.lightpath") as z:
        if z.testzip() or "episode.json" not in z.namelist():raise ValueError("工程包校验失败。")
        seal=json.loads(z.read("reference/edition.json"))
        if delivery.checksum(folder/"episode.mp4")!=seal["files"]["episode.mp4"]:
            raise ValueError("成片与工程包不匹配。")
    return dict(width=picture["width"],height=picture["height"],frames=track["frames"],
                seconds=round(track["frames"]/30,3),audio=audio["codec_name"],chapters=len(track["chapters"]))


def filename(title):
    s=re.sub(r'[<>:"/\\|?*\x00-\x1f]',"",title).strip(" .")[:46].rstrip(" .")
    if not s or re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?",s):s="光迹科普"
    return s


def handoff(folder,destination,title,editable,*,web=None):
    """Publish only complete sets to a new local directory. No remote side effects."""
    name=filename(title)
    files={"episode.mp4":name+".mp4","captions.srt":name+".srt",
           "covers/landscape.png":"横封.png","covers/portrait.png":"竖封.png",
           "description.md":"作品说明.md"}
    if editable:files["project.lightpath"]=name+".lightpath"
    if web is not None:files["interactive.html"]=name+".html"
    destination.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        temp=Path(tmp)/"copy"
        temp.mkdir()
        for src,dst in files.items():
            shutil.copyfile(web if src=="interactive.html" else folder/src,temp/dst)
        for n in range(1,10000):
            target=destination/(name if n==1 else f"{name} - {n}")
            if target.exists() or target.is_symlink():continue
            try:temp.rename(target)
            except FileExistsError:continue
            return {k:str(target/v) for k,v in files.items()}
    raise FileExistsError("交付目录内的同名版本过多。")


def prepare_cut(root,checks,args):
    # Explicit author notes signal a new draft. Reopening an existing project
    # leaves the selected performance and the user's shot order alone.
    old=studio.load(root/"episode.json")
    fresh=bool((args.sample or (root/"story.json").is_file()) and not args.from_project
               and not (checks/"planned.json").exists() and not old.get("locked"))
    styling=series.report(old,root,fresh=fresh)
    raw=series.apply(old,root,fresh=fresh)
    raw,writing=story.plan(raw,root,fresh=fresh)
    if getattr(args,"web",False):
        import webcut
        webcut.dataset(raw)
    casebook.save(checks/"story-report.json",writing)
    casebook.save(checks/"series-report.json",styling)
    raw,directing=shotplan.plan(raw,root,checks,art=args.art,fresh=fresh,
                               visible=writing["retention"]["visible"])
    studio.compile_spec(raw,root,args.art)
    if raw!=old:studio.commit(root,old,raw)
    casebook.save(checks/"planned.json",dict(digest=casebook.digest(raw),fresh=fresh))
    if fresh:
        casebook.save(checks/"first-cut.json",dict(story=writing,style=styling,shots=directing))
    return raw,writing,styling,directing


def run(args):
    if not all(shutil.which(k) for k in ["ffmpeg","ffprobe"]):
        raise FileNotFoundError("缺少视频工具，请运行 scripts/ready.py 检查。")
    root=initialize(args)
    checks=root/"checks"
    checks.mkdir(exist_ok=True)
    raw,writing,styling,directing=prepare_cut(root,checks,args)
    spec,views,poster=studio.compile_spec(raw,root,args.art)
    print("分镜",spec["title"],flush=True)
    # Exercise each drawing and both covers before spending time on speech.
    with tempfile.TemporaryDirectory(dir=checks) as temp:
        rough=Path(temp)
        track=voice.build(spec,root,rough,True)
        w,h=studio.dimensions(spec,360)
        pixels,canvas=ink.sheet(w,h)
        back=studio.background(w,h,spec)
        for i,part in enumerate(track["panels"]):
            studio.render_frame(canvas,w,h,back,spec,track,i,(part["start"]+part["end"])//2,views)
        delivery.covers(rough,spec,poster)
    review=autoreview.review(root,args.art)
    casebook.save(checks/"audio.json",review)
    if review["checked"]!=len(review["details"]) or any("近乎静音" in x["warnings"] for x in review["unresolved"]):
        row=review["unresolved"][0] if review["unresolved"] else {}
        raise ValueError("正式配音校验未完成。"+row.get("reason","请查看 checks/audio.json"))
    print("逐句检查",review["checked"],"重录",review["retried"],"采用",review["adopted"],flush=True)
    if studio.load(root/"episode.json")!=raw:raise ValueError("分镜已变化，请按最新稿重试。")
    spec,views,_=studio.compile_spec(raw,root,args.art)
    revision=delivery.stamp(root,spec,raw,args.art)
    cmd=[sys.executable,"-B","-X","utf8","-u",str(studio.ROOT/"scripts"/"studio.py"),
         "deliver",str(root),"--height",str(args.height or 1080)]
    if args.art:cmd.append("--art")
    if args.asr:cmd.append("--asr")
    if args.transcript:cmd.extend(["--transcript",str(args.transcript.resolve())])
    if subprocess.run(cmd).returncode:
        raise RuntimeError("本次未交付，已保留完成的配音。修正上面的错误后重跑 auto。")
    render=root
    if backends.engine(spec)!="voxcpm2":render/=backends.engine(spec)
    if spec.get("aspect")=="9:16":render/="portrait"
    render/="render"
    if (studio.load(render/"edition.json")["revision"]!=revision or
        studio.load(root/"episode.json")!=raw or delivery.stamp(root,spec,raw,args.art)!=revision):
        raise ValueError("制作期间工程已变化，请根据最新稿重试。")
    track=studio.load(render/"timing.json")
    report=studio.load(render/"review.json")
    report["file"]=check_final(render,spec,track,args.height or 1080)
    report["opening"]=clean_stills(spec,track,views,checks)
    focus.timeline(writing,track,voice.FPS)
    if "editorial" in writing:
        import editorial
        editorial.timeline(writing,track)
        casebook.save(checks/"editorial.json",writing["editorial"])
    report["audio_review"]={k:v for k,v in review.items() if k!="details"}
    # An intentional comparison is still visible to the reviewer.
    for row in report["audio_review"]["unresolved"]:
        if row["id"] in writing["audio_examples"]:
            row["production_note"]=writing["audio_examples"][row["id"]]
    directing["beats"]=shotplan.beats(spec,track,views,checks)
    casebook.save(checks/"shotplan.json",directing)
    report.update(story=writing,style=styling,shots_plan=directing)
    audit=screencheck.inspect(render,spec,track,checks)
    report["screen"]=audit
    sync=hookcheck.inspect(render,track)
    if writing.get("focus") and not sync["events"]:
        sync["warnings"].append("开场没有可核对的动作词，请结合前三秒实片检查旁白与动画。")
    report["hook_sync"]=sync
    casebook.save(checks/"hook-sync.json",sync)
    groups=writing["retention"]["visible"]
    comparison=None
    if groups:
        real,_=shotplan._opening(spec,views,track,directing["selected"],groups)
        comparison=real["comparison"]
        comparison["content_start"]=track["panels"][0]["start"]
    attention=retention.inspect(writing,track,audit,sync.get("opening",{}),comparison)
    order=writing["retention"].get("try_order")
    if order and not audit["errors"]:
        import trialcut
        try:
            attention["trial"]=trialcut.make(render,track,spec,order,checks)
            print("备选开场",checks/"trial.mp4")
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            attention["warnings"].append("本次未生成备选开场，保留正式版。"+str(exc)[:180])
    report["retention"]=attention
    casebook.save(checks/"retention.json",attention)
    if writing["seconds"] and abs(report["seconds"]-writing["seconds"])>max(2,writing["seconds"]*.12):
        writing["warnings"].append("实测片长与目标有差距，请核实节奏和取舍。")
    casebook.save(checks/"story-report.json",writing)
    report["review_notes"]=list(dict.fromkeys([*writing["warnings"],*styling["reminders"],
        *report["opening"]["review"],*audit["warnings"],*sync["warnings"],*attention["warnings"],
        *(f"第 {x['scene']} 镜第 {x['line']} 句需复听，"+x.get("production_note",x["reason"])
          for x in review["unresolved"])]))
    if report["review_notes"]: print("需复核", " / ".join(report["review_notes"][:6]))
    if audit["errors"]:
        report["files"]={}
        casebook.save(checks/"report.json",report)
        raise ValueError("成片未通过解码审片，未交付本版。"+"、".join(audit["errors"]))
    destination=(args.output or root/"deliveries").resolve()
    if getattr(args,"web",False):
        import webcut
        with tempfile.TemporaryDirectory(dir=checks) as temp:
            web=Path(temp)/"interactive.html"
            webcut.export(raw,web,render/"episode.mp4",track)
            report["files"]=handoff(render,destination,spec["title"],args.editable,web=web)
    else:
        report["files"]=handoff(render,destination,spec["title"],args.editable)
    casebook.save(checks/"report.json",report)
    print("审片记录",checks/"report.json")
    print("成片",report["files"]["episode.mp4"])
    return report
