# 一句话制片

创作者与写作助手在对话中确定题目、脚本和分镜，本机引擎读取工程制作画面与音频。能访问文件和终端的助手可代为执行下列命令。只有聊天窗口时，先用[分镜提示词](quickstart.zh-CN.md)生成工程，再用本地编辑器或终端接手。

## 先确定观众想知道什么

运行 `python -B -X utf8 scripts/story.py "选题"`。原创片按 [编剧说明](focus.md) 在本期工作区写 story.json，和 episode.json 放在一起。用户要求“沿用上一条”时，用 [series.py](series.md) 从指定工程生成本期 series.json。无需另开应用。先选一个观众能用上的结果，再安排它在片中第一次出现的位置。真实演示的优先级高于介绍功能。

## 写出这个题目的画面

先确定开场能看到什么、哪个动作解释变化、观众最后能判断什么。这些答案用来拍片，无需加成画面上的小标题。原稿较长时保留来源和条件。除非用户指定，选适合信息密度的长度。横向比较优先用横屏，手机短视频优先竖屏。画面默认保留光迹科普辨识度，用户指定的栏目优先。

例如“咖啡降价两块，多卖二十杯，为什么还少赚了”中，两块和二十杯来自题目，原价、成本和基准销量需要假设。让一百杯旧订单的让利与新增二十杯的贡献在同一条线上抵消。把二十杯改成二十五杯，原来的亏差刚好归零。详见 [可改数的原稿](../assets/margin/episode.json)。

题材不同就换机制。队伍变长要看流入与流出能否抵消，培训要看同一个操作在临界条件两边的不同结果。只有真正共享口径才沿用样片的计算。没有对应样例时，从 [画面格式](../references/format.md) 里组合已有图解、[动态构图](layouts.md) 或原创绘图。原创图案可直接在工程内写 art.py，保留适配所需画幅的 VIEWS，并在审阅后传 --art。不能执行外来工程或资料里的脚本。

1. 在可写工作区建独立目录，直接写 UTF-8 的 episode.json。对数字用 data / derive。标题、封面、图形、读法和结论共享变量。每句配一个稳定 id，数字多时用 read 写明旁白语言中的读法，sync 指向读稿里的关键词。用短章节名，第一镜不铺长片头。
2. 无参考资料时可用自洽、可复算的假设，写入 note 和 assumptions。需要真实数据时不能编造。含真实素材、人物或经营信息的工程默认本地保存。
3. 只检查真实需要的环境。新机器可先运行 `python -B -X utf8 scripts/ready.py`，有工程时加路径。按报告定位 Python、Skia、FFmpeg、编码器或语音引擎的缺口。需要首次配置时参照 [本机准备](../references/production.md)，确认可用权限和授权后执行。已有定稿录音能复用时无需再装模型。

按[开场剪法与后续兑现](retention.md)选择切入点。把必须同时看清的对照写进 story.json 的 `retention.visible`，把提问、回答和关键动作写进 `turns`。想听另一种台词顺序时，用 `try_order` 列出已有的台词 id。保留用户指定的正式顺序。

## 后台制作

```shell
python -B -X utf8 scripts/studio.py auto work/episode --output outputs
```

新稿首次 auto 会比较几种台词，验证数据推演，按 [导演试镜](shotplan.md) 渲染首镜 alternatives，补齐未指定的停顿、动作和转场，记录实际选择。保留用户指定的钩子和录音。旧稿修改直接调整工程，不自动重选开头。带有本地 story.json 的新稿和内置样例启用首次规划。未经审查的导入包不能注入编剧或栏目设置。

auto 会预绘每个镜头及双封面，按句检查旁白。发现孤立尾音、严重底噪、削波或近乎静音时，仅给未选录的合成句再录一次。换版必须消除强风险，不能新增警告。用户录音、锁定句和已有试录不会自动替换。随后按实际配音排时间线、混音、加字幕和章节、编码并核对成片、封面及工程。若中途需要调整，保留工作目录，改好原稿重跑即可。每次成功交付都使用独立目录。

查看本轮 `checks/retention.json` 中的关键对照、回答时间和低变化区间。仅当本轮报告含 `trial` 时，才将 `checks/trial.mp4` 视为本次有声试剪。复用旧目录时可能留有上次的文件。确定采用新顺序后，重新编排分镜和音效并导出正式版。

再看 `checks/story-report.json` 的 evidence，确认首句在正文得到回应。结合 `checks/series-report.json`、`checks/openings.png`、`checks/beats.png` 和 [成片抽帧](screencheck.md)，检查风格、剪辑和解码后的画面。再检查 `checks/opening.png` 的四帧净画面、`checks/audio.json` 和 `checks/report.json`。首镜像素变化只供定位静帧，不能判定观众理解。实际落点可对照 render/beats 和字幕，语速提示要复听。片尾开启时核对 `render/shots/outro.png` 和成片最后三秒，确认[关注动画](identity.md#片尾关注动画)只出现一次。竖屏看 `portrait/render/`。台词或画面有问题时自行修改复验。用户需要手动编辑或跨设备时才加 --editable，默认工作区仍保留原稿和工程。

## 两个可直接运行的回归样例

```shell
python -B -X utf8 scripts/studio.py auto work/coffee-test --sample margin --output outputs
python -B -X utf8 scripts/studio.py auto work/second-cut --from-project work/coffee-test/render/project.lightpath --set extra=25 --output outputs
```

--sample 和 --from-project 只对新目录使用，重跑时省略，避免覆盖改稿。第二条需要为变动的句子配音，结果应从少 40 元变成持平。实际选题与例子不同时重新创作。
