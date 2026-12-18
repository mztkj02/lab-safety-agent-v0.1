#!/usr/bin/env python3
"""低量真实视觉 canary（仅合成样例，严禁打印/写入 API Key）。

目标：用本机既有已配置的视觉端点，验证「真实视觉调用 + 结构化产出」的接入链路：
  1) 轻量直连探针：`OpenAICompatibleVisionLLM.analyze_images` 发 1 次真实图片请求，
     产出可解析 JSON，用来区分「网关不可用」与「Pipeline 链路/解析问题」；
  2) 现有 `SafetyAnalysisPipeline(project_root, configs/strategy_current.json)`（不 force_mock）
     对 1~3 张 `data/synth` 文生图合成样例执行 `analyze`，检查：
       mode=api、llm 非 simulated、report.model_calls>=1、analysis_errors 为空、
       facts / 报告 JSON 可解析、风险输出存在（另附 onboarding Gate A 的两项附加校验）。

严格边界：
  - 只读 data/synth 合成样例；不跑 blind_v1；不修改 src/tests/configs；不提交 git。
  - 默认只允许智谱端点（base_url host 必须在 ALLOWED_HOSTS 内）；不调用 Kimi Code /
    Moonshot 等非智谱端点（KIMI_CODE_API_KEY 是否存在仅做只读记录）。
  - 不打印、不写入 Key：错误摘要统一 sanitize；写出前对最终 JSON/MD 做 Key 泄漏断言，
    并对 work_dir 中 pipeline 原始文件做一次精确值脱敏扫描。
  - 写入位置固定（不接受任意输出路径）：
      reports/fusion/real_vision_canary.json
      reports/fusion/real_vision_canary.md
      reports/fusion/real_vision_canary_work/（pipeline 原始报告 + tool_calls.jsonl）

用法：
  .venv\\Scripts\\python.exe -X utf8 scripts\\real_vision_canary.py
  .venv\\Scripts\\python.exe -X utf8 scripts\\real_vision_canary.py --dry-run
  .venv\\Scripts\\python.exe -X utf8 scripts\\real_vision_canary.py --max-images 1
  .venv\\Scripts\\python.exe -X utf8 scripts\\real_vision_canary.py --images synth_flammable_near_heat_02.jpg

退出码：0 = 链路 canary PASS（或 dry-run 预检通过）；1 = 预检失败 / Gate A 未过；2 = 用法错误。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

OUT_JSON = PROJECT_ROOT / "reports" / "fusion" / "real_vision_canary.json"
OUT_MD = PROJECT_ROOT / "reports" / "fusion" / "real_vision_canary.md"
WORK_DIR = PROJECT_ROOT / "reports" / "fusion" / "real_vision_canary_work"
STRATEGY_PATH = PROJECT_ROOT / "configs" / "strategy_current.json"
SYNTH_DIR = PROJECT_ROOT / "data" / "synth"
MANIFEST_PATH = SYNTH_DIR / "synth_manifest.json"

#: 仅允许智谱端点；Kimi Code / Moonshot 等默认不调用（需另行授权与温度/UA 合规确认）。
ALLOWED_HOSTS = {"open.bigmodel.cn"}
MAX_SYNTHETIC_IMAGES = 3
DEFAULT_IMAGES = ["synth_flammable_near_heat_02.jpg", "synth_confuse_04.jpg"]
SHANGHAI = timezone(timedelta(hours=8))

PROBE_PROMPT = (
    "这是一张合成的高校化学实验室图片，仅用于接入链路探针。请先真实观察图片，"
    "再只输出一个 JSON 对象，不要输出解释或 Markdown。字段：scene（一句话描述画面）、"
    "is_lab（true/false）、people_count（整数）、has_fire_or_heating（true/false）、"
    "visible_items（最多 5 项的字符串数组）。"
)

ALLOWED_STATUSES = {"candidate", "analyzed", "confirmed", "warning", "uncertain", "rejected", "simulated"}

#: 会话内精确 Key（来自 load_llm_settings，绝不打印/写入）。仅用于 sanitize 与泄漏守卫。
_SECRET = ""


def _set_secret(value: str) -> None:
    global _SECRET
    _SECRET = (value or "").strip()


def _sanitize(text: Any, limit: int = 600) -> str:
    """脱敏错误/模型输出摘要：去掉 Key 值与常见凭据形态，并截断长度。"""
    if text is None:
        return ""
    s = str(text)
    if _SECRET and len(_SECRET) >= 6:
        s = s.replace(_SECRET, "[REDACTED_KEY]")
    s = re.sub(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{6,}", r"\1[REDACTED]", s)
    s = re.sub(r"(?i)(api[_-]?key[\"'\s:=]+)[A-Za-z0-9._\-]{8,}", r"\1[REDACTED]", s)
    s = re.sub(r"\bsk-[A-Za-z0-9_\-]{10,}\b", "[REDACTED]", s)
    # 智谱 Key 常见形态：<id>.<secret>
    s = re.sub(r"\b[0-9a-fA-F]{24,}\.[A-Za-z0-9]{16,}\b", "[REDACTED]", s)
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    if len(s) > limit:
        s = s[:limit] + f"…(已截断，原文 {len(s)} 字符)"
    return s


def _now_iso() -> str:
    return datetime.now(SHANGHAI).isoformat(timespec="seconds")


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except Exception:  # noqa: BLE001
        return str(path)


def _sha256_file(path: Path) -> str:
    try:
        h = hashlib.sha256()
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return ""


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _git_info() -> Dict[str, Any]:
    info: Dict[str, Any] = {"branch": None, "head": None}
    for key, args in (("branch", ["rev-parse", "--abbrev-ref", "HEAD"]),
                      ("head", ["rev-parse", "--short", "HEAD"])):
        try:
            cp = subprocess.run(
                ["git", "-C", str(PROJECT_ROOT), *args],
                capture_output=True, text=True, timeout=8, check=False,
            )
            info[key] = cp.stdout.strip() if cp.returncode == 0 else None
        except Exception:  # noqa: BLE001
            info[key] = None
    return info


def _extract_usage(data: Any) -> Optional[Dict[str, Any]]:
    """从 Chat Completions 响应中提取 usage；缺失返回 None（不伪造 token 数）。"""
    if not isinstance(data, dict):
        return None
    usage = data.get("usage")
    if not isinstance(usage, dict):
        return None
    prompt = usage.get("prompt_tokens", usage.get("input_tokens"))
    completion = usage.get("completion_tokens", usage.get("output_tokens"))
    total = usage.get("total_tokens")
    if prompt is None and completion is None and total is None:
        return None
    out: Dict[str, Any] = {}
    for key, value in (("prompt_tokens", prompt), ("completion_tokens", completion), ("total_tokens", total)):
        try:
            out[key] = int(value) if value is not None else None
        except (TypeError, ValueError):
            out[key] = None
    return out


def _aggregate_records(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """汇总某阶段 HTTP 尝试 / 逻辑调用 / 重试 / usage。"""
    ok = [r for r in records if r.get("ok")]
    usage_rows = [r["usage"] for r in ok if isinstance(r.get("usage"), dict)]
    logical: Dict[Any, Dict[str, Any]] = {}
    task_counts: Dict[str, int] = {}
    failure_status_counts: Dict[str, int] = {}
    for r in records:
        task = str(r.get("task") or "unknown")
        task_counts[task] = task_counts.get(task, 0) + 1
        key = r.get("call_id")
        row = logical.setdefault(key, {"task": task, "attempts": 0, "ok": False})
        row["attempts"] += 1
        row["ok"] = row["ok"] or bool(r.get("ok"))
        if not r.get("ok"):
            code = r.get("http_status")
            label = str(code) if code is not None else str(r.get("error_type") or "error")
            failure_status_counts[label] = failure_status_counts.get(label, 0) + 1

    def _sum(field: str) -> int:
        return sum(int(u.get(field) or 0) for u in usage_rows)

    prompt_tokens = _sum("prompt_tokens")
    completion_tokens = _sum("completion_tokens")
    total_tokens = 0
    for u in usage_rows:
        t = u.get("total_tokens")
        if t is not None:
            total_tokens += int(t)
        else:
            total_tokens += int(u.get("prompt_tokens") or 0) + int(u.get("completion_tokens") or 0)
    return {
        "http_attempts": len(records),
        "http_successes": len(ok),
        "http_failures": len(records) - len(ok),
        "logical_calls": len(logical),
        "retries": max(0, len(records) - len(logical)),
        "task_counts": task_counts,
        "failure_status_counts": failure_status_counts,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "usage_rows": len(usage_rows),
        "usage_missing": len(ok) - len(usage_rows),
        "errors": [r.get("error") for r in records if not r.get("ok")][:10],
    }


class LLMRecorder:
    """在实例层包住 llm 的 `_post` / `analyze_images` / `complete_json` 以采集 HTTP 尝试、
    usage、耗时与 task；不修改 src 文件。pipeline 构造后调用 install() 即可覆盖
    pipeline.llm 与其共享的 lab_item_recognizer。"""

    def __init__(self, llm: Any, sanitizer: Callable[..., str]):
        self.llm = llm
        self._sanitize = sanitizer
        self._lock = threading.Lock()
        self._local = threading.local()
        self._next_call_id = 0
        self.records: List[Dict[str, Any]] = []
        self.phase = "unknown"
        self._orig_post = llm._post
        self._orig_analyze_images = llm.analyze_images
        self._orig_complete_json = llm.complete_json
        self._installed = False

    def install(self) -> None:
        if self._installed:
            return
        self.llm._post = self._post
        self.llm.analyze_images = self._analyze_images
        self.llm.complete_json = self._complete_json
        self._installed = True

    def restore(self) -> None:
        if not self._installed:
            return
        self.llm._post = self._orig_post
        self.llm.analyze_images = self._orig_analyze_images
        self.llm.complete_json = self._orig_complete_json
        self._installed = False

    def _new_call_id(self) -> int:
        with self._lock:
            self._next_call_id += 1
            return self._next_call_id

    def _analyze_images(self, prompt: str, image_paths: List[Path], task: str = "perception"):
        prev_task = getattr(self._local, "task", None)
        prev_call = getattr(self._local, "call_id", None)
        self._local.task = task or "perception"
        self._local.call_id = self._new_call_id()
        try:
            return self._orig_analyze_images(prompt, image_paths, task=task)
        finally:
            self._local.task = prev_task
            self._local.call_id = prev_call

    def _complete_json(self, system: str, user: str):
        prev_task = getattr(self._local, "task", None)
        prev_call = getattr(self._local, "call_id", None)
        self._local.task = "complete_json"
        self._local.call_id = self._new_call_id()
        try:
            return self._orig_complete_json(system, user)
        finally:
            self._local.task = prev_task
            self._local.call_id = prev_call

    def _post(self, messages: list, response_format: bool = True, temperature: Optional[float] = None):
        task = getattr(self._local, "task", None) or "unknown"
        call_id = getattr(self._local, "call_id", None)
        rec: Dict[str, Any] = {
            "phase": self.phase, "task": task, "call_id": call_id, "ok": False,
            "http_status": None, "elapsed_ms": None, "usage": None,
            "finish_reason": None, "content_chars": None, "error": None, "error_type": None,
        }
        started = time.time()
        try:
            data = self._orig_post(messages, response_format=response_format, temperature=temperature)
        except Exception as exc:  # noqa: BLE001 - 记录后原样抛出，由 pipeline 记账
            rec["elapsed_ms"] = int((time.time() - started) * 1000)
            rec["error_type"] = type(exc).__name__
            rec["error"] = self._sanitize(str(exc), limit=600)
            match = re.search(r"HTTP\s+(\d{3})", str(exc))
            rec["http_status"] = int(match.group(1)) if match else None
            with self._lock:
                self.records.append(rec)
            raise
        rec["elapsed_ms"] = int((time.time() - started) * 1000)
        rec["ok"] = True
        rec["usage"] = _extract_usage(data)
        try:
            choice = (data.get("choices") or [{}])[0] or {}
            rec["finish_reason"] = choice.get("finish_reason")
            content = ((choice.get("message") or {}).get("content")) or ""
            rec["content_chars"] = len(content)
        except Exception:  # noqa: BLE001 - 仅诊断字段，失败不影响结果
            pass
        with self._lock:
            self.records.append(rec)
        return data


# ------------------------------------------------------------------ 选样与预检

def _load_manifest() -> Tuple[Dict[str, Dict[str, Any]], Optional[str]]:
    try:
        raw = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        items = raw.get("items") if isinstance(raw, dict) else None
        if not isinstance(items, list):
            return {}, "synth_manifest.json 缺少 items 列表"
        by_name: Dict[str, Dict[str, Any]] = {}
        for row in items:
            if not isinstance(row, dict):
                continue
            name = Path(str(row.get("file") or "")).name
            if name:
                by_name[name] = row
        return by_name, None
    except Exception as exc:  # noqa: BLE001
        return {}, f"读取 synth_manifest.json 失败：{type(exc).__name__}: {_sanitize(str(exc), 200)}"


def _resolve_synthetic_images(raw_images: List[str], max_images: int) -> Tuple[List[Tuple[Path, Dict[str, Any]]], List[str], List[str]]:
    """解析并严格校验合成样例：必须存在、位于 data/synth、source=synthetic、非 blind。"""
    by_name, manifest_error = _load_manifest()
    errors: List[str] = []
    resolved: List[Tuple[Path, Dict[str, Any]]] = []
    if manifest_error:
        errors.append(manifest_error)
    seen: set = set()
    for raw in raw_images:
        raw = str(raw).strip()
        if not raw:
            continue
        candidates: List[Path] = []
        p = Path(raw)
        if p.is_absolute():
            candidates.append(p)
        else:
            candidates.append(PROJECT_ROOT / raw)
            if p.suffix:
                candidates.append(SYNTH_DIR / raw)
            if not p.suffix:
                candidates.append(SYNTH_DIR / (raw + ".jpg"))
            if raw.startswith("data/synth/"):
                candidates.append(SYNTH_DIR / p.name)
        existing = None
        for c in candidates:
            try:
                if c.exists() and c.is_file():
                    existing = c.resolve()
                    break
            except OSError:
                continue
        if existing is None:
            errors.append(f"合成样例不存在：{raw}")
            continue
        try:
            existing.relative_to(SYNTH_DIR.resolve())
        except ValueError:
            errors.append(f"拒绝非 data/synth 样本：{raw}")
            continue
        if "blind_v1" in str(existing).lower():
            errors.append(f"拒绝 blind_v1 样本：{raw}")
            continue
        name = existing.name
        row = by_name.get(name)
        if not row:
            errors.append(f"样例未登记在 synth_manifest.json：{name}")
            continue
        if str(row.get("source") or "") != "synthetic":
            errors.append(f"样例 source 不是 synthetic：{name}")
            continue
        if "blind_v1" in str(row.get("sample_id") or "").lower():
            errors.append(f"拒绝 blind_v1 标注：{name}")
            continue
        if existing in seen:
            continue
        seen.add(existing)
        resolved.append((existing, row))
    truncated = [str(row.get("sample_id") or p.name) for p, row in resolved[max_images:]]
    resolved = resolved[:max_images]
    if not resolved and not errors:
        errors.append("没有可用的合成样例")
    return resolved, errors, truncated


def _strategy_info(strategy_path: Path) -> Dict[str, Any]:
    try:
        strategy = json.loads(strategy_path.read_text(encoding="utf-8"))
        return {
            "version": strategy.get("version"),
            "risk_types": list(strategy.get("risk_types") or []),
            "sha256": _sha256_file(strategy_path),
        }
    except Exception as exc:  # noqa: BLE001
        return {"version": None, "risk_types": [], "sha256": "", "error": _sanitize(f"{type(exc).__name__}: {exc}", 200)}


def _preflight(raw_images: List[str], max_images: int, strategy_path: Path) -> Dict[str, Any]:
    """只读预检：配置、端点白名单、合成样例、策略与开关；不发起网络请求。"""
    import llm  # 导入即 load_env_file()，与 pipeline 同源

    settings = llm.load_llm_settings()
    public = llm.public_llm_settings(settings)
    _set_secret(settings.get("api_key", ""))
    host = urlparse(public.get("base_url") or "").hostname or ""
    parsed = urlparse(public.get("base_url") or "")
    resolved, image_errors, truncated = _resolve_synthetic_images(raw_images, max_images)
    strategy = _strategy_info(strategy_path)
    env = os.environ

    try:
        temp_default = float(env.get("SAFETY_LLM_TEMPERATURE", "0"))
    except ValueError:
        temp_default = 0.0
    timeout_raw = str(env.get("SAFETY_LLM_TIMEOUT") or "").strip()
    timeout_effective = int(timeout_raw) if timeout_raw.isdigit() else 120

    blocking: List[str] = []
    if not public.get("has_api_key"):
        blocking.append("missing_api_key")
    if not host:
        blocking.append("invalid_base_url")
    elif host not in ALLOWED_HOSTS:
        blocking.append(f"non_zhipu_endpoint_not_allowed(host={host})")
    if not str(public.get("model") or "").strip():
        blocking.append("missing_model")
    if public.get("image_format") not in ("data_uri", "base64"):
        blocking.append("invalid_image_format")
    if not strategy_path.exists():
        blocking.append("strategy_missing")
    elif strategy.get("error"):
        blocking.append("strategy_unreadable")
    blocking.extend(image_errors)

    behavior_switches = {
        key: bool(str(env.get(key) or "").strip())
        for key in ("SAFETY_RECHECK", "SAFETY_FOCUSED_DS_REVIEW", "SAFETY_PPE_ZOOM", "RISK_FORECAST_ENABLED")
    }
    kimi_key_present = bool(str(env.get("KIMI_CODE_API_KEY") or "").strip())
    return {
        "config_redacted": {
            "base_url": public.get("base_url"),
            "base_url_host": host,
            "base_url_path": parsed.path if host else "",
            "model": public.get("model"),
            "image_format": public.get("image_format"),
            "has_api_key": bool(public.get("has_api_key")),
            "key_source": public.get("key_source"),
            "override_env": bool(public.get("override_env")),
            "stored_provider_label": public.get("provider"),
            "stored_provider_label_note": "仅 GUI/配置标签；src/llm.py 请求逻辑不按 provider 分支",
            "temperature_effective": temp_default,
            "timeout_s_effective": timeout_effective,
            "max_tokens_env": env.get("SAFETY_LLM_MAX_TOKENS") or None,
            "reasoning_effort_env": env.get("SAFETY_LLM_REASONING_EFFORT") or None,
            "behavior_switches": behavior_switches,
            "behavior_switches_note": "默认开关：以上均为 False 时按 strategy_current 默认路径运行，脚本未打开任何开关",
            "key_redaction": "Key 未打印、未写入；仅用于错误脱敏与泄漏守卫",
        },
        "selected_images": [
            {
                "sample_id": row.get("sample_id") or path.stem,
                "path": _rel(path),
                "sha256": _sha256_file(path),
                "bytes": path.stat().st_size,
                "synthetic": True,
                "manifest_source": row.get("source"),
                "generator": row.get("generator"),
                "label_risk_type": row.get("risk_type"),
                "label_confusable": bool(row.get("confusable")),
                "label_evidence": row.get("evidence"),
                "manifest_note": "文生图合成样本，不是实拍",
            }
            for path, row in resolved
        ],
        "truncated_images": truncated,
        "strategy": strategy,
        "kimi_code_key_present": kimi_key_present,
        "non_zhipu_attempted": False,
        "kimi_attempted": False,
        "kimi_note": "Kimi Code / Moonshot 等非智谱端点默认不调用；仅当本机独立凭据可用且显式授权、温度/UA 合规时才考虑，本脚本未启用。",
        "checks": {
            "has_api_key": bool(public.get("has_api_key")),
            "mode_from_config": "api" if public.get("has_api_key") else "mock",
            "base_url_host": host,
            "endpoint_allowed_zhipu_only": bool(host) and host in ALLOWED_HOSTS,
            "model": public.get("model"),
            "image_format": public.get("image_format"),
            "key_source": public.get("key_source"),
            "override_env": bool(public.get("override_env")),
            "strategy_exists": strategy_path.exists(),
            "selected_images_count": len(resolved),
            "selected_images_manifest_verified": bool(resolved) and not image_errors,
            "kimi_code_key_present": kimi_key_present,
            "non_zhipu_attempted": False,
        },
        "blocking_reasons": blocking,
        "image_errors": image_errors,
        "_settings": settings,
        "_public": public,
        "_resolved": resolved,
    }


# ------------------------------------------------------------------ 探针 / Pipeline

def _run_probe(llm: Any, recorder: LLMRecorder, image: Path, row: Dict[str, Any]) -> Dict[str, Any]:
    recorder.phase = "probe"
    started = time.time()
    out: Dict[str, Any] = {
        "endpoint": "OpenAICompatibleVisionLLM.analyze_images",
        "task": "canary_probe",
        "image": _rel(image),
        "image_sha256": _sha256_file(image),
        "synthetic": True,
        "prompt": PROBE_PROMPT,
        "status": "gateway_failed",
        "gateway_reachable": False,
        "parse_ok": False,
        "json_keys": [],
        "scene": None,
        "output_preview": None,
        "elapsed_ms": None,
        "error": None,
        "http": {},
    }
    result: Any = None
    returned = False
    try:
        result = llm.analyze_images(PROBE_PROMPT, [image], task="canary_probe")
        returned = True
    except Exception as exc:  # noqa: BLE001 - 探针如实记录失败
        out["error"] = _sanitize(f"{type(exc).__name__}: {exc}", limit=800)
    out["elapsed_ms"] = int((time.time() - started) * 1000)
    recs = [r for r in recorder.records if r.get("phase") == "probe"]
    agg = _aggregate_records(recs)
    out["http"] = agg
    out["gateway_reachable"] = agg["http_successes"] > 0
    if returned and isinstance(result, dict):
        out["parse_ok"] = True
        out["status"] = "ok"
        out["json_keys"] = sorted(str(k) for k in result.keys())
        scene = result.get("scene")
        if scene is None:
            scene = result.get("scene_description")
        out["scene"] = _sanitize(scene, limit=240) if scene is not None else None
        out["output_preview"] = _sanitize(json.dumps(result, ensure_ascii=False), limit=900)
    elif returned:
        out["error"] = out["error"] or _sanitize(f"analyze_images 返回非 dict：{type(result).__name__}", limit=200)

    if out["parse_ok"]:
        out["status"] = "ok"
    elif out["gateway_reachable"]:
        out["status"] = "json_parse_failed"
    else:
        out["status"] = "gateway_failed"
    return out


def _summarize_findings(findings: List[Any], limit: int = 20) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for f in findings[:limit]:
        if not isinstance(f, dict):
            rows.append({"raw": _sanitize(repr(f), limit=160)})
            continue
        rows.append({
            "risk_type": f.get("risk_type"),
            "status": f.get("status"),
            "severity": f.get("severity"),
            "confidence": f.get("confidence"),
            "location": f.get("location"),
            "source_image": f.get("source_image"),
            "evidence": _sanitize(f.get("evidence"), limit=200),
            "rule_ids": f.get("rule_ids") if isinstance(f.get("rule_ids"), list) else [],
            "rule_id": f.get("rule_id") or "",
            "rule_status": f.get("rule_status") or "",
            "needs_human_review": bool(f.get("needs_human_review")),
        })
    return rows


def _summarize_traces(traces: List[Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for t in traces or []:
        if not isinstance(t, dict):
            continue
        rows.append({
            "agent": t.get("agent"),
            "error": _sanitize(t.get("error"), limit=400) if t.get("error") else "",
            "duration_ms": t.get("duration_ms"),
            "output_summary": _sanitize(t.get("output_summary"), limit=200),
            "conflict_count": len(t.get("conflicts") or []) if isinstance(t.get("conflicts"), list) else 0,
            "conflicts": [_sanitize(c, limit=200) for c in (t.get("conflicts") or [])[:5]] if isinstance(t.get("conflicts"), list) else [],
        })
    return rows


def _synthetic_label(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "risk_type": row.get("risk_type"),
        "confusable": bool(row.get("confusable")),
        "evidence": row.get("evidence"),
        "source": row.get("source"),
        "generator": row.get("generator"),
        "note": "合成标注，非真实拍摄；仅用于链路 canary 与明显的期望观察",
    }


def _recognition_observation(label_type: str, findings: List[Dict[str, Any]]) -> Dict[str, Any]:
    """按 onboarding §6.4 的 Gate B 口径记录本张是否命中期望（仅 2 张，非完整 canary）。"""
    if label_type == "normal":
        violations = [
            {"risk_type": f.get("risk_type"), "status": f.get("status")}
            for f in findings
            if isinstance(f, dict) and f.get("status") in ("confirmed", "warning")
        ]
        return {
            "kind": "normal_control",
            "expected": "不得出现 confirmed 或 warning 的任何风险 finding",
            "violations": violations,
            "result": "pass" if not violations else "not_passed",
        }
    matching = [f for f in findings if isinstance(f, dict) and f.get("risk_type") == label_type]
    statuses = sorted({str(f.get("status")) for f in matching})
    return {
        "kind": "positive",
        "expected_risk_type": label_type,
        "matching_count": len(matching),
        "matching_statuses": statuses,
        "expected_confirmed": any(f.get("status") == "confirmed" for f in matching),
        "result": "pass" if any(f.get("status") == "confirmed" for f in matching) else "not_passed",
    }


def _run_pipeline_sample(
    pipeline: Any,
    recorder: LLMRecorder,
    image: Path,
    row: Dict[str, Any],
    strategy: Dict[str, Any],
    public_cfg: Dict[str, Any],
    work_dir: Path,
) -> Dict[str, Any]:
    sample_id = str(row.get("sample_id") or image.stem)
    phase = f"pipeline:{sample_id}"
    report_json_path = work_dir / f"{sample_id}_report.json"
    report_md_path = work_dir / f"{sample_id}_report.md"
    label_type = str(row.get("risk_type") or "unknown")
    entry: Dict[str, Any] = {
        "sample_id": sample_id,
        "image": _rel(image),
        "image_sha256": _sha256_file(image),
        "synthetic_label": _synthetic_label(row),
        "run_status": "exception",
        "exception": None,
        "wall_ms": None,
        "gate_a": {"all_passed": False, "core_all_passed": False},
        "report_summary": {},
        "tokens_and_calls": {},
        "files": {
            "report_json": _rel(report_json_path),
            "report_md": _rel(report_md_path),
            "report_json_exists": False,
            "report_md_exists": False,
        },
        "recognition_observation": {
            "kind": "positive" if label_type != "normal" else "normal_control",
            "result": "not_evaluated",
            "expected_risk_type": label_type,
        },
    }

    recorder.phase = phase
    llm = pipeline.llm
    llm_class = type(llm).__name__
    started = time.time()
    report = None
    try:
        report = pipeline.analyze(image, scenario="chemistry_lab", output_dir=work_dir)
    except Exception as exc:  # noqa: BLE001 - 如实记录 pipeline 级异常
        wall_ms = int((time.time() - started) * 1000)
        entry["wall_ms"] = wall_ms
        entry["exception"] = _sanitize(f"{type(exc).__name__}: {exc}", limit=900)
        entry["run_status"] = "exception"
        recs = [r for r in recorder.records if r.get("phase") == phase]
        entry["tokens_and_calls"] = _aggregate_records(recs)
        entry["gate_a"] = {
            "all_passed": False,
            "core_all_passed": False,
            "mode_api": False,
            "llm_not_simulated": (not bool(getattr(llm, "is_simulated", True))) and llm_class == "OpenAICompatibleVisionLLM",
            "model_calls_ge_1": False,
            "analysis_errors_empty": False,
            "facts_parseable": False,
            "report_json_parseable": False,
            "risk_output_present": False,
            "config_model_matches": False,
            "findings_valid": False,
            "no_simulated_findings": False,
            "llm_class": llm_class,
            "llm_mode": getattr(llm, "mode", None),
        }
        entry["files"]["report_json_exists"] = report_json_path.exists()
        entry["files"]["report_md_exists"] = report_md_path.exists()
        return entry

    wall_ms = int((time.time() - started) * 1000)
    entry["wall_ms"] = wall_ms
    recs = [r for r in recorder.records if r.get("phase") == phase]
    entry["tokens_and_calls"] = _aggregate_records(recs)

    # 重新从磁盘读回报告 JSON，验证「落盘后可解析」；同时与内存 report 对照。
    saved: Any = None
    report_json_parseable = False
    report_json_error: Optional[str] = None
    try:
        saved = json.loads(report_json_path.read_text(encoding="utf-8"))
        required = ("sample_id", "mode", "model_calls", "analysis_errors", "findings", "config", "summary", "traces")
        if isinstance(saved, dict) and all(k in saved for k in required):
            report_json_parseable = True
        else:
            report_json_error = "报告 JSON 缺少必要顶层字段"
    except Exception as exc:  # noqa: BLE001
        report_json_error = _sanitize(f"{type(exc).__name__}: {exc}", limit=300)

    try:
        in_memory = report.to_dict() if report is not None and hasattr(report, "to_dict") else None
    except Exception as exc:  # noqa: BLE001
        in_memory = None
        entry["to_dict_error"] = _sanitize(f"{type(exc).__name__}: {exc}", limit=300)

    data: Dict[str, Any] = saved if isinstance(saved, dict) else (in_memory if isinstance(in_memory, dict) else {})
    cfg = data.get("config") if isinstance(data.get("config"), dict) else {}
    findings = data.get("findings") if isinstance(data.get("findings"), list) else []
    analysis_errors = data.get("analysis_errors") if isinstance(data.get("analysis_errors"), list) else None
    risk_facts = cfg.get("risk_facts") if isinstance(cfg.get("risk_facts"), list) else []
    rule_finding_frames = cfg.get("rule_findings") if isinstance(cfg.get("rule_findings"), list) else []

    facts_rows: List[Dict[str, Any]] = []
    facts_parseable = bool(risk_facts)
    for row_f in risk_facts:
        if not isinstance(row_f, dict) or not isinstance(row_f.get("facts"), dict):
            facts_parseable = False
            facts_rows.append({"frame": row_f.get("frame") if isinstance(row_f, dict) else None, "json_roundtrip_ok": False, "error": "facts 不是 JSON 对象"})
            continue
        facts = row_f["facts"]
        try:
            roundtrip = json.loads(json.dumps(facts, ensure_ascii=False, allow_nan=False))
            facts_rows.append({
                "frame": row_f.get("frame"),
                "keys": sorted(str(k) for k in facts.keys()),
                "field_count": len(facts),
                "nonempty": bool(facts),
                "json_roundtrip_ok": isinstance(roundtrip, dict),
            })
        except Exception as exc:  # noqa: BLE001
            facts_parseable = False
            facts_rows.append({"frame": row_f.get("frame"), "json_roundtrip_ok": False, "error": _sanitize(f"{type(exc).__name__}: {exc}", limit=200)})
    facts_nonempty = any(bool(r.get("nonempty")) for r in facts_rows)

    rule_findings_count = 0
    for row_r in rule_finding_frames:
        if isinstance(row_r, dict) and isinstance(row_r.get("findings"), list):
            rule_findings_count += len(row_r["findings"])
    findings_nonempty = len(findings) > 0
    risk_output_present = bool(findings_nonempty or rule_findings_count > 0 or facts_nonempty)

    allowed_types = set(strategy.get("risk_types") or [])
    findings_issues: List[str] = []
    simulated_findings = 0
    for idx, f in enumerate(findings):
        if not isinstance(f, dict):
            findings_issues.append(f"[{idx}] finding 不是 JSON 对象")
            continue
        if f.get("risk_type") not in allowed_types:
            findings_issues.append(f"[{idx}] risk_type={f.get('risk_type')!r} 不在注册表")
        status = f.get("status")
        if status not in ALLOWED_STATUSES:
            findings_issues.append(f"[{idx}] status={status!r} 非法")
        if status == "simulated":
            simulated_findings += 1
        confidence = f.get("confidence")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not (0.0 <= float(confidence) <= 1.0):
            findings_issues.append(f"[{idx}] confidence={confidence!r} 不在 0~1")
    findings_valid = len(findings_issues) == 0

    llm_not_simulated = (
        (not bool(getattr(llm, "is_simulated", True)))
        and getattr(llm, "mode", None) == "api"
        and llm_class == "OpenAICompatibleVisionLLM"
    )
    checks: Dict[str, Any] = {
        "mode_api": data.get("mode") == "api",
        "llm_not_simulated": bool(llm_not_simulated),
        "model_calls_ge_1": isinstance(data.get("model_calls"), int) and data.get("model_calls") >= 1,
        "analysis_errors_empty": isinstance(analysis_errors, list) and len(analysis_errors) == 0,
        "facts_parseable": bool(facts_parseable),
        "report_json_parseable": bool(report_json_parseable),
        "risk_output_present": bool(risk_output_present),
        "config_model_matches": cfg.get("model") == public_cfg.get("model"),
        "findings_valid": bool(findings_valid),
        "no_simulated_findings": simulated_findings == 0,
        "llm_class": llm_class,
        "llm_mode": getattr(llm, "mode", None),
    }
    core_keys = ("mode_api", "llm_not_simulated", "model_calls_ge_1", "analysis_errors_empty",
                 "facts_parseable", "report_json_parseable", "risk_output_present")
    checks["core_all_passed"] = all(bool(checks[k]) for k in core_keys)
    checks["all_passed"] = all(bool(checks[k]) for k in checks if k not in ("core_all_passed", "llm_class", "llm_mode"))
    checks["findings_issues"] = findings_issues[:10]

    entry["run_status"] = "ok" if checks["all_passed"] else "gate_a_failed"
    entry["gate_a"] = checks
    entry["report_summary"] = {
        "sample_id": data.get("sample_id"),
        "input_path": data.get("input_path"),
        "scenario": data.get("scenario"),
        "mode": data.get("mode"),
        "analysis_mode": data.get("analysis_mode"),
        "strategy_version": data.get("strategy_version"),
        "generated_at": data.get("generated_at"),
        "model": cfg.get("model"),
        "model_calls": data.get("model_calls"),
        "duration_ms": data.get("duration_ms"),
        "wall_ms": wall_ms,
        "analysis_errors": [_sanitize(e, limit=500) for e in (analysis_errors or [])],
        "analysis_errors_count": len(analysis_errors) if isinstance(analysis_errors, list) else None,
        "findings_count": len(findings),
        "findings": _summarize_findings(findings),
        "risk_output_present": risk_output_present,
        "findings_nonempty": findings_nonempty,
        "risk_facts_frames": len(risk_facts),
        "facts_summary": facts_rows,
        "facts_nonempty": facts_nonempty,
        "rule_findings_count": rule_findings_count,
        "rule_findings_frames": len(rule_finding_frames),
        "traces": _summarize_traces(data.get("traces") or []),
        "conflicts_count": len(data.get("conflicts") or []) if isinstance(data.get("conflicts"), list) else 0,
        "conflicts_preview": [_sanitize(c, limit=200) for c in (data.get("conflicts") or [])[:6]] if isinstance(data.get("conflicts"), list) else [],
        "summary": data.get("summary") if isinstance(data.get("summary"), dict) else {},
        "tool_calls": data.get("tool_calls"),
        "frame_count": data.get("frame_count"),
        "report_json_error": report_json_error,
        "in_memory_to_dict_ok": isinstance(in_memory, dict),
    }
    entry["recognition_observation"] = _recognition_observation(label_type, findings)
    entry["files"].update({
        "report_json_exists": report_json_path.exists(),
        "report_md_exists": report_md_path.exists(),
        "report_json_bytes": report_json_path.stat().st_size if report_json_path.exists() else None,
        "report_json_sha256": _sha256_file(report_json_path) if report_json_path.exists() else None,
        "report_md_sha256": _sha256_file(report_md_path) if report_md_path.exists() else None,
    })
    return entry


# ------------------------------------------------------------------ 汇总 / 写出

def _build_boundaries(preflight: Dict[str, Any], selected_count: int, probe: Dict[str, Any], runs: List[Dict[str, Any]], args: argparse.Namespace) -> List[str]:
    return [
        "仅验证接入链路（真实视觉请求 + 结构化 JSON + 报告落盘），不是准确率评测；样本全部为 data/synth 文生图合成图，不是实拍，不得写成真实场景准确率。",
        f"本次只跑了 {selected_count} 张合成样例（1 张正例 + 1 张正常对照的缩减 canary），不是 onboarding §6 的完整 5 正例 + 2 正常对照（7 次）Gate B；不能声称完整 canary 识别验收通过。",
        "仅验证本机既有配置的智谱端点（host=" + str(preflight.get("config_redacted", {}).get("base_url_host")) + "，model=" + str(preflight.get("config_redacted", {}).get("model")) + "，image_format=" + str(preflight.get("config_redacted", {}).get("image_format")) + "）；未验证其它平台/模型/图片格式。",
        "Kimi Code / Moonshot 等非智谱端点默认不调用（KIMI_CODE_API_KEY 仅只读检查为 present=" + str(preflight.get("kimi_code_key_present")) + "）；未尝试、未验证 Kimi Code 温度/UA 合规路径。",
        "未跑 blind_v1；未修改 src/tests/configs；未提交 git；只写 scripts/real_vision_canary.py、reports/fusion/real_vision_canary.json|.md 与 real_vision_canary_work/。",
        "packaging_damage / container_bulging 不在默认事实入口，未纳入 canary；7 类覆盖未验证。",
        "model_calls 取自报告（仅统计成功的 HTTP 调用）；tokens 取自响应 usage（缺失时如实标记 usage_missing，不估算）；未计量费用与缓存/折扣。",
        "为低量有界等待，脚本仅在当前进程内把 SAFETY_LLM_RATE_LIMIT_RETRIES 设为 " + str(args.rate_limit_retries) + "（控制 429/5xx 重试次数），未改 .env/configs；其余识别开关保持默认关闭。",
        "探针对同一个合成图额外发 1 次真实视觉请求，用于区分网关不可用与 Pipeline 链路问题；探针 usage 计入 totals.probe，不计入 report.model_calls。",
    ]


def _failures_summary(probe: Dict[str, Any], runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    if probe.get("status") not in ("ok", "skipped"):
        out.append({
            "stage": "probe",
            "status": probe.get("status"),
            "error": _sanitize(probe.get("error"), limit=800),
            "http": probe.get("http", {}),
        })
    for run in runs:
        ga = run.get("gate_a", {})
        if run.get("run_status") == "ok":
            continue
        failed_checks = [k for k in (
            "mode_api", "llm_not_simulated", "model_calls_ge_1", "analysis_errors_empty",
            "facts_parseable", "report_json_parseable", "risk_output_present",
            "config_model_matches", "findings_valid", "no_simulated_findings",
        ) if not ga.get(k)]
        out.append({
            "stage": f"pipeline:{run.get('sample_id')}",
            "status": run.get("run_status"),
            "exception": run.get("exception"),
            "failed_checks": failed_checks,
            "analysis_errors": run.get("report_summary", {}).get("analysis_errors", []),
            "http_errors": run.get("tokens_and_calls", {}).get("errors", []),
            "failure_status_counts": run.get("tokens_and_calls", {}).get("failure_status_counts", {}),
        })
    return out


def _scrub_work_dir(work_dir: Path) -> Dict[str, Any]:
    """对 work_dir 内脚本生成/落盘的文件做 Key 精确值脱敏（防上游异常正文等意外回显）。"""
    if not _SECRET or len(_SECRET) < 6 or not work_dir.exists():
        return {"files_scanned": 0, "files_redacted": [], "occurrences_replaced": 0}
    scanned = 0
    redacted: List[str] = []
    replaced = 0
    for path in work_dir.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in (".json", ".jsonl", ".md", ".txt", ".log"):
            continue
        scanned += 1
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        count = text.count(_SECRET)
        if count:
            path.write_text(text.replace(_SECRET, "[REDACTED_KEY]"), encoding="utf-8")
            redacted.append(_rel(path))
            replaced += count
    return {"files_scanned": scanned, "files_redacted": redacted, "occurrences_replaced": replaced}


def _md_cell(value: Any, limit: int = 160) -> str:
    text = _sanitize("" if value is None else value, limit=limit)
    return text.replace("|", "\\|").replace("\n", " ")


def _yes_no(value: Any) -> str:
    return "是" if bool(value) else "否"


def _render_markdown(p: Dict[str, Any]) -> str:
    lines: List[str] = []
    add = lines.append
    verdict = p.get("verdict", {})
    cfg = p.get("config_redacted", {})
    pre = p.get("preflight", {})
    probe = p.get("probe", {})
    runs = p.get("pipeline_runs", [])
    totals = p.get("totals", {})
    scope = p.get("scope", {})
    git = p.get("git", {})

    add("# 真实视觉 Canary 报告（低量合成样例）")
    add("")
    add(f"- 生成时间：{p.get('generated_at')}")
    add(f"- 分支 / HEAD：`{git.get('branch')}` / `{git.get('head')}`")
    add(f"- 结论：**{verdict.get('overall', 'UNKNOWN')}** — {verdict.get('headline', '')}")
    add(f"- 范围：{scope.get('summary', '')}")
    add("")
    add("> 本报告只验证「真实视觉调用 + 结构化产出」的接入链路：样本是 `data/synth` 的文生图合成图，"
        "不是实拍，也不是准确率评测；不得把本结果写成真实识别准确率。本次只跑 1 张正例 + 1 张正常对照的缩减 canary，"
        "不等于 onboarding §6 的完整 5+2 验收。")
    add("")
    add("## 1. 结论摘要")
    add("")
    add("| 项目 | 结果 |")
    add("| --- | --- |")
    add(f"| 直连视觉+JSON 探针 | `{probe.get('status', 'not_run')}`（gateway_reachable={probe.get('gateway_reachable')}，parse_ok={probe.get('parse_ok')}） |")
    ga_all = bool(runs) and all(r.get("gate_a", {}).get("all_passed") for r in runs)
    add(f"| Pipeline Gate A（mode=api / 非 simulated / model_calls≥1 / analysis_errors 空 / facts+报告 JSON 可解析 / 风险输出存在 + 两项附加） | **{'PASS' if ga_all else 'FAIL'}**（{sum(1 for r in runs if r.get('gate_a', {}).get('all_passed'))}/{len(runs)} 张） |")
    add(f"| 识别观察（informational，非准确率） | {verdict.get('recognition_observation_label', 'not_evaluated')} |")
    add(f"| HTTP 调用量（探针 + Pipeline） | 尝试 {totals.get('combined_http_attempts', 0)} / 成功 {totals.get('combined_http_successes', 0)} / 逻辑请求 {totals.get('combined_logical_calls', 0)} / 重试 {totals.get('combined_retries', 0)} |")
    add(f"| tokens（响应 usage 汇总） | prompt {totals.get('combined_prompt_tokens', 0)} / completion {totals.get('combined_completion_tokens', 0)} / total {totals.get('combined_total_tokens', 0)}（usage 缺失 {totals.get('combined_usage_missing', 0)} 次响应） |")
    add(f"| 失败原因 | {'见 §6' if p.get('failures') else '无（无预检阻塞、无 HTTP 失败、无 analysis_errors）'} |")
    add("")

    add("## 2. 脱敏配置（不含 Key）")
    add("")
    add("| 项 | 值 |")
    add("| --- | --- |")
    add(f"| base_url | `{cfg.get('base_url')}`（host=`{cfg.get('base_url_host')}`） |")
    add(f"| model | `{cfg.get('model')}` |")
    add(f"| image_format | `{cfg.get('image_format')}` |")
    add(f"| has_api_key / key_source / override_env | {cfg.get('has_api_key')} / `{cfg.get('key_source')}` / {cfg.get('override_env')} |")
    add(f"| temperature（生效） | {cfg.get('temperature_effective')} |")
    add(f"| timeout（生效） | {cfg.get('timeout_s_effective')} s |")
    add(f"| SAFETY_LLM_RATE_LIMIT_RETRIES（本次进程内） | {cfg.get('rate_limit_retries_effective')}（仅用于低量有界等待；未改 .env/configs） |")
    add(f"| max_tokens / reasoning_effort | {cfg.get('max_tokens_env')} / {cfg.get('reasoning_effort_env')} |")
    sw = cfg.get("behavior_switches") or {}
    add(f"| 行为开关（SAFETY_RECHECK / SAFETY_FOCUSED_DS_REVIEW / SAFETY_PPE_ZOOM / RISK_FORECAST_ENABLED） | " + " / ".join(f"{k}={v}" for k, v in sw.items()) + " |")
    add(f"| Kimi Code / Moonshot | 未调用；KIMI_CODE_API_KEY 只读存在性={pre.get('kimi_code_key_present')}；非智谱端点已阻止 |")
    add(f"| 策略 | `configs/strategy_current.json` version=`{(pre.get('strategy') or {}).get('version')}` sha256=`{str((pre.get('strategy') or {}).get('sha256'))[:16]}…` |")
    add(f"| Key 安全 | {cfg.get('key_redaction')}；secret_guard={json.dumps(p.get('secret_guard', {}), ensure_ascii=False)} |")
    add("")

    blocking = pre.get("blocking_reasons") or []
    if blocking:
        add("**预检阻塞（未发出网络请求）**：" + "、".join(f"`{b}`" for b in blocking))
        add("")

    add("## 3. 直连视觉+JSON 探针")
    add("")
    if probe.get("status") == "skipped":
        add("探针被跳过（`--skip-probe`）。")
    else:
        add(f"- 端点：`{probe.get('endpoint')}`，task=`{probe.get('task')}`，同一合成图 `{probe.get('image')}`")
        add(f"- 状态：`{probe.get('status')}`；gateway_reachable={probe.get('gateway_reachable')}；parse_ok={probe.get('parse_ok')}；耗时 {probe.get('elapsed_ms')} ms")
        ph = probe.get("http") or {}
        add(f"- HTTP：尝试 {ph.get('http_attempts')} / 成功 {ph.get('http_successes')} / 失败 {ph.get('http_failures')} / 逻辑请求 {ph.get('logical_calls')} / 重试 {ph.get('retries')}；tokens：prompt {ph.get('prompt_tokens')} / completion {ph.get('completion_tokens')} / total {ph.get('total_tokens')}（usage_missing={ph.get('usage_missing')}）")
        if probe.get("json_keys"):
            add(f"- 解析出的 JSON 键：`{', '.join(probe.get('json_keys'))}`")
        if probe.get("scene"):
            add(f"- 视觉描述（脱敏截断）：{_md_cell(probe.get('scene'), 240)}")
        if probe.get("output_preview"):
            add(f"- 输出预览（脱敏截断）：`{_md_cell(probe.get('output_preview'), 500)}`")
        if probe.get("error"):
            add(f"- 错误摘要（脱敏）：{_md_cell(probe.get('error'), 600)}")
    add("")

    add("## 4. Pipeline 真实 `analyze`（`SafetyAnalysisPipeline(project_root, configs/strategy_current.json)`，未 force_mock）")
    add("")
    if runs:
        add("| 样例（合成） | 合成标注 | mode | LLM 类/mode | model_calls | HTTP 尝试/成功 | 耗时 wall/duration (ms) | tokens total | analysis_errors | findings | facts | 风险输出 | Gate A |")
        add("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for r in runs:
            ga = r.get("gate_a", {})
            rs = r.get("report_summary", {})
            tc = r.get("tokens_and_calls", {})
            add("| `{}` | `{}` | `{}` | `{}` / `{}` | {} | {}/{} | {}/{} | {} | {} | {} | {} | {} | **{}** |".format(
                r.get("sample_id"), _md_cell(r.get("synthetic_label", {}).get("risk_type"), 40),
                rs.get("mode"), ga.get("llm_class"), ga.get("llm_mode"), rs.get("model_calls"),
                tc.get("http_attempts"), tc.get("http_successes"), r.get("wall_ms"), rs.get("duration_ms"),
                tc.get("total_tokens"), rs.get("analysis_errors_count"), rs.get("findings_count"),
                "可解析" if ga.get("facts_parseable") else "FAIL", "存在" if ga.get("risk_output_present") else "FAIL",
                "PASS" if ga.get("all_passed") else "FAIL",
            ))
        add("")
        add("Gate A 逐项（core = 脚本任务要求 + facts/报告 JSON 可解析；附加两项来自 onboarding §6.4）：")
        add("")
        add("| 样例 | " + " | ".join(["mode_api", "llm_not_simulated", "model_calls≥1", "analysis_errors空", "facts可解析", "报告JSON可解析", "风险输出存在", "config.model一致", "findings合法", "无simulated", "core_all", "all"]) + " |")
        add("| --- | " + " | ".join(["---"] * 12) + " |")
        keys = ["mode_api", "llm_not_simulated", "model_calls_ge_1", "analysis_errors_empty", "facts_parseable",
                "report_json_parseable", "risk_output_present", "config_model_matches", "findings_valid",
                "no_simulated_findings", "core_all_passed", "all_passed"]
        for r in runs:
            ga = r.get("gate_a", {})
            add(f"| `{r.get('sample_id')}` | " + " | ".join("PASS" if ga.get(k) else "FAIL" for k in keys) + " |")
        add("")
        for r in runs:
            rs = r.get("report_summary", {})
            ga = r.get("gate_a", {})
            obs = r.get("recognition_observation", {})
            tc = r.get("tokens_and_calls", {})
            add(f"### 4.{runs.index(r) + 1} `{r.get('sample_id')}`")
            add("")
            add(f"- 合成标注：`{r.get('synthetic_label', {}).get('risk_type')}`；画面依据（manifest）：{_md_cell(r.get('synthetic_label', {}).get('evidence'), 200)}")
            add(f"- 输入：`{r.get('image')}`（sha256=`{str(r.get('image_sha256'))[:16]}…`）；运行状态：`{r.get('run_status')}`；异常：{_md_cell(r.get('exception'), 300) or '无'}")
            add(f"- 报告：`{r.get('files', {}).get('report_json')}`（exists={r.get('files', {}).get('report_json_exists')}，{r.get('files', {}).get('report_json_bytes')} bytes）；MD exists={r.get('files', {}).get('report_md_exists')}；report_json_error={rs.get('report_json_error')}")
            add(f"- `mode`={rs.get('mode')}，`llm.is_simulated`=false 校验={ga.get('llm_not_simulated')}，`model_calls`={rs.get('model_calls')}，`analysis_errors`={json.dumps(rs.get('analysis_errors'), ensure_ascii=False)}，`duration_ms`={rs.get('duration_ms')}，`wall_ms`={rs.get('wall_ms')}")
            add(f"- 调用/重试：HTTP 尝试 {tc.get('http_attempts')} / 成功 {tc.get('http_successes')} / 失败 {tc.get('http_failures')}，逻辑请求 {tc.get('logical_calls')}，重试 {tc.get('retries')}，按 task={json.dumps(tc.get('task_counts'), ensure_ascii=False)}")
            add(f"- tokens：prompt {tc.get('prompt_tokens')} / completion {tc.get('completion_tokens')} / total {tc.get('total_tokens')}（usage_rows={tc.get('usage_rows')}，usage_missing={tc.get('usage_missing')}）")
            add(f"- facts：frames={rs.get('risk_facts_frames')}，nonempty={rs.get('facts_nonempty')}，summary={json.dumps(rs.get('facts_summary'), ensure_ascii=False)[:500]}")
            add(f"- 风险输出：findings={rs.get('findings_count')}，rule_findings={rs.get('rule_findings_count')}，risk_output_present={rs.get('risk_output_present')}")
            if rs.get("findings"):
                add("  - findings：")
                for f in rs["findings"]:
                    add(f"    - `{f.get('risk_type')}` / status=`{f.get('status')}` / severity=`{f.get('severity')}` / confidence={f.get('confidence')} / location={_md_cell(f.get('location'), 60)}；evidence：{_md_cell(f.get('evidence'), 160)}；rule_ids={f.get('rule_ids')}")
            else:
                add("  - findings：空列表")
            add(f"- 识别观察（informational）：{json.dumps(obs, ensure_ascii=False)}")
            tr = rs.get("traces") or []
            err_traces = [t for t in tr if t.get("error")]
            add(f"- traces：{len(tr)} 条，其中 error 非空 {len(err_traces)} 条；" + ("错误摘要：" + "; ".join(_md_cell(t.get("error"), 240) for t in err_traces[:5]) if err_traces else "无"))
            add("")
    else:
        add("本次没有执行 Pipeline 分析（预检失败或直连探针确认网关不可用）；未伪造 Pipeline 结果。")
        add("")

    add("## 5. 调用量与 token 汇总")
    add("")
    add("| 阶段 | HTTP 尝试 | HTTP 成功 | HTTP 失败 | 逻辑请求 | 重试 | prompt tokens | completion tokens | total tokens | usage 缺失 |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for label, agg in (("probe", (probe.get("http") or {}) if probe.get("status") != "skipped" else {}),
                       ("pipeline", totals.get("pipeline") or {}),
                       ("合计", {k: totals.get(f"combined_{k}", 0) for k in ("http_attempts", "http_successes", "http_failures", "logical_calls", "retries", "prompt_tokens", "completion_tokens", "total_tokens", "usage_missing")})):
        add("| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            label, agg.get("http_attempts", 0), agg.get("http_successes", 0), agg.get("http_failures", 0),
            agg.get("logical_calls", 0), agg.get("retries", 0), agg.get("prompt_tokens", 0),
            agg.get("completion_tokens", 0), agg.get("total_tokens", 0), agg.get("usage_missing", 0),
        ))
    add("")
    add(f"- `report.model_calls` 汇总：{totals.get('pipeline_model_calls_reported')}；探针逻辑请求：{totals.get('probe_logical_calls')}；注意 `report.model_calls` 只统计成功的 HTTP 调用，HTTP 成功但 JSON 解析失败时仍可能计入调用但会进 analysis_errors。")
    add("")

    add("## 6. 失败原因与脱敏错误摘要")
    add("")
    failures = p.get("failures") or []
    if not failures:
        add("- 无：预检无阻塞，直连探针 `ok`，Pipeline 每张 Gate A 全过，`analysis_errors` 为空，HTTP 无失败尝试。")
    else:
        for i, f in enumerate(failures, 1):
            add(f"### 6.{i} `{f.get('stage')}` — `{f.get('status')}`")
            add("")
            add("- 脱敏错误摘要：" + (_md_cell(f.get("error") or f.get("exception"), 600) or "（无）"))
            if f.get("failed_checks"):
                add(f"- 未通过的 Gate A 检查：`{', '.join(f['failed_checks'])}`")
            if f.get("analysis_errors"):
                add("- analysis_errors：" + "; ".join(_md_cell(e, 400) for e in f["analysis_errors"][:6]))
            if f.get("http_errors"):
                add("- HTTP 错误摘要：" + "; ".join(_md_cell(e, 400) for e in f["http_errors"][:6]))
            if f.get("failure_status_counts"):
                add(f"- 失败状态计数：`{json.dumps(f.get('failure_status_counts'), ensure_ascii=False)}`")
            add("")
    add("")

    add("## 7. 边界与未覆盖项")
    add("")
    for b in p.get("boundaries") or []:
        add(f"- {b}")
    add("")

    add("## 8. 复现与产物")
    add("")
    add("```powershell")
    add("cd D:\\XHHinfo\\projects\\lab-safety-agent-v0.1")
    add(".venv\\Scripts\\python.exe -X utf8 scripts\\real_vision_canary.py --dry-run   # 只读预检，不发请求")
    add(".venv\\Scripts\\python.exe -X utf8 scripts\\real_vision_canary.py            # 真实运行（2 张合成样例）")
    add("```")
    add("")
    artifacts = p.get("artifacts", {})
    add(f"- 汇总 JSON：`{artifacts.get('json')}`")
    add(f"- 汇总 MD：`{artifacts.get('markdown')}`")
    add(f"- Pipeline 原始输出目录：`{artifacts.get('work_dir')}`（含各样例 `_report.json` / `_report.md` 与 `tool_calls.jsonl`）")
    add("")
    add("---")
    add("*生成器：`scripts/real_vision_canary.py`（schema `real-vision-canary-v1`）。Key 未打印/未写入；本报告由脚本根据真实运行结果生成，不硬编码成功。*")
    add("")
    return "\n".join(lines)


def _write_reports(payload: Dict[str, Any]) -> Tuple[str, str]:
    """写出 JSON/MD；写出前做 Key 泄漏断言，并对 work_dir 做精确值脱敏。"""
    payload["artifacts"] = {
        "json": _rel(OUT_JSON),
        "markdown": _rel(OUT_MD),
        "work_dir": _rel(WORK_DIR),
    }
    scrub = _scrub_work_dir(WORK_DIR)
    payload["secret_guard"] = {
        "key_printed": False,
        "key_written": False,
        "checked_before_write": True,
        "rule": "写文件前检查序列化后的 JSON/MD 不含真实 Key 值；work_dir 内文本文件做精确值脱敏",
        "work_dir_scrub": scrub,
    }
    json_text = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False)
    md_text = _render_markdown(payload)
    if _SECRET and len(_SECRET) >= 6:
        if _SECRET in json_text or _SECRET in md_text:
            raise RuntimeError("secret guard：真实 Key 值出现在待写入内容中，已中止写出（不落盘）")
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json_text, encoding="utf-8")
    OUT_MD.write_text(md_text, encoding="utf-8")
    return json_text, md_text


def _base_payload(preflight: Dict[str, Any], args: argparse.Namespace, started_at: str) -> Dict[str, Any]:
    cfg = dict(preflight.get("config_redacted") or {})
    cfg["rate_limit_retries_effective"] = args.rate_limit_retries
    cfg["rate_limit_retries_note"] = (
        "为低量 canary 有界等待，脚本在当前进程内把 SAFETY_LLM_RATE_LIMIT_RETRIES 设为 "
        f"{args.rate_limit_retries}（未改 .env/configs）；max_retries 保持默认 2"
    )
    return {
        "schema": "real-vision-canary-v1",
        "generated_at": started_at,
        "git": _git_info(),
        "scope": {
            "summary": f"用本机既有已配置视觉端点（{cfg.get('base_url_host')} / {cfg.get('model')} / {cfg.get('image_format')}）对 data/synth 合成样例执行 1 次直连视觉+JSON 探针 + 1~2 张 SafetyAnalysisPipeline.analyze；只验证真实链路与结构化产出，不是准确率评测。",
            "synthetic_only": True,
            "synthetic_images_selected": [img["path"] for img in (preflight.get("selected_images") or [])],
            "blind_v1_used": False,
            "src_tests_configs_modified": False,
            "git_committed": False,
            "non_zhipu_provider_attempted": False,
            "kimi_code_key_present": bool(preflight.get("kimi_code_key_present")),
            "kimi_attempted": False,
            "write_scope": [
                "scripts/real_vision_canary.py",
                "reports/fusion/real_vision_canary.json",
                "reports/fusion/real_vision_canary.md",
                "reports/fusion/real_vision_canary_work/",
            ],
        },
        "config_redacted": cfg,
        "preflight": {k: v for k, v in preflight.items() if not k.startswith("_")},
        "probe": {},
        "pipeline_runs": [],
        "totals": {},
        "verdict": {},
        "failures": [],
        "boundaries": [],
    }


def _finalize(payload: Dict[str, Any], preflight: Dict[str, Any], probe: Dict[str, Any],
              runs: List[Dict[str, Any]], args: argparse.Namespace) -> Dict[str, Any]:
    probe_recs = [] if probe.get("status") == "skipped" else (probe.get("http") or {})
    pipeline_records_total = _aggregate_records(
        [r for r in []]
    ) if False else None

    # 从 runs 的聚合结果重建 pipeline 总量（避免依赖 LLMRecorder 引用）
    pipeline_agg: Dict[str, Any] = {
        "http_attempts": 0, "http_successes": 0, "http_failures": 0, "logical_calls": 0, "retries": 0,
        "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "usage_rows": 0, "usage_missing": 0,
        "task_counts": {}, "failure_status_counts": {}, "errors": [],
    }
    for r in runs:
        tc = r.get("tokens_and_calls", {})
        for k in ("http_attempts", "http_successes", "http_failures", "logical_calls", "retries",
                  "prompt_tokens", "completion_tokens", "total_tokens", "usage_rows", "usage_missing"):
            pipeline_agg[k] += int(tc.get(k) or 0)
        for task, n in (tc.get("task_counts") or {}).items():
            pipeline_agg["task_counts"][task] = pipeline_agg["task_counts"].get(task, 0) + n
        for status, n in (tc.get("failure_status_counts") or {}).items():
            pipeline_agg["failure_status_counts"][status] = pipeline_agg["failure_status_counts"].get(status, 0) + n
        pipeline_agg["errors"].extend(tc.get("errors") or [])

    if probe.get("status") == "skipped":
        probe_counts = {"http_attempts": 0, "http_successes": 0, "http_failures": 0, "logical_calls": 0, "retries": 0,
                        "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "usage_missing": 0}
    else:
        phttp = probe.get("http") or {}
        probe_counts = {k: int(phttp.get(k) or 0) for k in ("http_attempts", "http_successes", "http_failures",
                                                              "logical_calls", "retries", "prompt_tokens",
                                                              "completion_tokens", "total_tokens", "usage_missing")}

    totals = {
        "synthetic_images_selected": len(preflight.get("selected_images") or []),
        "synthetic_images_analyzed": len(runs),
        "synthetic_images_gate_a_pass": sum(1 for r in runs if r.get("gate_a", {}).get("all_passed")),
        "probe": probe_counts,
        "pipeline": pipeline_agg,
        "combined_http_attempts": probe_counts["http_attempts"] + pipeline_agg["http_attempts"],
        "combined_http_successes": probe_counts["http_successes"] + pipeline_agg["http_successes"],
        "combined_http_failures": probe_counts["http_failures"] + pipeline_agg["http_failures"],
        "combined_logical_calls": probe_counts["logical_calls"] + pipeline_agg["logical_calls"],
        "combined_retries": probe_counts["retries"] + pipeline_agg["retries"],
        "combined_prompt_tokens": probe_counts["prompt_tokens"] + pipeline_agg["prompt_tokens"],
        "combined_completion_tokens": probe_counts["completion_tokens"] + pipeline_agg["completion_tokens"],
        "combined_total_tokens": probe_counts["total_tokens"] + pipeline_agg["total_tokens"],
        "combined_usage_missing": probe_counts["usage_missing"] + pipeline_agg["usage_missing"],
        "pipeline_model_calls_reported": sum(int(r.get("report_summary", {}).get("model_calls") or 0) for r in runs),
        "probe_logical_calls": probe_counts["logical_calls"],
        "token_note": "tokens 来自各成功响应的 usage；缺失不估算；total 为响应 total_tokens 之和（缺失时以 prompt+completion 回退）",
    }

    flow_success = bool(runs) and all(r.get("gate_a", {}).get("all_passed") for r in runs)
    obs_results = [r.get("recognition_observation", {}).get("result") for r in runs]
    if not flow_success:
        recognition = "not_evaluated"
        recognition_label = "not_evaluated（Gate A 未全过）"
    elif obs_results and all(x == "pass" for x in obs_results):
        recognition = "expected_match"
        recognition_label = "expected_match（1 正例命中 confirmed + 正常对照无 confirmed/warning；仅 2 张，非完整 Gate B）"
    else:
        recognition = "not_matched"
        recognition_label = "not_matched（Gate A 通过但合成样例期望观察未全命中；非完整 Gate B，不能声称识别验收通过）"

    if flow_success:
        overall = "PASS"
        if isinstance(probe, dict) and probe.get("status") == "ok":
            headline = "Gate A 全过：真实视觉调用、非 simulated、结构化 facts/报告可解析、风险输出存在。链路 canary 通过；识别观察见 §4（仅 2 张合成样例，不是准确率或完整 §6 验收）。"
        elif probe.get("status") == "json_parse_failed":
            headline = "Pipeline Gate A 全过，但直连探针返回 HTTP 成功却未能解析 JSON（探针仅诊断，建议看 §3）；链路 canary 以 Pipeline 为准。"
        else:
            headline = "Pipeline Gate A 全过（探针状态见 §3）。"
    else:
        overall = "FAIL"
        reasons = []
        if preflight.get("blocking_reasons"):
            reasons.append("预检阻塞：" + "、".join(preflight["blocking_reasons"]))
        if probe.get("status") == "gateway_failed":
            reasons.append("直连探针网关不可用")
        if probe.get("status") == "json_parse_failed":
            reasons.append("直连探针 JSON 解析失败")
        if runs:
            bad = [r.get("sample_id") for r in runs if not r.get("gate_a", {}).get("all_passed")]
            if bad:
                reasons.append("Gate A 未过：" + "、".join(str(x) for x in bad))
        if not runs and not preflight.get("blocking_reasons"):
            reasons.append("Pipeline 未执行或全部异常")
        headline = "；".join(reasons) or "未满足链路 canary 条件（详见 §6）"

    payload["probe"] = probe
    payload["pipeline_runs"] = runs
    payload["totals"] = totals
    payload["verdict"] = {
        "overall": overall,
        "headline": headline,
        "flow_canary_verdict": "PASS" if flow_success else "FAIL",
        "probe": probe.get("status", "not_run"),
        "gate_a_all_passed": flow_success,
        "recognition_observation": recognition,
        "recognition_observation_label": recognition_label,
        "scope_note": "仅链路 canary（1 正例 + 1 正常对照的缩减版）；不是准确率评测，也不是完整 5+2 识别验收。",
    }
    payload["failures"] = _failures_summary(probe, runs)
    payload["boundaries"] = _build_boundaries(preflight, len(preflight.get("selected_images") or []), probe, runs, args)
    return payload


# ------------------------------------------------------------------ 主流程

def _parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="低量真实视觉 canary（仅合成样例；默认只允许智谱端点；不打印/写入 Key）",
    )
    parser.add_argument("--dry-run", action="store_true", help="只读预检配置与选样，不发任何网络请求、不写报告")
    parser.add_argument("--images", nargs="*", default=list(DEFAULT_IMAGES),
                        help="合成样例文件名或 data/synth 下相对路径（默认：1 正例 + 1 正常对照）")
    parser.add_argument("--max-images", type=int, default=2,
                        help=f"最多分析的合成图数量（1~{MAX_SYNTHETIC_IMAGES}，默认 2）")
    parser.add_argument("--rate-limit-retries", type=int, default=1,
                        help="本次进程内 SAFETY_LLM_RATE_LIMIT_RETRIES 覆盖值（默认 1，用于低量有界等待；不写配置）")
    parser.add_argument("--skip-probe", action="store_true", help="跳过直连探针（仅诊断用；默认执行）")
    parser.add_argument("--verbose", action="store_true", help="打印更多脱敏诊断行")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    args = _parse_args(argv)
    if args.max_images < 1 or args.max_images > MAX_SYNTHETIC_IMAGES:
        print(f"[usage] --max-images 必须在 1..{MAX_SYNTHETIC_IMAGES} 之间；收到 {args.max_images}", flush=True)
        return 2
    if args.rate_limit_retries < 0:
        print("[usage] --rate-limit-retries 不能为负", flush=True)
        return 2

    started_at = _now_iso()
    wall_started = time.time()

    # 预检（导入 llm 会 load_env_file；只读，不打印 Key）
    try:
        preflight = _preflight(list(args.images or []), args.max_images, STRATEGY_PATH)
        # 兼容：selected_images 在 preflight 里已转为脱敏 dict；主流程需要 Path 与 manifest row
        import llm as _llm  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        print(f"[fail] 预检阶段异常：{_sanitize(f'{type(exc).__name__}: {exc}', 500)}", flush=True)
        return 1

    cfg = preflight["config_redacted"]
    print("[preflight] has_key={} mode={} host={} model={} image_format={} key_source={} blocking={}".format(
        cfg.get("has_api_key"), "api" if cfg.get("has_api_key") else "mock", cfg.get("base_url_host"),
        cfg.get("model"), cfg.get("image_format"), cfg.get("key_source"), preflight.get("blocking_reasons"),
    ), flush=True)
    for img in preflight.get("selected_images") or []:
        print(f"[preflight] selected {img['path']} label={img['label_risk_type']} synthetic=True", flush=True)

    if args.dry_run:
        print(f"[dry-run] preflight_ok={not preflight.get('blocking_reasons')}；未发网络请求、未写报告。", flush=True)
        return 0 if not preflight.get("blocking_reasons") else 1

    payload = _base_payload(preflight, args, started_at)
    probe: Dict[str, Any] = {"status": "not_run", "gateway_reachable": False, "parse_ok": False, "http": {}}
    runs: List[Dict[str, Any]] = []
    exit_code = 1

    try:
        # 进程内设置：tool log 进 work_dir；429/5xx 重试数有界（不写 .env/configs，不改识别开关）
        os.environ["SAFETY_TOOL_LOG"] = str(WORK_DIR / "tool_calls.jsonl")
        os.environ["SAFETY_LLM_RATE_LIMIT_RETRIES"] = str(args.rate_limit_retries)
        WORK_DIR.mkdir(parents=True, exist_ok=True)

        if preflight.get("blocking_reasons"):
            print("[fail] 预检阻塞：" + "；".join(preflight["blocking_reasons"]), flush=True)
            payload = _finalize(payload, preflight, probe, runs, args)
            _write_reports(payload)
            return 1

        # 延迟导入 pipeline（仅真实运行时才加载重型依赖）
        import pipeline as pipeline_module  # noqa: E402

        try:
            pipeline = pipeline_module.SafetyAnalysisPipeline(PROJECT_ROOT, STRATEGY_PATH)
        except Exception as exc:  # noqa: BLE001
            err = _sanitize(f"pipeline 初始化失败：{type(exc).__name__}: {exc}", 800)
            print(f"[fail] {err}", flush=True)
            payload["pipeline_init_error"] = err
            payload = _finalize(payload, preflight, probe, runs, args)
            payload["verdict"]["headline"] = "pipeline 初始化失败：" + err
            payload["failures"].append({"stage": "pipeline_init", "status": "exception", "error": err})
            _write_reports(payload)
            return 1

        llm_obj = pipeline.llm
        llm_class = type(llm_obj).__name__
        llm_mode = getattr(llm_obj, "mode", None)
        is_simulated = bool(getattr(llm_obj, "is_simulated", True))
        if is_simulated or llm_mode != "api" or llm_class != "OpenAICompatibleVisionLLM":
            err = _sanitize(f"Pipeline 实际 LLM 非真实 API：class={llm_class} mode={llm_mode} is_simulated={is_simulated}（get_llm 可能在构造失败时回退 MockLLM）", 400)
            print(f"[fail] {err}", flush=True)
            payload["llm_check_error"] = err
            payload = _finalize(payload, preflight, probe, runs, args)
            payload["verdict"]["headline"] = err
            payload["failures"].append({"stage": "pipeline_llm_init", "status": "mock_fallback", "error": err})
            _write_reports(payload)
            return 1

        # 核对已构造 LLM 与脱敏配置一致（基址/模型/图片格式）
        actual_desc = {
            "model": getattr(llm_obj, "model", None),
            "image_format": getattr(llm_obj, "image_format", None),
            "base_url_host": urlparse(str(getattr(llm_obj, "base_url", "") or "")).hostname or "",
        }
        payload["constructed_llm_redacted"] = {
            "class": llm_class, "mode": llm_mode, "is_simulated": is_simulated, **actual_desc,
        }
        mismatch = []
        if actual_desc["model"] != cfg.get("model"):
            mismatch.append("model")
        if actual_desc["image_format"] != cfg.get("image_format"):
            mismatch.append("image_format")
        if actual_desc["base_url_host"] != cfg.get("base_url_host"):
            mismatch.append("base_url_host")
        if mismatch:
            err = _sanitize(f"构造后的 LLM 与预检配置不一致：{mismatch}", 300)
            print(f"[fail] {err}", flush=True)
            payload["constructed_mismatch"] = mismatch
            payload = _finalize(payload, preflight, probe, runs, args)
            payload["verdict"]["headline"] = err
            payload["failures"].append({"stage": "pipeline_llm_mismatch", "status": "config_mismatch", "error": err})
            _write_reports(payload)
            return 1

        recorder = LLMRecorder(llm_obj, _sanitize)
        recorder.install()
        try:
            resolved = preflight.get("_resolved") or []
            selected_paths = [p for p, _row in resolved]
            rows_by_path = {p: row for p, row in resolved}

            # 1) 直连探针（同一合成图，默认第 1 张）
            if args.skip_probe:
                probe = {"status": "skipped", "gateway_reachable": False, "parse_ok": False, "http": {}}
                print("[probe] skipped", flush=True)
                gateway_ok = True
            else:
                probe_img, probe_row = resolved[0]
                probe = _run_probe(llm_obj, recorder, probe_img, probe_row)
                print("[probe] status={} gateway_reachable={} parse_ok={} elapsed_ms={} http={}/{} tokens={}".format(
                    probe["status"], probe["gateway_reachable"], probe["parse_ok"], probe["elapsed_ms"],
                    (probe.get("http") or {}).get("http_attempts"), (probe.get("http") or {}).get("http_successes"),
                    (probe.get("http") or {}).get("total_tokens"),
                ), flush=True)
                if probe.get("error"):
                    print("[probe] error=" + _sanitize(probe.get("error"), 400), flush=True)
                gateway_ok = bool(probe.get("gateway_reachable"))

            # 2) Pipeline analyze（只在网关可达时执行；逐张，Gate A 失败则不再消耗后续样例）
            if not gateway_ok:
                payload["pipeline_skipped_reason"] = "direct_probe_gateway_unreachable（直连探针 HTTP 未成功，未运行 Pipeline，避免无效消耗）"
                print("[pipeline] skipped: " + payload["pipeline_skipped_reason"], flush=True)
            else:
                strategy_info = preflight.get("strategy") or {}
                for idx, (img, row) in enumerate(resolved):
                    if runs and not runs[-1].get("gate_a", {}).get("all_passed"):
                        payload["pipeline_skipped_reason"] = f"previous_run_gate_a_failed（{runs[-1].get('sample_id')}）；低量 canary 不继续消耗后续样例"
                        print("[pipeline] stop further runs: previous Gate A failed", flush=True)
                        break
                    run = _run_pipeline_sample(
                        pipeline, recorder, img, row, strategy_info, preflight.get("_public") or {}, WORK_DIR,
                    )
                    runs.append(run)
                    rs = run.get("report_summary", {})
                    tc = run.get("tokens_and_calls", {})
                    print("[pipeline] sample={} status={} gate_a={} mode={} llm={}/{} model_calls={} analysis_errors={} wall_ms={} total_tokens={} findings={}".format(
                        run.get("sample_id"), run.get("run_status"),
                        "PASS" if run.get("gate_a", {}).get("all_passed") else "FAIL",
                        rs.get("mode"), run.get("gate_a", {}).get("llm_class"), run.get("gate_a", {}).get("llm_mode"),
                        rs.get("model_calls"), rs.get("analysis_errors_count"), run.get("wall_ms"),
                        tc.get("total_tokens"), rs.get("findings_count"),
                    ), flush=True)
                    if args.verbose or run.get("run_status") != "ok":
                        print("[pipeline] gate_a_detail=" + json.dumps(
                            {k: run.get("gate_a", {}).get(k) for k in (
                                "mode_api", "llm_not_simulated", "model_calls_ge_1", "analysis_errors_empty",
                                "facts_parseable", "report_json_parseable", "risk_output_present",
                                "config_model_matches", "findings_valid", "all_passed")},
                            ensure_ascii=False), flush=True)
                    if rs.get("analysis_errors"):
                        print("[pipeline] analysis_errors=" + _sanitize(json.dumps(rs["analysis_errors"], ensure_ascii=False), 500), flush=True)
                    if tc.get("errors"):
                        print("[pipeline] http_errors=" + _sanitize(json.dumps(tc["errors"][:3], ensure_ascii=False), 500), flush=True)
                    if run.get("exception"):
                        print("[pipeline] exception=" + _sanitize(str(run.get("exception")), 500), flush=True)
        finally:
            recorder.restore()

        payload = _finalize(payload, preflight, probe, runs, args)
        json_text, md_text = _write_reports(payload)
        print("[done] overall={} probe={} gate_a={} runs_ok={}/{} combined_http={}/{} combined_tokens={} elapsed_s={:.1f}".format(
            payload["verdict"]["overall"], probe.get("status"),
            "PASS" if payload["verdict"]["gate_a_all_passed"] else "FAIL",
            sum(1 for r in runs if r.get("gate_a", {}).get("all_passed")), len(runs),
            payload["totals"]["combined_http_successes"], payload["totals"]["combined_http_attempts"],
            payload["totals"]["combined_total_tokens"], time.time() - wall_started,
        ), flush=True)
        print(f"[done] wrote {_rel(OUT_JSON)} ({len(json_text)} chars), {_rel(OUT_MD)} ({len(md_text)} chars), work_dir={_rel(WORK_DIR)}", flush=True)
        exit_code = 0 if payload["verdict"]["overall"] == "PASS" else 1
        return exit_code
    except Exception as exc:  # noqa: BLE001 - 任何未知异常也如实落盘脱敏失败报告
        err = _sanitize(f"{type(exc).__name__}: {exc}", 800)
        print(f"[fatal] {err}", flush=True)
        try:
            payload.setdefault("pipeline_init_error", None)
            payload["fatal_error"] = err
            if not payload.get("verdict"):
                payload = _finalize(payload, preflight, probe, runs, args)
                payload["verdict"]["headline"] = "脚本运行异常：" + err
                payload.setdefault("failures", []).append({"stage": "script", "status": "fatal_exception", "error": err})
            _write_reports(payload)
        except Exception as write_exc:  # noqa: BLE001
            print("[fatal] 写报告失败：" + _sanitize(f"{type(write_exc).__name__}: {write_exc}", 500), flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
