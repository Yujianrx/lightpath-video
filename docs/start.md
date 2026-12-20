# 第一次用光迹科普

先把压缩包完整解压。只想看看效果，直接双击 [START.html](../START.html)，用浏览器打开。无需 Python、账号或语音模型。

## 改第一支片子

1. 先装好 Python，建议 3.12。Windows 双击 **启动光迹.cmd**。macOS 或 Linux 在解压目录打开终端，运行 `sh start.command`。
2. 如果提示缺少绘图环境，按 **D** 回车。确认下载位置后输入 `y`。只会为光迹准备独立绘图环境，不需要下载语音模型。
3. 选择 **1**，打开《新品卖了 300 份，怎么一单都没多？》的副本。保留终端窗口。如果没有自动打开浏览器，复制窗口中的 `http://127.0.0.1:…` 地址。
4. 试着把新品销量从 300 改成 400。总订单保持 1000 时，旧品销量应从 700 变成 600。先看预演，确认画面与台词都对再保存。
5. 保存后在终端按 Ctrl+C 结束。下次启动按 **O** 打开已有工程，选最近工程的编号，或粘贴工程文件夹的完整路径。

默认保存在当前用户的 `Documents/光迹工程`。每次新建都会生成独立文件夹，旧稿不会被覆盖。默认目录不可写时会提示改用系统临时目录，请把整个工程文件夹复制到长期保留的位置。工具包和工程可以分别移动。

## 需要什么就准备什么

| 用途 | 需要准备 |
| --- | --- |
| 看免安装示例 | 浏览器 |
| 编辑、新建、看分镜 | [Python](https://www.python.org/downloads/) 3.11 或更新版本，菜单 **D** 准备 NumPy 和 Skia |
| 导出 MP4 | [FFmpeg](https://ffmpeg.org/download.html) 与 ffprobe，加到 PATH，FFmpeg 需包含 libx264 |
| 让电脑读稿 | Windows x64 可选 **V**，会准备绘图环境、配音程序和约 2.96 GB 模型。也可使用[自备录音](takes.md)或[其他已配置的语音引擎](voices.md) |

首次安装依赖需要联网。直接回车会取消安装。没有主动登记并确认[发布任务](publish.md)时，启动器不会对外发送作品。

## 常用命令

在解压目录运行。macOS 或 Linux 如果找不到 `python`，请换成 `python3`。

```shell
python start.py --check
python start.py --preview
python start.py --new launch
python start.py --new members --workspace "/path/to/projects"
python start.py --project "/path/to/project"
```

`--check` 只做本机检测。退出码 0 表示绘图依赖可导入，语音模型仅检查文件是否存在和大小，实际能否配音仍需试听。`--new` 可选 `launch`、`members`、`training`、`host` 或 `starter`。启动器不会自动执行工程里的自定义 `art.py`。已经核对过的自绘工程请用 `python scripts/studio.py edit "/path/to/project" --art --open`。

可以用环境变量 `LIGHTPATH_PROJECTS` 更改默认工程目录，用 `LIGHTPATH_HOME` 指定独立运行环境。工具包位于只读目录也能打开，工程与运行环境需要独立的可写目录。

如果启动时提示环境不可用，请先用 Python 3.12 运行 `python start.py --check`。旧运行环境损坏时，可把 `LIGHTPATH_HOME` 指向新的可写目录，再从向导按 **D**。Linux 发行版若把 venv 单独打包，请确认它与当前 Python 版本匹配。若缺少编辑器文件，请重新完整解压，保留原工程文件夹即可。
