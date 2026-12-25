"""Standalone cover composition, production notes and portable project export."""
from pathlib import Path
import hashlib
import json
import math
import os
import re
import shutil
import tempfile
import zipfile
import skia
import ink
import casebook
import identity
import mechanisms
import takes
import voice

ROOT=Path(__file__).resolve().parents[1]

def title_lines(title):
    if len(title)<=8:return [title]
    i=min(range(1,len(title)),key=lambda k:abs(k-len(title)/2)-(2.5 if title[k-1] in "，。？ " else 0))
    return [title[:i].rstrip("， "),title[i:].strip()]

def poster(spec,target,vertical,custom=None):
    w,h=(1080,1920) if vertical else (1920,1440)
    opts=spec.get("cover",{})
    cfg=opts.get("portrait" if vertical else "landscape",{})
    opts={**opts,**cfg}
    lines=opts.get("lines") or title_lines(spec["title"])
    if not isinstance(lines,list) or not 1<=len(lines)<=4 or not all(isinstance(t,str) and t.strip() and "\n" not in t for t in lines):
        raise ValueError("cover.lines 请给 1 到 4 行标题")
    hi=opts.get("highlight",len(lines)-1)
    if type(hi)!=int or not 0<=hi<len(lines):raise ValueError("cover.highlight 从零开始，需落在标题行内")
    kind=opts.get("kind","mark")
    name=spec.get("theme","classic")
    surf=skia.Surface(w,h)
    canvas=surf.getCanvas()
    d=ink.Brush(canvas,spec.get("accent",ink.themes.get_theme(name).accent),name)
    p=d.palette
    canvas.clear(ink.color(p.background))
    x,y,size=(540,1306,806) if vertical else (1395,746,803)
    d.glow(x,y,size*.95,p.glow,.86)
    d.glow(86,h-172,985,p.shadow,.83)
    with d.pose(x,y,1,-15):
        for i in range(3):
            d.oval(0,0,size*(.56+i*.062),size*(.32+i*.064),p.highlight,.43-i*.12,2)
        for i in range(17):
            a=i*2.395
            d.star(size*.58*math.cos(a),size*.435*math.sin(a),[7,12,19,9][i%4],p.paper,.7)
    for i in range(17):
        for j in range(19):
            d.disc(w-10-i*20,h-10-j*20,3.6,p.highlight,.35*max(0,1-(i+j)/26))
    if custom:custom(d,spec,x,y,size)
    elif kind=="cafe":
        import cafestory
        cafestory.cover(d,x,y,size)
    elif kind in ("members","launch"):mechanisms.emblem(d,kind,x,y,size,.83)
    elif kind=="margin":
        import unitmargin
        unitmargin.emblem(d,kind,x,y,size,.83)
    elif kind=="host":
        import characters
        characters.emblem(d,spec,x,y,size,.83)
    elif kind=="training":
        import training
        training.emblem(d,kind,x,y,size,.83)
    else:
        with d.pose(x,y,1,-9):
            for i in range(3):
                top=138-i*161
                d.grad(-296+i*198,top-112,157,230-top,p.highlight if i!=2 else p.increase,d.key,32,vertical=True)
            pts=[(-283,-52),(-112,-190),(60,-142),(294,-327)]
            d.poly(pts,p.paper,21,1,False)
            d.poly([(304,-337),(200,-315),(285,-232)],p.paper)
            for u,b in pts[:-1]:d.signal(u,b,17,p.paper)
    if not identity.logo(d,spec,w-123,123,120):
        ink.badge(d,w-125,125,1.6,1.24)
    cy=522 if vertical else 717
    cx=540 if vertical else 521
    limit=942 if vertical else 887
    gap=(172 if len(lines)<=3 else 136) if vertical else (205 if len(lines)<=3 else 170)
    for i,line in enumerate(lines):
        col=p.increase if i==hi else p.paper
        s=min(gap*.94,gap*limit/max(1,ink.measure(line,gap)))
        y=cy+(i-(len(lines)-1)/2)*gap
        width=ink.measure(line,s)
        d.txt(cx+4,y+10,line,s,p.glow,"center")
        d.txt(cx,y,line,s,col,"center")
        if i==hi:
            base=y+s*.62
            d.curve([(cx-width*.46,base+7),(cx-width*.23,base-5),
                     (cx+width*.21,base-7),(cx+width*.45,base)],"#FFD379",9)
    surf.makeImageSnapshot().save(str(target),skia.kPNG)

def covers(out,spec,custom=None):
    dest=out/"covers";dest.mkdir(parents=True,exist_ok=True)
    for name,vertical in [("landscape",False),("portrait",True)]:
        poster(spec,dest/(name+".png"),vertical,custom)
    print(dest)

def notes(out,spec,track):
    intro=spec.get("description","")
    rows=["# "+spec["title"],"",intro,"","## 章节",""]
    for c in track["chapters"]:
        rows.append("- "+voice.timestamp(c["start"]).split(",")[0]+"　"+c["name"])
    for name,key in [("案例口径","assumptions"),("资料","sources")]:
        if spec.get(key):
            rows.extend(["","## "+name,""])
            for item in spec[key]:
                if isinstance(item,dict):
                    item=" ".join(str(a) for a in item.values())
                rows.append("- "+str(item))
    rows+=["",spec.get("credit","本片由光迹科普制作，采用合成配音。" if any(not voice.line_info(l).get("audio") for s in spec["scenes"] for l in s["lines"]) else "本片由光迹科普制作。")]
    (out/"description.md").write_text("\n".join(rows).strip()+"\n",encoding="utf8")

