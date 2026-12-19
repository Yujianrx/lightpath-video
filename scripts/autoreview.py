"""One formal voice pass and, when justified, one alternative performance.

No render, cuts or edits to episode.json. The ordinary voice cache and take
index are the only durable changes. Imported, selected, locked or auditioned
lines are never replaced automatically.
"""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import wave

import backends
import quality
import studio
import takes
import voice


STRONG = frozenset(("句尾有孤立短音", "疑似削波", "近乎静音", "疑似宽带杂音"))
AUDIO_ERRORS = (OSError, RuntimeError, ValueError, subprocess.SubprocessError,
                EOFError, wave.Error)


def _warnings(samples, flags):
    # Inspect both the original chunks and the assembled take (the latter
    # is exactly what takes._store records, including scripted pauses).
    return list(dict.fromkeys([*flags, *quality.diagnostics(samples, voice.HZ)]))


def _protected(line, row):
    if line.get("locked") or row.get("locked") or (line.get("selected_take") or {}).get("locked"):
        return "已锁定，保留原录音"
    selected=next((v for v in row.get("versions",[]) if v["number"]==row.get("selected")),None)
    obsolete=selected and selected.get("auto_review")=="retry" and not selected.get("approved") and selected["script"]!=takes._signature(line)
    if (row.get("selected") and not obsolete) or line.get("selected_take"):
        return "已选录，保留原录音"
    if line.get("audio"):
        return "已有音频，需人工复听"
    if any(not v.get("auto_review") or v.get("approved") or v.get("script")==takes._signature(line) for v in row.get("versions",[])):
        return "已有试录，保留所有版本并交由人工选择"
    return ""


def _unchanged(root, raw, rows):
    # In-memory span tuples become JSON arrays on disk.
    if studio.load(root/"episode.json") != raw or takes._load(root) != json.loads(json.dumps(rows)):
        raise ValueError("分镜或选录在复听期间已变化，请核对当前版本")


def _retry(root, cache, raw, key, line, pos, chunks, profile, old, detail):
    samples, spans, warnings = old
    rows = takes._load(root)
    reason = _protected(line, rows.get(key, {}))
    if reason:
        return reason
    _unchanged(root, raw, rows)
    # An original take also marks this script as already tried in case the
    # second synthesis fails. The original voice cache is left untouched.
    seed = int(profile.get("voice_seed", 2026))
    rows.setdefault(key, dict(versions=[], selected=None, locked=False))
    takes._store(root, rows, key, line, "原配音", samples, spans, warnings,
                 seed=seed, auto_review="original")
    row = rows[key]
    detail["original_take"] = row["versions"][-1]["number"]
    detail["retried"] = True
    next_seed = (seed+1) % 2147483647
    # Keep the role, reference, chapter direction and every spoken part intact.
    files = voice.synthesize(profile, root, cache, {pos: chunks}, take_seed=next_seed)
    retry, spans, flags = voice.assemble(chunks, files)
    after = _warnings(retry, flags)
    detail["retry_warnings"] = after
    _unchanged(root, raw, rows)
    takes._store(root, rows, key, line, backends.engine(profile), retry, spans, after,
                 seed=next_seed, auto_review="retry")
    candidate = row["versions"][-1]
    detail["retry_take"] = candidate["number"]
    # A different problem is not an improvement. Never remove or trim audio.
    if STRONG.intersection(after):
        return "重录仍有强风险，保留原配音"
    if not set(after) < set(warnings):
        return "重录引入新提示，保留原配音"
    takes._check_sync(line, len(retry))
    _unchanged(root, raw, rows)
    row["selected"] = candidate["number"]
    takes._save(root, rows)
    detail.update(adopted=True, warnings=after)
    return ""


def review(root, art=False):
    """Return counts and per-line issues, suitable for JSON or a chat summary.

    The caller still decides whether an unresolved take needs human review.
    Invalid projects raise the same validation errors as studio.compile_spec.
    """
    root = Path(root).resolve()
    raw = studio.load(root/"episode.json")
    spec, _, _ = studio.compile_spec(raw, root, art)
    rows = takes._load(root)
    cache = root / ".voice-cache"
    if cache.resolve() != cache or (root/"takes").resolve() != root/"takes":
        raise ValueError("请使用工程内的配音缓存和试录目录")
    plan = voice.plan_delivery(spec)
    profiles = voice.profiles(spec)
    recordings = {}
    batch_error = ""
    if plan:
        cache.mkdir(exist_ok=True)
        try:
            recordings = voice.synthesize_roles(spec, root, cache, plan)
        except AUDIO_ERRORS as error:
            # Never repeat a failed batch: some items may have been generated.
            batch_error = "初次配音未完成，无法判读该句。"+str(error)[:500]
    result = dict(checked=0, retried=0, adopted=0, unresolved=[], warnings=[], details=[])
    for key, (i, j, line) in takes._lines(spec).items():
        reason = ""
        detail = dict(scene=i+1, line=j+1, id=key, text=line["text"],
                      warnings=[], retried=False, adopted=False)
        selected = line.get("selected_take")
        if line.get("speaker"):
            detail["speaker"] = line["speaker"]
        try:
            if selected:
                samples = voice.read_pcm(takes._verified(root, selected))
                flags = selected["warnings"]
            elif line.get("audio"):
                path = (root/line["audio"]).resolve()
                if not path.is_relative_to(root) or not path.is_file():
                    raise ValueError("录音须为本工程内的文件")
                samples, flags = voice.recording(path)
            elif batch_error:
                raise ValueError(batch_error)
            else:
                samples, spans, flags = voice.assemble(plan[i, j], recordings[i, j])
            result["checked"] += 1
            warnings = _warnings(samples, flags)
            detail["warnings"] = warnings
            if STRONG.intersection(warnings):
                reason = ("已锁定，保留原录音" if spec.get("locked") or spec["scenes"][i].get("locked")
                          else _protected(line, rows.get(key, {})))
                if not reason:
                    detail["original_warnings"] = warnings
                    reason = _retry(root, cache, raw, key, line, (i,j), plan[i,j],
                                    profiles[line.get("speaker")], (samples,spans,warnings), detail)
        except AUDIO_ERRORS as error:
            if "全程静音" in str(error):
                detail["warnings"] = ["近乎静音"]
            note = "重录未采用，保留原版。" if detail["retried"] else "需核对音频。"
            reason = note + str(error)[:500]
        result["retried"] += int(detail["retried"])
        result["adopted"] += int(detail["adopted"])
        if reason:
            detail["reason"] = reason
            result["unresolved"].append(deepcopy(detail))
        elif detail["warnings"]:
            result["warnings"].append(deepcopy(detail))
        result["details"].append(detail)
    return result
