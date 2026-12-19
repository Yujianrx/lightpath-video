"""Read-only preflight. The entry point requires only the Python standard library."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import backends
import prepare


def _run(cmd, timeout=15):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1",
               TRANSFORMERS_OFFLINE="1", PYTHONUTF8="1")
    # FFREPORT asks the command to create a log in the current working folder.
    env.pop("FFREPORT", None)
    try:
        p = subprocess.run(list(map(str,cmd)), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           cwd=HERE.parent, env=env, stdin=subprocess.DEVNULL, timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as err:
        raise ValueError(str(err)) from err
    if p.returncode:
        error = p.stderr.decode("utf8","replace").strip() or f"退出码 {p.returncode}"
        raise ValueError(error.splitlines()[-1][:500])
    return p.stdout.decode("utf8","replace").strip()


def _child(exe, source, *args, timeout=20):
    out = _run([exe, "-I", "-B", "-X", "utf8", "-c", source, *args], timeout=timeout)
    if not out:
        raise ValueError("解释器没有返回结果")
    return json.loads(out.splitlines()[-1])


IMPORTS = """
import json, sys
if sys.version_info < (3,11):
    raise RuntimeError("需要 Python 3.11 或更高版本")
import numpy, skia
skia.Surface(1,1)
print(json.dumps(dict(version=sys.version.split()[0],numpy=numpy.__version__,skia=skia.__version__)))
"""


def _python(path):
    path = Path(path).absolute()
    status = dict(path=str(path), exists=path.is_file(), ok=False, error="")
    if not status["exists"]:
        status["error"] = "未找到解释器"
        return status
    try:
        status.update(_child(path,IMPORTS))
        status["ok"] = True
    except ValueError as err:
        status["error"] = str(err)
    return status


def _media():
    path = shutil.which("ffmpeg")
    encode = dict(path=path, ok=False, libx264=False, aac=False)
    if path:
        try:
            listing = _run([path, "-hide_banner", "-encoders"])
            for name in ("libx264","aac"):
                encode[name] = bool(re.search(r"(?m)^\s*[VA]\S{5}\s+"+name+r"\s",listing))
            encode["ok"] = encode["libx264"] and encode["aac"]
        except ValueError as err:
            encode["error"] = str(err)
    path = shutil.which("ffprobe")
    probe = dict(path=path, ok=False)
    if path:
        try:
            probe["ok"] = "ffprobe version" in _run([path, "-version"])
        except ValueError as err:
            probe["error"] = str(err)
    return encode, probe


MODULES = """
from importlib.util import find_spec
import json,sys
print(json.dumps([m for m in sys.argv[1:] if find_spec(m) is None]))
"""


def _engine(name):
    profile = backends.ENGINES[name]
    result = dict(ok=False, name=profile["name"], error="")
    try:
        if name == "voxcpm2":
            result["files"] = prepare.voice_ready()
            if not result["files"]:
                raise ValueError("缺少 VoxCPM2 程序或权重，或权重大小不匹配")
            _run([prepare.ENGINE, "--version"])
            result["note"] = "程序可启动，已检查权重大小，未加载模型试听。"
        else:
            python, directory = backends.paths(profile)
            modules = ["torch","numpy"] + (["qwen_tts","soundfile"] if name=="qwen3" else ["indextts"])
            missing = _child(python,MODULES,*modules)
            if missing:
                raise ValueError("独立语音环境缺少 " + "、".join(missing))
            config = directory/("config.json" if name=="qwen3" else "config.yaml")
            if not config.is_file() or not any(
                    p.is_file() and p.suffix in {".pt",".pth",".bin",".safetensors",".ckpt"}
                    and p.stat().st_size for p in directory.rglob("*")):
                raise ValueError("模型目录缺少配置文件或权重")
            result["note"] = "已检查环境、模块入口和模型文件，未实际加载权重。"
        result["ok"] = True
    except (OSError, ValueError) as error:
        result["error"] = str(error)
    return result


class _NotCached(Exception):
    pass


def _not_cached(*args,**kwargs):
    raise _NotCached


def _read_project(folder, override):
    """Executed inside the chosen interpreter. Use the real cache keys with
    both synthesis paths stopped *before* any model work or scratch creation.
    Never load the project's art.py.
    """
    from types import SimpleNamespace
    from unittest.mock import patch
    import casebook, identity, takes, voice
    root = Path(folder).resolve()
    if root.is_file() and root.name == "episode.json":
        root = root.parent
    raw = json.loads((root/"episode.json").read_text(encoding="utf-8-sig"))
    if override:
        raw["voice_engine"] = override
        for who in raw.get("speakers",{}).values():
            who["voice_engine"] = override
    spec = takes.apply(root,identity.resolve(casebook.resolve(raw),root))
    if not spec.get("scenes") or not all(s.get("lines") for s in spec["scenes"]):
        raise ValueError("工程缺少镜头或台词")
    plan = voice.plan_delivery(spec)
    voices = voice.profiles(spec)
    cache = root/".voice-cache"
    if cache.resolve()!=cache:
        raise ValueError("工程配音缓存目录包含链接")
    result = dict(cached=0, recorded=0, selected=0, needs_synthesis=0, required={},
                  engines=[], errors=[], note="按当前台词、角色、读法及音色核对缓存。")
    # The optional backend normally creates a work folder on the first miss.
    # A private sentinel is installed on that module only, not on tempfile itself.
    with patch.object(voice,"voice_ready",return_value=False), \
         patch.object(backends,"tempfile",SimpleNamespace(TemporaryDirectory=_not_cached)), \
         patch.object(backends,"run_worker",side_effect=_NotCached):
        for key,(i,j,line) in takes._lines(spec).items():
            try:
                if line.get("audio"):
                    path = (root/line["audio"]).resolve()
                    if not path.is_relative_to(root) or not path.is_file() or not path.stat().st_size:
                        raise ValueError("录音丢失、为空或路径不在工程内")
                    if line.get("selected_take"):
                        voice.read_pcm(path)
                        result["selected"] += 1
                    else:
                        result["recorded"] += 1
                    continue
                profile = voices[line.get("speaker")]
                voice_name = backends.engine(profile)
                if voice_name not in result["engines"]:
                    result["engines"].append(voice_name)
                try:
                    files = voice.synthesize(profile,root,cache,{(i,j):plan[i,j]})
                except (FileNotFoundError,_NotCached):
                    result["needs_synthesis"] += 1
                    needed = result["required"]
                    needed[voice_name] = needed.get(voice_name,0)+1
                else:
                    for path in files.values():
                        if path.resolve()!=path or not path.is_relative_to(cache):
                            raise ValueError("缓存文件位置异常")
                        voice.read_pcm(path)
                    result["cached"] += 1
            except Exception as err:
                result["errors"].append(f"第 {i+1} 镜第 {j+1} 句（{key}） {err}")
    if result["recorded"]:
        result["note"] += "自备音频已检查路径与大小，音质和可解码性需复听。"
    return result


PROJECT = """
import json,sys
sys.path.insert(0,sys.argv[1])
from ready import _read_project
try:
    info = _read_project(sys.argv[2],sys.argv[3])
