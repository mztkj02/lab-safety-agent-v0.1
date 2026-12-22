"""不确定项驱动的主动取证原型（默认 off / DRY-RUN；无真实 API、无图片 IO）。
- plan_active_evidence：纯规划；只对配置允许的 uncertain/低置信/证据边界(含遮挡)项出定向 crop 请求，无可靠 bbox/显式 zone 则 skip 不盲裁。
- EvidenceBudget：max_requests、max_calls(含重试)、max_tokens、timeout、每请求重试上限 N；默认每次 run 新建，同样本多次调用请传同一个 budget= 共享计数。
- run_active_evidence：llm=None 只回计划；外部/fake 执行器只接受 {"facts":{...}} 或 {"observed":true|false|"unknown","evidence":...}，只作 structured facts_patch；不新增 finding、不让 LLM 直写 status/severity；异常/非法/超时/超 token 记失败、扣预算、fallback 原 finding；无 evaluator 不改 finding、无结论。
- evaluator(finding_copy, facts_patch) 仅 rule_authoritative is True 时经 apply_rule_reentry 按规则结果标注 finding 副本；适配口待接 facts-only 桥/规则重入，不宣称真实模型或收益已验证；对应 crop_region 死代码改为不确定项驱动，本文件不改 pipeline。"""
from __future__ import annotations
import copy, json, math, threading
from collections.abc import Mapping
from typing import Any, Dict, List, Optional, Tuple
SOURCE = "active_evidence"
_STATUSES, _SEVERITIES = {"confirmed", "warning", "uncertain", "rejected"}, {"high", "medium", "low", "uncertain"}
_RULE_STATUS_RANK = {"rejected": 0, "uncertain": 1, "candidate": 1, "warning": 2, "confirmed": 3}
_RULE_SEVERITY_RANK = {"uncertain": 0, "low": 1, "medium": 2, "high": 3}
#: Bound the number of still-running timed-out LLM calls; on timeout the late thread keeps
#: running (threads cannot be force-cancelled) but at most this many can be outstanding.
_MAX_INFLIGHT_LLM_CALLS = 4
_LLM_INFLIGHT = threading.BoundedSemaphore(_MAX_INFLIGHT_LLM_CALLS)
OCCLUSION_MARKERS = ("遮挡", "被挡", "occluded", "occlusion", "obscured", "partially_visible")
BOUNDARY_MARKERS = ("边界", "不可见", "看不清", "模糊", "无法确认", "不完整", "visible_region_only", "illegible", "unclear", "partially visible", "unknown")
DEFAULT_CFG = {"enabled": False, "trigger_on_uncertain": True, "trigger_on_low_confidence": True, "trigger_on_evidence_boundary": True, "low_confidence_threshold": 0.85, "low_confidence_severities": ("high",), "risk_types": None, "max_requests": 2, "max_calls": 4, "max_tokens": 1200, "timeout_s": 8.0, "max_retries_per_request": 1, "sample_id": None, "questions": {}}
QUESTIONS = {k: "只看裁剪图：" + v + "看不清答 unknown。只答约定 JSON（facts）。" for k, v in {
    "reagent_management": "容器标签是否清晰可读？读出名称/浓度/GHS 危险标识；标签缺失、脱落、无法辨认或被遮挡请明确说出。",
    "flammable_near_heat": "是否可见明火/加热板/其它热源，是否正在工作？它与邻近可燃物或容器的距离约多少 cm、是否同台面？",
    "spill_or_obstruction": "是液体洒漏、反光/阴影还是固体？液体边界是否可见、是否正在泄漏？若是障碍物，是否阻塞通道？",
    "ppe_missing": "人物面部/眼部是否可见？护目镜/安全眼镜是否实际覆盖眼睛（推到额头、挂脖子、手持不算）？",
    "food_or_drink": "是否为食品/饮料？是否位于实验区台面或实验设备旁？",
    "packaging_damage": "包装/无菌屏障是否破损、内容物是否暴露？破损明确可见还是仅疑似？",
    "container_bulging": "容器是否明确鼓胀、变形或渗漏？还是正常形状？",
}.items()}
_DEFAULT_QUESTION = "只看裁剪图：框内目标是否清晰可见？请给出与风险类型相关的可见事实与不确定处，看不清答 unknown。只答约定 JSON（facts）。"
def _flag(value, default=False):
    """R2F-02：布尔配置严格解析。字符串 "false"/"0"/"off"/"no" 不能被 bool() 当真。"""
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        s = value.strip().lower()
        if s in ("1", "true", "yes", "on", "y"):
            return True
        if s in ("0", "false", "no", "off", "n", ""):
            return False
    return default
