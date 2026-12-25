# 选择配音引擎

已有项目继续使用 VoxCPM2。需要用同一位主播比较语气，优先试 [IndexTTS 2.5](https://github.com/index-tts/index-tts)。希望直接选用预设说话人，可试 [Qwen3-TTS CustomVoice](https://github.com/QwenLM/Qwen3-TTS)。已有录音的句子仍优先使用 `audio`。

| 命令行选项 | 适用方式 | 需要准备 |
| --- | --- | --- |
| `--engine voxcpm2` | 普通话、英语或双语分角色配音，支持参考音和文字设计音色 | [原有安装脚本](../references/production.md) |
| `--engine indextts25` | 固定音色，逐句调整情绪强度 | IndexTTS 2.5 独立环境、权重、参考音 |
| `--engine qwen3` | 使用官方内置音色和自然语言语气指令 | Qwen3-TTS 1.7B CustomVoice 独立环境与权重 |

[预设文件](../presets/voices.json)包含模型名称和默认参数。仓库不包含模型权重。两个新增引擎及可选转写适配器均未做真实推理测试，硬件要求、运行时版本、模型许可和实际听感需按各自上游说明确认。缺少配置会明确报错，不会静默换用其他引擎。

## 同一段内容，听两种语言

[普通话](showcase/lightning-zh.mp3?raw=true) · [英语](showcase/lightning-en.mp3?raw=true) · [双语成片](showcase/bilingual.mp4?raw=true) · [分镜与声线](../assets/bilingual/episode.json)

在已安装 VoxCPM2 的光迹环境中执行以下命令。两个角色各用独立的 `voice_style` 和合成参数。语种跟随口播稿，`zh` 和 `en` 是本例中的角色名。无需修改全局默认声音。

```shell
python -B scripts/studio.py new work/lightning --sample bilingual
python -B scripts/studio.py check work/lightning
python -B scripts/studio.py render work/lightning --height 720
```

想让观众读中文、听英语时，在示例的英语角色下使用这一句。

```json
{
  "speaker": "en",
  "text": "为什么先看到闪电，才听到雷声？",
  "read": "Why do we see lightning before we hear thunder?"
}
```

只用英语时，把示例中 `speakers.en` 的 `voice_style` 和 `voice_seed` 移到工程顶层，去掉逐句的 `speaker`。使用普通话时可以沿用已有设置。换语种前检查工程是否显式绑定了 `voice_ref`，保留用户锁定的录音和角色。文字设计音色时移除无关的参考音。更换字幕后先检查竖屏断行，再按实际生成的声音核定时长。可选引擎与自动转写的语言覆盖需单独验证。

## 先看分镜和配置

在仓库根目录运行以下 PowerShell 命令。首次使用可先运行 `python scripts/prepare.py --no-speech` 安装渲染依赖。已创建 `work/counter` 时跳过第二行。

```powershell
python scripts/studio.py engines
python scripts/studio.py new work/counter --sample counter
python scripts/studio.py check work/counter --art --engine indextts25
python scripts/studio.py review work/counter --art --scene 2 --rough --engine indextts25
```

`engines` 列出预设，`check` 校验工程结构，`--rough` 估算时长。这些步骤不加载语音模型，也不能证明模型可用。只对已检查的绘图脚本启用 `--art`。

## IndexTTS 2.5

按[上游安装说明](https://github.com/index-tts/index-tts#usage)准备可以导入 `indextts.infer_v2_5` 的独立 Python 环境和 [IndexTeam/IndexTTS-2.5](https://huggingface.co/IndexTeam/IndexTTS-2.5)。用上游方式在该环境中准备好依赖、辅助模型和缓存。下面的路径仅为示例，权重目录中应包含 `config.yaml`。

```powershell
$env:LIGHTPATH_INDEX_PYTHON = 'D:\IndexTTS\.venv\Scripts\python.exe'
$env:LIGHTPATH_INDEX_MODEL = 'D:\IndexTTS\checkpoints'
python scripts/studio.py review work/counter --art --scene 2 --engine indextts25
```

试听 `work/counter/audition/02/indextts25/render/voice.wav`。要在工程中固定该选择，可把下面两个字段加入 `episode.json` 顶层。

```json
{
  "voice_engine": "indextts25",
  "voice_options": {"emotion_strength": 0.55}
}
```

默认使用随附的合成参考音。若改动过 `voice_style` 或 `voice_seed`，请显式设置工程内获授权的 WAV 文件，例如 `"voice_ref":"speaker.wav"`。情绪描述来自 `delivery`、`emotion` 或章节语气。强度范围为 0–1，设为 0 可关闭文本情绪分析。此适配器使用参考音控制音色，未提供单独的词重音 API。`emphasis` 仍可供图解定位。

## Qwen3-TTS

按[官方说明](https://github.com/QwenLM/Qwen3-TTS#usage)配置可导入 `qwen_tts`、`torch`、`soundfile` 的 Python 环境。准备完整的 [1.7B CustomVoice](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice) 本地目录。Base 和 VoiceDesign 接口不同。

```powershell
$env:LIGHTPATH_QWEN_PYTHON = 'D:\QwenTTS\.venv\Scripts\python.exe'
$env:LIGHTPATH_QWEN_MODEL = 'D:\models\Qwen3-TTS-12Hz-1.7B-CustomVoice'
python scripts/studio.py review work/counter --art --scene 2 --engine qwen3
```

试听 `work/counter/audition/02/qwen3/render/voice.wav`。预设男声为 `Uncle_Fu`。使用 `"voice_options":{"speaker":"Serena"}` 选择其他内置音色，删除自定义 `voice_ref`，并让 `voice_style` 与说话人一致。语气和重音通过 `instruct` 提示，不能保证每次都读在指定位置。

## 使用边界

- 命令行的 `--engine` 优先于工程的 `voice_engine`。完整导出时将 `review` 改为 `render` 并移除 `--scene 2`。可选引擎会在工程目录下分别创建 `indextts25/` 和 `qwen3/`，竖屏再加 `portrait/`，随后是 `render/` 或 `rough/`。
- 备用引擎由独立 Python 子进程调用，只从环境变量读取解释器和模型路径。不会代为安装。优先离线运行，第三方工具及辅助模型的网络行为请按所用版本核对。不要将路径、密钥、私人录音或模型目录提交到仓库。
- 切换引擎或参考音会分开缓存。原地更换可选模型权重时，设置新的 `$env:LIGHTPATH_MODEL_REVISION` 值。切换后重新生成时间线与字幕，逐句试听。单独的录音不经过语音模型。
