"""自进化模块（人工确认式）。

完整闭环：
    人工纠错 -> 案例入库 -> 聚合分析 -> 策略进化 Agent 提出修改方案
    -> 生成策略草案 -> 组员确认晋升 -> 效果复测 -> 必要时回退

进化方案有三种载体（对应课题要求的“提示词、规则或案例记忆”）：
    1. 提示词补丁（prompt_patch）——改感知提示词
    2. 易混淆说明（risk_type_notes）——把误判对变成显式约束
    3. 新增规则（proposed_rules）——晋升时写入规则库

与旧版的区别：
- 旧版每次纠错都追加同一句固定话术，版本号一律 v0.2 会互相覆盖。
- 新版由 Agent 基于案例聚合结果提出具体方案，版本号按 versions/ 目录递增，
  且 change_log 里保留“为什么这么改”的证据。
"""

import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

VERSION_RE = re.compile(r"^strategy_v(\d+)\.(\d+)\.json$")

EVOLUTION_SYSTEM = (
    "你是实验室安全系统的策略进化专家。你的任务是根据人工纠错记录，"
    "提出对系统提示词、规则库或案例说明的具体修改方案，使系统不再犯同类错误。"
    "要求修改必须具体、可执行、可验证；不要输出空泛建议。只输出 JSON。"
)

EVOLUTION_PROMPT = """下面是最近的人工纠错聚合结果：

{cases_json}

当前系统已定义的风险类型：
{risk_types}

当前已有的易混淆说明：
{existing_notes}

请提出具体的改进方案，输出 JSON，字段如下：
{{
  "diagnosis": "用 2~3 句话说明这批纠错暴露出的系统性问题",
  "risk_type_notes": {{"误判对或风险类型": "要写进提示词的易混淆说明"}},
  "prompt_patch": "追加到感知提示词末尾的补充要求（3~6 条，用换行分隔，每条以 - 开头）",
  "proposed_rules": [
    {{
      "rule_id": "R-XXX-01",
      "risk_type": "必须是上面已定义的风险类型之一",
      "title": "规则标题",
      "description": "判定依据",
      "keywords": ["关键词"],
      "default_severity": "low|medium|high",
      "recommendation": "处理建议",
      "source": "依据来源；如不确定请写“待补充权威来源”"
    }}
  ]
}}

约束：
- 只针对确实存在重复误判的问题提方案；没有新问题的字段留空（空对象 / 空字符串 / 空数组）。
- proposed_rules 最多 2 条，且必须能通过数据判断，不要写抽象原则。
- 不要编造国家标准编号，来源不确定就写“待补充权威来源”。
- `confusion_pairs` 里 `kind="miss"` 表示**漏报**（真值有风险、系统什么都没报），
  `kind="confusion"` 表示误报或类型混淆；`miss_count` 是漏报条数。
  漏报多时，prompt_patch 要给「什么证据一出现就必须报」的正向判据，
  不能只写“少报/不确定”这类会加剧漏报的要求。
"""


# ---------------------------------------------------------------- 案例记录


def record_feedback(
    project_root: Path,
    report_path: Path,
    original_risk_type: str,
    correct_risk_type: Optional[str],
    correct_severity: Optional[str],
    note: str,
    reviewer: str = "",
) -> Path:
    """把一次人工纠错写入 memory/cases.json。"""
    report = json.loads(report_path.read_text(encoding="utf-8"))
    target = next(
        (f for f in report.get("findings", []) if f.get("risk_type") == original_risk_type), {}
    )

    case = {
        "case_id": f"case_{int(time.time() * 1000)}",
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "report_sample_id": report.get("sample_id"),
        "input_path": report.get("input_path"),
        "strategy_version": report.get("strategy_version"),
        "original_risk_type": original_risk_type,
        "original_severity": target.get("severity"),
        "original_status": target.get("status"),
        "original_confidence": target.get("confidence"),
        "correct_risk_type": correct_risk_type,
        "correct_severity": correct_severity,
        "note": note,
        "reviewer": reviewer,
        # 标记来源：只有人工提交的案例才会被用作「感知提示」，
        # 系统自动生成的错例只用于统计与策略提案，避免教模型少报。
        "source": "manual",
        "annotated_by": reviewer or "界面纠错",
        "original_findings": report.get("findings", []),
    }

    memory_path = project_root / "memory" / "cases.json"
    memory_path.parent.mkdir(parents=True, exist_ok=True)
    cases = json.loads(memory_path.read_text(encoding="utf-8")) if memory_path.exists() else []
    cases.append(case)
    memory_path.write_text(json.dumps(cases, ensure_ascii=False, indent=2), encoding="utf-8")
    return memory_path


