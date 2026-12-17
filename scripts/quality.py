"""Sentence-local audio diagnostics, transcript comparison and animation anchors."""
from difflib import SequenceMatcher
import math
import re
import unicodedata
import numpy as np


def normalize(text):
    text = unicodedata.normalize("NFKC", text).lower()
    return "".join(c for c in text if c.isalnum())


def validate_sync(line, read):
    if "sync" not in line:
        return
    key = line["sync"]
    if isinstance(key, str):
        if normalize(key) and normalize(key) in normalize(read):
            return
    elif type(key) in (int, float) and math.isfinite(key) and key >= 0:
        return
    raise ValueError("sync 请输入读稿里出现的词或相对本句起点的非负秒数")


def diagnostics(samples, hz):
    """Flag review candidates, never delete or change audio."""
    flags = []
    if np.mean(np.abs(samples) >= .999) >= .002:
        flags.append("疑似削波")
    size = hz // 50
    frames = samples[:len(samples)//size*size].reshape(-1, size)
    if len(frames) < 6:
        return flags
    power = np.mean(frames**2, axis=1)
    if power.max() < 1e-6:
        return flags + ["近乎静音"]
    active = np.flatnonzero(power > max(1e-6, power.max()*.0025))
    if len(active):
        gaps = np.flatnonzero(np.diff(active) >= 12)
        if len(gaps) and active[-1]-active[gaps[-1]+1] < 18:
            flags.append("句尾有孤立短音")
        if np.any(np.diff(active) >= 46):
            flags.append("句中停顿超过约 0.9 秒")
    if len(power) >= 30 and np.percentile(power, 10) > .06*power.max():
        flags.append("持续高底噪或音量过于均匀")
    if len(frames) >= 10:
        spectrum = np.abs(np.fft.rfft(frames*np.hanning(size), axis=1))
        flatness = np.exp(np.mean(np.log(spectrum+1e-9), axis=1))/(np.mean(spectrum,axis=1)+1e-9)
        if np.mean((flatness > .62) & (power > .015*power.max())) > .35:
            flags.append("疑似宽带杂音")
    return flags


def compare(read, words, seconds):
    """Return a map of matched script positions to word-onset times and review hints."""
    expected = normalize(read)
    stamps, actual = [], ""
    last = 0.
    if not isinstance(words, list):
        raise ValueError("每句转写必须为词数组")
    for item in words:
        if not isinstance(item, dict) or not isinstance(item.get("word"), str):
            raise ValueError("每个词都需要 word 和 start")
        start = item.get("start")
        end = item.get("end", start)
        if (type(start) not in (float,int) or type(end) not in (float,int)
                or not last <= start <= end <= seconds+.08):
            raise ValueError("词时间戳须按本句起点递增且在对应音频范围内")
        last = start
        token = normalize(item["word"])
        actual += token
        stamps.extend([start]*len(token))
    mapping, issues = {}, []
    for op,a,b,c,d in SequenceMatcher(None,expected,actual,autojunk=False).get_opcodes():
        if op == "equal":
            mapping.update((a+i, stamps[c+i]) for i in range(b-a))
        elif op == "delete":
            issues.append("疑似漏读「"+expected[a:b]+"」")
        elif op == "insert":
            issues.append("疑似多读「"+actual[c:d]+"」")
        else:
            issues.append(f"读稿「{expected[a:b]}」与转写「{actual[c:d]}」不同")
    return mapping, issues


def anchor(cue, key, spans, mapping, fps):
    """Prefer a manual edit or matched timestamp to a within-phrase estimate."""
    if key is None:
        return
    if type(key) in (int,float):
        offset, source = key, "manual"
        if offset*fps >= cue["end"]-cue["start"]:
            raise ValueError("sync 超出本句长度："+cue["text"])
    else:
        token = normalize(key)
        text = "".join(normalize(s) for s,_,_ in spans)
        pos = text.find(token)
        if pos < 0 or not token:
            return
        if all(j in mapping for j in range(pos,pos+len(token))):
            offset, source = mapping[pos], "transcript"
        else:
            for s,begin,length in spans:
                n = len(normalize(s))
                if pos < n:
                    offset = begin + length*pos/n
                    source = "part" if pos == 0 and cue["source"] != "rough" else "estimated"
                    break
                pos -= n
    cue["hit"] = min(cue["end"]-1, cue["start"]+round(offset*fps))
    cue["hit_source"] = source


def annotate(items, transcripts, fps):
    if transcripts is not None and (not isinstance(transcripts,list) or len(transcripts)!=len(items)):
        raise ValueError("转写与当前分镜句数不一致，请重新对齐")
    for i,(cue, key, spans, flags) in enumerate(items):
        mapping = {}
        if transcripts is not None:
            mapping, issues = compare("".join(s for s,_,_ in spans), transcripts[i],
                                      (cue["end"]-cue["start"])/fps)
            flags.extend(issues)
        if flags:
            cue["warnings"] = list(dict.fromkeys(flags))
        anchor(cue, key, spans, mapping, fps)
