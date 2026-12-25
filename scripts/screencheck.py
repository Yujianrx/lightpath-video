"""Review the encoded film. No generation, source art or voice backends involved."""
from __future__ import annotations

from collections import Counter
import json
import math
from pathlib import Path
import re
import subprocess
import unicodedata

import numpy as np

SAMPLE_FPS = 4
HZ, BLOCK = 48000, 2400  # 50 ms of interleaved audio per read
STEP = BLOCK / HZ


def _stamp(sec):
    n = round(max(0, sec) * 100)
    return f"{n // 6000:02d}:{n // 100 % 60:02d}.{n % 100:02d}"


def _issue(report, code, message, start=None, end=None):
    item = dict(code=code, message=message)
    if start is not None:
        item["start"] = round(start, 3)
        if end is not None:
            item["end"] = round(end, 3)
    report["findings"].append(item)


def _summarize(report):
    seen = Counter()
    for item in report["findings"]:
        seen[item["code"]] += 1
        if seen[item["code"]] > 2:
            continue
        label = ""
        if "start" in item:
            label = _stamp(item["start"])
            if item.get("end", 0) > item["start"] + .25:
                label += "–" + _stamp(item["end"])
            label += "  "
        report["warnings"].append(label + item["message"])
    more = sum(max(n - 2, 0) for n in seen.values())
    if more:
        report["warnings"].append(f"另有 {more} 处同类提示，详见审片记录。")


def _decode(path, args, block):
    # Consume one frame or audio window at a time. Never buffer the film, its PCM
    # or potentially unbounded decoder diagnostics in memory.
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "2",
           "-protocol_whitelist", "file,pipe", "-i", str(path), *args, "pipe:1"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        try:
            while data := process.stdout.read(block):
                yield data
            if process.wait():
                raise ValueError("解码失败")
        finally:
            if process.poll() is None:
                process.kill()


def _runs(mask):
    edges = np.flatnonzero(np.diff(np.asarray(mask, dtype=np.int8), prepend=0, append=0))
    for a, b in edges.reshape(-1, 2):
        yield int(a), int(b)


