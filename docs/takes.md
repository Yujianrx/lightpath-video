# 逐句补录与角色配音

只改一句时，先保留原配，听完几个版本再选。下面以第 1 镜第 2 句为例。录音放在工程内，原始 `episode.json`、已导入的录音和其他句子的缓存保持不变。

```powershell
$studio = 'scripts/studio.py'
python $studio takes work/episode
python $studio takes work/episode --line 1.2 --capture
python $studio takes work/episode --line 1.2 --generate 2
python $studio takes work/episode --line 1.2 --audition
python $studio takes work/episode --line 1.2 --select 2
python $studio takes work/episode --line 1.2 --lock
python $studio review work/episode --scene 1
```

打开命令打印的 `audition/takes/*.wav`。同稿的版本按编号串联，间隔半秒，同名 JSON 记录每版起点。可用 `--import-wav work/clean.wav` 导入已授权的 WAV。导入时按原配音流程整理首尾静音和音量，建议试听后再选。检查结果提示疑似削波、底噪或孤立短音。它不能判断短音是否属于正常发音，也不会自动切掉句尾。

假如第 2 版末尾有 0.12 秒杂声，下列操作会保留原音并另存一版。根据实际返回编号选用，锁定期间也可以试录，改选前先解锁。

```powershell
python $studio takes work/episode --line 1.2 --trim-tail 0.12 --from-take 2
python $studio takes work/episode --line 1.2 --audition
python $studio takes work/episode --line 1.2 --unlock
python $studio takes work/episode --line 1.2 --select 4
python $studio review work/episode
```

- `--restore` 恢复该句在分镜里的原配设置。已锁定时先 `--unlock`。恢复后仍可重新选用旧版。
- `--capture` 保存分镜原设的 `audio` 或合成结果。`--generate N` 忽略该句的录音覆盖，用原始 `read`、`parts` 和语气重录 1 至 20 遍，逐遍换 seed。可附 `--seed 3100` 指定首遍，仍复用同配置缓存。音色稳定性需要试听，有授权参考音时可固定 `voice_ref`。
- `--select` 即生效。换语气、换引擎不自动替换已选声音。修改字幕、读法、朗读分段或角色名，旧稿会被拦截，解锁后选用新版或恢复原配。修改同名角色配置不会撤销已选声音。
- `sync` 和句末停顿保留。每次 review、preview、render 重新计算字幕、章节与动效落点。人工秒数不会自动猜新位置，请重新核听，重新生成转写或提供新版词时间戳。剪尾应避开最后一个音节和落点。自绘工程沿用原有 `--art` 选项。

## 角色

只用本机 VoxCPM2 的例子见[双女声对话](dialogue.md)。下例演示不同角色使用不同引擎，第二个角色需另配 Qwen3-TTS。

可在工程顶层配置 `speakers`。未指定 `speaker` 的句子继续使用默认主播。角色继承工程的引擎、步数和速度，参考音、音色、随机种子和引擎专有参数独立设置。引擎配置见[语音预设](voices.md)。

```json
{
  "speakers": {
    "小满": {"voice_style": "自然温暖的普通话女声", "voice_seed": 3100},
    "店长": {"voice_engine": "qwen3", "voice_options": {"speaker": "Uncle_Fu"}}
  }
}
```

在镜头的 `lines` 中使用角色和全片唯一的句子 `id`。

```json
[
  {"id": "lunch", "speaker": "小满", "text": "今天换一道菜吧。"},
  {"id": "return", "speaker": "店长", "text": "她又回来了。", "sync": "回来"}
]
```

之后可以用 `--line lunch` 试录。稳定 id 跟随句子移动。无 id 的旧工程按镜号和句号定位，重排后请检查选用状态，尤其是同一句台词出现多次时。试录索引在 `takes/index.json`，候选音频在同目录。多人交接前先核对声音授权和需保留的版本。
