"""Optional project identities, time-addressed presenters and sound design."""
import bisect
from functools import lru_cache
import json
import math
from pathlib import Path
import shutil
import subprocess
import wave

import numpy as np
import skia
import ink
import themes
import voice

PRESETS = Path(__file__).resolve().parents[1] / "presets" / "identities"
ROOT_KEYS = {"theme", "series", "voice_style", "voice_ref", "voice_seed", "chime"}
POSES = {"idle", "blink", "talk", "point", "point_talk"}
AUDIO = {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".aac", ".opus"}
TONES = {"ping": [79], "up": [72, 79], "down": [74, 67], "tap": [63]}
STYLES = {"warm", "bright"}
HZ, STEP = voice.HZ, voice.STRIDE


def _number(x, low, high, field):
    if type(x) not in (float, int) or not low <= x <= high:
        raise ValueError(f"{field} 应在 {low} 和 {high} 之间")
    return x


def _object(data, keys, label):
    if not isinstance(data, dict) or set(data) - keys:
        raise ValueError(f"{label} 仅支持 " + "、".join(sorted(keys)))


def _path(directory, name, extensions):
    if not isinstance(name, str) or not name or Path(name).anchor or ".." in Path(name).parts:
        raise ValueError("请用工程内相对路径 " + str(name))
    file = (directory / name).resolve()
    if not file.is_relative_to(directory) or file.suffix.lower() not in extensions:
        raise ValueError("请检查文件位置或格式 " + name)
    if not file.is_file():
        raise FileNotFoundError(file)
    return file


def _tone(line, scene):
    """Select the pitch contour using the same values as the shot."""
    fx = line.get("sfx") if isinstance(line, dict) else None
    if fx is None or fx is False:
        return None
    if isinstance(fx, dict):
        _object(fx, {"change"}, "sfx")
        pair = fx.get("change")
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError("sfx.change 需要两个数或本镜 values 中的两个键名")
        numbers = []
        for k in pair:
            value = scene.get("values", {}).get(k) if isinstance(k, str) else k
            if type(value) not in (float, int) or not math.isfinite(value):
                raise ValueError(f"sfx.change 缺少有效数值 {k}")
            numbers.append(value)
        a, b = numbers
        return "up" if b > a else "down" if b < a else "tap"
    if not isinstance(fx, str) or fx not in TONES:
        raise ValueError("sfx 可选 ping、up、down、tap 或含 change 的对象")
    return fx


