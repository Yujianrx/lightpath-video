"""Select a small set of creative prompts and audit claims against the actual cut.

No audience score, inferred creator identity, or network operations. Authored
evidence belongs to story.json, never to the film or the portable engine.
"""
from collections import Counter
from functools import lru_cache
from pathlib import Path
import json
import re
import casebook

CATALOG = Path(__file__).resolve().parents[1] / "presets" / "editorial.json"
GROUPS = ("hook", "emotion", "utility", "angle", "identity", "rhythm",
          "conversation", "remix", "distribution", "conversion")
GOALS = {
    "explain": ("讲清原理", ("angle", "hook", "rhythm", "utility")),
    "short": ("短视频", ("hook", "emotion", "angle", "rhythm", "utility")),
    "teach": ("操作与培训", ("utility", "rhythm", "hook")),
    "series": ("系列创作", ("identity", "remix", "emotion", "rhythm")),
    "discuss": ("观众讨论", ("conversation", "emotion", "utility")),
    "adapt": ("多平台改编", ("distribution", "remix", "identity")),
    "service": ("自愿获取服务", ("conversion", "utility", "identity")),
}
# Direction is advisory. The explicit domain always beats topic clues.
DOMAINS = {
    "restaurant": ("餐饮", "店长、店员还是顾客？只跟随其中一人做一次决定。",
        "用一张小票、一份菜或一道工序连接变化前后。经营题先分清实收、变动成本与比较基准。烹饪题先固定原料和条件。",
        "换成另一家店或另一份原料，判断依然成立吗？"),
    "math": ("数学", "观众已经会比较哪些量？先让他猜一个答案。",
        "把不变量固定在画面中。用移动、拆分或拼合展示差异，最后才给算式。",
        "换一组数字再算一次。例子能说明直觉，普遍结论还需证明。"),
    "science": ("自然科学", "先问观众预测哪一步会先发生。",
        "沿一个对象追踪因果，分别标明观察事实、模型和为看清而压缩的尺度。",
        "改一个条件再预测。标明示意图的适用边界。"),
    "history": ("人文历史", "从一个人或一件物品进入当时的具体选择。",
        "同一时间轴上并列来源和证据。区分史料、后人解释与情境复原。",
        "换一份材料，哪些判断还站得住？"),
    "business": ("商业", "谁在做哪项决策？比较的基准是什么？",
        "同屏保留分母、时间窗和实际变化。给出一组会改变判断的反例。",
        "只换一个输入，结论在哪一步改变？"),
    "general": ("通用科普", "观众原先怎么理解？看完能独立回答什么？",
        "一个具体物件贯穿开场、变化和结果。先演出来，再命名。",
        "给一个新情境，请观众解释下一步和理由。"),
}
CLUES = (
    ("math", r"数学|圆周率|周长|面积|多边形|三角形|勾股|概率|微积分|几何"),
    ("history", r"历史|史料|朝代|考古|遗址|古代"),
    ("restaurant", r"餐饮|门店出餐|餐厅|咖啡|茶饮|奶茶|翻台|后厨|饭店|外卖|烹饪|第二杯|炒菜|面馆|火锅|食材|餐馆|餐桌|点餐|菜品|餐品|打包盒"),
    ("science", r"科学|太阳|轨道|光速|蒸发|水循环|机翼|升力|地球|物理|化学|植物|细胞|天文|恒星|月球|引力"),
    ("business", r"成本|门店|毛利|复购|利润|经营|供应链|零售|会员|库存|客单价"),
)
REVIEW = {
    "观众": "静音看首帧，说得出哪件事有变化吗？",
    "领域专家": "哪句话需要依据？假设、单位、范围和反例都交代了吗？",
    "编剧": "开场承诺由哪一镜兑现？删掉它还成立吗？",
    "导演": "谁在做决定？换镜后视线能接回同一个对象吗？",
    "美术": "缩到手机宽度，明暗和留白是否仍把目光带向唯一重点？",
    "动画": "起势、接触、受力与停稳是否连续？光迹的终点是否解释了结果？",
    "声音": "关掉画面能听清数字吗？原声、留白和重音有没有互相遮盖？",
    "剪辑": "哪一段只有旁白在变？这里该补证据，还是删掉？",
    "传播": "值得复述或保存的是哪一句？不靠夸张承诺也成立吗？",
    "创作者": "这条作品是否保留了创作者的语气、立场和系列特征？",
}
STARTS = [
    ("动作", "从变化已经发生的那一刻开拍，首句只说结果。"),
    ("对话", "让两个人对同一件物品说出不同判断。"),
    ("反差", "让看起来相同的两件事同时给出不同结果。"),
    ("预测", "先让观众二选一，下一镜马上露出第一条证据。"),
    ("边界", "只改一个条件，演出旧经验失效的瞬间。"),
]

