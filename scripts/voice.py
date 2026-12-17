"""One local utterance per caption, retaining the source recording for edits."""
import hashlib
import json
import math
import re
import subprocess
import wave
from pathlib import Path
import numpy as np
import shutil

HZ = 44100
FPS = 30
STRIDE = HZ // FPS

import tempfile
import backends, branding, quality
from prepare import ENGINE, WEIGHTS, MODEL_SHA, RELEASE, voice_ready

DEFAULT_STYLE="三十五岁左右的男声，声音浑厚明亮有磁性，像面对餐饮老板分享经验，普通话，自信热情，口语自然"
def voice_settings(spec, base):
    style=spec.get("voice_style",DEFAULT_STYLE)
    seed=int(spec.get("voice_seed",2026))
    steps=int(spec.get("voice_steps",10))
    ref=spec.get("voice_ref")
    if not isinstance(style,str) or len(style)>300 or any(c in style for c in "()\n\r"):
        raise ValueError("voice_style 请使用一行不含半角括号的音色和语气描述。")
    if not 0<=seed<2147483647 or not 1<=steps<=50:
        raise ValueError("请检查 voice_seed 和 voice_steps")
    if ref:
        ref=(base/ref).resolve()
        if not ref.is_relative_to(base.resolve()) or ref.suffix.lower()!=".wav" or not ref.is_file():
            raise ValueError("voice_ref 必须为本工程内已授权的 WAV 文件。")
    elif "voice_ref" not in spec and "voice_style" not in spec and seed==2026:
        preset=Path(__file__).resolve().parents[1]/"assets"/"voice-energetic.wav"
        if preset.is_file():ref=preset
    return style.strip(),seed,steps,ref

# Resolve the presenter once per episode. Direction is never placed in captions.
CHAPTER_TONES = (
    (("开场","一张看板","引子","开篇"), "开门见山，像提醒眼前的老板抓紧时间，有紧迫感"),
    (("接入","搭建"), "像分享刚验证的好办法，兴奋、自信，节奏轻快"),
    (("口径","对账"), "清晰严谨，稍微放慢，讲清差别"),
    (("决策","调整","行动"), "利落有力，行动感强，节奏稍快"),
    (("外部","竞品","商圈"), "自然生动，带点好奇，像在讲身边的例子"),
    (("安全","权限","隐私"), "认真审慎，放慢提醒，语气坚定"),
    (("收尾","试点","结尾","总结"), "温暖坚定，鼓励行动，干脆收束"),
)

def _direction(text,field,limit=120):
    if not isinstance(text,str) or len(text)>limit or any(c in text for c in "()（）\n\r\0"):
        raise ValueError(f"{field} 请用一行不含括号的文字，最多 {limit} 字")
    return text.strip()

def chapter_tone(spec,name):
    table=spec.get("chapter_emotions",{})
    if name in table:
        return _direction(table[name],"chapter_emotions")
    for keywords,style in CHAPTER_TONES:
        if any(word in name for word in keywords):
            return style
    return ""

def _number(x,field,low,high):
    if isinstance(x,bool) or not isinstance(x,(int,float)) or not low<=x<=high:
        raise ValueError(f"{field} 应为 {low} 至 {high} 的数字")
    return float(x)

def _body(s):
    if not isinstance(s,str) or not re.search(r'\w',s) or any(c in s for c in '\n\r\0'):
        raise ValueError("read 不能为空，且应为单行台词")
    return s.strip()

def _words(s):
    return re.sub(r'[\s，。！？、；：…—,.!?;:“”‘’"《》]', '',s)

