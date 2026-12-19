"""Versioned, line-scoped voice auditions. Never edit episode.json or source recordings."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
import tempfile
from uuid import uuid4

import numpy as np

import backends
import quality
import voice


def add_arguments(ap):
    group=ap.add_argument_group("takes 逐句试录")
    group.add_argument("--line",help="句 id 或镜号.句号，从 1 开始，如 2.3")
    group.add_argument("--seed",type=int,help="第一遍试录的随机种子")
    group.add_argument("--from-take",type=int,help="剪尾时指定底稿编号，默认当前选用版")
    action=group.add_mutually_exclusive_group()
    action.add_argument("--generate",type=int,metavar="N",help="用不同种子补录 N 遍")
    action.add_argument("--import-wav",type=Path,help="导入获授权的本地 WAV")
    action.add_argument("--capture",action="store_true",help="保存原配音为一版候选")
    action.add_argument("--audition",action="store_true",help="顺序串联当前文案的候选音频供试听")
    action.add_argument("--select",type=int,metavar="N",help="选用第 N 版")
    action.add_argument("--lock",action="store_true",help="锁定选用版")
    action.add_argument("--unlock",action="store_true",help="解锁选用版")
    action.add_argument("--restore",action="store_true",help="取消选用，恢复工程原配音")
    action.add_argument("--trim-tail",type=float,metavar="SECONDS",help="剪掉句尾指定秒数，另存为新版")


def _lines(spec):
    result={}
    for i,scene in enumerate(spec["scenes"]):
        for j,raw in enumerate(scene["lines"]):
            line=voice.line_info(raw)
            pos=f"{i+1}.{j+1}"
            key=line.get("id",pos)
            if "id" in line and (not isinstance(key,str) or not key.strip()
                    or re.fullmatch(r"\d+\.\d+",key) or any(c in key for c in "\n\r\0")):
                raise ValueError(f"第 {pos} 句 id 须为单行非空字符串，不能使用镜号.句号")
            if key in result:
                raise ValueError(f"重复的句 id {key}")
            result[key]=(i,j,line)
    return result


def _signature(line):
    # Direction changes do not invalidate an approved performance. Copy or role changes do.
    return dict(text=line["text"],read=line.get("read",line["text"]),speaker=line.get("speaker"),
                parts=[part["read"] for part in line.get("parts",[])])


def _inside(root,relative):
    path=(root/relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("试录文件必须在工程内")
    return path


def _load(root):
    path=_inside(root,"takes/index.json")
    if not path.exists():return {}
    index=json.loads(path.read_text(encoding="utf-8-sig"))
    if index.get("version")!=1 or not isinstance(index.get("lines"),dict):
        raise ValueError("不支持的 takes/index.json 版本")
    return index["lines"]


def _save(root,rows):
    path=_inside(root,"takes/index.json")
    path.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,encoding="utf8",delete=False) as out:
        json.dump(dict(version=1,lines=rows),out,indent=2,ensure_ascii=False,allow_nan=False)
    Path(out.name).replace(path)


def _get(row,number,line):
    entry=next((e for e in row["versions"] if e["number"]==number),None)
    if type(number)!=int or not entry:
        raise ValueError("请指定已有的试录编号")
    if entry["script"]!=_signature(line):
        raise ValueError("字幕、读法或角色已改变，请重新试录并选用，或用 --restore 恢复原配音")
    return entry


def _verified(root,entry):
    file=entry["file"]
    if not re.fullmatch(r"takes/[0-9a-f]{32}\.wav",file):
        raise ValueError("试录文件名无效")
    path=_inside(root,file)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=entry["sha256"]:
        raise ValueError("试录音频内容已改变，请重新导入 "+file)
    return path


def _check_sync(line,samples):
    sync=line.get("sync")
    if type(sync) in (int,float) and sync>=samples/voice.HZ:
        raise ValueError("sync 超出本次录音时长，请先复核并调整落点")


def apply(directory,spec):
    """Resolve before slicing scenes. Keep the template and delivery settings on disk."""
    rows=_load(directory)
    result=deepcopy(spec)
    lines=_lines(result)
    for key,(i,j,line) in lines.items():
        if "selected_take" in line:
            take=line["selected_take"]
            if take["script"]!=_signature(line) or line.get("audio")!=take["file"]:
                raise ValueError(f"{key} 的定稿与当前台词不一致，请移除 audio 和 selected_take 再录制")
            _verified(directory,take)
        row=rows.get(key)
        if not row or not row.get("selected"):continue
        # A previous automatic repair belongs only to that reading. A new
        # line or imported recording must not be masked by the old repair.
        automatic=next((e for e in row["versions"] if e["number"]==row["selected"]
                        and e.get("auto_review")=="retry" and not e.get("approved")),None)
        if automatic and not row.get("locked") and not line.get("selected_take"):
            if line.get("audio") or automatic["script"]!=_signature(line):continue
        try:
            entry=_get(row,row["selected"],line)
            _verified(directory,entry)
            _check_sync(line,entry["samples"])
        except (ValueError,FileNotFoundError) as err:
            raise ValueError(f"试录 --line {key} 第 {row['selected']} 版不可用。{err}") from err
        # line_info already expanded delivery's pause. Keep that edit and the sync key.
        line={**line,"audio":entry["file"],"selected_take":dict(entry,locked=row["locked"])}
        line.pop("delivery",None)
        result["scenes"][i]["lines"][j]=line
    return result


def selected_files(directory,spec):
    return [Path(line["audio"]) for i,j,line in _lines(apply(directory,spec)).values()
            if line.get("selected_take")]


def manifest(directory,spec):
    """Keep approved versions and their original numbering, omitting alternate recordings."""
    rows={}
    for key,(_,_,line) in _lines(apply(directory,spec)).items():
        if line.get("selected_take"):
            entry=dict(line["selected_take"])
            rows[key]=dict(selected=entry["number"],locked=entry.pop("locked"),versions=[entry])
    return dict(version=1,lines=rows)


def _store(directory,rows,key,line,source,samples,spans,warnings,**details):
    row=rows[key]
    name="takes/"+uuid4().hex+".wav"
    path=_inside(directory,name)
    path.parent.mkdir(exist_ok=True)
    voice.save_wave(path,samples)
    flags=list(dict.fromkeys(warnings+quality.diagnostics(samples,voice.HZ)))
    entry=dict(number=max((e["number"] for e in row["versions"]),default=0)+1,source=source,file=name,samples=len(samples),
               sha256=hashlib.sha256(path.read_bytes()).hexdigest(),script=_signature(line),
               spans=spans,warnings=flags,**details)
    row["versions"].append(entry)
    # Persist each completed candidate, including when a later synthesis fails.
    _save(directory,rows)


def _generate(a,directory,spec,rows,key,item):
    i,j,line=item
    if a.capture and line.get("audio"):
        fp=_inside(directory,line["audio"])
        if line.get("selected_take"):
            entry=line["selected_take"]
            samples=voice.read_pcm(_verified(directory,entry))
            return _store(directory,rows,key,line,"原配音",samples,entry["spans"],entry["warnings"])
        return _import(directory,rows,key,line,fp,"原配音")
    # A fresh take always uses the original direction/read, even for an audio override.
    clean={k:v for k,v in line.items() if k not in ("audio","selected_take")}
    focus={**spec,"scenes":[dict(chapter=spec["scenes"][i]["chapter"],lines=[clean])]}
    plan=voice.plan_delivery(focus)
    profile=voice.profiles(spec)[line.get("speaker")]
    engine=backends.engine(profile)
    seed=int(profile.get("voice_seed",2026))
    count=1 if a.capture else a.generate
    if not 1<=count<=20:raise ValueError("--generate 可试录 1 到 20 遍")
    if not a.capture:
        used=[e["seed"] for e in rows[key]["versions"] if "seed" in e and e["script"]==_signature(line)]
        seed=a.seed if a.seed is not None else (max([seed,*used])+1)%2147483647
    if not 0<=seed or seed+count>2147483647:raise ValueError("试录 seed 超出范围")
    cache=_inside(directory,".voice-cache")
    cache.mkdir(exist_ok=True)
    for k in range(count):
        files=voice.synthesize(profile,directory,cache,plan,take_seed=seed+k)
        samples,spans,flags=voice.assemble(plan[0,0],files)
        _store(directory,rows,key,line,engine,samples,spans,flags,seed=seed+k)


def _import(directory,rows,key,line,fp,source):
    if not fp.is_file():raise FileNotFoundError(fp)
    samples,flags=voice.recording(fp.resolve(),wav_only=source=="导入")
    spans=[(line.get("read",line["text"]),0,len(samples)/voice.HZ)]
    _store(directory,rows,key,line,source,samples,spans,flags)


def _trim(a,directory,rows,key,line):
    row=rows[key]
    origin=row["selected"] if a.from_take is None else a.from_take
    entry=_get(row,origin,line)
    samples=voice.read_pcm(_verified(directory,entry))
    seconds=a.trim_tail
    if not math.isfinite(seconds) or not 0<seconds<len(samples)/voice.HZ:
        raise ValueError("--trim-tail 应为小于本句长度的正秒数")
    cut=round(seconds*voice.HZ)
    if not cut or len(samples)-cut<voice.HZ//8:raise ValueError("剪尾后录音过短或裁剪小于一个采样点")
    samples=samples[:-cut].copy()
    _check_sync(line,len(samples))
    spans=deepcopy(entry["spans"])
    text,start,duration=spans[-1]
    remaining=len(samples)/voice.HZ-start
    if remaining<=0:raise ValueError("剪尾会删掉最后一个朗读分段")
    spans[-1]=(text,start,min(duration,remaining))
    samples[-220:]*=np.linspace(1,0,220)
    _store(directory,rows,key,line,"剪尾",samples,spans,[],parent=origin,trim_tail=seconds)


def _audition(directory,row,key,line):
    parts=[]; track=[]; cursor=0
    for entry in row["versions"]:
        if entry["script"]!=_signature(line):continue
        samples=voice.read_pcm(_verified(directory,entry))
        track.append(dict(number=entry["number"],start=cursor/voice.HZ,
                          duration=len(samples)/voice.HZ,warnings=entry["warnings"]))
        parts.extend((samples,np.zeros(voice.HZ//2,np.float32)))
        cursor+=len(samples)+voice.HZ//2
    if not parts:raise ValueError("当前文案暂无试录")
    stem=hashlib.sha256(key.encode()).hexdigest()[:16]
    path=_inside(directory,f"audition/takes/{stem}.wav")
    path.parent.mkdir(parents=True,exist_ok=True)
    voice.save_wave(path,np.concatenate(parts[:-1]))
    data=dict(line=key,text=line["text"],takes=track)
    _inside(directory,f"audition/takes/{stem}.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    print(path)
    return path


def _list(key,row,line):
    state="已锁定" if row["locked"] else ""
    print(key,line["text"],state)
    for entry in row["versions"]:
        status="选用" if row["selected"]==entry["number"] else ""
        if entry["script"]!=_signature(line):status+=" 旧稿"
        print(f"  {entry['number']}  {entry['source']}  {entry['samples']/voice.HZ:.2f}s",
              status,"、".join(entry["warnings"]),entry["file"])


def run(a,directory,spec):
    if a.from_take is not None and a.trim_tail is None:raise ValueError("--from-take 请与 --trim-tail 一起用")
    if a.seed is not None and a.generate is None:raise ValueError("--seed 请与 --generate 一起用")
    lines=_lines(spec)
    rows=_load(directory)
    if a.line is None:
        if (a.generate is not None or a.import_wav or a.capture or a.audition or a.select is not None
                or a.lock or a.unlock or a.restore or a.trim_tail is not None):
            raise ValueError("请用 --line 指定一句")
        for key,(i,j,line) in lines.items():
            print(f"{i+1}.{j+1}",end=" ")
            _list(key,rows.get(key,dict(versions=[],locked=False)),line)
        return
    by_position={f"{i+1}.{j+1}":k for k,(i,j,line) in lines.items()}
    key=by_position.get(a.line,a.line)
    if key not in lines:raise ValueError("找不到该句，请检查 --line "+key)
    line=lines[key][2]
    row=rows.setdefault(key,dict(versions=[],selected=None,locked=False))
    if a.generate is not None or a.capture:
        _generate(a,directory,spec,rows,key,lines[key])
    elif a.import_wav:
        _import(directory,rows,key,line,a.import_wav,"导入")
    elif a.trim_tail is not None:
        _trim(a,directory,rows,key,line)
    elif a.audition:
        return _audition(directory,row,key,line)
    elif a.select is not None or a.lock or a.unlock or a.restore:
        if row["locked"] and (a.restore or a.select is not None):
            raise ValueError("该句已锁定，请先 --unlock")
        if a.select is not None or a.lock:
            number=a.select if a.select is not None else row["selected"]
            entry=_get(row,number,line)
            _verified(directory,entry)
            _check_sync(line,entry["samples"])
            if entry.get("auto_review"):entry["approved"]=True
            row.update(selected=number,locked=a.lock)
        elif a.restore:
            row.update(selected=None)
        elif a.unlock:
            row.update(locked=False)
        _save(directory,rows)
    _list(key,row,line)