def require_text(value, name, size=400):
    if not isinstance(value, str) or not value.strip() or len(value) > size:
        raise ValueError(f"{name} 需要 1 至 {size} 个字符")
    return value.strip()


@lru_cache(maxsize=1)
def library():
    data = json.loads(CATALOG.read_text(encoding="utf-8-sig"))
    groups = data["groups"]
    if data.get("version") != 1 or [g["id"] for g in groups] != list(GROUPS):
        raise ValueError("请检查策划预设版本及分组")
    for i, group in enumerate(groups):
        if len(group["rules"]) != 5:
            raise ValueError("每组预设须有五条")
        for n, rule in enumerate(group["rules"], 5*i+1):
            if rule.get("id") != f"{n:02d}":
                raise ValueError("请检查预设序号")
            for key in ("action", "example", "check"):
                require_text(rule.get(key), key)
    return {g["id"]: g for g in groups}


def direction(topic, domain="auto", goal="auto", groups=None):
    if domain == "auto":
        domain = next((key for key, rx in CLUES if re.search(rx, topic)), "general")
    if goal == "auto":
        goal = ("teach" if re.search("培训|教会员工|操作流程", topic) else
                "short" if re.search("短视频|竖屏|短片|短时频|9[：:]16", topic) else "explain")
    if not isinstance(domain, str) or domain not in DOMAINS:
        raise ValueError("未知领域，可选 auto 或 " + "、".join(DOMAINS))
    if not isinstance(goal, str) or goal not in GOALS:
        raise ValueError("未知创作目标，可选 auto 或 " + "、".join(GOALS))
    if groups is None:
        groups = list(GOALS[goal][1])
    if (not isinstance(groups, list) or any(g not in GROUPS for g in groups)
            or len(set(groups)) != len(groups)):
        raise ValueError("groups 请指定不重复的预设组名")
    name, viewer, shot, transfer = DOMAINS[domain]
    catalog = library()
    return dict(domain=domain, field=name, goal=goal, purpose=GOALS[goal][0],
                viewer=viewer, shot=shot, transfer=transfer,
                opening_options=[dict(form=k, action=v) for k,v in STARTS],
                groups=groups, prompts={g:[r["action"] for r in catalog[g]["rules"]] for g in groups},
                delivery="只做本地草稿。交流、分发和服务建议不触发发布或联系。")


