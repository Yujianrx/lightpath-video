"""Explicit engine selection. Model runtimes stay outside the skill and its venv."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ENGINES = json.loads((HERE.parent/"presets/voices.json").read_text(encoding="utf8"))


def engine(spec):
    name = spec.get("voice_engine", "voxcpm2")
    if not isinstance(name, str) or name not in ENGINES:
        raise ValueError("voice_engine 可选 " + "、".join(ENGINES))
    opts = spec.get("voice_options", {})
    if not isinstance(opts, dict) or set(opts) - {"emotion_strength", "speaker"}:
        raise ValueError("voice_options 仅支持 emotion_strength 和 speaker")
    alpha = opts.get("emotion_strength", 0.55)
    if type(alpha) not in (float, int) or not 0 <= alpha <= 1:
        raise ValueError("emotion_strength 需在 0 到 1 之间")
    speaker = opts.get("speaker", "Uncle_Fu")
    if not isinstance(speaker, str) or not speaker.strip():
        raise ValueError("speaker 不能为空")
    if name == "qwen3" and spec.get("voice_ref"):
        raise ValueError("Qwen3 CustomVoice 使用内置 speaker，请移除 voice_ref")
    return name


def paths(profile):
    result = []
    for kind, test in (("python", Path.is_file), ("path", Path.is_dir)):
        key = profile[kind]
        value = os.environ.get(key)
        if not value or not Path(value).is_absolute() or not test(Path(value)):
            raise FileNotFoundError(f"请先配置 {key} 的绝对路径，见 docs/voices.md")
        result.append(Path(value).resolve())
    return result


def run_worker(profile, request, work):
    python, model = paths(profile)
    job = work/"job.json"
    job.write_text(json.dumps(dict(request, model=str(model)), ensure_ascii=False), encoding="utf8")
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONUTF8="1")
    subprocess.run([str(python), str(HERE/"optional_worker.py"), str(job)],
                   cwd=work, env=env, check=True)


def optional_voice(spec, cache, spoken, style, seed, reference, convert):
    name = engine(spec)
    profile = ENGINES[name]
    if name == "indextts25" and reference is None:
        raise ValueError("IndexTTS 2.5 需要已授权的 WAV voice_ref 或默认参考音")
    if name == "qwen3":
        reference = None
        # The built-in speaker already defines gender and timbre.
        style = spec.get("voice_style", "").strip()
    options = spec.get("voice_options", {})
    settings = dict(engine=name, seed=seed, style=style,
                    speaker=options.get("speaker", profile.get("speaker")),
                    strength=options.get("emotion_strength", profile.get("emotion_strength")))
    # A change to the interpreter, weights location or user model revision invalidates the cache.
    ident = [profile["model"], os.getenv(profile["path"]), os.getenv(profile["python"]),
             os.getenv("LIGHTPATH_MODEL_REVISION"), settings,
             hashlib.sha256(reference.read_bytes()).hexdigest() if reference else None]
    def output(req):
        digest = hashlib.sha256(json.dumps([1, ident, req], sort_keys=True).encode()).hexdigest()
        return cache / f"{name}-{digest}.wav"
    result = {req: output(req) for req in spoken}
    missing = [req for req in spoken if not result[req].is_file()]
    if missing:
        with tempfile.TemporaryDirectory(dir=cache) as td:
            work = Path(td).resolve()
            requests = [dict(text=t, emotion=e, focus=f) for t,e,f,_ in missing]
            run_worker(profile, dict(settings, reference=str(reference) if reference else None,
                                     requests=requests), work)
            for i,req in enumerate(missing):
                wav = work/f"{i}.wav"
                convert(wav, req)
                wav.replace(result[req])
    return result


def transcribe(audio, save_wave):
    """Use only the explicitly selected local ASR environment, never a hosted endpoint."""
    with tempfile.TemporaryDirectory() as td:
        work = Path(td).resolve()
        for i, (_, samples) in enumerate(audio):
            save_wave(work/f"{i}.wav", samples)
        run_worker({"python":"LIGHTPATH_ASR_PYTHON", "path":"LIGHTPATH_ASR_MODEL"},
                   dict(engine="asr", count=len(audio)), work)
        return json.loads((work/"words.json").read_text(encoding="utf8"))
