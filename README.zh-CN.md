[English](README.md) | 简体中文

# 光迹科普 · Lightpath Video

给老板和运营团队用的中文经营科普动画工具。Codex 协助整理选题和脚本，本地渲染器把每句旁白与动态图解、字幕和章节对齐。

默认栏目名为「系统看经营」，画面采用黑底动态点阵和线条插画，用紫色突出重点，栏目名和风格都可按需调整。

[试色与试听](references/direction.md) · [选择语音模型](docs/voices.md) · [重音同步与音频检查](docs/timing.md)

## 八折促销，多卖五成，划算吗？

[![咖啡店促销动画节选，点击下载完整配音版](docs/coffee.webp)](docs/coffee.mp4?raw=true)

[下载完整配音版 · 1080p MP4](docs/coffee.mp4?raw=true)　[中文字幕](docs/coffee.srt)　[分镜与数据](assets/coffee/episode.json)　[绘图代码](assets/coffee/art.py)

上方为无声节选。完整成片 **1 分 14 秒 · 6 个镜头 · 3 个章节 · VoxCPM2 合成旁白**

一杯咖啡从 20 元降到 16 元，单杯变动成本仍为 12 元。一天从卖 100 杯变成卖 150 杯，营业额多了 400 元，边际贡献却少了 200 元。动画先拆开一杯咖啡的价格，再展示折扣与销量的反馈回路，最后提出门店对照试验。

这是虚构的单店案例。卖到 200 杯可追平原来的 800 元日边际贡献。能否盈利还要看固定成本，促销是否带来额外购买也需要对照数据。

同一笔账也可以用四个竖屏镜头讲清楚。下图来自[咖啡短片](assets/counter/episode.json)的琥珀主题预演。

![咖啡短片从销量增长、贡献变化、单杯成本讲到追平所需杯数](docs/counter-portrait.png)

## 适用范围

| 想讲清的问题 | 可以做出的画面 | 需要作者确认 |
| --- | --- | --- |
| 哪个环节流失最多？ | 用漏斗和柱状图逐步比较人数、比例和差额 | 同一批人、相同观察期，明确每一步的分母 |
| 为什么团队总在救火？ | [客服工单案例](assets/team/episode.json)用因果回路展示补单与预防投入的关系 | 箭头代表待验证的机制，前后变化不能单独证明因果 |
| 订单为什么积压？ | 用流程和存量图展示流入、处理和剩余数量 | 区分某一时点的库存与一段时间内的流量 |

**成片规格**　默认 1920 × 1080、30 fps，也可导出 9∶16 竖屏。短边支持 540、720、1080、1440 和 2160 像素。字幕按句同步，可关闭画面字幕并保留 SRT。实际片长随读稿、停顿和录音变化。

**制作边界**　命令行读取结构化分镜。原始表格和长文需要先整理成数据、镜头和解说。六种内置图解和随附案例均有横竖屏布局。第三方插画未提供竖版绘图函数时，会等比缩放并单独排列标题和字幕。当前没有自动实拍生成或人物口型同步功能。导出前仍需人工核对事实、读音和画面。

## 安装与预演

以下以 Windows 和 PowerShell 为例，所有命令均在仓库根目录执行。随附的自动配音安装脚本目前仅提供 Windows x64 版 audio.cpp。

准备 Python 3.12，并将 FFmpeg 和 ffprobe 加入 PATH。FFmpeg 需要支持 libx264 和 AAC。

```powershell
python scripts/prepare.py --no-speech
python scripts/studio.py doctor
python scripts/studio.py new work/episode
python scripts/studio.py check work/episode
python scripts/studio.py preview work/episode --rough --seconds 12
```

打开 `work/episode/rough/preview.mp4` 查看前 12 秒。此时按文字估算时长，跳过语音合成。`doctor` 显示 `VoxCPM2 Q8_0 (CPU) False` 时仍可预演。再次预览已有工程时，跳过 `new`。

### 加入旁白并导出

自动配音使用 **VoxCPM2**。首次安装可直接运行 `python scripts/prepare.py`。如果已完成上面的预演，只需补装配音组件。

```powershell
python scripts/prepare.py --model-only
python scripts/studio.py doctor
python scripts/studio.py review work/episode
python scripts/studio.py render work/episode
```

`review` 会准备全片音轨、字幕和每个镜头的关键帧。先听读音、看断句，再执行 `render`。同一工程会复用已合成且内容和配音参数未变的语句。

### 语音模型与本地文件

默认使用 VoxCPM2。另有 **IndexTTS 2.5** 和 **Qwen3-TTS CustomVoice** 两个可选预设，需自行配置独立环境和权重。本次未运行语音模型验证。运行 `python scripts/studio.py engines` 查看选项，详见[模型配置与限制](docs/voices.md)。

