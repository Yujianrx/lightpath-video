"""Plan silent opening trials without trimming or altering production audio."""
import copy
import json
import subprocess
from pathlib import Path

import numpy as np
import skia
import ink
import voice
import casebook

def choose(spec, index):
    if not spec.get("scenes"):raise ValueError("缺少镜头")
    choices=spec["scenes"][0].get("alternatives",[])
    if not choices and index==1:return spec
    if not 1<=index<=len(choices):raise ValueError("未定义对应的开场方案")
    alt=choices[index-1]
    if not isinstance(alt,dict) or set(alt)&{"lines","chapter","alternatives"}:
        raise ValueError("开场方案仅修改画面，不更换台词和章节")
    scene={**spec["scenes"][0],**alt}
    return {**spec,"scenes":[scene,*spec["scenes"][1:]]}

def storyboards(studio,out,spec,track,views):
    """Actual frame samples, before / at / after visual beats, with no audio changes."""
    w,h=studio.dimensions(spec,360)
    _,canvas=ink.sheet(w,h)
    back=studio.background(w,h,spec)
    folder=out/"beats"
    folder.mkdir(exist_ok=True)
    report=[]
    for ix,p in enumerate(track["panels"]):
        for j,c in enumerate(p["lines"]):
            if not ("hit" in c or j==0):continue
            n=c.get("hit",c["start"])
            samples=[max(p["start"],n-6),n,min(p["end"]-1,n+15)]
            sheet=skia.Surface(w*3,h)
            for k,f in enumerate(samples):
                studio.render_frame(canvas,w,h,back,spec,track,ix,f,views)
                sheet.getCanvas().drawImage(canvas.makeImageSnapshot(),k*w,0)
            file=f"{ix+1:02d}-{j+1:02d}.png"
            sheet.makeImageSnapshot().save(str(folder/file),skia.kPNG)
            report.append(dict(scene=ix+1,line=j+1,frames=samples,image=file,
                               basis=c.get("hit_source","line"),text=c["text"]))
    casebook.save(folder/"index.json",report)

def clip(studio,file,spec,track,views,segments,height):
    width,height=studio.dimensions(spec,height)
    arr,canvas=ink.sheet(width,height)
    back=studio.background(width,height,spec)
    tmp=file.with_suffix(".partial.mp4")
    args=["ffmpeg","-v","error","-y","-f","rawvideo","-pixel_format","bgra",
          "-video_size",f"{width}x{height}","-framerate","30","-i","pipe:0","-an","-c:v","libx264",
          "-threads","4","-crf","17","-preset","veryfast","-pix_fmt","yuv420p","-movflags","+faststart",str(tmp)]
    count=0
    proc=subprocess.Popen(args,stdin=subprocess.PIPE)
    try:
        for i,first,last,size in segments:
            for n in np.linspace(first,last,size).round().astype(int):
                studio.render_frame(canvas,width,height,back,spec,track,i,int(n),views)
                proc.stdin.write(memoryview(arr).cast("B"))
                count+=1
    finally:
        try:proc.stdin.close()
        finally:proc.wait()
    if proc.returncode:raise RuntimeError("试演编码失败")
    streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-of","json","-show_streams",str(tmp)]))["streams"]
    if len(streams)!=1 or streams[0]["codec_type"]!="video" or int(streams[0]["nb_frames"])!=count:
        raise RuntimeError("试演帧数或音轨异常")
    tmp.replace(file)

def pilot(studio,directory,out,spec,views,scene,height,hook):
    # Estimate without synthesizing or mixing. Keep full timeline so custom drawings
    # depending on scene index and neighbours see their original inputs.
    spec=copy.deepcopy(spec)
    spec.update(burn=False,brand=False,chime=False,_silent_stage=True)
    n=len(spec["scenes"])
    key=(scene or spec.get("key_scene",min(n,2)))-1
    if not 0<=key<n:raise ValueError("试演镜头超出范围")
    options=spec["scenes"][0].get("alternatives",[])
    candidates=[choose(spec,i+1) for i in range(len(options))] or [spec]
    if not 1<=hook<=len(candidates):raise ValueError("没有该开场方案")
    default=candidates[hook-1]
    for candidate in candidates:studio.check(candidate,views)
    out.mkdir(parents=True,exist_ok=True)
    track=voice.build(default,directory,out/"plan",True)
    first=track["panels"][0]
    main=track["panels"][key]
    def seconds(p):
        return (p["end"]-p["start"])/30
    intro=(0,first["start"],min(first["end"]-1,first["start"]+89),90)
    core=(key,main["start"]+(min(90,(main["end"]-main["start"])//3) if key==0 else 0),
          main["end"]-1,360)
    links=[]
    for ix,candidate in enumerate(candidates):
        name=f"opening-{ix+1}.mp4"
        clip(studio,out/name,candidate,track,views,[intro],height)
        links.append(dict(file=name,view=candidate["scenes"][0]["view"],hook=ix+1))
    # For legacy scripts with no alternate, offer a short cut of the strongest
    # visual from the selected scene instead of inventing second dialogue.
    if not options and key!=0:
        cut=(key,core[1],core[2],90)
        clip(studio,out/"opening-2.mp4",default,track,views,[cut],height)
        links.append(dict(file="opening-2.mp4",view=main["view"],montage=True))
    film=out/"pilot.mp4"
    clip(studio,film,default,track,views,[intro,core],height)
    casebook.save(out/"pilot.json",dict(title=spec["title"],source_digest=spec.get("_source_digest"),data_digest=casebook.digest(spec.get("data",{})),clips=links,selected=hook,
                   at=key+1,frames=450,estimated_scene_seconds=seconds(main),
                   note="无声试演按 3 秒开场和 12 秒推演重采样。正式配音仍按实际句长排演。"))
    print(film)