def resolve(spec, directory, override=None):
    """Return a new spec. Only the runtime copy has resolved paths or audio motion."""
    directory = Path(directory).resolve()
    source = spec.get("identity", {})
    if source is False or source is None:
        source = {}
    if isinstance(source, str):
        source = {"profile": source}
    keys = ROOT_KEYS | {"logo", "actor", "music", "sfx_gain", "open_sound"}
    _object(source, keys | {"profile"}, "identity")
    cfg = dict(source)
    name = cfg.pop("profile", None)
    name = override if override is not None else name
    assets = set()

    def local(file, extensions):
        path = _path(directory, file, extensions)
        assets.add(path.relative_to(directory).as_posix())
        return path

    if name is not None:
        if name in ("business", "training"):
            path = PRESETS / (name + ".json")
        else:
            path = local(name, {".json"})
        base = json.loads(path.read_text(encoding="utf-8-sig"))
        _object(base, keys, "identity profile")
        cfg = {**base, **cfg}

    result = dict(spec)
    if "theme" in cfg:
        themes.get_theme(cfg["theme"])
        result.pop("accent", None)
    for k in ROOT_KEYS.intersection(cfg):
        result[k] = cfg.pop(k)
    if result.get("voice_ref") and "voice_ref" in source:
        local(result["voice_ref"], {".wav"})
    elif result.get("voice_ref") and name is not None and "voice_ref" in base:
        local(result["voice_ref"], {".wav"})
    if result.get("series") is not None and (not isinstance(result["series"], str) or "\n" in result["series"]):
        raise ValueError("series 需要单行文字")
    if type(result.get("chime", True)) is not bool:
        raise ValueError("chime 需要布尔值")

    def art(file):
        path = local(file, {".png", ".gif"})
        _frames(str(path), path.stat().st_mtime_ns)
        return str(path)

    mark = cfg.get("logo", False)
    if mark is not False and mark != "spark":
        cfg["logo"] = art(mark)
    actor = cfg.get("actor", False)
    if actor is not False:
        if isinstance(actor, str):
            actor = {"idle": actor}
        _object(actor, POSES | {"speaker"}, "actor")
        if "speaker" in actor and (not isinstance(actor["speaker"], str) or not actor["speaker"]):
            raise ValueError("actor.speaker 需要角色名")
        if actor.get("idle") == "spark":
            _object(actor, {"idle", "speaker"}, "内置星灯")
        elif not actor.get("idle"):
            raise ValueError("actor.idle 需要默认角色图")
        cfg["actor"] = {k: art(v) if k in POSES and not (k == "idle" and v == "spark") else v for k, v in actor.items()}
    gestures = ("point", "nod", "blink")
    character = spec.get("character")
    if character is not False and character is not None:
        if actor:
            raise ValueError("一集只能同时使用一位出镜角色，请关闭 identity.actor 或 character")
        import characters
        if isinstance(character, str):
            local(character, {".json"})
        result["_character"] = characters.load(character, directory)
        result["scenes"] = [dict(v, _host_side=result["_character"]["position"])
                            if v.get("view") == "host" else v for v in spec.get("scenes", [])]
        gestures = characters.POSES + ("blink",)

    music = cfg.get("music", False)
    if music is not False:
        if isinstance(music, str):
            music = {"style": music} if music in STYLES else {"file": music}
        _object(music, {"style", "file", "gain", "duck", "start"}, "music")
        if ("file" in music) == ("style" in music):
            raise ValueError("music 需要指定 style 或 file 二选一")
        music = {"gain": .046, "duck": .32, **music}
        if "file" in music:
            music["file"] = str(local(music["file"], AUDIO))
        elif music["style"] not in ("warm", "bright"):
            raise ValueError("原声配乐 style 可选 warm 或 bright")
        _number(music["gain"], 0, .3, "music.gain")
        _number(music["duck"], 0, 1, "music.duck")
        if music.get("start") != "after_first_line":
            _number(music.get("start", 0), 0, 60, "music.start")
        cfg["music"] = music
    sound = cfg.get("open_sound", False)
    if sound is not False:
        if isinstance(sound, str):
            sound = {"tone": sound} if sound in TONES else {"file": sound}
        _object(sound, {"tone", "file", "gain"}, "open_sound")
        if ("file" in sound) == ("tone" in sound):
            raise ValueError("open_sound 需要指定 tone 或 file 二选一")
        sound = {"gain": .12, **sound}
        _number(sound["gain"], 0, .3, "open_sound.gain")
        if "file" in sound:
            sound["file"] = str(local(sound["file"], AUDIO))
        elif not isinstance(sound["tone"], str) or sound["tone"] not in TONES:
            raise ValueError("open_sound.tone 可选 ping、up、down 或 tap")
        cfg["open_sound"] = sound if sound["gain"] else False
    _number(cfg.get("sfx_gain", .055), 0, .3, "sfx_gain")
    for scene in spec.get("scenes", []):
        if scene.get("view") == "host":
            if not result.get("_character"):
                raise ValueError("host 需要工程顶层 character 对象")
            if not isinstance(scene.get("headline"),str) or not scene["headline"].strip():
                raise ValueError("host 需要 headline")
        for line in scene.get("lines", []):
            if isinstance(line, dict):
                if line.get("gesture") is not None and line["gesture"] not in gestures:
                    raise ValueError("gesture 可选 " + "、".join(gestures))
                if result.get("_character") and "expression" in line and line["expression"] not in characters.EXPRESSIONS:
                    raise ValueError("expression 可选 " + "、".join(characters.EXPRESSIONS))
                _tone(line, scene)
    if name is not None:
        result["identity"] = {**source, "profile": name}
    result["_identity"] = {**cfg, "_files": sorted(assets)}
    return result


