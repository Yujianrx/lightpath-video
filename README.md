English | [简体中文](README.zh-CN.md)

# Lightpath Video · 光迹科普

**Turn a question into an animated explainer with Mandarin or English narration.** Describe it in Codex, attach a table or share a draft. Lightpath writes the script, animates the explanation and exports a subtitled video. Change a number or recast a speaker in the same chat.

[Get started](#try-it-in-codex) · [Hear English](docs/showcase/lightning-en.mp3?raw=true) · [Hear Mandarin](docs/showcase/lightning-zh.mp3?raw=true) · [Watch both in one clip](docs/showcase/bilingual.mp4?raw=true) · [Windows editor](#edit-a-shot-in-lightpath-director)

> Have the cat café manager explain when a half-price second drink earns the shop more. Show both receipts.

[![The cat manager compares two ¥30 orders. An extra drink adds ¥4 in contribution, while discounting an existing order loses ¥10.](docs/showcase/cafe.webp)](docs/showcase/cafe.mp4?raw=true)

[Watch the 28.5 s short](docs/showcase/cafe.mp4?raw=true) · [Subtitles](docs/showcase/cafe.srt) · [Edit the scene](assets/cafe/episode.json) · [Build the character](art/creamcat/README.md)

The cat points to each receipt with a paw. Both orders cost the customer ¥30. The answer depends on how many drinks they would have bought at full price. The character has a dedicated synthetic voice and [five animated actions](docs/cafe.md). The included frames work without Blender.

## Try it in Codex

1. [Download the source ZIP](https://github.com/Yujianrx/lightpath-video/archive/refs/heads/main.zip). Extract it, rename the folder from `lightpath-video-main` to `lightpath-video` and put it under `~/.codex/skills/`. Check that `~/.codex/skills/lightpath-video/SKILL.md` exists. Back up any local changes before upgrading.
2. Start a new Codex conversation and ask for a video. You can attach a spreadsheet or article. For a real case, include the period, prices and costs. The skill can also use a clearly marked hypothetical example.
3. Continue in the same chat. Try “Keep the cat’s voice. Change the cost per cup from ¥6 to ¥8 and recalculate how many extra orders we need.” Ask for the editable project if you want to move it to another computer.

On first use, Codex checks the local environment. Rendering needs Python, Skia, FFmpeg and ffprobe. The included speech installer targets Windows x64 and downloads about 2.96 GB of model weights. Providing a recording for every line lets you skip the speech model. See [setup and voice options](#installation-and-preview).

You get **an MP4, an SRT file, two covers and a description**. The editable project stays in the workspace. You can create, revise and export the entire video in Codex without installing the editor.

## Same rope, different area

> Use a 20-metre loop of rope to show why a square can enclose more space than a narrow rectangle. Let me try other side lengths.

[![A two-by-eight rectangle becomes a five-by-five square. The perimeter stays at 20 metres as the area changes from 16 to 25 square metres.](docs/showcase/perimeter.webp)](docs/showcase/perimeter.mp4?raw=true)

[Watch the geometry short](docs/showcase/perimeter.mp4?raw=true) · [Subtitles](docs/showcase/perimeter.srt) · [Edit the experiment](assets/perimeter/episode.json)

Add `--web` to export a single offline HTML file with the video, chapter navigation and an interactive experiment. Changing a value pauses the original narration so it never describes the wrong result. Use `cafe` for the cat manager or `halfprice` for a diagram of the same offer.

```shell
python -B scripts/studio.py new work/garden --sample perimeter
python -B scripts/studio.py auto work/garden --height 720 --web --editable
```

## What changes when you edit one number?

> 用光迹科普做条动画，讲讲咖啡降价。

Ask for an animation about a coffee price cut. A shop manager tries that prompt in the video below, then asks where the numbers came from and what changes if she sells five more cups.

[![The manager's prompt turns into a coffee animation. Sales rise by 20 cups and contribution falls by 40 yuan. Open the full video with sound.](docs/dialogue.webp)](docs/dialogue.mp4?raw=true)

**[Watch the two-voice demo · 70.7 s · 1080p](docs/dialogue.mp4?raw=true)** · [Chinese subtitles](docs/dialogue.srt) · [Closing animation](docs/follow.mp4?raw=true) · [Landscape cover](docs/dialogue-landscape.png) · [Portrait cover](docs/dialogue-portrait.png)

The preview loops silently. The full video uses two synthetic female voices. The stray syllable around 44 seconds is a deliberate reenactment so you can hear the difference after a retake.

The shop starts at 100 cups. Each cup sells for ¥20 and costs ¥10 in variable expenses. A ¥2 discount gives up ¥200 on the original orders. Each additional cup now contributes ¥8.

| Additional cups | Contribution recovered | Change from the original day |
| --- | --- | --- |
| 20 | ¥160 | −¥40 |
| 25 | ¥200 | ¥0 |

At 25 extra cups the shop recovers its original contribution margin. This says nothing about whether the shop covers its fixed costs. In a [data-linked project](docs/data.md), the figures, narration and chart update together. The engine flags conclusions whose declared conditions no longer hold. Review any hard-coded claims or custom drawings separately.

## Which line should come first?

> Make an animated café skit. A regular pays ¥18. A friend who hasn’t visited in two months pays ¥9. Try two openings and keep the original cut.

One version starts with “How much was yours?” The other opens on both receipts. “Nine.” “I come every day and I paid eighteen!” The half-price coupon explains the difference. When the regular jokes about disappearing for two months, the viewer has a new question. How can the manager give her a reason to return?

Codex draws on [12 ways to open a video](docs/retention.md). With suitable per-line recordings, it can reorder two to eight lines into a separate preview of up to 15 seconds. The review flags long stretches of little visual change and uses storyboard cues to check when both prices appear together and when the answer arrives. An [offline viewer test](docs/blindtest.md) separates comprehension from willingness to keep watching. Actual retention requires platform data.

## Edit a shot in Lightpath Director

[![Lightpath Director with the original animation, shot list and editable dialogue](docs/director-windows.png)](docs/windows.md)

Want to hear the same two voices with the revised numbers? Open the video in **光迹导演台 1.1** and change the extra sales from 20 to 25 in the data panel. The editor can send the saved storyboard and the changes since the original cut straight to Codex. Leave the instructions blank or add a detail such as “Keep the two voices and retake just that line.”

1. Select a video under **Codex 成片**. The editor matches local exports to their projects. Use **选择工作区** if you keep them elsewhere.
2. Choose **让 Codex 修改 → 保存并交给 Codex**. If several conversations match the workspace, choose the one that made the video. The editor remembers your choice. **打开对话** opens the chat without submitting edits.
3. Keep the editor running while Codex works on a separate copy. For custom drawings, the player shows the original cut until Codex renders the revision. An MP4 alone cannot restore the storyboard.

**[Download Lightpath Director 1.1.0 for Windows x64](https://github.com/Yujianrx/lightpath-video/raw/refs/heads/director-windows/downloads/LightpathDirector-Setup.exe)** · [Setup and checksum](https://github.com/Yujianrx/lightpath-video/blob/director-windows/docs/windows.md) · [Source and build instructions](https://github.com/Yujianrx/lightpath-video/tree/director-windows/windows)

The editor has a Chinese interface and requires Windows 10 or 11 with WebView2. The installer is unsigned. Local editing works offline. Sending a task uses your signed-in Codex account. Opening a chat requires the Codex desktop app and its Windows link handler.

## How the video comes together

[Plan the story](docs/editorial.md) · [Explore the animation style](docs/ember.md) · [Use creator feedback](docs/creatorlog.md) · [Roadmap](docs/roadmap.md)

- **Open with the payoff.** In the first three seconds, the request appears, the AI icon lights up and the animation starts on the corresponding spoken words. [Opening brief](docs/focus.md) · [Shot comparisons](docs/shotplan.md) · [Timing](docs/timing.md)
- **Let the viewer ask the next question.** Give each speaker a voice, keep good takes and rerecord an individual line. Strong audio warnings can trigger one retry on eligible generated lines. [Dialogue](docs/dialogue.md) · [Takes](docs/takes.md)
- **Show the change.** Choose from 36 [animated layouts](docs/layouts.md), use a [3D presenter](docs/characters.md) or draw a scene for the specific example. Reuse [series settings](docs/series.md) for colors, music, marks and voice direction.
- **Check the result.** The workflow checks the exported video, speech and timing. Watch the [decoded frames](docs/screencheck.md) and listen for names and numbers. An optional [offline viewer test](docs/blindtest.md) lets people judge the opening without sound.
- **End with one invitation.** A 2.2-second [follow animation](docs/identity.md#片尾关注动画) uses the current logo and colors. Say “Change the ending to 关注我，一起算清开店的账” or “Skip the follow reminder.” If the branded outro is enabled, the invitation shares its existing 1.9 seconds.

## More examples

| Watch | Look for | Example project |
| --- | --- | --- |
| [Returning customers · 24 s](docs/members.mp4?raw=true) | Why the count and the rate can move differently | [members](assets/members/episode.json) |
| [A product launch · 15 s, silent](docs/launch.mp4?raw=true) | How a new item can replace existing orders | [launch](assets/launch/episode.json) |
| [Conversion rate · 17 s](docs/host.mp4?raw=true) | A 3D presenter pointing at the figures | [host](assets/host/episode.json) |
| [Store training · 12 s, portrait](docs/training.mp4?raw=true) | How the checkout changes at the discount threshold | [training](assets/training/episode.json) |

These are illustrative examples. Older clips predate the follow animation. The [20% discount example](#a-different-coffee-experiment) below uses different assumptions from the dialogue.

## Run a data-linked example

Codex writes the script and storyboard for a new topic. The command line runs a prepared project. After [setup](#installation-and-preview), use two new working directories for the following example.

```powershell
python -B -X utf8 scripts/ready.py
python -B -X utf8 scripts/studio.py auto work/margin --sample margin --output work/exports
python -B -X utf8 scripts/studio.py auto work/revision --from-project work/margin/render/project.lightpath --set extra=25 --output work/exports
```

This runs the [calculation example](assets/margin/episode.json) used in the story. The featured dialogue has its own drawings and recordings. For an existing working directory, omit `--sample` and `--from-project`. Add `--editable` to include a portable project in the delivery folder.

[Automatic production](docs/auto.md) · [Edit a project](docs/projects.md) · [Team handoff and scheduling](docs/publish.md)

Delivery to an external HTTP endpoint needs a configured destination and an explicitly confirmed job. Scheduled jobs also need a running worker or system scheduler. There is no preconfigured social account.

## A different coffee experiment

[![Excerpt from the coffee shop promotion animation; click to download the full narrated version](docs/coffee.webp)](docs/coffee.mp4?raw=true)

[Download the full narrated version · 1080p MP4](docs/coffee.mp4?raw=true)　[Chinese subtitles](docs/coffee.srt)　[Storyboard and data](assets/coffee/episode.json)　[Drawing code](assets/coffee/art.py)

This earlier preview is silent. The full video is **1 min 14 s · 6 shots · 3 chapters · narration synthesized with VoxCPM2**

In this separate example, a cup of coffee is discounted from 20 yuan to 16 yuan, while the variable cost per cup stays at 12 yuan. Daily sales rise from 100 cups to 150 cups. Revenue increases by 400 yuan, but contribution margin decreases by 200 yuan. The animation first breaks down the price of one cup of coffee, then shows the feedback loop between discount and sales, and finally proposes a controlled store experiment.

This is a fictional single-store case. Selling 200 cups would recover the original daily contribution margin of 800 yuan. Whether the promotion is profitable also depends on fixed costs, and whether it brings in additional purchases also needs control data.

The same calculation can also be explained in four portrait shots. The image below comes from the amber-theme preview of the [coffee short](assets/counter/episode.json).

![The coffee short goes from sales growth and contribution change to per-cup cost and the number of cups needed to break even](docs/counter-portrait.png)

## Scope

| Question to explain | What the visuals can show | What the author needs to confirm |
| --- | --- | --- |
| Which step loses the most people? | Compare counts, proportions, and differences step by step with funnels and bar charts | The same group of people, the same observation period, and a clear denominator for each step |
| Why is the team always firefighting? | The [support ticket case](assets/team/episode.json) uses a causal loop to show the relationship between patching issues and investing in prevention | Arrows describe a hypothesis. Changes over time alone cannot prove causality |
| Why are orders piling up? | Show inflow, processing, and remaining quantities with process and stock diagrams | Distinguish stock at a point in time from flow over a period of time |

**Video format.** The default is 1920 × 1080 at 30 fps. Portrait output is 1080 × 1920. Set the short side to 540, 720, 1080, 1440 or 2160 pixels. Turning off burned-in subtitles keeps the SRT file.

**What to review.** The six base diagram types and the layout library support both orientations. Custom art without a portrait layout scales to fit. A presenter can open its mouth in response to voice amplitude. Check the pronunciation, numbers and framing yourself. Phoneme-level lip sync and live-action generation are outside the scope of this renderer.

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

VoxCPM2 is used by default. There are also two optional presets, **IndexTTS 2.5** and **Qwen3-TTS CustomVoice**, which require you to set up separate environments and weights yourself. The featured video uses VoxCPM2. The two optional engines have not been verified with live model inference. Run `python scripts/studio.py engines` to see the options; see [model configuration and limitations](docs/voices.md) for details.

| Component | Purpose | How to get it |
| --- | --- | --- |
| [VoxCPM2](https://github.com/OpenBMB/VoxCPM) | Synthesizes narration from text | Downloads the [Q8_0 weights](https://huggingface.co/audio-cpp/audio.cpp-gguf/tree/main/VoxCPM2-GGUF) during installation, about 2.96 GB |
| [audio.cpp](https://github.com/0xShug0/audio.cpp/releases/tag/v0.9.8-mr3-acemusic) | Runs the voice model on the CPU | The installation script provides the Windows x64 version |
| [voice-energetic.wav](assets/voice-energetic.wav) | Provides the voice reference for the default male voice | Synthesized audio included in the repository |

Models and inference programs are stored outside the repository. The installation script verifies SHA-256 when downloading. The default directory is `$HOME\.codex\runtimes\lightpath-video\voxcpm2`. After installation, narration synthesis, Skia drawing, and FFmpeg encoding all run locally. The visuals are drawn by code and do not require a video generation model.

**To use your own recordings**, assign an `audio` file inside the project to each narration sentence, which skips the model installation. Setting only `voice_ref` still requires the model to synthesize the narration. Please use recordings you are authorized to use. See [narration and storyboard format](references/format.md) for details.

## The 20% discount prompt

Place the repository in Codex's skills directory, with the folder named `lightpath-video`. Once the installation above is complete, you can make production requests directly.

> Use 光迹科普 to make a business explainer of about 90 seconds. Assume a coffee originally costs 20 yuan, the variable cost per cup is 12 yuan, and 100 cups are sold per day. After a 20% discount, 150 cups are sold per day. First let viewers guess how revenue and contribution margin change, then use animation to calculate how many cups need to be sold to recover the original contribution. Mark it as a hypothetical case, and deliver the video, subtitles, and editable storyboard.

Built-in visuals include bar charts, flowcharts, causal loops, funnels, stock diagrams, and highlight frames. To change numbers, narration, or chapters, edit the [storyboard file](assets/starter/episode.json) in the project directly. If you need a specific visual treatment, you can write drawing logic in [art.py](assets/coffee/art.py).

## Reproduce the 20% discount example

First complete the installation and preview above, and install the narration components. If a project with the same name already exists, skip the first line. The example runs a local Python script via `--art`, so please make sure the code is trusted first.

```powershell
python scripts/studio.py new work/coffee --sample coffee
python scripts/studio.py check work/coffee --art
python scripts/studio.py review work/coffee --art
python scripts/studio.py render work/coffee --art
```

The finished video is at `work/coffee/render/episode.mp4`. For the older 20% discount video, noise at the end of three narration sentences was cleaned up manually, so the voice, pauses, and length may differ slightly when synthesized again. To look only at the storyboard, add `--rough` after `review` and view `work/coffee/rough/shots/`. Replace `coffee` with `team` in the commands to reproduce the [support case](docs/team.png).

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

[Lightning and thunder](assets/bilingual/episode.json) gives each speaker a separate VoxCPM2 voice. Ask for English, Mandarin or both. Use `text` for the caption and `read` for the spoken words. Choose a matching `voice_style` for each language. The engine reads the supplied script and does not translate it. [Voice setup](docs/voices.md) · [Bilingual subtitles](docs/showcase/bilingual.srt)

```shell
python -B scripts/studio.py new work/lightning --sample bilingual
python -B scripts/studio.py render work/lightning --height 720
```

Mark each key sentence as one of 「铺垫、提问、讲解、转折、落点」. For example, `{"text":"反而少了两百块。","delivery":"转折","emphasis":"少了"}`. In charts that support emphasis sync, the change can appear along with “少了”. When word timestamps are unavailable, the program marks the estimated position. To check for skipped or extra words, provide a transcript or configure optional local speech recognition.

- **Keep a consistent narrator**　The 20% discount example uses the included synthetic male reference. In the price-cut dialogue, the narrator and manager each have their own synthetic female voice. A custom `voice_style` disables the default reference. To keep the voice consistent, explicitly specify the same authorized `voice_ref`.
- **Write and read separately**　A subtitle can read “营收涨了 20%”, while `read` specifies “营收涨了百分之二十”. Put emphasis and emotion in separate fields, and pay particular attention to amounts, discounts, and characters with multiple pronunciations.
- **Listen before exporting**　Listen to the opening, the key calculations, and the ending. Voice and emotion may vary from sentence to sentence. After fixing skipped words or pauses, regenerate the audio track, subtitles, and video so the three stay in sync.

[Narration examples and delivery checks](docs/narration.md) · [Storyboard and parameters](references/format.md) · [Fact checking](references/story.md)

## Deliverables

The table describes the local render directory. The `auto` and `deliver` commands also save `project.lightpath` and `project.zip`. The `render` command produces the video and covers without a portable archive. After a final export, a new review or preview uses `render/inspection/` to preserve that edition.

| `work/episode/render/` | Purpose |
| --- | --- |
| `episode.mp4` | Finished video with on-screen subtitles, narration, and chapters, H.264 / AAC |
| `captions.srt` | Subtitles for separate upload or editing |
| `voice.wav` | Check narration pacing and pauses |
| `shots/` and `review.json` | Check composition, the closing frame, subtitle reading speed and chapter width |
| `timing.json` | View subtitle frame ranges, emphasis trigger frames, and how positions were determined |
| `listen_again` in `review.json` | Locate segments that need another listen by shot, sentence, and time |

[Skill documentation](SKILL.md) · [Installation, dependencies, and asset licensing](references/production.md)
