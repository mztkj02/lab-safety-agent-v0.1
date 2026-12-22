"""DispatcherLLM r884 — 把 r880 的「真调度器」接成 pipeline 期望的 BaseLLM 接口。

r881 审计的结论：``model_dispatcher_r880.Dispatcher`` 只能单图 ``dispatch_vision``，
而 pipeline / agents 依赖的是 ``llm.py`` 的 ``BaseLLM``：
``analyze_image / analyze_images / complete_json`` + ``calls / mode / model / is_simulated``。
本模块就是这层适配器（不改 pipeline 调用方式）：

    settings（.env / 模型设置）当前模型  -> 候选 1（settings_llm，source=llm_settings）
    configs/llm_profiles.json 里 enabled 且勾了「风险分析(risk)」的档案 -> 候选 2..（source=llm_profile）
    configs/model_registry.json 里 enabled 且有 key 的视觉模型 -> 候选 ...N（source=registry）
    三者按上述顺序合并，同一 (base_url, model) 只保留最靠前的一个。
    Dispatcher(policy=auto, max_attempts=2) 逐个真调；失败换候选；全失败 → 抛 LLMCallError
    → agents 记为 analysis_errors → server 生成 analysis_failed 事件进人审（r884 A）

边界（如实写清）：
- **单图调用**真正走 Dispatcher（候选排序 / 降级 / routing_log）。
- **多图调用**（整图 + 裁剪图，agents 的工具复核轮）超出 r880 的单图接口：只取
  Dispatcher 按策略/健康筛选后的首个候选，用它的多图客户端（不降级、不重试），
  并在 routing_log 里标 ``mode=direct_multi_image``；不再绕过 local_only 读 settings 云端模型。
- ``complete_json``（文本任务）在适配器内按同样的候选顺序/预算循环，同样记 routing_log；
  默认策略 ``use_llm=false`` 时不会被调用。
- r893：调度器返回的 token usage（r880 dispatch 结果里的 ``usage``）会被汇总进
  ``routing_summary()["usage"]`` / ``["usage_log"]``，供 server 记入花费台账；
  多图直连（``direct_multi_image``）通过包装客户端 ``_post`` 取原始响应的 usage。
- 429/超时**不原地重试**（r880 的设计：换候选比原地睡更快）；单候选时立即失败并转人审。
- 不开任何网络请求的开关：``SAFETY_MODEL_DISPATCH=0`` 回退到 r884 之前的
  ``get_llm`` 直连路径（见 llm.py）。
"""

from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

try:  # 包内导入（python -m src.xxx）
    from .llm import (
        AnthropicVisionLLM,
        BaseLLM,
        OpenAICompatibleVisionLLM,
        anthropic_response_text,
        extract_json,
        is_anthropic_endpoint,
        load_llm_settings,
        _scrub_error_text,
    )
    from .model_dispatcher_r880 import (
        VALID_POLICIES,
        AnthropicBackend,
        Dispatcher,
        OpenAICompatBackend,
        VisionBackend,
        _usage_from_raw,
        backend_from_llm_settings,
        build_backends_from_registry,
        classify_error,
        describe_policy,
    )
except ImportError:  # src/ 直接进 sys.path（server / pipeline 的用法）
    from llm import (  # type: ignore[no-redef]
        AnthropicVisionLLM,
        BaseLLM,
        OpenAICompatibleVisionLLM,
        anthropic_response_text,
        extract_json,
        is_anthropic_endpoint,
        load_llm_settings,
        _scrub_error_text,
    )
    from model_dispatcher_r880 import (  # type: ignore[no-redef]
        VALID_POLICIES,
        AnthropicBackend,
        Dispatcher,
        OpenAICompatBackend,
        VisionBackend,
        _usage_from_raw,
        backend_from_llm_settings,
        build_backends_from_registry,
        classify_error,
        describe_policy,
    )

SCHEMA = "dispatcher-llm-r884-v1"
DEFAULT_POLICY = "auto"
DEFAULT_MAX_ATTEMPTS = 2

_FALSY = {"0", "false", "no", "off", "n"}
_TRUTHY = {"1", "true", "yes", "on", "y"}


class LLMCallError(RuntimeError):
    """调度器所有候选都失败（或调用意外失败）时抛出的明确错误。

    属性 ``routing`` 保存这次失败的 routing_log（已脱敏：不含 key/图片/prompt 全文）；
    agents 的 except 会把它写进 ``analysis_errors``，server 据此生成 analysis_failed 事件。
    """

    def __init__(self, message: str, *, routing: Optional[Mapping[str, Any]] = None, task: str = ""):
        super().__init__(message)
        self.routing: Dict[str, Any] = dict(routing or {})
        self.task = task or str(self.routing.get("task") or "")


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _int_env(env: Mapping[str, str], name: str, default: int) -> int:
    try:
        value = int(str(env.get(name, "")).strip())
    except (TypeError, ValueError):
        return int(default)
    return value if value >= 0 else int(default)


def normalize_policy(policy: Any) -> str:
    key = str(policy or "").strip().lower()
    if not key:
        return DEFAULT_POLICY
    if key not in VALID_POLICIES:
        raise ValueError(f"未知 policy {policy!r}；支持：{', '.join(VALID_POLICIES)}")
    return key


def dispatcher_enabled(env: Optional[Mapping[str, str]] = None) -> bool:
    """默认开启（接线即生效）；``SAFETY_MODEL_DISPATCH=0`` 回退旧直连路径。"""
    source = os.environ if env is None else env
    raw = str(source.get("SAFETY_MODEL_DISPATCH", "1")).strip().lower()
    return raw not in _FALSY


# ---------------------------------------------------------------------------
# 候选后端：settings 当前模型 → profiles(risk) → registry enabled（去重）
# ---------------------------------------------------------------------------

_SOURCE_LABELS = {
    "llm_settings": "settings 当前模型（.env / 模型设置）",
    "llm_profile": "模型档案（配了「风险分析 risk」用途）",
    "registry": "registry enabled 且有 key",
}


def _candidate_key(backend: Any) -> tuple[str, str]:
    """去重键：同一 (base_url, model) 只留最靠前的一个（大小写/末尾斜杠归一）。"""
    return (
        str(getattr(backend, "base_url", "") or "").strip().rstrip("/").lower(),
        str(getattr(backend, "model", "") or "").strip().lower(),
    )


def _candidate_source_row(
    backend: Any, source: str, *, profile_id: Optional[str] = None, note: Optional[str] = None,
) -> Dict[str, Any]:
    row: Dict[str, Any] = {
        "backend": backend.name,
        "kind": backend.kind,
        "model": backend.model,
        "base_url": backend.base_url,
        "source": source,
        "source_label": _SOURCE_LABELS.get(source, source),
    }
    if profile_id:
        row["profile_id"] = profile_id
        row["source_label"] = f"模型档案 · {profile_id}（勾了「风险分析 risk」用途）"
    if note:
        row["note"] = note
    return row


