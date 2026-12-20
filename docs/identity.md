# 栏目、出镜角色与声音

从一张券演一次收银判断。第一笔 29 元还没到门槛，券被退回。第二笔 30 元可以减 5 元，收据变为 25 元。所有金额和旁白来自[同一份分镜](../assets/training/episode.json)。

```powershell
python scripts/studio.py new work/shop --sample training
python scripts/studio.py review work/shop --rough
python scripts/studio.py preview work/shop --rough --aspect 9:16
python scripts/studio.py review work/shop
```

前三条跳过新语音合成。最后一条需要语音模型或逐句录音。检查收据、旁白、手势和提示音是否同时到位，再决定是否保留音乐。

## 片尾关注动画

[看 6.4 秒片尾节选](follow.mp4?raw=true) · [看双女声成片](dialogue.mp4?raw=true)

正文和最后一句字幕结束后，横竖屏成片都会自动显示「关注我，看更多动画讲解」。加号从栏目图标右下角弹出，未配置图标时用简洁的人像图形。片尾默认 2.2 秒，不加口播。开启品牌片头片尾时，在原有 1.9 秒片尾内合并显示。原片尾已有关注文案时只显示一次。

直接说「片尾改成关注我，一起算清开店的账」或「这条不用关注提醒」。手动编辑时，工程顶层 `"follow": "关注我，一起算清开店的账"` 可以换成 1 至 20 字的单行文案。`"follow": false` 关闭独立提醒，`"follow": true` 恢复默认。自己写在品牌文案或自绘镜头里的邀请可以直接在原处修改。

试演、单镜试听和去字幕的开场检查不会另外插入关注动画。完整审片可看 `shots/outro.png`。

## 沿用栏目

工程顶层用 `"identity":"business"` 选择经典紫的「系统看经营」，或用 `"identity":"training"` 选择红金色的「门店实训」。两个预设均默认关闭角色。需要临时试用可加 `--identity training`。只想换配色，可用 `--theme festival`。

自建栏目可把以下内容保存为工程中的 `channel.json`。文件路径从工程根目录起算，角标、声线、配乐和插画请使用有权使用及交付的素材。

```json
{
  "series": "门店一刻",
  "theme": "festival",
  "logo": "mark.gif",
  "voice_style": "普通话女声，轻快，像在柜台旁教同事",
  "chime": false,
  "music": {"style":"warm","gain":0.04,"duck":0.28},
  "actor": "spark"
}
```

在分镜顶层写 `"identity":"channel.json"`。这一期要关音乐可改成 `"identity":{"profile":"channel.json","music":false}`。同名字段按栏目配置、单集 identity、命令行试色的顺序覆盖。栏目主题会移除旧版的单独强调色。还可写 `voice_ref` 和 `voice_seed`。栏目不强制插入片头，原有 `brand` 单独控制。

角标支持 `spark`、PNG 和 GIF。GIF 按文件内的帧时长循环播放。角标占用原栏目图标的位置，保留栏目名和数据说明。图片最多 900 帧，总像素数最多 2500 万。

## 角色看向哪里

`actor:"spark"` 使用原创星灯。也可把自己的不同表情导出为尺寸、对齐点相同的透明 PNG。把下列对象放在 `identity.actor`。除 `idle` 外都是可选项，也接受 GIF。

```json
{
  "idle":"guide/base.png",
  "blink":"guide/blink.png",
  "talk":"guide/talk.png",
  "point":"guide/point.png",
  "point_talk":"guide/point_talk.png"
}
```

只给单张图时保留呼吸和点头。提供表情图才会切换对应姿势。指定 `speaker` 后，角色只在同名说话人的台词中张嘴。口型按混音前的人声强弱估算，无法区分具体音素。普通图表将角色放在角落，`training` 镜头为角色预留独立空间。需要有立体骨架的出镜角色时改用 [character](characters.md)，并关闭 `identity.actor`。

## 先听到人，再听到音乐

在 identity.music 里填 `"start":"after_first_line"` 会按实际首句结束帧淡入音乐。也可填 0 到 60 之间的绝对秒数，按 30 fps 对齐。省略则从第 0 帧开始。示例见[开头剪法](retention.md)。

在 identity 加 `"open_sound":{"file":"cup.wav","gain":0.12}` 可让一段已有录音从首帧起播放一次，最多使用前三秒，淡出并避让对白。也可以选内置 tap、ping、up 或 down，写作 `"open_sound":"tap"`。gain 控制峰值上限，范围 0 至 0.3。默认 0.12。用 false 关闭。启用后默认跳过第一章提示音，显式 chime=true 仍保留。音乐和开场声的实际入点记录在 mix.json。

## 让动作和音效跟着一句话走

```json
{
  "text":"总数降到了八十。",
  "sync":"降到",
  "gesture":"point",
  "sfx":{"change":["before","after"]}
}
```

`gesture` 可选指向 `point`、点头 `nod`、眨眼 `blink`。动作和声音都从该句的 `hit` 触发，缺少锚点时用句首。数值变化引用镜头 `values` 中的两个数，也可直接给两个数。上升、下降、持平分别采用上行、下行、短敲击。要指定声音，可写 `ping`、`up`、`down` 或 `tap`。用 `identity.sfx_gain` 调整音量，0 为关闭，默认 0.055，最大 0.3。数字的升降和经营上的好坏要分别判断。

配乐支持 `warm`、`bright` 两段程序合成的原创器乐，也支持 `{"file":"music.wav","gain":0.04,"duck":0.3}`。本地音乐通过 FFmpeg 循环解码。支持 WAV、MP3、M4A、OGG、FLAC、AAC 和 Opus。建议用可自然循环的素材。目标均方根振幅 `gain` 在 0 至 0.3 之间。旁白出现前音乐会逐渐降低，`duck` 指保留的音量比例，0.3 表示保留三成，1 为不闪避。

完整混音保留混音前的 `dry.wav`，其中可能含原有章节音和栏目提示音。输出 `voice.wav` 用于成片，`mix.json` 记录音效触发帧和配乐名。无声排练和单镜试听会跳过新增配乐与音效。修改声音或动作后重新 review，有转写时请连同最终导出一起使用。重音可能来自估计，详见[时间依据](timing.md)。
