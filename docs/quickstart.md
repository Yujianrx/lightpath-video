English · [简体中文](quickstart.zh-CN.md) · [Lightpath Video](../README.md)

# Make your first film with a writing assistant

Claude, Gemini, DeepSeek, ChatGPT, Codex and other assistants can plan the script. Lightpath reads a UTF-8 file called `episode.json`. The available file and terminal tools depend on the client and the access you grant it. Lightpath does not sign in to those services or call their APIs.

[Download and extract Lightpath](https://github.com/Yujianrx/lightpath-video/archive/refs/heads/main.zip). For a local demo, open [START.html](../START.html) in your browser. To make a film, choose one of the following paths.

## If the assistant can work in a local folder

Open the project folder in your assistant and try this prompt.

> Read SKILL.md and references/format.md first. Show beginners how the area of a rectangle changes while its perimeter stays at 20 metres. Copy assets/perimeter to a new project. Keep the original intact. Check the environment and storyboard, then render a silent 12-second preview. If narration is available, export the film with the existing Mandarin voice and an offline page where I can change the side length. Verify the results for 2 × 8 and 5 × 5. Tell me where to find the files.

Clients with a skills directory can load `SKILL.md` using their own conventions. For Codex, you can put the extracted folder at `~/.codex/skills/lightpath-video/` and invoke `$lightpath-video` in a new conversation. The [Windows editor](windows.md) also has an optional shortcut back to the original Codex conversation.

## If you have a chat window

Send this prompt and the JSON below together. Replace the topic when you are ready. Attach the [storyboard format](../references/format.md) and your own sources for more complex projects.

> Write a Lightpath storyboard for a beginner. Adapt the example below to explain which layout of twelve one-metre square tiles needs less fencing, two rows of six or three rows of four. Ask for a prediction, compare the two measurements in the same unit, then give viewers a way to check. Verify the arithmetic. Keep chapter, view, headline and lines. Keep each caption under 50 characters. Return one complete JSON object without code fences, explanations, external links or scripts.

```json
{
  "title": "Nine tiles, two fences",
  "voice_style": "A warm, clear female science narrator speaking natural American English",
  "follow": false,
  "scenes": [
    {
      "chapter": "Predict", "view": "focus", "headline": "Nine tiles, two layouts",
      "detail": "Each tile is one metre square.",
      "lines": ["Which needs less fencing, a row or a square?"]
    },
    {
      "chapter": "Measure", "view": "bars", "headline": "Measure the outside",
      "rows": [["One row", 20], ["Square", 12]], "unit": "m",
      "lines": ["One row of nine needs twenty metres.", "Three rows of three need just twelve."]
    },
    {
      "chapter": "Try", "view": "flow", "headline": "Try another shape",
      "nodes": ["Lay tiles", "Trace edge", "Count sides"],
      "lines": ["Skip the edges where two tiles touch."]
    }
  ]
}
```

For the twelve-tile challenge, 2 × 6 needs 16 metres and 3 × 4 needs 14. If the assistant misses a side, point it out and ask for the corrected JSON.

- **Local editor.** Install Python 3.12. On Windows, open `启动光迹.cmd`. On macOS or Linux, run `sh start.command` in the extracted folder. Follow the setup prompts. Select 5 to create a new copy of the starter project. In the Chinese interface, open “源码” (Source), paste the JSON, then select “应用分镜” (Apply) and “保存分镜” (Save). Preview the scenes before choosing “制作与导出” (Produce and export) and “完整交付” (Full delivery). [Launcher guide](start.md)
- **Command line.** Create a folder called `work/tiles` and save the reply as `work/tiles/episode.json` in UTF-8. Substitute `work/tiles` for `work/garden` in the commands below and skip `new`. Send any validation errors back to the assistant along with the storyboard.

## Preview and export locally

Run the commands from the repository root. Use Python 3.12 with venv. Put FFmpeg and ffprobe on PATH with libx264 and AAC encoding available. The initial install needs internet access. If you already have a working environment, start with `doctor`. To choose a separate runtime directory, set `LIGHTPATH_HOME` consistently during installation and use.

```shell
python scripts/prepare.py --no-speech
python scripts/studio.py doctor
python scripts/studio.py new work/garden --sample perimeter
python scripts/studio.py check work/garden
python scripts/studio.py preview work/garden --rough --seconds 12
```

Open `work/garden/rough/preview.mp4`. This silent preview estimates the timing. The recorded speech sets the final pace. Skip `new` when reopening a project.

On Windows x64, run `python scripts/prepare.py --model-only` to install VoxCPM2 locally. The weights are about 2.96 GB. You can also provide an authorised `audio` recording for each line and skip synthesis. A `voice_ref` file alone still requires synthesis. The [bilingual sample](../assets/bilingual/episode.json) shows how to set a speaker’s `voice_style` and separate the caption in `text` from the spoken words in `read`. For English narration, supply the English spoken script and an English voice description.

```shell
python scripts/studio.py auto work/garden --web --editable --output work/exports
```

Each delivery gets its own directory in `work/exports`. It includes an MP4, SRT subtitles, covers and a description. Use `--editable` to include a portable project and `--web` for offline playback. A project needs a `lab` definition for the page to include an adjustable experiment. Keep the source folder for future revisions.

## Next projects

- Use `--sample cafe` for the [cat manager](cafe.md) or `--sample halfprice` for an [animated diagram](ember.md) of the same offer. Try `--sample bilingual` for [two languages](voices.md).
- [Planning and evidence](editorial.md) · [Opening cuts](retention.md) · [Data-driven revisions](data.md) · [Dialogue](dialogue.md) · [Voice checks](narration.md)
- [Dependencies and assets](../references/production.md) · [Local editor](desk.md) · [Windows editor](windows.md) · [Project handoff](projects.md) · [Publishing](publish.md)

The local renderer does not send your storyboard or recordings to a chat service. Remove private customer, business and voice data before sharing material with an external model.