def input_files(root,spec,art=False):
    assets=set(identity.files(spec,root))
    for scene in spec["scenes"]:
        for line in scene["lines"]:
            if isinstance(line,dict) and line.get("audio"):assets.add(Path(line["audio"]))
    for raw in [spec,*spec.get("speakers",{}).values()]:
        if raw.get("voice_ref"):assets.add(Path(raw["voice_ref"]))
    if art:
        assets.add(Path("art.py"))
        assets.update(Path(p) for p in spec.get("art_files",[]))
    for rel in sorted(map(Path,assets)):
        src=(root/rel).resolve()
        if rel.anchor or ".." in rel.parts or not src.is_relative_to(root) or not src.is_file():
            raise ValueError("打包素材须为工程内文件 "+str(rel))
        yield rel

def checksum(file):
    with file.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()

def stamp(root,spec,raw,art):
    assets={p.as_posix():checksum(root/p) for p in input_files(root,spec,art)}
    return casebook.digest([raw,assets,takes.manifest(root,spec)])

FINALS=["episode.mp4","voice.wav","timing.json","captions.srt","review.json","description.md",
        "recordings.json","covers/landscape.png","covers/portrait.png"]

def seal(root,out,spec,raw,art):
    memo=dict(revision=stamp(root,spec,raw,art),files={})
    for f in FINALS:
        memo["files"][f]=checksum(out/f)
    casebook.save(out/"edition.json",memo)

def package(root,out,spec,raw,art=False):
    filename=out/"project.zip"
    project=out/"project.lightpath"
    meta=out/"edition.json"
    if not meta.exists():raise ValueError("请先用 render 或 deliver 完整渲染")
    record=json.loads(meta.read_text(encoding="utf8"))
    if record["revision"]!=stamp(root,spec,raw,art) or any(
            checksum(out/f)!=record["files"].get(f) for f in
            FINALS):
        raise ValueError("工程、选录或交付物已变化，请重新 deliver")
    # Both extensions are the very same archive. A ZIP and a .lightpath
    # therefore reopen the same local edits, even if the user renames them.
    with tempfile.TemporaryDirectory(dir=out,prefix=".package-") as temp:
        archive=Path(temp)/filename.name
        second=Path(temp)/project.name
        _archive(archive,root,out,spec,raw,art)
        shutil.copyfile(archive,second)
        archive.replace(filename)
        second.replace(project)
    print(project)
    print(filename)

def _archive(archive,root,out,spec,raw,art):
    seen=set()
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        def put(name,path=None,data=None):
            name=Path(name).as_posix()
            if name.casefold() in seen:return
            seen.add(name.casefold())
            if path is not None:z.write(path,name)
            else:z.writestr(name,data)
        def add_json(name,obj):
            put(name,data=json.dumps(obj,ensure_ascii=False,indent=2)+"\n")
        add_json("episode.json",raw)
        manifest=takes.manifest(root,spec)
        if manifest["lines"]:add_json("takes/index.json",manifest)
        for rel in input_files(root,spec,art):put(rel,root/rel)
        for rel in voice.recording_files(root,out,spec):
            put(rel,root/rel)
        put(".voice-cache/recordings.json",out/"recordings.json")
        for folder in ["scripts","presets"]:
            for f in (ROOT/folder).rglob("*"):
                if folder=="scripts" and f.name in ("desk.py","desk.js","desk.html","desktop.py","codex_bridge.py","film_library.py"):
                    continue
                if f.is_file() and f.suffix in (".py",".json",".js",".html",".css"):
                    put("engine/"+f.relative_to(ROOT).as_posix(),f)
        for f in (ROOT/"assets").iterdir():
            if f.is_file() and f.suffix in (".otf",".ttf",".txt",".wav"):put("engine/assets/"+f.name,f)
        cover=spec.get("cover",{})
        if (any(scene.get("view")=="cafe" for scene in spec.get("scenes",[]))
                or any(cfg.get("kind")=="cafe" for cfg in (cover,cover.get("portrait",{}),cover.get("landscape",{})))):
            put("engine/assets/creamcat.zip",ROOT/"assets/creamcat.zip")
        for f in ["captions.srt","review.json","timing.json","description.md","edition.json","voice.wav",
                  "covers/landscape.png","covers/portrait.png","words.json","dry.wav","mix.json"]:
            if (out/f).exists():put("reference/"+f,out/f)
        put("README.md",data=f"""# {spec['title']}

把这份工程交给 Codex，直接说明修改需求即可续改。原始分镜在 episode.json，reference 中是交付时的参考文件。

打开工程时请使用本机安装的光迹引擎。自动导入读取分镜、素材和已录制的语音，跳过包内脚本。改词后需对应语音模型或自备录音。请保管好含原始素材和录音的工程包。
{"本片含自绘镜头。请让 Codex 先审阅 art.py 和所需素材，再决定是否继续运行。" if art else ""}
""")
