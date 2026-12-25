"""Local opt-in creator preferences and aggregate observations. No network or project edits."""
import argparse
import json
from pathlib import Path
import re

import projects

FOLDER = ".lightpath-creator"
MAX_ENTRIES = 1024
MAX_BYTES = 8192
PREFERENCES = ("audience", "style", "avoid", "like")
GROUP = ("topic", "source", "audience", "window")
METRICS = ("held", "finished", "saved", "shared")
TEST = ("tested", "understood")


def _text(value, field):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 120 or not value.isprintable():
        raise ValueError(f"{field} 请填 1 至 120 字的单行文字。")
    return value.strip()


def _count(key, value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{key} 应是 {low} 至 {high} 之间的整数。")


def _validate(kind, data):
    if not isinstance(data, dict):
        raise ValueError("记录需要 JSON 对象。")
    if kind == "prefer":
        if not data or data.keys() - set(PREFERENCES):
            raise ValueError("请提供受众、风格、避用内容或喜欢的例子。")
        return {key: _text(value, key) for key, value in data.items()}
    required = GROUP + ("version",)
    if kind != "record" or data.keys() - set(required + METRICS + TEST + ("observed", "sample")):
        raise ValueError("未知记录或字段。")
    if data.get("observed") is not True:
        raise ValueError("仅接受真实观测。确认来源后再加 --observed，模拟数据请勿录入。")
    clean = {key: _text(data.get(key), key) for key in required}
    size = data.get("sample")
    _count("sample", size, 1, 10**12)
    if not any(key in data for key in METRICS + TEST):
        raise ValueError("请提供至少一项实际统计。")
    clean.update(observed=True, sample=size)
    for key in METRICS:
        if key in data:
            _count(key, data[key], 0, size)
            clean[key] = data[key]
    if clean.get("finished", 0) > clean.get("held", size):
        raise ValueError("三秒及以上影片的完播人数不能超过三秒留存人数。")
    if "tested" in data or "understood" in data:
        _count("tested", data.get("tested"), 1, size)
        _count("understood", data.get("understood"), 0, data["tested"])
        clean.update(tested=data["tested"], understood=data["understood"])
    return clean


def _folder(path):
    if path is None or not str(path).strip():
        raise ValueError("需要显式指定目录。")
    root = Path(path)
    if not projects._plain(root) or not root.is_dir():
        raise ValueError("请选择已有的本地目录。")
    folder = root / FOLDER
    if projects._plain(folder) and not folder.is_dir():
        raise ValueError(f"{FOLDER} 已被其他文件占用。")
    return folder


def _read(file):
    if not projects._plain(file) or not file.is_file():
        raise ValueError("记录需要普通文件。")
    with file.open("rb") as handle:
        raw = handle.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError(f"{file.name} 超过 {MAX_BYTES} 字节。")
    try:
        row = json.loads(raw.decode("utf-8"))
        if not isinstance(row, dict) or row.keys() != {"schema", "kind", "data"} or row["schema"] != "creator-1":
            raise ValueError("未知格式")
        return row["kind"], _validate(row["kind"], row["data"])
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"{file.name} 格式或数据无效，请核查。") from exc


def _load(folder):
    if not folder.exists():
        return []
    files = []
    for file in folder.iterdir():
        if len(files) >= MAX_ENTRIES or not re.fullmatch(r"[0-9]{8}\.entry", file.name):
            raise ValueError(f"请检查 {FOLDER}，上限 {MAX_ENTRIES} 条，其他文件请另存。")
        files.append(file)
    return [(int(f.stem), *_read(f)) for f in sorted(files)]


def append(path, kind, **fields):
    """Append exclusively, never replace a prior entry, even on a concurrent write."""
    data = _validate(kind, fields)
    folder = _folder(path)
    rows = _load(folder)
    if len(rows) >= MAX_ENTRIES:
        raise ValueError("记录已满，请另选目录并保留原档。")
    if kind == "record" and any(
        action == "record" and all(row[k] == data[k] for k in GROUP + ("version",))
        for _, action, row in rows
    ):
        raise ValueError("同一选题、来源、受众、时间窗口及版本已有数据，请核对原记录。")
    number = rows[-1][0] + 1 if rows else 1
    if number > 99999999:
        raise ValueError("记录编号超限。")
    raw = json.dumps(dict(schema="creator-1", kind=kind, data=data), ensure_ascii=False).encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise ValueError("单条记录过大。")
    folder.mkdir(mode=0o700, exist_ok=True)
    projects._plain(folder)
    with (folder / f"{number:08d}.entry").open("xb") as handle:
        handle.write(raw)
    return number


def _summary(number, data):
    result = dict(id=number, **data)
    for key in METRICS + ("understood",):
        if key in data:
            denominator = data["tested"] if key == "understood" else data["sample"]
            result[key + "_pct"] = round(100 * data[key] / denominator, 2)
    return result


def context(path, topic=None):
    """Return compact local context for drafting. No directory creation on read."""
    if topic is not None:
        topic = _text(topic, "topic")
    preferences, feedback = {}, []
    for number, kind, data in _load(_folder(path)):
        if kind == "prefer":
            preferences.update(data)
        elif topic is None or topic == data["topic"]:
            feedback.append(_summary(number, data))
    if not preferences and not feedback:
        return {}
    shown = feedback[-6:]
    groups = {}
    for entry in shown:
        groups.setdefault(tuple(entry[key] for key in GROUP), []).append(entry["id"])
    return dict(
        preferences=preferences, feedback=shown, feedback_count=len(feedback),
        same_scope=[ids for ids in groups.values() if len(ids) > 1],
        guidance=[
            "偏好仅供创作参考，以本次要求为准。最近六条反馈来自录入者确认，未自动核查。",
            "same_scope 只标记同题、来源、受众和时窗一致的记录。先核对分组、样本量及正文是否一致。",
            "小样本用于发现问题，不能外推平台表现。缺项表示未知，理解率仅按实测答题人数计算。",
            "结合三秒留存、完播和理解表现提出下次只改一项的试验。不要自动认定胜者或因果。",
        ] if feedback else ["偏好仅供创作参考，以本次要求为准。"],
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description="光迹科普 · 本地栏目偏好与匿名汇总")
    parser.add_argument("directory", help="明确指定已存在的本地工作目录")
    commands = parser.add_subparsers(dest="command", required=True)
    prefer = commands.add_parser("prefer", help="追加偏好，保留未改字段")
    for key in PREFERENCES:
        prefer.add_argument("--" + key)
    record = commands.add_parser("record", help="按同一批去重观众录入汇总人数")
    for key in GROUP + ("version",):
        record.add_argument("--" + key, required=True)
    record.add_argument("--sample", type=int, required=True)
    for key in METRICS + TEST:
        record.add_argument("--" + key, type=int)
    record.add_argument("--observed", action="store_true", help="确认来自真实观察，非模拟")
    commands.add_parser("show", help="查看偏好和最近六条反馈").add_argument("--topic")
    args = vars(parser.parse_args(argv))
    directory, command = args.pop("directory"), args.pop("command")
    try:
        if command == "show":
            result = context(directory, **args)
        else:
            result = dict(id=append(directory, command, **{k: v for k, v in args.items() if v is not None}))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