def files(spec, directory):
    """Project-relative names for archiving, including a user-defined profile."""
    data = spec if "_identity" in spec else resolve(spec, directory)
    return [Path(f) for f in data["_identity"]["_files"]]


@lru_cache(maxsize=12)
def _frames(path, mtime):
    """Skia decodes GIF disposal and partial frames. Keep native GIF delays."""
    codec = skia.Codec.MakeFromData(Path(path).read_bytes())
    if codec is None:
        raise ValueError("无法打开角标或角色图 " + path)
    count = codec.getFrameCount()
    w, h = codec.getInfo().width(), codec.getInfo().height()
    if count < 1 or count > 900 or count * w * h > 25_000_000:
        raise ValueError("角标或角色图过大，请先缩小尺寸或减少帧数 " + path)
    info = skia.ImageInfo.MakeN32Premul(w, h)
    buf = np.empty((h, w, 4), np.uint8)
    timings = codec.getFrameInfo()
    images, ends = [], []
    elapsed = 0
    for i in range(count):
        opt = skia.Codec.Options()
        opt.fFrameIndex = i
        if codec.getPixels(info, buf, w * 4, opt) != skia.Codec.kSuccess:
            raise ValueError("无法解码角标或角色图 " + path)
        images.append(skia.Image.fromarray(buf, alphaType=skia.kPremul_AlphaType, copy=True))
        elapsed += max(10, timings[i].fDuration) if timings else 100
        ends.append(elapsed)
    return images, ends


def _image(d, path, x, y, size, t):
    images, ends = _frames(path, Path(path).stat().st_mtime_ns)
    frame = images[bisect.bisect_right(ends, t * 1000 % ends[-1])]
    k = size / max(frame.width(), frame.height())
    w, h = k * frame.width(), k * frame.height()
    d.c.drawImageRect(frame, skia.Rect.MakeXYWH(x-w/2, y-h/2, w, h),
                      skia.SamplingOptions(skia.FilterMode.kLinear), skia.Paint(Alphaf=d.op))


def logo(d, spec, x, y, size, t=0):
    mark = spec.get("_identity", {}).get("logo")
    if not mark:
        return False
    if mark == "spark":
        with d.pose(x, y, size/100):
            d.rect(-44, -42, 88, 84, d.key, 25)
            d.rect(-37, -35, 74, 70, d.palette.shade, 20)
            with d.pose(angle=7*math.sin(2*t)):
                d.star(-4, 3, 31, d.palette.highlight)
                d.star(20, -20, 10, ink.PAPER)
    else:
        _image(d, mark, x, y, size, t)
    return True


def chrome(spec):
    """Reserve only the header slots to be redrawn. Never hide the source note."""
    cfg = spec.get("_identity", {})
    if not cfg.get("logo") and not cfg.get("actor") and not spec.get("_character"):
        return spec
    result = spec.copy()
    if cfg.get("logo"):
        result.pop("series", None)
    if cfg.get("actor") or spec.get("_character"):
        result.pop("note", None)
    return result


