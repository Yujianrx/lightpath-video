# 光迹科普

将中文选题或文案制作成带旁白、字幕和章节的白板科普动画。默认输出 1920×1080、30 帧，分镜可在 `episode.json` 中编辑。

将仓库放到 `$HOME\.codex\skills\lightpath-video`。准备 Python 3.12、FFmpeg 和 ffprobe，在仓库根目录运行以下命令。首次安装会下载配音工具和模型。

```powershell
python scripts/prepare.py
python scripts/studio.py doctor
python scripts/studio.py new work/episode
python scripts/studio.py check work/episode
python scripts/studio.py render work/episode
```

成片位于 `work/episode/render/episode.mp4`。

[技能说明](SKILL.md) · [分镜格式](references/format.md) · [安装、素材来源与授权](references/production.md)
