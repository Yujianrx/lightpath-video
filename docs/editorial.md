# 选题、证据与离线实验

使用光迹原有 Python 环境。以下命令在技能目录执行。示例中的工作目录可换成独立项目路径。

```shell
python -B -X utf8 scripts/story.py "第二杯半价，多卖就多赚吗？" --domain restaurant --goal short
python -B -X utf8 scripts/story.py --rules hook
python -B -X utf8 scripts/studio.py new work/cups --sample halfprice
python -B -X utf8 scripts/studio.py guide work/cups
python -B -X utf8 scripts/studio.py web work/cups
python -B -X utf8 scripts/studio.py auto work/cups --web --height 720 --output exports
python -B -X utf8 scripts/studio.py auto work/garden --sample perimeter --web --height 720 --output exports
```

`guide` 仅读取当前剧本，不改台词、不运行自绘脚本、不启动配音，也不替代 auto 的绘图检查。它按定稿预览，实际新建工程仍按 focus.approved、guards、用户锁定和原有选录约束选择开场。已有工作区重制时不要再传 --sample。新工程的 story.json 会随内置样例复制。导出的 .lightpath 包只保留公开的实验数据和必要源工程，私人策划稿留在原工程。

## 选择方法

领域可选 auto、restaurant、math、science、history、business、general。识别采用关键词提示，人工指定优先。目标可选 auto、explain、short、teach、series、discuss、adapt、service。前四类创作不自动启用转化建议。用 `--rules all` 查看 50 项，或指定具体组名。预设为创作方法，不预测流量。

| 组 | 何时选用 |
| --- | --- |
| hook / emotion | 动作、对白、反差、预测与边界。开头用能兑现的问题，细节比口号更重要 |
| utility / angle | 拆出一个可复验步骤，检验反直觉结论的成立条件 |
| identity / rhythm | 系列人物、语气、道具、视觉留白和读图节奏 |
| conversation / remix | 用真实疑问找后续选题，借构思时重做案例和证据 |
| distribution / conversion | 另行要求改编或服务时才使用，先写本地草稿 |

## 给每个结论留下依据

在新的 story.json 中添加以下片段。完整工程见 [餐饮样例](../assets/halfprice/story.json) 和 [数学样例](../assets/perimeter/story.json)。

```json
{
  "editorial": {
    "domain": "restaurant",
    "goal": "short",
    "opening_target": 5,
    "anchor": "两杯饮料与一张小票",
    "rights": "原创演示，使用假设数据",
    "evidence": [
      {"line": "plus", "kind": "计算", "claim": "原本只买一杯，店里就多留 {{gain}} 元。", "basis": "相对单杯原单，多收半杯价，扣一杯变动成本。", "expect": "gain==price/2-cost"}
    ],
    "transfer": {"question": "一杯原价20元，变动成本改成8元呢？", "answer": "每次真实加购只多留2元。"}
  }
}
```

- `groups` 可显式指定要查看的方法组，空数组关闭建议。老工程省略 editorial 即沿用原审片流程。开场数是创意目标，不足会提醒，不自动生成候选或改写定稿。
- `kind` 支持假设、资料、计算、示意、实测。资料应写可查来源及定位，实测写样本、日期和条件。计算项的 expect 必须是原数字模型可验证的布尔表达式。claim 保留原句或变量模板。引用丢失、句子变化、验算失败会停止制作，避免改稿后证据错位。
- 结构检查无法鉴别资料真伪、语音读错或授权是否有效。公开来源请另写进片内或作品说明。只将可以交付的字段放入 episode.json。记录真实反馈的方法见 [creatorlog](creatorlog.md)。
- 成片的 checks/editorial.json 提供证据台词的起止秒数、首句结束时间、理解题和十个审片视角。台词出现不代表图形或观众理解已经到位，结合实片、checks/retention.json、hook-sync.json 和盲测确认。

## 用同一套数据讲解和动手试

`auto --web` 将刚通过检查的 MP4、章节和逐句跳转写进单文件网页。无 lab 时仅提供影片和文字导航。有 lab 时，改变数值会暂停原版，恢复播放会同步还原。网页不加载远程脚本。播放器使用内嵌视频，体积约为原片的 4/3 加上网页。长片或低内存设备优先保留独立 MP4 和轻量实验页。

`studio.py web` 单独生成可离线使用的互动实验，自动避开同名文件。实验从 episode.json 的 lab 读取。input 指向原有 data 数字字段，steps 是包含原值、不重复、递增的 2 至 121 个数。每档通过 casebook.variant 和 resolve 计算，同步执行原规则。若某档违反结论或规则，先修正模型。metrics 声明 1 至 3 项允许公开的数字和单位。caption 可引用推导值或条件文本。第一项决定柱高，横轴按档位等间距。所有参数名、标题和结论都当纯文字显示，不执行公式源码。

`plot: rectangle` 把输入作一条边，前两项必须是另一边与面积。原生 rope 镜头通过整数 semiperimeter、start_side 和 end_side 绘制等周矩形，支持横竖屏。首句的 stretch 动作词控制拉伸起点。数学样例固定周长 20 米，若一边为 x，则面积为 x(10−x) = 25−(x−5)²，所以等边时最大。网页演示九个整数示例，代数式给出一般理由。

网页与影片共享数值，播放使用经过审核的 MP4，参数实验单独重绘。通过浏览器即时重排任意已录视频的画面、台词和声音仍需重新制片。
