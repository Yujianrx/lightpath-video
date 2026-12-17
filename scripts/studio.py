"""光迹科普 · standalone, deterministic video assembly after narration is fixed."""
from pathlib import Path
import sys,os,shutil,subprocess
sys.dont_write_bytecode=True
from prepare import PYTHON, voice_ready, ENGINE, WEIGHTS
if __name__=="__main__" and PYTHON.is_file() and Path(sys.executable).resolve()!=PYTHON.resolve():
    raise SystemExit(subprocess.call([str(PYTHON),str(Path(__file__).resolve()),*sys.argv[1:]]))
import math,json,argparse,re,importlib.util
import skia as sk
import ink,diagrams,voice,themes
import backends,branding,portrait
from ink import sat,ease,measure

ROOT=Path(__file__).resolve().parents[1]

def check(spec,functions):
    themes.get_theme(spec.get("theme","classic"))
    backends.engine(spec)
    branding.options(spec)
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
    voice.plan_delivery(spec)

def background(w,h,spec):
    name=spec.get("theme","classic")
    return ink.Background(w,h,spec.get("accent",themes.get_theme(name).accent),name)

def render_frame(surface,w,h,back,spec,track,index,n,functions):
    c=surface.getCanvas()
    c.save();c.scale(w/back.vw,h/back.vh)
    d=ink.Brush(c,back.key,back.theme)
    back.draw(d,n/30)
    if "brand" in track and (n<track["panels"][0]["start"] or n>=track["panels"][-1]["end"]):
        branding.draw(d,track["brand"],h>w,n,track["frames"])
        c.restore()
        return
    st=ink.Stage(d,track,index,n)
    cfg=spec["scenes"][index]
    x,y,k=cfg.get("camera",(960,505,1.027))
    scale=1+(k-1)*ease(st.u)
    op=min(ease(st.t/.2) if index else 1,ease((st.len-st.t)/.19) if index<len(track["panels"])-1 else 1)
    if h>w:
        with d.pose(opacity=op):
            fn=functions.get(("portrait",cfg["view"]))
            if fn: fn(d,st,cfg)
            else: portrait.custom(d,st,cfg,functions[cfg["view"]])
        portrait.chrome(d,st,spec)
        c.restore()
        return
    with d.pose(x,y+22*(1-ease(st.t/.42)),scale,opacity=op):
        c.translate(-x,-y)
        functions[st.part["view"]](d,st,cfg)
    if index and track["panels"][index-1]["chapter"]!=st.part["chapter"] and st.t<.52:
        q=ease(st.t/.52);u=100+q*1720
        d.glow(u,997,98,d.key,.52);d.star(u,997,21,ink.SEA,1-q)
    ink.chrome(d,st,spec)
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
    for i,part in enumerate(track["panels"]):
        line=part["lines"][-1];n=round((line["start"]+line["end"])*.5)
        if "hit" in line:
            n=min(part["end"]-1,max(n,line["hit"]+14))
        render_frame(screen,w,h,back,spec,track,i,n,functions)
        screen.makeImageSnapshot().save(str(snaps/f"{i+1:02d}.png"),sk.kPNG)
    cues=[c for p in track["panels"] for c in p["lines"]]
    issues=[c["text"] for c in cues if len(c["text"])*30/(c["end"]-c["start"])>8.5]
    widths=[]
    for i,ch in enumerate(track["chapters"]):
        end=track["chapters"][i+1]["start"] if i+1<len(track["chapters"]) else track["frames"]
        if (end-ch["start"])*1752/track["frames"]-17<measure(ch["name"],21):widths.append(ch["name"])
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
    