_BOOL_KEYS = ("enabled", "trigger_on_uncertain", "trigger_on_low_confidence", "trigger_on_evidence_boundary")
def _merge_cfg(cfg=None):
    merged = copy.deepcopy(DEFAULT_CFG)
    if isinstance(cfg, Mapping):
        merged.update(cfg)
        if "timeout" in cfg and "timeout_s" not in cfg: merged["timeout_s"] = cfg["timeout"]
        if "max_retries" in cfg and "max_retries_per_request" not in cfg: merged["max_retries_per_request"] = cfg["max_retries"]
        for _k in _BOOL_KEYS:
            merged[_k] = _flag(merged.get(_k), bool(DEFAULT_CFG.get(_k)))
    return merged
def _ref(f, i): return {"rule_id": str(f.get("rule_id") or ""), "risk_type": str(f.get("risk_type") or ""), "index": int(i)}
def _summary(f):
    return {"status": str(f.get("status") or ""), "severity": str(f.get("severity") or ""), "confidence": f.get("confidence"), "uncertainty": str(f.get("uncertainty") or "")} if isinstance(f, Mapping) else {"status": "", "severity": "", "confidence": None, "uncertainty": ""}
def _raw4(raw):
    if isinstance(raw, Mapping): raw = raw.get("bbox") if raw.get("bbox") is not None else raw.get("bbox_xyxy")
    if isinstance(raw, str): raw = raw.replace(",", " ").split()
    if not isinstance(raw, (list, tuple)) or len(raw) != 4: return None
    try: vals = [float(v) for v in raw]
    except (TypeError, ValueError): return None
    return vals if all(math.isfinite(v) for v in vals) else None
def _pixel_box(raw, w, h):
    vals = _raw4(raw)
    if vals is None: return None
    x1, y1, x2, y2 = max(0.0, min(vals[0], w)), max(0.0, min(vals[1], h)), max(0.0, min(vals[2], w)), max(0.0, min(vals[3], h))
    return [round(v, 2) for v in (x1, y1, x2, y2)] if x2 - x1 > 0 and y2 - y1 > 0 else None
def _zone_box(raw, w, h):
    """显式 zone：像素 bbox 或归一化 xyxy(0..1)；命名区域字符串不算可裁几何。"""
    if isinstance(raw, Mapping):
        for key in ("bbox_xyxy", "bbox", "xyxy", "pixel_xyxy"):
            if key in raw: return _pixel_box(raw[key], w, h)
        raw = raw.get("xyxy_norm") or raw.get("norm_xyxy") or raw.get("normalized")
    vals = _raw4(raw)
    if vals is None: return None
    return _pixel_box([vals[0] * w, vals[1] * h, vals[2] * w, vals[3] * h], w, h) if all(0.0 <= v <= 1.0 for v in vals) else _pixel_box(vals, w, h)
def _locate(f, size):
    if not size: return None, ""
    w, h = size
    for key, fn in (("bbox", _pixel_box), ("bbox_xyxy", _pixel_box), ("zone_bbox", _pixel_box), ("zone", _zone_box)):
        if f.get(key) is not None:
            box = fn(f[key], w, h)
            if box: return box, f"finding.{key}"
    return None, ""
