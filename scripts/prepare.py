"""Provision a private Lightpath environment with a verified VoxCPM2 CPU model."""
from pathlib import Path
import argparse, hashlib, os, shutil, subprocess, sys, tempfile, zipfile

ENV = Path(os.environ.get("LIGHTPATH_HOME", Path(os.environ.get("CODEX_HOME", Path.home()/".codex"))/"runtimes"/"lightpath-video")).resolve()
PYTHON = ENV / ("Scripts/python.exe" if os.name=="nt" else "bin/python")
MODELDIR = ENV/"voxcpm2"
ENGINE = MODELDIR/"audiocpp_cli.exe"
WEIGHTS = MODELDIR/"voxcpm2-q8_0.gguf"
RELEASE = "v0.9.8-mr3-acemusic"
BUNDLE = f"https://github.com/0xShug0/audio.cpp/releases/download/{RELEASE}/audio-{RELEASE}-bin-windows-x64-cpu-portable.zip"
BUNDLE_SHA = "a124ca7aa72a06384d69088bd8473320f45f787d2446cc34e975db6d57b49786"
MODEL_URL = "https://huggingface.co/audio-cpp/audio.cpp-gguf/resolve/main/VoxCPM2-GGUF/voxcpm2-q8_0.gguf"
MODEL_SHA = "8df1faf274e1bdeedef1fd9ddd6aba6632536f66f2e080991d2352af35ceef72"
MODEL_SIZE = 2955007488

def voice_ready():
    return ENGINE.is_file() and WEIGHTS.is_file() and WEIGHTS.stat().st_size == MODEL_SIZE

def fetch(path, url, local, expected):
    if local:
        shutil.copyfile(local,path)
    else:
        import urllib.request
        print("Downloading",url,flush=True)
        with urllib.request.urlopen(url,timeout=240) as src,path.open("wb") as dst:
            shutil.copyfileobj(src,dst,1024*1024)
    with path.open("rb") as src:
        if hashlib.file_digest(src,"sha256").hexdigest()!=expected:
            raise ValueError(f"SHA-256 校验失败，请核对来源 {url}")

def setup_model(archive=None,weights=None):
    if voice_ready():
        with WEIGHTS.open("rb") as f:
            if hashlib.file_digest(f,'sha256').hexdigest()==MODEL_SHA:
                print("Verified VoxCPM2",MODELDIR)
                return
    if os.name!="nt": raise RuntimeError("此安装包使用 Windows x64 CPU 版 audio.cpp。")
    with tempfile.TemporaryDirectory(dir=ENV) as td:
        temp=Path(td)
        fetch(temp/"runtime.zip",BUNDLE,archive,BUNDLE_SHA)
        folder=temp/"voxcpm2"
        folder.mkdir()
        with zipfile.ZipFile(temp/"runtime.zip") as z:
            for name in z.namelist():
                if ("/" not in name and (name.endswith(".dll") or name in ("audiocpp_cli.exe","LICENSE"))) or name=="model_specs/voxcpm2.json":
                    z.extract(name,folder)
        fetch(folder/WEIGHTS.name,MODEL_URL,weights,MODEL_SHA)
        subprocess.run([str(folder/ENGINE.name),"--version"],cwd=folder,check=True)
        # Create in the runtime so the new files inherit its Windows read permissions.
        MODELDIR.mkdir(exist_ok=True)
        for src in folder.rglob("*"):
            if src.is_file():
                dest=MODELDIR/src.relative_to(folder)
                dest.parent.mkdir(exist_ok=True,parents=True)
                shutil.copyfile(src,dest)
    print("Verified VoxCPM2", MODELDIR)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--archive",type=Path,help="本地 audio.cpp Windows CPU 发行包 ZIP")
    ap.add_argument("--weights",type=Path,help="本地 VoxCPM2 Q8_0 GGUF")
    ap.add_argument("--no-speech",action="store_true")
    ap.add_argument("--model-only",action="store_true")
    a=ap.parse_args()
    if not PYTHON.exists():
        import venv
        venv.create(ENV,with_pip=True)
    if not a.model_only:
        subprocess.run([str(PYTHON),"-m","pip","install","--only-binary=:all:","numpy>=1.26,<3","skia-python==144.1"],check=True)
    if not a.no_speech: setup_model(a.archive,a.weights)
    print("Python:",PYTHON)
    print("FFmpeg:",shutil.which("ffmpeg"),"ffprobe:",shutil.which("ffprobe"))
