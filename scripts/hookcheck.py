"""Check measured picture and sound near opening beats in the exported film."""
from pathlib import Path
import subprocess
import wave

import numpy as np

FPS, W, H = 30, 288, 216
AUDIO_FLOOR = .003


def _head(path, *options):
    return subprocess.check_output(
        ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-protocol_whitelist",
         "file,pipe", "-i", str(path), "-t", "3", *options, "pipe:1"],
        timeout=25, stderr=subprocess.DEVNULL)


def _events(track, report):
    for panel in track.get("panels", []):
        for line in panel.get("lines", []):
            for name, beat in (line.get("beats") or {}).items():
                sec = beat["frame"] / track.get("fps", 30)
                if not 0 <= sec < 3:
                    continue
                source = beat.get("source", "estimated")
                report["events"].append(dict(name=name, word=beat.get("word", ""),
                    action=beat.get("action", ""), source=source, frame=beat["frame"],
                    seconds=round(sec, 4), box=beat.get("box"), visible=None,
                    audible=None, offset=None))
    report["events"].sort(key=lambda x: x["seconds"])


def _first_line(track):
    fps = track.get("fps", FPS)
    for panel in track.get("panels", []):
        for line in panel.get("lines", []):
            if "start" not in line or "end" not in line:
                return None
            return dict(id=line.get("id"), text=line.get("text", ""),
                        start=round(line["start"]/fps, 4),
                        duration=round((line["end"]-line["start"])/fps, 4))