def _image_size(image, cfg):
    raw = cfg.get("image_size")
    if raw is None and isinstance(image, Mapping): raw = image.get("image_size") or image.get("size") or ((image.get("width"), image.get("height")) if "width" in image and "height" in image else None)
    if raw is None and isinstance(image, (list, tuple)) and len(image) == 2: raw = image
    if raw is None and image is not None and not isinstance(image, Mapping) and not isinstance(image, (list, tuple)): raw = getattr(image, "size", None) or (getattr(image, "width", None), getattr(image, "height", None))
    if isinstance(raw, Mapping): raw = (raw["width"], raw["height"]) if "width" in raw and "height" in raw else (raw.get("image_size") or raw.get("size") or raw.get("wh"))
    try: w, h = float(raw[0]), float(raw[1])
    except (TypeError, ValueError, IndexError, KeyError): return None
    return (int(w), int(h)) if math.isfinite(w) and math.isfinite(h) and w > 0 and h > 0 else None
def _boundary(f):
    if f.get("occluded") is True or str(f.get("visibility") or "").lower() in {"occluded", "occlusion", "partial", "partially_occluded", "blocked"}: return "occlusion"
    caveat = str(f.get("evidence_caveat") or "").strip(); text = " ".join(str(f.get(k) or "") for k in ("evidence_caveat", "uncertainty", "evidence")).lower()
    if any(m in text for m in OCCLUSION_MARKERS): return "occlusion"
    return "evidence_boundary" if caveat or any(m in text for m in BOUNDARY_MARKERS) else ""
def _trigger(f, cfg):
    """返回 (触发 reason_code 或 None, 未触发 skip reason)；rejected 永不触发。"""
    status = str(f.get("status") or "").lower()
    if status == "rejected": return None, "rejected"
    boundary = _boundary(f)
    if boundary and _flag(cfg.get("trigger_on_evidence_boundary", True), True): return boundary, ""
    if status == "uncertain" and _flag(cfg.get("trigger_on_uncertain", True), True): return "uncertain", ""
    try: confidence = float(f.get("confidence"))
    except (TypeError, ValueError): confidence = 0.0
    if status in {"confirmed", "warning"} and _flag(cfg.get("trigger_on_low_confidence", True), True) and confidence < float(cfg.get("low_confidence_threshold", 0.85)) and str(f.get("severity") or "") in set(cfg.get("low_confidence_severities") or ()): return "low_confidence", ""
    return None, "not_triggered"
def _budget_key(findings, cfg):
    sample = cfg.get("sample_id") or ((findings[0].get("source_image") or findings[0].get("sample_id")) if findings else None)
    return f"{SOURCE}:{sample or 'default'}"
def plan_active_evidence(findings, image_size, *, cfg=None):
    """纯规划器：不调用模型、不做 IO、不改输入。默认 off；只对配置允许的项出请求。"""
    cfg, rows = _merge_cfg(cfg), copy.deepcopy(list(findings or [])); enabled = _flag(cfg.get("enabled"), False); key = _budget_key(rows, cfg)
    out = {"source": SOURCE, "enabled": enabled, "budget_key": key, "image_size": list(image_size) if isinstance(image_size, (list, tuple)) and len(image_size) == 2 else None, "requests": [], "skipped": [], "reason_code": "" if enabled else "disabled"}
    if not enabled: return out
    size, cap, allowed = _image_size(None, {"image_size": image_size}), max(0, int(cfg.get("max_requests", 2))), (set(cfg["risk_types"]) if cfg.get("risk_types") else None)
    questions = cfg.get("questions") or {}
    for index, f in enumerate(rows):
        ref, before = _ref(f, index), _summary(f); reason, skip = _trigger(f, cfg)
        if not reason: out["skipped"].append({"finding_ref": ref, "reason_code": skip, "before": before}); continue
        if allowed is not None and ref["risk_type"] not in allowed: out["skipped"].append({"finding_ref": ref, "reason_code": "risk_type_not_allowed", "before": before}); continue
        box, source = _locate(f, size)
        if box is None: out["skipped"].append({"finding_ref": ref, "reason_code": "no_reliable_bbox", "before": before}); continue
        if len(out["requests"]) >= cap: out["skipped"].append({"finding_ref": ref, "reason_code": "max_requests", "before": before}); continue
        rid = f"ae:{index}:{ref['rule_id'] or ref['risk_type'] or 'finding'}"; question = str(questions.get(ref["risk_type"]) or QUESTIONS.get(ref["risk_type"]) or _DEFAULT_QUESTION)
        out["requests"].append({"request_id": rid, "finding_ref": ref, "reason_code": reason, "risk_type": ref["risk_type"], "bbox": box, "zone": {"bbox": box, "space": "pixel_xyxy", "source": source}, "image_size": [int(size[0]), int(size[1])], "question": question, "budget_key": key, "expected_json": ["facts", "observed_evidence"], "source": SOURCE})
    return out
