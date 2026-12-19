"""Lightpath's dependency-free, opt-in local launcher."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import webbrowser

sys.dont_write_bytecode=True
BASE=Path(__file__).resolve().parent
SCRIPTS=BASE/"scripts"
sys.path.insert(0,str(SCRIPTS))
try:
    import prepare
except ImportError as err:
    raise SystemExit("请完整解压工具包，并使用含 venv 的 Python 3.11 或更新版本。"
                     f"当前缺少 {err.name}。仍可直接打开 {BASE/'START.html'}") from None

SAMPLES={
    "launch":"新品卖了 300 份，怎么一单都没多？",
    "members":"新会员多了，回头客呢？",
    "training":"差一块，能用这张券吗？",
    "host":"来了更多人，成交率怎么低了？",
    "starter":"为什么越忙着救火，问题反而越多？",
}


def _works(command,contains=b""):
    try:
        p=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                         timeout=20,cwd=BASE,check=False)
        return p.returncode==0 and contains in p.stdout
    except (OSError,subprocess.TimeoutExpired):
        return False


def detect():
    python=prepare.PYTHON if prepare.PYTHON.is_file() else Path(sys.executable)
    probe="import sys; assert sys.version_info >= (3,11); import numpy, skia"
    drawing=_works([str(python),"-B","-I","-c",probe])
    supported=drawing or _works([str(python),"-I","-c","import sys;sys.exit(sys.version_info < (3,11))"])
    ffmpeg=shutil.which("ffmpeg")
    ffprobe=shutil.which("ffprobe")
    exports=bool(ffmpeg and ffprobe and _works([ffmpeg,"-hide_banner","-encoders"],b"libx264")
                 and _works([ffprobe,"-version"],b"ffprobe"))
    win64=sys.platform=="win32" and platform.machine().lower() in ("amd64","x86_64")
    return dict(python=python,drawing=drawing,supported=supported,exports=exports,voice=win64 and prepare.voice_ready(),
                win64=win64)


def report(status):
    print("光迹科普")
    print("  Python",status["python"])
    print("  画面编辑   ", "可用" if status["drawing"] else "需要 Python 3.11+、NumPy 和 Skia")
    print("  MP4 编码   ", "可用" if status["exports"] else "需要 FFmpeg、libx264 和 ffprobe")
    print("  本地配音   ", "已找到 VoxCPM2 模型文件" if status["voice"] else
          ("未准备，可用自备录音" if status["win64"] else "请使用自备录音或其他已配置的语音引擎"))
    print("  免安装预览",BASE/"START.html")
    if not status.get("supported",True):
        print("当前 Python 无法运行或版本过低，请使用 Python 3.12。已有旧环境时可将 LIGHTPATH_HOME 指向新的可写目录。")


def preview():
    page=BASE/"START.html"
    if not page.is_file():raise ValueError("缺少 START.html，请先完整解压光迹科普。")
    print("请用浏览器打开",page)
    try:webbrowser.open(page.as_uri())
    except (OSError,webbrowser.Error):print("浏览器没有自动打开，请双击上面的文件。")
    return 0


def setup(status,voice=False):
    if voice and not status["win64"]:
        raise ValueError("VoxCPM2 安装入口仅支持 Windows x64。其他系统请先准备绘图环境。")
    if sys.version_info<(3,11) or not status.get("supported",True):
        raise ValueError("请使用 Python 3.12。若已有失效的运行环境，可把 LIGHTPATH_HOME 改到新目录。")
    print("准备位置",prepare.ENV)
    need_draw=not status["drawing"] or not prepare.PYTHON.is_file()
    if need_draw:
        print("将联网下载并安装绘图依赖 NumPy 和 Skia。")
    if voice:
        print("将准备 Windows 配音程序及约 2.96 GB 的 VoxCPM2 权重。")
    if input("确认准备？输入 y 继续，回车取消  ").strip().lower()!="y":
        print("已取消。")
        return False
    try:
        if need_draw:
            subprocess.run([sys.executable,"-B",str(SCRIPTS/"prepare.py"),"--no-speech"],check=True)
        if voice:
            subprocess.run([sys.executable,"-B",str(SCRIPTS/"prepare.py"),"--model-only"],check=True)
    except subprocess.CalledProcessError:
        raise ValueError("准备失败。请检查网络、磁盘空间和运行目录权限。Linux 还需确认已安装 Python venv。"
                         "可以先打开 START.html，稍后再试。") from None
    return True


def workspace(path=None):
    if path:return path.expanduser().resolve()
    if os.environ.get("LIGHTPATH_PROJECTS"):
        return Path(os.environ["LIGHTPATH_PROJECTS"]).expanduser().resolve()
    return (Path.home()/"Documents"/"光迹工程").resolve()


def new_project(root,sample,allow_temp=False):
    from_dir=BASE/"assets"/sample
    if sample not in SAMPLES or not (from_dir/"episode.json").is_file():
        raise ValueError("示例工程不完整，请重新解压。")
    if root.resolve().is_relative_to(BASE):
        raise ValueError("请把工程放在光迹工具包以外的目录。")
    prefix=sample+"-"+datetime.now().strftime("%Y%m%d-%H%M%S")+"-"
    try:
        root.mkdir(exist_ok=True,parents=True)
        target=Path(tempfile.mkdtemp(prefix=prefix,dir=root))
    except OSError:
        if not allow_temp:raise
        target=Path(tempfile.mkdtemp(prefix="lightpath-"+prefix))
        print("默认目录不可写。已改用系统临时目录，请在退出前将工程另存到长期保留的位置。")
    shutil.copytree(from_dir,target,dirs_exist_ok=True,copy_function=shutil.copyfile,
                    ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    if not os.access(target,os.W_OK):target.chmod(target.stat().st_mode | 0o700)
    return target


def existing(path):
    target=path.expanduser().resolve()
    if target.is_file() and target.name=="episode.json":target=target.parent
    if target.is_relative_to(BASE/"assets"):
        raise ValueError("这里是原始示例，请选择新建副本。")
    source=target/"episode.json"
    if not source.is_file() or source.resolve()!=source:
        raise ValueError("请选择含有 episode.json 的工程文件夹。")
    try:data=json.loads(source.read_text(encoding="utf-8-sig"))
    except (UnicodeError,json.JSONDecodeError):
        raise ValueError("无法读取 episode.json，请检查文件内容。") from None
    if not isinstance(data,dict) or not data.get("scenes"):
        raise ValueError("episode.json 缺少镜头。")
    return target


def choose_existing(root):
    try:
        projects=sorted((p for p in root.iterdir() if (p/"episode.json").is_file()),
                        key=lambda p:(p/"episode.json").stat().st_mtime,reverse=True)[:9]
    except OSError:projects=[]
    for i,p in enumerate(projects,1):print(f"  {i}  {p.name}")
    print("也可以将工程文件夹拖到窗口，或粘贴它的完整路径。")
    entry=input("工程编号或路径，回车返回  ").strip().strip('"').strip("'")
    if not entry:return
    if entry.isdecimal() and 1<=int(entry)<=len(projects):
        return existing(projects[int(entry)-1])
    return existing(Path(entry))


def check_assets(project):
    for rel in ("scripts/studio.py","scripts/desk.py","scripts/desk.html","scripts/desk.js",
                "assets/SourceHanSansCN-Bold.otf","assets/BarlowCondensed-SemiBold.ttf"):
        if not (BASE/rel).is_file():
            raise ValueError(f"编辑器缺少 {rel}，请完整解压工具包，再打开工程 {project}。")


def launch(python,project):
    check_assets(project)
    print("工程已就绪",project)
    print("请保留此窗口。浏览器没有自动打开时，可复制下面的本机网址。")
    print("结束编辑前请先保存，再回到此处按 Ctrl+C。",flush=True)
    command=[str(python),"-B","-X","utf8",str(SCRIPTS/"studio.py"),"edit",str(project),"--open"]
    result=subprocess.call(command,cwd=BASE)
    if result:
        print("编辑器未能正常运行。请先运行 python start.py --check，核对绘图环境与上方提示。")
        print("工程已保留，可重新打开",project)
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description="光迹科普本地启动向导")
    action=parser.add_mutually_exclusive_group()
    action.add_argument("--check",action="store_true",help="仅检测本机环境")
    action.add_argument("--preview",action="store_true",help="打开 START.html")
    action.add_argument("--new",nargs="?",const="launch",choices=list(SAMPLES),help="复制示例并编辑")
    action.add_argument("--project",type=Path,help="打开已有工程目录或 episode.json")
    parser.add_argument("--workspace",type=Path,help="新工程与最近工程所在父目录")
    args=parser.parse_args(argv)
    if args.preview:return preview()
    status=detect()
    report(status)
    if args.check:return 0 if status["drawing"] else 1
    root=workspace(args.workspace)
    allow_temp=not args.workspace and not os.environ.get("LIGHTPATH_PROJECTS")
    if args.project or args.new:
        if not status["drawing"]:
            print("请先运行不带参数的 start.py，在菜单里准备绘图环境。")
            return 1
        project=existing(args.project) if args.project else new_project(root,args.new,allow_temp)
        return launch(status["python"],project)
    while True:
        print()
        if status["drawing"]:
            print("新建工程，副本保存在",root)
            for i,name in enumerate(SAMPLES.values(),1):print(f"  {i}  {name}")
            print("  O  打开已有工程")
        else:
            print("  D  准备绘图环境")
        if status["win64"] and not status["voice"]:print("  V  准备绘图与本地配音")
        print("  P  先看免安装演示\n  Q  退出")
        answer=input("选择  ").strip().lower()
        if answer=="q":return 0
        if answer=="p":return preview()
        try:
            if (answer=="d" and not status["drawing"]) or (answer=="v" and status["win64"] and not status["voice"]):
                if setup(status,answer=="v"):
                    status=detect()
                    report(status)
            elif status["drawing"] and answer=="o":
                project=choose_existing(root)
                if project:return launch(status["python"],project)
            elif status["drawing"] and answer.isdecimal() and 1<=int(answer)<=len(SAMPLES):
                project=new_project(root,list(SAMPLES)[int(answer)-1],allow_temp)
                return launch(status["python"],project)
            else:print("请选择菜单中的编号或字母。")
        except (OSError,ValueError,subprocess.CalledProcessError) as err:
            print("未完成。",err)
            status=detect()


if __name__=="__main__":
    try:sys.exit(main())
    except (EOFError,KeyboardInterrupt):
        print("\n已退出。")
    except (OSError,ValueError,subprocess.CalledProcessError) as err:
        raise SystemExit("启动未完成。"+str(err))