def plan_delivery(spec):
    """Return per-caption tuples of (spoken text, emotion, stress, speed, pause).
    The pause belongs to the edit. It must not invalidate synthesized speech.
    """
    _number(spec.get('speed',1.04),'speed',.75,1.4)
    table=spec.get('chapter_emotions',{})
    if not isinstance(table,dict):
        raise ValueError("chapter_emotions 须为以章名为键的对象")
    for name,v in table.items():
        if not isinstance(name,str) or not name.strip():
            raise ValueError("chapter_emotions 需要非空章名")
        _direction(v,'chapter_emotions')
    plan={}
    for i,scene in enumerate(spec["scenes"]):
        tone=chapter_tone(spec,scene["chapter"])
        for j,raw in enumerate(scene["lines"]):
            line=line_info(raw)
            if line.get("audio"):continue
            text=_body(line.get("read",line["text"]))
            emotion=_direction(line.get('emotion',tone),'emotion')
            speed=_number(line.get('speed',spec.get('speed',1.04)),'speed',.75,1.4)
            stress=_direction(line.get("emphasis",""),"emphasis",40)
            parts=line.get("parts",[{"read":text}])
            if not isinstance(parts,list) or not parts or not all(isinstance(p,dict) for p in parts):
                raise ValueError("parts 应是非空分段列表")
            reads=[_body(p.get("read")) for p in parts]
            if _words("".join(reads))!=_words(text):
                raise ValueError("parts 应与整句读法一致，检查漏字或多读。"+text)
            if stress and not any(stress in s for s in reads):
                raise ValueError("emphasis 须为单个分段内实际朗读的词语。"+stress)
            chunks=[]
            for n,(p,s) in enumerate(zip(parts,reads)):
                if set(p)-{"read","pause","speed","emotion","emphasis"}:
                    raise ValueError("parts 只支持 read、pause、speed、emotion、emphasis")
                gap=_number(p.get("pause",0),"parts.pause",0,20)
                if n==len(parts)-1 and gap:
                    raise ValueError("句末停顿请使用整句 pause")
                e=_direction(p.get("emotion",emotion),"emotion")
                h=_direction(p.get("emphasis",stress if stress in s else ""),"emphasis",40)
                if h and h not in s:raise ValueError("emphasis 不在该段的 read 中。"+h)
                rate=_number(p.get('speed',speed),'speed',.75,1.4)
                chunks.append(((s,e,h,rate),gap))
            plan[i,j]=chunks
    return plan

def directed_text(style,request):
    text,emotion,focus,_=request
    prompt="，".join(x.strip("，。 ") for x in (style,emotion,"重读“"+focus+"”" if focus else "") if x)
    if text[-1] not in "，、,；;。！？.!?…":text+="。"
    return f"({prompt}){text}" if prompt else text

def synthesize(spec,base,cache,plan):
    """Plan only uncached lines. Each offline session processes multiple requests."""
    style,seed,steps,reference=voice_settings(spec,base)
    spoken=list(dict.fromkeys(req for chunks in plan.values() for req,gap in chunks))
    if not spoken:return {}
    if backends.engine(spec)!="voxcpm2":
        return backends.optional_voice(spec,cache,spoken,style,seed,reference,convert_generated)
    def make_id(*params):
        return hashlib.sha256(json.dumps(["vox2-direction-1",RELEASE,MODEL_SHA,style,seed,steps,*params],ensure_ascii=False).encode()).hexdigest()
    if reference:
        with reference.open("rb") as r:ref_key=hashlib.file_digest(r,"sha256").hexdigest()
    else:
        ref_key="design"
    result={line:cache/(make_id(ref_key,*line)+".wav") for line in spoken}
    missing=[s for s in spoken if not result[s].is_file()]
    if not missing:return result
    if not voice_ready(): raise FileNotFoundError("VoxCPM2 未安装。请运行 prepare.py --model-only 或使用逐句录音。")
    exe=[str(ENGINE),"--task","tts","--family","voxcpm2","--model",str(WEIGHTS),
         "--backend","cpu","--threads","6","--request-sequence","requests.json",
         "--out-dir","generated","--metrics"]
    print("VoxCPM2 CPU",len(missing),"句待合成",flush=True)
    for off in range(0,len(missing),6):
        todo=missing[off:off+6]
        with tempfile.TemporaryDirectory(dir=cache) as temp:
            stage=Path(temp)
            dest=stage/"generated"
            dest.mkdir()
            if reference:shutil.copyfile(reference,stage/"speaker.wav")
            req=[]
            for k,request in enumerate(todo):
                message={"id":f"s{k}","text":directed_text(style,request),"seed":seed,"num_inference_steps":steps,"max_tokens":200,"guidance_scale":2.0}
                if reference:message["voice_ref"]="speaker.wav"
                req.append(message)
            (stage/"requests.json").write_text(json.dumps(req,ensure_ascii=False),encoding="utf8")
            proc=subprocess.run(exe,cwd=stage,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                timeout=max(600,len(todo)*480))
            log=proc.stdout.decode('utf8',errors='replace')
            if proc.returncode: raise RuntimeError("VoxCPM2 执行失败\n"+log[-2500:])
            for k,request in enumerate(todo):
                wav=dest/f"s{k}.wav"
                if not wav.is_file(): raise RuntimeError("VoxCPM2 未输出配音\n"+log[-2000:])
                duration=convert_generated(wav,request)
                wav.replace(result[request])
                print(f"  {off+k+1}/{len(missing)}  {duration:.2f}s",flush=True)
    return result

