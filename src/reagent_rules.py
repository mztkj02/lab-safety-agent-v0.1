"""试剂相容性检查：把登记表里的试剂两两比对，预测「放在一起会怎样」。

背景：老师的要求是「不同试剂放在一起时可能的后果要给警告」。这不是识别问题，
是**规则问题**：只要知道柜子里/台面上有哪两瓶试剂，就能查出它们是否相容。

实现分两层：

1. **类别对**（`class_pairs`）：按危害类别（易燃/氧化剂/酸/碱/剧毒/遇水反应…）配对，
   覆盖面广，任何登记过的试剂都能落进某个类别。
2. **具体物质对**（`named_pairs`）：硝酸+乙醇、高锰酸钾+甘油这类著名事故组合，
   比类别对更精确，命中时优先输出，避免被泛泛的类别警告淹没。

边界（必须写清楚）：这是**人工整理的示意性相容性表**，参考通用分类原则，
不是 SDS 数据库，不替代专业评估。它只能回答「这两类比混放危险」，不能给出
反应速率、产气量、爆炸极限这类定量结论。
"""

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RULES_PATH = PROJECT_ROOT / "configs" / "reagent_compatibility.json"

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}

SEVERITY_LABELS = {"high": "高风险", "medium": "中风险", "low": "提示"}


def load_rules(path: Optional[Path] = None) -> Dict[str, Any]:
    path = Path(path or DEFAULT_RULES_PATH)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"class_pairs": [], "named_pairs": [], "hazard_classes": {}, "disclaimer": ""}
    data.setdefault("class_pairs", [])
    data.setdefault("named_pairs", [])
    return data


def _names_of(item: Dict[str, Any]) -> List[str]:
    return [n for n in [item.get("name", ""), *(item.get("aliases") or [])] if n]


def _named_match(item: Dict[str, Any], keywords: Iterable[str]) -> bool:
    """具体物质对的匹配：短关键词（如「水」）只认完全相等，避免误伤。

    早前对「水」做子串匹配，会把「双氧水」当成水——金属钠 + 双氧水本来是
    氧化剂/遇水反应的类别对，却被贴成「金属钠遇水」的具体物质对，机理说错了。
    两个字符以上的关键词才做子串匹配（允许「稀盐酸」命中「盐酸」）。
    """
    names = [n.lower() for n in _names_of(item)]
    for keyword in keywords:
        key = keyword.lower()
        for name in names:
            if name == key:
                return True
            if len(key) >= 2 and (key in name or name in key):
                return True
    return False


def _pair_key(a: Dict[str, Any], b: Dict[str, Any]) -> Tuple[str, str]:
    ids = sorted([a.get("item_id") or a.get("name", ""), b.get("item_id") or b.get("name", "")])
    return ids[0], ids[1]


