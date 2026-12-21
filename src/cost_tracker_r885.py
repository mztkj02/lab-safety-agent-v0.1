"""Token + estimated-cost tracking for LabScope (r885).

Everything here is an **estimate** (``est.``) for the "how much have I spent"
header and the per-execution budget guard.  It is not a bill: prices come from
``configs/model_prices_r885.json`` (user-editable), a model without a price is
reported as *unknown* (``est_cost_usd = None``, tokens still counted) and never
gets a made-up dollar amount.  Actual provider billing is authoritative.

Public API
----------
``load_price_table(path=None, *, strict=False)`` -> dict
``read_ledger(path=None)`` -> list[dict]
``CostTracker(ledger_path=..., prices_path=..., execution_id=None, ...)``
    ``record(usage, model, price_hints=None)`` -> ledger record dict
        ``usage``: ``{"prompt_tokens": int, "completion_tokens": int}``
        (Anthropic ``input_tokens`` / ``output_tokens`` also accepted.)
        Appends one JSON line to ``reports/cost_ledger_r885.jsonl``.
    ``summary(scope="execution")`` -> dict
        ``{calls, prompt_tokens, completion_tokens, est_cost_usd, by_model, ...}``
        ``scope="all"`` aggregates the whole ledger file instead.
    ``check_budget(prefs)`` -> dict
        ``exceeded`` True once this execution's est. spend has reached
        ``max_cost_usd_per_execution`` (``prefs`` may be the prefs dict or a
        number).  ``unknown_cost_calls`` / ``budget_status`` surface uncertainty.
    ``start_execution(execution_id=None)`` -> new execution id (resets counters)
    ``reload_prices()`` -> reload the price table
``estimate_cost(usage, model, price_hints=None, prices=None)`` -> dict
    Pure helper (no ledger write) returning tokens + est cost.

Estimate semantics
------------------
* Price unit is USD per 1,000,000 tokens (input / output separately).
* A zero cost from a free/local model is a *known* 0.0.
* Unknown price for a token type that was actually used -> ``est_cost_usd=None``,
  ``price_known=False``; ``summary()["est_cost_usd"]`` sums only known costs and
  sets ``unknown_cost_calls`` / ``cost_complete=False``.  Never fake a number.
* ``price_hints`` (per call, or tracker-level) override the table for a model:
  ``{"input_usd_per_1m": 0.2, "output_usd_per_1m": 0.8}`` (aliases ``in``/``out``
  and ``usd_per_mtok_in``/``usd_per_mtok_out`` also accepted), a ``(in, out)``
  tuple, or a mapping ``{model: row}``.  ``None`` in a hint means "unknown".
"""
from __future__ import annotations

import copy
import json
import math
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LEDGER_PATH = PROJECT_ROOT / "reports" / "cost_ledger_r885.jsonl"
DEFAULT_PRICES_PATH = PROJECT_ROOT / "configs" / "model_prices_r885.json"
SCHEMA = "cost-ledger-r885-v1"
COST_LABEL = "est."
CURRENCY = "USD"
DEFAULT_BUDGET_USD = 0.5  # mirrors configs/ux_preferences.json DEFAULTS


class BudgetExhausted(RuntimeError):
    """Raised by a server budget guard *before* a model request is sent.

    It is deliberately distinct from provider/network failures: the request
    was not made and must not be counted as a model attempt.
    """


_INPUT_KEYS = ("input_usd_per_1m", "usd_per_1m_input", "usd_per_mtok_in", "in", "input")
_OUTPUT_KEYS = ("output_usd_per_1m", "usd_per_1m_output", "usd_per_mtok_out", "out", "output")
_ALL_PRICE_KEYS = _INPUT_KEYS + _OUTPUT_KEYS
_USAGE_PROMPT_KEYS = ("prompt_tokens", "input_tokens")
_USAGE_COMPLETION_KEYS = ("completion_tokens", "output_tokens")


# --------------------------------------------------------------------------- small helpers
def _now_iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).astimezone().isoformat(timespec="seconds")


def _new_execution_id(ts: float) -> str:
    return f"exec-{time.strftime('%Y%m%d-%H%M%S', time.localtime(ts))}-{uuid.uuid4().hex[:6]}"