def audit(guide, spec, report):
    cfg = guide["editorial"]
    if not isinstance(cfg, dict):
        raise ValueError("editorial 应是策划对象")
    unknown = set(cfg) - {"domain","goal","groups","evidence","transfer","anchor","rights","opening_target"}
    if unknown:
        raise ValueError("无法识别的策划字段 " + "、".join(sorted(unknown)))
    mode = direction(guide.get("brief") or spec.get("title", ""),
                     **{k:cfg[k] for k in ("goal", "domain", "groups") if k in cfg})
    rows = [(i, line) for i, scene in enumerate(spec["scenes"], 1)
            for line in scene["lines"] if isinstance(line, dict) and isinstance(line.get("id"),str)]
    counts = Counter(line["id"] for _, line in rows)
    lines = {line["id"]:(i,line) for i,line in rows}
    notes = []
    def locate(ref):
        key = require_text(ref, "台词 id", 128)
        if counts[key] != 1:
            raise ValueError(f"找不到唯一的证据台词 {key}")
        return lines[key]
    evidence = []
    entries = cfg.get("evidence", [])
    if not isinstance(entries, list) or len(entries)>80:
        raise ValueError("evidence 应为至多 80 条依据")
    for item in entries:
        if not isinstance(item, dict):
            raise ValueError("每条依据应为对象")
        idx, row = locate(item.get("line"))
        kind = item.get("kind")
        if kind not in ("假设", "资料", "计算", "示意", "实测"):
            raise ValueError("依据类型应为假设、资料、计算、示意或实测")
        basis = require_text(item.get("basis"), "依据说明", 1000)
        text = casebook.expand(require_text(item.get("claim"), "要核对的原句"), spec.get("data",{}))
        if row["text"].strip() != text:
            raise ValueError(f"台词 {row['id']} 已变化，请重新核对依据和 claim")
        if kind=="计算":
            expr = require_text(item.get("expect"), "验算式")
            if casebook.calc(expr, spec.get("data",{})) is not True:
                raise ValueError(f"台词 {row['id']} 验算未通过")
        evidence.append(dict(line=row["id"],scene=idx,kind=kind,basis=basis,claim=text))
    if not evidence:
        notes.append("还未标明关键结论的依据。")
    linked = {entry["line"] for entry in evidence}
    for key in report["focus"].get("proof", []):
        if key not in linked:
            notes.append(f"兑现句 {key} 没有关联依据，请复核。")
    target = cfg.get("opening_target",5 if mode["goal"]=="short" else 2)
    if type(target) is not int or not 1<=target<=9:
        raise ValueError("opening_target 应在 1 到 9 之间")
    distinct = len({re.sub(r"[\W_]+", "", x["text"]) for x in report["openings"]})
    if distinct < target and not report["protected"]:
        notes.append(f"当前有 {distinct} 种开场，可再比较到 {target} 种，不必全部配音。")
    result = dict(direction=mode, evidence=evidence, opening_count=distinct, review=REVIEW,
                  notes=notes, limitation="程序只检查引用、台词一致性和算式。事实、授权、审美与理解程度需要复核。")
    for name in ("rights","anchor"):
        if name in cfg:
            result[name] = require_text(cfg[name], name, 500)
    transfer = cfg.get("transfer")
    if transfer is not None:
        if not isinstance(transfer, dict):
            raise ValueError("transfer 需要问题和答案")
        result["transfer"] = {k:require_text(transfer.get(k), k) for k in ("question","answer")}
    else:
        notes.append("还没有换条件后的理解题。"+mode["transfer"])
    return result


def timeline(report, track):
    """Locate the published evidence and opening on the final, measured clock."""
    if "editorial" not in report:
        return
    out = report["editorial"]
    cues = [line for panel in track["panels"] for line in panel["lines"]]
    refs = {line.get("id"):line for line in cues}
    fps = track["fps"]
    for item in out["evidence"]:
        cue = refs.get(item["line"])
        if not cue or cue["text"].strip()!=item["claim"]:
            raise ValueError("实片证据与审稿不一致，检查 "+item["line"])
        item.update(start=round(cue["start"]/fps,3), end=round(cue["end"]/fps,3))
    out["opening_seconds"] = round(cues[0]["end"]/fps,3)
    notes = out["notes"]
    if out["direction"]["goal"]=="short" and out["opening_seconds"]>3:
        notes.append("首句结束超过三秒。先看动作或证据是否已出现，再决定要不要缩句。")
    report["warnings"].extend(notes)
