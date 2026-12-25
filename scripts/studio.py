"""光迹科普 · standalone, deterministic video assembly after narration is fixed."""
from pathlib import Path
import sys,os,shutil,subprocess
sys.dont_write_bytecode=True
from prepare import PYTHON, voice_ready, ENGINE, WEIGHTS
if __name__=="__main__" and not os.getenv("LIGHTPATH_DESKTOP") and not os.getenv("LIGHTPATH_USE_CURRENT") and PYTHON.is_file() and Path(sys.prefix).resolve()!=PYTHON.parent.parent.resolve() and Path(sys.executable).absolute()!=PYTHON.absolute():
    raise SystemExit(subprocess.call([str(PYTHON),"-B","-X","utf8",str(Path(__file__).resolve()),*sys.argv[1:]]))
import math,json,argparse,re,importlib.util
import skia as sk
import ink,diagrams,voice,themes
import backends,branding,portrait
import casebook,delivery,direction,identity,layouts,mechanisms,takes,publish
import tempfile
from ink import sat,ease,measure

ROOT=Path(__file__).resolve().parents[1]

def check(spec,functions):
    themes.get_theme(spec.get("theme","classic"))
    backends.engine(spec)
    branding.options(spec)
    branding.follow_text(spec)
    if spec.get("aspect","16:9") not in ("16:9","9:16"):
        raise ValueError("aspect 可选 16:9 或 9:16")
    if not isinstance(spec.get("scenes"),list) or not spec["scenes"] or not spec.get("title"): raise ValueError("缺少标题或镜头")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}",spec.get("accent",ink.VIOLET)): raise ValueError("accent 请用 #RRGGBB")
    for v in spec["scenes"]:
        if not isinstance(v.get("chapter"),str) or not v["chapter"].strip() or "\n" in v["chapter"]:raise ValueError("请提供章节名")
        if not v.get("lines") or not isinstance(v["lines"],list):raise ValueError("镜头缺少解说")
        if v.get("view") not in functions:raise ValueError("未知画面 "+str(v.get("view"))+"，内置选项为 "+", ".join(diagrams.VIEWS))
        for prop in ("lead","tail"):
            if not 0<=float(v.get(prop,0))<=8:raise ValueError(prop)
        diagrams.validate(v)
        for li in v["lines"]:
            x=voice.line_info(li)["text"]
            if measure(x,46)>1680:raise ValueError("字幕过长，请按语义拆句。"+x)
            if 0 in ink.font(50).textToGlyphs(x): raise ValueError("字幕有缺字，请更换写法或字体。"+x)
        if "camera" in v:
            x,y,k=v["camera"]
            if not (0<=x<=1920 and 0<=y<=1080 and .8<=k<=1.25): raise ValueError("镜头焦点或缩放超出范围")
        mechanisms.validate(v)
        if v["view"].startswith("margin_"):
            import unitmargin
            unitmargin.validate(v)
        layouts.validate(v)
        for layer in v.get("layers",[]):
            if not re.fullmatch("#[0-9a-fA-F]{6}",layer.get("color",ink.PAPER)):raise ValueError("图层颜色无效")
            for k in ["x","y","size","scale","opacity","start","end","angle","fade"]:
                if k in layer:casebook.number(layer[k])
            if not 1<=layer.get("size",64)<=800:raise ValueError("图层尺寸应在 1–800")
            if layer.get("end",99999)<=layer.get("start",0):raise ValueError("图层终点应晚于起点")
            times=[k["time"] for k in layer.get("keys",[])]
            if times!=sorted(set(times)):raise ValueError("图层关键帧时间需要递增")
    if any(v["view"]=="training" for v in spec["scenes"]):
        import training
        training.validate(spec)
    voice.plan_delivery(spec)

def background(w,h,spec):
    name=spec.get("theme","classic")
    return ink.Background(w,h,spec.get("accent",themes.get_theme(name).accent),name)

