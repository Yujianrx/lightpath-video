# 让画面跟上重音

在咖啡短片的第二镜，观众先看到营业额增长，听到“少了”时才看到边际贡献下降。图表从触发帧开始变化，完成动画仍需要时间。

```json
{
  "text": "可一天的边际贡献，反而少了两百块。",
  "delivery": "转折",
  "emphasis": "少了",
  "sync": "少了"
}
```

`emphasis` 指导主播表达，`sync` 控制图解。未写 `sync` 时可直接使用 `emphasis`。用 `read` 改写数字后，两个字段里的词都要写成实际读法。重复词优先找第一次出现，想指定后一次可直接填秒数。

| 触发依据 | `hit_source` | 何时使用 |
| --- | --- | --- |
| 人工标记 | `manual` | `"sync":1.36` 表示从本句开始算 1.36 秒，按 30 fps 取整 |
| 转写匹配 | `transcript` | 使用匹配到的词起点，同一词内的字共享时间 |
| 分段起点 | `part` | 重音位于已合成片段开头，包含前段实际时长和停顿 |
| 按读稿估时 | `estimated` | 无匹配词时间戳时，按对应段内字数比例估算 |

`timing.json` 中的 `hit` 是从成片第 0 帧起算的绝对帧。内置柱状图、漏斗、流程图和咖啡短片的关键数字已接入。定制图解可用 `st.hit(句序号, duration=.42, fallback=.3)` 获取 0 到 1 的动画进度，句序号从 0 开始。没有锚点时按相对句首的 `fallback` 秒数触发，原 `st.at` 的行为保持不变。

## 检查漏读、多读与杂音

正式生成音轨时，系统会检查可疑的句尾短音、异常长停顿、削波和疑似宽带杂音。纯估时没有合成音可检查。信号分析不能判断说了哪些字，文本比对需选择以下一种方式。

**导入已有转写**　将每句的词时间戳按字幕顺序写入 JSON。外层数组一项对应一句，时间相对该句剪去首尾静音后的音频，单位为秒。在同一句内按起点排序。以下为两句格式示意，内容需替换为实际转写。

```json
[
  [{"word":"原价","start":0.08},{"word":"二十","start":0.52}],
  [{"word":"现在","start":0.09},{"word":"十六","start":0.58}]
]
```

```powershell
python scripts/studio.py review work/episode --transcript work/episode/words.json
```

**本地识别**　按 [faster-whisper](https://github.com/SYSTRAN/faster-whisper) 说明准备可导入该库的 Python 环境，以及完整的多语言 CTranslate2 模型目录。下面的路径为示例。此可选接口尚未做真实模型推理验证。

```powershell
$env:LIGHTPATH_ASR_PYTHON = 'D:\speech-check\.venv\Scripts\python.exe'
$env:LIGHTPATH_ASR_MODEL = 'D:\models\faster-whisper-small'
python scripts/studio.py review work/counter --art --asr
python scripts/studio.py render work/counter --art --transcript work/counter/render/words.json
```

识别按句处理，使用混入提示音之前的音频。单镜头试听只接受该镜头的转写。换主播、改读稿、改语速或重录后要重新转写。导出时再次指定 `--asr` 或 `--transcript`，否则会按当前设置重新估时。

打开输出目录中的 `review.json`。先看 `transcript_check` 是否启用了比对，再看 `listen_again` 的镜头、句序号和起点，最后核对 `anchors` 的位置。识别结果中的简繁体、数字写法、口头语会带来误报。时间戳来自转写模型时也可能偏移。请逐条试听后决定是否重录，程序不会自动删除任何疑似多读的音节。
