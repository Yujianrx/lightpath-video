"""Offline film companion. Values come from the same Python model as the film.

Only the whitelisted public projection and the finished MP4 enter the page.
The browser never evaluates project formulas or reads the production notes.
"""
import base64
import json
from pathlib import Path
import shutil
import tempfile

import casebook
from editorial import require_text

TEMPLATE = Path(__file__).resolve().parents[1] / "presets" / "watch.html"
MAX_STEPS = 121


def dataset(raw):
    spec = casebook.resolve(raw)
    if spec.get("_claims"):
        raise ValueError("请先修订已失效的工程结论。")
    public = {"title":require_text(spec["title"], "标题", 500)}
    if "lab" not in raw:
        return public
    obj = raw["lab"]
    if not isinstance(obj,dict) or set(obj)-{"input","label","unit","steps","metrics","question","caption","plot"}:
        raise ValueError("请检查 lab 的实验参数")
    field = require_text(obj.get("input"), "实验变量", 64)
    data = raw.get("data")
    if not isinstance(data,dict) or field not in data or not field.isidentifier():
        raise ValueError("实验只能改变 data 中已有的一个输入")
    base = casebook.number(data[field])
    steps = obj.get("steps")
    if not isinstance(steps,list) or not 2<=len(steps)<=MAX_STEPS:
        raise ValueError("steps 需要 2 到 121 个候选值")
    steps = [casebook.number(v) for v in steps]
    if steps!=sorted(set(steps)) or base not in steps:
        raise ValueError("steps 数据须递增、去重，并包含原值")
    fields = obj.get("metrics")
    if not isinstance(fields,list) or not 1<=len(fields)<=3:
        raise ValueError("metrics 需要 1 至 3 个量")
    metrics = []
    for metric in fields:
        if not isinstance(metric,dict):
            raise ValueError("指标需要 field、label、unit")
        metrics.append({k:require_text(metric.get(k),k,32) for k in ("field","label","unit")})
    plot = obj.get("plot","series")
    if plot not in ("rectangle","series"):
        raise ValueError("plot 请用 rectangle 或 series")
    states = []
    for v in steps:
        other = casebook.variant(raw,[field+"="+json.dumps(v)])
        snap = casebook.resolve(other)
        if snap.get("_claims"):
            raise ValueError(f"实验值 {v} 会使原来的结论失效，请调整推导或范围")
        values = [casebook.number(snap["data"].get(m["field"])) for m in metrics]
        if plot=="rectangle" and (len(values)<2 or v<=0 or values[0]<=0 or abs(v*values[0]-values[1])>1e-8):
            raise ValueError("矩形实验用一条边作输入，前两项应为另一条边与面积")
        caption = require_text(snap["lab"].get("caption"),"实验结论",220)
        states.append(dict(value=v,values=values,caption=caption))
    public["lab"] = dict(question=require_text(obj.get("question"),"实验问题",100),
                         label=require_text(obj.get("label"),"参数名",24),
                         unit=require_text(obj.get("unit"),"单位",12),plot=plot,
                         metrics=metrics,states=states,initial=steps.index(base))
    return public


def export(raw, target, movie=None, track=None):
    data = dataset(raw)
    if movie is None and "lab" not in data:
        raise ValueError("单独导出互动实验页需要 episode.json 中的 lab。成片播放器请用 auto --web。")
    if movie is not None:
        data["chapters"] = [dict(name=c["name"],time=c["start"]/track["fps"])
                            for c in track["chapters"]]
        data["lines"] = [dict(text=line["text"],time=line["start"]/track["fps"])
                         for part in track["panels"] for line in part["lines"]]
        data["portrait"] = raw.get("aspect")=="9:16"
    payload = json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(",",":"))
    before, after = TEMPLATE.read_text(encoding="utf8").split("@@VIDEO@@")
    if before.count("@@DATA@@")+after.count("@@DATA@@")!=1:
        raise ValueError("请检查网页模板")
    payload = payload.replace("<",r"\u003c")
    # Stream in blocks divisible by three. Never hold the entire film in RAM.
    with Path(target).open("xb") as output:
        output.write(before.replace("@@DATA@@",payload).encode())
        if movie is not None:
            output.write(b"data:video/mp4;base64,")
            with Path(movie).open("rb") as stream:
                for block in iter(lambda:stream.read(3*65536),b""):
                    output.write(base64.b64encode(block))
        output.write(after.replace("@@DATA@@",payload).encode())
    return target


def standalone(raw,directory):
    root = Path(directory)
    with tempfile.TemporaryDirectory(dir=root) as folder:
        web = export(raw,Path(folder)/"preview.html")
        for i in range(1,10000):
            target = root/("互动实验.html" if i==1 else f"互动实验-{i}.html")
            try:
                f = target.open("xb")
            except FileExistsError:
                continue
            with f, web.open("rb") as src:
                shutil.copyfileobj(src,f)
            return target
    raise FileExistsError("请整理旧的实验页")