def _price_value(value: Any) -> Optional[float]:
    """Coerce a per-1M price to a finite non-negative float; anything else -> None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value.strip())
        except ValueError:
            return None
    else:
        return None
    if not math.isfinite(number) or number < 0:
        return None
    return number


def _as_tokens(value: Any, label: str) -> int:
    if value is None:
        return 0
    if isinstance(value, bool):
        raise ValueError(f"usage.{label} 必须是整数（不能是布尔值）")
    if isinstance(value, int):
        number = value
    elif isinstance(value, float) and math.isfinite(value) and value.is_integer():
        number = int(value)
    elif isinstance(value, str) and value.strip().lstrip("+-").isdigit():
        number = int(value.strip())
    else:
        raise ValueError(f"usage.{label} 必须是非负整数（收到 {value!r}）")
    if number < 0:
        raise ValueError(f"usage.{label} 不能为负数（收到 {number}）")
    return number


def normalize_usage(usage: Any) -> tuple[int, int]:
    """Return ``(prompt_tokens, completion_tokens)`` from a usage mapping."""
    if not isinstance(usage, Mapping):
        raise TypeError("usage 必须是 mapping（dict）")
    if not any(key in usage for key in _USAGE_PROMPT_KEYS + _USAGE_COMPLETION_KEYS):
        nested = usage.get("usage")
        if isinstance(nested, Mapping):
            usage = nested
    prompt = next((usage[key] for key in _USAGE_PROMPT_KEYS if usage.get(key) is not None), 0)
    completion = next((usage[key] for key in _USAGE_COMPLETION_KEYS if usage.get(key) is not None), 0)
    return _as_tokens(prompt, "prompt_tokens"), _as_tokens(completion, "completion_tokens")


# --------------------------------------------------------------------------- price table
def _normalize_price_row(row: Mapping[str, Any]) -> dict[str, Any]:
    in_key = next((key for key in _INPUT_KEYS if key in row), None)
    out_key = next((key for key in _OUTPUT_KEYS if key in row), None)
    return {
        "input_usd_per_1m": _price_value(row.get(in_key)) if in_key else None,
        "output_usd_per_1m": _price_value(row.get(out_key)) if out_key else None,
        "price_known": False,  # filled by caller helper when needed
        "confidence": str(row.get("confidence") or "unspecified"),
        "source": str(row.get("source") or "config"),
        "note": str(row.get("note") or ""),
    }


def load_price_table(path: Any = None, *, strict: bool = False) -> dict[str, dict[str, Any]]:
    """Load ``configs/model_prices_r885.json`` -> {lowercased model: normalized row}.

    Missing / malformed files return ``{}`` unless ``strict=True``.  A bad row
    becomes unknown pricing (never a made-up cost).  Rows are returned with
    both original and lowercased keys removed; lookups are case-insensitive.
    """
    target = Path(path) if path is not None else DEFAULT_PRICES_PATH
    try:
        doc = json.loads(target.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        if strict:
            raise ValueError(f"price table not found: {target}") from exc
        return {}
    except (OSError, json.JSONDecodeError) as exc:
        if strict:
            raise ValueError(f"price table unreadable: {target} ({type(exc).__name__})") from exc
        return {}
    if not isinstance(doc, Mapping):
        if strict:
            raise ValueError("price table must be a JSON object")
        return {}
    unit = str(doc.get("unit") or "usd_per_1m_tokens").strip().lower()
    if unit not in ("usd_per_1m_tokens", "usd_per_1m", "per_1m_tokens", "per_1m"):
        raise ValueError(f"unsupported price table unit: {unit!r} (need usd_per_1m_tokens)")
    raw_models = doc.get("models")
    if not isinstance(raw_models, Mapping):
        if strict:
            raise ValueError("price table needs a 'models' object")
        return {}
    table: dict[str, dict[str, Any]] = {}
    for name, row in raw_models.items():
        if not isinstance(row, Mapping):
            continue
        normalized = _normalize_price_row(row)
        normalized["model"] = str(name)
        table[str(name).strip().lower()] = normalized
    return table


def _model_candidates(model: str) -> list[str]:
    base = str(model or "").strip().lower()
    if not base:
        return []
    out = [base]
    if ":" in base:
        out.append(base.rsplit(":", 1)[1])
    if "/" in base:
        out.append(base.rsplit("/", 1)[1])
        if "/" in out[0].rsplit("/", 1)[0]:
            tail = base.split("/", 1)[1]
            out.append(tail)
    seen: list[str] = []
    for item in out:
        if item and item not in seen:
            seen.append(item)
    return seen


def _match_table_key(model: str, table: Mapping[str, Any]) -> Optional[str]:
    if not table:
        return None
    candidates = _model_candidates(model)
    for cand in candidates:
        if cand in table:
            return cand
    # provider-prefix tolerant: "a/b/model" ~ table key "b/model"; or "model" ~ "b/model"
    matches: set[str] = set()
    for cand in candidates:
        for key in table:
            if cand == key or cand.endswith("/" + key) or key.endswith("/" + cand):
                matches.add(key)
    if len(matches) == 1:
        return next(iter(matches))
    return None


def _row_has_price(row: Mapping[str, Any]) -> bool:
    return any(key in row for key in _ALL_PRICE_KEYS)


def _select_hint(model: str, hints: Any) -> Optional[dict[str, Any]]:
    """Pick the hint row for ``model``: flat price dict, (in, out) tuple, or {model: row}."""
    if hints is None:
        return None
    if isinstance(hints, (list, tuple)) and len(hints) == 2 and not isinstance(hints, (str, bytes)):
        return {"input_usd_per_1m": hints[0], "output_usd_per_1m": hints[1]}
    if not isinstance(hints, Mapping):
        return None
    if _row_has_price(hints):
        return dict(hints)
    nested = hints.get("models")
    if isinstance(nested, Mapping) and not _row_has_price(hints):
        hints = nested
    lowered = {str(key).strip().lower(): value for key, value in hints.items()}
    for cand in _model_candidates(model) or [str(model or "").strip().lower()]:
        if cand in lowered:
            value = lowered[cand]
            return _select_hint(cand, value)
    return None


def _overlay_hint(base: Optional[dict[str, Any]], model: str, hints: Any) -> Optional[dict[str, Any]]:
    hint = _select_hint(model, hints)
    if hint is None:
        return base
    current = dict(base) if base else {
        "input_usd_per_1m": None, "output_usd_per_1m": None,
        "confidence": "unspecified", "source": "unknown", "note": "",
    }
    in_present = any(key in hint for key in _INPUT_KEYS)
    out_present = any(key in hint for key in _OUTPUT_KEYS)
    if not (in_present or out_present):
        return base
    if in_present:
        key = next(key for key in _INPUT_KEYS if key in hint)
        current["input_usd_per_1m"] = _price_value(hint.get(key))
    if out_present:
        key = next(key for key in _OUTPUT_KEYS if key in hint)
        current["output_usd_per_1m"] = _price_value(hint.get(key))
    current["confidence"] = str(hint.get("confidence") or "user")
    current["source"] = "price_hints"
    current["note"] = str(hint.get("note") or "price_hints override")
    return current


def _resolve_price(
    model: str,
    table: Mapping[str, Any],
    *hint_sources: Any,
) -> dict[str, Any]:
    key = _match_table_key(model, table)
    if key is not None:
        resolved: Optional[dict[str, Any]] = dict(table[key])
        resolved["table_key"] = key
    else:
        resolved = None
    for hints in hint_sources:
        resolved = _overlay_hint(resolved, model, hints)
    if resolved is None:
        return {
            "input_usd_per_1m": None, "output_usd_per_1m": None,
            "source": "unknown", "confidence": "unknown",
            "note": "no price for this model; tokens only (est. cost unknown)",
        }
    return resolved


def _compute_cost(prompt_tokens: int, completion_tokens: int, price: Mapping[str, Any]) -> Optional[float]:
    in_price = _price_value(price.get("input_usd_per_1m"))
    out_price = _price_value(price.get("output_usd_per_1m"))
    in_cost: Optional[float] = 0.0 if prompt_tokens == 0 else (
        None if in_price is None else prompt_tokens * in_price / 1_000_000.0)
    out_cost: Optional[float] = 0.0 if completion_tokens == 0 else (
        None if out_price is None else completion_tokens * out_price / 1_000_000.0)
    if in_cost is None or out_cost is None:
        return None
    return round(in_cost + out_cost, 10)


def estimate_cost(
    usage: Any,
    model: str,
    price_hints: Any = None,
    *,
    prices: Any = None,
    prices_path: Any = None,
) -> dict[str, Any]:
    """Pure cost estimate (no ledger write): tokens + ``est_cost_usd`` or ``None``."""
    prompt, completion = normalize_usage(usage)
    table = prices if isinstance(prices, Mapping) and _looks_like_table(prices) else load_price_table(prices_path)
    price = _resolve_price(str(model or ""), table, price_hints)
    cost = _compute_cost(prompt, completion, price)
    return {
        "model": str(model or ""),
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "total_tokens": prompt + completion,
        "est_cost_usd": cost,
        "cost_label": COST_LABEL,
        "currency": CURRENCY,
        "price_known": cost is not None,
        "price": {
            "input_usd_per_1m": _price_value(price.get("input_usd_per_1m")),
            "output_usd_per_1m": _price_value(price.get("output_usd_per_1m")),
            "source": price.get("source", "unknown"),
            "confidence": price.get("confidence", "unknown"),
            "note": price.get("note", ""),
        },
    }


def _looks_like_table(value: Mapping[str, Any]) -> bool:
    """True for a loaded price table ({model: row}); false for a flat price row."""
    if _row_has_price(value):
        return False
    for row in value.values():
        if isinstance(row, Mapping):
            return True
    return False


# --------------------------------------------------------------------------- ledger
def read_ledger(path: Any = None) -> list[dict[str, Any]]:
    """Read valid JSONL records; malformed/partial lines are skipped."""
    target = Path(path) if path is not None else DEFAULT_LEDGER_PATH
    records: list[dict[str, Any]] = []
    try:
        with target.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(item, dict):
                    records.append(item)
    except OSError:
        return []
    return records


def _empty_bucket() -> dict[str, Any]:
    return {
        "calls": 0, "prompt_tokens": 0, "completion_tokens": 0,
        "total_tokens": 0, "est_cost_usd": 0.0, "unknown_cost_calls": 0,
    }


def _add_to_bucket(bucket: dict[str, Any], record: Mapping[str, Any]) -> None:
    prompt = int(record.get("prompt_tokens") or 0)
    completion = int(record.get("completion_tokens") or 0)
    bucket["calls"] += 1
    bucket["prompt_tokens"] += prompt
    bucket["completion_tokens"] += completion
    bucket["total_tokens"] += prompt + completion
    cost = record.get("est_cost_usd")
    if isinstance(cost, (int, float)) and not isinstance(cost, bool) and math.isfinite(float(cost)):
        bucket["est_cost_usd"] = round(bucket["est_cost_usd"] + float(cost), 10)
    else:
        bucket["unknown_cost_calls"] += 1


def _finish_summary(bucket: dict[str, Any], by_model: dict[str, dict[str, Any]], *, scope: str,
                    execution_id: Optional[str] = None) -> dict[str, Any]:
    unknown = int(bucket["unknown_cost_calls"])
    out = dict(bucket)
    out.update({
        "scope": scope,
        "execution_id": execution_id,
        "cost_label": COST_LABEL,
        "currency": CURRENCY,
        "cost_complete": unknown == 0,
        "est_cost_usd": round(float(bucket["est_cost_usd"]), 8),
        "by_model": by_model,
    })
    return out


# --------------------------------------------------------------------------- tracker
class CostTracker:
    """In-memory per-execution tally + append-only JSONL ledger."""

    def __init__(
        self,
        ledger_path: Any = None,
        prices_path: Any = None,
        execution_id: Optional[str] = None,
        *,
        price_hints: Any = None,
        clock: Optional[Callable[[], float]] = None,
        persist: bool = True,
    ) -> None:
        self.ledger_path = Path(ledger_path) if ledger_path is not None else DEFAULT_LEDGER_PATH
        self.prices_path = Path(prices_path) if prices_path is not None else DEFAULT_PRICES_PATH
        self._clock = clock or time.time
        self._price_hints = copy.deepcopy(price_hints) if price_hints is not None else None
        self._persist = bool(persist)
        self._lock = threading.RLock()
        self._price_table: Optional[dict[str, dict[str, Any]]] = None
        self._price_table_error: Optional[str] = None
        self._execution_id = str(execution_id) if execution_id else _new_execution_id(self._clock())
        self._bucket: dict[str, Any] = _empty_bucket()
        self._by_model: dict[str, dict[str, Any]] = {}
        self._last_ledger_error: Optional[str] = None

    # --- execution lifecycle ------------------------------------------------
    @property
    def execution_id(self) -> str:
        return self._execution_id

    @staticmethod
    def new_execution_id() -> str:
        return _new_execution_id(time.time())

    def start_execution(self, execution_id: Optional[str] = None) -> str:
        """Reset the per-execution counters (ledger rows are kept)."""
        with self._lock:
            self._execution_id = str(execution_id) if execution_id else _new_execution_id(self._clock())
            self._bucket = _empty_bucket()
            self._by_model = {}
            return self._execution_id

    # --- prices -------------------------------------------------------------
    def _load_prices_safely(self) -> dict[str, dict[str, Any]]:
        """A bad price table must never crash the pipeline or mis-scale costs.

        Unsupported units / unreadable files make every price *unknown* (tokens
        are still counted) instead of raising mid-run; direct callers of
        :func:`load_price_table` still get the explicit error.
        """
        try:
            self._price_table_error = None
            return load_price_table(self.prices_path)
        except (ValueError, OSError) as exc:
            self._price_table_error = f"{type(exc).__name__}: {exc}"
            return {}

    def reload_prices(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            self._price_table = self._load_prices_safely()
            return self._price_table

    def _table(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            if self._price_table is None:
                self._price_table = self._load_prices_safely()
            return self._price_table

    def price_for(self, model: str, price_hints: Any = None) -> dict[str, Any]:
        """Resolve the effective price row for a model (table + hints)."""
        return copy.deepcopy(_resolve_price(str(model or ""), self._table(), self._price_hints, price_hints))

    # --- recording ----------------------------------------------------------
    def _append(self, record: Mapping[str, Any]) -> tuple[bool, Optional[str]]:
        if not self._persist:
            return False, None
        try:
            self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
            line = json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
            with self.ledger_path.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(line)
                handle.flush()
            return True, None
        except OSError as exc:  # disk full / permission: never crash the pipeline for a ledger
            return False, f"{type(exc).__name__}: {exc}"

    def record(self, usage: Any, model: str, price_hints: Any = None) -> dict[str, Any]:
        """Record one model call; append a ledger line; return the record.

        ``est_cost_usd`` is ``None`` when the model's price is unknown for the
        token types actually used.  Zero-usage calls cost 0.0.
        """
        prompt, completion = normalize_usage(usage)
        model_name = str(model or "").strip() or "unknown"
        ts = float(self._clock())
        with self._lock:
            price = _resolve_price(model_name, self._table(), self._price_hints, price_hints)
            cost = _compute_cost(prompt, completion, price)
            record: dict[str, Any] = {
                "schema": SCHEMA,
                "at": _now_iso(ts),
                "ts": round(ts, 3),
                "execution_id": self._execution_id,
                "model": model_name,
                "prompt_tokens": prompt,
                "completion_tokens": completion,
                "total_tokens": prompt + completion,
                "est_cost_usd": cost,
                "cost_label": COST_LABEL,
                "currency": CURRENCY,
                "price_known": cost is not None,
                "price": {
                    "input_usd_per_1m": _price_value(price.get("input_usd_per_1m")),
                    "output_usd_per_1m": _price_value(price.get("output_usd_per_1m")),
                    "source": price.get("source", "unknown"),
                    "confidence": price.get("confidence", "unknown"),
                    "note": price.get("note", ""),
                },
            }
            written, error = self._append(record)
            record["ledger_written"] = written
            if error is not None:
                record["ledger_error"] = error
                self._last_ledger_error = error
            else:
                self._last_ledger_error = None
            _add_to_bucket(self._bucket, record)
            bucket = self._by_model.get(model_name)
            if bucket is None:
                bucket = _empty_bucket()
                self._by_model[model_name] = bucket
            _add_to_bucket(bucket, record)
            return copy.deepcopy(record)

    # --- summaries ----------------------------------------------------------
    def summary(self, scope: str = "execution") -> dict[str, Any]:
        """Summary for the current execution (default) or the whole ledger (``all``)."""
        if scope in ("execution", "current", "run"):
            with self._lock:
                by_model = {name: dict(values) for name, values in self._by_model.items()}
                return _finish_summary(copy.deepcopy(self._bucket), by_model, scope="execution",
                                       execution_id=self._execution_id)
        if scope in ("all", "ledger", "total"):
            bucket = _empty_bucket()
            by_model: dict[str, dict[str, Any]] = {}
            for item in read_ledger(self.ledger_path):
                _add_to_bucket(bucket, item)
                name = str(item.get("model") or "unknown")
                model_bucket = by_model.get(name)
                if model_bucket is None:
                    model_bucket = _empty_bucket()
                    by_model[name] = model_bucket
                _add_to_bucket(model_bucket, item)
            result = _finish_summary(bucket, by_model, scope="all", execution_id=None)
            result["ledger_path"] = str(self.ledger_path)
            return result
        raise ValueError("scope must be 'execution' or 'all'")

    def check_budget(self, prefs: Any = None) -> dict[str, Any]:
        """Is this execution's estimated spend at/over the per-execution budget?

        ``prefs`` is the preferences mapping (``max_cost_usd_per_execution``) or
        a bare budget number.  ``exceeded`` becomes True once est. spend has
        *reached* the budget (the next call would go over), and immediately for a
        zero budget.  Unknown-cost calls never count as $0: they set
        ``budget_status="unknown"`` / ``at_risk=True`` and ``cost_complete=False``.
        """
        if isinstance(prefs, Mapping):
            raw = prefs.get("max_cost_usd_per_execution", DEFAULT_BUDGET_USD)
            if raw is None:
                raw = DEFAULT_BUDGET_USD
        elif prefs is None:
            raw = DEFAULT_BUDGET_USD
        else:
            raw = prefs
        if isinstance(raw, bool):
            raise ValueError("max_cost_usd_per_execution 必须是数字")
        try:
            budget = float(raw)
        except (TypeError, ValueError) as exc:
            raise ValueError("max_cost_usd_per_execution 必须是数字") from exc
        if not math.isfinite(budget) or budget < 0:
            raise ValueError("max_cost_usd_per_execution 必须是有限非负数字")

        summary = self.summary("execution")
        spent = float(summary["est_cost_usd"])
        unknown = int(summary["unknown_cost_calls"])
        complete = unknown == 0
        exceeded = spent >= budget - 1e-12
        remaining = round(max(0.0, budget - spent), 8)
        budget_text = f"{budget:.2f}" if budget >= 0.01 else f"{budget:.6f}"
        if exceeded:
            status = "exceeded"
            message = f"est. 花费 ${spent:.6f} 已达单次上限 ${budget_text}，应停止继续调用"
        elif not complete:
            status = "unknown"
            message = (f"est. 已花 ${spent:.6f} / ${budget_text}；另有 {unknown} 次调用单价未知，"
                       f"无法确认是否超限（只统计 token）")
        else:
            status = "ok"
            message = f"est. 已花 ${spent:.6f} / ${budget_text}，剩余 ${remaining:.6f}"
        # r896 CT-01：给预算门一个可执行的判定，别让调用方自己拼 exceeded/unknown 三态。
        # 未知单价不允许继续（fail-closed）：看不到价格就不能声称“还在预算内”。
        can_proceed = bool((not exceeded) and complete)
        blocked_reason = "exceeded" if exceeded else ("unknown_price" if not complete else "")
        if not exceeded and not complete:
            message += "；未知单价的调用不允许继续（请先配置价格）"
        return {
            "exceeded": bool(exceeded),
            "at_risk": bool((not exceeded) and not complete),
            "can_proceed": can_proceed,
            "blocked_reason": blocked_reason,
            "budget_status": status,
            "spent_usd": round(spent, 8),
            "budget_usd": round(budget, 8),
            "remaining_usd": remaining,
            "utilization": (round(spent / budget, 6) if budget > 0 else None),
            "calls": summary["calls"],
            "unknown_cost_calls": unknown,
            "cost_complete": complete,
            "cost_label": COST_LABEL,
            "currency": CURRENCY,
            "message": message,
        }


__all__ = [
    "SCHEMA",
    "COST_LABEL",
    "CURRENCY",
    "DEFAULT_LEDGER_PATH",
    "DEFAULT_PRICES_PATH",
    "DEFAULT_BUDGET_USD",
    "BudgetExhausted",
    "load_price_table",
    "read_ledger",
    "normalize_usage",
    "estimate_cost",
    "CostTracker",
]