except Exception as err:
    info = {"errors":[str(err) or type(err).__name__]}
print(json.dumps(info,ensure_ascii=True))
"""


def _ffmpeg_hint():
    if os.name == "nt":
        return "winget install --id Gyan.FFmpeg -e"
    if sys.platform == "darwin":
        return "brew install ffmpeg"
    if shutil.which("apt-get"):
        return "apt-get install ffmpeg"
    return "使用系统包管理器安装包含 libx264、AAC 和 ffprobe 的 FFmpeg。"


def check(project=None, engine=None):
    """Return a JSON-safe report. No environment changes or automatic installs."""
    if engine is not None and engine not in backends.ENGINES:
        raise ValueError("未知配音引擎 "+str(engine))
    private = _python(prepare.PYTHON)
    current = _python(sys.executable)
    # studio.py automatically relaunches an existing private executable.
    # A good current interpreter cannot hide a broken private interpreter.
    selected = private if private["exists"] else current
    python = selected["path"] if selected["ok"] else None
    ffmpeg,ffprobe = _media()
    missing,fixes = [],[]
    cmd = "python" if os.name=="nt" else "python3"
    if not python:
        if private["exists"]:
            missing.append("私有 Python 无法启动或绘图依赖损坏，当前解释器不会自动接管。")
            fixes.append("先保留原目录，给 LIGHTPATH_HOME 指定新的独立目录，再准备绘图环境。")
        else:
            missing.append("缺少可运行的 Python 3.11+、NumPy 或 Skia。")
        fixes.append(cmd+" scripts/prepare.py --no-speech")
    if not ffmpeg["ok"]:
        codecs = [k for k in ("libx264","aac") if not ffmpeg[k]]
        missing.append("FFmpeg 不可用或缺少编码器 " + "、".join(codecs))
    if not ffprobe["ok"]:
        missing.append("未找到可运行的 ffprobe。")
    if not ffprobe["ok"] or not ffmpeg["ok"]:
        fixes.extend([_ffmpeg_hint(),"确认 FFmpeg 和 ffprobe 都在 PATH 中，再重新自检。"])
    audio = {"errors":[],"engines":[],"required":{}}
    if project is None:
        requested = engine or "voxcpm2"
        audio.update(mode="new",engines=[requested],required={requested:None},
                     note="按新台词检查。指定工程后可识别定稿缓存、选录和自备录音。")
    elif python:
        try:
            audio.update(_child(python,PROJECT,HERE,Path(project).resolve(),engine or "",timeout=90))
        except ValueError as err:
            audio["errors"].append(str(err))
        audio["mode"] = ("unverified" if audio["errors"] else
                         "synthesis" if audio["needs_synthesis"] else "reuse")
        if audio["errors"]:
            missing.extend(audio["errors"])
            fixes.append("检查工程中的录音、语音参考、所选版本和分镜，再运行自检。")
    else:
        audio.update(mode="unverified",note="先修复绘图环境，再核对工程录音。")
    engines = {name:_engine(name) for name in audio["engines"] or [engine or "voxcpm2"]}
    for name in audio["required"]:
        status = engines[name]
        if not status["ok"]:
            missing.append(status["name"]+" 无法生成所需的新配音。"+status["error"])
            if name=="voxcpm2" and os.name=="nt" and platform.machine().lower() in ("amd64","x86_64"):
                if status.get("files"):
                    fixes.append("请保留原配置，改用新的 LIGHTPATH_HOME 并重新准备环境。")
                    fixes.append(cmd+" scripts/prepare.py")
                else:
                    fixes.append(cmd+" scripts/prepare.py --model-only")
            else:
                fixes.append("按 docs/voices.md 配置独立引擎，或为缺失的台词提供已授权录音。")
    if audio["mode"]=="reuse":
        audio["note"] += " 当前台词无需重新合成。换词后需要配音引擎或新的录音。"
    ok = not missing
    summary = ("当前项目可复用录音，具备有声导出条件。" if ok and audio["mode"]=="reuse" else
               "具备配音与编码的基础条件，请先试录。" if ok else
               "当前有声导出仍有缺项，请查看 missing 和 fixes。")
    return dict(ok=ok,summary=summary,python=python,private=private,current=current,
                ffmpeg=ffmpeg,ffprobe=ffprobe,engines=engines,audio=audio,missing=missing,
                fixes=list(dict.fromkeys(fixes)))


def main():
    ap = argparse.ArgumentParser(description="光迹科普只读自检，无下载或安装。")
    ap.add_argument("project",nargs="?",type=Path,help="工程目录或 episode.json")
    ap.add_argument("--engine",choices=list(backends.ENGINES),help="按指定引擎核查")
    args=ap.parse_args()
    report=check(args.project,args.engine)
    print(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False))
    return 0 if report["ok"] else 1


if __name__=="__main__":
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
