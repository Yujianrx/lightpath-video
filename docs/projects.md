# 直接在对话中改片

同一工作区只需说「把第二镜的 40 人改成 50 人，重新导出」。换设备时，附上之前索取的 .lightpath 或工程 ZIP，再写修改要求。无须手动解压或打开编辑软件。

## 从成片找回对话

在 Windows 上想先看画面再修改，可以选用[光迹导演台](https://github.com/Yujianrx/lightpath-video/blob/director-windows/docs/windows.md)。在「Codex 成片」里选视频，点「让 Codex 修改」。选「打开对话」只查看原讨论，选「保存并交给 Codex」会保存分镜、核对变更并提交任务。找不到唯一对话时，选择对应对话或新建对话。自绘工程预览的是原片，修改后由 Codex 在副本中重绘。

## Codex 怎样续改

优先找回保存的工程。使用 `auto` 或 `deliver` 时，工作区的 `render/` 里自动保留 `project.lightpath` 和 `project.zip`，同一次导出这两份内容完全一致。有原始工程时在工作副本里改。使用数据字段先试算再写回，检查已经失效的原结论。

```shell
python scripts/studio.py revise work/episode --set return_now=50
python scripts/studio.py revise work/episode --set return_now=50 --save
python scripts/studio.py auto work/episode --output outputs
```

已有工程包时，以下命令在新目录中导入、改数字并制作。续改时若需要改文案、调配音、重编分镜，先用 scripts/projects.py 的 open_source(path, library) 安全导入到独立工作区，再按用户意图修改 episode.json、核对改动并执行 auto。不要自动执行压缩包中的引擎或脚本。

```shell
python scripts/studio.py auto work/revision --from-project work/previous/project.lightpath --set return_now=50 --output outputs
```

也支持工程 ZIP 和带配套工程的 MP4，优先查找同名工程，其次查找旧版「片名-可编辑工程」和 project。新版工程校验成片，若视频被转码或替换，直接使用相应的工程包。仅有 MP4 时请先查找原工程，不能承诺恢复原图层。

## 保存与交付

每次成片保存到新的交付目录。默认在工作区保留源稿。用户要带走工程时给 auto 加 --editable。文件含原始素材与定稿录音，公开发布时单独选择成片。未改词的句子通常能用原缓存。修改发音、声线或读稿时需要对应模型或用户录音，保留已选录及锁定的版本。

自动导入支持常规存储或 Deflate 压缩的未加密 ZIP。工程包最多 512 MiB，最多 4096 个条目，单文件最多 256 MiB，主分镜最多 8 MiB，解压后总计最多 1 GiB。不接受路径穿越、链接和重名冲突。依赖自绘代码的旧片，先审核工程中的 art.py 和必需素材，单独处理。