| 组件 | 作用 | 获取方式 |
| --- | --- | --- |
| [VoxCPM2](https://github.com/OpenBMB/VoxCPM) | 根据文字合成旁白 | 安装时下载 [Q8_0 权重](https://huggingface.co/audio-cpp/audio.cpp-gguf/tree/main/VoxCPM2-GGUF)，约 2.96 GB |
| [audio.cpp](https://github.com/0xShug0/audio.cpp/releases/tag/v0.9.8-mr3-acemusic) | 在 CPU 上运行语音模型 | 安装脚本提供 Windows x64 版本 |
| [voice-energetic.wav](assets/voice-energetic.wav) | 为默认男声提供音色参考 | 仓库随附的合成音频 |

模型和推理程序存放在仓库之外。安装脚本下载时会校验 SHA-256。默认目录为 `$HOME\.codex\runtimes\lightpath-video\voxcpm2`。安装完成后，旁白合成、Skia 绘图和 FFmpeg 编码均在本机完成。画面由代码绘制，无需视频生成模型。

**使用自己的录音**时，给每句解说指定工程内的 `audio` 文件即可跳过模型安装。只设置 `voice_ref` 仍需模型合成旁白。请使用已获授权的录音。详见[配音与分镜格式](references/format.md)。

## 在 Codex 中使用

将仓库放在 Codex 的技能目录下，文件夹命名为 `lightpath-video`。完成上面的安装后，就可以直接提出制作要求。

> 用光迹科普做一条约 90 秒的经营科普。假设咖啡原价 20 元，单杯变动成本 12 元，每天卖 100 杯。打八折后每天卖 150 杯。先让观众猜营业额和边际贡献怎么变，再用动画算出追平原来贡献需要卖多少杯。标明是假设案例，交付视频、字幕和可编辑分镜。

内置柱状图、流程图、因果回路、漏斗、存量图和重点画面。修改数字、解说或章节时，直接编辑工程中的 [分镜文件](assets/starter/episode.json)。需要专门的视觉表达时，可以用 [art.py](assets/coffee/art.py) 编写绘图逻辑。

## 如何复现演示

先完成上面的安装与预演，并装好配音组件。若已有同名工程，跳过第一行。示例通过 `--art` 执行本地 Python 脚本，请先确认代码可信。

```powershell
python scripts/studio.py new work/coffee --sample coffee
python scripts/studio.py check work/coffee --art
python scripts/studio.py review work/coffee --art
python scripts/studio.py render work/coffee --art
```

成片在 `work/coffee/render/episode.mp4`。首页演示对三句旁白末尾的杂音做了人工清理，重新合成时音色、停顿和片长可能略有差异。只看分镜时，可在 `review` 后加 `--rough`，查看 `work/coffee/rough/shots/`。把命令中的 `coffee` 换成 `team` 可复现[客服案例](docs/team.png)。

修改这个案例时，需同时检查 `episode.json` 的数据、假设和解说，以及 `art.py` 中的数字、标签和逐句动画。只改售价不会自动重写旁白。

### 试做竖屏咖啡短片

下面三条命令只检查分镜、生成预演图，不需要语音模型。第一行只在新建工程时运行。

```powershell
python scripts/studio.py new work/counter --sample counter
python scripts/studio.py check work/counter --art
python scripts/studio.py review work/counter --art --aspect 9:16 --brand --rough
```

预演图位于 `work/counter/portrait/rough/shots/`。默认使用琥珀色。加 `--theme classic` 或 `--theme ocean` 比较经典紫和深海蓝。配音环境就绪后，先单独试听第二个镜头，再导出带栏目片头、片尾和提示音的竖屏成片。

```powershell
python scripts/studio.py review work/counter --art --scene 2
python scripts/studio.py render work/counter --art --aspect 9:16 --brand
```

单镜头音轨位于 `work/counter/audition/02/render/voice.wav`，竖屏成片位于 `work/counter/portrait/render/episode.mp4`。横屏和竖屏分别输出，语音缓存共用。

## 配音要点

把关键句标为「铺垫、提问、讲解、转折、落点」之一。例如 `{"text":"反而少了两百块。","delivery":"转折","emphasis":"少了"}`。在支持重音同步的图表中，变化可以跟着“少了”出现。没有词时间戳时，程序会标记估算位置。想检查漏读和多读，需提供转写或配置可选的本地语音识别。

- **固定主播**　样片使用随附的合成男声参考音。自定义 `voice_style` 会停用默认参考音。需要统一音色时，显式指定同一份已授权的 `voice_ref`。
- **分开写和读**　字幕可写“营收涨了 20%”，用 `read` 指定“营收涨了百分之二十”。重音和情绪放在独立字段，尤其留意金额、折扣和多音字。
- **先听再导出**　试听开场、关键计算与收尾。音色和情绪可能逐句变化。修正漏读或停顿后重新生成音轨、字幕和视频，保持三者同步。

[配音示例与交付检查](docs/narration.md) · [分镜与参数](references/format.md) · [事实核对](references/story.md)

## 交付说明

| `work/episode/render/` | 用途 |
| --- | --- |
| `episode.mp4` | 带画面字幕、旁白和章节的成片，H.264 / AAC |
| `captions.srt` | 单独上传或编辑的字幕 |
| `voice.wav` | 检查旁白节奏和停顿 |
| `shots/`、`review.json` | 检查构图、字幕阅读速度和章节宽度 |
| `timing.json` | 查看字幕帧范围、重音触发帧及定位依据 |
| `review.json` 中的 `listen_again` | 按镜头、句子和时间定位需要复听的片段 |

[技能说明](SKILL.md) · [安装、依赖与素材授权](references/production.md)