def spark(d, mouth=0, blink=False, point=0):
    """Original pocket lantern. Local coordinates are centred in a 100px square."""
    dark, cream, gold = "#43182A", "#FFFBDB", "#FFC14E"
    d.glow(0, 0, 70, gold, .38)
    d.arc(0, -31, 11, 175, 190, gold, 3)
    d.line(0, 23, 0, 40, gold, 4)
    d.star(0, 39, 8, gold)
    d.oval(32, 18, 7, 11, dark)
    d.oval(32, 17, 6, 10, gold)
    d.rect(-36, -31, 72, 61, dark, 25)
    d.grad(-34, -29, 68, 57, "#FF8B32", "#E32929", 24, vertical=True)
    for x in (-20, 20):
        d.oval(x, 0, 10, 26, gold, .5, 1.3)
    d.rect(-18, -34, 36, 7, gold, 3)
    d.rect(-17, 27, 34, 6, gold, 3)
    d.rect(-30, -18, 60, 39, cream, 17)
    d.star(1, -23, 9, cream)
    look = -3 * point
    for x in (-12, 12):
        d.oval(x * 1.49, 8, 5, 2.4, "#FC9877", .75)
        if blink:
            d.line(x-3, 0, x+3, 0, dark, 2)
        else:
            d.oval(x + look, -1, 3.5, 5.1, dark)
            d.disc(x + look + 1, -3, 1.25, cream)
    if mouth > .13:
        d.oval(look, 8, 4.8, 1.3+4*mouth, dark)
        d.oval(look, 8+2*mouth, 2.8, 1.6*mouth, "#FA7870")
    else:
        d.arc(look, 5, 4, 20, 140, dark, 1.7)
    with d.pose(-32, 17, 1, 76 * point):
        d.oval(0, 0, 7, 11, dark)
        d.oval(0, 0, 6, 10, gold)
        if point > 0:
            d.line(0, 3, 0, 4 + point*22, cream, 1.9)
            d.star(0, 4 + point*22, 6*point, gold)


def draw(d, st, spec):
    cfg = spec.get("_identity", {})
    vertical = spec.get("aspect") == "9:16"
    t = st.n/30
    y = 106 if vertical else 77
    silent = spec.get("_silent_stage")
    if not silent and logo(d, spec, 93 if vertical else 107, y, 77 if vertical else 70, t):
        d.txt(147 if vertical else 158, y, spec.get("series", ""), 36 if vertical else 32,
              ink.PAPER, limit=430 if vertical else 755)
    actor = cfg.get("actor")
    if spec.get("_character"):
        import characters
        characters.draw(d, st, spec)
        return
    if not actor:
        return
    # On a dedicated stage the guide and the visual example face one another.
    stage = st.part.get("view") == "training"
    if stage:
        x, cy, size = (780, 416, 335) if vertical else (1488, 488, 478)
    else:
        x, cy, size = (938, 105, 144) if vertical else (1780, 74, 122)
    right = (1014 if vertical else 1830) if stage else x-size*.7
    d.txt(right, y, "" if silent else spec.get("note", ""), 31 if vertical else 29, ink.SOFT, "right",
          limit=right-(634 if vertical else 956))
    line = st.lines[st.beat]
    raw = spec["scenes"][st.i]["lines"][st.beat]
    gesture = raw.get("gesture") if isinstance(raw, dict) else None
    age = (st.n - line.get("hit", line["start"]))/30
    on = 0 <= age < 1.25
    point = ink.ease(age/.19)*ink.ease((1.25-age)/.28) if gesture == "point" and on else 0
    blink = (st.n+27) % 109 < 4 or (gesture == "blink" and 0 <= age < .15)
    nod = math.sin(math.pi*age/.36)**2 if gesture == "nod" and 0 <= age < .36 else 0
    level = cfg.get("_mouth", ())
    mouth = level[st.n] if st.n < len(level) else 0
    if not line["start"] <= st.n < line["end"] or actor.get("speaker", line.get("speaker")) != line.get("speaker"):
        mouth = 0
    with d.pose(x, cy+size*(.021*math.sin(3*t)+.06*nod), size/100, -5*point+6*nod):
        if actor["idle"] == "spark":
            spark(d, mouth, blink, point)
        else:
            choices = []
            if blink:
                choices.append("blink")
            if point > .3:
                if mouth > .25:
                    choices.append("point_talk")
                choices.append("point")
            if mouth > .25:
                choices.append("talk")
            path = next((actor[k] for k in choices if k in actor), actor["idle"])
            _image(d, path, 0, 0, 100, t)



