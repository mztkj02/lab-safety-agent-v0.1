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

import hashlib
import json
import os
import re
import tempfile
import threading
import time
from contextlib import contextmanager
from functools import wraps
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# r855 / EA-03: 版本号允许带后缀（如生产基线 v0.9-rules-fast）。旧正则只认
# strategy_vX.Y.json，导致 list_versions() 漏掉带后缀基线，promote 别的版本后
# /api/versions 列表里没有它，GUI 也就没有回滚到基线的卡片/按钮。
VERSION_RE = re.compile(r"^strategy_v(\d+)\.(\d+)(-[A-Za-z0-9._-]+)?\.json$")

# r889 (AUDIT_CODE_r883 P2-12): Flask 默认 threaded，/api/feedback 与复核自动建草案
# 可能同时读改写 cases.json / versions/。整个自进化写路径共用一把可重入锁；
# 文件落盘统一走同目录唯一 tmp + os.replace，避免半截 JSON / 后写覆盖先写。
_EVOLUTION_LOCK = threading.RLock()

# r889 (AUDIT_CODE_r883 P1-2): 声明的生产基线从未经过开发集闸门（dev_metrics=None），
# 但它必须能作为回滚目标恢复。单独白名单只在 rollback_strategy 里生效，普通
# promote_strategy 调用不放行；/api/promote 也不接受带后缀的版本名。
ROLLBACK_BASELINE_WHITELIST = frozenset({"v0.9-rules-fast"})


