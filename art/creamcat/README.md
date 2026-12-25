# 奶油猫店长

![奶油猫店长的 Blender 三视图](../../docs/showcase/creamcat.png)

日常渲染直接读取仓库里的 `assets/creamcat.zip`。修改角色时，在 `art/creamcat/` 下执行以下命令。建模和渲染使用 Blender 5.3.1，打包使用光迹的 Python 环境（含 `skia-python`）。

## 重建并检查模型

```sh
blender -b --factory-startup --python-exit-code 1 -P model.py -- rig
blender -b build/cream.blend --python-exit-code 1 -P verify.py
```

`build/cream.blend` 的时间轴按 `idle`、`right`、`left`、`wonder`、`happy` 排列，每段 44 帧，30 fps。造型见 `mochi.py`、`body.py` 和 `forms.py`，动作见 `action.py`。

## 重建动作包

```sh
blender -b --factory-startup --python-exit-code 1 -P model.py -- film
python pack.py
```

`film` 从脚本生成 `build/poses/000.png` 至 `219.png`，跳过已有帧。修改脚本后先移走旧的 `build/poses/`。将 `film` 换成 `demo` 可先预览每段各一帧。

若直接编辑了 Blender 文件，请自行导出 488 × 488 的透明 PNG，按上述编号放入 `build/poses/`，然后只运行打包命令。

确认效果后，用 `build/creamcat.zip` 替换仓库根目录下的 `assets/creamcat.zip`。