def build_candidate_backends(
    *,
    settings: Optional[Mapping[str, Any]] = None,
    project_root: Optional[Path] = None,
    policy: Optional[str] = None,
    timeout: Optional[int] = None,
    max_tokens: Optional[int] = None,
    env: Optional[Mapping[str, str]] = None,
    profiles_path: Optional[Path] = None,
    profiles_config_path: Optional[Path] = None,
) -> tuple[List[VisionBackend], Dict[str, Any]]:
    """构造候选（不发请求、不建连接；key 只来自 settings / 环境变量 / 档案，不回显）。

    r893 候选顺序：settings 当前模型 → ``model_profiles_r888.profiles_for("risk")``
    （enabled + 勾了 risk + 有 key 或是本机端点，按用户保存顺序）→ registry enabled。
    同一 (base_url, model) 只保留最靠前的一个。没有 risk 档案时与 r884 完全一致。
    ``notes["candidate_sources"]`` 逐候选写明来源（llm_settings / llm_profile+profile_id / registry）。
    """
    source_env: Mapping[str, str] = os.environ if env is None else env
    settings = dict(settings or load_llm_settings(project_root))
    policy = normalize_policy(policy or source_env.get("SAFETY_MODEL_DISPATCH_POLICY") or DEFAULT_POLICY)
    timeout = _int_env(source_env, "SAFETY_LLM_TIMEOUT", 120) if timeout is None else int(timeout)
    max_tokens = _int_env(source_env, "SAFETY_LLM_MAX_TOKENS", 0) if max_tokens is None else int(max_tokens)

    notes: Dict[str, Any] = {
        "schema": SCHEMA,
        "policy": policy,
        "policy_hint": describe_policy(policy),
        "settings_candidate": None,
        "profiles": None,
        "registry": None,
        "deduped": [],
        "candidate_sources": [],
    }
    model = str(settings.get("model") or "").strip()
    base_url = str(settings.get("base_url") or "").strip()
    key = str(settings.get("api_key") or "").strip()
    provider = str(settings.get("provider") or "openai").strip() or "openai"
    protocol = "anthropic" if is_anthropic_endpoint(provider, base_url) else "openai"

    backends: List[VisionBackend] = []
    used: Dict[tuple[str, str], str] = {}

    def _dup_reason(k: tuple[str, str]) -> str:
        return f"与前面的候选重复（同一 base_url+model，保留 {used.get(k) or '—'}）"

    # ---- 1) settings 当前模型（r880 冻结 helper；识别 Anthropic / 本机 Ollama）----
    settings_backend: Optional[VisionBackend] = None
    settings_skipped: List[Dict[str, Any]] = []
    try:
        settings_backend = backend_from_llm_settings(
            settings, name="settings_llm", timeout=timeout, max_tokens=max_tokens,
            env=source_env,
        )
    except Exception as exc:  # noqa: BLE001 - settings 构造失败不阻断 profiles / registry 候选
        settings_skipped.append({
            "id": "settings_llm",
            "reason": f"settings 后端构造失败：{type(exc).__name__}: {exc}"[:200],
        })
        settings_backend = None

    # 没配 key 且不是本机端点 → 不把 settings 当候选（否则会以 config 错失败；
    # 正确行为是回落到 MockLLM 并由 server 明确标「未配置 key 的 mock」）。
    settings_usable = bool(settings_backend is not None and (
        settings_backend.kind == "local" or settings_backend.key_configured()
    ))
    if settings_backend is not None and not settings_usable:
        settings_skipped.append({"id": "settings_llm", "reason": "未配置 API Key（SAFETY_LLM_API_KEY / 模型设置）"})
        settings_backend = None
        settings_usable = False

    if settings_backend is not None:
        backends.append(settings_backend)
        used[_candidate_key(settings_backend)] = settings_backend.name
        notes["candidate_sources"].append(_candidate_source_row(settings_backend, "llm_settings"))
        notes["settings_candidate"] = {
            "included": True, "backend": settings_backend.name, "model": settings_backend.model,
            "base_url": settings_backend.base_url,
            "protocol": protocol if settings_backend.kind != "local" else "local",
            "kind": settings_backend.kind, "key_env": "SAFETY_LLM_API_KEY",
            "key_configured": settings_backend.key_configured(),
        }
    else:
        notes["settings_candidate"] = {
            "included": False, "model": model, "base_url": base_url, "protocol": protocol,
            "reason": ("未配置 API Key（SAFETY_LLM_API_KEY / 模型设置）"
                       if not key and not source_env.get("SAFETY_LLM_API_KEY") else "settings 后端不可用"),
        }

    # ---- 2) 多模型档案：追加 profiles_for("risk")（enabled + 勾了 risk）----
    profiles_notes: Dict[str, Any] = {
        "enabled": False, "task": "risk",
        "source": "model_profiles_r888.profiles_for('risk')",
        "built": [], "skipped": [], "error": None,
    }
    p_root = Path(project_root) if project_root is not None else None
    p_path = Path(profiles_path) if profiles_path is not None else (
        p_root / "configs" / "llm_profiles.json" if p_root is not None else None
    )
    p_cfg = Path(profiles_config_path) if profiles_config_path is not None else (
        p_root / "configs" / "llm_config.json" if p_root is not None else None
    )
    try:
        import model_profiles_r888 as _mp
    except Exception as exc:  # noqa: BLE001 - profiles 模块不可用不能阻断旧候选
        profiles_notes["error"] = f"model_profiles_r888 不可用：{type(exc).__name__}"
    else:
        profiles_notes["enabled"] = True
        try:
            views = _mp.profiles_for("risk", path=p_path, config_path=p_cfg)
        except Exception as exc:  # noqa: BLE001 - 档案文件损坏 → 退回旧候选
            views = []
            profiles_notes["error"] = f"{type(exc).__name__}: {exc}"[:200]
        if views:
            try:
                p_cands = _mp.to_dispatcher_candidates(
                    "risk", path=p_path, config_path=p_cfg, require_key=True)
                p_backends = _mp.to_dispatcher_backends(
                    "risk", path=p_path, config_path=p_cfg,
                    timeout=timeout, max_tokens=max_tokens, require_key=True)
            except Exception as exc:  # noqa: BLE001
                p_cands, p_backends = [], []
                profiles_notes["error"] = f"{type(exc).__name__}: {exc}"[:200]
            by_id: Dict[str, VisionBackend] = {}
            for b in p_backends:
                note = str(getattr(b, "note", "") or "")
                pid = note.split(":", 1)[1] if note.startswith("llm_profile:") else ""
                if pid and pid not in by_id:
                    by_id[pid] = b
            cand_ids = {str(c.get("profile_id") or c.get("id") or "") for c in p_cands}
            for view in views:
                vid = str(view.get("id") or "")
                backend = by_id.get(vid)
                if backend is None:
                    profiles_notes["skipped"].append({
                        "id": vid, "source": "llm_profile",
                        "reason": ("未配置 API Key（远程档案需填 Key；本机端点除外）"
                                   if vid not in cand_ids else "后端构造失败（见日志；不泄露 Key）"),
                    })
                    continue
                ck = _candidate_key(backend)
                if ck in used:
                    profiles_notes["skipped"].append({
                        "id": vid, "source": "llm_profile", "reason": _dup_reason(ck),
                        "duplicate_of": used.get(ck),
                    })
                    continue
                used[ck] = backend.name
                backends.append(backend)
                profiles_notes["built"].append({
                    "id": vid, "profile_id": vid, "name": view.get("name") or vid,
                    "backend": backend.name,
                    "kind": backend.kind, "model": backend.model,
                    "base_url": backend.base_url, "source": "llm_profile",
                })
                notes["candidate_sources"].append(_candidate_source_row(
                    backend, "llm_profile", profile_id=vid,
                    note=str(getattr(backend, "note", "") or ""),
                ))
    notes["profiles"] = profiles_notes

    # ---- 3) registry enabled 且有 key 的视觉模型（r880 冻结 helper）----
    try:
        raw_reg_backends, reg_notes = build_backends_from_registry(
            policy=policy, env=source_env, timeout=timeout, max_tokens=max_tokens,
            require_key=True, include_llm_settings=False, llm_backend_name="settings_llm",
        )
    except Exception as exc:  # noqa: BLE001 - registry 损坏不能阻断当前配置模型 / 档案
        raw_reg_backends, reg_notes = [], {
            "built": [], "skipped": [], "error": f"{type(exc).__name__}: {exc}"[:200]}
    skipped = list(settings_skipped) + list(reg_notes.get("skipped") or [])
    reg_built_by_name = {
        str(x.get("backend")): dict(x) for x in (reg_notes.get("built") or []) if isinstance(x, Mapping)
    }
    registry_built: List[Dict[str, Any]] = []
    for backend in raw_reg_backends:
        entry = reg_built_by_name.get(backend.name, {
            "id": backend.name, "backend": backend.name, "kind": backend.kind, "model": backend.model})
        ck = _candidate_key(backend)
        if ck in used:
            skipped.append({"id": entry.get("id") or backend.name, "reason": _dup_reason(ck)})
            continue
        used[ck] = backend.name
        backends.append(backend)
        entry.setdefault("backend", backend.name)
        entry["source"] = "registry"
        registry_built.append(entry)
        notes["candidate_sources"].append(_candidate_source_row(
            backend, "registry", note=str(getattr(backend, "note", "") or "")))

    notes["registry"] = {
        "built": registry_built,
        "skipped": skipped,
        "error": reg_notes.get("error"),
    }
    deduped = [x for x in skipped if "重复" in str(x.get("reason") or "")]
    deduped += [x for x in profiles_notes["skipped"] if "重复" in str(x.get("reason") or "")]
    notes["deduped"] = deduped
    notes["candidate_order"] = [b.name for b in backends]
    notes["candidate_count"] = len(backends)
    return backends, notes


