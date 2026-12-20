"""Try a different opening with whole line IDs. Never alter the project or published cut."""
from copy import deepcopy
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import casebook
import identity
import voice


def select(track,order):
    if (not isinstance(order,list) or not 2<=len(order)<=8 or
            any(not isinstance(k,str) or not k.strip() for k in order) or len(set(order))!=len(order)):
        raise ValueError("try_order 请按播放顺序给出 2 到 8 个不同的台词 id。")
    if track["fps"]!=30:raise ValueError("试剪需要光迹 30 fps 的时间轴。")
    rows=[c for p in track["panels"] for c in p["lines"]]
    ids=[c.get("id") for c in rows]
    pieces=[]
    for k in order:
        if ids.count(k)!=1:raise ValueError("试剪找不到唯一台词 "+k)
        i=ids.index(k)
        c=rows[i]
        prev=rows[i-1]["end"] if i else 0
        nxt=rows[i+1]["start"] if i+1<len(rows) else track["panels"][-1]["end"]
        a,b=max(prev,c["start"]-1),min(nxt,c["end"]+3)
        if not 0<=a<=c["start"]<c["end"]<=b<=track["frames"]:
            raise ValueError("台词交叠，不能按整句试剪。")
        pieces.append((a,b,c))
    if sum(b-a for a,b,_ in pieces)>450:raise ValueError("试剪超过 15 秒，请减少台词。")
    return pieces


def make(render,track,spec,order,checks):
    """Reuse the voiced performance, reset the music bed and keep every word in sync."""
    render,checks=Path(render),Path(checks)
    pieces=select(track,order)
    src=render/"dry.wav"
    if not src.is_file():
        if (render/"mix.json").is_file():raise ValueError("没有原始干声，不能无缝调整配乐。")
        src=render/"voice.wav"
    samples=voice.read_pcm(src)
    if len(samples)!=track["frames"]*voice.STRIDE:raise ValueError("试剪的原声与时间轴长度不符。")
    cues,parts,filters,shots=[],[],[],[]
    cursor=0
    for i,(a,b,original) in enumerate(pieces):
        c=deepcopy(original)
        for key in ("start","end","hit"):
            if key in c:c[key]+=cursor-a
        for mark in (c.get("beats") or {}).values():mark["frame"]+=cursor-a
        cues.append(c)
        chunk=samples[a*voice.STRIDE:b*voice.STRIDE].copy()
        ramp=np.linspace(0,1,min(110,len(chunk)//2),dtype=np.float32)
        chunk[:len(ramp)]*=ramp
        chunk[-len(ramp):]*=ramp[::-1]
        parts.append(chunk)
        shots.append(dict(id=c["id"],from_frame=a,to_frame=b,start=cursor))
        cursor+=b-a
        filters.append(f"[0:v]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[v{i}]")
    clip=dict(fps=30,frames=cursor,panels=[dict(start=0,end=cursor,lines=cues)])
    # Rebuild the bed; original line-specific sound effects may depend on the old shot.
    cfg={k:v for k,v in spec.get("_identity",{}).items() if k in ("music","open_sound")}
    mix_spec=dict(_identity=cfg,scenes=[dict(lines=[c['text'] for c in cues])])
    checks.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=checks) as tmp:
        stage=Path(tmp)
        voice.save_wave(stage/"voice.wav",np.concatenate(parts))
        identity.mix(stage,clip,mix_spec)
        chain=";".join(filters)+";"+"".join(f"[v{i}]" for i in range(len(parts)))
        chain+=f"concat=n={len(parts)}:v=1:a=0,fps=30[out]"
        dest=stage/"trial.mp4"
        subprocess.run(["ffmpeg","-nostdin","-v","error","-protocol_whitelist","file,pipe",
                        "-i",str(render/"episode.mp4"),"-i",str(stage/"voice.wav"),
                        "-filter_complex",chain,"-map","[out]","-map","1:a","-map_chapters","-1",
                        "-map_metadata","-1","-c:v","libx264",
                        "-threads","4","-preset","veryfast","-crf","16","-pix_fmt","yuv420p",
                        "-c:a","aac","-b:a","192k","-movflags","+faststart",str(dest)],
                       check=True,timeout=240)
        dest.replace(checks/"trial.mp4")
    casebook.save(checks/"trial-timing.json",clip)
    return dict(file="trial.mp4",seconds=round(cursor/30,3),shots=shots,
                review="只作内部试剪。核对新顺序的因果、口型、道具和内嵌字幕。原有进度条可能跳动，单句音效未重排。")
