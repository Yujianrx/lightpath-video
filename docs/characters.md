# 3D 出镜角色

[成交率样例](../assets/host/episode.json)里，讲解员先看镜头，再指向变化的数字。试播时可以关掉声音，看手指、眼神和百分比有没有落到同一个问题上。

```powershell
python scripts/studio.py new work/host --sample host
python scripts/studio.py review work/host --rough
python scripts/studio.py preview work/host --rough --seconds 4 --aspect 9:16
python scripts/studio.py review work/host
```

## 搭一个角色

把下面的内容放进工程顶层 `character`，也可以单独存为工程内的 `guide.json`，然后写 `"character":"guide.json"`。使用 3D 出镜时关闭 `identity.actor`。

```json
{
  "model":"host",
  "position":"stage",
  "haircut":"bun",
  "glasses":false,
  "shirt":"#3A8294",
  "accent":"#FFC35B",
  "yaw":-10,
  "pitch":2,
  "light":-35,
  "zoom":1,
  "pose":"idle",
  "expression":"smile",
  "parts":[
    {"bone":"head","shape":"ball","offset":[0.52,0.75,0.53],
     "scale":[0.14,0.09,0.08],"rotation":[0,0,-18],"color":"#FFE25D"}
  ],
  "keyframes":[
    {"time":1,"yaw":-18,"light":-28},
    {"time":3.5,"yaw":-5,"bones":{"head":[0,5,-6]}}
  ]
}
```

| 项目 | 选择 |
| --- | --- |
| 造型 | `host` 人物或 `robot` 机器人。人物可选 `crop`、`bun`、`none` 发型和 `glasses` |
| 用色 | `skin`、`hair`、`shirt`、`pants`、`shoes`、`accent` 均为 #RRGGBB |
| 位置 | `stage` 在 host、training 镜头全身出场，在其他图表使用小角标。`badge` 一直显示小角标。`left`、`right` 为横屏指定站位，需在画面留空 |
| 镜头 | `yaw` 水平角 ±180°，`pitch` 俯仰角 ±60°，`zoom` 0.55 至 1.3 |
| 光线 | `light` 控制主光的方位角，范围 ±180° |
| 姿态 | `idle`、`wave`、`point`、`open`、`think`、`nod` |
| 表情 | `smile`、`neutral`、`surprise`、`focus` |

镜头 `view:"host"` 使用 `headline`、`before` 和 `detail`。最后一句的重音触发从旧值到新值的切换。竖屏把变化放在角色下方。人物手势随画幅调整方向。自绘镜头应自行预留站位，自动布局无法推断任意插画中的遮挡。

## 给句子安排表演

```json
{"text":"成交率反而降了。","sync":"降了","gesture":"point","expression":"focus"}
```

逐句 `gesture` 接受上表姿态和 `blink`。在 `hit` 开始，缺少重音时从句首开始，再回到基础姿态。人声响度决定嘴的开合，日常眨眼自动安排。多角色配音时在角色中写 `speaker` 绑定某位说话人。单个镜头当前支持一个出镜角色。正式配音或导入录音后才有声音驱动的口型。

`keyframes` 的 `time` 为当前输出时间线从零起算的秒数，含片头。时间严格递增。镜头、光线和骨骼角度采用缓入缓出插值，姿态和表情在关键帧切换。改词可能改变台词时间，和讲解同步的动作优先写在句子上。

## 组件与骨架

每个零件绑定一个关节。坐标沿屏幕向右、向上、向观众为正，完整人物约 4 个单位高。`offset` 为关节局部偏移，`scale` 是三个方向上的半径，`rotation` 和 `bones` 均按 X、Y、Z 顺序给角度。支持椭球 `ball`、圆角盒 `box`、圆环 `ring`，最多 48 个附加组件。

躯干链从 `root` 到 `chest` 再到 `head`。双臂从 `shoulderL` 到 `elbowL`、`wristL`。双腿从 `hipL` 到 `kneeL`、`ankleL`。另一侧把 L 换成 R。L 指人物正面朝向镜头时的画面左侧。`bones` 的值叠加在基础动作上。极端旋转和过大组件可能穿模或超出画面，应检查关键帧。

## 预览与导出

```powershell
python scripts/characters.py new work/host/guide.json --model robot
python scripts/characters.py preview work/poses.png --source work/host/guide.json
python scripts/characters.py export work/host/next.json --source work/host/guide.json
python scripts/characters.py glb work/guide.glb --source work/host/guide.json --time 1.5
```

预览输出六种姿态。JSON 导出将缺省值补齐，保留组件、骨骼设置、服装和关键帧。请为输出指定新文件名。

`glb` 导出所选时刻的三维模型，含顶点颜色、法线与可编辑的父子关节节点。可在兼容 glTF 2.0 的软件中打开。该文件是一帧造型，不含动画轨、音频或软蒙皮。保留 JSON 以便在光迹继续调整造型。目前不直接导入 FBX、GLB、Blender 工程，也没有自动人体动作捕捉。

角色由真实三维三角网格、层级关节、透视投影和法线光照构成。Windows 优先使用系统离屏 OpenGL 深度缓冲，无需 Blender 或独立显卡。无法创建该缓冲时切换至 Skia 三角形深度排序。后者在相交边缘可能有局部遮挡误差。角色较大时渲染用时会增加，先用短片确认构图。