# ---------------------------------------------------------------------------
# token usage 汇总（r893：在线 analyze 的 usage → 花费）
# ---------------------------------------------------------------------------


def _norm_usage(usage: Any) -> Dict[str, int]:
    """把 OpenAI/Anthropic 两种 usage 归一到 prompt/completion/total；无有效数字 → {}。"""
    if not isinstance(usage, Mapping):
        return {}
    prompt = usage.get("prompt_tokens")
    if prompt is None:
        prompt = usage.get("input_tokens")
    completion = usage.get("completion_tokens")
    if completion is None:
        completion = usage.get("output_tokens")
    if prompt is None and completion is None:
        # R3-LLM-06：只有 total_tokens 的网关 usage 不能整条丢（花费台账漏记）
        total = usage.get("total_tokens")
        try:
            t = int(total)
        except (TypeError, ValueError):
            return {}
        if t <= 0:
            return {}
        return {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": t}
    try:
        p = max(0, int(prompt or 0))
        c = max(0, int(completion or 0))
    except (TypeError, ValueError):
        return {}
    if p == 0 and c == 0:
        # R12-CORE-01：已归一的 total-only dict 再过一次 _norm_usage 会把 total 抹掉 → 幂等
        try:
            _t = int(usage.get("total_tokens") or 0)
        except (TypeError, ValueError):
            return {}
        if _t > 0:
            return {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": _t}
        return {}
    return {"prompt_tokens": p, "completion_tokens": c, "total_tokens": p + c}


def _attempt_usage(attempt: Any) -> Dict[str, int]:
    """从一条 attempt 摘要取 usage（兼容已归一字段与嵌套原始 usage）。"""
    if not isinstance(attempt, Mapping):
        return {}
    raw = attempt.get("usage")
    if not isinstance(raw, Mapping):
        return {}
    return _norm_usage(raw) or _norm_usage(_usage_from_raw(raw))


def _capture_client_usage(client: Any, sink: Dict[str, Any]) -> None:
    """包装客户端 ``_post`` 抓原始响应的 usage（多图直连路径用；不改 llm.py）。"""
    post = getattr(client, "_post", None)
    if not callable(post):
        return
    if getattr(post, "_usage_capture_wrapped", False):
        # R3-LLM-05：已经包过 → 只把 sink 指到这次调用的 dict，不再套一层
        holder = getattr(post, "_usage_capture_holder", None)
        if isinstance(holder, dict):
            holder["sink"] = sink
        return
    holder = {"sink": sink}

    def _wrapped(*args: Any, **kwargs: Any) -> Any:
        raw = post(*args, **kwargs)
        try:
            norm = _norm_usage(_usage_from_raw(raw if isinstance(raw, Mapping) else None))
        except Exception:  # noqa: BLE001 - 取 usage 失败不能影响正常调用
            norm = {}
        if norm:
            target = holder.get("sink")
            if isinstance(target, dict):
                target["usage"] = norm
        return raw

    _wrapped._usage_capture_wrapped = True  # type: ignore[attr-defined]
    _wrapped._usage_capture_holder = holder  # type: ignore[attr-defined]
    try:
        client._post = _wrapped
    except Exception:  # noqa: BLE001 - 只读/无 __dict__ 的客户端就放弃采集
        pass


# ---------------------------------------------------------------------------
# BaseLLM 适配器
# ---------------------------------------------------------------------------


class DispatcherLLM(BaseLLM):
    """把 ``Dispatcher`` 包成 pipeline 认得的 LLM 对象（单图真调度、全失败抛错）。"""

    mode = "api"

    def __init__(
        self,
        settings: Optional[Mapping[str, Any]] = None,
        *,
        project_root: Optional[Path] = None,
        policy: Optional[str] = None,
        max_attempts: Optional[int] = None,
        backends: Optional[Sequence[VisionBackend]] = None,
        notes: Optional[Mapping[str, Any]] = None,
        dispatcher: Optional[Dispatcher] = None,
        ledger_path: Optional[str | os.PathLike[str]] = None,
    ) -> None:
        self.settings = dict(settings or load_llm_settings(project_root))
        self.project_root = Path(project_root) if project_root else None
        self.policy = normalize_policy(policy or os.getenv("SAFETY_MODEL_DISPATCH_POLICY") or DEFAULT_POLICY)
        if max_attempts is None:
            max_attempts = _int_env(os.environ, "SAFETY_MODEL_DISPATCH_ATTEMPTS", DEFAULT_MAX_ATTEMPTS)
        self.max_attempts = max(1, int(max_attempts))
        self.dispatcher = dispatcher
        if backends is None:
            if dispatcher is not None:
                backends = list(getattr(dispatcher, "backends", []) or [])
            else:
                backends, notes = build_candidate_backends(
                    settings=self.settings, project_root=project_root, policy=self.policy,
                )
        self.backends: List[VisionBackend] = list(backends or [])
        self.notes: Dict[str, Any] = dict(notes or {})
        if self.dispatcher is None:
            if ledger_path is None:
                ledger_path = os.getenv("SAFETY_DISPATCH_LEDGER") or None
            self.dispatcher = Dispatcher(
                self.backends, policy=self.policy, max_attempts=self.max_attempts,
                ledger_path=ledger_path,
            )
        self.configured_model = str(self.settings.get("model") or "").strip()
        self.calls = 0
        self.routing_logs: List[Dict[str, Any]] = []
        # r893：每次成功调用的 token usage（供 server 记入 cost_tracker_r885 台账）
        self.usage_log: List[Dict[str, Any]] = []
        self._usage_totals: Dict[str, int] = {
            "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0,
        }
        self.last_routing: Optional[Dict[str, Any]] = None
        self._model_used = ""
        self._fallback_used = False
        self._lock = threading.Lock()

    # ---- 给 pipeline / server / report 看 ----
    @property
    def model(self) -> str:  # type: ignore[override]
        return self._model_used or self.configured_model or "dispatcher"

    @property
    def is_simulated(self) -> bool:  # type: ignore[override]
        return False

    def _secret_values(self) -> List[str]:
        """错误落报告前需要擦除的当前凭据（settings + 所有后端，不输出）。"""
        out: List[str] = []
        for value in [self.settings.get("api_key")]:
            if isinstance(value, str) and value and value not in out:
                out.append(value)
        for backend in self.backends:
            try:
                value = backend.resolve_api_key()
            except Exception:  # noqa: BLE001
                continue
            if isinstance(value, str) and value and value not in out:
                out.append(value)
        return out

    def candidates(self) -> Dict[str, Any]:
        """纯查询（不发请求）：当前候选 / 被排除及原因。"""
        try:
            plan = self.dispatcher.candidates()
        except Exception as exc:  # noqa: BLE001
            return {"selected": [], "excluded": [], "budget": 0,
                     "error": _scrub_error_text(f"{type(exc).__name__}: {exc}", self._secret_values())[:200],
                    "policy": self.policy}
        return {
            "policy": plan.get("policy", self.policy),
            "budget": plan.get("budget", 0),
            "selected": [
                {"backend": b.name, "kind": b.kind, "model": b.model, "base_url": b.base_url,
                 "health": b.health, "cost_tier": b.cost_tier,
                 "key_configured": b.key_configured()}
                for b in (plan.get("selected") or [])
            ],
            "excluded": list(plan.get("excluded") or []),
        }

    def routing_summary(self, *, consume: bool = True) -> Dict[str, Any]:
        """返回自上次汇总以来的本轮 routing/usage（默认消费清空窗口）。

        pipeline 在每次 analyze 末尾调用一次，因此报告只包含本次图片/视频的调用；
        不能把同一 Pipeline 复用的历史调用、usage 和 fallback 状态串进下一份报告。
        ``consume=False`` 供只读查看，不切分本轮窗口。
        """
        with self._lock:
            calls = [dict(c) for c in self.routing_logs]
            usage_log = [dict(u) for u in self.usage_log]
            usage_totals = dict(self._usage_totals)
            model_used = self._model_used or None
            fallback_flag = self._fallback_used
            if consume:
                self.routing_logs.clear()
                self.usage_log.clear()
                for usage_key in self._usage_totals:
                    self._usage_totals[usage_key] = 0
                self._model_used = ""
                self._fallback_used = False
        plan = self.candidates()
        attempts_total = sum(len(c.get("attempts") or []) for c in calls)
        fallback_calls = sum(1 for c in calls if c.get("fallback_used"))
        failed_calls = sum(1 for c in calls if c.get("ok") is False or c.get("fallback") == "human_review")
        return {
            "schema": SCHEMA,
            "enabled": True,
            "policy": self.policy,
            "policy_hint": describe_policy(self.policy),
            "max_attempts": self.max_attempts,
            "configured_model": self.configured_model or None,
            "model_used": model_used,
            "calls": len(calls),
            "attempts_total": attempts_total,
            "fallback_used": bool(fallback_flag or fallback_calls),
            "fallback_calls": fallback_calls,
            "failed_calls": failed_calls,
            "fallback": "human_review" if failed_calls else None,
            "ok": failed_calls == 0,
            "total_latency_s": round(sum(float(c.get("total_latency_s") or 0.0) for c in calls), 4),
            "candidate_order": [item.get("backend") for item in plan.get("selected") or []],
            "excluded": plan.get("excluded") or [],
            "model_options": [b.describe() for b in self.backends],
            "candidate_sources": [dict(x) for x in (self.notes.get("candidate_sources") or [])
                                  if isinstance(x, Mapping)],
            "usage": {**usage_totals, "calls_with_usage": len(usage_log),
                      "calls": len(calls)},
            "usage_log": usage_log,
            "routing_log": calls,
            "notes": self.notes,
        }

    # ---- 内部：记录一次调用 ----
    def _record(self, task: str, routing: Optional[Mapping[str, Any]], *, ok: bool,
                model_used: Optional[str] = None) -> Dict[str, Any]:
        log: Dict[str, Any] = dict(routing or {})
        log.setdefault("task", task)
        log["ok"] = bool(ok)
        if not log.get("ts"):
            log["ts"] = _now_iso()
        with self._lock:
            self.routing_logs.append(log)
            self.last_routing = log
            if ok and model_used:
                self._model_used = str(model_used)
                if log.get("fallback_used"):
                    self._fallback_used = True
        return log

    def _record_usage(self, task: str, model: Optional[str], usage: Any) -> Optional[Dict[str, Any]]:
        """记一笔 token usage（仅内存；写台账由 server 的 /api/analyze 统一做）。"""
        norm = _norm_usage(usage)
        if not norm:
            return None
        entry: Dict[str, Any] = {
            "ts": _now_iso(), "task": str(task or ""),
            "model": str(model or self.model or "unknown"), **norm,
        }
        with self._lock:
            self.usage_log.append(entry)
            for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                self._usage_totals[key] += int(entry[key])
        return entry

    # ---- 内部：单图真调度 ----
    def _dispatch_vision_call(self, task: str, prompt: str, path: Path) -> Dict[str, Any]:
        res = self.dispatcher.dispatch_vision(task, str(path), prompt, expect_json=True)
        attempts = res.get("attempts") or []
        # routing_log 的 chosen/model_used 是「后端名」（如 settings_llm）；report.config.model 要的是
        # 真实模型名（如 glm-4v-flash），从成功 attempt 的 model 字段取。
        model_name = next((str(a.get("model")) for a in reversed(attempts)
                           if isinstance(a, Mapping) and a.get("ok") and a.get("model")), None)
        if not model_name and res.get("ok"):
            model_name = next((b.model for b in self.backends if b.name == res.get("model_used")), None) \
                or res.get("model_used")
        usage_rows: List[tuple[str, Dict[str, int]]] = []
        for attempt in attempts:
            attempt_tokens = _attempt_usage(attempt)
            if attempt_tokens:
                usage_rows.append((
                    str(attempt.get("model") or model_name or "unknown"), attempt_tokens,
                ))
        if usage_rows:
            usage = {
                key: sum(int(row[key]) for _, row in usage_rows)
                for key in ("prompt_tokens", "completion_tokens", "total_tokens")
            }
        else:
            usage = _norm_usage(res.get("usage"))
            if usage:
                usage_rows = [(str(model_name or res.get("model_used") or "unknown"), usage)]
        routing = res.get("routing_log")
        if usage and isinstance(routing, dict):
            routing["usage"] = dict(usage)
        log = self._record(task, routing, ok=bool(res.get("ok")), model_used=model_name)
        for usage_model, usage_row in usage_rows:
            # usage 已拿到 = 这次调用已计费；即使后续 JSON 解析失败也要记账。
            self._record_usage(task, usage_model, usage_row)
        if res.get("ok"):
            data = res.get("data")
            if isinstance(data, dict):
                self.calls += 1
                return data
            try:
                parsed = extract_json(str(res.get("text") or ""))
            except ValueError as exc:
                raise LLMCallError(
                    f"模型返回内容不是 JSON 对象（task={task}）；已标记 fallback=human_review",
                    routing=log, task=task,
                ) from exc
            if not isinstance(parsed, dict):
                raise LLMCallError(
                    f"模型返回的 JSON 不是对象（task={task}）；已标记 fallback=human_review",
                    routing=log, task=task,
                )
            self.calls += 1
            return parsed

        if not attempts:
            raise LLMCallError(
                f"模型调用失败（task={task}；无可用候选：未配置可用模型或全部被策略/健康条件排除；"
                f"fallback=human_review）",
                routing=log, task=task,
            )
        kinds = "/".join(dict.fromkeys(str(a.get("error_kind") or "unknown") for a in attempts)) or "unknown"
        first_err = next((str(a.get("error") or "") for a in attempts if a.get("error")), "")
        first_err = _scrub_error_text(first_err, self._secret_values())
        msg = (
            f"模型调用失败（task={task}；{len(attempts)} 个候选均失败：{kinds}；"
            f"fallback=human_review）"
        )
        if first_err:
            msg += f"；首错：{first_err[:200]}"
        raise LLMCallError(msg, routing=log, task=task)

    # ---- 内部：多图直连（r880 dispatcher 只支持单图） ----
    def _pick_multi_image_backend(self) -> Any:
        """多图只取当前策略/健康筛选后的首个候选；无候选时 fail closed。"""
        try:
            plan = self.dispatcher.candidates()
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(
                _scrub_error_text(
                    f"多图候选计算失败：{type(exc).__name__}: {exc}", self._secret_values(),
                )[:200]
            ) from exc
        selected = plan.get("selected") or []
        if not selected:
            raise RuntimeError("多图调用无可用候选（策略/健康条件排除），拒绝回退 settings 云端")
        return selected[0]

    def _build_direct_client(self) -> Any:
        # 用策略选中的后端自己的多图客户端；不能绕过 local_only/api_only/健康过滤直接读 settings。
        return self._pick_multi_image_backend().make_client()

    def _direct_multi_image(self, task: str, prompt: str, paths: Sequence[Path]) -> Dict[str, Any]:
        started = time.perf_counter()
        try:
            backend = self._pick_multi_image_backend()
        except Exception:  # 失败日志仍需可写；友好错误由 _build_direct_client 抛到下方统一包装
            backend = None
        name = str(getattr(backend, "name", "") or "settings_llm")
        model = (
            str(getattr(backend, "model", "") or "").strip()
            if backend is not None
            else str(self.settings.get("model") or "").strip()
        )
        log: Dict[str, Any] = {
            "schema": SCHEMA, "ts": _now_iso(), "task": task, "mode": "direct_multi_image",
            "policy": self.policy, "candidates": [name], "chosen": None, "attempts": [],
            "fallback_used": False, "fallback": None,
            "reason": "多图调用（整图+裁剪图）超出 r880 Dispatcher 单图接口，使用策略允许的首个候选（不降级）",
            "total_latency_s": 0.0,
        }
        usage_sink: Dict[str, Any] = {}
        try:
            client = self._build_direct_client()
            _capture_client_usage(client, usage_sink)
            data = client.analyze_images(prompt, list(paths), task=task)
            if not isinstance(data, dict):
                raise ValueError("模型返回不是 JSON 对象")
            usage = _norm_usage(usage_sink.get("usage"))
            log.update({
                "ok": True, "chosen": name,
                "total_latency_s": round(time.perf_counter() - started, 4),
            })
            if usage:
                log["usage"] = dict(usage)
            self._record(task, log, ok=True, model_used=model)
            if usage:
                self._record_usage(task, model, usage)
            self.calls += 1
            return data
        except Exception as exc:  # noqa: BLE001 - 统一折叠成明确错误
            safe_error = _scrub_error_text(
                f"{type(exc).__name__}: {exc}", self._secret_values(),
            )
            log.update({
                "ok": False, "fallback": "human_review",
                "error_kind": classify_error(exc),
                "error": safe_error[:300],
                "total_latency_s": round(time.perf_counter() - started, 4),
            })
            # R11-CORE-04：_post 已拿到 usage 后解析失败也要记账（与单图路径一致）
            try:
                _u = _norm_usage(usage_sink.get("usage"))
                if _u:
                    log["usage"] = dict(_u)
                    self._record_usage(task, model, _u)
            except Exception:  # noqa: BLE001
                pass
            self._record(task, log, ok=False)
            raise LLMCallError(
                f"多图模型调用失败（task={task}；模型 {model}；fallback=human_review）："
                f"{safe_error}"[:400],
                routing=log, task=task,
            ) from exc

    # ---- BaseLLM 接口 ----
    def analyze_image(self, prompt: str, image_path: Path, task: str = "perception") -> Dict[str, Any]:
        return self.analyze_images(prompt, [Path(image_path)], task=task)

    def analyze_images(self, prompt: str, image_paths: List[Path], task: str = "perception") -> Dict[str, Any]:
        paths = [Path(p) for p in (image_paths or [])]
        if not paths:
            raise ValueError("analyze_images 需要至少一张图片")
        if len(paths) == 1:
            return self._dispatch_vision_call(task, prompt, paths[0])
        return self._direct_multi_image(task, prompt, paths)

    def complete_json(self, system: str, user: str) -> Dict[str, Any]:
        """文本任务：按同样的候选顺序 / 预算逐个真调（默认策略下不会被调用）。"""
        started = time.perf_counter()
        task = "complete_json"
        try:
            plan = self.dispatcher.candidates()
        except Exception as exc:  # noqa: BLE001
            plan = {"selected": [], "excluded": [], "budget": 0, "policy": self.policy}
            plan_error = _scrub_error_text(
                f"{type(exc).__name__}: {exc}", self._secret_values(),
            )[:200]
        else:
            plan_error = None
        ordered = (plan.get("selected") or [])[: int(plan.get("budget") or 0)]
        attempts: List[Dict[str, Any]] = []
        chosen: Optional[VisionBackend] = None
        text = ""
        parsed: Optional[Dict[str, Any]] = None
        attempt_usages: List[tuple[str, Dict[str, int]]] = []
        for backend in ordered:
            attempt_started = time.perf_counter()
            raw: Any = None
            attempt_usage: Dict[str, int] = {}
            try:
                client = backend.make_client()
                if isinstance(backend, AnthropicBackend):
                    raw = client._post(  # noqa: SLF001 - 同仓库内部协作
                        [{"role": "user", "content": [{"type": "text", "text": user}]}], system=system,
                    )
                    attempt_usage = _norm_usage(
                        _usage_from_raw(raw if isinstance(raw, Mapping) else None)
                    )
                    if attempt_usage:
                        attempt_usages.append((backend.model, dict(attempt_usage)))
                    text = anthropic_response_text(raw)
                else:
                    raw = client._post(  # noqa: SLF001
                        [{"role": "system", "content": system}, {"role": "user", "content": user}],
                        response_format=True,
                    )
                    attempt_usage = _norm_usage(
                        _usage_from_raw(raw if isinstance(raw, Mapping) else None)
                    )
                    if attempt_usage:
                        attempt_usages.append((backend.model, dict(attempt_usage)))
                    text = client._content(raw)  # noqa: SLF001
                candidate_data = extract_json(text)
                if not isinstance(candidate_data, dict):
                    raise ValueError("模型返回的 JSON 不是对象")
                parsed = candidate_data
                attempt_row: Dict[str, Any] = {
                    "backend": backend.name, "kind": backend.kind, "model": backend.model,
                    "ok": True, "latency_s": round(time.perf_counter() - attempt_started, 4),
                    "error_kind": None, "error_kind_zh": "", "error": None,
                }
                if attempt_usage:
                    attempt_row["usage"] = dict(attempt_usage)
                attempts.append(attempt_row)
                chosen = backend
                break
            except Exception as exc:  # noqa: BLE001 - 换候选，不中断
                kind = classify_error(exc)
                safe_error = _scrub_error_text(
                    f"{type(exc).__name__}: {exc}", self._secret_values(),
                )[:500]
                attempt_row = {
                    "backend": backend.name, "kind": backend.kind, "model": backend.model,
                    "ok": False, "latency_s": round(time.perf_counter() - attempt_started, 4),
                    "error_kind": kind, "error_kind_zh": "",
                    "error": safe_error,
                }
                if attempt_usage:
                    attempt_row["usage"] = dict(attempt_usage)
                attempts.append(attempt_row)
        fallback_used = bool(chosen is not None and len(attempts) > 1)
        if chosen is not None:
            ok, fallback, reason = True, None, (
                "首个候选即成功" if len(attempts) == 1 else f"第 {len(attempts)} 个候选成功（前 {len(attempts) - 1} 个失败后降级）"
            )
        elif not ordered:
            ok, fallback, reason = False, "human_review", "无可用候选，转人工复核"
        else:
            ok, fallback = False, "human_review"
            kinds = "/".join(dict.fromkeys(str(a.get("error_kind") or "unknown") for a in attempts))
            reason = f"{len(attempts)} 个候选全部失败（{kinds}），转人工复核"
        log: Dict[str, Any] = {
            "schema": SCHEMA, "ts": _now_iso(), "task": task, "policy": self.policy,
            "candidates": [b.name for b in (plan.get("selected") or [])],
            "excluded": plan.get("excluded") or [],
            "attempt_budget": plan.get("budget", 0),
            "attempts": attempts, "tried": [a["backend"] for a in attempts],
            "error_kinds": [a.get("error_kind") or "ok" for a in attempts],
            "chosen": chosen.name if chosen else None,
            "reason": reason, "fallback_used": fallback_used, "fallback": fallback,
            "total_latency_s": round(time.perf_counter() - started, 4),
            "text_chars": len(text or ""),
        }
        if plan_error:
            log["plan_error"] = plan_error
        total_usage: Dict[str, int] = {}
        for _, usage in attempt_usages:
            for usage_key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                total_usage[usage_key] = total_usage.get(usage_key, 0) + int(usage.get(usage_key) or 0)
        if total_usage:
            log["usage"] = dict(total_usage)
        self._record(task, log, ok=ok, model_used=chosen.model if chosen else None)
        for usage_model, usage in attempt_usages:
            self._record_usage(task, usage_model or "unknown", usage)
        if ok and parsed is not None:
            self.calls += 1
            return parsed
        err = next((str(a.get("error") or "") for a in attempts if a.get("error")), "")
        raise LLMCallError(
            f"文本模型调用失败（task={task}；{len(attempts)} 个候选均失败；fallback=human_review）"
            + (f"；首错：{err[:200]}" if err else ""),
            routing=log, task=task,
        )


def build_dispatcher_llm(
    *,
    settings: Optional[Mapping[str, Any]] = None,
    project_root: Optional[Path] = None,
    policy: Optional[str] = None,
    max_attempts: Optional[int] = None,
    ledger_path: Optional[str | os.PathLike[str]] = None,
    allow_empty: bool = False,
) -> Optional[DispatcherLLM]:
    """返回 DispatcherLLM；没有任何可用候选（如未配 key）时返回 None（调用方回落 MockLLM 并明确标 mock）。"""
    backend_list, notes = build_candidate_backends(
        settings=settings, project_root=project_root, policy=policy,
    )
    if not backend_list and not allow_empty:
        return None
    return DispatcherLLM(
        settings=settings or load_llm_settings(project_root),
        project_root=project_root,
        policy=policy,
        max_attempts=max_attempts,
        backends=backend_list,
        notes=notes,
        ledger_path=ledger_path,
    )


# ---------------------------------------------------------------------------
# r896 MR-01：把 model_roles 的 review.secondary 接成真实（默认 off）的 shadow 执行器
# ---------------------------------------------------------------------------

MODEL_ROLE_RUNTIME_SCHEMA = "model-role-runtime-r896-v1"
SECONDARY_REVIEW_SYSTEM_PROMPT = (
    "你是独立第二意见复核模型，只做证据核验，不修改主分析。下面 JSON 是主分析给出的待复核 finding 列表（按顺序）。"
    "逐项判断：confirm=图像与证据足以支持原结论；downgrade=证据不足或结论过强应降低；"
    "reject=原结论明显不成立；uncertain=无法判断。"
    "只返回 JSON 对象，不要 markdown："
    '{"answers":[{"verdict":"confirm|downgrade|reject|uncertain","reason":"..."}]}；'
    "answers 长度必须等于待复核数量并保持顺序。无图像证据时不要 confirm。"
)


class ModelRoleConfigError(ValueError):
    """agents.roles 配置无效 / 启用了尚未接入运行时的角色（启动即报错，不静默）。"""


def _credential_env_name(credential_ref: Any) -> str:
    """credential_ref 的运行时约定：环境变量名，或 ``env:NAME``。

    model_roles.py 自己仍只做“引用名”结构校验、不读环境变量；这里由接线层解析。
    """
    text = str(credential_ref or "").strip()
    if text[:4].lower() == "env:":
        text = text[4:].strip()
    return text


def resolve_role_credential(credential_ref: Any, *, env: Optional[Mapping[str, str]] = None) -> str:
    """返回 credential_ref 对应的凭据值（只来自环境变量；找不到返回空串，不报错、不回显）。"""
    name = _credential_env_name(credential_ref)
    if not name:
        return ""
    source: Mapping[str, str] = os.environ if env is None else env
    return str(source.get(name) or "").strip()


def _role_error_preview(errors: Sequence[Any], limit: int = 8) -> str:
    parts: List[str] = []
    for item in list(errors or [])[:limit]:
        if isinstance(item, Mapping):
            code = str(item.get("code") or "error")
            role = str(item.get("role") or "-")
            field = str(item.get("field") or "-")
            parts.append(f"{code}(role={role}, field={field})")
        else:
            parts.append(str(item)[:120])
    return "; ".join(parts) or "unknown"


def build_model_role_runtime(
    strategy: Any,
    *,
    env: Optional[Mapping[str, str]] = None,
    backend: Any = None,
):
    """按 strategy.agents.roles 建 review.secondary 的 shadow 运行时。

    - 没有 agents.roles / 无 enabled 角色 → 返回 None（默认策略完全不变）；
    - agents.roles 有配置错误 / enabled 角色凭据引用不可解析 / 启用了未接线的角色
      （perception.primary、review.focused）→ 抛 ModelRoleConfigError（启动校验，明确不静默）；
      perception.primary 是主感知角色，不是 shadow reviewer：主报告仍来自既有 self.llm，
      把它配在这里既不会执行主感知，也不能让 review.secondary 宣称独立证据；
    - review.secondary enabled → 返回 SecondaryReviewRuntime（真实 LLM 调用 + CallBudget，
      只产 shadow 审计，不改 findings）。
    """
    from model_roles import REVIEW_SECONDARY, load_role_config

    registry = load_role_config(
        strategy,
        credential_resolver=lambda ref: bool(resolve_role_credential(ref, env=env)),
    )
    if registry.errors:
        raise ModelRoleConfigError(
            "agents.roles 配置无效（fail-closed，未启动审查）：" + _role_error_preview(registry.errors)
        )
    enabled = list(registry.enabled_roles())
    unsupported = [role for role in enabled if role != REVIEW_SECONDARY]
    if unsupported:
        raise ModelRoleConfigError(
            "以下角色 enabled=true 但尚未接入运行时（只支持 review.secondary 的 shadow；"
            "perception.primary 是主感知角色，不能当 shadow reviewer 或据此宣称独立）："
            + ", ".join(unsupported)
            + "；请关闭它们或移除 agents.roles 后再运行"
        )
    if not registry.is_enabled(REVIEW_SECONDARY):
        return None
    return SecondaryReviewRuntime(registry, env=env, backend=backend)


def _usage_tokens_total(usage: Any) -> int:
    if not isinstance(usage, Mapping):
        return 0
    direct = usage.get("total_tokens")
    if isinstance(direct, (int, float)) and not isinstance(direct, bool) and direct >= 0:
        return int(direct)
    total = 0
    for pair in (("prompt_tokens", "completion_tokens"), ("input_tokens", "output_tokens")):
        left = usage.get(pair[0])
        right = usage.get(pair[1])
        if isinstance(left, (int, float)) and isinstance(right, (int, float)):
            total = int(left) + int(right)
            break
    if total:
        return total
    for key in ("input_tokens", "output_tokens", "prompt_tokens", "completion_tokens"):
        value = usage.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            total += int(value)
    return max(0, int(total))


class SecondaryReviewRuntime:
    """review.secondary 的 shadow 执行器（默认不创建；由 build_model_role_runtime 创建）。

    每次 analyze 只对 ``should_trigger(finding, {"enabled": True})`` 的 finding 发一次
    视觉复核调用（同一张图 + 该批触发 finding 的摘要）；每次调用前 ``begin_call``，
    返回后 ``record_success/record_failure``。结果通过 ``evaluate_second_opinion`` 只做
    影子评估（``applied=False``），**不写回**调用方 findings。
    """

    def __init__(self, registry: Any, *, env: Optional[Mapping[str, str]] = None, backend: Any = None):
        from model_roles import CallBudget, REVIEW_SECONDARY

        self.registry = registry
        self.role_config = registry[REVIEW_SECONDARY]
        self.budget = CallBudget.from_role(self.role_config)
        self.env = env
        self._backend = backend
        # P1 MR-01 收尾：本执行器只跑 review.secondary（shadow），没有承接
        # perception.primary。主报告来自既有 self.llm，不代表 primary role 的输出；
        # 因此即使角色元数据声称 distinct，也不能允许 independent_evidence_allowed。
        self._primary_source_wired = False

    # ---- 组装 ----------------------------------------------------------
    def _get_backend(self):
        if self._backend is not None:
            return self._backend
        from model_dispatcher_r880 import backend_from_llm_settings

        key = resolve_role_credential(self.role_config.credential_ref, env=self.env)
        if not key:
            raise ModelRoleConfigError(
                f"review.secondary 的 credential_ref 无法解析（需要环境变量名或 env:NAME）"
            )
        timeout = max(1, int(self.role_config.timeout_s or 1))
        backend = backend_from_llm_settings(
            {
                "provider": self.role_config.provider,
                "base_url": self.role_config.base_url,
                "model": self.role_config.model,
                "api_key": key,
            },
            name="role:review.secondary",
            timeout=timeout,
            max_tokens=int(self.role_config.max_tokens or 1024),
            env=self.env,
        )
        if backend is None:
            raise ModelRoleConfigError("review.secondary 无法构造 LLM 后端（model 为空或配置无效）")
        self._backend = backend
        return backend

    def _independence(self) -> Dict[str, Any]:
        """返回 shadow 审计的独立性结论：independent=True 必须同时有可审计 reasons 且
        primary role 真正执行了主感知。当前 primary 未接（见 build_model_role_runtime），
        所以运行时一律 fail-closed 为非独立；同模型/同源配置也不能被当作独立。"""
        try:
            report = self.registry.independence_report()
            review = (report.get("reviews") or {}).get("review.secondary") or {}
            allowed = bool(review.get("independent_evidence_allowed"))
            reasons = [str(reason) for reason in (review.get("reasons") or []) if str(reason).strip()]
            if not self._primary_source_wired:
                # 仅配置了独立元数据不够：本运行时没有实际执行 perception.primary。
                allowed = False
                if "primary_role_not_wired_or_not_enabled" not in reasons:
                    reasons.append("primary_role_not_wired_or_not_enabled")
            if allowed and not reasons:
                allowed = False
                reasons.append("independence_reasons_missing")
            if not allowed and not reasons:
                reasons.append("independence_not_established")
            return {"independent": allowed, "reasons": reasons}
        except Exception as exc:  # noqa: BLE001 - 独立性审计失败必须 fail-closed
            return {"independent": False, "reasons": [f"independence_error: {type(exc).__name__}"]}

    @staticmethod
    def _pick_image(triggered: Sequence[Any], image_paths: Sequence[Any]) -> Optional[Path]:
        paths = [Path(p) for p in (image_paths or []) if p is not None]
        if not paths:
            return None
        wanted = [str(getattr(f, "source_image", "") or "").strip() for f in triggered]
        for name in wanted:
            if not name:
                continue
            for path in paths:
                if path.name == name or str(path) == name:
                    return path
        # R3-LLM-09：匹配不到 source_image 不能静默回退第一帧（会拿错图做 shadow 复核）；
        # 只有唯一一张图时才无歧义可回退。
        return paths[0] if len(paths) == 1 else None

    @staticmethod
    def _prompt_payload(finding: Any) -> Dict[str, Any]:
        def _field(name: str, default: Any = "") -> Any:
            value = getattr(finding, name, default)
            return value if isinstance(value, (str, int, float, bool, list, dict, type(None))) else str(value)

        return {
            "risk_type": _field("risk_type"),
            "severity": _field("severity"),
            "status": _field("status"),
            "confidence": _field("confidence"),
            "evidence": _field("evidence"),
            "location": _field("location"),
            "uncertainty": _field("uncertainty"),
            "recommendation": _field("recommendation"),
        }

    def _build_prompt(self, triggered: Sequence[Any]) -> str:
        return (
            SECONDARY_REVIEW_SYSTEM_PROMPT
            + "\n待复核 findings：\n"
            + json.dumps([self._prompt_payload(f) for f in triggered], ensure_ascii=False)
        )

    @staticmethod
    def _compact_evaluation(evaluation: Any) -> Dict[str, Any]:
        if not isinstance(evaluation, Mapping):
            return {"counts": {}, "evaluations": []}
        rows = []
        for item in list(evaluation.get("evaluations") or []):
            if not isinstance(item, Mapping):
                continue
            rows.append({
                "index": item.get("index"),
                "primary_key": item.get("primary_key"),
                "verdict": item.get("verdict"),
                "outcome": item.get("outcome"),
                "action": item.get("action"),
                "applied": item.get("applied"),
                "fallback": item.get("fallback"),
                "fallback_reasons": item.get("fallback_reasons"),
                "reason": item.get("reason"),
            })
        return {
            "counts": dict(evaluation.get("counts") or {}),
            "failure_counts": dict(evaluation.get("failure_counts") or {}),
            "outcome_counts": dict(evaluation.get("outcome_counts") or {}),
            "evaluations": rows,
            "applied_to_report": False,
        }

    # ---- 执行 ----------------------------------------------------------
    def review(
        self,
        sample_id: str,
        findings: Sequence[Any],
        image_paths: Sequence[Any] = (),
    ) -> Dict[str, Any]:
        from second_opinion_review import evaluate_second_opinion, should_trigger

        items = list(findings or [])
        triggered = [
            finding for finding in items
            if str(getattr(finding, "risk_type", "") or "") != "analysis_failed"
            and should_trigger(finding, {"enabled": True})
        ]
        independence = self._independence()
        audit: Dict[str, Any] = {
            "schema": MODEL_ROLE_RUNTIME_SCHEMA,
            "role": "review.secondary",
            "wired": True,
            "mode": "shadow_only",
            "applied": False,
            "candidate_count": len(items),
            "triggered": len(triggered),
            "independence": independence,
            "budget": self.budget.audit_fragment(include_events=False),
        }
        if not triggered:
            audit["skipped"] = "no_triggered_findings"
            return audit

        image = self._pick_image(triggered, image_paths)
        if image is None or not image.exists():
            audit["skipped"] = "no_image"
            evaluation = evaluate_second_opinion(
                triggered, None, independence=independence, timeout=False, budget_exhausted=False,
            )
            audit["evaluation"] = self._compact_evaluation(evaluation)
            return audit

        try:
            backend = self._get_backend()
        except Exception as exc:  # noqa: BLE001 - 影子执行失败不能拖垮主分析
            audit["skipped"] = "backend_unavailable"
            audit["error"] = f"{type(exc).__name__}: {exc}"[:300]
            evaluation = evaluate_second_opinion(
                triggered, None, independence=independence, timeout=False, budget_exhausted=False,
            )
            audit["evaluation"] = self._compact_evaluation(evaluation)
            return audit

        # R11-CORE-02：按本角色单次 max_tokens 预留（之前 estimated_tokens 恒 0 → 90+90 越过 100 预算）
        decision = self.budget.begin_call(sample_id, estimated_tokens=int(self.role_config.max_tokens))
        audit["decision"] = decision.to_dict()
        if not decision.allowed:
            audit["skipped"] = "budget_denied"
            audit["fallback_signal"] = decision.fallback_signal
            evaluation = evaluate_second_opinion(
                triggered, None, independence=independence, budget_exhausted=True,
            )
            audit["evaluation"] = self._compact_evaluation(evaluation)
            return audit

        prompt = self._build_prompt(triggered)
        try:
            raw = backend.call_vision(
                str(image), prompt, max_tokens=int(self.role_config.max_tokens), expect_json=True,
            )
            if not isinstance(raw, Mapping):
                raw = {"ok": False, "error_kind": "invalid_response", "error": "backend returned non-mapping",
                       "latency_s": 0.0, "usage": {}}
        except Exception as exc:  # noqa: BLE001 - 真调边界不抛
            raw = {"ok": False, "error_kind": "unknown", "error": f"{type(exc).__name__}: {exc}"[:300],
                   "latency_s": 0.0, "usage": {}}

        usage = raw.get("usage") if isinstance(raw.get("usage"), Mapping) else {}
        tokens = _usage_tokens_total(usage)
        try:
            elapsed = float(raw.get("latency_s") or 0.0)
        except (TypeError, ValueError):
            elapsed = 0.0
        ok = bool(raw.get("ok"))
        if ok:
            outcome = self.budget.record_success(
                sample_id, tokens=tokens, elapsed_s=elapsed,
                reservation_id=decision.reservation_id)
        else:
            outcome = self.budget.record_failure(
                sample_id, reason=str(raw.get("error_kind") or "error"), tokens=tokens, elapsed_s=elapsed,
                reservation_id=decision.reservation_id,
            )
        audit["call"] = {
            "attempted": True,
            "ok": ok,
            "backend": str(raw.get("backend") or getattr(backend, "name", "")),
            "model": str(raw.get("model") or getattr(backend, "model", "")),
            "error_kind": raw.get("error_kind"),
            "latency_s": elapsed,
            "usage": dict(usage),
            "tokens": tokens,
        }
        audit["outcome"] = outcome.to_dict()
        audit["budget"] = self.budget.audit_fragment(include_events=False)
        if not outcome.ok:
            audit["skipped"] = "budget_outcome_failed"
        answers = None
        if ok and outcome.ok:
            data = raw.get("data")
            if isinstance(data, Mapping) and isinstance(data.get("answers"), list):
                answers = data.get("answers")
            else:
                audit["skipped"] = "invalid_review_json"
        evaluation = evaluate_second_opinion(
            triggered,
            answers,
            independence=independence,
            timeout=bool(outcome.timed_out),
            budget_exhausted=(not outcome.ok and outcome.reason == "token_budget_exhausted"),
        )
        audit["evaluation"] = self._compact_evaluation(evaluation)
        return audit


__all__ = [
    "SCHEMA",
    "LLMCallError",
    "DispatcherLLM",
    "build_candidate_backends",
    "build_dispatcher_llm",
    "dispatcher_enabled",
    "normalize_policy",
    "MODEL_ROLE_RUNTIME_SCHEMA",
    "ModelRoleConfigError",
    "SecondaryReviewRuntime",
    "build_model_role_runtime",
    "resolve_role_credential",
]