def check_incompatibility(
    items: List[Dict[str, Any]],
    rules: Optional[Dict[str, Any]] = None,
    *,
    storage_aware: bool = True,
) -> List[Dict[str, Any]]:
    """返回试剂两两之间的不相容警告，按严重度排序。

    `items` 来自 `LabInventory.items()`；`storage_aware=True` 时，登记了同一个
    `storage` 的两条试剂会被标注「同柜混存」——这是最容易出事、也最容易查的形态。
    """
    rules = rules if rules is not None else load_rules()
    warnings: Dict[Tuple[str, str], Dict[str, Any]] = {}

    def add_warning(a, b, severity, consequence, mechanism, advice, kind, extra=""):
        key = _pair_key(a, b)
        candidate = {
            "items": [a.get("name", ""), b.get("name", "")],
            "storage": sorted({str(a.get("storage") or ""), str(b.get("storage") or "")} - {""}),
            "same_storage": bool(a.get("storage")) and a.get("storage") == b.get("storage"),
            "severity": severity,
            "kind": kind,
            "consequence": consequence,
            "mechanism": mechanism,
            "advice": advice,
            "source": "configs/reagent_compatibility.json",
            "note": extra,
        }
        old = warnings.get(key)
        if old is None or SEVERITY_ORDER.get(severity, 9) < SEVERITY_ORDER.get(old["severity"], 9):
            warnings[key] = candidate
        elif old is not None and candidate["same_storage"] and not old["same_storage"]:
            old["same_storage"] = True

    # 1) 具体物质对优先
    for rule in rules.get("named_pairs", []):
        pairs = rule.get("items") or []
        if len(pairs) != 2:
            continue
        left = [it for it in items if _named_match(it, pairs[0])]
        right = [it for it in items if _named_match(it, pairs[1])]
        for a in left:
            for b in right:
                if a is b:
                    continue
                add_warning(a, b, rule.get("severity", "high"), rule.get("consequence", ""),
                            rule.get("mechanism", ""), rule.get("advice", ""), "named")

    # 2) 类别对兜底
    class_rules = {
        tuple(sorted(rule.get("classes") or [])): rule
        for rule in rules.get("class_pairs", [])
        if len(rule.get("classes") or []) == 2
    }
    for idx, a in enumerate(items):
        for b in items[idx + 1:]:
            key = tuple(sorted([a.get("hazard_class", ""), b.get("hazard_class", "")]))
            rule = class_rules.get(key)
            if not rule:
                continue
            severity = rule.get("severity", "low")
            extra = ""
            if storage_aware and a.get("storage") and a.get("storage") == b.get("storage"):
                extra = f"同柜混存（{a['storage']}），风险高于分柜存放"
                if severity == "low":
                    severity = "medium"
            add_warning(a, b, severity, rule.get("consequence", ""), rule.get("mechanism", ""),
                        rule.get("advice", ""), "class", extra)

    ordered = sorted(
        warnings.values(),
        key=lambda w: (SEVERITY_ORDER.get(w["severity"], 9), w["items"][0]),
    )
    return ordered


def summarize(warnings: List[Dict[str, Any]]) -> Dict[str, int]:
    counts = {"high": 0, "medium": 0, "low": 0}
    for w in warnings:
        counts[w.get("severity", "low")] = counts.get(w.get("severity", "low"), 0) + 1
    return counts


def render_console(warnings: List[Dict[str, Any]]) -> str:
    """命令行展示：每条警告一行标题 + 机理/处置。"""
    lines = [f"试剂相容性检查：{len(warnings)} 条提醒", ""]
    for idx, w in enumerate(warnings, 1):
        tag = SEVERITY_LABELS.get(w["severity"], w["severity"])
        loc = f"，同柜（{w['storage'][0]}）" if w.get("same_storage") and w.get("storage") else ""
        lines.append(f"{idx}. [{tag}]{loc} {' + '.join(w['items'])}")
        lines.append(f"   后果：{w.get('consequence', '')}")
        if w.get("mechanism"):
            lines.append(f"   机理：{w['mechanism']}")
        if w.get("advice"):
            lines.append(f"   处置：{w['advice']}")
    lines.append("")
    lines.append("提示：基于人工登记表与通用相容性表，不能替代 SDS 与现场评估。")
    return "\n".join(lines)


def render_markdown(warnings: List[Dict[str, Any]]) -> str:
    """把警告渲染成报告里的一节。没有警告时返回空串。"""
    if not warnings:
        return ""
    lines = ["", "## 试剂相容性检查（基于人工登记表）", ""]
    for idx, w in enumerate(warnings, 1):
        tag = SEVERITY_LABELS.get(w["severity"], w["severity"])
        loc = f"，同柜（{w['storage'][0]}）" if w.get("same_storage") and w.get("storage") else ""
        lines.append(
            f"{idx}. **{w['items'][0]} + {w['items'][1]}**（{tag}{loc}）：{w['consequence']}"
        )
        if w.get("mechanism"):
            lines.append(f"   - 机理：{w['mechanism']}")
        if w.get("advice"):
            lines.append(f"   - 处置：{w['advice']}")
        if w.get("note"):
            lines.append(f"   - 说明：{w['note']}")
    lines.append("")
    lines.append("> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，"
                 "不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。")
    return "\n".join(lines)
