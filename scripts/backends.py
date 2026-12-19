"""Explicit engine selection. Model runtimes stay outside the skill and its venv."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ENGINES = json.loads((HERE.parent/"presets/voices.json").read_text(encoding="utf8"))


class VoiceFiles(dict):
    """Like the local request-to-path dict, with keys for approved portable takes."""
    def __init__(self,files):
        super().__init__(files)
        self.portable={}


def portable_index(cache):
    file=cache/"recordings.json"
    if not file.exists():return {"files":{},"portable":{}}
    if file.is_symlink() or cache.resolve()!=cache.parent.resolve()/".voice-cache":
        raise ValueError("便携配音索引必须放在工程内的 .voice-cache")
    data=json.loads(file.read_text(encoding="utf-8-sig"))
    if (not isinstance(data,dict) or data.get("version")!=1 or
            not all(isinstance(data.get(k),dict) for k in ("files","portable"))):
        raise ValueError("无法读取工程的便携配音索引")
    return data


def verify_cached(cache,path,index,required=False):
    """Require verified local bytes for an indexed recording. No external path lookups."""
    relative=".voice-cache/"+path.name
    expected=index["files"].get(relative)
    if not required and relative not in index["files"]:return
    if (not expected or path.resolve()!=cache.resolve()/path.name or not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest()!=expected):
        raise ValueError("定稿录音缺失或校验失败，请重新解压工程。"+relative)


def _revision():
    revision=os.getenv("LIGHTPATH_MODEL_REVISION")
    return hashlib.sha256(revision.encode()).hexdigest() if revision else None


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
    result = VoiceFiles({req: output(req) for req in spoken})
    # Only a deliberately bundled manifest can override local absolute-path keys.
    # Request text, performance, reference and model name remain part of the match.
    index=portable_index(cache)
    for req in spoken:
        portable_id=hashlib.sha256(json.dumps(
            ["lightpath-voice-1",profile["model"],settings,ident[-1],req],sort_keys=True).encode()).hexdigest()
        saved=index["portable"].get(portable_id)
        revision=_revision()
        if saved is not None:
            if not isinstance(saved,dict) or not re.fullmatch(
                    r"\.voice-cache/"+re.escape(name)+r"-[a-f0-9]{64}\.wav",str(saved.get("file",""))):
                raise ValueError("定稿录音引用无效")
            if revision is None or revision==saved.get("revision"):
                revision=saved.get("revision")
                result[req]=cache/Path(saved["file"]).name
                verify_cached(cache,result[req],index,required=True)
        result.portable[req]=(portable_id,revision)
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