class EvidenceBudget:
    """预算计数器：requests / calls（含重试）/ tokens / 单次 timeout / 每请求重试上限。

    可传给 run_active_evidence(budget=...) 跨同一个样本的多次调用共享计数；不传时
    run_active_evidence 按 cfg 新建一个仅覆盖本次调用的预算。
    """
    def __init__(self, max_requests=2, max_calls=4, max_tokens=1200, timeout_s=8.0, max_retries_per_request=1, *, timeout=None, max_retries=None):
        if timeout is not None: timeout_s = timeout
        if max_retries is not None: max_retries_per_request = max_retries
        if min(int(max_requests), int(max_calls), int(max_tokens), int(max_retries_per_request)) < 0 or float(timeout_s) <= 0: raise ValueError("预算参数必须非负且 timeout_s > 0")
        self.max_requests, self.max_calls, self.max_tokens, self.timeout_s, self.max_retries_per_request = int(max_requests), int(max_calls), int(max_tokens), float(timeout_s), int(max_retries_per_request)
        self.requests = self.calls = self.tokens = 0
    @classmethod
    def from_cfg(cls, cfg=None):
        c = _merge_cfg(cfg); return cls(c["max_requests"], c["max_calls"], c["max_tokens"], c["timeout_s"], c["max_retries_per_request"])
    def can_request(self): return self.requests < self.max_requests
    def charge_request(self):
        if not self.can_request(): raise RuntimeError("max_requests exhausted")
        self.requests += 1
    def can_call(self, prompt_tokens=0): return self.calls < self.max_calls and self.tokens + max(0, int(prompt_tokens)) + 1 <= self.max_tokens
    def charge_call(self, prompt_tokens=0): self.calls += 1; self.tokens += max(0, int(prompt_tokens))
    def charge_tokens(self, tokens): self.tokens += max(0, int(tokens))
    def snapshot(self):
        return {"max_requests": self.max_requests, "max_calls": self.max_calls, "max_tokens": self.max_tokens, "timeout_s": self.timeout_s, "max_retries_per_request": self.max_retries_per_request, "requests": self.requests, "calls": self.calls, "tokens": self.tokens, "remaining": {"requests": max(0, self.max_requests - self.requests), "calls": max(0, self.max_calls - self.calls), "tokens": max(0, self.max_tokens - self.tokens)}}
def _estimate_tokens(value):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str) if isinstance(value, (Mapping, list, tuple)) else str(value)
    return max(1, (len(text) + 3) // 4)
def _call_with_timeout(fn, timeout_s):
    # Do not create an unbounded number of lingering daemon threads when an LLM call hangs:
    # at most _MAX_INFLIGHT_LLM_CALLS timed-out calls may still be running. A slot is released
    # only when the late call actually finishes; once exhausted, new calls fail fast/timeout.
    if not _LLM_INFLIGHT.acquire(blocking=False):
        raise TimeoutError("active_evidence llm concurrency slots exhausted")
    box = {}
    def runner():
        try: box["value"] = fn()
        except BaseException as exc: box["error"] = exc
        finally: _LLM_INFLIGHT.release()
    thread = threading.Thread(target=runner, daemon=True, name="active-evidence-llm")
    try: thread.start()
    except BaseException:
        _LLM_INFLIGHT.release()
        raise
    thread.join(timeout_s)
    if thread.is_alive(): raise TimeoutError("active_evidence llm call timeout")
    if "error" in box: raise box["error"]
    return box.get("value")
def _usage_tokens(raw):
    usage = raw.get("usage")
    for value in (usage.get("total_tokens") if isinstance(usage, Mapping) else None, usage.get("tokens") if isinstance(usage, Mapping) else None, raw.get("tokens"), raw.get("token_usage")):
        if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value)) and value >= 0: return int(value)
    return None
