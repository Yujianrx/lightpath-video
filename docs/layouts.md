# 36 种动态图解

先选画面需要表达的关系。比较两个时段可用 `slope`，要解释期初、新增和流失怎样得到期末人数，用 `balance` 更直观。

```powershell
$studio = 'scripts/studio.py'
python $studio templates
python $studio new work/flow-demo --layout balance
python $studio review work/flow-demo --rough
python $studio review work/flow-demo --rough --aspect 9:16
```

编辑工程的 `episode.json`，也可以把一个模板镜头放入已有工程的 `scenes` 数组。横竖版共用数字与台词，竖版自动重排。示例数字仅作演示。

```json
{
  "view": "layout",
  "layout": "balance",
  "chapter": "会员变化",
  "headline": "来了 35 人，为什么只多了 10 人？",
  "labels": ["期初", "新增", "流失"],
  "numbers": [80, 35, 25],
  "unit": "人",
  "lines": [
    {"text": "月初有八十位会员。", "sync": "八十"},
    {"text": "这个月又来了三十五位。", "sync": "三十五"},
    {"text": "但有二十五位离开，期末还剩九十位。", "sync": "二十五"}
  ]
}
```

绘图数据取自 `numbers`，普通文本不会自动随数值变化。经常换数据的镜头请用工程的数据绑定。保留对应模板的标签、数字项数和顺序。金额等最多显示两位小数。

| 关系 | 可选布局与数字顺序 |
| --- | --- |
| 比较 | `race` 双行竞速、`slope` 前后升降、`bridge` 现有与目标、`columns` 三组柱形、`mirror` 双向对照、`orbit` 双环百分比 |
| 构成 | `donut` 三段环形、`blocks` 三块面积、`split` 三项分摊、`stack` 三层堆叠、`bubbles` 三组规模、`waffle` 两类百格占比 |
| 变化 | `curve` 五点走势、`area` 四点面积、`steps` 三段阶梯、`calendar` 七日、`pulse` 三个高峰、`balance` 期初及增减 |
| 过程 | `stations` 三站、`sieve` 三级转化、`branch` 三路分流、`queue` 每分钟到达量及处理量与总分钟数、`delay` 三段时长、`cycle` 三节点反馈 |
| 决策 | `meter` 已完成与目标、`threshold` 当前及阈值与预计值、`cross` 甲前后与乙前后、`scale` 两端权衡、`matrix` 三组横纵坐标、`cohort` 三组百分比 |
| 叙事 | `number` 单个大数、`receipt` 三项合计、`timer` 倒计时、`question` 提问与揭晓、`formula` 两数相减、`route` 四站路线 |

百分比用 0 到 100，`matrix` 用 `x`、`y` 命名坐标轴，`formula` 用 `result` 命名结果。`queue` 的 labels 和 numbers 各有三项。例如 `["每分钟接单","每分钟出餐","经过"]` 配 `[4,2,3]`，表示经过 3 分钟新增 6 单等待。此模板假设初始无人排队、流速恒定。涉及已有队伍如何缩短时需另行建模。`timer` 按镜头时长演示倒计时，最后留一小段零值，不能直接作实时时钟。

多数分项入场镜头在旁白句数和数据项数相同时跟随各句的 `sync`，连续变化镜头按时长推进。模板只提供画面起点，换成长标签、调整镜头缩放或增加自定义图层后，请在两种画幅里复核开头、中段与结尾。
