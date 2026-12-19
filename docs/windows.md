# 光迹导演台 1.1 · Windows

在 Codex 里说一句话就能做片。想亲手调整某个镜头时，再从桌面打开光迹导演台。

**[下载光迹导演台 1.1.0 · Windows x64 · 68.8 MiB](https://github.com/Yujianrx/lightpath-video/raw/refs/heads/director-windows/downloads/LightpathDirector-Setup.exe)** · [校验文件](../downloads/LightpathDirector-Setup.exe.sha256) · [源码构建](../windows/README.md)

The installer is unsigned. Download it from this repository. To verify it, open PowerShell in the download folder and compare the SHA-256 hash with the value below.

安装包未签名。在下载目录打开 PowerShell 运行以下命令，核对下方 SHA-256 值。关闭旧版后双击安装包即可升级。

~~~powershell
(Get-FileHash -Algorithm SHA256 -LiteralPath .\LightpathDirector-Setup.exe).Hash
~~~

`e6ab9f44fcbf49883b941c2c421efc6bac4c6026d375e3dd27c9e768f91a6b24`

## 从成片回到原对话

1. 在「Codex 成片」里点视频。可直接搜索片名。刚做好的片子点刷新即可。
2. 左边选镜头，右边改台词、数据、配音或片尾。点「让 Codex 修改」。
3. 直接点「保存并交给 Codex」。改动已经写在分镜里，补充要求可以留空。也可以写一句“保留两个女生的声线，重录改过的这句，让数字在说到时跳出来”。
4. 匹配到唯一对话时自动提交并尝试打开它。多个候选时，选中制作这条视频的对话，导演台会记住选择。找不到对话时，可选择在新对话接着做。

只想回顾制作过程，在同一窗口点「打开对话」。这一步不会发送草稿。只想保存到本机，按 Ctrl+S 即可。下次从「最近编辑」继续。

## 找不到视频时

- 点「选择工作区」，选含 work 和 outputs 的原对话目录。也可以用「打开文件」选择配有工程的 MP4、.lightpath 或工程 ZIP。
- 导演台会在文档下的 Codex、本机固定磁盘根目录的 Codex、导演台创建的工作区及你选过的目录中查找。列表优先展示可验证版本的近期作品。文件改名后，只要内容和工程记录一致，仍可匹配。
- 较早的光迹作品需要保留旧工程包、原分镜、渲染时间轴、原自绘代码（如有）和相同的成片。无法确定版本时，手动打开原工程。单独一份 MP4 无法还原完整分镜。
- 在其他电脑上继续制作时，请带上最新工程包。原对话能否找到取决于本机 Codex 可访问的记录。

## 改动保存在哪里

从成片或工程包导入时，导演台在「文档 → 光迹工程」建立编辑副本。再次打开同一份包会继续上次编辑。直接打开 episode.json 会在原目录保存。

提交时会先检查分镜版本，在工作区 work 下新建一份修改稿。能核对原包时，会附上与原片的差异和需要重算的结论。Codex 收到的任务要求保留原片，在 outputs 中单独交付新版。看到任务已启动后，等 Codex 完成再关闭导演台，返回首页查看新片。如提示连接中断，先查看原对话，避免重复提交。

自绘工程默认播放原片，可按分镜和字幕定位。改动由 Codex 在新片中重绘。导演台不会运行导入包里的 Python 脚本。模板工程可在本机预览和导出。

还想调整更多细节？查看[分镜、图层与配音编辑](desk.md)。从源码运行浏览器编辑页时，桌面端专有的对话跳转和提交按钮不可用。

## 安装与连接

适用 Windows 10 或 11 x64，需要 Microsoft Edge WebView2。关闭旧版后运行 LightpathDirector-Setup.exe。安装到当前用户，创建桌面和开始菜单快捷方式，并关联 .lightpath。安装包未签名，请确认来源。Windows 设置中卸载应用会保留工程和本地偏好。

打开和编辑工程可以离线完成。要让 Codex 接手，请先安装并登录本机 Codex。导演台通过 [Codex App Server](https://developers.openai.com/codex/app-server/) 查询和续用工作区对话，制作请求会使用当前账号及其额度。桌面跳转需要 Windows 已注册 Codex 链接。只有 CLI 时可以提交，进度在导演台查看。对话未自动显示时，可在 Codex 的近期对话中打开。

在导演台本地导出需安装含 libx264 的 FFmpeg 和 ffprobe 并加入 PATH。改词重配还需要可用的语音模型或自备录音。安装包不含这些外部依赖。
