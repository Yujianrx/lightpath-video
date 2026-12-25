[English](README.md) | 简体中文

# 光迹科普 · Lightpath Video

**说出一个问题，光迹把它讲成一条动画。** 在 Codex 里给一个选题、一篇文章或一张表，光迹会写脚本、画分镜，导出带字幕的成片。支持中文配音、英文配音和双语对话。改数字、换角色、重录一句，接着说就行。

[开始使用](#第一次使用) · [听普通话](docs/showcase/lightning-zh.mp3?raw=true) · [听英语](docs/showcase/lightning-en.mp3?raw=true) · [看双语短片](docs/showcase/bilingual.mp4?raw=true) · [光迹导演台](#在光迹导演台里改一个镜头)

> 让奶油猫店长算笔账。第二杯半价，同样收了 30 元，为什么一单多赚 4 元，另一单却少赚 10 元？

[![奶油猫店长举爪指向两张小票，临时加购多留 4 元，原本就买两杯少收 10 元](docs/showcase/cafe.webp)](docs/showcase/cafe.mp4?raw=true)

[看 28.5 秒有声成片](docs/showcase/cafe.mp4?raw=true) · [字幕](docs/showcase/cafe.srt) · [可编辑分镜](assets/cafe/episode.json) · [角色动作与配音](docs/cafe.md) · [建模源码](art/creamcat/README.md)

答案藏在打折前的选择里。顾客原本打算买几杯？奶油猫用爪子把视线引向小票，观众能跟着它一笔笔算出差额。角色有自己的合成声线，眨眼、举爪和摇尾巴由 Blender 制作。日常出片直接用随附的五组动作，无需安装 Blender。

## 第一次使用

1. [下载源码 ZIP](https://github.com/Yujianrx/lightpath-video/archive/refs/heads/main.zip)，解压后把 `lightpath-video-main` 改名为 `lightpath-video`，放进 `~/.codex/skills/`。确认能直接找到 `~/.codex/skills/lightpath-video/SKILL.md`。升级前先备份自己的改动。
2. 在 Codex 新对话里说出选题，也可以附文章或表格。讲真实门店时请提供时间范围、售价和成本。用假设举例时，片中会注明「假设案例」。
3. 看完后接着说「保留奶油猫的声音，把每杯成本从 6 元改到 8 元，重新算算要几单加购」。需要换电脑时再说「把可编辑工程也给我」。

首次制作时，Codex 会检查本机的 Python、Skia、FFmpeg、ffprobe 和配音来源。随附的自动配音安装脚本适用于 Windows x64，首次下载约 2.96 GB 的模型权重。已有逐句录音时可以跳过语音模型。详见[安装与预演](#安装与预演)。

默认拿到 **MP4 成片、SRT 字幕、横竖两张封面和作品说明**。工作区保留可编辑工程。不装导演台，也能直接在 Codex 里完成制作、改稿和导出。

## 同一根绳，能多围出多少地？

> 用一根 20 米长的绳子，把长方形围成正方形。让我也能改一条边的长度，看看面积怎么变。

[![长方形的两边从 2 米和 8 米变成 5 米和 5 米，周长保持 20 米，面积从 16 平方米变为 25 平方米](docs/showcase/perimeter.webp)](docs/showcase/perimeter.mp4?raw=true)

[看几何短片](docs/showcase/perimeter.mp4?raw=true) · [字幕](docs/showcase/perimeter.srt) · [可编辑实验](assets/perimeter/episode.json)

加上 `--web`，就能得到一个可离线打开的 HTML 文件。看完动画，可以按章节回看、拖动参数试算。数值一改，原片会暂停，避免旧旁白和新答案对不上。换成 `cafe` 可试奶油猫版第二杯半价，换成 `halfprice` 可看同题流光图解。

```shell
python -B scripts/studio.py new work/garden --sample perimeter
python -B scripts/studio.py auto work/garden --height 720 --web --editable
```

## 改一个数字，结论怎么跟着变？

> 用光迹科普做条动画，讲讲咖啡降价。

一位咖啡店长试了这句话。看到动画里「多卖 20 杯，反而少赚 40 元」，她紧接着问了两句。「我只说了降价，这 40 块是哪儿来的？」「那改成多卖 25 杯呢？」

[![一句需求变成咖啡动画，销量和贡献朝两个方向变化。点击查看有声成片](docs/dialogue.webp)](docs/dialogue.mp4?raw=true)

**[播放双女声成片 · 70.7 秒 · 1080p](docs/dialogue.mp4?raw=true)** · [字幕](docs/dialogue.srt) · [片尾预览](docs/follow.mp4?raw=true) · [4∶3 横封](docs/dialogue-landscape.png) · [9∶16 竖封](docs/dialogue-portrait.png)

上方动图为静音节选。完整视频由两位合成女声对话。约第 44 秒那声「哈」是用女声重演的尾音问题，紧接着可以听到单句补录后的效果。

片中的咖啡店原来卖 100 杯。每杯售价 20 元，变动成本 10 元。降价 2 元后，原来的 100 杯少收 200 元，每多卖一杯能补回 8 元。

| 多卖杯数 | 新增贡献 | 与原来相比 |
| --- | --- | --- |
| 20 杯 | 160 元 | 少 40 元 |
| 25 杯 | 200 元 | 刚好追平 |

这里追平的是降价前的边际贡献。门店整体能否盈利，还要看固定成本。[数据联动](docs/data.md)让图形、数字、字幕和旁白共用一份计算。改数后，系统会指出哪些已声明的结论失效。写死在插画或文案里的内容仍需复核。

## 同一段对白，先让观众听到哪一句？

> 用光迹科普做个咖啡店短剧。天天来的顾客花了 18 元，两个月没来的朋友只花了 9 元。试试两种开头，保留原片。

一种从「你这杯多少钱？」开始。另一种直接接上两句「九块。」「我天天来，十八！」两张小票同时出现在画面里。等观众看出价差，再亮出五折券。小林说「那我也消失两个月试试」，问题就从“谁买得便宜”变成了“店长怎么才能留住常客”。

光迹科普会按题材参考 [12 种开场剪法](docs/retention.md)。工程里有合适的逐句录音时，可以把 2 到 8 句重排成最长 15 秒的有声试剪，保留正式成片。审片时检查关键对照能否同屏看清、答案在哪一秒出现，以及哪些地方说了很久却没演出变化。用[离线盲测](docs/blindtest.md)分别问观众看懂了什么、还想不想看。真实留存率要看发布后的平台数据。

## 在光迹导演台里改一个镜头

[![光迹导演台打开咖啡降价案例，左栏选择镜头，右栏修改台词，右上角交给 Codex](docs/director-windows.png)](docs/windows.md)

想看多卖 25 杯的版本？在**光迹导演台 1.1** 里打开成片，把案例数据里的 20 改成 25。导演台会保存分镜，把相对原片的改动交给 Codex。修改要求可以留空，也可以补一句「保留两位女生的声音，只重录改过的那句话」。

1. 在「Codex 成片」点开视频。导演台会在本机匹配成片和工程。作品存在其他目录时，点「选择工作区」。
2. 改好后点「让 Codex 修改 → 保存并交给 Codex」，不用复制提示词。同一工作区有多个对话时，选一次原对话，导演台会记住。只想回看讨论，点「打开对话」即可。
3. 等 Codex 在副本里制作新版，期间保留导演台窗口。自绘镜头预览显示原片，改动要等重新渲染后才能看到。请保留工程，单独一份 MP4 无法还原分镜。

**[下载光迹导演台 1.1.0 · Windows x64](https://github.com/Yujianrx/lightpath-video/raw/refs/heads/director-windows/downloads/LightpathDirector-Setup.exe)** · [安装说明与校验值](https://github.com/Yujianrx/lightpath-video/blob/director-windows/docs/windows.md) · [独立分支与源码](https://github.com/Yujianrx/lightpath-video/tree/director-windows) · [从源码构建](windows/README.md)

支持 Windows 10 和 11，需要 WebView2。安装包未签名。本地编辑可离线使用，提交制作任务会使用本机登录的 Codex 账号。直接跳转需要安装 Codex 桌面版并在 Windows 注册链接。

## 从开场到片尾

[选题与创作预设](docs/editorial.md) · [流光动画](docs/ember.md) · [创作者偏好与反馈](docs/creatorlog.md) · [升级路线](docs/roadmap.md)

- **前三秒边说边演。** 说到「一句话」，需求弹出。说到「AI」，图标亮起。说到「做出整条动画」，杯子和金币动起来。[提炼重点](docs/focus.md) · [比较首镜](docs/shotplan.md) · [校准落点](docs/timing.md)
- **让观众的问题带着故事走。** 给讲解员和店长分别选声线，满意的句子可以锁定。合成句出现明显的孤立尾音等问题时，系统会按条件尝试一次补录。[双人对话](docs/dialogue.md) · [选录与锁定](docs/takes.md)
- **让画面讲清变化。** 可以用 [36 种动态构图](docs/layouts.md)、[3D 讲解员](docs/characters.md)，也可以为题目原创动画。下一期能[沿用栏目](docs/series.md)的配色、角标、配乐和声线设置。
- **导出后再审片。** 系统检查成片、声音和动作时间，创作者复核数字、专名和读音。可以查看[解码后的画面](docs/screencheck.md)，或用[离线盲测包](docs/blindtest.md)请第一次看的观众判断静音开场是否讲清重点。
- **留一句关注邀请。** 默认在正文后播放 2.2 秒[关注动画](docs/identity.md#片尾关注动画)，沿用本期图标和配色。直接说「片尾换成关注我，一起算清开店的账」或「这条不用关注提醒」。启用品牌片尾时，提醒合并在原来的 1.9 秒里。

## 更多样片

| 看样片 | 观察什么 | 示例工程 |
| --- | --- | --- |
| [会员复购 · 24 秒](docs/members.mp4?raw=true) | 复购人数增加，复购率一定提高吗？ | [members](assets/members/episode.json) |
| [新品上市 · 静音 15 秒](docs/launch.mp4?raw=true) | 新品如何替代已有订单？ | [launch](assets/launch/episode.json) |
| [成交率 · 约 17 秒](docs/host.mp4?raw=true) | 3D 角色怎样指向变化的数字？ | [host](assets/host/episode.json) |
| [门店培训 · 竖屏 12 秒](docs/training.mp4?raw=true) | 满减门槛两边，收银结果有什么差别？ | [training](assets/training/episode.json) |

样片数据均为假设。早期作品制作时尚未加入关注动画。下方的八折促销案例与双女声演示使用不同的售价和成本假设。

## 在命令行复现改数

新选题由 Codex 理解和编排，命令行读取已写好的工程。完成[环境准备](#安装与预演)后，在仓库根目录使用两个新的工作目录。

```powershell
python -B -X utf8 scripts/ready.py
python -B -X utf8 scripts/studio.py auto work/margin --sample margin --output work/exports
python -B -X utf8 scripts/studio.py auto work/revision --from-project work/margin/render/project.lightpath --set extra=25 --output work/exports
```

以上命令复现的是片中[咖啡算账](assets/margin/episode.json)的逻辑。首页双女声演示另有专门的绘图和录音。重跑已有工作目录时，去掉 `--sample` 和 `--from-project`。想让导出目录也带上可移交工程，加 `--editable`。

[自动制片](docs/auto.md) · [在对话里改片](docs/projects.md) · [交付和定时队列](docs/publish.md)

外发需要配置 HTTP 接收端并逐项确认任务。定时发送还需运行轮询器或配置系统调度。项目没有预设社交平台账号。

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

**制作边界**　命令行读取结构化分镜。原始表格和长文需要先整理成数据、镜头和解说。六种基础图解、36 种动态模板和随附案例均可用于横竖屏。第三方插画未提供竖版绘图函数时，会等比缩放并单独排列标题和字幕。内置角色能随声音强弱开口。暂不提供音素级口型或自动实拍生成。导出前仍需人工核对事实、读音和画面。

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

`review` 会准备全片音轨、字幕和每个镜头的关键帧。先听读音、看断句，再执行 `render`。同一工程会复用已合成且内容和配音参数未变的语句。已封存成片后，review 和 preview 写入 render/inspection，保留正式版。

### 语音模型与本地文件

默认使用 VoxCPM2。另有 **IndexTTS 2.5** 和 **Qwen3-TTS CustomVoice** 两个可选预设，需自行配置独立环境和权重。这两个可选引擎未随包进行真实模型推理验证。运行 `python scripts/studio.py engines` 查看选项，详见[模型配置与限制](docs/voices.md)。

| 组件 | 作用 | 获取方式 |
| --- | --- | --- |
| [VoxCPM2](https://github.com/OpenBMB/VoxCPM) | 根据文字合成旁白 | 安装时下载 [Q8_0 权重](https://huggingface.co/audio-cpp/audio.cpp-gguf/tree/main/VoxCPM2-GGUF)，约 2.96 GB |
| [audio.cpp](https://github.com/0xShug0/audio.cpp/releases/tag/v0.9.8-mr3-acemusic) | 在 CPU 上运行语音模型 | 安装脚本提供 Windows x64 版本 |
| [voice-energetic.wav](assets/voice-energetic.wav) | 为默认男声提供音色参考 | 仓库随附的合成音频 |

模型和推理程序存放在仓库之外。安装脚本下载时会校验 SHA-256。默认目录为 `$HOME\.codex\runtimes\lightpath-video\voxcpm2`。安装完成后，旁白合成、Skia 绘图和 FFmpeg 编码均在本机完成。画面由代码绘制，无需视频生成模型。

**使用自己的录音**时，给每句解说指定工程内的 `audio` 文件即可跳过模型安装。只设置 `voice_ref` 仍需模型合成旁白。请使用已获授权的录音。详见[配音与分镜格式](references/format.md)。

## 八折促销案例的提问方式

将仓库放在 Codex 的技能目录下，文件夹命名为 `lightpath-video`。完成上面的安装后，就可以直接提出制作要求。

> 用光迹科普做一条约 90 秒的经营科普。假设咖啡原价 20 元，单杯变动成本 12 元，每天卖 100 杯。打八折后每天卖 150 杯。先让观众猜营业额和边际贡献怎么变，再用动画算出追平原来贡献需要卖多少杯。标明是假设案例，交付视频、字幕和可编辑分镜。

内置柱状图、流程图、因果回路、漏斗、存量图和重点画面。修改数字、解说或章节时，直接编辑工程中的 [分镜文件](assets/starter/episode.json)。需要专门的视觉表达时，可以用 [art.py](assets/coffee/art.py) 编写绘图逻辑。

## 如何复现八折促销案例

先完成上面的安装与预演，并装好配音组件。若已有同名工程，跳过第一行。示例通过 `--art` 执行本地 Python 脚本，请先确认代码可信。

```powershell
python scripts/studio.py new work/coffee --sample coffee
python scripts/studio.py check work/coffee --art
python scripts/studio.py review work/coffee --art
python scripts/studio.py render work/coffee --art
```

成片在 `work/coffee/render/episode.mp4`。八折促销演示对三句旁白末尾的杂音做了人工清理，重新合成时音色、停顿和片长可能略有差异。只看分镜时，可在 `review` 后加 `--rough`，查看 `work/coffee/rough/shots/`。把命令中的 `coffee` 换成 `team` 可复现[客服案例](docs/team.png)。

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

对 Codex 说「用英语讲，中文字幕」或「先用普通话问一遍，再用英语解释」。[闪电与雷声](assets/bilingual/episode.json)用 VoxCPM2 给两个角色分别设置了声线。字幕写在 `text`，需要另读的台词写在 `read`。为每个角色选择匹配语种的 `voice_style`，配音引擎会按原稿朗读，翻译由写稿环节完成。[声音设置](docs/voices.md) · [双语示例字幕](docs/showcase/bilingual.srt)

```shell
python -B scripts/studio.py new work/lightning --sample bilingual
python -B scripts/studio.py render work/lightning --height 720
```

把关键句标为「铺垫、提问、讲解、转折、落点」之一。例如 `{"text":"反而少了两百块。","delivery":"转折","emphasis":"少了"}`。在支持重音同步的图表中，变化可以跟着“少了”出现。没有词时间戳时，程序会标记估算位置。想检查漏读和多读，需提供转写或配置可选的本地语音识别。

- **固定主播**　八折促销样片使用随附的合成男声参考音。咖啡降价短片让讲解员和店长分别使用两种合成女声。自定义 `voice_style` 会停用默认参考音。需要统一音色时，显式指定同一份已授权的 `voice_ref`。
- **分开写和读**　字幕可写“营收涨了 20%”，用 `read` 指定“营收涨了百分之二十”。重音和情绪放在独立字段，尤其留意金额、折扣和多音字。
- **先听再导出**　试听开场、关键计算与收尾。音色和情绪可能逐句变化。修正漏读或停顿后重新生成音轨、字幕和视频，保持三者同步。

[配音示例与交付检查](docs/narration.md) · [分镜与参数](references/format.md) · [事实核对](references/story.md)

## 交付说明

下表是本机渲染目录。`auto` 和 `deliver` 还会在这里保存 `project.lightpath` 和 `project.zip`。单独运行 `render` 生成视频和封面，不自动打包工程。

| `work/episode/render/` | 用途 |
| --- | --- |
| `episode.mp4` | 带画面字幕、旁白和章节的成片，H.264 / AAC |
| `captions.srt` | 单独上传或编辑的字幕 |
| `voice.wav` | 检查旁白节奏和停顿 |
| `shots/`、`review.json` | 检查构图、关注动画、字幕阅读速度和章节宽度 |
| `timing.json` | 查看字幕帧范围、重音触发帧及定位依据 |
| `review.json` 中的 `listen_again` | 按镜头、句子和时间定位需要复听的片段 |

[技能说明](SKILL.md) · [安装、依赖与素材授权](references/production.md)
