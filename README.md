English | [简体中文](README.zh-CN.md)

# 光迹科普 · Lightpath Video

A tool for making Chinese business explainer animations for business owners and operations teams. Codex helps organize the topic and script, and the local renderer aligns each narration sentence with the animated diagrams, subtitles, and chapters.

The default column name is 「系统看经营」, and the visuals use a black background with animated dot grids and line illustrations, with purple highlighting key points. Both the column name and the style can be adjusted as needed.

[Color and voice previews](references/direction.md) · [Choose a voice model](docs/voices.md) · [Emphasis sync and audio checks](docs/timing.md)

## 八折促销，多卖五成，划算吗？

[![Excerpt from the coffee shop promotion animation; click to download the full narrated version](docs/coffee.webp)](docs/coffee.mp4?raw=true)

[Download the full narrated version · 1080p MP4](docs/coffee.mp4?raw=true)　[Chinese subtitles](docs/coffee.srt)　[Storyboard and data](assets/coffee/episode.json)　[Drawing code](assets/coffee/art.py)

The preview above is a silent excerpt. The full video is **1 min 14 s · 6 shots · 3 chapters · narration synthesized with VoxCPM2**

A cup of coffee is discounted from 20 yuan to 16 yuan, while the variable cost per cup stays at 12 yuan. Daily sales rise from 100 cups to 150 cups: revenue increases by 400 yuan, but contribution margin decreases by 200 yuan. The animation first breaks down the price of one cup of coffee, then shows the feedback loop between discount and sales, and finally proposes a controlled store experiment.

This is a fictional single-store case. Selling 200 cups would recover the original daily contribution margin of 800 yuan. Whether the promotion is profitable also depends on fixed costs, and whether it brings in additional purchases also needs control data.

The same calculation can also be explained in four portrait shots. The image below comes from the amber-theme preview of the [coffee short](assets/counter/episode.json).

![The coffee short goes from sales growth and contribution change to per-cup cost and the number of cups needed to break even](docs/counter-portrait.png)

## Scope

| Question to explain | What the visuals can show | What the author needs to confirm |
| --- | --- | --- |
| Which step loses the most people? | Compare counts, proportions, and differences step by step with funnels and bar charts | The same group of people, the same observation period, and a clear denominator for each step |
| Why is the team always firefighting? | The [support ticket case](assets/team/episode.json) uses a causal loop to show the relationship between patching issues and investing in prevention | Arrows represent mechanisms still to be verified; before-and-after changes alone cannot prove causality |
| Why are orders piling up? | Show inflow, processing, and remaining quantities with process and stock diagrams | Distinguish stock at a point in time from flow over a period of time |

**Output specs**　Default 1920 × 1080 at 30 fps; 9∶16 portrait export is also supported. The shorter side can be 540, 720, 1080, 1440, or 2160 pixels. Subtitles are synced sentence by sentence; on-screen subtitles can be turned off while keeping the SRT. The actual length varies with narration, pauses, and recordings.

**Production limits**　The command line reads structured storyboards. Raw spreadsheets and long texts first need to be organized into data, shots, and narration. The six built-in diagram types and the included cases all have landscape and portrait layouts. When third-party illustrations do not provide a portrait drawing function, they are scaled proportionally, and titles and subtitles are arranged separately. There is currently no automatic live-action generation or lip-sync feature. Facts, pronunciation, and visuals still need to be checked manually before export.

## Installation and preview

The instructions below use Windows and PowerShell as the example, and all commands are run from the repository root. The bundled automatic narration installation script currently provides audio.cpp for Windows x64 only.

Prepare Python 3.12, and add FFmpeg and ffprobe to PATH. FFmpeg needs to support libx264 and AAC.

```powershell
python scripts/prepare.py --no-speech
python scripts/studio.py doctor
python scripts/studio.py new work/episode
python scripts/studio.py check work/episode
python scripts/studio.py preview work/episode --rough --seconds 12
```

Open `work/episode/rough/preview.mp4` to view the first 12 seconds. At this stage, durations are estimated from the text and speech synthesis is skipped. You can still preview when `doctor` shows `VoxCPM2 Q8_0 (CPU) False`. When previewing an existing project again, skip `new`.

### Add narration and export

Automatic narration uses **VoxCPM2**. For a first-time installation, you can run `python scripts/prepare.py` directly. If you have already completed the preview above, you only need to add the narration components.

```powershell
python scripts/prepare.py --model-only
python scripts/studio.py doctor
python scripts/studio.py review work/episode
python scripts/studio.py render work/episode
```

`review` prepares the full audio track, subtitles, and keyframes for each shot. Listen to the pronunciation and check the sentence breaks first, then run `render`. Within the same project, sentences that have already been synthesized and whose content and narration parameters have not changed are reused.

### Voice models and local files

VoxCPM2 is used by default. There are also two optional presets, **IndexTTS 2.5** and **Qwen3-TTS CustomVoice**, which require you to set up separate environments and weights yourself. The voice models were not run for verification this time. Run `python scripts/studio.py engines` to see the options; see [model configuration and limitations](docs/voices.md) for details.

