"""Pre-voice shot rehearsal. Never writes to the episode or calls a synthesizer."""
from copy import deepcopy
from functools import wraps
from pathlib import Path
import re
import tempfile

import numpy as np
import skia

import casebook
import ink
import quality
import retention
import studio
import takes
import voice

# Clock starts at the first content frame, after any requested brand animation.
SAMPLES = (0, 15, 30, 55, 89)
VERBS = re.compile(r"追平|持平|反超|超过|不变|没变|一样|翻倍|多赚|少赚|多卖|少卖|"
                   r"增加|减少|上升|下降|降到|涨到|多了|少了|剩下|相差|回来|换成|抵消|扣掉")
QUANTITY = re.compile(r"(?:[零一二两三四五六七八九十百千万亿\d]+(?:[点.]\d+)?)\s*(?:元|块|杯|人|份|单|次|天|%)")


def _word(row, line):
    """Use a stable literal, never freeze a resolved number from a live formula."""
    if any(k in line for k in ("sync", "parts", "emphasis")):
        return None
    read = line.get("read", line["text"])
    literal = row.get("read", row["text"])
    if not isinstance(literal, str):
        return None
    if "action_word" in row:
        key = row["action_word"]
        if (isinstance(key, str) and key.strip() and key in literal and
                isinstance(line.get("action_word"), str) and line["action_word"] in read):
            return key, "读稿指定动作词"
        return None
    literal = re.sub(r"{{.*?}}", " ", literal)
    for pattern, reason in ((VERBS, "读稿中的变化动作"), (QUANTITY, "读稿中带单位的数量")):
        # The first occurrence is what the engine synchronizes to.
        for match in pattern.finditer(literal):
            key = match.group()
            if read.count(key) == 1 and quality.normalize(read).count(quality.normalize(key)) == 1:
                return key, reason
    return None


def _protected(scene):
    return scene.get("locked") or any(
        isinstance(row, dict) and (row.get("locked") or row.get("audio") or row.get("selected_take"))
        for row in scene["lines"])


def _pace(raw, spec, changes):
    def put(obj, field, value, reason, line=None):
        if field not in obj:
            obj[field] = value
            changes.append(dict(scene=i+1, line=line, field=field, value=value, reason=reason))

    for i, (scene, resolved) in enumerate(zip(raw["scenes"], spec["scenes"])):
        if _protected(resolved) or not isinstance(scene, dict):
            continue
        end = i == len(spec["scenes"])-1
        role = resolved.get("role", "hook" if not i else "decision" if end else "mechanism")
        if not i:
            put(scene, "lead", 0, "开场直接进入问题")
        else:
            put(scene, "lead", .19 if role == "test" else .24, "转镜后留出辨认主体的时间")
        if end or role == "decision":
            put(scene, "tail", .68, "让结论停留")
        elif role == "hook":
            put(scene, "tail", .12, "提问后接解释")
        else:
            put(scene, "tail", .38 if role == "test" else .27, "看清变化再切镜")
        for j, (source, actual) in enumerate(zip(scene["lines"], resolved["lines"])):
            row = {"text": source} if isinstance(source, str) else source
            if not isinstance(row, dict) or "text" not in row:
                continue
            line = voice.line_info(actual)
            key = _word(row, line)
            if key:
                put(row, "sync", *key, j+1)
            if not {"pause", "parts", "sync"} & line.keys():
                text = line["text"].rstrip()
                if text.endswith(("？", "?")):
                    put(row, "pause", .28, "给观众猜答案", j+1)
                elif text.endswith(("，", ",")):
                    put(row, "pause", .09, "上下句连读", j+1)
                elif role in ("decision", "test") or QUANTITY.search(text):
                    put(row, "pause", .21, "留时间核对结果", j+1)
                else:
                    put(row, "pause", .14, "句间换气", j+1)
            if len(row) > 1:
                scene["lines"][j] = row