def render_frame(surface,w,h,back,spec,track,index,n,functions):
    c=surface.getCanvas()
    c.save();c.scale(w/back.vw,h/back.vh)
    d=ink.Brush(c,back.key,back.theme)
    back.draw(d,n/30)
    if "follow" in track and n>=track["panels"][-1]["end"]:
        branding.draw_follow(d,spec,track,h>w,n)
        c.restore()
        return
    if "brand" in track and (n<track["panels"][0]["start"] or n>=track["panels"][-1]["end"]):
        branding.draw(d,track["brand"],h>w,n,track["frames"])
        c.restore()
        return
    st=ink.Stage(d,track,index,n)
    cfg=spec["scenes"][index]
    x,y,k=cfg.get("camera",(960,505,1.027))
    scale=1+(k-1)*ease(st.u)
    op=min(ease(st.t/.2) if index else 1,ease((st.len-st.t)/.19) if index<len(track["panels"])-1 else 1)
    # Cut between matched café shots without flashing the underlying stage.
    if cfg["view"]=="cafe":
        prev=index>0 and spec["scenes"][index-1]["view"]!="cafe"
        nxt=index+1<len(spec["scenes"]) and spec["scenes"][index+1]["view"]!="cafe"
        op=min(ease(st.t/.2) if prev else 1,ease((st.len-st.t)/.19) if nxt else 1)
    place=spec.get("_character",{}).get("position")
    reserve=place in ("left","right") and cfg["view"] not in ("host","training")
    if h>w:
        if reserve:
            c.save();c.translate(303,759);c.scale(.44,.44)
        with d.pose(opacity=op):
            fn=functions.get(("portrait",cfg["view"]))
            if fn: fn(d,st,cfg)
            else: portrait.custom(d,st,cfg,functions[cfg["view"]])
        if reserve:c.restore()
        layouts.overlay(d,st,{**cfg,"_vertical":True})
        if not spec.get("_silent_stage"):portrait.chrome(d,st,identity.chrome(spec))
        identity.draw(d,st,spec)
        c.restore()
        return
    if reserve:
        c.save();c.translate(759 if place=="left" else 11,193);c.scale(.6,.6)
    with d.pose(x,y+22*(1-ease(st.t/.42)),scale,opacity=op):
        c.translate(-x,-y)
        functions[cfg["view"]](d,st,cfg)
    if reserve:c.restore()
    layouts.overlay(d,st,cfg)
    if not spec.get("_silent_stage") and index and track["panels"][index-1]["chapter"]!=st.part["chapter"] and st.t<.52:
        q=ease(st.t/.52);u=100+q*1720
        d.glow(u,997,98,d.key,.52);d.star(u,997,21,ink.SEA,1-q)
    if not spec.get("_silent_stage"):ink.chrome(d,st,identity.chrome(spec))
    identity.draw(d,st,spec)
    c.restore()