def _atomic_write_text(path: Path, text: str) -> None:
    """同目录唯一临时文件 + fsync + os.replace：读者只会看到旧内容或完整新内容。

    r896 P2-12: mkstemp 生成的唯一名字不再依赖 pid/线程（同一线程递归写同
    路径也不会撞名），并在 replace 前 fsync。
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


_EVOLUTION_TLS = threading.local()
_EVOLUTION_PROCESS_LOCK_TIMEOUT_S = 10.0


def _evolution_lock_path(project_root: Any) -> Path:
    """System-temp lock file keyed by the resolved project root (multi-instance)."""
    root = str(Path(project_root).resolve())
    digest = hashlib.sha256(root.encode("utf-8", "surrogatepass")).hexdigest()[:24]
    return Path(tempfile.gettempdir()) / f"labscope-evolution-{digest}.lock"


def _acquire_evolution_process_lock(project_root: Any) -> int:
    lock_path = _evolution_lock_path(project_root)
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    locked = False
    try:
        if os.name == "nt":
            import msvcrt  # noqa: PLC0415 - Windows-only

            try:
                if os.fstat(fd).st_size == 0:
                    os.write(fd, b"\0")
            except OSError:
                # Another process may have just written the byte and locked it.
                # The retry loop below waits for that lock normally.
                pass
            deadline = time.monotonic() + _EVOLUTION_PROCESS_LOCK_TIMEOUT_S
            while True:
                try:
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    locked = True
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("self_evolution 正被另一个进程修改，请稍后重试")
                    time.sleep(0.02)
        else:
            import fcntl  # noqa: PLC0415 - POSIX-only

            fcntl.flock(fd, fcntl.LOCK_EX)
            locked = True
        return fd
    except BaseException:
        try:
            os.close(fd)
        except OSError:
            pass
        raise


def _release_evolution_process_lock(fd: int) -> None:
    try:
        if os.name == "nt":
            import msvcrt  # noqa: PLC0415

            try:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
        else:
            import fcntl  # noqa: PLC0415

            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


@contextmanager
def _evolution_process_lock(project_root: Any):
    """Cross-process file lock with same-thread reentrancy (nested @_locked calls)."""
    depths = getattr(_EVOLUTION_TLS, "depths", None)
    if depths is None:
        depths = {}
        _EVOLUTION_TLS.depths = depths
    key = str(Path(project_root).resolve())
    if depths.get(key):
        depths[key] += 1
        try:
            yield
        finally:
            depths[key] -= 1
        return
    fd = _acquire_evolution_process_lock(project_root)
    depths[key] = 1
    try:
        yield
    finally:
        depths.pop(key, None)
        _release_evolution_process_lock(fd)


def _locked(fn):
    """公开写入口统一串行化（线程 RLock + 跨进程文件锁；可重入）。

    r896 P2-12: the thread RLock only protects one process.  The file lock is
    keyed by the project root and only acquired by the outermost @_locked call
    in this thread, so nested public calls (rollback→promote, undo→withdraw)
    do not deadlock.
    """

    @wraps(fn)
    def wrapper(*args, **kwargs):
        project_root = args[0] if args else kwargs.get("project_root")
        with _EVOLUTION_LOCK:
            if project_root is None:
                return fn(*args, **kwargs)
            with _evolution_process_lock(project_root):
                return fn(*args, **kwargs)

    return wrapper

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


def _load_cases(project_root: Path, *, strict: bool = False) -> List[Dict[str, Any]]:
    memory_path = project_root / "memory" / "cases.json"
    if not memory_path.exists():
        return []
    try:
        cases = json.loads(memory_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        # R2F-01：损坏的 cases.json 绝不能当 [] 再写回——那会覆盖掉全部历史案例。
        if strict:
            raise ValueError(
                f"memory/cases.json 损坏，拒绝写回覆盖：{type(exc).__name__}: {exc}"
            ) from exc
        return []
    if not isinstance(cases, list):
        if strict:
            raise ValueError("memory/cases.json 顶层不是数组，拒绝写回覆盖")
        return []
    return cases


def _save_cases(project_root: Path, cases: List[Dict[str, Any]]) -> Path:
    memory_path = project_root / "memory" / "cases.json"
    memory_path.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write_text(memory_path, json.dumps(cases, ensure_ascii=False, indent=2))
    return memory_path


@_locked
def record_feedback(
    project_root: Path,
    report_path: Path,
    original_risk_type: str,
    correct_risk_type: Optional[str],
    correct_severity: Optional[str],
    note: str,
    reviewer: str = "",
    *,
    feedback_id: str = "",
    case_id: str = "",
    review_id: str = "",
    event_id: str = "",
    review_action: str = "",
    correct_risk_types: Optional[List[str]] = None,
    origin: str = "",
) -> Path:
    """把一次人工纠错写入 memory/cases.json。

    r841: 可选带 ``feedback_id`` / ``review_id`` / ``event_id``，把 case 与
    证据账本里的反馈镜像、复核记录关联起来；同一 ``feedback_id``/``review_id``
    重复写入不会产生第二条（幂等）。
    """
    report = json.loads(report_path.read_text(encoding="utf-8"))
    target = next(
        (f for f in report.get("findings", []) if f.get("risk_type") == original_risk_type), {}
    )

    case = {
        "case_id": case_id or f"case_{int(time.time() * 1000)}",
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
    if correct_risk_types is not None:
        case["correct_risk_types"] = list(correct_risk_types)
    for key, value in (
        ("feedback_id", feedback_id), ("review_id", review_id), ("event_id", event_id),
        ("review_action", review_action), ("origin", origin),
    ):
        if value:
            case[key] = value

    cases = _load_cases(project_root, strict=True)
    existing = _find_feedback_case(cases, case_id=case_id, feedback_id=feedback_id, review_id=review_id)
    if existing is not None:
        return project_root / "memory" / "cases.json"
    cases.append(case)
    memory_path = _save_cases(project_root, cases)
    return memory_path


def _find_feedback_case(
    cases: List[Dict[str, Any]], *, case_id: str = "", feedback_id: str = "", review_id: str = ""
) -> Optional[Dict[str, Any]]:
    """按稳定身份找已有（未撤回）case：feedback_id / case_id / review_id。"""
    for case in cases:
        if not isinstance(case, dict) or case.get("withdrawn"):
            continue
        if case_id and case.get("case_id") == case_id:
            return case
        if feedback_id and case.get("feedback_id") == feedback_id:
            return case
        if review_id and case.get("review_id") == review_id:
            return case
    return None


REVIEW_ORIGIN = "review_auto_feedback_r841"
MANUAL_ORIGIN = "manual_feedback_r841"
FEEDBACK_ORIGINS = (REVIEW_ORIGIN, MANUAL_ORIGIN)

# r896 S3-01: only never-active feedback drafts are withdrawn by rollback.
# A feedback-origin version that actually passed the gate and was superseded
# is a historical rollback target, exactly as app/server._version_meta says.
_FEEDBACK_DRAFT_STATUSES = frozenset({
    "pending_human_confirmation", "rejected_by_dev_gate", "pending", "draft", "withdrawn",
})


def _is_historical_rollback_target(version: str, entry: Dict[str, Any]) -> bool:
    """Whether ``version`` was a gate-approved active version (or baseline)."""
    dev_metrics = entry.get("dev_metrics") if isinstance(entry, dict) else None
    accepted = dev_metrics.get("accepted") if isinstance(dev_metrics, dict) else None
    status = entry.get("status") if isinstance(entry, dict) else None
    return bool(
        (accepted is True and status in ("active", "superseded", "retired"))
        or version in ROLLBACK_BASELINE_WHITELIST
    )


def _review_action_text(action: str, original: str, corrected: str) -> str:
    if action == "confirm":
        return f"人工复核确认 {original} 成立"
    if action == "reject":
        return f"人工复核驳回 {original}（判定为误报）"
    if action == "change-types":
        return f"人工复核改类 {original} → {corrected}"
    return f"人工复核 {action} {original}"


@_locked
def record_review_case(
    project_root: Path,
    event: Dict[str, Any],
    before: Dict[str, Any],
    action: str,
    review_id: str,
    reviewer: str,
    note: str = "",
    correct_risk_types: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """复核成功后自动写自进化 case（r841 G1）。

    ``review_id`` 是幂等键：同一复核重复调用不会追加第二条 case；
    undo 后旧 case 变 withdrawn，重提同一事件会写一条新 review_id 的 case，
    活跃 case 仍只有一条。返回 ``{"case": ..., "created": bool, ...}``。
    """
    original = str(before.get("risk_type") or "")
    finding = before.get("finding") if isinstance(before.get("finding"), dict) else {}
    # r896 FB-06: human_review_loop passes the raw events row (finding_json is a
    # string, no parsed "finding" dict).  Parse it so confidence/status/path and
    # the original finding are not silently lost from review cases.
    if not finding:
        raw_finding = before.get("finding_json")
        if isinstance(raw_finding, str) and raw_finding.strip():
            try:
                parsed_finding = json.loads(raw_finding)
            except (ValueError, TypeError):
                parsed_finding = None
            if isinstance(parsed_finding, dict):
                finding = parsed_finding
    if action == "reject":
        corrected = "normal"
        corrected_types = ["normal"]
    elif action == "change-types":
        corrected_types = list(correct_risk_types or [])
        corrected = corrected_types[0] if corrected_types else original
    else:
        corrected = original
        corrected_types = [original] if original else []
    action_text = _review_action_text(action, original, corrected)
    full_note = f"{note.strip()}（{action_text}）" if str(note or "").strip() else action_text
    case_id = f"case_{review_id}"

    cases = _load_cases(project_root, strict=True)
    existing = _find_feedback_case(cases, review_id=review_id)
    if existing is not None:
        return {
            "ok": True, "created": False, "case_id": existing.get("case_id"),
            "case": existing, "memory_path": str(project_root / "memory" / "cases.json"),
        }

    try:
        strategy_version = json.loads(
            (project_root / "configs" / "strategy_current.json").read_text(encoding="utf-8")
        ).get("version", "")
    except (OSError, json.JSONDecodeError):
        strategy_version = ""
    case = {
        "case_id": case_id,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "report_sample_id": before.get("sample_id") or "",
        "input_path": finding.get("input_path") or before.get("input_path") or "",
        "strategy_version": finding.get("strategy_version") or strategy_version,
        "original_risk_type": original,
        "original_severity": finding.get("severity") or before.get("severity"),
        "original_status": finding.get("status") or before.get("status"),
        "original_confidence": finding.get("confidence"),
        "correct_risk_type": corrected,
        "correct_risk_types": corrected_types,
        "correct_severity": None,
        "note": full_note,
        "reviewer": reviewer,
        "source": "manual",
        "annotated_by": reviewer or "界面复核",
        "original_findings": [finding] if finding else [],
        "origin": REVIEW_ORIGIN,
        "review_id": review_id,
        "event_id": str(before.get("event_id") or ""),
        "review_action": action,
        "withdrawn": False,
    }
    cases.append(case)
    memory_path = _save_cases(project_root, cases)
    return {
        "ok": True, "created": True, "case_id": case_id, "case": case,
        "memory_path": str(memory_path),
    }


def _now_text() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


@_locked
def withdraw_review_cases(
    project_root: Path, *, review_id: str = "", feedback_ids: Optional[List[str]] = None,
    reviewer: str = "", note: str = "", undo_review_id: str = "",
) -> List[Dict[str, Any]]:
    """撤回由某条复核/反馈产生的 case（保留 tombstone，不物理删除）。"""
    if not review_id and not feedback_ids:
        return []
    cases = _load_cases(project_root, strict=True)
    changed: List[Dict[str, Any]] = []
    for case in cases:
        if not isinstance(case, dict) or case.get("withdrawn"):
            continue
        matched = bool(review_id and case.get("review_id") == review_id)
        if feedback_ids and case.get("feedback_id") in set(feedback_ids):
            matched = True
        if not matched:
            continue
        case["withdrawn"] = True
        case["withdrawn_at"] = _now_text()
        case["withdrawn_by"] = reviewer
        case["undo_review_id"] = undo_review_id
        case["withdraw_reason"] = note
        changed.append({"case_id": case.get("case_id"), "review_id": case.get("review_id", ""),
                        "feedback_id": case.get("feedback_id", "")})
    if changed:
        _save_cases(project_root, cases)
    return changed


def _is_current_version(project_root: Path, version: str) -> bool:
    try:
        current = json.loads(
            (project_root / "configs" / "strategy_current.json").read_text(encoding="utf-8")
        ).get("version", "")
    except (OSError, json.JSONDecodeError):
        current = ""
    return bool(current) and version == current


@_locked
def withdraw_feedback_drafts(
    project_root: Path, *, review_id: str = "", feedback_ids: Optional[List[str]] = None,
    reviewer: str = "", note: str = "", undo_review_id: str = "",
) -> List[Dict[str, Any]]:
    """把某条复核/反馈产生的策略草案标成 withdrawn（保留文件与 change_log 增补记录）。"""
    if not review_id and not feedback_ids:
        return []
    fb_ids = set(feedback_ids or [])
    changed: List[Dict[str, Any]] = []
    versions_dir = project_root / "versions"
    if not versions_dir.exists():
        return []
    for path in sorted(versions_dir.glob("strategy_v*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        version = str(data.get("version") or "")
        entries = data.get("change_log") if isinstance(data.get("change_log"), list) else []
        hit: List[Dict[str, Any]] = []
        for entry in entries:
            if not isinstance(entry, dict) or entry.get("to") != version:
                continue
            matched = bool(review_id and entry.get("review_id") == review_id)
            if fb_ids and entry.get("feedback_id") in fb_ids:
                matched = True
            if matched:
                hit.append(entry)
        if not hit:
            continue
        if _is_current_version(project_root, version) or any(e.get("status") == "active" for e in hit):
            # 已生效的版本不能靠撤回草案悄悄失效；要回退请走 /api/rollback 到历史生效版本。
            continue
        already = all(e.get("status") == "withdrawn" for e in hit)
        for entry in hit:
            if entry.get("status") != "withdrawn":
                entry["previous_status"] = entry.get("status", "")
                entry["status"] = "withdrawn"
                entry["withdrawn_at"] = _now_text()
                entry["withdrawn_by"] = reviewer
                entry["undo_review_id"] = undo_review_id
                entry["withdraw_reason"] = note
        data["withdrawn"] = True
        data["withdrawn_at"] = data.get("withdrawn_at") or _now_text()
        data["withdrawn_by"] = reviewer
        data["undo_review_id"] = undo_review_id
        _atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2))
        changed.append({"version": version, "path": str(path), "already_withdrawn": already})
    return changed


# r896 FB-08: the aggregate undo entry must hold the same RLock across BOTH
# withdrawal steps; otherwise a promote can interleave after cases are withdrawn.
@_locked
def withdraw_review_feedback(
    project_root: Path, *, review_id: str, reviewer: str = "", note: str = "",
    undo_review_id: str = "",
) -> Dict[str, Any]:
    """undo 级联：撤回该复核产生的 case 与草案。"""
    cases = withdraw_review_cases(
        project_root, review_id=review_id, reviewer=reviewer, note=note,
        undo_review_id=undo_review_id,
    )
    drafts = withdraw_feedback_drafts(
        project_root, review_id=review_id, reviewer=reviewer, note=note,
        undo_review_id=undo_review_id,
    )
    return {"cases": cases, "drafts": drafts}


@_locked
def withdraw_feedback_draft(project_root: Path, version: str, approved_by: str = "",
                            note: str = "") -> Dict[str, Any]:
    """显式撤回答辩草案（/api/rollback 对反馈草案的非 400 路径）。"""
    path = project_root / "versions" / f"strategy_{version}.json"
    if not path.exists():
        raise FileNotFoundError(f"找不到策略版本: {version}")
    data = json.loads(path.read_text(encoding="utf-8"))
    entries = [e for e in (data.get("change_log") or []) if isinstance(e, dict) and e.get("to") == version]
    entry = entries[-1] if entries else {}
    if entry.get("origin") not in FEEDBACK_ORIGINS:
        raise ValueError(f"{version} 不是由反馈生成的草案，不能按草案撤回")
    if entry.get("status") == "active" or _is_current_version(project_root, version):
        raise ValueError(f"{version} 已是生效版本，不能按草案撤回；请回滚到历史版本")
    already = entry.get("status") == "withdrawn"
    feedback_id = str(entry.get("feedback_id") or "")
    review_id = str(entry.get("review_id") or "")
    case_ids = list(entry.get("case_ids") or [])
    withdrawn_cases: List[Dict[str, Any]] = []
    if not already:
        # R3-FB-03：先 strict 读 cases（损坏就抛，什么都不写）再写版本，避免半撤回+重试假成功。
        cases = _load_cases(project_root, strict=True)
        for e in entries:
            if e.get("status") != "withdrawn":
                e["previous_status"] = e.get("status", "")
                e["status"] = "withdrawn"
                e["withdrawn_at"] = _now_text()
                e["withdrawn_by"] = approved_by
                e["withdraw_reason"] = note or f"草案 {version} 被撤回"
        data["withdrawn"] = True
        data["withdrawn_at"] = _now_text()
        data["withdrawn_by"] = approved_by
        _atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2))
        changed = False
        for case in cases:
            if not isinstance(case, dict) or case.get("withdrawn"):
                continue
            hit = (bool(feedback_id) and case.get("feedback_id") == feedback_id) or (
                bool(review_id) and case.get("review_id") == review_id
            ) or (case.get("case_id") in set(case_ids))
            if not hit:
                continue
            case["withdrawn"] = True
            case["withdrawn_at"] = _now_text()
            case["withdrawn_by"] = approved_by
            case["withdraw_reason"] = note or f"草案 {version} 被撤回"
            withdrawn_cases.append({"case_id": case.get("case_id")})
            changed = True
        if changed:
            _save_cases(project_root, cases)
    return {
        "ok": True, "version": version, "status": "withdrawn", "already_withdrawn": already,
        "withdrawn_cases": withdrawn_cases, "feedback_id": feedback_id, "review_id": review_id,
    }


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
    if not isinstance(cases, list):
        cases = []
    withdrawn = sum(1 for c in cases if isinstance(c, dict) and c.get("withdrawn"))
    cases = [c for c in cases if isinstance(c, dict) and not c.get("withdrawn")]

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
        "withdrawn_cases": withdrawn,
        "informative_cases": informative,
        "empty_spin_cases": empty_spin,
        "confusion_pairs": rows,
        "false_positive_count": false_positives,
        "miss_count": misses,
        "severity_fix_count": len(severity_fixes),
    }


# ---------------------------------------------------------------- 进化 Agent


_RULE_SEVERITIES = frozenset({"low", "medium", "high"})
_RULE_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,63}$")


def _rule_text_field(rule: Dict[str, Any], name: str, limit: int, *, required: bool) -> Optional[str]:
    value = rule.get(name)
    if value is None:
        return None if required else ""
    if not isinstance(value, str):
        return None
    value = value.strip()
    if len(value) > limit or (required and not value):
        return None
    return value


def _rule_string_list(rule: Dict[str, Any], name: str, *, max_items: int,
                      item_limit: int, required_nonempty: bool = False) -> Optional[List[str]]:
    if name not in rule or rule.get(name) is None:
        return None if required_nonempty else []
    value = rule.get(name)
    if not isinstance(value, list) or len(value) > max_items:
        return None
    out = []
    for item in value:
        if not isinstance(item, str):
            return None
        text = item.strip()
        if not text or len(text) > item_limit:
            return None
        out.append(text)
    if required_nonempty and not out:
        return None
    return out


def _rule_mergeable(rule: Any) -> bool:
    """Defense-in-depth type guard before anything enters the rule library.

    r896 FB-11: SafetyRuleRetriever calls ``kw.lower()`` for every keyword and
    alias, so a non-string item would crash analysis.  This guard is also
    applied to hand-written/older proposed_rules that predate the strict LLM schema.
    """
    if not isinstance(rule, dict):
        return False
    rid = rule.get("rule_id")
    risk = rule.get("risk_type")
    if not isinstance(rid, str) or not rid.strip():
        return False
    if not isinstance(risk, str) or not risk.strip():
        return False
    for name in ("keywords", "aliases", "typical_false_positives"):
        if name in rule and rule.get(name) is not None:
            value = rule.get(name)
            if not isinstance(value, list):
                return False
            if any(not isinstance(x, str) or not x.strip() for x in value):
                return False
    for name in ("title", "description", "scope", "recommendation", "source", "source_note"):
        if name in rule and rule.get(name) is not None and not isinstance(rule.get(name), str):
            return False
    severity = rule.get("default_severity")
    if severity is not None and severity not in _RULE_SEVERITIES:
        return False
    return True


def _clean_llm_rule(rule: Any, valid_types: set) -> Optional[Dict[str, Any]]:
    """Strict schema for ``EvolutionAgent._propose_with_llm`` output (r896 FB-11)."""
    if not _rule_mergeable(rule):
        return None
    rid = str(rule.get("rule_id") or "").strip()
    risk = str(rule.get("risk_type") or "").strip()
    if not _RULE_ID_RE.fullmatch(rid) or risk not in valid_types:
        return None
    severity = rule.get("default_severity")
    if severity not in _RULE_SEVERITIES:
        return None
    title = _rule_text_field(rule, "title", 200, required=True)
    description = _rule_text_field(rule, "description", 2000, required=True)
    recommendation = _rule_text_field(rule, "recommendation", 2000, required=True)
    source = _rule_text_field(rule, "source", 500, required=True)
    scope = _rule_text_field(rule, "scope", 1000, required=False)
    source_note = _rule_text_field(rule, "source_note", 500, required=False)
    keywords = _rule_string_list(rule, "keywords", max_items=40, item_limit=100,
                                 required_nonempty=True)
    aliases = _rule_string_list(rule, "aliases", max_items=40, item_limit=100)
    false_positives = _rule_string_list(rule, "typical_false_positives", max_items=30,
                                        item_limit=200)
    if (title is None or description is None or recommendation is None or source is None
            or scope is None or source_note is None or keywords is None
            or aliases is None or false_positives is None):
        return None
    cleaned: Dict[str, Any] = {
        "rule_id": rid, "risk_type": risk, "title": title, "description": description,
        "keywords": keywords, "default_severity": severity,
        "recommendation": recommendation, "source": source,
    }
    if scope:
        cleaned["scope"] = scope
    if source_note:
        cleaned["source_note"] = source_note
    if aliases:
        cleaned["aliases"] = aliases
    if false_positives:
        cleaned["typical_false_positives"] = false_positives
    return cleaned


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
        rules: List[Dict[str, Any]] = []
        seen_ids: set[str] = set()
        raw_rules = data.get("proposed_rules")
        for item in (raw_rules if isinstance(raw_rules, list) else []):
            cleaned = _clean_llm_rule(item, valid_types)
            if cleaned is None or cleaned["rule_id"] in seen_ids:
                continue
            seen_ids.add(cleaned["rule_id"])
            rules.append(cleaned)
        _raw_notes = data.get("risk_type_notes")
        # R11-EVAL-05：risk_type_notes 非 dict（list/str）时 .items() 会 AttributeError → 不走回退
        _notes = ({str(k): str(v) for k, v in _raw_notes.items()}
                  if isinstance(_raw_notes, dict) else {})
        return {
            "diagnosis": str(data.get("diagnosis") or ""),
            "risk_type_notes": _notes,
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
                found.add(f"v{m.group(1)}.{m.group(2)}{m.group(3) or ''}")
    current = project_root / "configs" / "strategy_current.json"
    if current.exists():
        try:
            found.add(json.loads(current.read_text(encoding="utf-8")).get("version", ""))
        except json.JSONDecodeError:
            pass
    # 同号带后缀版（v0.9 与 v0.9-rules-fast）共享 _version_key；再用版本串做
    # 次级键，避免 set 遍历顺序让列表/next_version 结果不稳定。
    return sorted((v for v in found if v), key=lambda v: (_version_key(v), v))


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


@_locked
def propose_strategy_version(
    project_root: Path,
    current_strategy_path: Path,
    proposal_note: str,
    llm: Any = None,
    *,
    review_id: str = "",
    event_id: str = "",
    case_ids: Optional[List[str]] = None,
    feedback_id: str = "",
    origin: str = "",
    feedback_kind: str = "",
) -> Path:
    """由策略进化 Agent 提案，生成一份有实质差异的新策略草案。

    r841: ``review_id`` / ``event_id`` / ``feedback_id`` / ``case_ids`` 写进
    change_log，供审计反查「这版草案是哪条复核/反馈驱动的」；``origin`` 区分
    人工反馈与复核自动反馈（两者都能被撤回，见 withdraw_feedback_draft）。
    """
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
    change_entry = {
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
    }
    for key, value in (
        ("origin", origin), ("review_id", review_id), ("event_id", event_id),
        ("feedback_id", feedback_id), ("feedback_kind", feedback_kind),
    ):
        if value:
            change_entry[key] = value
    if case_ids:
        change_entry["case_ids"] = list(case_ids)
    strategy.setdefault("change_log", []).append(change_entry)

    versions_dir = project_root / "versions"
    versions_dir.mkdir(parents=True, exist_ok=True)
    out = versions_dir / f"strategy_{new_version}.json"
    _atomic_write_text(out, json.dumps(strategy, ensure_ascii=False, indent=2))
    return out


def _validate_promotion(
    version: str,
    data: Dict[str, Any],
    approved_by: str = "",
    *,
    force: bool = False,
    allow_ungated_baseline: bool = False,
) -> Tuple[str, str, Any, bool, Dict[str, Any]]:
    """Validate confirmation and the dev-set gate; shared by promote and rollback.

    r896 FB-03: rollback restores a rules snapshot before calling promote.  It
    must run this exact validation first, otherwise a rejected rollback leaves
    the old snapshot installed while strategy_current still points at the
    current version.
    """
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
        (e for e in data.get("change_log", [])
         if isinstance(e, dict) and e.get("to") == version),
        None,
    )
    dev_metrics = (entry or {}).get("dev_metrics")
    gate = dev_metrics if isinstance(dev_metrics, dict) else {}
    accepted = gate.get("accepted")
    baseline_rollback = bool(
        allow_ungated_baseline
        and version in ROLLBACK_BASELINE_WHITELIST
        and accepted is not True
    )
    if accepted is not True and not force and not baseline_rollback:
        if accepted is False:
            raise ValueError(
                f"{version} 在开发集闸门上被拒绝（F1 {gate.get('dev_macro_f1_before')} → "
                f"{gate.get('dev_macro_f1_after')}），不允许晋升；确需人工豁免请加 force=True"
            )
        raise ValueError(
            f"{version} 缺少有效的开发集闸门结论（dev_metrics.accepted 必须为 True），"
            "不允许晋升；确需人工豁免请加 force=True（会在 change_log 留痕）"
        )
    return approved_by, reviewer, accepted, baseline_rollback, gate


@_locked
def promote_strategy(
    project_root: Path,
    version: str,
    approved_by: str = "",
    note: str = "",
    force: bool = False,
    allow_ungated_baseline: bool = False,
) -> Path:
    """把某个已确认的草案晋升为当前生效策略，并把新规则写入规则库。

    `approved_by` 记录「谁确认的」——课程要求是「经组员确认后更新系统」，
    没有这个名字就等于没确认过。`auto_dev_loop` 只允许出现在自动化的开发集循环里，
    评审看到它就知道这一版没有人工介入。

    两道强制检查（早前只在 `--auto-evolve` 脚本路径里做，CLI 与 Web 都能绕过去）：
    1. 必须有人名，否则 ValueError；
    2. 开发集闸门结论必须是 ``accepted is True``（r889 / AUDIT_CODE_r883 P1-2）。
       **缺 dev_metrics、accepted 缺失或为 None 一律拒绝**；只有显式 ``force=True``
       才豁免，并在 change_log 里留下「人工豁免」记录。
       ``v0.9-rules-fast`` 这类没有闸门结论的声明基线只能走
       :func:`rollback_strategy` 的独立白名单（``allow_ungated_baseline=True``），
       直接调用 promote 仍会被拒。
    """
    # 允许当前生效版带后缀（如 v0.9-rules-fast）；回滚到它必须能走通。
    if not re.fullmatch(r"v\d+\.\d+(?:-[A-Za-z0-9._-]+)?", str(version)):
        raise ValueError("非法策略版本号")
    source = project_root / "versions" / f"strategy_{version}.json"
    if not source.exists():
        raise FileNotFoundError(f"找不到策略版本: {version}")
    data = json.loads(source.read_text(encoding="utf-8"))
    data["version"] = version

    approved_by, reviewer, accepted, baseline_rollback, gate = _validate_promotion(
        version, data, approved_by, force=force,
        allow_ungated_baseline=allow_ungated_baseline,
    )

    # 规则库快照：回退时要连带把规则库还原。
    # 早前只回滚 configs/strategy_current.json，规则库里新增的条目会永久留着，
    # README 说的「效果不好就回退」其实不成立。
    # 语义：rules_<ver>.json = 该版本生效时的规则库状态。
    from_version = next(
        (e.get("from") for e in data.get("change_log", []) if e.get("to") == version), ""
    )
    target = project_root / "configs" / "strategy_current.json"
    # R2F-02：晋升是多文件写入（规则库、快照、current、草案）。任何一步失败都必须把已写的
    # 文件恢复原样，否则会出现“接口报错、current 没变，但正式 rules 已新增规则”的半生效。
    _backup_paths = [target, source, _rules_path(project_root),
                     project_root / "versions" / f"rules_{version}.json"]
    if from_version:
        _backup_paths.append(project_root / "versions" / f"rules_{from_version}.json")
    _backups = {p: (p.read_bytes() if p.exists() else None) for p in _backup_paths}
    try:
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
                if force and accepted is not True:
                    detail = (
                        "开发集 F1 未提升"
                        if accepted is False
                        else "无开发集闸门结论（dev_metrics.accepted≠True）"
                    )
                    entry.setdefault("gate_override", []).append(
                        f"人工豁免闸门：{reviewer} 于 {now} 晋升（{detail}）"
                    )
                elif baseline_rollback:
                    entry.setdefault("gate_override", []).append(
                        f"历史基线回滚白名单：{reviewer} 于 {now} 回滚到 {version}"
                        "（该基线无 dev_metrics 闸门结论）"
                    )
                if applied_rules:
                    entry.setdefault("changes", []).append(
                        f"已把 {len(applied_rules)} 条新规则写入规则库：{'、'.join(applied_rules)}"
                    )
            elif entry.get("status") == "active":
                # 同一时刻只能有一个 active 版本，否则 change_log 里会出现
                # v0.2→v0.3 与 v0.3→v0.4 同时生效的自相矛盾记录。
                entry["status"] = "superseded"

        _atomic_write_text(target, json.dumps(data, ensure_ascii=False, indent=2))
        # 草案本身也要同步，否则 versions/ 里那份仍写着 pending_human_confirmation，
        # 而它已经是当前生效版本了。
        _atomic_write_text(source, json.dumps(data, ensure_ascii=False, indent=2))
        return target
    except Exception:
        for _p, _raw in _backups.items():
            try:
                if _raw is None:
                    if _p.exists():
                        _p.unlink()
                else:
                    _atomic_write_text(_p, _raw.decode("utf-8"))
            except Exception:  # noqa: BLE001 - best-effort rollback; re-raise original error
                pass
        raise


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
    _atomic_write_text(out, rules_path.read_text(encoding="utf-8"))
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
    _atomic_write_text(_rules_path(project_root), snapshot.read_text(encoding="utf-8"))
    return True


@_locked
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
    _atomic_write_text(version_path, json.dumps(data, ensure_ascii=False, indent=2))
    return decision


@_locked
def rollback_strategy(project_root: Path, version: str, approved_by: str = "") -> Path:
    """回退到历史版本：配置 + 规则库一起回退。

    r841: 对「由反馈生成、尚未生效」的草案，/api/rollback 不再一律 400，
    而是把它撤回（withdrawn，连带撤回其 case），返回当前生效配置路径。

    r896 S3-01: a feedback-origin version that was gate-approved and later
    superseded is a *historical* rollback target, not a draft.  Only
    never-active feedback drafts are withdrawn.
    r896 FB-03: validate the target before restoring the rules snapshot, and
    restore the previous rules bytes if promote still raises.
    """
    source = project_root / "versions" / f"strategy_{version}.json"
    data: Dict[str, Any] = {}
    entry: Dict[str, Any] = {}
    if source.exists():
        try:
            data = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        entries = [e for e in (data.get("change_log") or []) if isinstance(e, dict) and e.get("to") == version]
        entry = entries[-1] if entries else {}
        dev_metrics = entry.get("dev_metrics")
        accepted = dev_metrics.get("accepted") if isinstance(dev_metrics, dict) else None
        historical = _is_historical_rollback_target(version, entry)
        if (
            entry.get("origin") in FEEDBACK_ORIGINS
            and not historical
            and (accepted is not True or entry.get("status") in _FEEDBACK_DRAFT_STATUSES)
        ):
            withdraw_feedback_draft(
                project_root, version, approved_by=approved_by,
                note=f"/api/rollback 撤回反馈草案 {version}",
            )
            return project_root / "configs" / "strategy_current.json"

    # FB-03: run the same gate validation promote uses *before* touching rules.
    if source.exists():
        _validate_promotion(
            version, data, approved_by or "rollback", allow_ungated_baseline=True,
        )
    try:
        previous_rules: Optional[str] = _rules_path(project_root).read_text(encoding="utf-8")
    except OSError:
        previous_rules = None

    restored = _restore_rules_snapshot(project_root, version)
    try:
        target = promote_strategy(
            project_root,
            version,
            approved_by=approved_by or "rollback",
            note=(f"回退到 {version}；规则库"
                  + ("已按快照还原" if restored else "无该版本快照，规则库保持现状")),
            allow_ungated_baseline=True,
        )
    except Exception:
        if restored and previous_rules is not None:
            _atomic_write_text(_rules_path(project_root), previous_rules)
        raise
    return target


def review_feedback_summary(project_root: Path, review_id: str) -> Dict[str, Any]:
    """按 review_id 找出已落盘的 case 与草案（给 API 回显 / 幂等探针用）。"""
    cases = [c for c in _load_cases(project_root) if isinstance(c, dict) and c.get("review_id") == review_id]
    drafts: List[Dict[str, Any]] = []
    versions_dir = project_root / "versions"
    if versions_dir.exists():
        for path in sorted(versions_dir.glob("strategy_v*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for entry in data.get("change_log") or []:
                if isinstance(entry, dict) and entry.get("review_id") == review_id and entry.get("to") == data.get("version"):
                    drafts.append({
                        "version": data.get("version"), "status": entry.get("status"),
                        "withdrawn": entry.get("status") == "withdrawn",
                        "path": str(path),
                    })
    return {
        "cases": [{"case_id": c.get("case_id"), "withdrawn": bool(c.get("withdrawn"))} for c in cases],
        "drafts": drafts,
    }


def find_feedback_draft(project_root: Path, *, review_id: str = "",
                        case_ids: Optional[List[str]] = None) -> Optional[Dict[str, Any]]:
    """找某条复核/反馈当前仍有效（未撤回）的草案；同一 review 重复调用不会新建。"""
    if not review_id and not case_ids:
        return None
    wanted_cases = set(case_ids or [])
    versions_dir = project_root / "versions"
    if not versions_dir.exists():
        return None
    for path in sorted(versions_dir.glob("strategy_v*.json"), reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        version = str(data.get("version") or "")
        for entry in data.get("change_log") or []:
            if not isinstance(entry, dict) or entry.get("to") != version:
                continue
            if entry.get("status") == "withdrawn":
                continue
            if (review_id and entry.get("review_id") == review_id) or (
                wanted_cases and wanted_cases.intersection(entry.get("case_ids") or [])
            ):
                return {
                    "version": version, "status": entry.get("status"),
                    "review_id": entry.get("review_id", ""),
                    "feedback_id": entry.get("feedback_id", ""),
                    "case_ids": list(entry.get("case_ids") or []),
                    "path": str(path),
                }
    return None


def _merge_rules_into_library(project_root: Path, new_rules: List[Dict[str, Any]]) -> List[str]:
    if not new_rules:
        return []
    rules_path = project_root / "rules" / "lab_safety_rules.json"
    existing = json.loads(rules_path.read_text(encoding="utf-8"))
    known_ids = {r.get("rule_id") for r in existing}
    applied = []
    for rule in new_rules:
        if not _rule_mergeable(rule):
            continue
        rid = rule.get("rule_id")
        if not rid or rid in known_ids:
            continue
        existing.append({**rule, "origin": "自进化新增"})
        known_ids.add(rid)
        applied.append(rid)
    if applied:
        _atomic_write_text(rules_path, json.dumps(existing, ensure_ascii=False, indent=2))
    return applied