def _note(buf, at, midi, volume, decay, length):
    start = round(at*HZ)
    t = np.arange(min(len(buf)-start, round(HZ*length)), dtype=np.float32)/HZ
    phase = t * (2*math.pi*440*2**((midi-69)/12))
    env = (1-np.exp(-180*t))*np.exp(-decay*t)*np.minimum(1, (length-t)*20)
    buf[start:start+len(t)] += volume*env*(np.sin(phase)+.17*np.sin(2*phase)+.07*np.sin(3*phase))


def _score(count, music):
    if "file" in music:
        buf = subprocess.check_output(["ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist",
                "file,pipe", "-stream_loop", "-1", "-i", music["file"], "-vn", "-ac", "1",
                "-ar", str(HZ), "-t", str(count/HZ), "-f", "f32le", "-"], timeout=max(60, count/HZ))
        song = np.frombuffer(buf, "<f4").copy()
        if len(song) < count-4 or not np.isfinite(song).all():
            raise ValueError("配乐解码失败，请用普通音频文件")
        return np.pad(song[:count], (0, max(0, count-len(song))))
    style = music["style"]
    bright = style == "bright"
    beat = 60/(103 if bright else 82)
    chords = [(50, 57, 64, 66), (47, 57, 62, 66), (43, 54, 59, 62), (45, 52, 59, 61)]
    duration = count/HZ
    song = np.zeros(count, np.float32)
    for bar in range(math.ceil(duration/(4*beat))):
        start = bar*4*beat
        chord = chords[bar%4]
        for k, key in enumerate(chord):
            _note(song, start+.058*k, key, .59 if not k else .28, 1.65, beat*4.45)
        for sub, degree in [(1.5, 1), (2, 2), (3, 3 if bar%2 == 0 else 2)]:
            _note(song, start+sub*beat, chord[degree]+(12 if bright else 0), .38, 4.1, beat*1.9)
    return song


def _duck(track, amount):
    """Start attenuating before speech and ease back during longer pauses."""
    n = track["frames"]
    gains = np.ones(n, np.float32)
    for panel in track["panels"]:
        for line in panel["lines"]:
            a, b = line["start"], line["end"]
            lo, hi = max(0, a-5), min(n, b+13)
            f = np.arange(lo, hi)
            quiet = np.clip(np.maximum((a-f)/5, (f-b)/13), 0, 1)
            gains[lo:hi] = np.minimum(gains[lo:hi], amount+(1-amount)*quiet)
    return gains