def _dry_onset(path, line):
    """Estimate the first in-cue sound before adding music. No voice classification."""
    if not line or line["start"] >= 3:
        return None
    try:
        if not path.is_file() or path.is_symlink():
            return None
        with wave.open(str(path), "rb") as src:
            if src.getparams()[:3] != (1, 2, 44100):
                return None
            pcm = np.frombuffer(src.readframes(3*44100), "<i2").astype(np.float32)/32768
    except (OSError, EOFError, wave.Error):
        return None
    start = max(0, round(line["start"]*FPS))
    end = min(len(pcm)//1470, start+round(line["duration"]*FPS))
    if end <= start:
        return None
    levels = np.sqrt((pcm[start*1470:end*1470].reshape(-1, 1470)**2).mean(axis=1))
    active = np.flatnonzero(levels >= AUDIO_FLOOR)
    return round((start+int(active[0]))/FPS, 4) if len(active) else None


def _picture(frames, opening, warnings):
    # Cropping avoids the subtitle and brand strips. Contrast rather than absolute
    # brightness keeps a detailed night scene distinct from an empty background.
    body = frames[:, H//8:4*H//5, W//20:19*W//20]
    low, high = np.percentile(body, [.2, 99.8], axis=(1, 2))
    contrast = high-low
    detailed = np.flatnonzero(contrast >= 9)
    first = int(detailed[0]) if len(detailed) else len(body)
    opening["first_frame"] = dict(contrast=round(float(contrast[0]), 1), low_detail=bool(first))
    opening["blank_seconds"] = round(first/FPS, 4)
    # Require a change from frame zero to persist into the next frame, rather
    # than treating an isolated flash or a few codec speckles as the first action.
    changed = (np.abs(body.astype(np.int16)-body[0]) > 18).mean(axis=(1, 2)) >= .005
    onset = np.flatnonzero(changed[:-1] & changed[1:] & (contrast[:-1] >= 9))
    if len(onset):
        opening["first_motion"] = round(int(onset[0])/FPS, 4)
    if first == len(body):
        warnings.append("开场主体区域近乎空白。检查画面，试把能看清关键道具的第一帧移到片头。")
    elif first >= 1.2*FPS:
        warnings.append(f"开头约 {first/FPS:.1f} 秒主体细节很少。检查空镜，尝试直接从动作中切入。")


def _motion(frames, e, events, warnings, label):
    box = e["box"]
    # Ignore the chrome and subtitle strip unless the artist marked a region.
    x, y, u, v = box or (.045, .12, .955, .80)
    region = frames[:, int(y*H):round(v*H), int(x*W):round(u*W)]
    i = round(e["seconds"]*FPS)
    if not region.size or i >= len(region)+1:
        warnings.append(label+"没有可检查的画面。")
        return
    lo, hi = max(i-5, 0), min(i+8, len(frames))
    sample = region[lo:hi]
    blank = not sample.size or int(sample.max())-int(sample.min()) < 9
    # Require a perceptible change. A two-frame baseline rejects most
    # compression noise while catching small objects moving on dark scenes.
    delta = np.abs(region[2:].astype(np.int16)-region[:-2])
    changed = (delta > 18).mean(axis=(1, 2))
    active = np.flatnonzero(changed >= (.006 if box else .002)) + 2
    e["visible"] = bool(np.any((active >= lo) & (active < hi)))
    if not e["visible"]:
        warnings.append(label+("附近画面近乎空白。" if blank else "附近未见明显动作。"))
    # Only date an isolated movement in an explicit region. A pan, another
    # nearby beat, or a frame-wide cut does not identify the target action.
    if not box or any(0 < abs(e["seconds"]-b["seconds"]) < .65 for b in events):
        return
    local = active[np.abs(active-i) <= 17]
    if not len(local) or len(local) > 15 or np.any(np.diff(local) > 3):
        return
    onset = int(local[0])
    if onset < 4 or onset <= i-16:
        return
    broad = np.abs(frames[onset].astype(np.int16)-frames[onset-2])
    if (broad > 18).mean() > .22:
        return
    offset = (onset-i)/FPS
    e["offset"] = round(offset, 3)
    if abs(offset) >= .3:
        if not e["visible"]:
            warnings.pop()
        direction = "提前" if offset < 0 else "滞后"
        warnings.append(label+f"局部变化可能{direction}约 {abs(offset):.2f} 秒。")


def inspect(render, track):
    """Return observations only. Times are absolute seconds from movie start."""
    opening = dict(first_frame=None, blank_seconds=None, first_motion=None,
                   first_sound=None, first_line=_first_line(track), first_voice=None)
    report = dict(warnings=[], events=[], opening=opening, limitations=[
        "空场按主体灰度反差估算，画面变化不能确认动作语义。首句按时间轴计，含录音留白。",
        "首声来自成片混音，含配乐音效。首句人声仅估算该句干声中的首次响声，可能含提示音。"])
    _events(track, report)
    events, warnings = report["events"], report["warnings"]
    if not events:
        report["limitations"].append("前三秒没有动作词时间标记，仅检查开场整体。")
    if any(e["source"] == "estimated" for e in events):
        report["limitations"].append("estimated 为估算词时，提前或滞后需对照原声判断。")
    if any(not e["box"] for e in events):
        report["limitations"].append("未指定区域的动作只检查主体画面变化，不推断早晚。")
    path = Path(render) / "episode.mp4"
    opening["first_voice"] = _dry_onset(path.with_name("dry.wav"), opening["first_line"])
    frames = levels = None
    try:
        data = _head(path, "-an", "-vf", f"fps={FPS}:start_time=0:round=up,scale={W}:{H}",
                     "-pix_fmt", "gray", "-f", "rawvideo")
        frames = np.frombuffer(data, np.uint8).reshape(-1, H, W)
        if not len(frames):
            raise ValueError
        report["seconds"] = round(len(frames)/FPS, 3)
        _picture(frames, opening, warnings)
    except (OSError, subprocess.SubprocessError, ValueError):
        frames = None
        warnings.append("无法读取开场画面。")
    try:
        raw = _head(path, "-vn", "-af", "aresample=12000:first_pts=0",
                    "-ar", "12000", "-ac", "2", "-f", "s16le")
        audio = np.frombuffer(raw, "<i2").astype(np.float32)/32768
        samples = audio[:audio.size//800*800].reshape(-1, 400, 2)
        levels = np.sqrt((samples*samples).mean(axis=1)).max(axis=1)
        active = np.flatnonzero(levels >= AUDIO_FLOOR)
        if not len(active):
            warnings.append("前三秒近乎静音。若非有意留白，请检查首句音量和起点。")
        else:
            opening["first_sound"] = round(int(active[0])/FPS, 4)
            if opening["first_sound"] >= 1.2:
                warnings.append(f"到 {opening['first_sound']:.1f} 秒才有明显声音。复听开头，检查多余气口或试用现场声先入。")
    except (OSError, subprocess.SubprocessError, ValueError):
        warnings.append("无法读取开场音轨。")
    line = opening["first_line"]
    if (line and line["start"] >= 1.8 and opening["blank_seconds"] == 0
            and opening["first_sound"] is not None and opening["first_sound"] < 1.2
            and (opening["first_motion"] is None or opening["first_motion"] >= 1.8)):
        warnings.append(f"开场有声音，但首句到 {line['start']:.1f} 秒才开始，主体也未明显变化。"
                        "若非有意定帧，试把问题或关键动作前移。")
    for e in events:
        label = f"{e['seconds']:.2f} 秒「{e['word'] or e['name']}」"
        if frames is not None:
            _motion(frames, e, events, warnings, label)
        if levels is not None:
            i = round(e["seconds"]*FPS)
            e["audible"] = bool(np.any(levels[max(0,i-4):i+8] >= AUDIO_FLOOR))
            if not e["audible"]:
                warnings.append(label+"附近几乎无声。")
    return report