| Component | Purpose | How to get it |
| --- | --- | --- |
| [VoxCPM2](https://github.com/OpenBMB/VoxCPM) | Synthesizes narration from text | Downloads the [Q8_0 weights](https://huggingface.co/audio-cpp/audio.cpp-gguf/tree/main/VoxCPM2-GGUF) during installation, about 2.96 GB |
| [audio.cpp](https://github.com/0xShug0/audio.cpp/releases/tag/v0.9.8-mr3-acemusic) | Runs the voice model on the CPU | The installation script provides the Windows x64 version |
| [voice-energetic.wav](assets/voice-energetic.wav) | Provides the voice reference for the default male voice | Synthesized audio included in the repository |

Models and inference programs are stored outside the repository. The installation script verifies SHA-256 when downloading. The default directory is `$HOME\.codex\runtimes\lightpath-video\voxcpm2`. After installation, narration synthesis, Skia drawing, and FFmpeg encoding all run locally. The visuals are drawn by code and do not require a video generation model.

**To use your own recordings**, assign an `audio` file inside the project to each narration sentence, which skips the model installation. Setting only `voice_ref` still requires the model to synthesize the narration. Please use recordings you are authorized to use. See [narration and storyboard format](references/format.md) for details.

## Using it in Codex

Place the repository in Codex's skills directory, with the folder named `lightpath-video`. Once the installation above is complete, you can make production requests directly.

> Use 光迹科普 to make a business explainer of about 90 seconds. Assume a coffee originally costs 20 yuan, the variable cost per cup is 12 yuan, and 100 cups are sold per day. After a 20% discount, 150 cups are sold per day. First let viewers guess how revenue and contribution margin change, then use animation to calculate how many cups need to be sold to recover the original contribution. Mark it as a hypothetical case, and deliver the video, subtitles, and editable storyboard.

Built-in visuals include bar charts, flowcharts, causal loops, funnels, stock diagrams, and highlight frames. To change numbers, narration, or chapters, edit the [storyboard file](assets/starter/episode.json) in the project directly. If you need a specific visual treatment, you can write drawing logic in [art.py](assets/coffee/art.py).

## How to reproduce the demo

First complete the installation and preview above, and install the narration components. If a project with the same name already exists, skip the first line. The example runs a local Python script via `--art`, so please make sure the code is trusted first.

```powershell
python scripts/studio.py new work/coffee --sample coffee
python scripts/studio.py check work/coffee --art
python scripts/studio.py review work/coffee --art
python scripts/studio.py render work/coffee --art
```

The finished video is at `work/coffee/render/episode.mp4`. For the demo on the front page, noise at the end of three narration sentences was cleaned up manually, so the voice, pauses, and length may differ slightly when synthesized again. To look only at the storyboard, add `--rough` after `review` and view `work/coffee/rough/shots/`. Replace `coffee` with `team` in the commands to reproduce the [support case](docs/team.png).

When modifying this case, check the data, assumptions, and narration in `episode.json`, as well as the numbers, labels, and per-sentence animations in `art.py`. Changing only the price will not automatically rewrite the narration.

### Try the portrait coffee short

The three commands below only check the storyboard and generate preview images; they do not need a voice model. Run the first line only when creating a new project.

```powershell
python scripts/studio.py new work/counter --sample counter
python scripts/studio.py check work/counter --art
python scripts/studio.py review work/counter --art --aspect 9:16 --brand --rough
```

The preview images are in `work/counter/portrait/rough/shots/`. Amber is used by default. Add `--theme classic` or `--theme ocean` to compare classic purple and deep ocean blue. Once the narration environment is ready, first listen to the second shot on its own, then export the portrait video with the column intro, outro, and sound cues.

```powershell
python scripts/studio.py review work/counter --art --scene 2
python scripts/studio.py render work/counter --art --aspect 9:16 --brand
```

The single-shot audio track is at `work/counter/audition/02/render/voice.wav`, and the portrait video is at `work/counter/portrait/render/episode.mp4`. Landscape and portrait are output separately, and the speech cache is shared.

## Narration tips

Mark each key sentence as one of 「铺垫、提问、讲解、转折、落点」. For example, `{"text":"反而少了两百块。","delivery":"转折","emphasis":"少了"}`. In charts that support emphasis sync, the change can appear along with “少了”. When word timestamps are unavailable, the program marks the estimated position. To check for skipped or extra words, provide a transcript or configure optional local speech recognition.

- **Keep a consistent narrator**　The sample uses the included synthesized male voice reference. A custom `voice_style` disables the default reference. To keep the voice consistent, explicitly specify the same authorized `voice_ref`.
- **Write and read separately**　A subtitle can read “营收涨了 20%”, while `read` specifies “营收涨了百分之二十”. Put emphasis and emotion in separate fields, and pay particular attention to amounts, discounts, and characters with multiple pronunciations.
- **Listen before exporting**　Listen to the opening, the key calculations, and the ending. Voice and emotion may vary from sentence to sentence. After fixing skipped words or pauses, regenerate the audio track, subtitles, and video so the three stay in sync.

[Narration examples and delivery checks](docs/narration.md) · [Storyboard and parameters](references/format.md) · [Fact checking](references/story.md)

## Deliverables

| `work/episode/render/` | Purpose |
| --- | --- |
| `episode.mp4` | Finished video with on-screen subtitles, narration, and chapters, H.264 / AAC |
| `captions.srt` | Subtitles for separate upload or editing |
| `voice.wav` | Check narration pacing and pauses |
| `shots/`、`review.json` | Check composition, subtitle reading speed, and chapter width |
| `timing.json` | View subtitle frame ranges, emphasis trigger frames, and how positions were determined |
| `listen_again` in `review.json` | Locate segments that need another listen by shot, sentence, and time |

[Skill documentation](SKILL.md) · [Installation, dependencies, and asset licensing](references/production.md)