def _opening(sound, track):
    """A single foreground cue, never looped, trimmed only in the mix."""
    count = min(track["frames"]*STEP, HZ*3)
    if "file" in sound:
        try:
            buf = subprocess.check_output(["ffmpeg", "-v", "error", "-nostdin",
                "-protocol_whitelist", "file,pipe", "-i", sound["file"], "-vn", "-ac", "1",
                "-ar", str(HZ), "-t", str(count/HZ), "-f", "f32le", "-"], timeout=30)
        except subprocess.SubprocessError as exc:
            raise ValueError("开场原声无法解码，请检查音频文件") from exc
        cue = np.frombuffer(buf, "<f4")[:count].copy()
    else:
        cue = np.zeros(min(count, round(.63*HZ)), np.float32)
        for i, key in enumerate(TONES[sound["tone"]]):
            _note(cue, i*.105, key, 1, 8.4, .51)
    if not len(cue) or not np.isfinite(cue).all() or np.max(np.abs(cue)) < 1e-6:
        raise ValueError("开场原声为空或开头静音，请选取有效的前三秒")
    # Cap peaks without lifting a quiet source or normalising a single transient.
    cue *= min(1, sound["gain"]/float(np.max(np.abs(cue))))
    attack, release = min(len(cue)//2, 88), min(len(cue)//2, round(.055*HZ))
    if attack:
        cue[:attack] *= np.linspace(0, 1, attack, dtype=np.float32)
    if release:
        cue[-release:] *= np.linspace(1, 0, release, dtype=np.float32)
    curve = _duck(track, .12)
    cue *= np.interp(np.arange(len(cue))/STEP, np.arange(len(curve)), curve)
    return cue


def mix(out, track, spec, audition=False):
    """Read a freshly built voice track. Animation uses speech before music."""
    out = Path(out)
    cfg = spec.get("_identity", {})
    music = cfg.get("music")
    sound = cfg.get("open_sound")
    gain = cfg.get("sfx_gain", .055)
    events = []
    if track.get("follow") and not track.get("brand") and music and music["gain"] and gain:
        events.append({"frame": track["panels"][-1]["end"]+16, "tone": "ping"})
    for p, scene in zip(track["panels"], spec["scenes"]):
        for cue, line in zip(p["lines"], scene["lines"]):
            fx = _tone(line, scene)
            if fx and gain:
                events.append({"frame": cue.get("hit", cue["start"]), "tone": fx})
    if not music and not sound and not events and not cfg.get("actor") and not spec.get("_character"):
        return
    path = out/"voice.wav"
    with wave.open(str(path), "rb") as f:
        if (f.getnchannels(), f.getframerate(), f.getsampwidth(), f.getnframes()) != (1, HZ, 2, track["frames"]*STEP):
            raise ValueError("混音需要与画面等长的单声道 44100 Hz PCM16")
        samples = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(np.float32)/32768
    if cfg.get("actor") or spec.get("_character"):
        rms = np.sqrt(np.mean(samples.reshape(-1, STEP)**2, axis=1))
        level = np.clip((rms-.009)*8.5, 0, 1)**.77
        cfg["_mouth"] = np.convolve(np.pad(level, 1), [.18, .6, .22], "valid").tolist()
    draft = all(cue["source"] == "rough" for p in track["panels"] for cue in p["lines"])
    if audition or draft or (not music and not sound and not events):
        return
    report = {"music": (music.get("style") or Path(music["file"]).name) if music else None, "events": events}
    if sound:
        cue = _opening(sound, track)
        samples[:len(cue)] += cue
        source = {"tone": sound["tone"]} if "tone" in sound else {"file": Path(sound["file"]).name}
        report["open_sound"] = dict(source, frame=0, samples=len(cue), gain=sound["gain"])
    if music:
        start = music.get("start", 0)
        frame = (track["panels"][0]["lines"][0]["end"] if start == "after_first_line"
                 else round(start*voice.FPS))
        if "start" in music:
            report["music_start_frame"] = frame if frame < track["frames"] else None
    if music and frame < track["frames"]:
        song = _score(len(samples)-frame*STEP, music)
        rms = float(np.sqrt(np.mean(song*song)))
        if not math.isfinite(rms) or rms < 1e-6:
            raise ValueError("配乐为空或全程静音")
        scale = music["gain"]/rms
        if sound or frame:
            scale = min(scale, .24/float(np.max(np.abs(song))))
        song *= scale
        frames = _duck(track, music["duck"])[frame:]
        ramp = np.linspace(0, 1, STEP, endpoint=False, dtype=np.float32)
        # Interpolate in blocks to avoid per-sample float64 time arrays.
        for i in range(0, len(frames), 500):
            g = frames[i:i+500]
            slope = frames[np.minimum(len(frames)-1, np.arange(i+1, i+len(g)+1))]-g
            song[i*STEP:(i+len(g))*STEP].reshape(-1, STEP)[:] *= g[:, None]+slope[:, None]*ramp
        fade = np.linspace(0, 1, min(len(song)//2, HZ), dtype=np.float32)
        song[:len(fade)] *= fade
        song[-len(fade):] *= fade[::-1]
        samples[frame*STEP:] += song
    for event in events:
        for i, key in enumerate(TONES[event["tone"]]):
            _note(samples, event["frame"]/30+i*.105, key, gain, 8.4, .51)
    samples *= min(1, .97/max(.001, float(np.max(np.abs(samples)))))
    shutil.copyfile(path, out/"dry.wav")
    voice.save_wave(out/"mix.partial.wav", samples)
    (out/"mix.partial.wav").replace(path)
    (out/"mix.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
