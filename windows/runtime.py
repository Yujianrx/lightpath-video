"""Stage a local, redistributable Windows x64 drawing runtime from a CPython venv.

Run with an existing CPython 3.12 AMD64 interpreter that has NumPy and
skia-python installed. No package installer, network or registry calls.

    python -B windows/runtime.py work/windows/payload/runtime
    python -B windows/runtime.py work/windows/payload/runtime --check

The app places its Python sources in the sibling engine/scripts directory.
Set LIGHTPATH_DESKTOP=1 when launching to retain this interpreter in studio.py.
"""
import argparse
import base64
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile

PACKAGES=("numpy","skia-python","pybind11")
EXCLUDE_STDLIB={"test","tests","site-packages","__pycache__","tkinter","turtledemo",
                "idlelib","lib2to3","ensurepip","__phello__"}
EXCLUDE_EXT={"_ctypes_test.pyd","_tkinter.pyd","tcl86t.dll","tk86t.dll"}
MANIFEST="runtime-manifest.json"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256")


def copy(source,dest):
    if source.is_symlink() or not source.is_file():
        raise ValueError("Expected a regular file: "+str(source))
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source,dest)


def interpreter(target):
    base=Path(sys.base_prefix)
    for name in ("python.exe","python3.dll","python312.dll","vcruntime140.dll",
                 "vcruntime140_1.dll","LICENSE.txt"):
        copy(base/name,target/name)
    for path in sorted((base/"DLLs").iterdir()):
        if (path.suffix.lower() in {".dll",".pyd"} and not path.name.startswith("_test")
                and path.name not in EXCLUDE_EXT):
            copy(path,target/path.name)
    # Source-only stdlib ZIP, no developer paths, cached bytecode or global packages.
    source=base/"Lib"
    with zipfile.ZipFile(target/"python312.zip","w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for dirname,dirs,names in os.walk(source):
            dirs[:]=sorted(set(dirs)-EXCLUDE_STDLIB)
            for name in sorted(names):
                if not name.endswith(".py"):continue
                path=Path(dirname)/name
                if not path.resolve().is_relative_to(source.resolve()):raise ValueError(path)
                z.write(path,path.relative_to(source).as_posix())
    # Windows ._pth ignores PYTHONHOME, PYTHONPATH, user site, working directory,
    # registry and arbitrary .pth scripts. Do not append an 'import site' line.
    (target/"python312._pth").write_text(
        "python312.zip\n.\nLib/site-packages\n../engine/scripts\n",encoding="ascii",newline="\n")


def needed(path):
    if ".." in path.parts or path.anchor or "__pycache__" in path.parts:return False
    if path.parts[0].endswith(".dist-info"):
        return "licenses" in path.parts or path.name in ("METADATA","WHEEL","LICENSE","LICENSE.txt")
    if any(x in path.parts for x in ("tests","f2py","doc","_pyinstaller","include","share")):
        return False
    if path.name.startswith(("_multiarray_tests.","_operand_flag_tests.","_rational_tests.",
                             "_struct_ufunc_tests.","_umath_tests.")):
        return False
    if path.name=="icudtl.dat":return True
    return path.suffix.lower() in (".py",".pyd",".dll")


def wheels(target):
    site=target/"Lib"/"site-packages"
    versions={}
    for name in PACKAGES:
        dist=metadata.distribution(name)
        versions[name]=dist.version
        site_root=Path(dist.locate_file("")).resolve()
        licensed=False
        for entry in dist.files or ():
            rel=Path(entry)
            if not needed(rel):continue
            src=Path(dist.locate_file(entry))
            if not src.resolve().is_relative_to(site_root) or src.is_symlink():
                raise ValueError("Unexpected wheel file: "+str(entry))
            if entry.hash is None or entry.hash.mode!="sha256":
                raise ValueError("Expected a wheel with a SHA-256 RECORD for "+str(entry))
            encoded=base64.urlsafe_b64encode(digest(src).digest()).rstrip(b"=").decode("ascii")
            if encoded!=entry.hash.value:
                raise ValueError("Wheel file mismatch: "+str(entry))
            licensed|=entry.name.upper().startswith("LICENSE")
            copy(src,site/rel)
        if not licensed:raise ValueError("Missing license for "+name)
    # NumPy's Windows wheel includes the redistributable with a content-tagged
    # filename. Skia requests the original basename. No files from System32.
    msvcp=list((site/"numpy.libs").glob("msvcp140-*.dll"))
    if len(msvcp)!=1:
        raise ValueError("Use a Windows NumPy wheel containing msvcp140-*.dll")
    copy(msvcp[0],target/"msvcp140.dll")
    return versions


def inventory(target):
    return {p.relative_to(target).as_posix():digest(p).hexdigest()
            for p in sorted(target.rglob("*")) if p.is_file() and p.name!=MANIFEST}


def assemble(target):
    if (sys.platform!="win32" or platform.machine().lower() not in ("amd64","x86_64")
            or sys.maxsize<2**32 or sys.implementation.name!="cpython" or sys.version_info[:2]!=(3,12)):
        raise ValueError("Use CPython 3.12 for Windows AMD64")
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise ValueError("Select a new or empty runtime folder. Use --check for an existing one.")
    target.mkdir(parents=True,exist_ok=True)
    interpreter(target)
    versions=wheels(target)
    info={"python":platform.python_version(),"packages":versions,"platform":"win_amd64","files":inventory(target)}
    (target/MANIFEST).write_text(json.dumps(info,indent=2,sort_keys=True)+"\n",encoding="utf8")


SMOKE=r"""
import ctypes, hashlib, http.server, importlib.metadata, json, os, sqlite3, ssl
from pathlib import Path
import subprocess, sys, tempfile, urllib.request, venv, wave, zipfile
import numpy as np, pybind11, skia
exe=Path(sys.executable).resolve()
root=exe.parent
assert sys.flags.isolated and sys.flags.no_site
assert sys.version_info[:2]==(3,12) and sys.maxsize>2**32
assert Path(sys.prefix).resolve()==root
for p in sys.path:
    assert Path(p).resolve().is_relative_to(root) or Path(p).resolve()==root.parent/"engine/scripts", p
for module in (np,pybind11,skia,sqlite3,ssl,venv):
    assert Path(module.__file__).resolve().is_relative_to(root),module
assert np.allclose(np.linalg.solve(np.eye(3),np.arange(3)),np.arange(3))
assert np.fft.rfft(np.ones(8))[0]==8
assert sqlite3.connect(":memory:").execute("select 1").fetchone()==(1,)
assert skia.Surface(32,32).makeImageSnapshot().encodeToData()
buf=ctypes.create_unicode_buffer(1024)
ctypes.windll.kernel32.GetModuleFileNameW(ctypes.c_void_p(ctypes.WinDLL("msvcp140.dll")._handle),buf,len(buf))
assert Path(buf.value).resolve()==root/"msvcp140.dll", buf.value
out=subprocess.check_output([str(exe),"-B","-X","utf8","-c",
    "import numpy,skia,sys; print(sys.executable)"],encoding="utf8")
assert Path(out.strip()).resolve()==exe
print("Runtime OK",sys.version.split()[0],"NumPy",np.__version__,"Skia",skia.__version__)
"""


def check(target):
    info=json.loads((target/MANIFEST).read_text(encoding="utf8"))
    if info["files"]!=inventory(target):raise ValueError("Unexpected, modified or missing runtime files")
    exe=target/"python.exe"
    with tempfile.TemporaryDirectory(dir=target.parent.parent,prefix="runtime-test-") as folder:
        cwd=Path(folder)
        test=cwd/"check 运行环境.py"
        test.write_text(SMOKE,encoding="utf8")
        env=dict(os.environ,TEMP=folder,TMP=folder,TMPDIR=folder,LIGHTPATH_DESKTOP="1",
                 LIGHTPATH_HOME=str(cwd/"models"),PYTHONPATH=str(cwd/"ignore"),
                 PYTHONHOME=str(cwd/"nonexistent"),PATH=str(Path(os.environ["SYSTEMROOT"])/"System32"))
        subprocess.run([str(exe),"-B","-X","utf8",str(test)],env=env,cwd=cwd,check=True)
        studio=target.parent/"engine"/"scripts"/"studio.py"
        if studio.is_file():
            subprocess.run([str(exe),"-B","-X","utf8",str(studio),"engines"],cwd=cwd,env=env,check=True)
            print("Engine script OK")
        else:print("Engine not yet staged. Repeat --check after copying engine/scripts.")
    size=sum(x.stat().st_size for x in target.rglob("*") if x.is_file())
    print(len(info["files"]),"runtime files, %.1f MiB"%(size/1048576))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--check",action="store_true",help="Check only, without rebuilding")
    args=parser.parse_args()
    path=args.output.resolve()
    if not args.check:assemble(path)
    check(path)