def _sound(path, stream, cues, cuts, report):
    start = float(stream.get("start_time", 0))
    channels = min(2, int(stream.get("channels", 1)))
    args = ["-map", "0:a:0", "-vn", "-ac", str(channels), "-ar", str(HZ), "-f", "f32le"]
    count = 0
    levels, peaks, hot = [], [], []
    previous = None
    clicks = set()
    for data in _decode(path, args, BLOCK * channels * 4):
        samples = np.frombuffer(data, dtype="<f4").reshape(-1, channels)
        absolute = np.abs(samples)
        # A hard splice may create a large one-sample jump at a cut even
        # though neither side is clipped. Keep adjacent blocks contiguous.
        if previous is None:
            previous = samples[:1]
        if cuts and max(absolute.max(), np.abs(previous).max()) > .25:
            delta = np.abs(np.diff(samples, axis=0, prepend=previous))
            if delta.max() > .5:
                instant = start + (count + int(delta.argmax()) // channels) / HZ
                for cut in cuts:
                    if abs(cut - instant) <= .015 and cut not in clicks:
                        _issue(report, "splice", "切镜附近声音突跳，复听是否有短促杂音。", instant)
                        clicks.add(cut)
        previous = samples[-1:]
        count += len(samples)
        # Use the loudest channel. Out-of-phase stereo must not look silent.
        levels.append(float(np.sqrt(np.mean(samples * samples, axis=0).max())))
        peaks.append(float(absolute.max()))
        hot.append(np.count_nonzero(absolute >= .999) >= max(10, .005 * len(samples)))
    if not count:
        report["errors"].append("成片音轨无法读出声音。")
        return
    seconds = count / HZ
    peak = max(peaks)
    report["audio"] = dict(start=start, seconds=round(seconds, 4),
                           peak_dbfs=round(20 * math.log10(peak), 1) if peak else None)
    if peak == 0:
        if cues:
            report["errors"].append("整条音轨完全静音，时间轴中有旁白。")
        else:
            _issue(report, "silent", "整条音轨静音，请确认是否为有意留白。")
        return
    levels = np.asarray(levels)
    quiet = levels < .0015
    if peak < .003 or np.all(quiet):
        _issue(report, "quiet", "全片近乎静音，请检查混音音量。", start, start + seconds)
        return
    # Only flag silence *within* speech, not a chapter break or a long outro.
    for i, (begin, end, text) in enumerate(cues, 1):
        a = max(0, math.ceil((begin - start) / STEP))
        b = min(len(levels), math.floor((end - start) / STEP))
        if b - a < 6:
            continue
        if quiet[a:b].mean() >= .95:
            _issue(report, "silent_cue", f"第 {i} 句期间近乎静音。", begin, end)
            continue
        for lo, hi in _runs(quiet[a:b]):
            if (hi - lo) * STEP >= 1.25:
                _issue(report, "gap", f"第 {i} 句内有较长静音，请核对停顿。",
                       start + (a + lo) * STEP, start + (a + hi) * STEP)
    # AAC may overshoot briefly without audible distortion. Demand repeated
    # full-scale samples in adjacent blocks or a marked overload in one.
    for lo, hi in _runs(hot):
        if hi - lo >= 2 or max(peaks[lo:hi]) > 1.10:
            _issue(report, "clip", "音量持续触顶，留意削波或爆音。",
                   start + lo * STEP, start + min(seconds, hi * STEP))


_CLOCK = r"(\d+):([0-5]\d):([0-5]\d)[,.](\d{3})"
_TIMES = re.compile(_CLOCK + r"\s*-->\s*" + _CLOCK)


def _seconds(parts):
    h, m, s, ms = map(int, parts)
    return h * 3600 + m * 60 + s + ms / 1000


def caption_units(text):
    """Use the same width estimate for fast-caption checks before and after encoding."""
    return sum(1 if unicodedata.east_asian_width(c) in "WF" else .5
               for c in re.sub(r"<[^>]*>", "", text) if c.isalnum())


def _captions(path, cues, duration, fps, report):
    if not path.is_file():
        if cues:
            _issue(report, "srt_missing", "缺少配套字幕文件。")
        return
    try:
        source = path.read_text(encoding="utf-8-sig").strip()
    except (UnicodeError, OSError):
        _issue(report, "srt_unreadable", "配套字幕文件无法按 UTF-8 读取。")
        return
    previous, highest, count = 0, 0, 0
    tolerance = 1 / fps + .002
    for i, row in enumerate(re.split(r"\n[ \t]*\n+", source) if source else [], 1):
        fields = row.strip().splitlines()
        times = _TIMES.fullmatch(fields[1].strip()) if len(fields) >= 3 else None
        if not times or not fields[0].strip().isdecimal():
            _issue(report, "srt_format", f"第 {i} 条字幕格式不完整。")
            continue
        count += 1
        a, b = _seconds(times.groups()[:4]), _seconds(times.groups()[4:])
        text = "".join(fields[2:]).strip()
        if not text or b <= a:
            _issue(report, "srt_invalid", f"第 {i} 条字幕内容为空或起止时间无效。", a)
            continue
        if int(fields[0]) != i:
            _issue(report, "srt_number", f"第 {i} 条字幕编号不连续。", a)
        if a < previous - .002:
            _issue(report, "srt_overlap", f"第 {i} 条与前一条字幕重叠。", a, min(previous, b))
        previous = b
        if duration and b > duration + tolerance:
            _issue(report, "srt_outside", f"第 {i} 条字幕超出片尾。", a, b)
        if i <= len(cues):
            begin, end, expected = cues[i - 1]
            if max(abs(begin - a), abs(end - b)) > tolerance:
                _issue(report, "srt_sync", f"第 {i} 条字幕时间与口播时间轴不符。", a, b)
            if text.split() != expected.split():
                _issue(report, "srt_text", f"第 {i} 条字幕文字与时间轴不符。", a, b)
        n = caption_units(text)
        cps = n / (b - a)
        highest = max(cps, highest)
        if cps > 9 and (n >= 3 or b - a < .2):
            _issue(report, "srt_fast", f"第 {i} 条字幕读速偏快，约每秒 {cps:.1f} 字。", a, b)
    if cues and count != len(cues):
        _issue(report, "srt_count", f"字幕共 {count} 条，时间轴有 {len(cues)} 句。")
    report["captions"] = dict(count=count, max_cps=round(highest, 2))


def _targets(track, start, seconds, limit, findings):
    fps = float(track["fps"])
    stop = start + seconds
    last = max(0, math.ceil(seconds * SAMPLE_FPS) - 1)
    picks = {}

    def add(t, label, spacing=.5, urgent=False):
        if len(picks) >= limit or not start <= t <= stop:
            return
        i = min(last, round((t - start) * SAMPLE_FPS))
        if urgent or all(abs(i - n) >= spacing * SAMPLE_FPS for n in picks):
            picks[i] = label

    add(start + min(.5, seconds * .18), "开场")
    add(stop - min(.5, seconds * .18), "片尾")
    for item in findings:
        if len(picks) >= limit - 2:
            break
        if "start" in item:
            add(item["start"], "复看", urgent=True)
    if seconds > 4:
        add(start + 2.5, "开场")
    # Draw from all panels. Choose the candidate farthest from the picks so
    # that the middle and late parts of longer stories are represented.
    beats = []
    for j, panel in enumerate(track["panels"], 1):
        lines = panel.get("lines", [])
        for line in lines or [panel]:
            mid = (line["start"] + line["end"]) / (2 * fps)
            t = min(line["end"] / fps - .15, line["hit"] / fps + .75) if "hit" in line else mid
            if start <= t < stop:
                beats.append((t, f"第 {j} 镜"))
    while beats and len(picks) < limit:
        t, label = max(beats, key=lambda k: min(abs((k[0] - start) * SAMPLE_FPS - p) for p in picks))
        beats.remove((t, label))
        add(t, label, min(1.0, seconds / limit / 2))
    for i in range(1, limit):
        add(start + seconds * i / limit, "过程", min(.75, seconds / limit / 2))
    return picks


def _still_spans(changes,start,track):
    """Find sustained low motion underneath changing captions, ignoring the outro."""
    spans=[]
    cues=[c for p in track["panels"] for c in p["lines"]]
    fps=track["fps"]
    if not cues:return spans
    for lo,hi in _runs(np.asarray(changes,dtype=bool)):
        if hi-lo < 5*SAMPLE_FPS:continue
        a=start+max(0,lo-1)/SAMPLE_FPS
        b=min(start+hi/SAMPLE_FPS,cues[-1]["end"]/fps)
        words=[c["text"] for c in cues if c["start"]/fps<b and c["end"]/fps>a]
        if b-a>=5 and words:
            spans.append(dict(start=round(a,2),end=round(b,2),lines=words[:3]))
    return spans


def _picture(path, stream, track, report):
    start = float(stream.get("start_time", 0))
    total = float(stream.get("duration") or track["frames"] / track["fps"])
    width, height = int(stream["width"]), int(stream["height"])
    scale = min(480 / width, 448 / height)
    w, h = max(1, round(width * scale)), max(1, round(height * scale))
    limit = 6 if w >= h else 8
    picks = _targets(track, start, total, limit, report["findings"])
    filt = f"setpts=PTS-STARTPTS,fps={SAMPLE_FPS}:round=up,scale={w}:{h}:flags=bilinear"
    args = ["-map", "0:V:0", "-an", "-vf", filt, "-pix_fmt", "rgba", "-f", "rawvideo"]
    frames = {}
    n = 0
    prev = None
    dark = still = 0
    quiet=[]
    anchor=None
    found = set()
    for data in _decode(path, args, w * h * 4):
        frame = np.frombuffer(data, np.uint8).reshape(h, w, 4)
        # Test for missing pictures, not for a dark theme or a normal fade.
        thumb = frame[::3, ::3, :3].astype(np.int16)
        black = thumb.max() <= 25
        # Compare against a fixed anchor, so slow intentional motion accumulates.
        # Ignore subtitles, progress bars and corner branding on both aspect ratios.
        th,tw=thumb.shape[:2]
        mid=thumb[th//6:4*th//5,tw//10:9*tw//10]
        low=bool(mid.size and anchor is not None and not black and
                 np.mean(np.max(np.abs(mid-anchor),axis=2)>21)<.012)
        quiet.append(low)
        if not low:anchor=mid if not black else None
        static = False
        if prev is not None and not black:
            diff = np.abs(thumb - prev)
            static = diff.mean() < .10 and np.count_nonzero(diff > 8) < diff.size * .0006
        prev = thumb
        dark = dark + 1 if black else 0
        still = still + 1 if static else 0
        if n in picks:
            frames[n] = (picks[n], frame)
        event = "黑场" if dark == 3 else "定帧" if still == 6 * SAMPLE_FPS else None
        if event and event not in found:
            found.add(event)
            if len(frames) + len([i for i in picks if i > n]) >= limit and n not in frames:
                spare = [i for i in picks if picks[i] not in ("开场", "片尾") and
                         (i not in frames or frames[i][0] == picks[i])]
                if spare:
                    remove = min(spare, key=lambda i: abs(i - n))
                    del picks[remove]
                    frames.pop(remove, None)
            frames[n] = (event, frame)
        if dark == 3:
            _issue(report, "black", "画面接近全黑，请确认转场。", start + (n - 2) / SAMPLE_FPS)
        if still == 6 * SAMPLE_FPS:
            _issue(report, "freeze", "画面长时间几乎不动，请确认留白。", start + n / SAMPLE_FPS - 6)
        if dark >= 3 or still >= 6 * SAMPLE_FPS:
            report["findings"][-1]["end"] = round(start + min(total, (n + 1) / SAMPLE_FPS), 3)
        n += 1
    report["quiet_spans"]=_still_spans(quiet,start,track)
    report["video"] = dict(width=width, height=height, start=start, seconds=round(total, 4),
                           samples=n, sample_fps=SAMPLE_FPS)
    if not n:
        report["errors"].append("成片无法读出画面。")
    elif abs(n / SAMPLE_FPS - total) > .5:
        _issue(report, "picture_duration", "读出的画面长度与文件标注不一致，检查片尾。")
    return [(start + i / SAMPLE_FPS, *frames[i]) for i in sorted(frames)]


def _sheet(frames, path):
    import skia
    import ink
    h, w = frames[0][2].shape[:2]
    cols, gap = min(len(frames), 3 if w >= h else 4), 18
    rows = math.ceil(len(frames) / cols)
    surface = skia.Surface(cols * (w + gap) + gap, rows * (h + 42 + gap) + gap)
    canvas = surface.getCanvas()
    canvas.clear(ink.color("#11111F"))
    d = ink.Brush(canvas)
    for i, (t, label, frame) in enumerate(frames):
        x, y = gap + (w + gap) * (i % cols), gap + (h + 42 + gap) * (i // cols)
        image = skia.Image.fromarray(frame, colorType=skia.ColorType.kRGBA_8888_ColorType)
        canvas.drawImage(image, x, y)
        accent = ink.WARM if label in ("复看", "黑场", "定帧") else ink.SEA
        d.txt(x, y + h + 26, _stamp(t), 23, accent, num=True)
        d.txt(x + w, y + h + 26, label, 17, ink.SOFT, "right")
    path.write_bytes(bytes(surface.makeImageSnapshot().encodeToData(skia.kJPEG, 92)))


def _streams(path, track, report):
    if not path.is_file():
        report["errors"].append("缺少正式成片 episode.mp4。")
        return {}
    try:
        meta = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
            "-show_entries", "stream=codec_type,width,height,duration,start_time,channels"
                             ":stream_disposition=attached_pic:chapter=start_time",
            "-of", "json", str(path)], stderr=subprocess.DEVNULL, timeout=30))
    except FileNotFoundError:
        report["errors"].append("缺少 ffprobe，无法核验正式成片。")
        return {}
    except (ValueError, OSError, subprocess.SubprocessError):
        report["errors"].append("成片无法读取，请检查文件是否完整。")
        return {}
    streams = {}
    for stream in meta.get("streams", []):
        if not stream.get("disposition", {}).get("attached_pic"):
            streams.setdefault(stream["codec_type"], stream)
    if "video" not in streams:
        report["errors"].append("成片缺少视频轨。")
    if "audio" not in streams:
        report["errors"].append("成片缺少音轨。")
    if track.get("chapters"):
        actual = meta.get("chapters", [])
        if len(actual) != len(track["chapters"]):
            _issue(report, "chapters", "成片章节数与最终时间轴不符。")
        else:
            for i, (a, b) in enumerate(zip(actual, track["chapters"]), 1):
                t = float(a["start_time"])
                if abs(t - b["start"] / track["fps"]) > .1:
                    _issue(report, "chapter_sync", f"第 {i} 章的切点与分镜相差超过 0.1 秒。", t)
    return streams


