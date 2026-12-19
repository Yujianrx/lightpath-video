"""Check measured picture and sound near opening beats in the exported film."""
from pathlib import Path
import subprocess

import numpy as np

FPS, W, H = 30, 288, 216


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
    report = dict(warnings=[], events=[], limitations=[
        "区域变化不代表动作语义正确，音乐和音效也可能被计为声音。"])
    _events(track, report)
    events, warnings = report["events"], report["warnings"]
    if not events:
        report["limitations"].append("前三秒没有动作词时间标记，仅检查开场整体。")
    if any(e["source"] == "estimated" for e in events):
        report["limitations"].append("estimated 为估算词时，提前或滞后需对照原声判断。")
    if any(not e["box"] for e in events):
        report["limitations"].append("未指定区域的动作只检查主体画面变化，不推断早晚。")
    path = Path(render) / "episode.mp4"
    frames = levels = None
    try:
        data = _head(path, "-an", "-vf", f"fps={FPS}:start_time=0:round=up,scale={W}:{H}",
                     "-pix_fmt", "gray", "-f", "rawvideo")
        frames = np.frombuffer(data, np.uint8).reshape(-1, H, W)
        if not len(frames):
            raise ValueError
        report["seconds"] = round(len(frames)/FPS, 3)
        body = frames[:, H//8:4*H//5, W//20:19*W//20]
        if body.max() < 26 or int(body.max())-int(body.min()) < 9:
            warnings.append("前三秒主体画面近乎空白。")
        elif len(body) >= 10 and np.max(np.mean(
                np.abs(body.astype(np.int16)-body[0]) > 18, axis=(1, 2))) < .002:
            warnings.append("前三秒主体画面几乎没有变化。")
    except (OSError, subprocess.SubprocessError, ValueError):
        frames = None
        warnings.append("无法读取开场画面。")
    try:
        raw = _head(path, "-vn", "-af", "aresample=12000:first_pts=0",
                    "-ar", "12000", "-ac", "2", "-f", "s16le")
        audio = np.frombuffer(raw, "<i2").astype(np.float32)/32768
        samples = audio[:audio.size//800*800].reshape(-1, 400, 2)
        levels = np.sqrt((samples*samples).mean(axis=1)).max(axis=1)
        if not len(levels) or levels.max() < .003:
            warnings.append("前三秒近乎静音。")
    except (OSError, subprocess.SubprocessError, ValueError):
        warnings.append("无法读取开场音轨。")
    for e in events:
        label = f"{e['seconds']:.2f} 秒「{e['word'] or e['name']}」"
        if frames is not None:
            _motion(frames, e, events, warnings, label)
        if levels is not None:
            i = round(e["seconds"]*FPS)
            e["audible"] = bool(np.any(levels[max(0,i-4):i+8] >= .003))
            if not e["audible"]:
                warnings.append(label+"附近几乎无声。")
    return report
