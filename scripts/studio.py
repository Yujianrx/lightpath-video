"""光迹科普 · standalone, deterministic video assembly after narration is fixed."""
from pathlib import Path
import sys,os,shutil,subprocess
sys.dont_write_bytecode=True
from prepare import PYTHON, voice_ready, ENGINE, WEIGHTS
if __name__=="__main__" and PYTHON.is_file() and Path(sys.executable).resolve()!=PYTHON.resolve():
    raise SystemExit(subprocess.call([str(PYTHON),str(Path(__file__).resolve()),*sys.argv[1:]]))
import math,json,argparse,re,importlib.util
import skia as sk
import ink,diagrams,voice
from ink import sat,ease,measure

ROOT=Path(__file__).resolve().parents[1]

def check(spec,functions):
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

def render_frame(surface,w,h,back,spec,track,index,n,functions):
    c=surface.getCanvas()
    c.save();c.scale(w/1920,h/1080)
    d=ink.Brush(c,spec.get("accent",ink.VIOLET));st=ink.Stage(d,track,index,n)
    back.draw(d,n/30)
    cfg=spec["scenes"][index]
    x,y,k=cfg.get("camera",(960,505,1.027))
    scale=1+(k-1)*ease(st.u)
    op=min(ease(st.t/.2) if index else 1,ease((st.len-st.t)/.19) if index<len(track["panels"])-1 else 1)
    with d.pose(x,y+22*(1-ease(st.t/.42)),scale,opacity=op):
        c.translate(-x,-y)
        functions[st.part["view"]](d,st,cfg)
    if index and track["panels"][index-1]["chapter"]!=st.part["chapter"] and st.t<.52:
        q=ease(st.t/.52);u=100+q*1720
        d.glow(u,997,98,d.key,.52);d.star(u,997,21,ink.SEA,1-q)
    ink.chrome(d,st,spec)
    c.restore()

def review(out,spec,track,functions):
    w,h=800,450
    data,screen=ink.sheet(w,h)
    back=ink.Background(w,h,spec.get("accent",ink.VIOLET))
    snaps=out/"shots";snaps.mkdir(exist_ok=True)
    for i,part in enumerate(track["panels"]):
        line=part["lines"][-1];n=round((line["start"]+line["end"])*.5)
        render_frame(screen,w,h,back,spec,track,i,n,functions)
        screen.makeImageSnapshot().save(str(snaps/f"{i+1:02d}.png"),sk.kPNG)
    cues=[c for p in track["panels"] for c in p["lines"]]
    issues=[c["text"] for c in cues if len(c["text"])*30/(c["end"]-c["start"])>8.5]
    widths=[]
    for i,ch in enumerate(track["chapters"]):
        end=track["chapters"][i+1]["start"] if i+1<len(track["chapters"]) else track["frames"]
        if (end-ch["start"])*1752/track["frames"]-17<measure(ch["name"],21):widths.append(ch["name"])
    if widths: raise ValueError(f"底部章节名过宽，请缩短或合并章节。{widths}")
    report={"seconds":track["frames"]/30,"chapters":len(track["chapters"]),"shots":len(track["panels"]),"captions":len(cues),"review_fast_captions":issues,
            "narration":sorted({c["source"] for c in cues}),"sources":spec.get("sources",[]),"assumptions":spec.get("assumptions",[])}
    (out/"review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    if issues: print("建议复听语速较快的句子",issues)

def movie(out,spec,track,functions,length,height):
    width=height*16//9
    count=track["frames"]
    if length: count=min(count,round(length*30))
    name="preview" if length else "episode"
    path=out/(name+".mp4")
    pending=out/(name+".partial.mp4")
    voice.meta(out/"chapters.ffmeta",track,count)
    frame,surf=ink.sheet(width,height);bk=ink.Background(width,height,spec.get("accent",ink.VIOLET))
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
            if n>=track["panels"][cur]["end"]:cur+=1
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
    ap.add_argument("action",choices=["new","check","review","preview","render","doctor"])
    ap.add_argument("project",nargs="?",type=Path)
    ap.add_argument("--seconds",type=float,default=30)
    ap.add_argument("--height",type=int,choices=[540,720,1080,1440,2160])
    ap.add_argument("--rough",action="store_true",help="无声估时，只用于排练")
    ap.add_argument("--art",action="store_true",help="执行本工程经过确认的本地 art.py")
    ap.add_argument("--sample",nargs="?",const="coffee",choices=["coffee","team"],help="带定制图解的咖啡促销或客服工单案例")
    a=ap.parse_args()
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
    views=dict(diagrams.VIEWS)
    if a.art:
        file=directory/"art.py"
        if not file.is_file(): raise FileNotFoundError(file)
        plug=importlib.util.spec_from_file_location("episode_art",file)
        mod=importlib.util.module_from_spec(plug);plug.loader.exec_module(mod)
        views.update(mod.VIEWS)
        if hasattr(mod,"validate"):mod.validate(spec)
    check(spec,views)
    if a.action=="check": print("OK",spec["title"]);return
    out=directory/("rough" if a.rough else "render")
    track=voice.build(spec,directory,out,a.rough)
    review(out,spec,track,views)
    if a.action=="review":return
    movie(out,spec,track,views,a.seconds if a.action=="preview" else None,a.height or (720 if a.action=="preview" else 1080))
if __name__=="__main__":main()
