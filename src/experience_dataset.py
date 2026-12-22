"""经验数据集：把「训练」变成任何 AI 都能读懂的经验包。

为什么需要这个模块
------------------
原来自进化的产物是三种模型专属的东西：`prompt_patch`（拼进 perception 提示词）、
`risk_type_notes`（易混淆说明）、`proposed_rules`（写进规则库）。这些载体都绑在
本项目的提示词模板和 Python 代码上，换一个 Agent 就得重新走一遍进化流程，
人工纠错积累的经验完全无法继承。

这里把同样的经验固化成两份与模型无关的产物：

1. `dataset/experience.json` —— 结构化经验包。任何 Agent（哪怕不是本项目的）
   读这一个文件就能拿到风险本体、判定规则、易混淆教训、硬负样本、试剂登记、
   相容性规则和标注索引；推理时直接注入上下文即可，**不需要微调**。
2. `dataset/sft_*.jsonl` —— 标准 chat messages 格式（只用 OpenAI 通用的
   role/content），任何模型都能拿来做指令微调或少样本示例。

两者由同一份源数据生成，不会漂移；`build()` 是唯一的生成入口。

划分纪律（最重要的一条）
------------------------
- 经验包只从 **dev + 人工纠错** 提炼；
- **test 集绝不进经验包**，只出现在 `eval_*.jsonl` 里当留出题。
否则「换模型后继承经验能涨多少」这个数字就是自欺欺人。
`build()` 结束时会做泄漏检查，发现 test 样本混进经验包直接抛异常。
"""

from __future__ import annotations

import csv
import re
import hashlib
import json
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASET_DIR = PROJECT_ROOT / "dataset"

#: 经验包格式版本。改结构必须升版本并写进 DATASET_CARD.md，
#: 否则外部 Agent 按旧 schema 解析会静默读到错字段。
SCHEMA_VERSION = "1.0"

#: 判定任务的定义。写死在数据集里，任何 Agent 读库就知道要答什么。
TASK_NAME = "risk_assessment"

RISK_LABELS: Dict[str, str] = {
    "normal": "正常",
    "ppe_missing": "PPE 缺失",
    "reagent_management": "试剂管理异常",
    "flammable_near_heat": "热源附近易燃物",
    "food_or_drink": "实验区饮食",
    "spill_or_obstruction": "洒漏或通道阻塞",
    "packaging_damage": "包装破损",
    "container_bulging": "容器鼓胀",
}

#: 等级语义。`normal` 是「无风险」而不是一个风险等级，这点必须写清楚，
#: 否则外部模型会把 normal 当成最低档风险，输出结构跟着走偏。
SEVERITY_SPEC: List[Dict[str, str]] = [
    {"code": "normal", "label": "无风险", "meaning": "画面里没有该风险，属正常合规场景"},
    {"code": "low", "label": "低", "meaning": "存在隐患但无即时危害，记录并提醒即可"},
    {"code": "medium", "label": "中", "meaning": "需要当日整改，未整改可能升级为事故"},
    {"code": "high", "label": "高", "meaning": "立即停止作业并处置，已有起火/中毒/灼伤条件"},
    {"code": "uncertain", "label": "证据不足", "meaning": "画面看不清或角度受限，不能判定"},
]

#: 单张图的判定口径。真实系统可以报多条，但标注是单标签，
#: 所以数据集的任务定义成「主要风险类型」，保证指标可算、可复现。
DECISION_RULES: List[str] = [
    "一张图只输出一个主要 risk_type；多条风险并存时取等级最高的一条。",
    "只有证据能在画面里指出来的才算风险；凭常识推测「可能在加热」不算。",
    "器材存放、空载设备、已断电热源、已立警示牌并有人清理的洒漏，都属 normal。",
    "看不清、被遮挡、角度不足时输出 uncertain，不要硬猜。",
    "severity 与 risk_type 必须自洽：risk_type=normal 时 severity 必须是 normal。",
]


# --------------------------------------------------------------------- 读取源


def _read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _load_labels(root: Path, split: str) -> List[Dict[str, Any]]:
    """读一份标注 CSV，补上 sample_id 之外的派生字段。"""
    path = root / "data" / f"web_labels_{split}.csv"
    if not path.exists():
        return []
    out: List[Dict[str, Any]] = []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            sid = (row.get("sample_id") or "").strip()
            if not sid:
                continue
            evidence = (row.get("evidence") or "").strip()
            out.append({
                "sample_id": sid,
                "split": split,
                "risk_type": (row.get("risk_type") or "").strip() or "normal",
                "severity": (row.get("severity") or "").strip() or "normal",
                "evidence": evidence,
                "location": (row.get("location") or "").strip() or "全画面",
                "file_path": (row.get("file_path") or "").strip(),
                "notes": (row.get("notes") or "").strip(),
                "source": "web_photo" if sid.startswith("web_") else "synth",
                # 标注里带「易混淆」前缀的，是专门用来压误报的对抗样本
                "confusable": ("易混淆" in evidence) or ("容易被误判" in evidence),
            })
    return out