def dimensions(spec,short):
    size=(short*16//9,short)
    return size[::-1] if spec.get("aspect")=="9:16" else size

def review(out,spec,track,functions,*,alignment="off",scene=None):
    w,h=dimensions(spec,450)
    data,screen=ink.sheet(w,h)
    back=background(w,h,spec)
    snaps=out/"shots";snaps.mkdir(exist_ok=True)
    if "brand" in track:
        for name,n in (("intro",34),("outro",track["frames"]-18)):
            render_frame(screen,w,h,back,spec,track,0,n,functions)
            screen.makeImageSnapshot().save(str(snaps/f"{name}.png"),sk.kPNG)
    elif "follow" in track:
        render_frame(screen,w,h,back,spec,track,len(track["panels"])-1,track["frames"]-18,functions)
        screen.makeImageSnapshot().save(str(snaps/"outro.png"),sk.kPNG)
    for i,part in enumerate(track["panels"]):
        line=part["lines"][-1];n=round((line["start"]+line["end"])*.5)
        if "hit" in line:
            n=min(part["end"]-1,max(n,line["hit"]+14))
        render_frame(screen,w,h,back,spec,track,i,n,functions)
        screen.makeImageSnapshot().save(str(snaps/f"{i+1:02d}.png"),sk.kPNG)
    cues=[c for p in track["panels"] for c in p["lines"]]
    from screencheck import caption_units
    issues=[c["text"] for c in cues if caption_units(c["text"])*30/(c["end"]-c["start"])>8.5]
    widths=[]
    for i,ch in enumerate(track["chapters"]):
        total=track["panels"][-1]["end"]
        end=track["chapters"][i+1]["start"] if i+1<len(track["chapters"]) else total
        if (end-ch["start"])*1752/total-17<measure(ch["name"],21):widths.append(ch["name"])
    if widths and w>h: raise ValueError(f"底部章节名过宽，请缩短或合并章节。{widths}")
    report={"seconds":track["frames"]/30,"chapters":len(track["chapters"]),"shots":len(track["panels"]),"captions":len(cues),"review_fast_captions":issues,
            "narration":sorted({c["source"] for c in cues}),"sources":spec.get("sources",[]),"assumptions":spec.get("assumptions",[])}
    report["aspect"]=spec.get("aspect","16:9")
    report["transcript_check"]=alignment
    report["listen_again"]=[]
    report["anchors"]=[]
    for i,panel in enumerate(track["panels"],1):
        for j,line in enumerate(panel["lines"],1):
            label={"scene":scene or i,"line":j,"text":line["text"],"at":voice.timestamp(line["start"])}
            if line.get("warnings"):
                report["listen_again"].append(dict(label,issues=line["warnings"]))
            if "hit" in line:
                report["anchors"].append(dict(label,frame=line["hit"],source=line["hit_source"]))
    report["estimates"]=[k for k in report["anchors"] if k["source"]=="estimated"]
    report["minimal_review"]=[]
    for i,scene in enumerate(spec["scenes"],1):
        body="".join(voice.line_info(t)["text"] for t in scene["lines"])
        title=scene.get("headline","")
        if (title and title in body) or len(scene.get("layers",[]))>2:
            report["minimal_review"].append(i)
    (out/"review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    if report["listen_again"]:print("建议复听",len(report["listen_again"]),"句，见",out/"review.json")
    if issues: print("建议复听语速较快的句子",issues)

def movie(out,spec,track,functions,length,height):
    width,height=dimensions(spec,height)
    count=track["frames"]
    if length: count=min(count,round(length*30))
    name="preview" if length else "episode"
    path=out/(name+".mp4")
    pending=out/(name+".partial.mp4")
    voice.meta(out/"chapters.ffmeta",track,count)
    frame,surf=ink.sheet(width,height);bk=background(width,height,spec)
    buf=memoryview(frame).cast("B")
    args=["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pixel_format","bgra",
          "-video_size",f"{width}x{height}","-framerate","30","-i","pipe:0","-i",str(out/"voice.wav"),
          "-f","ffmetadata","-i",str(out/"chapters.ffmeta"),"-map","0:v:0","-map","1:a:0","-map_chapters","2",
          "-metadata","title="+spec["title"],"-vf","scale=out_color_matrix=bt709:in_range=full:out_range=tv,format=yuv420p",
          "-c:v","libx264","-threads","6","-crf","17","-preset","veryfast","-color_primaries","bt709","-colorspace","bt709","-color_trc","bt709",
          "-c:a","aac","-b:a","160k","-ar","48000","-t",str(count/30),"-movflags","+faststart",str(pending)]
    proc=subprocess.Popen(args,stdin=subprocess.PIPE,bufsize=1024*1024)
    try:
        cur=0
        for n in range(count):
            if cur+1<len(track["panels"]) and n>=track["panels"][cur]["end"]:cur+=1
            render_frame(surf,width,height,bk,spec,track,cur,n,functions)
            proc.stdin.write(buf)
            if (n+1)%300==0:print(f"{n+1}/{count}",flush=True)
    finally:
        try:proc.stdin.close()
        finally:proc.wait()
    if proc.returncode: raise RuntimeError("FFmpeg 未成功输出，请检查编码器和磁盘。")
    p=json.loads(subprocess.check_output(["ffprobe","-v","error","-of","json","-show_streams","-show_chapters",str(pending)]))
    streams={i["codec_type"]:i for i in p["streams"]}
    if int(streams["video"]["nb_frames"])!=count or abs(float(streams["audio"]["duration"])-count/30)>.06:raise RuntimeError("导出时长未通过校验")
    if len(p["chapters"])!=sum(c["start"]<count for c in track["chapters"]): raise RuntimeError("章节数量不符")
    pending.replace(path)
    print(path, f"{count} frames, {count/30:.2f}s")
    

def views_for(spec,directory,art=False):
    views=dict(diagrams.VIEWS)
    views.update({("portrait",k):v for k,v in portrait.VIEWS.items()})
    modules=[layouts,mechanisms]
    if any(v.get("view")=="trace" for v in spec["scenes"]):
        import ember
        modules.append(ember)
    if any(v.get("view")=="cafe" for v in spec["scenes"]):
        import cafestory
        modules.append(cafestory)
    if any(v.get("view")=="rope" for v in spec["scenes"]):
        import geometry
        modules.append(geometry)
    if any(v.get("view")=="training" for v in spec["scenes"]):
        import training
        modules.append(training)
    if any(v.get("view","").startswith("margin_") for v in spec["scenes"]):
        import unitmargin
        modules.append(unitmargin)
    if any(v.get("view")=="host" for v in spec["scenes"]):
        import characters
        modules.append(characters)
    poster=None
    if art:
        file=directory/"art.py"
        if not file.is_file():raise FileNotFoundError(file)
        plug=importlib.util.spec_from_file_location("episode_art",file)
        mod=importlib.util.module_from_spec(plug);plug.loader.exec_module(mod)
        modules.append(mod)
        if hasattr(mod,"validate"):mod.validate(spec)
        poster=getattr(mod,"cover",None)
    for mod in modules:
        views.update(mod.VIEWS)
        for k in mod.VIEWS:views.pop(("portrait",k),None)
        views.update({("portrait",k):fn for k,fn in getattr(mod,"PORTRAIT_VIEWS",{}).items()})
    return views,poster

def compile_spec(raw,directory,art=False):
    resolved=casebook.resolve(raw)
    if resolved.get("_claims"):raise ValueError("原结论失效，请先修改稿件："+"、".join(resolved["_claims"]))
    spec=identity.resolve(resolved,directory)
    spec=takes.apply(directory,spec)
    spec=direction.choose(spec,raw.get("hook",1))
    views,poster=views_for(spec,directory,art)
    check(spec,views)
    return spec,views,poster

def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def commit(directory,old,new):
    target=directory/"episode.json"
    if load(target)!=old:raise ValueError("工程已被其他窗口改动，请重新打开")
    if old==new:return
    casebook.save(directory/".history"/(casebook.digest(old)+".json"),old)
    casebook.save(target,new)

def main():
    ap=argparse.ArgumentParser(description="光迹科普 · 从选题到成片")
    ap.add_argument("action",choices=["new","check","review","preview","render","doctor","engines",
        "pilot","revise","takes","covers","package","deliver","blindtest","publish","auto","templates","web","guide"]
        +(["edit"] if (ROOT/"scripts/desk.py").is_file() else []))
    ap.add_argument("project",nargs="?",type=Path)
    ap.add_argument("--seconds",type=float,default=30)
    ap.add_argument("--height",type=int,choices=[540,720,1080,1440,2160])
    ap.add_argument("--rough",action="store_true",help="使用估时，跳过合成")
    ap.add_argument("--art",action="store_true",help="运行经审阅的本地 art.py")
    ap.add_argument("--sample",nargs="?",const="coffee",choices=["coffee","team","counter","members","launch","host","training","margin","halfprice","perimeter","cafe","bilingual"])
    ap.add_argument("--layout",choices=list(layouts.CATALOG),help="从视觉模板新建工程")
    ap.add_argument("--scene",type=int,help="指定试听或关键推演的镜号，从 1 开始")
    ap.add_argument("--theme",choices=list(themes.THEMES))
    ap.add_argument("--aspect",choices=["16:9","9:16"])
    ap.add_argument("--engine",choices=list(backends.ENGINES))
    ap.add_argument("--identity",help="栏目名或工程内配置文件")
    ap.add_argument("--brand",action="store_true")
    ap.add_argument("--hook",type=int,help="开场镜头方案，从 1 开始")
    ap.add_argument("--minimal",action="store_true",help="隐藏片头、字幕、栏目和章节，保留核心动作")
    ap.add_argument("--set",dest="updates",action="append",metavar="NAME=NUMBER")
    ap.add_argument("--save",action="store_true",help="revise 通过检查后备份并更新分镜")
    ap.add_argument("--port",type=int,default=0)
    ap.add_argument("--open",action="store_true",dest="browse")
    ap.add_argument("--output",type=Path,help="auto 的成片交付目录")
    ap.add_argument("--editable",action="store_true",help="随成片提供工程包，默认只保存在工作区")
    ap.add_argument("--web",action="store_true",help="auto 另交付自带成片的离线互动网页")
    ap.add_argument("--from-project",type=Path,help="从已交付工程包建立独立改稿副本")
    source=ap.add_mutually_exclusive_group()
    source.add_argument("--asr",action="store_true")
    source.add_argument("--transcript",type=Path)
    takes.add_arguments(ap)
    publish.add_arguments(ap)
    if (ROOT/"scripts/blindtest.py").exists():
        import blindtest
        blindtest.add_arguments(ap)
    a=ap.parse_args()
    action=a.action
    if a.web and action!="auto":ap.error("--web 仅用于 auto。单独生成实验页请用 web 命令。")
    if action!="auto" and (a.output or a.editable or a.from_project):
        ap.error("--output、--editable 和 --from-project 只能与 auto 一起使用")
    if action=="auto":
        if not a.project:ap.error("需要指定工作目录")
        import autocut
        return autocut.run(a)
    if (a.asr or a.transcript) and (action not in ("review","preview","render","deliver") or a.rough):
        ap.error("转写比对需正式 review / preview / render / deliver")
    if action=="templates":
        for k,v in layouts.CATALOG.items():print(v["group"],k,v["title"])
        return
    if action=="engines":
        for key,profile in backends.ENGINES.items():print(key,profile["model"],profile.get("python",""),profile.get("path",""))
        return
    if action=="doctor":
        print(sys.executable)
        for name in ("ffmpeg","ffprobe"):print(name,shutil.which(name))
        print("VoxCPM2 Q8_0 (CPU)",voice_ready(),"Skia",sk.__version__)
        if voice_ready():
            print(WEIGHTS)
            subprocess.run([str(ENGINE),"--version"],check=True)
        print("H.264",b"libx264" in subprocess.check_output(["ffmpeg","-hide_banner","-encoders"]))
        return
    if not a.project:ap.error("需要工程目录")
    directory=a.project.resolve()
    if a.scene is not None and action not in ("review","pilot"):ap.error("--scene 仅用于 review 或 pilot")
    if a.save and action!="revise":ap.error("--save 仅用于 revise")
    if a.rough and action not in ("review","preview","pilot"):ap.error("--rough 仅用于预演")
    if a.seconds<=0 or not math.isfinite(a.seconds):ap.error("--seconds 应为有限正数")
    if action=="publish":return publish.run(a,directory)
    if action=="edit":
        import desk
        return desk.run(directory,a.port,a.browse,a.art)
    if action=="blindtest":
        a.hook=a.hook or load(directory/"episode.json").get("hook",1)
        return blindtest.run(a,directory)
    if action=="new":
        if directory.exists() and any(directory.iterdir()):raise FileExistsError("新工程目录必须为空")
        if a.layout:
            layout=layouts.CATALOG[a.layout]
            casebook.save(directory/"episode.json",{"title":layout["headline"],"note":"假设案例",
                "scenes":[dict(layout,chapter=layout["group"],lines=[layout["headline"]+"，你发现了什么？"])]})
        else:shutil.copytree(ROOT/"assets"/(a.sample or "starter"),directory,dirs_exist_ok=True)
        print(directory);return
    old=load(directory/"episode.json")
    if action in ("web","guide"):
        if any((a.updates,a.aspect,a.theme,a.engine,a.identity,a.brand,a.minimal,a.hook,a.art)):
            ap.error("请先保存改稿。web 和 guide 仅读取当前工程，不运行自绘脚本。")
        import story
        _,report=story.plan(old,directory)
        if action=="guide":
            print(json.dumps(report,ensure_ascii=False,indent=2))
        else:
            import webcut
            print(webcut.standalone(old,directory))
        return
    raw=casebook.variant(old,a.updates)
    if a.aspect:raw["aspect"]=a.aspect
    if a.engine:
        raw["voice_engine"]=a.engine
        for speaker in raw.get("speakers",{}).values():speaker["voice_engine"]=a.engine
    if a.brand and not raw.get("brand"):raw["brand"]=True
    if a.identity or a.theme:
        cfg=raw.get("identity") or {}
        if isinstance(cfg,str):cfg={"profile":cfg}
        if a.identity:cfg["profile"]=a.identity
        if a.theme:
            cfg["theme"]=a.theme
            raw.pop("accent",None)
            raw["theme"]=a.theme
        raw["identity"]=cfg
    if a.hook is not None:raw["hook"]=a.hook
    if a.minimal:
        raw.update(brand=False,burn=False,_silent_stage=True)
    if action=="takes":
        if a.updates:ap.error("选录前请先保存数据")
        return takes.run(a,directory,identity.resolve(casebook.resolve(raw),directory))
    if action=="revise" or a.updates:
        report=casebook.diff(old,raw)
        if a.art:report["review"].append("自定义 art.py 需检查手写数字和插画比例")
        try:spec,views,poster=compile_spec(raw,directory,a.art)
        except (ValueError,FileNotFoundError,AssertionError) as err:
            report["blocked"]=str(err) or "画面校验失败"
        trial=directory/"changes"/casebook.digest(raw)
        casebook.save(trial/"changes.json",report)
        print(json.dumps(report,ensure_ascii=False,indent=2))
        if "blocked" in report:raise ValueError("请根据改稿报告核实失效内容")
        if action=="revise":
            casebook.save(trial/"episode.json",raw)
            if a.save:commit(directory,old,raw)
            print(trial);return
    else:spec,views,poster=compile_spec(raw,directory,a.art)
    if action=="check":print("OK",spec["title"]);return
    dest=directory if not a.updates else trial
    if a.scene is not None and action=="review":
        if not 1<=a.scene<=len(spec["scenes"]):ap.error("镜头序号超出范围")
        spec={**spec,"scenes":[spec["scenes"][a.scene-1]],"chime":False,"brand":False,"follow":False}
        dest=dest/"audition"/f"{a.scene:02d}"
    engine=backends.engine(spec)
    if engine!="voxcpm2":dest=dest/engine
    if spec.get("aspect")=="9:16":dest=dest/"portrait"
    if action=="pilot":
        spec["_source_digest"]=casebook.digest(old)
        return direction.pilot(sys.modules[__name__],directory,dest/"pilot",spec,views,a.scene,a.height or 720,raw.get("hook",1))
    if a.minimal:dest=dest/"minimal"
    out=dest/("rough" if a.rough else "render")
    if action=="covers":return delivery.covers(out/"inspection" if (out/"edition.json").exists() else out,spec,poster)
    if action=="package":
        return delivery.package(directory,out,spec,raw,a.art)
    transcript=load(a.transcript) if a.transcript else None
    if a.transcript and not isinstance(transcript,list):ap.error("转写文件须为分句数组")
    if action in ("review","preview") and (out/"edition.json").is_file():
        out=out/"inspection"
    if action in ("render","deliver"):
        # Build next to the current edition. A failed synthesis or encoder does
        # not replace any of the creator's last good files.
        out.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out) as td:
            tmp=Path(td)
            produce(a,tmp,spec,raw,directory,transcript,views,poster)
            files=[f for f in tmp.rglob("*") if f.is_file()]
            for f in sorted(files,key=lambda f:f.name=="edition.json"):
                dest=out/f.relative_to(tmp)
                dest.parent.mkdir(exist_ok=True,parents=True)
                f.replace(dest)
            for name in ("words.json","mix.json","dry.wav","project.zip","project.lightpath"):
                if not any(f.name==name for f in files) and (out/name).is_file():
                    # Do not delete a previous edition or custom transcriptions.
                    prev=out/"previous"
                    prev.mkdir(exist_ok=True)
                    (out/name).replace(prev/name)
        print("完成",out/"episode.mp4")
        if action=="deliver":print("工程",out/"project.lightpath")
        return
    produce(a,out,spec,raw,directory,transcript,views,poster)

def produce(a,out,spec,raw,directory,transcript,views,poster):
    action=a.action
    track=voice.build(spec,directory,out,a.rough,asr=a.asr,transcript=transcript)
    identity.mix(out,track,spec,audition=bool(a.scene or a.rough))
    review(out,spec,track,views,alignment="asr" if a.asr else "import" if a.transcript else "off",scene=a.scene)
    direction.storyboards(sys.modules[__name__],out,spec,track,views)
    print(out)
    if action=="review":return
    movie(out,spec,track,views,a.seconds if action=="preview" else None,a.height or (720 if action=="preview" else 1080))
    if action!="preview":
        delivery.notes(out,spec,track)
        delivery.covers(out,spec,poster)
        delivery.seal(directory,out,spec,raw,a.art)
    if action=="deliver":
        delivery.package(directory,out,spec,raw,a.art)
if __name__=="__main__":
    try:main()
    except (ValueError,KeyError,FileNotFoundError,FileExistsError,RuntimeError) as err:
        raise SystemExit("光迹科普 · "+str(err)) from err