def _load_json(raw):
    if not isinstance(raw, str): return raw
    text = raw.strip()
    if text.startswith("```"): text = (text.split("\n", 1)[1] if "\n" in text else text).rsplit("```", 1)[0].strip()
    return json.loads(text)
def _reported_usage_total(raw):
    """Provider-reported total tokens for this response (None when unavailable/invalid)."""
    obj = raw
    if isinstance(raw, str):
        try: obj = _load_json(raw)
        except (TypeError, ValueError): return None
    if not isinstance(obj, Mapping): return None
    return _usage_tokens(obj)
def _parse_result(raw):
    """只接受约定 JSON；返回 (patch 或 None, token 估计, 失败 reason)。"""
    if isinstance(raw, str):
        try: raw = _load_json(raw)
        except (TypeError, ValueError): return None, _estimate_tokens(raw), "invalid_json"
    if not isinstance(raw, Mapping): return None, _estimate_tokens(raw), "invalid_payload"
    tokens = _usage_tokens(raw); tokens = _estimate_tokens(raw) if tokens is None else tokens
    if "facts" in raw:
        facts = raw["facts"]
        return ({"facts": copy.deepcopy(dict(facts))}, tokens, "") if isinstance(facts, Mapping) and facts else (None, tokens, "invalid_payload")
    if "observed" in raw:
        observed, evidence = raw["observed"], raw.get("evidence")
        if not (isinstance(observed, bool) or observed == "unknown") or "evidence" not in raw or not isinstance(evidence, (Mapping, list, str)) or (observed is True and not evidence): return None, tokens, "invalid_payload"
        return {"observed": observed, "evidence": copy.deepcopy(evidence)}, tokens, ""
    return None, tokens, "invalid_payload"
def apply_rule_reentry(finding, evaluation):
    """仅 rule_authoritative is True 才按规则结果标注 finding 副本；否则原样副本。不新增 finding。

    写回层也守住「只升不降」：拒绝比原 finding 更弱的 status/severity/confidence，并拒绝
    rule_id/risk_type 与 finding 明确不一致的跨规则结果（ValueError，由 run 记 invalid_rule_result）。
    """
    new = copy.deepcopy(dict(finding))
    if not isinstance(evaluation, Mapping) or evaluation.get("rule_authoritative") is not True: return new
    rule = evaluation.get("result") if isinstance(evaluation.get("result"), Mapping) else evaluation
    status, severity, confidence = rule.get("status"), rule.get("severity"), rule.get("confidence")
    if status not in _STATUSES: raise ValueError(f"invalid rule status: {status!r}")
    if severity not in _SEVERITIES: raise ValueError(f"invalid rule severity: {severity!r}")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not math.isfinite(float(confidence)): raise ValueError("invalid rule confidence")
    conf_value = max(0.0, min(1.0, float(confidence)))
    new_conf = round(conf_value, 3)
    old_status, old_severity = str(new.get("status") or "").strip().lower(), str(new.get("severity") or "").strip().lower()
    if status in _RULE_STATUS_RANK and old_status in _RULE_STATUS_RANK and _RULE_STATUS_RANK[status] < _RULE_STATUS_RANK[old_status]:
        raise ValueError(f"rule candidate weaker: status {status!r} < finding {old_status!r}")
    if severity in _RULE_SEVERITY_RANK and old_severity in _RULE_SEVERITY_RANK and _RULE_SEVERITY_RANK[severity] < _RULE_SEVERITY_RANK[old_severity]:
        raise ValueError(f"rule candidate weaker: severity {severity!r} < finding {old_severity!r}")
    old_conf = new.get("confidence")
    if isinstance(old_conf, (int, float)) and not isinstance(old_conf, bool) and math.isfinite(float(old_conf)) and conf_value < float(old_conf) - 1e-9:
        raise ValueError(f"rule candidate weaker: confidence {conf_value!r} < finding {old_conf!r}")
    f_rule_id, r_rule_id = str(new.get("rule_id") or "").strip(), str(rule.get("rule_id") or "").strip()
    if f_rule_id and r_rule_id and f_rule_id != r_rule_id:
        raise ValueError(f"rule_id mismatch: {r_rule_id!r} != finding {f_rule_id!r}")
    f_risk_type, r_risk_type = str(new.get("risk_type") or "").strip(), str(rule.get("risk_type") or "").strip()
    if f_risk_type and r_risk_type and f_risk_type != r_risk_type:
        raise ValueError(f"risk_type mismatch: {r_risk_type!r} != finding {f_risk_type!r}")
    new.update(status=status, severity=severity, confidence=new_conf, needs_human_review=status == "uncertain", rule_authoritative=True)
    for key in ("evidence", "uncertainty"):
        if key in rule: new[key] = str(rule[key] or "")
    return new