def main():
    ap=argparse.ArgumentParser(description="光迹科普")
    ap.add_argument("action",choices=["new","check","review","preview","render","doctor","engines"])
    ap.add_argument("project",nargs="?",type=Path)
    ap.add_argument("--seconds",type=float,default=30)
    ap.add_argument("--height",type=int,choices=[540,720,1080,1440,2160])
    ap.add_argument("--rough",action="store_true",help="无声估时，只用于排练")
    ap.add_argument("--art",action="store_true",help="执行本工程经过确认的本地 art.py")
    ap.add_argument("--sample",nargs="?",const="coffee",choices=["coffee","team","counter"],help="咖啡促销、客服工单或咖啡短片")
    ap.add_argument("--scene",type=int,help="仅 review 时，单独试听第几个镜头，从 1 开始")
    ap.add_argument("--theme",choices=list(themes.THEMES),help="临时试色，覆盖工程的主题和强调色")
    ap.add_argument("--aspect",choices=["16:9","9:16"],help="画幅；--height 对应短边像素")
    ap.add_argument("--engine",choices=list(backends.ENGINES),help="指定配音预设，优先于工程配置")
    ap.add_argument("--brand",action="store_true",help="启用栏目片头与片尾")
    source=ap.add_mutually_exclusive_group()
    source.add_argument("--asr",action="store_true",help="在本地独立环境分句转写复核")
    source.add_argument("--transcript",type=Path,help="已有分句词时间戳 JSON")
    a=ap.parse_args()
    if (a.asr or a.transcript) and (a.action not in ("review","preview","render") or a.rough):
        ap.error("转写复核需要正式 review、preview 或 render")
    if a.action=="engines":
        for key,profile in backends.ENGINES.items():
            print(key,profile["model"],profile.get("python",""),profile.get("path",""))
        return
    if a.scene is not None and a.action!="review": ap.error("--scene 仅用于 review")
    if a.theme and a.action in ("new","doctor"): ap.error("--theme 用于 check、review、preview 或 render")
    if a.action=="doctor":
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
    if a.action=="new":
        if directory.exists() and any(directory.iterdir()):raise FileExistsError("新工程目录必须为空")
        source=ROOT/"assets"/(a.sample or "starter")
        shutil.copytree(source,directory,dirs_exist_ok=True)
        print(directory); return
    if a.rough and a.action=="render":ap.error("--rough 只用于 review 和 preview")
    if a.seconds<=0 or not math.isfinite(a.seconds):ap.error("--seconds 应为正数")
    spec=json.loads((directory/"episode.json").read_text(encoding="utf-8-sig"))
    if a.aspect:spec["aspect"]=a.aspect
    if a.engine:spec["voice_engine"]=a.engine
    if a.brand and not spec.get("brand"):spec["brand"]=True
    if a.theme:
        spec["theme"]=a.theme
        spec.pop("accent",None)
    views=dict(diagrams.VIEWS)
    views.update({("portrait",k):fn for k,fn in portrait.VIEWS.items()})
    if a.art:
        file=directory/"art.py"
        if not file.is_file(): raise FileNotFoundError(file)
        plug=importlib.util.spec_from_file_location("episode_art",file)
        mod=importlib.util.module_from_spec(plug);plug.loader.exec_module(mod)
        views.update(mod.VIEWS)
        for k in mod.VIEWS:views.pop(("portrait",k),None)
        views.update({("portrait",k):fn for k,fn in getattr(mod,"PORTRAIT_VIEWS",{}).items()})
        if hasattr(mod,"validate"):mod.validate(spec)
    check(spec,views)
    if a.action=="check": print("OK",spec["title"]);return
    dest=directory
    if a.scene is not None:
        if not 1<=a.scene<=len(spec["scenes"]): ap.error("--scene 超出镜头范围")
        # Validate the entire project first. Keep the full-cut audio and timings intact.
        spec={**spec,"scenes":[spec["scenes"][a.scene-1]],"chime":False,"brand":False}
        dest=directory/"audition"/f"{a.scene:02d}"
    engine=backends.engine(spec)
    if engine!="voxcpm2":dest=dest/engine
    if spec.get("aspect")=="9:16":dest=dest/"portrait"
    out=dest/("rough" if a.rough else "render")
    transcript=None
    if a.transcript:
        transcript=json.loads(a.transcript.read_text(encoding="utf-8-sig"))
        if not isinstance(transcript,list):ap.error("转写文件须为分句数组")
    track=voice.build(spec,directory,out,a.rough,asr=a.asr,transcript=transcript)
    review(out,spec,track,views,alignment="asr" if a.asr else "import" if a.transcript else "off",scene=a.scene)
    print(out)
    if a.action=="review":return
    movie(out,spec,track,views,a.seconds if a.action=="preview" else None,a.height or (720 if a.action=="preview" else 1080))
if __name__=="__main__":main()
