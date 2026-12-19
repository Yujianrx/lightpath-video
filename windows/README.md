# Windows 制作工具

使用 Windows x64 CPython 3.12 和 .NET Framework 4.8 的 csc.exe。首次构建从 NuGet 下载 WebView2 SDK 1.0.2903.40 并检查 SHA-256。可预先把 nupkg 保存为构建目录下的 deps/webview2.zip。每次发布建议使用全新的独立构建目录。

在 director-windows 分支的仓库根目录执行下列命令。第一行安装 1.1.0 使用的绘图依赖，建议使用独立的虚拟环境。生成安装程序前请复核依赖和可分发的文件。

~~~powershell
python -m pip install numpy==2.5.5 skia-python==144.1 pybind11==3.1.0
python -B -X utf8 -m unittest discover -s tests
python -B windows/build.py ../build --verify --output ../LightpathDirector-Setup.exe
python -B windows/runtime.py ../build/payload/runtime --check
~~~

需要本机 WebView2 才能测试原生窗口。指定一份 .lightpath 工程包、尚不存在的测试目录，以及可选的原工作区路径。指定工作区时会实际搜索对应的成片，验证只打开对话、保存并提交、对比原片、从最近项目重开和新建示例。测试程序使用临时副本、模拟的 Codex 接收端和跳转记录，不会启动真实对话。Verify.exe 和 verify_sender.py 不进入安装包。

~~~powershell
Start-Process ../build/payload/Verify.exe -ArgumentList "work/members/render/project.lightpath","../check" -Wait -WindowStyle Hidden
Get-Content ../check/report.txt -Encoding UTF8
~~~

两参数示例适用于已导出的模板工程。自绘工程还需第三个参数，传入含有原片的工作区根目录，才能核验成片配对和原片预览。测试目录必须是尚不存在的新路径。使用带空格的路径时，给每个参数单独加双引号。

安装程序支持 /quiet 参数。安装位置为当前用户的 LocalAppData\Programs\LightpathDirector。创建桌面、开始菜单快捷方式和当前用户的 .lightpath 文件关联，在 Windows 应用列表提供卸载入口。升级通过临时目录替换已识别的旧安装，未列入清单的文件保留于备份目录。分发版不附语音权重、FFmpeg 或签名证书。安装和使用见 [Windows 指南](../docs/windows.md)。
