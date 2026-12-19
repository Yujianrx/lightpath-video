# 成片复看

先打开检查目录里的 `contact-sheet.jpg`，按图下方时间回到成片。标有「复看」「黑场」或「定帧」的画面，建议连同前后各一秒看一遍。再看 `screencheck.json` 中的记录。

| 记录 | 怎么处理 |
| --- | --- |
| `errors` | 文件缺失、解码失败、缺少音轨，或有旁白却全片无声。解决后再交付。 |
| `warnings` | 核对时间点。刻意的停顿、黑场、定帧、音效都可能触发提示。 |
| `human` | 静音看开场、核对数字和结论，复听转折处，确认字幕没有挡住重点。 |

同类提示在摘要中最多展示两处。`findings` 保留全部位置，`start` 和 `end` 以成片起点为零，单位为秒。修改后应检查新导出的成片。

## 能查到什么

检查直接读取最终 MP4 的画面和声音，配套 SRT 与最终时间轴逐句对照。不会改片、裁音、合成旁白或发送文件。

- 每秒抽看四帧。连续三次接近全黑、连续约六秒几乎不动会提示。短闪帧、细小遮挡和动作是否易懂仍需观看原片。
- 核对音画起止时间、章节切点、切镜附近声音突跳、持续触顶和台词内较长的近静音。混音中有音乐时，旁白缺失可能听不出来。单句中的多音字、漏字和杂音仍需复听。
- 核对字幕缺失、重叠、越界、字句及时间偏差。约每秒超过九个汉字时提醒留意读速，半角字母和数字按半字估算。字幕文件一致也不能证明烧录位置正确。

## 已有成片再查一次

在技能目录、使用可制作影片的 Python 环境运行下面的示例。将工程路径换成本次项目，横竖版分开指定各自对应的目录。

```python
import json, sys
from pathlib import Path

sys.path.insert(0, "scripts")
import screencheck

project = Path("work/members")
render = project / "render"
spec = json.loads((project / "episode.json").read_text(encoding="utf-8-sig"))
track = json.loads((render / "timing.json").read_text(encoding="utf-8-sig"))
report = screencheck.inspect(render, spec, track, project / "checks")
print(report["errors"], report["warnings"], report["sheet"])
```

`render` 应含同次导出的 `episode.mp4`、`captions.srt` 和 `timing.json`。每次复查更新指定检查目录的同名记录与拼图。如果文件无法解码，`sheet` 为空。
