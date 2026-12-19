# 改一个数字，重看整笔账

会员片里，上批 200 位新会员有 40 人回来，复购率是 20%。这批 260 人里如果回来 50 人，人数增加了，复购率却只有约 19.2%。把试算人数改到 53 人，就超过了上批。52 人恰好追平。

## 先试改，再保存

在解压目录运行。已有工程时跳过第一行。macOS 和 Linux 可将 `python` 换成 `python3`。

```shell
python scripts/studio.py new work/members --sample members
python scripts/studio.py revise work/members --set return_now=50 --set trial=53
```

`return_now` 是这批实际用于比较的复购人数，`trial` 是随后单独演示的假设。命令会在 `work/members/changes/<版本号>/` 写出候选分镜和 `changes.json`，原稿保持不变。先看报告中的三项。

| 字段 | 该看什么 |
|---|---|
| `invalidated` | “两批回来的都是 40 人”和“试算 50 人还没有追平”已经失效。 |
| `changes` | 输入、计算结果、分镜、字幕、读稿和封面文案中的实际变化。路径中的镜号和句号从 1 开始。 |
| `review` | 仍需人工核对的标题、录音、手动落点或自绘画面。 |

用同一组参数试演，确认后保存。

```shell
python scripts/studio.py pilot work/members --set return_now=50 --set trial=53
python scripts/studio.py revise work/members --set return_now=50 --set trial=53 --save
python scripts/studio.py review work/members --rough
```

`--save` 只用于 `revise`。通过检查且内容发生变化时，旧稿备份到工程的 `.history/`，新稿写回 `episode.json`。恢复旧稿前先另存当前文件，再复制相应备份并改名为 `episode.json`。已导出的视频、录音和封面都需要另行复核或重新制作。

## 把自己的数字接进分镜

[完整会员样例](../assets/members/episode.json)和[新品样例](../assets/launch/episode.json)都能直接新建工程。下面的片段展示各字段如何配合。将其作为现有分镜的顶层字段使用。

```json
{
  "data": {"before": 200, "now": 260, "return_before": 40, "return_now": 50},
  "derive": {
    "rate": "return_now / now if now > 0 else 0",
    "spoken_rate": "round(rate * 100, 1)",
    "gap": "return_now * before - return_before * now",
    "target": "ceil(return_before * now / before) if before > 0 else 0"
  },
  "rules": [
    {"when": "before > 0 and now > 0", "message": "两批都要有新会员。"},
    {"when": "0 <= return_before <= before and 0 <= return_now <= now", "message": "复购人数超出范围。"}
  ],
  "conclusions": [
    {"when": "gap < 0", "text": "这批复购率低于上批。"}
  ]
}
```

- `data` 放原始数值。`--set` 每次指定一个已存在的数字输入，多个输入重复写 `--set`。同一个输入只能写一次。人数用整数，不加单位或千分位。
- `derive` 按书写顺序计算，可引用前面的结果。改数据时让它重新推算 `target`，无需手填门槛。先算完派生值，再检查 `rules`，所以分母可能为零时先在算式里处理。
- `rules` 是必须满足的条件，失败就停止。算式或数据检查未通过时，终端会显示原因，可能尚未生成报告。
- `conclusions` 记录可变化的判断。条件由真变假时，报告会标出原句，仍允许保存通过检查的新分镜。想让旁白随数字改口，需同时写条件文案。
- 已确认的固定说法若失效就必须重写，可用 `claims`。例如 `[{"when":"gap < 0","message":"请重写复购率下降这句旁白。"}]` 会在条件不成立时阻止保存。文案已经能自动改口时通常无需这一项。

## 画面、字幕和读稿

下面两句可以放进 `lines`。第一句按不同格式读写同一个数，第二句根据比较结果选词。

```json
[
  {"text": "这批复购率约为 {{rate:.1%}}。", "read": "这批复购率约为百分之{{spoken_rate:cn}}。"},
  {"text": {"$if": "gap < 0", "then": "还没追平上批。", "else": {"$if": "gap == 0", "then": "刚好追平。", "else": "已经超过上批。"}}}
]
```

| 写法 | 结果 |
|---|---|
| `"{{now}}"` | 单独占据整个值时保留数字类型，可用于图表行 `["这批","{{now}}"]`。 |
| `"{{now:cn}}人"` | 二百六十人。 |
| `"{{rate:.1%}}"` | 19.2%。原数是小数比例，格式化时已乘 100。 |
| `"{{spoken_rate:.1f}}%"` | 19.2%。原数已是百分数。 |
| `"values": "{{data}}"` | 让镜头读取整份输入和派生结果，适用于会员与新品图解。 |

计算表达式支持 `+ - * / // % **`、比较、`and or not`、`值 if 条件 else 值` 以及 `min max abs round ceil floor`。表达式最多 512 字符、120 个语法节点，数值绝对值不超过 10¹⁵，幂指数绝对值不超过 12，`round` 位数绝对值不超过 10。中文读法支持绝对值小于万亿的数，最多保留十位小数。常用百分比建议先取一位小数再读。

模板只引用变量名。把计算放进 `derive`，把未舍入的原值用于判断，最后再设置显示精度。手写的数字、现成录音和外部插画不会自动跟着改。