def run_active_evidence(findings, image=None, llm=None, evaluator=None, *, cfg=None, budget=None):
    """规划 + 可选受预算执行 + 可选规则 evaluator 回灌；默认 off / llm=None 只 DRY-RUN。

    image 只读尺寸或 cfg["image_size"]，不打开/不裁像素。budget 可传共享 EvidenceBudget：
    同一样本多次调用（分块/重试）时用它把 requests/calls/tokens 跨调用累计；不传则每次调用
    按 cfg 新建（单次调用预算）。budget_key 只是样本审计标签，不自动共享计数。
    """
    if budget is not None and not isinstance(budget, EvidenceBudget): raise TypeError("budget must be an EvidenceBudget or None")
    cfg = _merge_cfg(cfg); working = copy.deepcopy(list(findings or [])); plan = plan_active_evidence(working, _image_size(image, cfg), cfg=cfg)
    budget = budget if budget is not None else EvidenceBudget.from_cfg(cfg); audit, results, patches, facts_patch, changed = [], [], [], {}, False
    mode = "disabled" if not plan["enabled"] else ("dry_run" if llm is None else "executed")
    def record(event, reason_code="", request_id="", ref=None, before=None, after=None, **extra):
        audit.append({"event": event, "source": SOURCE, "request_id": request_id, "finding_ref": copy.deepcopy(dict(ref)) if isinstance(ref, Mapping) else None, "reason_code": reason_code, "before": copy.deepcopy(dict(before)) if isinstance(before, Mapping) else before, "after": copy.deepcopy(dict(after)) if isinstance(after, Mapping) else after, "budget": budget.snapshot(), "budget_key": plan["budget_key"], **extra})
    for skip in plan["skipped"]: record("skip", skip["reason_code"], ref=skip.get("finding_ref"), before=skip.get("before"), after=skip.get("before"))
    if mode == "dry_run":
        for req in plan["requests"]:
            before = _summary(working[req["finding_ref"]["index"]]); record("planned", "dry_run", req["request_id"], req["finding_ref"], before, before)
    elif mode == "executed":
        retries = budget.max_retries_per_request
        for req in plan["requests"]:
            ref, index = req["finding_ref"], req["finding_ref"]["index"]; before = _summary(working[index]); rid = req["request_id"]
            result = {"request_id": rid, "finding_ref": copy.deepcopy(ref), "status": "failed", "reason_code": "", "attempts": 0, "calls": 0, "tokens": 0, "failures": [], "facts_patch": None, "reentry": "none"}
            c0, t0, prompt_tokens = budget.calls, budget.tokens, _estimate_tokens(req)
            if not budget.can_request() or not budget.can_call(prompt_tokens):
                reason = "max_requests" if not budget.can_request() else ("max_tokens" if budget.calls < budget.max_calls else "max_calls")
                result.update(status="skipped", reason_code=reason); record("skip", reason, rid, ref, before, before); results.append(result); continue
            budget.charge_request(); patch, attempts, stop = None, 0, False
            while attempts <= retries and not stop:
                if not budget.can_call(prompt_tokens):
                    reason = "max_tokens" if budget.calls < budget.max_calls else "max_calls"; result["failures"].append(reason); record("failure", reason, rid, ref, before, before, attempt=attempts); break
                attempt_t0 = budget.tokens
                attempts += 1; budget.charge_call(prompt_tokens)
                try: raw = _call_with_timeout(lambda req=req: llm(copy.deepcopy(req)), budget.timeout_s)
                except TimeoutError: err = "timeout"
                except Exception: err = "llm_error"
                else:
                    parsed, resp_tokens, err = _parse_result(raw)
                    reported = _reported_usage_total(raw)
                    if reported is not None and reported > 0:
                        # usage.total_tokens is authoritative and already includes prompt tokens.
                        # Replace this attempt's prompt pre-charge with the true total (do not add both).
                        budget.tokens = attempt_t0 + reported
                    elif reported is not None:
                        # R3-FACT-06：0 不可信（不能退掉 prompt 预扣）；>0 的 total 按 provider 权威值
                        budget.tokens = attempt_t0 + max(int(reported), int(prompt_tokens))
                    else:
                        budget.charge_tokens(resp_tokens)
                    if budget.tokens > budget.max_tokens: err = "token_budget_exceeded"; stop = True
                    elif not err: patch = parsed
                if err:
                    result["failures"].append(err); record("failure", err, rid, ref, before, before, attempt=attempts, raw_preview="" if err in {"timeout", "llm_error"} else str(raw)[:160])
                    continue
                break
            result.update(attempts=attempts, calls=budget.calls - c0, tokens=budget.tokens - t0)
            if patch is None:
                result["reason_code"] = result["failures"][-1] if result["failures"] else "not_executed"; results.append(result); continue
            payload = {"finding_ref": copy.deepcopy(ref), "request_id": rid, "source": SOURCE, **patch}; result.update(status="adopted", reason_code=req["reason_code"], facts_patch=payload)
            patches.append(payload); facts_patch[rid] = payload; record("adopt", req["reason_code"], rid, ref, before, before, facts_patch=copy.deepcopy(patch))
            if evaluator is None: results.append(result); continue
            try:
                evaluation = evaluator(copy.deepcopy(working[index]), copy.deepcopy(payload)); evaluation = {} if evaluation is None else evaluation
                if not isinstance(evaluation, Mapping): raise TypeError("evaluator must return mapping")
            except Exception: result["reentry"] = "evaluator_error"; record("failure", "evaluator_error", rid, ref, before, before); results.append(result); continue
            if evaluation.get("rule_authoritative") is not True:
                result["reentry"] = "facts_only"; record("facts_only", str(evaluation.get("reason_code") or "not_rule_authoritative"), rid, ref, before, before); results.append(result); continue
            try: candidate = apply_rule_reentry(working[index], evaluation)
            except Exception: result["reentry"] = "invalid_rule_result"; record("failure", "invalid_rule_result", rid, ref, before, before); results.append(result); continue
            after = _summary(candidate)
            if candidate != working[index]:
                candidate.setdefault("active_evidence", []).append({"event": "rule_reentry", "source": SOURCE, "request_id": rid, "before": copy.deepcopy(before), "after": copy.deepcopy(after), "rule_authoritative": True})
                working[index], changed = candidate, True; result.update(reentry="rule_authoritative", after=after); record("reentry", "rule_authoritative", rid, ref, before, after)
            else: result["reentry"] = "rule_no_change"; record("facts_only", "rule_no_change", rid, ref, before, before)
            results.append(result)
    return {"source": SOURCE, "mode": mode, "enabled": bool(plan["enabled"]), "dry_run": mode != "executed", "budget_key": plan["budget_key"], "plan": plan, "requests": plan["requests"], "results": results, "patches": patches, "facts_patch": facts_patch, "findings": working, "audit": audit, "budget": budget.snapshot(), "changed": changed}
__all__ = ["EvidenceBudget", "QUESTIONS", "apply_rule_reentry", "plan_active_evidence", "run_active_evidence"]
