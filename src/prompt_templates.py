"""提示词模板库：内置预设 + 用户自定义（r868，纯标准库）。

设计
----
- 内置模板（``templates``）来自 ``configs/prompt_templates.json``，**只读**：
  API 不提供修改/删除内置的入口；用户想改内置，只能「复制为我的模板」另存为
  ``user_*`` 副本再编辑。
- 用户模板（``user_templates``）可新增、按 id 更新、删除；新建同名会被拒绝，不静默覆盖。
- 所有写入为「同目录临时文件 + os.replace」原子替换，替换前把旧文件备份为
  ``prompt_templates.json.bak``。
- 分析流水线可选择消费（PT-04）：Pipeline 显式传 ``template_id`` 时通过
  ``resolve_analysis_template`` 读取；仅 ``task=risk`` 模板正文会用于
  ``strategy.prompts.perception`` / ``prompts.baseline``，其余 prompts、ablation
  与安全/证据/复核控制不变，报告 ``config.prompt_template`` 记 id/version/sha256。
  未选模板时完全保持原 strategy_current 提示词；``task=bbox`` 不适用于分析流水线。

ID 规则
-------
用户模板 id 为 ``user_<slug>``（ASCII 小写 slug；中文名回退为 ``tpl-<hash8>``）。
新建时同名（忽略首尾空白与大小写）会抛 PromptTemplateError 而不是覆盖旧条目；
更新已有条目必须传 ``template_id``（改名/改任务也保持 id 不变）。
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import os
import re
import shutil
import threading
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

if os.name == "nt":
    import msvcrt
else:  # pragma: no cover - Linux/macOS 兼容
    import fcntl

SCHEMA = "prompt_templates_v1"
TASKS = ("risk", "bbox")
TASK_LABELS = {"risk": "风险盲评", "bbox": "容器框"}
#: 风险模板在分析流水线里可落到哪些 strategy.prompts 字段（仅风险感知/基线阶段，
#: analysis/review 仍由原策略控制，模板不能替换它们）。
ANALYSIS_PROMPT_TARGETS = {"risk": ("perception", "baseline")}
MAX_TEXT_LEN = 20000
MAX_NAME_LEN = 80
MAX_FIELD_LEN = 120
MAX_NOTES_LEN = 500
MAX_USER_TEMPLATES = 200

_TZ = timezone(timedelta(hours=8))
_LOCK = threading.RLock()
_ID_RE = re.compile(r"^(?:user_)?[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
_WS_RE = re.compile(r"\s+", re.UNICODE)


@contextlib.contextmanager
def _file_lock(path: Path, timeout: float = 10.0):
    """跨进程互斥锁（同目录 ``<name>.lock``）；超时抛 PromptTemplateError。"""
    lock_path = path.with_name(path.name + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(lock_path, "a+b")
    try:
        deadline = time.monotonic() + timeout
        while True:
            try:
                fh.seek(0)
                if os.name == "nt":
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                else:  # pragma: no cover
                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as err:
                if time.monotonic() >= deadline:
                    raise PromptTemplateError("模板库正在被其他进程写入，请稍后重试") from err
                time.sleep(0.05)
        yield
    finally:
        try:
            fh.seek(0)
            if os.name == "nt":
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:  # pragma: no cover
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        fh.close()


@contextlib.contextmanager
def _write_guard(path: Path):
    with _LOCK:
        with _file_lock(path):
            yield


class PromptTemplateError(ValueError):
    """模板字段校验失败或模板库文件损坏（API 映射为 400）。"""


class TemplateNotFoundError(PromptTemplateError):
    """模板不存在（API 映射为 404）。"""


class BuiltinTemplateError(PromptTemplateError):
    """试图修改/删除只读的内置模板（API 映射为 400）。"""


# --------------------------------------------------------------------------- 路径/时间


def default_path(project_root: str | os.PathLike[str] | None = None) -> Path:
    """默认模板库路径：``<project_root>/configs/prompt_templates.json``。"""
    root = Path(project_root) if project_root else Path(__file__).resolve().parents[1]
    return root / "configs" / "prompt_templates.json"


def _resolve_path(
    path: str | os.PathLike[str] | None = None,
    project_root: str | os.PathLike[str] | None = None,
) -> Path:
    if path is not None:
        return Path(path)
    return default_path(project_root)


def _now() -> str:
    return datetime.now(_TZ).isoformat(timespec="seconds")


def _empty_store() -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "version": 1,
        "updated_at": None,
        "templates": [],
        "user_templates": [],
    }


# --------------------------------------------------------------------------- 校验


def _line_field(value: Any, label: str, *, max_len: int, required: bool = False) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise PromptTemplateError(f"{label} 必须是字符串")
    if any(ord(ch) < 32 for ch in value):
        raise PromptTemplateError(f"{label} 不能包含换行或控制字符")
    out = value.strip()
    if required and not out:
        raise PromptTemplateError(f"{label} 不能为空")
    if len(out) > max_len:
        raise PromptTemplateError(f"{label} 不能超过 {max_len} 个字符")
    return out


def validate_task(task: Any) -> str:
    if not isinstance(task, str):
        raise PromptTemplateError("task 必须是 risk 或 bbox")
    out = task.strip().lower()
    if out not in TASKS:
        raise PromptTemplateError("task 只能是 risk 或 bbox")
    return out


def validate_name(name: Any) -> str:
    out = _line_field(name, "模板名称", max_len=MAX_NAME_LEN, required=True)
    # 名称按单行展示：把内部连续空白压成一个空格，避免「同名」因空格数不同而重复。
    return _WS_RE.sub(" ", out)


def validate_text(text: Any) -> str:
    if not isinstance(text, str):
        raise PromptTemplateError("text 必须是字符串")
    if "\x00" in text:
        raise PromptTemplateError("text 不能包含 NUL 字符")
    for ch in text:
        if ord(ch) < 32 and ch not in "\n\r\t":
            raise PromptTemplateError("text 不能包含控制字符")
    if not text.strip():
        raise PromptTemplateError("text 不能为空")
    if len(text) > MAX_TEXT_LEN:
        raise PromptTemplateError(f"text 不能超过 {MAX_TEXT_LEN} 个字符")
    return text


def validate_template_id(template_id: Any) -> str:
    """只接受安全 id（字母数字 . _ -），杜绝路径分隔符/穿越。"""
    if not isinstance(template_id, str):
        raise PromptTemplateError("模板 id 不合法")
    tid = template_id.strip()
    if not tid or len(tid) > 80 or tid != template_id:
        raise PromptTemplateError("模板 id 不合法")
    if "/" in tid or "\\" in tid or ".." in tid or "\x00" in tid:
        raise PromptTemplateError("模板 id 不合法")
    if not _ID_RE.match(tid):
        raise PromptTemplateError("模板 id 不合法")
    return tid


def _normalise_entry(raw: Any, *, builtin: bool) -> dict[str, Any] | None:
    """读取时容错归一：坏条目跳过，不让单个坏条目拖垮整库。"""
    if not isinstance(raw, dict):
        return None
    tid = raw.get("id")
    name = raw.get("name")
    text = raw.get("text")
    if not isinstance(tid, str) or not isinstance(name, str) or not isinstance(text, str):
        return None
    try:
        tid = validate_template_id(tid)
        task = validate_task(raw.get("task"))
        name = validate_name(name)
        text = validate_text(text)
    except PromptTemplateError:
        return None
    if builtin:
        if tid.startswith("user_"):
            return None
    elif not tid.startswith("user_"):
        return None
    try:  # R3-REP-02：provider/model/notes 的校验也要在容错 try 内，坏条目只跳过它自己
        provider = _line_field(raw.get("provider") or "", "provider", max_len=MAX_FIELD_LEN)
        model = _line_field(raw.get("model") or "", "model", max_len=MAX_FIELD_LEN)
        notes = _line_field(raw.get("notes") or "", "notes", max_len=MAX_NOTES_LEN)
    except PromptTemplateError:
        return None
    entry = {
        "id": tid,
        "name": name,
        "task": task,
        "task_label": TASK_LABELS[task],
        "provider": provider,
        "model": model,
        "builtin": bool(builtin),
        "notes": notes,
        "text": text,
        "text_len": len(text),
        "created_at": raw.get("created_at") or None,
        "updated_at": raw.get("updated_at") or None,
    }
    return entry


# --------------------------------------------------------------------------- 读写


def load_store(
    path: str | os.PathLike[str] | None = None,
    project_root: str | os.PathLike[str] | None = None,
    *,
    strict: bool = False,
) -> dict[str, Any]:
    """读取模板库（不存在时返回空库；JSON 损坏时抛 PromptTemplateError）。

    默认只读容错：单条坏记录跳过。写路径传 ``strict=True``，若有被跳过的
    无效/重复条目则拒绝写盘，避免把整库重写后把它们静默删掉。
    """
    p = _resolve_path(path, project_root)
    with _LOCK:
        if not p.is_file():
            return _empty_store()
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as err:
            raise PromptTemplateError(f"模板库文件读取失败：{p.name}（{err.__class__.__name__}）") from err
        if not isinstance(raw, dict):
            raise PromptTemplateError(f"模板库文件格式错误：{p.name} 顶层必须是对象")
        builtins_raw: Iterable[Any] = raw.get("templates") or []
        users_raw: Iterable[Any] = raw.get("user_templates") or []
        if not isinstance(builtins_raw, list) or not isinstance(users_raw, list):
            raise PromptTemplateError(f"模板库文件格式错误：{p.name} 模板列表必须是数组")
        builtins: list[dict[str, Any]] = []
        seen: set[str] = set()
        bad: list[str] = []
        for idx, item in enumerate(builtins_raw):
            entry = _normalise_entry(item, builtin=True)
            if entry and entry["id"] not in seen:
                seen.add(entry["id"])
                builtins.append(entry)
            else:
                bad.append(f"templates[{idx}]")
        users: list[dict[str, Any]] = []
        for idx, item in enumerate(users_raw):
            entry = _normalise_entry(item, builtin=False)
            if entry and entry["id"] not in seen:
                seen.add(entry["id"])
                users.append(entry)
            else:
                bad.append(f"user_templates[{idx}]")
        if strict and bad:
            raise PromptTemplateError(
                f"模板库含 {len(bad)} 个无效/重复条目（{', '.join(bad[:5])}），"
                f"拒绝写入以免静默丢失：{p.name}"
            )
        return {
            "schema": raw.get("schema") or SCHEMA,
            "version": raw.get("version") or 1,
            "updated_at": raw.get("updated_at"),
            "templates": builtins,
            "user_templates": users,
        }


def _atomic_write(p: Path, store: dict[str, Any]) -> dict[str, Any]:
    """原子写：同目录临时文件 → fsync → 旧文件备份 .bak → os.replace。"""
    p.parent.mkdir(parents=True, exist_ok=True)
    store["schema"] = SCHEMA
    store["version"] = 1
    store["updated_at"] = _now()
    payload = json.dumps(store, ensure_ascii=False, indent=2) + "\n"
    tmp = p.with_name(f".{p.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        if p.is_file():
            try:
                shutil.copy2(p, p.with_name(p.name + ".bak"))
            except OSError:
                # 备份失败不阻塞主写入（下一次写入还会再尝试备份）。
                pass
        os.replace(tmp, p)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    return store


def _view(entry: dict[str, Any], *, full: bool = True) -> dict[str, Any]:
    out = {
        "id": entry["id"],
        "name": entry["name"],
        "task": entry["task"],
        "task_label": entry.get("task_label") or TASK_LABELS.get(entry["task"], entry["task"]),
        "provider": entry.get("provider", ""),
        "model": entry.get("model", ""),
        "builtin": bool(entry.get("builtin")),
        "notes": entry.get("notes", ""),
        "text_len": len(entry.get("text", "")),
        "created_at": entry.get("created_at"),
        "updated_at": entry.get("updated_at"),
    }
    if full:
        out["text"] = entry.get("text", "")
    return out


# --------------------------------------------------------------------------- 查询


def list_templates(
    path: str | os.PathLike[str] | None = None,
    project_root: str | os.PathLike[str] | None = None,
    *,
    full: bool = True,
) -> list[dict[str, Any]]:
    """列出内置 + 用户模板（内置在前，用户在后，各自保持存储顺序）。"""
    store = load_store(path=path, project_root=project_root)
    return [_view(t, full=full) for t in store["templates"] + store["user_templates"]]


def get_template(
    template_id: str,
    path: str | os.PathLike[str] | None = None,
    project_root: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """按 id 取单个模板（含全文）；不存在/非法 id 抛 TemplateNotFoundError。"""
    tid = validate_template_id(template_id)
    store = load_store(path=path, project_root=project_root)
    for entry in store["templates"] + store["user_templates"]:
        if entry["id"] == tid:
            return _view(entry, full=True)
    raise TemplateNotFoundError(f"模板不存在：{tid}")


# 便于调用方使用短名 get(id)
get = get_template


def resolve_analysis_template(
    template_id: str,
    path: str | os.PathLike[str] | None = None,
    project_root: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """解析分析流水线要显式使用的模板，并给出不可伪造的 provenance。

    仅接受 ``task=risk`` 模板（bbox 模板与 SafetyAnalysisPipeline 的 findings
    契约不匹配，拒绝而不是假装生效）。模板正文先过长度/控制字符校验，再过
    反馈侧的提示注入扫描；发现注入信号即拒绝，不把模板送进模型。返回的
    ``version`` 取模板修订时间（无则以库更新时间为准），``sha256`` 是正文摘要。
    """
    tid = validate_template_id(template_id)
    store = load_store(path=path, project_root=project_root)
    entry = next(
        (row for row in store["templates"] + store["user_templates"] if row["id"] == tid),
        None,
    )
    if entry is None:
        raise TemplateNotFoundError(f"模板不存在：{tid}")
    task = validate_task(entry.get("task"))
    targets = ANALYSIS_PROMPT_TARGETS.get(task)
    if not targets:
        raise PromptTemplateError(
            f"模板 task={task} 不适用于分析流水线（仅支持 task=risk）"
        )
    text = validate_text(entry.get("text"))
    try:
        from feedback_tuning_r891 import detect_injection
    except Exception as err:  # noqa: BLE001 - 没有注入扫描器时 fail-closed
        raise PromptTemplateError("提示词注入扫描器不可用，拒绝把用户模板用于分析") from err
    hits = detect_injection(text)
    if hits:
        labels = ",".join(sorted({str(hit.get("pattern") or "injection") for hit in hits}))[:120]
        raise PromptTemplateError(f"模板含疑似指令注入（{labels}），拒绝用于分析")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    version = str(
        entry.get("updated_at") or store.get("updated_at") or store.get("version") or "1"
    )
    return {
        "id": tid,
        "template_id": tid,
        "name": entry.get("name") or tid,
        "task": task,
        "version": version,
        "updated_at": entry.get("updated_at") or store.get("updated_at"),
        "hash": digest,
        "sha256": digest,
        "chars": len(text),
        "text": text,
        "targets": list(targets),
        "builtin": bool(entry.get("builtin")),
        "store_version": store.get("version") or 1,
    }


# --------------------------------------------------------------------------- 用户模板写入


def _name_key(name: str) -> str:
    return _WS_RE.sub(" ", name).strip().casefold()


def _slugify(name: str) -> str:
    norm = unicodedata.normalize("NFKC", name).strip().lower()
    chars: list[str] = []
    for ch in norm:
        if ch.isascii() and (ch.isalnum() or ch in "-_"):
            chars.append(ch)
        elif ch.isspace() or ch in "/\\:：（）()【】[]":
            chars.append("-")
    slug = re.sub(r"-{2,}", "-", "".join(chars)).strip("-_")[:40]
    if not slug:
        slug = "tpl-" + hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]
    return slug


def _new_user_id(store: dict[str, Any], name: str) -> str:
    taken = {t["id"] for t in store["templates"] + store["user_templates"]}
    base = "user_" + _slugify(name)
    base = base[:80].rstrip("-_")
    if base not in taken and base != "user_":
        return base
    digest = hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]
    candidate = f"{base[:71]}-{digest}"
    n = 2
    while candidate in taken:
        candidate = f"{base[:69]}-{digest}-{n}"
        n += 1
    return candidate


def _upsert_user(
    store: dict[str, Any],
    *,
    name: str,
    task: str,
    text: str,
    provider: str,
    model: str,
    notes: str,
    template_id: str | None,
) -> tuple[dict[str, Any], bool]:
    """在已加载的 store 上插入/更新用户模板，返回 (entry, created)。"""
    users = store["user_templates"]
    existing: dict[str, Any] | None = None
    key = _name_key(name)
    if template_id is not None:
        tid = validate_template_id(template_id)
        if not tid.startswith("user_"):
            raise BuiltinTemplateError("内置模板只读；请使用「复制为我的模板」另存为用户模板")
        for entry in users:
            if entry["id"] == tid:
                existing = entry
                break
        if existing is None:
            raise TemplateNotFoundError(f"用户模板不存在：{tid}")
        for entry in users:
            if entry is not existing and _name_key(entry["name"]) == key:
                raise PromptTemplateError(f"已有同名模板「{entry['name']}」，请换一个名称")
    else:
        for entry in users:
            if _name_key(entry["name"]) == key:
                raise PromptTemplateError(
                    f"已有同名模板「{entry['name']}」，请换一个名称；"
                    "如要修改原模板请传它的 template_id"
                )

    now = _now()
    if existing is not None:
        existing.update(
            {
                "name": name,
                "task": task,
                "task_label": TASK_LABELS[task],
                "provider": provider,
                "model": model,
                "notes": notes,
                "text": text,
                "text_len": len(text),
                "builtin": False,
                "updated_at": now,
            }
        )
        existing.setdefault("created_at", now)
        return existing, False

    if len(users) >= MAX_USER_TEMPLATES:
        raise PromptTemplateError(f"我的模板最多保存 {MAX_USER_TEMPLATES} 个，请先删除不用的模板")
    tid = _new_user_id(store, name)
    entry = {
        "id": tid,
        "name": name,
        "task": task,
        "task_label": TASK_LABELS[task],
        "provider": provider,
        "model": model,
        "builtin": False,
        "notes": notes,
        "text": text,
        "text_len": len(text),
        "created_at": now,
        "updated_at": now,
    }
    users.append(entry)
    return entry, True


def save_user_template(
    name: str,
    task: str,
    text: str,
    provider: str = "",
    model: str = "",
    notes: str = "",
    *,
    template_id: str | None = None,
    path: str | os.PathLike[str] | None = None,
    project_root: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """保存用户自定义模板。

    - 不传 ``template_id``：新建 ``user_<slug>``；同名（忽略大小写/多余空白）抛 PromptTemplateError，不覆盖；
    - 传 ``template_id``：更新该 ``user_*`` 条目（可改名/改任务，id 不变）；
      目标不存在 → TemplateNotFoundError；目标是内置/同名冲突 → 报错；
    - 返回保存后的模板（含全文、id、updated_at）。
    """
    name_v = validate_name(name)
    task_v = validate_task(task)
    text_v = validate_text(text)
    provider_v = _line_field(provider or "", "provider", max_len=MAX_FIELD_LEN)
    model_v = _line_field(model or "", "model", max_len=MAX_FIELD_LEN)
    notes_v = _line_field(notes or "", "notes", max_len=MAX_NOTES_LEN)
    if template_id is not None:
        template_id = validate_template_id(template_id)

    p = _resolve_path(path, project_root)
    with _write_guard(p):
        store = load_store(path=p, strict=True)
        entry, created = _upsert_user(
            store,
            name=name_v,
            task=task_v,
            text=text_v,
            provider=provider_v,
            model=model_v,
            notes=notes_v,
            template_id=template_id,
        )
        _atomic_write(p, store)
        out = _view(entry, full=True)
        out["created"] = created
        return out


def delete_user_template(
    template_id: str,
    path: str | os.PathLike[str] | None = None,
    project_root: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """删除一个用户模板；内置模板只读（抛 BuiltinTemplateError）。"""
    tid = validate_template_id(template_id)
    p = _resolve_path(path, project_root)
    with _write_guard(p):
        store = load_store(path=p, strict=True)
        if any(t["id"] == tid for t in store["templates"]):
            raise BuiltinTemplateError("内置模板只读，不能删除；可以删除自己复制出来的用户模板")
        for idx, entry in enumerate(store["user_templates"]):
            if entry["id"] == tid:
                removed = store["user_templates"].pop(idx)
                _atomic_write(p, store)
                return _view(removed, full=True)
        raise TemplateNotFoundError(f"用户模板不存在：{tid}")


def _next_copy_name(store: dict[str, Any], base: str) -> str:
    """自动起副本名：原名（副本）、原名（副本 2）…，绝不覆盖已有用户模板。"""
    taken = {_name_key(t["name"]) for t in store["user_templates"]}
    first = f"{base}（副本）"
    if len(first) <= MAX_NAME_LEN and _name_key(first) not in taken:
        return first
    n = 2
    while True:
        suffix = f"（副本 {n}）"
        candidate = base[: max(1, MAX_NAME_LEN - len(suffix))] + suffix
        if _name_key(candidate) not in taken:
            return candidate
        n += 1


def copy_builtin_to_user(
    template_id: str,
    name: str | None = None,
    *,
    path: str | os.PathLike[str] | None = None,
    project_root: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """复制内置模板为 ``user_*`` 副本（用于编辑）。

    不传 ``name`` 时自动命名「原名（副本）」，已存在则顺延「（副本 2）」…，不覆盖旧副本；
    显式传 ``name`` 时若已有同名用户模板则抛 PromptTemplateError，不覆盖。
    """
    tid = validate_template_id(template_id)
    p = _resolve_path(path, project_root)
    with _write_guard(p):
        store = load_store(path=p, strict=True)
        builtin = next((t for t in store["templates"] if t["id"] == tid), None)
        if builtin is None:
            if any(t["id"] == tid for t in store["user_templates"]):
                raise BuiltinTemplateError("只能复制内置模板；用户模板可直接编辑/另存")
            raise TemplateNotFoundError(f"内置模板不存在：{tid}")
        if name is None:
            copy_name = _next_copy_name(store, builtin["name"])
        else:
            copy_name = validate_name(name)
        entry, created = _upsert_user(
            store,
            name=copy_name,
            task=builtin["task"],
            text=builtin["text"],
            provider=builtin.get("provider", ""),
            model=builtin.get("model", ""),
            notes=builtin.get("notes", ""),
            template_id=None,
        )
        _atomic_write(p, store)
        out = _view(entry, full=True)
        out["copied_from"] = builtin["id"]
        out["created"] = created
        return out


def reset_builtin(
    path: str | os.PathLike[str] | None = None,
    project_root: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """恢复内置模板到出厂定义：内置只读，重新从磁盘读取并返回内置 id 列表。

    - 内置模板没有「被改」状态（API/模块都不提供修改内置的入口），因此这里是
      重新加载磁盘上的内置定义，**不改动**任何用户模板；
    - 用户若要修改内置内容，请用 ``copy_builtin_to_user`` 另存为 ``user_*`` 副本。
    """
    store = load_store(path=path, project_root=project_root)
    return {
        "restored": [t["id"] for t in store["templates"]],
        "count": len(store["templates"]),
        "user_templates_preserved": len(store["user_templates"]),
        "note": "内置模板只读；已从 configs/prompt_templates.json 重新载入内置列表，用户模板未改动。",
    }


__all__ = [
    "SCHEMA",
    "TASKS",
    "TASK_LABELS",
    "MAX_TEXT_LEN",
    "MAX_NAME_LEN",
    "MAX_USER_TEMPLATES",
    "PromptTemplateError",
    "TemplateNotFoundError",
    "BuiltinTemplateError",
    "default_path",
    "load_store",
    "list_templates",
    "get_template",
    "get",
    "save_user_template",
    "delete_user_template",
    "copy_builtin_to_user",
    "reset_builtin",
    "validate_task",
    "validate_name",
    "validate_text",
    "validate_template_id",
]
