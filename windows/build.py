"""Build the Windows app using the .NET Framework 4.x compiler, NumPy and Skia."""
from pathlib import Path
import argparse, os, shutil, struct, subprocess, sys, zipfile, hashlib, urllib.request

HERE=Path(__file__).resolve().parent
SRC=HERE.parent
SDK="1.0.2903.40"
SDK_HASH="ef128016dd1e51c59178c827ed5b8aa3322c57afa8675d930f8109505542ad74"
def icon(target):
    import skia
    images=[]
    for n in [16,24,32,48,64,128,256]:
        s=skia.Surface(n,n)
        c=s.getCanvas()
        c.clear(0)
        c.scale(n/256,n/256)
        p=skia.Paint(AntiAlias=True)
        p.setShader(skia.GradientShader.MakeLinear([(45,10),(200,246)],[0xff693ebf,0xff271645]))
        c.drawRoundRect(skia.Rect.MakeXYWH(5,5,246,246),56,56,p)
        p=skia.Paint(Color=0xffd5beff,AntiAlias=True,StrokeWidth=13,Style=skia.Paint.kStroke_Style)
        c.save()
        c.rotate(-34,125,133)
        c.drawOval(skia.Rect.MakeXYWH(24,86,202,94),p)
        c.restore()
        c.drawCircle(125,133,34,skia.Paint(Color=0xfffaf6ff,AntiAlias=True))
        star=skia.Path()
        star.moveTo(188,22)
        for x,y in [(198,51),(227,61),(198,71),(188,100),(178,71),(149,61),(178,51)]:star.lineTo(x,y)
        star.close()
        c.drawPath(star,skia.Paint(Color=0xff74f3cc,AntiAlias=True))
        images.append((n,bytes(s.makeImageSnapshot().encodeToData())))
    header=struct.pack("<HHH",0,1,len(images))
    body=b""
    for n,data in images:
        header+=struct.pack("<BBBBHHII",n%256,n%256,0,0,1,32,len(data),6+16*len(images)+len(body))
        body+=data
    target.write_bytes(header+body)

def sync(src,dest):
    import filecmp
    if Path(dest).exists() and filecmp.cmp(src,dest,shallow=False):return dest
    return shutil.copy2(src,dest)

def prepare(stage,app):
    sdk=stage/"deps"/"webview2.zip"
    if not sdk.exists():
        sdk.parent.mkdir(parents=True,exist_ok=True)
        urllib.request.urlretrieve(f"https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/{SDK}/microsoft.web.webview2.{SDK}.nupkg",sdk)
    if hashlib.sha256(sdk.read_bytes()).hexdigest()!=SDK_HASH:raise ValueError("Unexpected WebView2 SDK")
    with zipfile.ZipFile(sdk) as z:
        for src in ["lib/net462/Microsoft.Web.WebView2."+k+".dll" for k in ("Core","WinForms")]+["runtimes/win-x64/native/WebView2Loader.dll","LICENSE.txt","NOTICE.txt"]:
            (app/(("WebView2-" if src.endswith(".txt") else "")+Path(src).name)).write_bytes(z.read(src))
    for folder in ["scripts","presets","assets","docs","references"]:
        shutil.copytree(SRC/folder,app/"engine"/folder,dirs_exist_ok=True,copy_function=sync,ignore=shutil.ignore_patterns("__pycache__","*.pyc",".env",".git"))
    for name in ["SKILL.md","README.md","README.zh-CN.md","start.py","START.html"]:
        shutil.copyfile(SRC/name,app/"engine"/name)
    checksum="LightpathDirector-Setup.exe.sha256"
    (app/"engine"/"downloads").mkdir(exist_ok=True)
    shutil.copyfile(SRC/"downloads"/checksum,app/"engine"/"downloads"/checksum)
    (app/"engine"/"windows").mkdir(exist_ok=True)
    shutil.copyfile(HERE/"README.md",app/"engine"/"windows"/"README.md")
    ui=app/"ui"
    shutil.copytree(HERE/"media",ui/"media",dirs_exist_ok=True)
    for name in ["home.html","home.js","home.css"]:shutil.copyfile(HERE/name,ui/name)
    icon(stage/"app.ico")

def compile_exe(stage,app,name,sources,extra):
    compiler=Path(os.environ["WINDIR"])/"Microsoft.NET"/"Framework64"/"v4.0.30319"/"csc.exe"
    subprocess.run([str(compiler),"/nologo","/codepage:65001","/platform:x64","/target:winexe","/optimize+",
                    "/win32icon:"+str(stage/"app.ico"),"/out:"+str(name),*extra,*map(str,[HERE/s for s in sources])],check=True)

def main():
    args=argparse.ArgumentParser()
    args.add_argument("stage",type=Path,help="Dedicated empty staging directory or existing build tree")
    args.add_argument("--output",type=Path)
    args.add_argument("--verify",action="store_true",help="Also compile a local-only test binary outside the installer")
    opt=args.parse_args()
    stage=opt.stage.resolve()
    app=stage/"payload"
    app.mkdir(parents=True,exist_ok=True)
    if not (app/"runtime"/"python.exe").is_file():
        subprocess.run([sys.executable,"-B",str(HERE/"runtime.py"),str(app/"runtime")],check=True)
    prepare(stage,app)
    if opt.verify:sync(HERE/"verify_sender.py",stage/"verify_sender.py")
    for test in ([False,True] if opt.verify else [False]):
        compile_exe(stage,app,app/("Verify.exe" if test else "LightpathDirector.exe"),["Director.cs","Connect.cs","Verify.cs"],
            ["/r:System.Web.Extensions.dll"]+["/r:"+str(app/("Microsoft.Web.WebView2."+k+".dll")) for k in ("Core","WinForms")]+(["/define:VERIFY"] if test else []))
    setup=["/r:Microsoft.CSharp.dll","/r:System.IO.Compression.dll","/r:System.IO.Compression.FileSystem.dll"]
    compile_exe(stage,app,app/"Uninstall.exe",["Setup.cs"],setup+["/define:UNINSTALL"])
    if not opt.output:return
    archive=stage/"bundle.zip"
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in sorted(app.rglob("*")):
            if not f.is_file() or f==app/"Verify.exe":continue
            rel=f.relative_to(app)
            if f.is_symlink() or set(rel.parts)&{".git","__pycache__",".env",".voice-cache"} or f.suffix in {".pyc",".gguf",".db"}:raise ValueError(str(f))
            z.write(f,rel.as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
    dest=opt.output.resolve()
    dest.parent.mkdir(exist_ok=True,parents=True)
    compile_exe(stage,app,dest,["Setup.cs"],setup+["/resource:"+str(archive)+",payload"])
    print(dest,round(dest.stat().st_size/1048576,2),"MiB")
if __name__=="__main__":
    main()