# ---------------------------------------------------------------- 聚合分析


def analyze_cases(project_root: Path) -> Dict[str, Any]:
    """把散落的纠错案例聚合成可执行的进化依据。"""
    memory_path = project_root / "memory" / "cases.json"
    cases: List[Dict[str, Any]] = []
    if memory_path.exists():
        try:
            cases = json.loads(memory_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            cases = []

    confusions: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    severity_fixes: List[Dict[str, Any]] = []
    false_positives = 0
    misses = 0
    informative = 0
    empty_spin = 0

    for case in cases:
        orig = case.get("original_risk_type") or "unknown"
        corrected = case.get("correct_risk_type")
        kind = case.get("kind") or ""
        if kind == "miss" or (orig == "normal" and corrected and corrected != "normal"):
            misses += 1
        has_correction = bool(corrected and corrected != orig) or bool(
            case.get("correct_severity")
            and case.get("original_severity")
            and case["correct_severity"] != case["original_severity"]
        )
        if has_correction:
            informative += 1
        else:
            # 「漏报但没有具体错判」的案例：original == correct，不含任何纠错信息。
            # 历史案例库 20 条里有 12 条是这种空转，早前被算进 total_cases，
            # 让进化依据看起来比实际厚。
            empty_spin += 1
        if corrected and corrected != orig:
            confusions.setdefault((orig, corrected), []).append(case)
            if corrected == "normal":
                false_positives += 1
        if case.get("correct_severity") and case.get("original_severity") \
                and case["correct_severity"] != case["original_severity"]:
            severity_fixes.append(case)

    rows = []
    for (orig, corrected), items in confusions.items():
        rows.append({
            "original": orig,
            "corrected": corrected,
            "count": len(items),
            "kind": "miss" if orig == "normal" else "confusion",
            "latest_note": items[-1].get("note", ""),
        })
    rows.sort(key=lambda r: r["count"], reverse=True)

    return {
        "total_cases": len(cases),
        "informative_cases": informative,
        "empty_spin_cases": empty_spin,
        "confusion_pairs": rows,
        "false_positive_count": false_positives,
        "miss_count": misses,
        "severity_fix_count": len(severity_fixes),
    }


# ---------------------------------------------------------------- 进化 Agent


class EvolutionAgent:
    """策略进化 Agent：根据纠错案例提出具体的提示词 / 规则修改方案。"""

    name = "策略进化 Agent"

    def __init__(self, strategy: Dict[str, Any], llm: Any = None):
        self.strategy = strategy
        self.llm = llm

    def propose(self, analysis: Dict[str, Any]) -> Dict[str, Any]:
        if self.llm is not None and not getattr(self.llm, "is_simulated", True):
            proposal = self._propose_with_llm(analysis)
            if proposal:
                proposal["source"] = "llm_agent"
                return proposal
            fallback = self._propose_rule_based(analysis)
            fallback["source"] = "rule_based_fallback（模型提案失败，已回退）"
            return fallback
        fallback = self._propose_rule_based(analysis)
        fallback["source"] = "rule_based_fallback（模拟模式未调用模型）"
        return fallback

    # -------------------------------------------------- 模型提案
    def _propose_with_llm(self, analysis: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        user = EVOLUTION_PROMPT.format(
            cases_json=json.dumps(analysis, ensure_ascii=False, indent=2),
            risk_types=json.dumps(self.strategy.get("risk_types", []), ensure_ascii=False),
            existing_notes=json.dumps(self.strategy.get("risk_type_notes", {}), ensure_ascii=False),
        )
        try:
            data = self.llm.complete_json(EVOLUTION_SYSTEM, user)
        except Exception:  # noqa: BLE001
            return None
        if not isinstance(data, dict):
            return None

        valid_types = set(self.strategy.get("risk_types", []))
        rules = [
            r for r in (data.get("proposed_rules") or [])
            if isinstance(r, dict) and r.get("risk_type") in valid_types
        ]
        return {
            "diagnosis": str(data.get("diagnosis") or ""),
            "risk_type_notes": {
                str(k): str(v) for k, v in (data.get("risk_type_notes") or {}).items()
            },
            "prompt_patch": str(data.get("prompt_patch") or ""),
            "proposed_rules": rules[:2],
        }

    # -------------------------------------------------- 确定性回退
    def _propose_rule_based(self, analysis: Dict[str, Any]) -> Dict[str, Any]:
        notes: Dict[str, str] = {}
        for row in analysis.get("confusion_pairs", []):
            orig, corrected, count = row["original"], row["corrected"], row["count"]
            key = f"{orig}↔{corrected}"
            basis = _clean_sentence(row.get("latest_note", ""))
            if row.get("kind") == "miss":
                notes[key] = (
                    f"已有 {count} 次漏报「{corrected}」。依据：{basis} "
                    f"画面里出现该类证据时必须明确报出，不能因为「看起来正常」就不报。"
                )
            elif corrected == "normal":
                notes[key] = (
                    f"已有 {count} 次把「{orig}」误报为风险（实际正常）。依据：{basis} "
                    f"证据不足时应输出 uncertain 而不是硬报风险。"
                )
            else:
                notes[key] = (
                    f"已有 {count} 次把「{orig}」误判为「{corrected}」，二者需明确区分。依据：{basis}"
                )

        diagnosis = (
            f"累计 {analysis.get('total_cases', 0)} 条纠错，其中误报 "
            f"{analysis.get('false_positive_count', 0)} 条、漏报 {analysis.get('miss_count', 0)} 条、"
            f"等级纠正 {analysis.get('severity_fix_count', 0)} 条，"
            f"识别出 {len(analysis.get('confusion_pairs', []))} 组重复误判模式。"
        )
        patch = (
            "- 逐条检查历史纠错中出现的易混淆说明，避免重复同类误判。\n"
            "- 画面存在遮挡、模糊、角度受限时，必须输出 severity=uncertain 并说明原因。\n"
            "- 证据描述必须具体到可见物体与位置，禁止使用“可能存在”这类无信息量的表述。"
        )
        return {"diagnosis": diagnosis, "risk_type_notes": notes,
                "prompt_patch": patch, "proposed_rules": []}


# ---------------------------------------------------------------- 版本管理


def _note_conflicts_with_ontology(
    key: str, text: str, risk_types: List[str]
) -> bool:
    """判断一条「易混淆说明」是否在削弱已定义的风险类型。

    典型翻车案例：第一轮进化给 `food_or_drink` 写了
    「检测到食物或饮料时，应考虑是否为正常操作」——但「实验区饮食」
    本身就是定义好的违规项，这条说明等于教模型放过它。
    """
    if "↔" in key:
        # 「A↔normal」是在总结误报，属于合法用法，不在这里拦。
        return False
    if key not in risk_types:
        return False
    weakening = ("属于正常", "视为正常", "正常操作", "可忽略", "无需处理", "不算风险", "不必报警")
    return any(word in text for word in weakening)


def list_versions(project_root: Path) -> List[str]:
    versions_dir = project_root / "versions"
    found = set()
    if versions_dir.exists():
        for path in versions_dir.glob("strategy_v*.json"):
            m = VERSION_RE.match(path.name)
            if m:
                found.add(f"v{m.group(1)}.{m.group(2)}")
    current = project_root / "configs" / "strategy_current.json"
    if current.exists():
        try:
            found.add(json.loads(current.read_text(encoding="utf-8")).get("version", ""))
        except json.JSONDecodeError:
            pass
    return sorted((v for v in found if v), key=_version_key)


def _version_key(version: str) -> Tuple[int, int]:
    m = re.match(r"v?(\d+)\.(\d+)", version or "")
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def _clean_sentence(text: str) -> str:
    """去掉句尾多余标点，避免拼接出“。。 ”。"""
    return str(text or "").strip().rstrip("。；;，, ")


def next_version(project_root: Path) -> str:
    existing = list_versions(project_root)
    if not existing:
        return "v0.2"
    major, minor = _version_key(existing[-1])
    return f"v{major}.{minor + 1}"


# ---------------------------------------------------------------- 策略生成


def propose_strategy_version(
    project_root: Path,
    current_strategy_path: Path,
    proposal_note: str,
    llm: Any = None,
) -> Path:
    """由策略进化 Agent 提案，生成一份有实质差异的新策略草案。"""
    strategy = json.loads(current_strategy_path.read_text(encoding="utf-8"))
    from_version = strategy.get("version", "v0.1")
    new_version = next_version(project_root)

    analysis = analyze_cases(project_root)
    agent = EvolutionAgent(strategy, llm=llm)
    proposal = agent.propose(analysis)

    changes: List[str] = []

    # 1) 易混淆说明（提示词上下文）
    #
    # 这里加了三道卫生规则，因为前两轮实测暴露出问题：
    # - 说明只增不减：v0.4 时已累积 10 条，每张图都注入，模型被塞满互相拉扯的约束；
    # - 有的说明方向是反的（例如给 ppe_missing 写「应立即报警」，
    #   与该轮「减少误报」的目标相反）；
    # - 还有把真违规说成可忽略的（food_or_drink「考虑是否为正常操作」），
    #   直接和风险定义打架。
    MAX_NOTES = 12
    notes: Dict[str, str] = dict(strategy.get("risk_type_notes") or {})
    rejected: List[str] = []
    added = 0
    for key, text in (proposal.get("risk_type_notes") or {}).items():
        text = (text or "").strip()
        if not text:
            continue
        if _note_conflicts_with_ontology(key, text, strategy.get("risk_types") or []):
            rejected.append(key)
            continue
        if key in notes:
            if notes[key] != text:
                notes[key] = text
                changes.append(f"更新易混淆说明：{key}")
            continue
        notes[key] = text
        added += 1
        changes.append(f"新增易混淆说明：{key}")

    if len(notes) > MAX_NOTES:
        trimmed = len(notes) - MAX_NOTES
        notes = dict(list(notes.items())[-MAX_NOTES:])
        changes.append(f"易混淆说明超过上限 {MAX_NOTES} 条，丢弃最早 {trimmed} 条")
    if rejected:
        changes.append(f"拒绝 {len(rejected)} 条与风险定义冲突的说明：{'、'.join(rejected)}")
    strategy["risk_type_notes"] = notes

    # 2) 提示词补丁：替换上一轮的进化块，避免提示词无限膨胀
    patch = (proposal.get("prompt_patch") or "").strip()
    header = f"【策略进化补充要求 {new_version}】"
    prompts = strategy.setdefault("prompts", {})
    if "perception" not in prompts:
        # 极旧版本可能没有 prompts 字段，回滚到这类版本时不能直接 KeyError
        from agents import DEFAULT_PERCEPTION_PROMPT

        prompts["perception"] = DEFAULT_PERCEPTION_PROMPT
    perception_prompt = prompts["perception"]
    marker = "【策略进化补充要求"
    if marker in perception_prompt:
        perception_prompt = perception_prompt[: perception_prompt.index(marker)].rstrip()
    if patch:
        prompts["perception"] = f"{perception_prompt}\n\n{header}\n{patch}"
        changes.append("更新感知提示词：写入本轮的补充要求")
    else:
        prompts["perception"] = perception_prompt

    # 3) 新增规则：先存进草案，晋升时才真正写进规则库
    proposed_rules = proposal.get("proposed_rules") or []
    if proposed_rules:
        strategy["proposed_rules"] = proposed_rules
        changes.append(f"提出 {len(proposed_rules)} 条新规则，将在晋升时写入规则库")

    if not changes:
        changes.append("本轮未发现新的重复误判模式，仅更新案例记忆")

    strategy["version"] = new_version
    strategy.setdefault("change_log", []).append({
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "from": from_version,
        "to": new_version,
        "proposal": proposal_note,
        "proposal_source": proposal.get("source", "unknown"),
        "diagnosis": proposal.get("diagnosis", ""),
        "changes": changes,
        "evidence": {
            "total_cases": analysis["total_cases"],
            "informative_cases": analysis.get("informative_cases", analysis["total_cases"]),
            "empty_spin_cases": analysis.get("empty_spin_cases", 0),
            "confusion_pairs": analysis["confusion_pairs"],
            "false_positive_count": analysis["false_positive_count"],
        },
        "status": "pending_human_confirmation",
    })

    versions_dir = project_root / "versions"
    versions_dir.mkdir(parents=True, exist_ok=True)
    out = versions_dir / f"strategy_{new_version}.json"
    out.write_text(json.dumps(strategy, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def promote_strategy(
    project_root: Path,
    version: str,
    approved_by: str = "",
    note: str = "",
    force: bool = False,
) -> Path:
    """把某个已确认的草案晋升为当前生效策略，并把新规则写入规则库。

    `approved_by` 记录「谁确认的」——课程要求是「经组员确认后更新系统」，
    没有这个名字就等于没确认过。`auto_dev_loop` 只允许出现在自动化的开发集循环里，
    评审看到它就知道这一版没有人工介入。

    两道强制检查（早前只在 `--auto-evolve` 脚本路径里做，CLI 与 Web 都能绕过去）：
    1. 必须有人名，否则 ValueError；
    2. 开发集闸门判定为 `accepted: false` 的草案不许晋升，除非显式 `force=True`，
       并在 change_log 里留下「人工豁免」记录。
    """
    # 允许当前生效版带后缀（如 v0.9-rules-fast）；回滚到它必须能走通。
    if not re.fullmatch(r"v\d+\.\d+(?:-[A-Za-z0-9._-]+)?", str(version)):
        raise ValueError("非法策略版本号")
    source = project_root / "versions" / f"strategy_{version}.json"
    if not source.exists():
        raise FileNotFoundError(f"找不到策略版本: {version}")
    data = json.loads(source.read_text(encoding="utf-8"))
    data["version"] = version

    reviewer = (approved_by or "").strip()
    if not reviewer:
        raise ValueError("晋升必须指定确认人（approved_by），课程要求「经组员确认后更新」")
    # `unspecified` 曾经能绕过上面这条：只要显式传这个字符串，晋升就通过了，
    # change_log 里留下一个没有名字的 approved_by。现在只有人工豁免路径允许它。
    if reviewer == "unspecified" and not force:
        raise ValueError(
            "approved_by 不能是 unspecified：请写真实确认人姓名；"
            "确实要豁免，请同时传 force=True（会在 change_log 留痕）"
        )
    if reviewer != "auto_dev_loop" and reviewer != "unspecified":
        approved_by = reviewer

    entry = next(
        (e for e in data.get("change_log", []) if e.get("to") == version),
        None,
    )
    gate = (entry or {}).get("dev_metrics") or {}
    if gate.get("accepted") is False and not force:
        raise ValueError(
            f"{version} 在开发集闸门上被拒绝（F1 {gate.get('dev_macro_f1_before')} → "
            f"{gate.get('dev_macro_f1_after')}），不允许晋升；确需人工豁免请加 force=True"
        )

    # 规则库快照：回退时要连带把规则库还原。
    # 早前只回滚 configs/strategy_current.json，规则库里新增的条目会永久留着，
    # README 说的「效果不好就回退」其实不成立。
    # 语义：rules_<ver>.json = 该版本生效时的规则库状态。
    from_version = next(
        (e.get("from") for e in data.get("change_log", []) if e.get("to") == version), ""
    )
    if from_version:
        _ensure_rules_snapshot(project_root, from_version)

    applied_rules = _merge_rules_into_library(project_root, data.get("proposed_rules") or [])
    _write_rules_snapshot(project_root, version)

    now = time.strftime("%Y-%m-%d %H:%M:%S")
    for entry in data.get("change_log", []):
        if entry.get("to") == version:
            entry["status"] = "active"
            entry["approved_by"] = approved_by or "unspecified"
            entry["approved_at"] = now
            if note:
                entry["decision_note"] = note
            if force and gate.get("accepted") is False:
                entry.setdefault("gate_override", []).append(
                    f"人工豁免闸门：{reviewer} 于 {now} 晋升（开发集 F1 未提升）"
                )
            if applied_rules:
                entry.setdefault("changes", []).append(
                    f"已把 {len(applied_rules)} 条新规则写入规则库：{'、'.join(applied_rules)}"
                )
        elif entry.get("status") == "active":
            # 同一时刻只能有一个 active 版本，否则 change_log 里会出现
            # v0.2→v0.3 与 v0.3→v0.4 同时生效的自相矛盾记录。
            entry["status"] = "superseded"

    target = project_root / "configs" / "strategy_current.json"
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    # 草案本身也要同步，否则 versions/ 里那份仍写着 pending_human_confirmation，
    # 而它已经是当前生效版本了。
    source.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def _rules_path(project_root: Path) -> Path:
    return project_root / "rules" / "lab_safety_rules.json"


def _write_rules_snapshot(project_root: Path, version: str) -> Optional[Path]:
    """把当前规则库抄一份到 versions/rules_<version>.json。"""
    rules_path = _rules_path(project_root)
    if not rules_path.exists():
        return None
    versions_dir = project_root / "versions"
    versions_dir.mkdir(parents=True, exist_ok=True)
    out = versions_dir / f"rules_{version}.json"
    out.write_text(rules_path.read_text(encoding="utf-8"), encoding="utf-8")
    return out


def _ensure_rules_snapshot(project_root: Path, version: str) -> Optional[Path]:
    """只在快照缺失时写：它记录的是「这个版本生效时」的规则库，不能被覆盖。"""
    target = project_root / "versions" / f"rules_{version}.json"
    if target.exists():
        return target
    return _write_rules_snapshot(project_root, version)


def _restore_rules_snapshot(project_root: Path, version: str) -> bool:
    """把规则库还原成 versions/rules_<version>.json 的样子。"""
    snapshot = project_root / "versions" / f"rules_{version}.json"
    if not snapshot.exists():
        return False
    _rules_path(project_root).write_text(snapshot.read_text(encoding="utf-8"), encoding="utf-8")
    return True


def record_gate_decision(
    project_root: Path,
    version_path: Path,
    before: Dict[str, Any],
    after: Dict[str, Any],
    accepted: bool,
    reviewer: str = "",
    margin: float = 0.0,
    fpr_margin: float = 0.02,
    miss_margin: float = 0.02,
    abs_target: float = 0.0,
    failed_samples: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """把「开发集闸门」的判定结果写回草案，供报告与答辩引用。

    `failed_samples` 记录本次闸门判错的样本明细，每项固定为
    {"sample_id": str, "truth": str, "predicted": str}，
    会同时写进返回的 decision 与 change_log 对应记录的 dev_metrics，方便复盘。

    自进化的价值不在「又生成了一版 JSON」，而在「改动有没有被证明有效」。
    早前提案生成后直接晋升，结果 v0.4 把 macro F1 从 0.500 拉到 0.397，
    系统自己都不知道变差了。这里要求：候选版本必须先在开发集上跑一遍，
    F1 不升反降就不许晋升。

    四个判据与 `run_experiment.auto_evolve` 保持一致：F1 不降、误报率不升、
    **漏报率不升**、以及（给了 `abs_target` 时）误报与漏报都要低于它。
    漏报这一条是后补的：只看 F1 时模型可以拿漏报换误报，F1 涨了、风险其实更大。
    """
    data = json.loads(version_path.read_text(encoding="utf-8"))
    change = after.get("macro", {}).get("f1", 0.0)
    base = before.get("macro", {}).get("f1", 0.0)
    fpr_before = before.get("false_positive_rate", 0.0)
    fpr_after = after.get("false_positive_rate", 0.0)
    miss_before = before.get("miss_rate", 0.0)
    miss_after = after.get("miss_rate", 0.0)
    reason = ""
    if not accepted:
        if change < base + margin and fpr_after > fpr_before + fpr_margin:
            reason = "候选版本在开发集上 macro F1 未提升、误报率还上升了，已拒绝晋升并保留当前版本。"
        elif change < base + margin:
            reason = "候选版本在开发集上 macro F1 未提升，已拒绝晋升并保留当前版本。"
        elif fpr_after > fpr_before + fpr_margin:
            reason = (f"候选版本 macro F1 有提升，但误报率上升 {fpr_after - fpr_before:.3f}"
                      f"（上限 +{fpr_margin:.2f}），已拒绝晋升并保留当前版本。")
        elif miss_after > miss_before + miss_margin:
            reason = (f"候选版本 macro F1 有提升，但漏报率上升 {miss_after - miss_before:.3f}"
                      f"（上限 +{miss_margin:.2f}），已拒绝晋升并保留当前版本。")
        else:
            reason = (f"候选版本未达到绝对目标（误报 {fpr_after:.3f}、漏报 {miss_after:.3f}，"
                      f"要求都 <{abs_target:.2f}），已拒绝晋升并保留当前版本。")
    decision = {
        "gate": "dev_set_ab",
        "dev_macro_f1_before": round(base, 4),
        "dev_macro_f1_after": round(change, 4),
        "delta": round(change - base, 4),
        "dev_fpr_before": round(fpr_before, 4),
        "dev_fpr_after": round(fpr_after, 4),
        "dev_miss_before": round(miss_before, 4),
        "dev_miss_after": round(miss_after, 4),
        "fpr_margin": fpr_margin,
        "miss_margin": miss_margin,
        "abs_target": abs_target,
        "margin": margin,
        "accepted": bool(accepted),
        "reviewer": reviewer or "auto_dev_loop",
        "decided_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        # 闸门判错的样本明细，每项 {"sample_id": str, "truth": str, "predicted": str}
        "failed_samples": [dict(s) for s in (failed_samples or [])],
        "detail_note": (
            (reason or "候选版本在开发集上未通过闸门，已拒绝晋升并保留当前版本。")
            if not accepted else
            "候选版本在开发集上通过闸门，允许晋升。"
        ),
    }
    for entry in data.get("change_log", []):
        if entry.get("to") == data.get("version"):
            # dev_metrics 直接复用 decision（含 failed_samples），供复盘从 change_log 取用。
            entry["dev_metrics"] = decision
            entry["status"] = "promoted_pending_confirmation" if accepted else "rejected_by_dev_gate"
    version_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return decision


def rollback_strategy(project_root: Path, version: str, approved_by: str = "") -> Path:
    """回退到历史版本：配置 + 规则库一起回退。"""
    restored = _restore_rules_snapshot(project_root, version)
    target = promote_strategy(
        project_root,
        version,
        approved_by=approved_by or "rollback",
        note=(f"回退到 {version}；规则库"
              + ("已按快照还原" if restored else "无该版本快照，规则库保持现状")),
    )
    return target


def _merge_rules_into_library(project_root: Path, new_rules: List[Dict[str, Any]]) -> List[str]:
    if not new_rules:
        return []
    rules_path = project_root / "rules" / "lab_safety_rules.json"
    existing = json.loads(rules_path.read_text(encoding="utf-8"))
    known_ids = {r.get("rule_id") for r in existing}
    applied = []
    for rule in new_rules:
        rid = rule.get("rule_id")
        if not rid or rid in known_ids:
            continue
        existing.append({**rule, "origin": "自进化新增"})
        known_ids.add(rid)
        applied.append(rid)
    if applied:
        rules_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    return applied
