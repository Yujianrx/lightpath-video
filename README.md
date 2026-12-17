# 光迹科普 · Lightpath Video

光迹科普是一款在本地制作中文科普动画的 Codex 技能。用自然语言描述选题，交给 Codex 编排分镜，也可以直接编辑 `episode.json`。渲染器根据每句旁白的时长安排图解、字幕和章节，默认导出 1080p、30 fps 的 MP4。

| [八折促销，多卖五成，划算吗？](assets/coffee/episode.json) | [为什么客服越救火，越没空解决问题？](assets/team/episode.json) |
| --- | --- |
| ![假设销量从 100 杯增至 150 杯，边际贡献从 800 元降至 600 元](docs/coffee.png) | ![补单占用预防时间，漏填导致更多补单，形成强化回路](docs/team.png) |

## 在 Codex 中使用

将仓库放在 Codex 的技能目录下，文件夹命名为 `lightpath-video`。首次使用先按下文准备环境。之后可以直接提出制作要求。

> 用光迹科普做一条 60 秒的经营科普。假设咖啡原价 20 元，单杯变动成本 12 元，每天卖 100 杯。打八折后每天卖 150 杯。先让观众猜营业额和边际贡献怎么变，再用动画算出追平原来贡献需要卖多少杯。标明是假设案例，交付视频、字幕和可编辑分镜。

内置柱状图、流程图、因果回路、漏斗、存量图和重点画面。修改数字、解说或章节时，直接编辑工程中的 [分镜文件](assets/starter/episode.json)。需要专门的视觉表达时，可以用 [art.py](assets/coffee/art.py) 编写绘图逻辑。

## 先看动画

以下命令在仓库根目录用 PowerShell 执行。准备 Python 3.12，并将 FFmpeg 和 ffprobe 加入 PATH。FFmpeg 需要支持 libx264 和 AAC。

```powershell
python scripts/prepare.py --no-speech
python scripts/studio.py doctor
python scripts/studio.py new work/episode
python scripts/studio.py check work/episode
python scripts/studio.py preview work/episode --rough --seconds 12
```

打开 `work/episode/rough/preview.mp4` 查看前 12 秒。此时按文字估算时长，跳过语音合成。`doctor` 显示 `VoxCPM2 Q8_0 (CPU) False` 时仍可预演。再次预览已有工程时，跳过 `new`。

## 加入旁白并导出

自动配音使用 **VoxCPM2**。首次安装可直接运行 `python scripts/prepare.py`。如果已完成上面的预演，只需补装配音组件。

```powershell
python scripts/prepare.py --model-only
python scripts/studio.py doctor
python scripts/studio.py review work/episode
python scripts/studio.py render work/episode
```

`review` 会准备全片音轨、字幕和每个镜头的关键帧。先听读音、看断句，再执行 `render`。同一工程会复用已合成且内容和配音参数未变的语句。

| `work/episode/render/` | 用途 |
| --- | --- |
| `episode.mp4` | 带画面字幕、旁白和章节的成片，H.264 / AAC |
| `captions.srt` | 单独上传或编辑的字幕 |
| `voice.wav` | 检查旁白节奏和停顿 |
| `shots/`、`review.json` | 检查构图、字幕阅读速度和章节宽度 |

## 语音模型与本地文件

| 组件 | 作用 | 获取方式 |
| --- | --- | --- |
| [VoxCPM2](https://github.com/OpenBMB/VoxCPM) | 根据文字合成旁白 | 安装时下载 [Q8_0 权重](https://huggingface.co/audio-cpp/audio.cpp-gguf/tree/main/VoxCPM2-GGUF)，约 2.96 GB |
| [audio.cpp](https://github.com/0xShug0/audio.cpp/releases/tag/v0.9.8-mr3-acemusic) | 在 CPU 上运行语音模型 | 安装脚本提供 Windows x64 版本 |
| [voice-energetic.wav](assets/voice-energetic.wav) | 为默认男声提供音色参考 | 仓库随附的合成音频 |

模型和推理程序存放在仓库之外。安装脚本下载时会校验 SHA-256。默认目录为 `$HOME\.codex\runtimes\lightpath-video\voxcpm2`。安装完成后，旁白合成、Skia 绘图和 FFmpeg 编码均在本机完成。画面由代码绘制，无需视频生成模型。

**使用自己的录音**时，给每句解说指定工程内的 `audio` 文件即可跳过模型安装。只设置 `voice_ref` 仍需模型合成旁白。请使用已获授权的录音。详见[配音与分镜格式](references/format.md)。

## 复现首页案例

示例使用自定义绘图脚本。`--art` 会执行工程内的 Python 代码，只对已审查、可信的工程启用。将下面的 `coffee` 换成 `team` 即可查看客服案例。

```powershell
python scripts/studio.py new work/coffee --sample coffee
python scripts/studio.py check work/coffee --art
python scripts/studio.py review work/coffee --art --rough
```

在 `work/coffee/rough/shots/` 查看各镜头。配音就绪后，运行 `python scripts/studio.py render work/coffee --art` 导出完整案例。

[技能说明](SKILL.md) · [选题和事实核对](references/story.md) · [分镜参数](references/format.md) · [安装与素材授权](references/production.md)