def convert_generated(wav,request):
    s,_,_,speed=request
    data=subprocess.check_output(["ffmpeg","-v","error","-i",str(wav),"-ac","1",
        "-af",f"atempo={speed}" if speed!=1 else "anull","-ar",str(HZ),"-f","f32le","-"])
    samples=clean(np.frombuffer(data,"<f4"))
    duration=len(samples)/HZ
    if duration>max(9,len(s)*.65) or len(re.findall(r"[\u3400-\u9fff]",s))/duration>10:
        raise ValueError(f"配音长度异常，请拆句或调整 read。{s}")
    save_wave(wav,samples)
    return duration

def save_wave(path, values):
    with wave.open(str(path),"wb") as w:
        w.setparams((1,2,HZ,len(values),"NONE","NONE"))
        w.writeframes(np.rint(np.clip(values,-1,1)*32767).astype("<i2").tobytes())

def clean(a):
    if len(a)<HZ//8 or not np.isfinite(a).all(): raise ValueError("音频无效或过短")
    idx=np.flatnonzero(abs(a)>0.006)
    if not len(idx): raise ValueError("配音全程静音")
    a=a[max(0,idx[0]-2000):idx[-1]+3900].copy()
    a-=a.mean()
    ramp=np.linspace(0,1,min(len(a)//4,380))
    a[:len(ramp)]*=ramp
    a[-len(ramp):]*=ramp[::-1]
    level=float(np.sqrt(np.mean(a*a)))
    a*=min(0.121/max(.0001,level),1.30/max(.0001,float(np.max(abs(a)))))
    return np.tanh(a)*.98

# Opt-in acting direction. Keep the voice identity fixed across the scene.
# The rate is an absolute ffmpeg atempo ratio. The pause is in seconds.
DELIVERIES = {
    "提问": ("像和熟悉的店长聊天，真心好奇，尾音微微上扬", 1.01, .42),
    "铺垫": ("带一点笑意，轻快地分享一个好消息", 1.06, .23),
    "讲解": ("平静耐心，咬字清楚，像在一起算账", 1.00, .20),
    "转折": ("声音收低，带一点惋惜，语气克制", .96, .38),
    "落点": ("沉稳笃定，数字说清楚，句尾干净落下", .95, .44),
}

def line_info(row):
    x={"text":row} if isinstance(row,str) else row
    if not isinstance(x,dict) or not isinstance(x.get("text"),str) or not x["text"].strip() or "\n" in x["text"]: raise ValueError("请为每句填写单行字幕 text")
    if "delivery" in x:
        name=x["delivery"]
        if not isinstance(name,str) or name not in DELIVERIES:
            raise ValueError("delivery 可选 "+ "、".join(DELIVERIES))
        if x.get("audio"):
            raise ValueError("已录制的 audio 无法重演，请去掉 delivery 并直接设置 pause")
        emotion,speed,pause=DELIVERIES[name]
        x={"emotion":emotion,"speed":speed,"pause":pause,**x}
    if not 0 <= float(x.get("pause",.15)) <= 20: raise ValueError("pause 秒数超出范围")
    if "sync" in x:
        quality.validate_sync(x, _body(x.get("read",x["text"])))
    return x

def timestamp(f):
    ms=round(f*1000/FPS)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"

def build(spec,base,out,draft=False,*,asr=False,transcript=None):
    out.mkdir(exist_ok=True,parents=True)
    cache=base/".voice-cache"
    if not draft: cache.mkdir(exist_ok=True)
    plan=plan_delivery(spec)
    generated={} if draft or not plan else synthesize(spec,base,cache,plan)
    brand=branding.options(spec)
    engine=backends.engine(spec)
    cues=[]; audio=[]; panels=[]; chapters=[]; items=[]
    pos=branding.IN_FRAMES if brand else 0
    for i,scene in enumerate(spec["scenes"]):
        chapter=scene["chapter"]
        changed=not chapters or chapters[-1]["name"]!=chapter
        if changed: chapters.append(dict(name=chapter,start=pos if chapters else 0))
        start=pos
        pos+=round(FPS*float(scene.get("lead",.44 if changed else .29)))
        local=[]
        for j,raw in enumerate(scene["lines"]):
            line=line_info(raw)
            text=line["text"].strip()
            spans=[]; flags=[]
            key=line.get("sync",line.get("emphasis") or None)
            if line.get("audio"):
                fp=(base/line["audio"]).resolve()
                if not fp.is_relative_to(base.resolve()) or not fp.is_file(): raise FileNotFoundError(fp)
                buffer=subprocess.check_output(["ffmpeg","-v","error","-i",str(fp),"-ac","1","-ar",str(HZ),"-f","f32le","-"])
                unprocessed=np.frombuffer(buffer,"<f4")
                samples=clean(unprocessed)
                flags.extend(quality.diagnostics(unprocessed,HZ))
                spans.append((_body(line.get("read",text)),0,len(samples)/HZ))
                src="recording"
            else:
                src="rough" if draft else backends.ENGINES[engine]["name"]
                pieces=[]
                elapsed=0
                for req,gap in plan[i,j]:
                    if draft:
                        samples=np.zeros(round(HZ*max(.45,len(req[0])/(5*req[3]))),np.float32)
                    else:
                        with wave.open(str(generated[req]),"rb") as data:
                            if (data.getframerate(),data.getsampwidth(),data.getnchannels())!=(HZ,2,1):
                                raise ValueError("语音缓存格式错误")
                            samples=np.frombuffer(data.readframes(data.getnframes()),"<i2").astype(np.float32)/32768
                    if not draft: flags.extend(quality.diagnostics(samples,HZ))
                    if key is None and req[2]:key=req[2]
                    spans.append((req[0],elapsed/HZ,len(samples)/HZ))
                    pieces.append(samples)
                    if gap: pieces.append(np.zeros(round(HZ*gap),np.float32))
                    elapsed+=len(samples)+round(HZ*gap)
                samples=np.concatenate(pieces)
            end=pos+math.ceil(len(samples)/STRIDE)
            cue=dict(text=text,start=pos,end=end,source=src)
            if (i,j) in plan:
                cue["delivery"]=[dict(read=key[0],emotion=key[1],emphasis=key[2],speed=key[3],pause=gap) for key,gap in plan[i,j]]
            items.append((cue,key,spans,flags))
            local.append(cue); cues.append(cue)
            audio.append((pos*STRIDE,samples))
            pos=end+round(FPS*float(line.get("pause",.14)))
        pos+=round(FPS*float(scene.get("tail",.65 if i==len(spec["scenes"])-1 else .33)))
        panels.append(dict(view=scene["view"],start=start,end=pos,lines=local,chapter=chapter))
        print(f"{i+1:02d}  {chapter}  {scene['view']}  {(pos-start)/FPS:.2f}s",flush=True)
    if asr:
        transcript=backends.transcribe(audio,save_wave)
    quality.annotate(items,transcript,FPS)
    if transcript is not None:
        (out/"words.json").write_text(json.dumps(transcript,ensure_ascii=False,indent=2),encoding="utf8")
    if brand:pos+=branding.OUT_FRAMES
    mix=np.zeros(pos*STRIDE,np.float32)
    for where,s in audio: mix[where:where+len(s)]=s
    if brand and brand["sound"] and not draft:
        branding.signature(mix,HZ,STRIDE)
    if not draft and spec.get("chime",True):
        # A short, original two-note transition. No music samples.
        for n,c in enumerate(chapters):
            if brand and n==0:continue
            for j,f in enumerate((392,587.33)):
                k=c["start"]*STRIDE+j*3650
                t=np.arange(min(len(mix)-k,int(.54*HZ)))/HZ
                mix[k:k+len(t)]+=.047*(1-np.exp(-230*t))*np.exp(-8*t)*(np.sin(t*f*2*np.pi)+.19*np.sin(t*f*4*np.pi))
    save_wave(out/"voice.wav",mix)
    (out/"captions.srt").write_text("\n".join(f"{k}\n{timestamp(c['start'])} --> {timestamp(c['end'])}\n{c['text']}\n" for k,c in enumerate(cues,1)),encoding="utf8")
    track=dict(title=spec["title"],fps=FPS,frames=pos,chapters=chapters,panels=panels)
    if brand:track["brand"]=brand
    (out/"timing.json").write_text(json.dumps(track,ensure_ascii=False,indent=2),encoding="utf8")
    return track

def meta(path,track,total):
    parts=[";FFMETADATA1"]
    for i,c in enumerate(track["chapters"]):
        if c["start"]>=total: break
        name="".join(("\\" if k in "\\#;=" else "")+k for k in c["name"])
        end=min((track["chapters"][i+1]["start"] if i+1<len(track["chapters"]) else total),total)
        parts.extend(["[CHAPTER]",f"TIMEBASE=1/{FPS}",f"START={c['start']}",f"END={end}",f"title={name}"])
    path.write_text("\n".join(parts)+"\n",encoding="utf8")
