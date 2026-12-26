[English](quickstart.md) · [返回光迹科普](../README.zh-CN.md)

# 用常用的大模型做第一条片

Claude、Gemini、DeepSeek、ChatGPT、Codex 或其他助手都可以参与选题和写稿。光迹接收的是 UTF-8 编码的 `episode.json`。能否直接生成文件、运行命令，取决于你使用的客户端和授予的权限。光迹不会替你登录这些服务或调用它们的 API。

[下载并解压光迹](https://github.com/Yujianrx/lightpath-video/archive/refs/heads/main.zip)。只看效果，可以直接打开 [START.html](../START.html)。第一次制片，按你的使用方式选下面一条路。

## 助手能操作本机项目

在助手里打开解压后的项目目录，复制这段要求。

> 先读根目录的 SKILL.md 和 references/format.md。给初学者做一条几何动画，用 20 米绳子演示周长不变时面积为什么会变。从 assets/perimeter 复制一份新工程，保持样例不变。先检查本机环境和分镜，做 12 秒无声预演。配音可用时导出普通话成片和可离线改边长的网页。核对 2 × 8 和 5 × 5 两个结果，告诉我文件在哪里。

支持技能目录的客户端可按各自方式加载 `SKILL.md`。使用 Codex 时，也可以把目录命名为 `lightpath-video` 放入 `~/.codex/skills/`，在新对话中调用 `$lightpath-video`。Windows 导演台的[找回成片和返回原对话](windows.md)是可选的 Codex 功能。

## 只有聊天窗口

把下面的要求和 JSON 一起发给模型，替换主题。可以再附上[分镜格式](../references/format.md)和自己的资料。

> 为第一次接触这个主题的人做光迹科普分镜。沿用下方 JSON 结构，改讲“同样 12 块边长 1 米的方砖，铺成 2 行 6 列和 3 行 4 列，哪种更省围栏”。先让观众猜，再用同一单位的两组数据比较，最后给一个可以动手复验的步骤。核对计算。保留 chapter、view、headline、lines，字幕每句只讲一件事。只返回完整的 JSON 对象，不要解释、代码围栏、外部链接或脚本。

```json
{
  "title": "同样九块砖，围一圈多长？",
  "follow": false,
  "scenes": [
    {
      "chapter": "猜一猜", "view": "focus", "headline": "九块砖，两种铺法",
      "detail": "每块边长一米",
      "lines": ["铺成一长条，还是铺成正方形，哪种更省围栏？"]
    },
    {
      "chapter": "量一量", "view": "bars", "headline": "只量外面一圈",
      "rows": [["一行九列", 20], ["三行三列", 12]], "unit": "米",
      "lines": ["一行九列，围一圈是二十米。", "三行三列，围一圈只要十二米。"]
    },
    {
      "chapter": "试一试", "view": "flow", "headline": "换个排法再试一次",
      "nodes": ["摆好方砖", "描出外圈", "数外边"],
      "lines": ["两块砖挨在一起的边，不用围。"]
    }
  ]
}
```

本题可先自己验算。12 块砖排成 2 × 6 时周长 16 米，排成 3 × 4 时周长 14 米。若模型漏算了两条边，把错误指出来，让它重新给出完整 JSON。

- **用编辑器。** 安装 Python 3.12，Windows 双击 `启动光迹.cmd`，macOS 或 Linux 在解压目录运行 `sh start.command`。按提示准备绘图环境，选 5 新建示例副本。在「源码」里粘贴模型返回的 JSON，点「应用分镜」和「保存分镜」。可先试演，再到「制作与导出」选「完整交付」。[启动说明](start.md)
- **用命令行。** 新建 `work/tiles` 文件夹，另存为 `work/tiles/episode.json`。保留 UTF-8 编码。把下面命令里的 `work/garden` 换成 `work/tiles`，跳过 `new`。有错误时把检查结果和分镜一起交给模型改正。

## 本地预演与导出

以下命令从项目根目录运行。建议 Python 3.12，需有 venv。请将 FFmpeg 和 ffprobe 加入 PATH，编码需要 libx264 和 AAC。首次安装绘图依赖时需要联网。已有环境可以从 `doctor` 开始。若要更改运行环境位置，在安装和后续使用时指定同一个 `LIGHTPATH_HOME`。

```shell
python scripts/prepare.py --no-speech
python scripts/studio.py doctor
python scripts/studio.py new work/garden --sample perimeter
python scripts/studio.py check work/garden
python scripts/studio.py preview work/garden --rough --seconds 12
```

打开 `work/garden/rough/preview.mp4`。粗剪按文本估时，正式节奏跟随录音。再次预览已有工程时跳过 `new`。

Windows x64 可运行 `python scripts/prepare.py --model-only` 安装本地 VoxCPM2，首次下载约 2.96 GB 权重。也可以为每句指定已获授权的 `audio` 录音，跳过合成。`voice_ref` 只提供音色参考。已有 [双语工程](../assets/bilingual/episode.json)示范了不同角色的 `voice_style`、屏幕字幕 `text` 和口播 `read`。英语旁白请写英文口播和匹配的声线描述。

```shell
python scripts/studio.py auto work/garden --web --editable --output work/exports
```

`work/exports` 下会生成独立交付目录。MP4、SRT、封面和作品说明可单独使用。`--editable` 附带可移交工程，`--web` 附带可离线播放的网页。只有定义了 `lab` 的工程才带可调参数。请保留源工程以便改稿。

## 继续创作

- [餐饮角色](cafe.md)用 `--sample cafe`，[流光图解](ember.md)用 `--sample halfprice`，两条片讲同一道题。[中英文轮读](voices.md)用 `--sample bilingual`。
- [选题与证据](editorial.md) · [开场试剪](retention.md) · [数据联动](data.md) · [角色对话](dialogue.md) · [录音检查](narration.md)
- [安装与素材来源](../references/production.md) · [本机编辑](desk.md) · [Windows 导演台](windows.md) · [工程交接](projects.md) · [对外发布](publish.md)

只在本地渲染时，分镜和配音无需发送到聊天服务。把资料交给外部模型前，先去掉不应共享的门店、顾客和录音信息。