class _Stage:
    """Observe one frame's actual draw calls. No global patches or second render pass."""
    def __init__(self, w, h, spec):
        self.background = studio.background(w, h, spec)
        self.vw, self.vh = self.background.vw, self.background.vh
        self.key, self.theme = self.background.key, self.background.theme
        self.w, self.h = w, h
        self.pixels, self.canvas = ink.sheet(w, h)

    def draw(self, d, seconds):
        self.background.draw(d, seconds)
        self.base = self.pixels[:, :, :3].astype(np.int16)
        self.labels = {}
        original = d.txt

        @wraps(original)
        def record(x, y, txt, sz, h=ink.PAPER, align="left", a=1, num=False, limit=None):
            width = original(x, y, txt, sz, h, align, a, num, limit)
            if width and d.op*a >= .56:
                matrix = d.c.getTotalMatrix()
                pt = matrix.mapXY(x+width*{"left":.5, "center":0, "right":-.5}[align], y)
                if 0 <= pt.x() < self.w and 0 <= pt.y() < self.h:
                    size = sz*min(1, limit/max(1, ink.measure(txt, sz, num))) if limit else sz
                    # Compare label heights on a common short edge of 360 pixels.
                    px = round(matrix.mapRadius(size)*360/min(self.w, self.h), 1)
                    word = str(txt).strip()
                    self.labels[word] = max(px, self.labels.get(word, 0))
            return width
        d.txt = record

    def sample(self, spec, track, views, index, n):
        studio.render_frame(self.canvas, self.w, self.h, self, spec, track, index, n, views)
        delta = np.abs(self.base-self.pixels[:, :, :3]).max(axis=2)
        # Discard peripheral ribbons and small corner presenters. Contrast against
        # the *same* frame's empty stage removes moving background particles.
        area = delta[self.h//9:-self.h//9, self.w//14:-self.w//14] > 56
        return self.canvas.makeImageSnapshot(), area, self.labels


def _grow(mask, radius):
    # A small tolerance for the default camera move, hinting and edge jitter.
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (radius, radius)
        padded = np.pad(mask, pad)
        mask = np.lib.stride_tricks.sliding_window_view(padded, radius*2+1, axis=axis).any(axis=-1)
    return mask


def _readiness(relevant, caption):
    visible = [f["frame"] for f in relevant if .012 <= f["coverage"] <= .84]
    first = visible[0] if visible else None
    hold = len(visible)/sum(f["frame"] >= first for f in relevant) if visible else 0.
    # A single flash or disappearance must not earn the same motion credit
    # as a foreground that remains visible while it changes.
    motion = max((b["movement"] for a,b in zip(relevant, relevant[1:])
                  if a["frame"] in visible and b["frame"] in visible), default=0)
    texts = set(t for f in relevant for t in f["labels"])
    numbers = {n for s in texts for n in re.findall(r"\d+(?:\.\d+)?", s)}
    caption_numbers = set(re.findall(r"\d+(?:\.\d+)?", caption))
    caption = quality.normalize(caption)
    overlap = sorted((numbers & caption_numbers) | {
        word for s in texts for word in re.findall(r"[\u4e00-\u9fff]{2,}", s) if word in caption})
    crowded = any(sum(map(len, f["labels"])) > 45 or f["small"] > 6 for f in relevant)
    ready = 0 if first is None else hold*max(.1, 1-first/60)
    moving = min(1, motion/.023)
    # No extra credit for unrelated labels, dates or a stray quantity on a receipt.
    first_frame = first == 0 and len(visible)>1
    score = 50*ready + 28*moving + 12*first_frame + 10*bool(overlap) - 14*crowded
    cautions = []
    if first is None or first > 15:
        cautions.append("请看首半秒是否已有主体")
    if first is not None and hold < .6:
        cautions.append("主体可见时间较短，请确认能否看清")
    if motion < .003:
        cautions.append("主体轮廓变化少，请确认动作是否可见")
    if crowded:
        cautions.append("请检查小字与文字密度")
    if not texts:
        cautions.append("未采到可读文字，请人工判断图形叙事")
    return dict(score=round(score, 1), first_visible_frame=first, visible_frames=visible, motion_peak=motion,
                overlap=overlap, crowded=crowded, cautions=cautions)


def _opening(spec, views, track, hook, visible=()):
    scene = spec["scenes"][0]
    clean = {**spec, "_silent_stage": True, "burn": False}
    w, h = studio.dimensions(spec, 216 if spec.get("aspect") == "9:16" else 180)
    stage = _Stage(w, h, spec)
    panels = track["panels"]
    start = panels[0]["start"]
    previous, records, images = None, [], []
    for offset in SAMPLES:
        n = start+offset
        index = next((i for i, p in enumerate(panels) if n < p["end"]), None)
        if index is None:
            images.append(None)
            continue
        image, mask, labels = stage.sample(clean, track, views, index, n)
        images.append(image)
        # Do not let a cut or fade into a later shot win the opening audition.
        relevant = index == 0 and (len(panels) == 1 or n < panels[0]["end"]-5)
        movement = 0.
        if relevant and previous is not None:
            radius = round(h*.024) if offset == 15 and w > h else 2
            movement = float(((mask & ~_grow(previous, radius)) |
                              (previous & ~_grow(mask, radius))).mean())
        previous = mask
        records.append(dict(frame=offset, scene=index+1, scored=relevant,
                            coverage=round(float(mask.mean()), 4), movement=round(movement, 4),
                            labels=[s for s, px in labels.items() if px >= 13][:24],
                            small=sum(px < 13 for px in labels.values())))
    caption = "".join(c["text"] for c in panels[0]["lines"])
    evidence = _readiness([r for r in records if r["scored"]], caption)
    if visible:
        evidence["comparison"]=retention.evidence(records,visible)
    return dict(hook=hook, view=scene["view"], frames=records, **evidence), images


def _grid(checks, name, header, headings, rows, w, h):
    pad, gap, stride = 24, 8, h+50
    width = 2*pad+len(headings)*(w+gap)-gap
    page = skia.Surface(width, 90+stride*len(rows)+pad)
    canvas = page.getCanvas()
    canvas.clear(ink.color("#0D0D1A"))
    d = ink.Brush(canvas)
    d.txt(pad, 28, header, 24, limit=width-2*pad)
    for j, heading in enumerate(headings):
        d.txt(pad+j*(w+gap)+w/2, 71, heading, 17, ink.SOFT, "center")
    for i, (title, images, active) in enumerate(rows):
        y = 90+i*stride
        d.txt(pad, y+20, title, 19, ink.SEA if active else ink.PAPER, limit=width-2*pad)
        for j, image in enumerate(images):
            x = pad+j*(w+gap)
            d.rect(x, y+40, w, h, "#171729")
            if image is not None:
                canvas.drawImage(image, x, y+40)
            else:
                d.txt(x+w/2, y+40+h/2, "—", 22, ink.SOFT, "center")
    page.makeImageSnapshot().save(str(checks/name), skia.kPNG)


def _main_beat(scene, panel):
    def priority(j):
        cue = panel["lines"][j]
        line = voice.line_info(scene["lines"][j])
        payoff = (not line["text"].rstrip().endswith(("？", "?")) and
                  re.search("追平|打平|持平|反超|还差|相抵|抵消|多赚|少赚|超过|低于", line["text"]))
        return ("hit" in cue, bool(line.get("action_word")), line.get("delivery") == "落点",
                bool(payoff), bool(line.get("gesture") or line.get("sfx")), -j)
    return max(range(len(panel["lines"])), key=priority)


def beats(spec, track, views, checks):
    """Render one main beat per shot. Can be repeated later against actual audio."""
    checks = Path(checks)
    checks.mkdir(parents=True, exist_ok=True)
    clean = {**spec, "_silent_stage": True, "burn": False}
    w, h = studio.dimensions(spec, 270 if spec.get("aspect") == "9:16" else 234)
    pixels, surface = ink.sheet(w, h)
    back = studio.background(w, h, spec)
    panels = track["panels"]
    rough = any(c.get("source") == "rough" for p in panels for c in p["lines"])
    records = []
    for start in range(0, len(panels), 6):
        rows = []
        file = "beats.png" if not start else f"beats-{start//6+1:02d}.png"
        for i in range(start, min(start+6, len(panels))):
            scene, panel = spec["scenes"][i], panels[i]
            j = _main_beat(scene, panel)
            cue, line = panel["lines"][j], voice.line_info(scene["lines"][j])
            anchor = cue.get("hit", cue["start"])
            # A hit is the start of the animation. Sampling just before it and
            # exactly on it often produced two copies of the same still.
            stop = panel["end"]-(6 if i < len(panels)-1 else 1)
            if j+1 < len(panel["lines"]):
                following = panel["lines"][j+1]
                stop = min(stop, following.get("hit", following["start"])-1)
            last = max(anchor, min(stop, anchor+26))
            times = [anchor, anchor+min(10, (last-anchor)//2), last]
            images = []
            for n in times:
                studio.render_frame(surface, w, h, back, clean, track, i, n, views)
                images.append(surface.makeImageSnapshot())
            word = line.get("sync", line.get("emphasis") or next(
                (part["emphasis"] for part in line.get("parts", []) if part.get("emphasis")), None))
            if "hit" not in cue:
                word = None
            label = f"「{word}」" if isinstance(word, str) else "句首" if word is None else f"句内 {word:g} 秒"
            title = f"{i+1:02d}   {panel['chapter']}     {anchor/voice.FPS:.2f} 秒  ·  {label}     {cue['text']}"
            rows.append((title, images, False))
            records.append(dict(scene=i+1, line=j+1, view=panel["view"], frames=times, image=file,
                                source=cue.get("hit_source", "line"), sync=word, text=cue["text"],
                                timing="draft" if rough else "recorded"))
        _grid(checks, file, "关键动作  ·  估时" if rough else "关键动作  ·  实录",
              ("动作起点", "进行中", "稍后"), rows, w, h)
    return records


def _preferred(candidates):
    current = candidates[0]
    eligible = [c for c in candidates if c["first_visible_frame"] is not None]
    if not eligible:
        return current["hook"]
    # Reward sustained simultaneous evidence, never a flash. Use the ordinary
    # comparison when the artist drew text as paths and it cannot be inspected.
    clear=[c for c in eligible if c.get("comparison",{}).get("repeated_from") is not None
           and c["comparison"]["repeated_from"]<=30 and not c.get("crowded",False)]
    if clear and current not in clear:
        return max(clear,key=lambda c:c["score"])["hook"]
    if clear:eligible=clear
    best = max(eligible, key=lambda c: c["score"])
    # Do not flip near-ties or use a busy blank/flash as an opening.
    if current["first_visible_frame"] is not None and best["score"] < current["score"]+5:
        return current["hook"]
    return best["hook"]


def plan(raw, root, checks, *, art=False, fresh=False, visible=()):
    """Return (editable copy, evidence). The caller decides whether to commit the copy."""
    root, checks = Path(root), Path(checks)
    checks.mkdir(parents=True, exist_ok=True)
    resolved = takes.apply(root, casebook.resolve(raw))
    planned, changes = deepcopy(raw), []
    if fresh and not resolved.get("locked"):
        _pace(planned, resolved, changes)
    first = resolved["scenes"][0]
    count = len(first.get("alternatives", [])) or 1
    current = raw.get("hook", 1)
    if type(current) is not int or current not in range(1, count+1):
        raise ValueError("未定义对应的开场方案")
    fixed = "hook" in raw or resolved.get("locked") or _protected(first)
    choices, failed, demos, clocks = [], [], {}, {}
    with tempfile.TemporaryDirectory(dir=checks) as scratch:
        for k in range(1, count+1):
            try:
                spec, views, _ = studio.compile_spec({**planned, "hook": k}, root, art)
                scene = spec["scenes"][0]
                # Alternatives share the same lines. Reuse the rough clock unless
                # the alternative also directs its own entrance or hold.
                key = (scene.get("lead"), scene.get("tail"))
                if key not in clocks:
                    clocks[key] = voice.build(spec, root, Path(scratch), draft=True)
                track = deepcopy(clocks[key])
                track["panels"][0]["view"] = scene["view"]
                evidence, images = _opening(spec, views, track, k,visible)
                demo = (spec, views, track, images)
            except Exception as exc:
                # Only a new, unpinned draft may fall back from an unusable
                # first choice. Preserve a failing explicit choice for repair.
                if (k == current and (fixed or not fresh)) or (k == count and not choices):
                    raise
                failed.append(dict(hook=k, error=str(exc)))
                continue
            choices.append(evidence)
            demos[k] = demo
    recommended = _preferred(choices)
    selected = recommended if fresh and not fixed else current
    if selected != current:
        planned["hook"] = selected
        changes.append(dict(scene=1, line=None, field="hook", value=selected,
                              reason="优先让关键对照同时可见，再比较首帧、主体变化和文字密度"))
    spec, views, track, _ = demos[selected]
    w, h = studio.dimensions(spec, 216 if spec.get("aspect") == "9:16" else 180)
    for start in range(0, len(choices), 6):
        file = "openings.png" if not start else f"openings-{start//6+1:02d}.png"
        rows = []
        for choice in choices[start:start+6]:
            k = choice["hook"]
            tag = "采用" if k == selected else "建议复看" if k == recommended else ""
            choice["image"] = file
            rows.append((f"方案 {k}    {tag}", demos[k][3], k == selected))
        _grid(checks, file, "开场  ·  静音去字幕  ·  从正文计时",
              [f"{n/voice.FPS:.2f} 秒" for n in SAMPLES], rows, w, h)
    report = dict(selected=selected, recommended=recommended,
                  mode="fixed" if fixed else "auto" if fresh else "review",
                  fps=voice.FPS, frames=list(SAMPLES), content_start=track["panels"][0]["start"],
                  opening=dict(role=first.get("role", "hook"), chapter=first["chapter"],
                               lines=[c["text"] for c in track["panels"][0]["lines"]]),
                  prompt="静音能看出谁、哪个量、发生了什么变化吗？请结合台词和原图复核，可按故事重选 hook。",
                  candidates=choices, skipped=failed, changes=changes,
                  beats=beats(spec, track, views, checks))
    casebook.save(checks/"shotplan.json", report)
    return planned, report