def inspect(render, spec, track, checks):
    """Return plain JSON-compatible findings and save review files under checks."""
    render, checks = Path(render), Path(checks).resolve()
    checks.mkdir(exist_ok=True, parents=True)
    path = render / "episode.mp4"
    sheet = checks / "contact-sheet.jpg"
    sheet.unlink(missing_ok=True)
    report = dict(errors=[], warnings=[], findings=[], sheet=None, samples=[],
                  human=["静音看前三秒，能否看出问题？", "对照原文复核数字、结论和限定条件。",
                         "复听转折处的口播和动效落点，留意字幕是否遮挡画面。"])
    fps = float(track["fps"])
    expected = track["frames"] / fps
    cues = [(line["start"] / fps, line["end"] / fps, line["text"])
            for panel in track["panels"] for line in panel.get("lines", [])]
    streams = _streams(path, track, report)
    if "audio" in streams:
        try:
            cuts = [p["start"] / fps for p in track["panels"][1:]]
            _sound(path, streams["audio"], cues, cuts, report)
        except FileNotFoundError:
            report["errors"].append("缺少 ffmpeg，无法解码成片。")
        except (ValueError, OSError, subprocess.SubprocessError):
            report["errors"].append("成片音轨解码失败，请检查文件是否完整。")
    video = streams.get("video", {})
    start = float(video.get("start_time", 0))
    seconds = float(video.get("duration") or expected)
    _captions(render / "captions.srt", cues, start + seconds, fps, report)
    if video:
        if abs(seconds - expected) > max(.1, 2 / fps):
            _issue(report, "duration", "成片长度与最终时间轴不一致。", start + min(seconds, expected))
        if abs(start) > .15:
            _issue(report, "picture_start", "画面并非从零开始，核对片头与字幕。", start)
        if spec.get("aspect") in ("16:9", "9:16"):
            if (video["width"] < video["height"]) != (spec["aspect"] == "9:16"):
                _issue(report, "aspect", "成片横竖方向与分镜设定不符。")
        audio = report.get("audio")
        if audio:
            if abs(audio["start"] - start) > .15:
                _issue(report, "av_start", "声音与画面起点相差超过 0.15 秒。", start)
            end = audio["start"] + audio["seconds"]
            if abs(end - start - seconds) > .2:
                _issue(report, "av_end", "声音与画面结束点相差超过 0.2 秒。", min(end, start + seconds))
        try:
            frames = _picture(path, video, track, report)
        except FileNotFoundError:
            if "缺少 ffmpeg，无法解码成片。" not in report["errors"]:
                report["errors"].append("缺少 ffmpeg，无法解码成片。")
        except (ValueError, OSError, subprocess.SubprocessError):
            report["errors"].append("成片画面解码失败，请检查文件是否完整。")
        else:
            if frames:
                report["samples"] = [dict(seconds=round(t, 3), label=label) for t, label, _ in frames]
                try:
                    _sheet(frames, sheet)
                    report["sheet"] = str(sheet)
                except (ImportError, OSError, RuntimeError, ValueError):
                    report["warnings"].append("复看拼图未能生成，请直接查看对应时间的成片。")
    _summarize(report)
    (checks / "screencheck.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                             encoding="utf-8")
    return report
