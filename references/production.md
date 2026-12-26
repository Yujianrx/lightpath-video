# 本地运行与素材记录

本机已配置时直接运行 `python scripts/studio.py doctor`。工具只用本机做配音、动画和合成。语音缓存在用户的工程内，转交他人前检查录音、源数据与隐私。

## 换机

完整解压或克隆 `lightpath-video`，在项目根目录打开终端。可参考[不同助手的使用方法](../docs/quickstart.zh-CN.md)。使用 Python 3.12，系统 PATH 需有支持 libx264、AAC 的 ffmpeg 与 ffprobe。以下在项目根目录运行，安装时需要网络和适当的目录权限。

```powershell
python scripts/prepare.py
python scripts/studio.py doctor
python scripts/studio.py new work/coffee --sample
python scripts/studio.py preview work/coffee --art --seconds 10
```

`prepare.py` 使用独立虚拟环境，默认在 `CODEX_HOME/runtimes/lightpath-video`，没有 CODEX_HOME 时使用用户目录的 `.codex`。指定 `LIGHTPATH_HOME` 可换位置，后续调用沿用相同路径。`--no-speech` 可仅做画面或配合自备逐句录音。`--archive` 和 `--weights` 分别指定本地 audio.cpp CPU 版 ZIP 与 VoxCPM2 Q8_0 GGUF，不指定时自动下载。安装器按 SHA-256 校验这两个文件。模型、解释器和 FFmpeg 不随技能压缩包再分发。

## 来源与边界

- 原创部分含程序化矢量画面、章节音效、分镜和样稿。代码不读取或调用 Anything2Explainer 的文件。
- [思源黑体 CN](https://github.com/adobe-fonts/source-han-sans/tree/release/SubsetOTF/CN) 和 [Barlow Condensed](https://github.com/google/fonts/tree/main/ofl/barlowcondensed) 使用 SIL OFL 1.1。随包保留 `assets/OFL.txt` 与 `assets/OFL-Barlow.txt`，再分发时一并保留。
- [OpenBMB VoxCPM2](https://github.com/OpenBMB/VoxCPM) 负责本地配音。Windows x64 使用 [audio.cpp](https://github.com/0xShug0/audio.cpp/releases/tag/v0.9.8-mr3-acemusic) CPU 版与[社区转换的 Q8_0 权重](https://huggingface.co/audio-cpp/audio.cpp-gguf/tree/main/VoxCPM2-GGUF)。默认热情男声参考音由本机 VoxCPM2 通过文字描述合成，使用种子 2026，采样率 48 kHz。无参考音时根据文字设计音色，有参考音时须确认已获使用授权。生成的配音由 FFmpeg 转为工程采样率。
- 渲染和语音运行依赖 [skia-python](https://github.com/skia-python/skia-python)、[NumPy](https://numpy.org/doc/stable/license.html)。系统 [FFmpeg](https://ffmpeg.org/legal.html) 作为外部命令调用。若要再分发软件或模型，根据所用版本和构建选项另行核对许可与声明。
- 每期新增的音乐、商标、图片、录音、字体、数据及引用单独确认权利，保留授权记录。发布前按目标平台当时的规则检查合成内容标识及商业合作披露。