def _load_cases(root: Path) -> List[Dict[str, Any]]:
    """读人工纠错记录。字段缺失的老记录补齐成空串，不让下游 KeyError。"""
    raw = _read_json(root / "memory" / "cases.json", [])
    if not isinstance(raw, list):
        return []
    out: List[Dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        # r841: undo 撤回的复核准入 case 留 tombstone，但不再进经验包/纠错集。
        if item.get("withdrawn"):
            continue
        sid = (item.get("report_sample_id") or "").strip()
        if not sid:
            continue
        out.append({
            "case_id": item.get("case_id") or "",
            "sample_id": sid,
            "original_risk_type": (item.get("original_risk_type") or "").strip(),
            "correct_risk_type": (item.get("correct_risk_type") or "").strip(),
            "note": (item.get("note") or "").strip(),
            "reviewer": item.get("reviewer") or "",
            "created_at": item.get("created_at") or "",
            "strategy_version": item.get("strategy_version") or "",
            "input_path": (item.get("input_path") or "").strip(),
        })
    return out


def _load_rules(root: Path) -> List[Dict[str, Any]]:
    raw = _read_json(root / "rules" / "lab_safety_rules.json", [])
    return raw if isinstance(raw, list) else (raw.get("rules") or [])


def _load_inventory(root: Path) -> List[Dict[str, Any]]:
    return _read_json(root / "memory" / "lab_inventory.json", {}).get("items", []) or []


def _load_compat(root: Path) -> Dict[str, Any]:
    raw = _read_json(root / "configs" / "reagent_compatibility.json", {})
    return {
        "hazard_classes": raw.get("hazard_classes", {}) or {},
        "class_pairs": raw.get("class_pairs", []) or [],
        "named_pairs": raw.get("named_pairs", []) or [],
        "disclaimer": raw.get("disclaimer", "") or "",
    }


# ------------------------------------------------------- 从纠错里提炼可迁移教训


def _clip(text: Any, limit: int = 120) -> str:
    text = "" if text is None else str(text).strip()
    return text if len(text) <= limit else text[:limit] + "…"


# 标注过程自述的特征词：这些句子描述的是「这张图是怎么造的」，
# 不是「画面里看得见什么」。对模型没有增量信息，反而会污染正向锚点。
_ANNOTATION_META_MARKERS = (
    "本意是生成",
    "实际画面中",
    "人工按",
    "标注为",
    "属于标注",
    "这类低可见度样本",
    "合成",
    "生成「",
)


def _is_visual_evidence(text: str) -> bool:
    """判断一条 evidence 是不是在描述画面本身，而不是标注过程。

    正向锚点必须是「看得见的东西」，否则模型学到的是造数据流水线，
    换一批真实拍摄的照片就完全失效。
    """
    return not any(marker in text for marker in _ANNOTATION_META_MARKERS)


def build_confusion_lessons(
    labels_by_id: Dict[str, Dict[str, Any]],
    cases: Iterable[Dict[str, Any]],
    rules: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """把 55 条人工纠错压成「换模型也能直接照做」的教训。

    两类教训，价值不同：

    - **误报（corrected=normal）**：模型报了 X，实际合规。这是最有价值的一类，
      因为它直接告诉我们「哪些画面长得像 X 但不是」。共 35 条，占 64%。
    - **改判（corrected≠original 且都不是 normal）**：报错了类型，需要讲清区分点。

    `original == correct` 的记录视为「人工复核确认」，单独归类，不当教训用。

    每条教训必须带**具体画面特征**（`avoid_when` / `evidence`），不能只说
    「看到类似画面不要报 X」——那样的建议对任何模型都没有增量信息。
    同时给出 `report_when`（什么才算真的风险），让教训两个方向都可用。
    """
    by_type: Dict[str, Dict[str, Any]] = {}
    for rule in rules or []:
        by_type.setdefault(rule.get("risk_type", ""), rule)

    grouped: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for case in cases:
        original = case["original_risk_type"]
        correct = case["correct_risk_type"]
        if not original or not correct:
            continue
        grouped.setdefault((original, correct), []).append(case)

    lessons: List[Dict[str, Any]] = []
    for (original, correct), group in sorted(
        grouped.items(), key=lambda kv: -len(kv[1])
    ):
        evidences: List[str] = []
        samples: List[str] = []
        for case in group:
            label = labels_by_id.get(case["sample_id"])
            samples.append(case["sample_id"])
            if label and label["evidence"] and label["evidence"] not in evidences:
                # 去掉「【易混淆】」前缀，它只是标注内部记号，对模型没意义
                text = label["evidence"].replace("【易混淆】", "").strip()
                if text and text not in evidences:
                    evidences.append(_clip(text, 150))

        # R11-EVAL-01：改判类教训的「什么时候才真算」应取正确类型的规则（不是被改判错的类型）
        rule = by_type.get(correct if (original != correct and correct != "normal") else original, {})
        report_when = _clip(rule.get("scope") or rule.get("description") or "", 200)

        if original == correct:
            kind = "confirmed"
            headline = f"人工复核确认：报 {original} 是正确的"
            advice = "同类画面维持该判定，不要因为保守而降级为 normal。"
            avoid_when: List[str] = []
            correct_evidence: List[str] = []
        elif correct == "normal":
            kind = "false_positive"
            headline = (
                f"误报模式：这 {len(group)} 例画面看起来像"
                f"「{RISK_LABELS.get(original, original)}」，人工判定为正常"
            )
            advice = (
                f"下列画面特征出现时不要报 {original}。"
                "共同点是：风险对象要么不存在，要么已被处置/已合规标识。"
            )
            avoid_when = evidences[:6]
            correct_evidence = []
        else:
            kind = "misclassification"
            headline = (
                f"改判模式：曾被判为「{RISK_LABELS.get(original, original)}」，"
                f"实际应为「{RISK_LABELS.get(correct, correct)}」"
            )
            advice = (
                f"这类画面应报 {correct} 而不是 {original}；"
                "判断时以画面里真正构成危害的对象为准，不要被次要线索带走。"
            )
            # R11-EVAL-01：改判证据是「应报 correct」的画面依据，不能印在「这些画面不要报风险」下
            avoid_when = []
            correct_evidence = evidences[:4]

        lessons.append({
            "lesson_id": f"L-{original}-to-{correct}",
            "kind": kind,
            "original_risk_type": original,
            "correct_risk_type": correct,
            "support": len(group),
            "headline": headline,
            "advice": advice,
            "avoid_when": avoid_when,
            "correct_evidence": correct_evidence if kind == "misclassification" else [],
            "report_when": report_when if kind != "confirmed" else "",
            "evidence": evidences[:6],
            "sample_ids": samples[:12],
        })
    lessons.sort(key=lambda item: (item["kind"] != "false_positive", -item["support"]))
    return lessons


def build_hard_negatives(labels: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """dev 集里所有 normal 的对抗样本，单独列成「别报」清单。

    这些是专门合成/挑选出来压误报的画面（洗瓶像饮料杯、窗光像洒漏……）。
    和上面的 `false_positive` 教训有重叠，但这一份不依赖纠错记录，
    即使某张图从没被纠错过，只要标了 normal 也会进来。
    """
    out: List[Dict[str, Any]] = []
    for label in labels:
        if label["risk_type"] != "normal":
            continue
        out.append({
            "sample_id": label["sample_id"],
            "file_path": label["file_path"],
            "why_not_a_risk": _clip(label["evidence"], 160),
            "confusable": label["confusable"],
        })
    return out


def build_positive_anchors(labels: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """dev 集里每个「真的算风险」的类型，收集具体画面特征。

    为什么需要这一节：经验包原本只有「别报」清单，结构上压制:确认 ≈ 35:12，
    导致模型被推向多数类 normal——实测 Δ(预测 normal 比例) 与 Δacc 的
    相关系数达 0.684，说明部分「提升」只是多数类漂移，在安全场景里是危险方向。

    这一节给的是**具体的、看得见的风险画面**（如「电炉发红，紧邻纸箱和
    散落纸张」），而不是规则里空泛的范围界定（如「化学试剂柜、实验台试剂区」）。
    有了正向锚点，模型才知道什么时候该报，而不是只会往 normal 收缩。
    """
    by_type: Dict[str, List[Dict[str, Any]]] = {}
    for label in labels:
        risk_type = label["risk_type"]
        if risk_type == "normal":
            continue
        by_type.setdefault(risk_type, []).append(label)

    anchors: List[Dict[str, Any]] = []
    for risk_type, items in sorted(by_type.items(), key=lambda kv: -len(kv[1])):
        examples: List[str] = []
        for label in items:
            text = (label["evidence"] or "").replace("【易混淆】", "").strip()
            # 只收「看得见的东西」；标注过程自述对模型没用
            if not text or not _is_visual_evidence(text) or text in examples:
                continue
            examples.append(_clip(text, 150))
        anchors.append({
            "risk_type": risk_type,
            "label": RISK_LABELS.get(risk_type, risk_type),
            "support": len(items),
            "severity": items[0]["severity"],
            "examples": examples[:5],
            "sample_ids": [item["sample_id"] for item in items][:12],
        })
    return anchors


# --------------------------------------------------------------- 经验包本体


def build_ontology(rules: List[Dict[str, Any]]) -> Dict[str, Any]:
    """风险本体：类型、等级、判定口径，以及每类对应的规则要点。"""
    by_type: Dict[str, List[Dict[str, Any]]] = {}
    for rule in rules:
        by_type.setdefault(rule.get("risk_type", ""), []).append(rule)

    risk_types: List[Dict[str, Any]] = []
    for code, label in RISK_LABELS.items():
        entry: Dict[str, Any] = {"code": code, "label": label}
        if code == "normal":
            entry["definition"] = "画面内不存在下列任何一类风险，属正常合规场景。"
            entry["typical_false_positives"] = []
        else:
            related = by_type.get(code, [])
            entry["definition"] = (
                _clip(related[0].get("description", ""), 220) if related else ""
            )
            fps: List[str] = []
            for rule in related:
                for item in rule.get("typical_false_positives") or []:
                    if item not in fps:
                        fps.append(item)
            entry["typical_false_positives"] = fps[:6]
            entry["rule_ids"] = [r.get("rule_id") for r in related if r.get("rule_id")]
        risk_types.append(entry)
    return {
        "task": TASK_NAME,
        "risk_types": risk_types,
        "severities": SEVERITY_SPEC,
        "decision_rules": DECISION_RULES,
        "answer_format": {
            "risk_type": "从 risk_types[].code 里选一个",
            "severity": "从 severities[].code 里选一个，且与 risk_type 自洽",
            "evidence": "画面里看得见的具体依据，一句话",
            "location": "风险所在位置，如 台面/地面/人物头部/通风橱",
        },
    }


def render_prompt_block(experience: Dict[str, Any], compact: bool = True) -> str:
    """把经验包渲染成一段可直接粘进任何模型上下文的文本。

    这是「换 Agent 不用重训」的关键：外部 Agent 只要把这段文字塞进
    system prompt，就等于继承了本项目全部人工纠错经验。
    """
    onto = experience.get("ontology") or {}
    lines: List[str] = ["【实验室安全经验包】"]

    lines.append("\n## 一、风险类型（risk_type 只能从这里选）")
    for item in onto.get("risk_types", []):
        lines.append(f"- {item['code']}（{item['label']}）：{item.get('definition', '')}")

    lines.append("\n## 二、等级（severity）")
    for item in onto.get("severities", []):
        lines.append(f"- {item['code']}（{item['label']}）：{item['meaning']}")

    lines.append("\n## 三、判定口径")
    for i, rule in enumerate(onto.get("decision_rules", []), 1):
        lines.append(f"{i}. {rule}")

    lessons = experience.get("confusion_lessons") or []
    if lessons:
        lines.append("\n## 四、人工纠错得到的教训（必须遵守）")
        limit = 8 if compact else len(lessons)
        for lesson in lessons[:limit]:
            lines.append(f"\n### {lesson['headline']}（{lesson['support']} 例）")
            lines.append(f"{lesson['advice']}")
            if lesson.get("avoid_when"):
                lines.append("**这些画面不要报风险**：")
                for text in lesson["avoid_when"][:4 if compact else 8]:
                    lines.append(f"  - {text}")
            if lesson.get("correct_evidence"):
                lines.append(f"**应报 {lesson.get('correct_risk_type')} 的画面依据**：")
                for text in lesson["correct_evidence"][:4 if compact else 8]:
                    lines.append(f"  - {text}")
            if lesson.get("report_when"):
                lines.append(f"**什么时候才真的算**：{lesson['report_when']}")

    negatives = experience.get("hard_negatives") or []
    confusable = [n for n in negatives if n.get("confusable")]
    if confusable:
        lines.append("\n## 五、容易被误报为风险、但实际正常的画面")
        limit = 4 if compact else len(confusable)
        for item in confusable[:limit]:
            lines.append(f"- {item['why_not_a_risk']}")

    anchors = experience.get("positive_anchors") or []
    if anchors:
        lines.append("\n## 六、什么画面才真的算风险（正向锚点）")
        lines.append("下面是各类风险**真实出现时**的画面特征。"
                     "判定时先看这些特征在不在，再决定报不报，不要一上来就往 normal 收缩。")
        for anchor in anchors:
            lines.append(
                f"\n### {anchor['risk_type']}（{anchor['label']}，"
                f"{anchor['severity']}，{anchor['support']} 例）"
            )
            for text in anchor["examples"][:3 if compact else 5]:
                lines.append(f"  - {text}")

    inventory = experience.get("inventory") or []
    if inventory:
        lines.append("\n## 七、已登记的试剂/物品（用登记名，不要只凭容器外观判断）")
        for item in inventory:
            aliases = "/".join(item.get("aliases") or [])
            lines.append(
                f"- {item.get('name')}（{item.get('hazard_class')}，{item.get('storage')}）"
                f"{'，别名 ' + aliases if aliases else ''}"
            )

    compat = experience.get("compatibility") or {}
    pairs = compat.get("named_pairs") or []
    if pairs:
        lines.append("\n## 八、禁止混放的物质对")
        for pair in pairs[:6]:
            names = " + ".join("/".join(group) for group in pair.get("items", []))
            lines.append(f"- {names}（{pair.get('severity')}）：{pair.get('consequence')}")

    lines.append("\n## 输出")
    lines.append(
        '只输出 JSON：{"risk_type": "...", "severity": "...", '
        '"evidence": "...", "location": "..."}'
    )
    return "\n".join(lines)


def build_experience(root: Optional[Path] = None) -> Dict[str, Any]:
    """构建经验包（不含 test 集，防止泄漏）。"""
    root = Path(root or PROJECT_ROOT)
    dev = _load_labels(root, "dev")
    cases = _load_cases(root)
    rules = _load_rules(root)
    labels_by_id = {item["sample_id"]: item for item in dev}

    lessons = build_confusion_lessons(labels_by_id, cases, rules)
    negatives = build_hard_negatives(dev)
    anchors = build_positive_anchors(dev)
    inventory = _load_inventory(root)
    compat = _load_compat(root)

    experience: Dict[str, Any] = {
        "meta": {
            "schema_version": SCHEMA_VERSION,
            "name": "高校实验室安全经验包",
            "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "task": TASK_NAME,
            "usage": (
                "把 prompt_block 字段的内容放进 system prompt，"
                "然后把图片和「请判断主要风险类型」一起发给模型，"
                "模型按 ontology.answer_format 返回 JSON。"
                "不需要微调，也不需要本项目代码。"
            ),
            "splits": {
                "experience_from": ["dev", "memory/cases.json"],
                "eval_holdout": ["test"],
                "note": "test 集不进经验包，只用于衡量继承效果。",
            },
            "source_counts": {
                "dev_labels": len(dev),
                "correction_cases": len(cases),
                "rules": len(rules),
                "inventory": len(inventory),
                "lessons": len(lessons),
                "hard_negatives": len(negatives),
                "positive_anchors": len(anchors),
            },
            "measured_effect": {
                "summary": (
                    "在本仓库 43 张 test 图上，经验包相对「只给六类风险定义」的"
                    "平均增益是 +0.012 acc（0.5 张图），在噪声内。"
                    "零样本 → 只给定义 的增益是 +0.035（1.5 张图）。"
                ),
                "what_actually_helps": "告诉模型六类风险分别是什么，不是继承人工纠错经验。",
                "n_models": 4,
                "n_test_images": 43,
                "mean_delta_acc_vs_ontology_only": 0.012,
                "mean_delta_acc_vs_zero_shot": 0.047,
                "min_detectable_delta_acc": 0.14,
                "power_at_n43": 0.015,
                "needed_n_for_80pct_power": 1000,
                "verdict": "无法证明经验包有效；也未能证明无效（效应量低于可检出门槛）。",
                "report": "docs/EXPERIENCE_LADDER_REPORT.md",
                "caveat": (
                    "不要把这个经验包的价值理解为「提升准确率」。它的价值在于："
                    "人类可读、不绑模型、可测量、换 Agent 时能直接搬走。"
                ),
            },
        },
        "ontology": build_ontology(rules),
        "rules": rules,
        "confusion_lessons": lessons,
        "hard_negatives": negatives,
        "positive_anchors": anchors,
        "inventory": inventory,
        "compatibility": compat,
        "labels_index": [
            {
                "sample_id": item["sample_id"],
                "file_path": item["file_path"],
                "risk_type": item["risk_type"],
                "severity": item["severity"],
                "evidence": item["evidence"],
                "confusable": item["confusable"],
                "source": item["source"],
            }
            for item in dev
        ],
    }
    experience["prompt_block"] = render_prompt_block(experience, compact=True)
    experience["prompt_block_full"] = render_prompt_block(experience, compact=False)
    return experience


# --------------------------------------------------------- JSONL：可微调可少样本

_SYSTEM_ZERO_SHOT = (
    "你是高校实验室安全场景判定 Agent。"
    "根据图片判断主要风险类型，只输出 JSON，不要解释。"
)

_USER_TEMPLATE = (
    "图片：{path}\n"
    "请判断这张图的主要风险类型（risk_type）、等级（severity）、"
    "画面依据（evidence）和位置（location）。\n"
    "risk_type 只能从以下选一个：{risk_types}。\n"
    "risk_type 为 normal 时 severity 必须是 normal。只输出 JSON。"
)


def _gold_answer(label: Dict[str, Any]) -> Dict[str, str]:
    return {
        "risk_type": label["risk_type"],
        "severity": label["severity"],
        "evidence": label["evidence"],
        "location": label["location"],
    }


def _record(
    record_id: str,
    label: Dict[str, Any],
    system_prompt: str,
    with_answer: bool,
) -> Dict[str, Any]:
    """一条 chat 格式样本。只用 OpenAI 通用的 role/content，任何框架都能读。"""
    risk_types = ", ".join(RISK_LABELS.keys())
    user_text = _USER_TEMPLATE.format(path=label["file_path"], risk_types=risk_types)
    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_text},
    ]
    record: Dict[str, Any] = {
        "id": record_id,
        "task": TASK_NAME,
        "split": label["split"],
        "image": label["file_path"],
        "gold": _gold_answer(label),
        "messages": messages,
    }
    if with_answer:
        messages.append({
            "role": "assistant",
            "content": json.dumps(_gold_answer(label), ensure_ascii=False),
        })
    record["source"] = label["source"]
    record["confusable"] = label["confusable"]
    return record


def build_sft_records(
    experience: Dict[str, Any], dev: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """训练样本：dev 41 张，system 里带紧凑经验包。

    带经验包是刻意的——微调时模型学的是「读懂经验包 + 看图判定」，
    换模型后把同一个经验包塞进上下文就能用，不必再微调。
    """
    system = _SYSTEM_ZERO_SHOT + "\n\n" + experience["prompt_block"]
    return [
        _record(f"sft_dev_{i:03d}", label, system, with_answer=True)
        for i, label in enumerate(dev, 1)
    ]


def build_eval_records(test: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """留出题：test 43 张。返回 (零样本版, 带经验版)，答案都在 gold 里，不在 messages 里。"""
    zero = [
        _record(f"eval_test_zs_{i:03d}", label, _SYSTEM_ZERO_SHOT, with_answer=False)
        for i, label in enumerate(test, 1)
    ]
    return zero, test


def _resolve_case_image(input_path: str, sample_id: str) -> str:
    """R12-EVAL-05：落到仓库相对路径；旧机器的绝对路径失效时回退 data/synth/<sample_id>.jpg。"""
    candidates: List[Path] = []
    if input_path:
        candidates.append(Path(input_path))
    sid = (sample_id or "").strip()
    if sid:
        candidates.append(PROJECT_ROOT / "data" / "synth" / f"{sid}.jpg")
        candidates.append(PROJECT_ROOT / "data" / "synth" / f"{sid}.png")
    if input_path:
        # R14-CORE-02：web_raw 等其它目录的历史路径迁移后按 basename 回退（如 data/web_raw/10187132.jpg）
        _base = Path(input_path).name
        if _base:
            candidates.append(PROJECT_ROOT / "data" / "web_raw" / _base)
            candidates.append(PROJECT_ROOT / "data" / "synth" / _base)
    for cand in candidates:
        try:
            if cand.is_file():
                try:
                    return cand.resolve().relative_to(PROJECT_ROOT).as_posix()
                except ValueError:
                    return str(cand)
        except OSError:
            continue
    return ""


def build_correction_records(cases: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """纠错样本：把「系统错判 → 人工纠正」也做成可微调样本。

    这类样本教的是「看到什么该改口」，比单纯的标注更能传递判断边界。
    缺原始画面的老记录仍然保留 gold，但标 `image_available=false`，
    训练时可以选择跳过，避免喂进空图。
    """
    out: List[Dict[str, Any]] = []
    for i, case in enumerate(cases, 1):
        input_path = _resolve_case_image(
            (case.get("input_path") or "").strip(), str(case.get("sample_id") or ""))
        try:
            image_available = bool(input_path) and (PROJECT_ROOT / input_path).is_file()
        except OSError:
            image_available = False
        out.append({
            "id": f"correction_{i:03d}",
            "task": "correction",
            "case_id": case["case_id"],
            "sample_id": case["sample_id"],
            "input_path": input_path,
            "image_available": image_available,
            "system_prediction": case["original_risk_type"],
            "human_correction": case["correct_risk_type"],
            "note": case["note"],
            "reviewer": case["reviewer"],
            "created_at": case["created_at"],
            "strategy_version": case["strategy_version"],
            "kind": (
                "confirmed" if case["original_risk_type"] == case["correct_risk_type"]
                else ("false_positive" if case["correct_risk_type"] == "normal"
                      else "misclassification")
            ),
        })
    return out


# ------------------------------------------------------------------ 落盘与自检


def _write_jsonl(path: Path, records: Iterable[Dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            count += 1
    return count


def _sha256(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    except OSError:
        return ""


def _count_jsonl(path: Path) -> int:
    try:
        with path.open(encoding="utf-8") as fh:
            return sum(1 for line in fh if line.strip())
    except OSError:
        return 0


def _write_manifest(root: Path, experience: Dict[str, Any], dev: List[Dict[str, Any]],
                    test: List[Dict[str, Any]], overlap: set,
                    counts: Dict[str, int]) -> Dict[str, Any]:
    """按当前落盘文件重算 dataset/manifest.json；build 与 record_correction 共用。"""
    out_dir = root / "dataset"
    names = ("experience.json", "experience_prompt.md", "sft_dev.jsonl",
             "eval_test.jsonl", "corrections.jsonl")
    for name in names:
        if not (out_dir / name).exists():
            raise FileNotFoundError(f"manifest 不能生成：缺 {out_dir / name}")

    def _file_info(name: str, desc: str, records: int) -> Dict[str, Any]:
        path = out_dir / name
        return {
            "records": records,
            "bytes": path.stat().st_size,
            "sha256": _sha256(path),
            "desc": desc,
        }

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "built_at": experience["meta"]["built_at"],
        "task": TASK_NAME,
        "files": {
            "experience.json": _file_info(
                "experience.json", "结构化经验包，推理时可直接注入，无需微调", 1
            ),
            "experience_prompt.md": _file_info(
                "experience_prompt.md",
                "经验包的纯文本版，任何 Agent 都能直接粘进 system prompt",
                1,
            ),
            "sft_dev.jsonl": _file_info(
                "sft_dev.jsonl",
                f"dev {len(dev)} 张的 chat messages 训练样本（system 内含经验包）",
                counts["sft_dev.jsonl"],
            ),
            "eval_test.jsonl": _file_info(
                "eval_test.jsonl",
                f"test {len(test)} 张留出题，无答案；gold 在 gold 字段",
                counts["eval_test.jsonl"],
            ),
            "corrections.jsonl": _file_info(
                "corrections.jsonl",
                f"{counts['corrections.jsonl']} 条人工纠错的机读版，可做偏好/纠错微调",
                counts["corrections.jsonl"],
            ),
        },
        "splits": {
            "dev": len(dev),
            "test": len(test),
            "disjoint": not overlap,
        },
        "counts": experience["meta"]["source_counts"],
        "sources": {
            "web_labels_dev.csv": _sha256(root / "data" / "web_labels_dev.csv"),
            "web_labels_test.csv": _sha256(root / "data" / "web_labels_test.csv"),
            "cases.json": _sha256(root / "memory" / "cases.json"),
            "lab_safety_rules.json": _sha256(root / "rules" / "lab_safety_rules.json"),
            "lab_inventory.json": _sha256(root / "memory" / "lab_inventory.json"),
            "reagent_compatibility.json": _sha256(root / "configs" / "reagent_compatibility.json"),
        },
        "no_leakage_check": "passed",
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return manifest


def check_no_leakage(experience: Dict[str, Any], test_ids: set) -> None:
    """泄漏检查：test 样本 id 绝不能出现在经验包任何位置。

    这是整个数据集可信度的底线。一旦泄漏，「换模型继承经验涨了多少」
    就变成了「模型背下了答案」，指标再漂亮也没意义。
    """
    blob = json.dumps(experience, ensure_ascii=False)
    # R3-EXP-05：按标识符边界匹配（dev id 以 test id 为前缀不再误报）
    leaked = sorted(
        sid for sid in test_ids if sid and re.search(r"(?<![A-Za-z0-9_])" + re.escape(sid) + r"(?![A-Za-z0-9_])", blob)
    )
    if leaked:
        raise RuntimeError(
            f"经验包泄漏了 {len(leaked)} 个 test 样本：{leaked[:5]}…"
            "请检查 dev/test 划分或纠错记录来源。"
        )


def build(root: Optional[Path] = None, verbose: bool = True) -> Dict[str, Any]:
    """生成整套数据集，返回汇总。幂等，可重复调用。"""
    root = Path(root or PROJECT_ROOT)
    out_dir = root / "dataset"
    out_dir.mkdir(parents=True, exist_ok=True)

    dev = _load_labels(root, "dev")
    test = _load_labels(root, "test")
    cases = _load_cases(root)

    dev_ids = {item["sample_id"] for item in dev}
    test_ids = {item["sample_id"] for item in test}
    overlap = dev_ids & test_ids
    if overlap:
        raise RuntimeError(f"dev/test 划分重叠：{sorted(overlap)[:5]}…")

    experience = build_experience(root)
    check_no_leakage(experience, test_ids)

    (out_dir / "experience.json").write_text(
        json.dumps(experience, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    # 单独存一份纯文本，方便没有 JSON 解析能力的 Agent 直接读
    (out_dir / "experience_prompt.md").write_text(
        experience["prompt_block_full"] + "\n", encoding="utf-8"
    )

    sft = build_sft_records(experience, dev)
    eval_zero, _ = build_eval_records(test)
    corrections = build_correction_records(cases)

    counts = {
        "sft_dev.jsonl": _write_jsonl(out_dir / "sft_dev.jsonl", sft),
        "eval_test.jsonl": _write_jsonl(out_dir / "eval_test.jsonl", eval_zero),
        "corrections.jsonl": _write_jsonl(out_dir / "corrections.jsonl", corrections),
    }

    manifest = _write_manifest(root, experience, dev, test, overlap, counts)

    if verbose:
        print(f"数据集已生成：{out_dir}")
        for name, n in counts.items():
            print(f"  - {name}: {n} 条")
        print(f"  - experience.json / experience_prompt.md / manifest.json")
        print(f"  经验包：教训 {manifest['counts']['lessons']} 条、"
              f"硬负样本 {manifest['counts']['hard_negatives']} 条、"
              f"规则 {manifest['counts']['rules']} 条")
        print(f"  泄漏检查：通过（test {len(test)} 条未进入经验包）")
    return manifest

def record_correction(root: Optional[Path] = None) -> Dict[str, Any]:
    """人工纠错后调用：把新纠错并进数据集。

    重写 experience/prompt/sft/corrections/eval_test，并按当前落盘重算 manifest
    （不重跑整套，快且不易出错）。
    返回汇总，供 CLI / Web 反馈接口回显。
    """
    root = Path(root or PROJECT_ROOT)
    out_dir = root / "dataset"
    out_dir.mkdir(parents=True, exist_ok=True)

    cases = _load_cases(root)
    experience = build_experience(root)
    dev = _load_labels(root, "dev")
    test = _load_labels(root, "test")
    test_ids = {item["sample_id"] for item in test}
    check_no_leakage(experience, test_ids)

    (out_dir / "experience.json").write_text(
        json.dumps(experience, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (out_dir / "experience_prompt.md").write_text(
        experience["prompt_block_full"] + "\n", encoding="utf-8"
    )
    n_corr = _write_jsonl(out_dir / "corrections.jsonl", build_correction_records(cases))
    n_sft = _write_jsonl(
        out_dir / "sft_dev.jsonl",
        build_sft_records(experience, dev),
    )
    eval_zero, _ = build_eval_records(test)
    n_eval = _write_jsonl(out_dir / "eval_test.jsonl", eval_zero)
    counts = {
        "sft_dev.jsonl": n_sft,
        "eval_test.jsonl": n_eval,
        "corrections.jsonl": n_corr,
    }
    overlap = {item["sample_id"] for item in dev} & test_ids
    _write_manifest(root, experience, dev, test, overlap, counts)
    return {
        "dataset_dir": str(out_dir),
        "corrections": n_corr,
        "sft": n_sft,
        "lessons": len(experience["confusion_lessons"]),
        "hard_negatives": len(experience["hard_negatives"]),
        "built_at": experience["meta"]["built_at"],
    }


def summary(root: Optional[Path] = None) -> str:
    """给 CLI `dataset` 子命令看的概况。"""
    root = Path(root or PROJECT_ROOT)
    manifest_path = root / "dataset" / "manifest.json"
    if not manifest_path.exists():
        return "数据集尚未生成。执行：python src/main.py dataset --build"
    manifest = _read_json(manifest_path, {})
    counts = manifest.get("counts", {})
    lines = [
        "【经验数据集】dataset/",
        f"- schema {manifest.get('schema_version')}｜构建于 {manifest.get('built_at')}",
        f"- dev {manifest.get('splits', {}).get('dev')} 张 / "
        f"test {manifest.get('splits', {}).get('test')} 张｜"
        f"不重叠 {manifest.get('splits', {}).get('disjoint')}",
        f"- 经验包：教训 {counts.get('lessons')} 条、硬负样本 {counts.get('hard_negatives')} 条、"
        f"规则 {counts.get('rules')} 条、纠错 {counts.get('correction_cases')} 条",
        "- 文件：experience.json（结构化）、experience_prompt.md（纯文本）、"
        "sft_dev.jsonl（训练）、eval_test.jsonl（留出）、corrections.jsonl（纠错）",
        f"- 泄漏检查：{manifest.get('no_leakage_check')}",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    build()
