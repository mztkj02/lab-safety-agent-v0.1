"""r896 P2 收尾（audit-model 16 条）回归：MD-02..13、MR-02..05。

- MD-03 ledger 坏行、MD-04 describe JSON、MD-05 残缺后端、MD-06 冷却、MD-07 last_health、
  MD-09 并发 client、MD-10 require_key settings、MD-11 HMAC/锚点、MD-12 ledger 默认路径/正文摘要；
- MD-13 / MD-01 已在 tests/test_dispatcher_r896_local_only_fix.py 覆盖，这里补一条 _is_local_url 断言；
- MD-08 为 designed fail-fast（文档已澄清），这里只守卫既有 no-retry 语义；
- MR-02 预估 token 预留 + 锁、MR-03 failure cap 计数器、MR-04 冷却半开、MR-05 回执必须有准入。

不联网：OpenAI/Anthropic 客户端用 fake；ledger 用 tmp_path。
"""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import model_dispatcher_r880 as md  # noqa: E402
import model_roles as mr  # noqa: E402

FAKE_KEY = "p2-fake-key-not-real"


# ---------------------------------------------------------------------------
# MD-02：bytes 图片 MIME 后缀嗅探
# ---------------------------------------------------------------------------

def test_md02_bytes_image_suffix_and_data_uri_use_real_mime(tmp_path, monkeypatch):
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 32
    webp = b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"0" * 24
    for raw, suffix, mime in ((png, ".png", "image/png"), (webp, ".webp", "image/webp")):
        with md.as_image_path(raw) as path:
            assert path.suffix == suffix
            assert __import__("mimetypes").guess_type(path.name)[0] == mime

    class FakeOA:
        image_format = "data_uri"
        max_tokens = 0
        reasoning_effort = None

        def _post(self, messages, response_format=False):
            self.messages = messages
            return {"choices": [{"message": {"content": "ok"}}]}

        def _content(self, data):
            return data["choices"][0]["message"]["content"]

    fake = FakeOA()
    backend = md.OpenAICompatBackend("x", "m", base_url="https://example.invalid/v1", api_key=FAKE_KEY)
    backend.make_client = lambda: fake
    result = backend.call_vision(png, "看图")
    assert result["ok"] is True
    assert "data:image/png;base64," in json.dumps(fake.messages, ensure_ascii=False)

    class FakeAnthropic(FakeOA):
        def _post(self, messages, **kwargs):
            self.messages = messages
            return {"content": [{"type": "text", "text": "ok"}]}

    afake = FakeAnthropic()
    abackend = md.AnthropicBackend("a", "m", api_key=FAKE_KEY)
    abackend.make_client = lambda: afake
    aresult = abackend.call_vision(png, "看图")
    assert aresult["ok"] is True
    assert afake.messages[0]["content"][1]["source"]["media_type"] == "image/png"


# ---------------------------------------------------------------------------
# MD-03：ledger 坏行不抛；append 不在坏尾后悄起重链
# ---------------------------------------------------------------------------

def test_md03_ledger_bad_rows_are_reported_not_raised(tmp_path):
    ledger = tmp_path / "bad.jsonl"
    ledger.write_text('[]\n"x"\n123\n{not-json\n', encoding="utf-8")
    records = md.read_ledger(ledger)
    assert len(records) == 4
    assert all(r.get("_broken") and r.get("_reason") for r in records)
    verdict = md.verify_ledger(ledger)
    assert verdict["ok"] is False and verdict["broken_at"] == 0

    before = ledger.read_bytes()
    with pytest.raises(ValueError):
        md.append_ledger({"ok": True}, ledger)
    assert ledger.read_bytes() == before  # 拒绝追加，不改坏文件

    invalid_utf8 = tmp_path / "bad_utf8.jsonl"
    invalid_utf8.write_bytes(b'{"a":1}\n\xff\xfe\n')
    recs = md.read_ledger(invalid_utf8)
    assert recs[0]["a"] == 1
    assert recs[1]["_broken"] is True and recs[1]["_reason"] == "invalid_utf8"
    assert md.verify_ledger(invalid_utf8)["ok"] is False


# ---------------------------------------------------------------------------
# MD-04：describe JSON 安全
# ---------------------------------------------------------------------------

def test_md04_describe_is_json_serializable_and_keeps_details():
    backend = md.OpenAICompatBackend("x", "m", base_url="https://example.invalid/v1", api_key=FAKE_KEY)
    described = md.Dispatcher([backend], policy="api_only").describe()
    raw = json.dumps(described, ensure_ascii=False)
    assert "OpenAICompatBackend" not in raw
    assert described["candidates"] == ["x"]
    assert described["candidate_details"][0]["name"] == "x"


# ---------------------------------------------------------------------------
# MD-05：残缺后端返回不抛
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ret", [{"ok": False, "error": "boom"}, None, "not-a-dict"])
def test_md05_partial_or_bad_backend_return_never_raises(ret):
    class BadBackend(md.VisionBackend):
        def call_vision(self, *args, **kwargs):
            return ret

    dispatcher = md.Dispatcher([BadBackend("bad", "m")], policy="api_only")
    result = dispatcher.dispatch_vision("vision", b"img", "看图")
    assert result["ok"] is False and result["fallback"] == "human_review"
    assert len(result["attempts"]) == 1
    assert result["attempts"][0]["ok"] is False
    assert result["attempts"][0]["error_kind"]


# ---------------------------------------------------------------------------
# MD-06：失败后回写 health + cooldown，冷却后可再探
# ---------------------------------------------------------------------------

def test_md06_failed_backend_gets_down_and_short_circuits_until_cooldown(tmp_path, monkeypatch):
    backend = md._ScriptedBackend("flaky", script=[{"ok": False, "error_kind": "rate_limit"}], model="m")
    backend.health = "ok"
    dispatcher = md.Dispatcher([backend], policy="api_only", failure_cooldown_s=60)

    first = dispatcher.dispatch_vision("vision", b"img", "看图")
    assert first["ok"] is False and len(first["attempts"]) == 1
    assert backend.health == "down"
    assert dispatcher.candidates()["selected"] == []
    second = dispatcher.dispatch_vision("vision", b"img", "看图")
    assert second["attempts"] == [] and second["fallback"] == "human_review"
    assert backend.calls == 1  # 冷却期间没有再撞

    real_now = time.monotonic()
    monkeypatch.setattr(md.time, "monotonic", lambda: real_now + 61)
    assert [b.name for b in dispatcher.candidates()["selected"]] == ["flaky"]
    assert backend.health == "ok"  # 恢复失败前 health

    # 成功回写 ok
    ok_backend = md._ScriptedBackend("good", script=[{"ok": True, "text": "ok"}], model="m")
    ok_backend.health = "unknown"
    assert md.Dispatcher([ok_backend], policy="api_only").dispatch_vision("vision", b"img", "x")["ok"]
    assert ok_backend.health == "ok"


# ---------------------------------------------------------------------------
# MD-07：registry last_health 进入候选构造
# ---------------------------------------------------------------------------

def test_md07_registry_last_health_is_used_for_exclusion_and_ranking(monkeypatch):
    def entry(mid, status=None):
        row = {"id": mid, "kind": "api", "baseURL": f"https://{mid}.example.invalid/v1",
               "apiKeyEnv": "P2_MODEL_KEY", "model": "m", "capabilities": ["vision"], "enabled": True}
        if status is not None:
            row["last_health"] = {"status": status}
        return row

    registry = {"schema_version": 1, "models": [
        entry("dead", "down"), entry("okone", "ok"), entry("unknownone"),
    ]}
    backends, _notes = md.build_backends_from_registry(registry, env={"P2_MODEL_KEY": FAKE_KEY})
    health = {b.name: b.health for b in backends}
    assert health == {"dead": "down", "okone": "ok", "unknownone": "unknown"}
    plan = md.Dispatcher(backends, policy="api_only").candidates()
    assert [b.name for b in plan["selected"]] == ["okone", "unknownone"]
    assert plan["excluded"][0]["backend"] == "dead"


# ---------------------------------------------------------------------------
# MD-09：并发线程的 client 缓存隔离，不同 max_tokens 不串
# ---------------------------------------------------------------------------

def _oa_fake_client(seen, barrier, *args, **kwargs):
    class _Client:
        def __init__(self):
            self.image_format = "data_uri"
            self.max_tokens = 0
            self.reasoning_effort = None

        def _post(self, messages, response_format=False):
            barrier.wait(timeout=5)
            seen.append(self.max_tokens)
            return {"choices": [{"message": {"content": "ok"}}]}

        def _content(self, data):
            return data["choices"][0]["message"]["content"]

    return _Client()


def test_md09_concurrent_threads_do_not_share_mutable_client_max_tokens(tmp_path, monkeypatch):
    seen: list[int] = []
    barrier = threading.Barrier(2)
    monkeypatch.setattr(md, "OpenAICompatibleVisionLLM", lambda *a, **k: _oa_fake_client(seen, barrier, *a, **k))
    backend = md.OpenAICompatBackend("x", "m", base_url="https://example.invalid/v1", api_key=FAKE_KEY)
    img = tmp_path / "frame.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 16)
    results: list[tuple[int, bool]] = []
    errors: list[BaseException] = []

    def worker(mt):
        try:
            results.append((mt, backend.call_vision(img, "看图", max_tokens=mt)["ok"]))
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(11,)), threading.Thread(target=worker, args=(22,))]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert errors == []
    assert [ok for _, ok in results] == [True, True]
    assert sorted(seen) == [11, 22]  # 旧实现两个线程读同一 client 会变成 [22,22] 或 [11,11]


# ---------------------------------------------------------------------------
# MD-10：include_llm_settings + require_key 跳无 key 远程 settings；local 不跳
# ---------------------------------------------------------------------------

def test_md10_include_llm_settings_respects_require_key(monkeypatch):
    monkeypatch.delenv("SAFETY_LLM_API_KEY", raising=False)
    registry = {"schema_version": 1, "models": []}
    no_key = md.build_backends_from_registry(
        registry, env={}, require_key=True, include_llm_settings=True,
        llm_settings={"provider": "openai", "base_url": "https://api.example.invalid/v1",
                      "model": "m", "api_key": ""},
    )
    backends, notes = no_key
    assert backends == []
    assert any(s["id"] == "settings_llm" and "key" in s["reason"].lower() for s in notes["skipped"])

    backends2, _ = md.build_backends_from_registry(
        registry, env={}, require_key=True, include_llm_settings=True,
        llm_settings={"provider": "openai", "base_url": "https://api.example.invalid/v1",
                      "model": "m", "api_key": FAKE_KEY},
    )
    assert [b.name for b in backends2] == ["settings_llm"] and backends2[0].key_configured()

    local, _ = md.build_backends_from_registry(
        registry, env={}, require_key=True, include_llm_settings=True,
        llm_settings={"provider": "openai", "base_url": "http://127.0.0.1:11434/v1",
                      "model": "m", "api_key": ""},
    )
    assert [b.name for b in local] == ["settings_llm"] and local[0].kind == "local"


# ---------------------------------------------------------------------------
# MD-11：HMAC + 外部锚点
# ---------------------------------------------------------------------------

def test_md11_hmac_chain_and_external_anchor(tmp_path, monkeypatch):
    monkeypatch.delenv(md.LEDGER_HMAC_ENV, raising=False)
    plain = tmp_path / "plain.jsonl"
    for i in range(2):
        md.append_ledger({"i": i}, plain)
    recs = md.read_ledger(plain)
    assert recs[0]["hash_alg"] == "sha256"
    anchor = md.ledger_anchor(plain)
    assert anchor == {"entries": 2, "hash": recs[-1]["hash"]}

    # 删尾：无锚点仍 ok；有外部锚点（条数/尾 hash）能发现
    plain.write_text("\n".join(plain.read_text(encoding="utf-8").splitlines()[:1]) + "\n", encoding="utf-8")
    assert md.verify_ledger(plain)["ok"] is True
    assert md.verify_ledger(plain, expected_entries=2)["ok"] is False
    assert md.verify_ledger(plain, expected_hash=anchor["hash"])["ok"] is False

    # HMAC：改正文后用 plain sha256 重算整链也不通过
    monkeypatch.setenv(md.LEDGER_HMAC_ENV, "p2-hmac-test-secret")
    signed = tmp_path / "signed.jsonl"
    md.append_ledger({"i": 0}, signed)
    assert md.verify_ledger(signed)["ok"] is True
    rec = md.read_ledger(signed)[0]
    assert rec["hash_alg"] == "hmac-sha256"
    rec["i"] = 999
    body = {k: v for k, v in rec.items() if k != "hash"}
    rec["hash"] = md._sha256(rec["prev_hash"] + "|" + md._canonical(body))
    signed.write_text(json.dumps(rec, ensure_ascii=False) + "\n", encoding="utf-8")
    assert md.verify_ledger(signed)["ok"] is False


# ---------------------------------------------------------------------------
# MD-12：默认 ledger 移 tmp、不落正文前 200 字、路径不绝对、异常 error 擦 key
# ---------------------------------------------------------------------------

def test_md12_ledger_default_tmp_no_text_preview_display_path_and_error_scrub(tmp_path, monkeypatch):
    assert md.LEDGER_PATH == (md.ROOT / "tmp" / "dispatcher_ledger_r880.jsonl")
    ledger = tmp_path / "out.jsonl"
    backend = md._ScriptedBackend("a", script=[{"ok": True, "text": "敏感正文-不要落盘"}], model="m")
    dispatcher = md.Dispatcher([backend], policy="api_only", ledger_path=ledger)
    result = dispatcher.dispatch_vision("vision", b"img", "p")
    assert result["ok"] is True
    rec = md.read_ledger(ledger)[0]
    assert "text_preview" not in rec
    assert "敏感正文" not in json.dumps(rec, ensure_ascii=False)
    assert rec["text_sha256"]
    described = dispatcher.describe()
    assert described["ledger"] == "out.jsonl"  # 仓外路径只回文件名，不回绝对路径
    assert result["routing_log"]["ledger"]["path"] == "out.jsonl"

    secret_backend = md._ScriptedBackend("b", script=[{"ok": True, "text": "ok"}], model="m", api_key="SECRET-P2-abc")
    bad_dispatcher = md.Dispatcher([secret_backend], policy="api_only", ledger_path=tmp_path / "x.jsonl")
    monkeypatch.setattr(md, "append_ledger", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom SECRET-P2-abc")))
    bad = bad_dispatcher.dispatch_vision("vision", b"img", "p")
    assert "SECRET-P2-abc" not in json.dumps(bad, ensure_ascii=False)


def test_md13_already_fixed_spoofed_127_host_is_not_local():
    assert md._is_local_url("https://127.evil.example/v1") is False
    assert md._is_local_url("http://127.0.0.1:11434/v1") is True


# ---------------------------------------------------------------------------
# MD-08：有意不重试（文档已澄清），守卫“单候选只调一次→human_review”
# ---------------------------------------------------------------------------

def test_md08_single_candidate_fail_fast_is_documented_behavior():
    backend = md._ScriptedBackend("only", script=[{"ok": False, "error_kind": "timeout"},
                                                  {"ok": True, "text": "late"}], model="m")
    dispatcher = md.Dispatcher([backend], policy="api_only", max_attempts=2)
    result = dispatcher.dispatch_vision("vision", b"img", "p")
    assert result["ok"] is False and len(result["attempts"]) == 1 and backend.calls == 1
    assert result["fallback"] == "human_review"
    # 单候选 + 失败已把 health 标 down，下一次直接不调用（冷却内）
    assert dispatcher.candidates()["selected"] == []


# ---------------------------------------------------------------------------
# MR-02..05：CallBudget 并发/记账/熔断/回执
# ---------------------------------------------------------------------------

def test_mr02_estimates_reserve_tokens_and_overcommit_is_rejected():
    b = mr.CallBudget(sample_max_calls=5, max_total_calls=5, max_total_tokens=100,
                      timeout_s=10.0, per_call_max_tokens=60)
    d1 = b.begin_call("s", estimated_tokens=60)
    assert d1.allowed is True
    assert b.stats()["reservations"]["tokens"] == 60
    d2 = b.begin_call("s", estimated_tokens=60)
    assert d2.allowed is False and d2.reason == "token_budget_exhausted"
    assert b.stats()["usage"]["calls_allowed"] == 1

    o1 = b.record_success("s", tokens=40, elapsed_s=1.0)
    assert o1.ok is True
    assert b.stats()["reservations"]["tokens"] == 0
    d3 = b.begin_call("s", estimated_tokens=60)  # 40 + 0 + 60 == 100
    assert d3.allowed is True
    assert b.record_success("s", tokens=60).tokens_used == 100


def test_mr02_concurrent_begin_record_is_serialized():
    b = mr.CallBudget(sample_max_calls=20, max_total_calls=20, max_total_tokens=10_000,
                      timeout_s=10.0, per_call_max_tokens=100)
    errors: list[BaseException] = []
    barrier = threading.Barrier(10)

    def worker():
        try:
            barrier.wait(timeout=5)
            d = b.begin_call("s", estimated_tokens=10)
            assert d.allowed is True
            b.record_success("s", tokens=1, elapsed_s=0.01)
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert errors == []
    assert b.calls_allowed == 10 and b.calls_recorded == 10
    assert b.stats()["usage"]["in_flight"] == 0 and b.tokens_used == 10


def test_mr03_failure_receipt_counts_per_call_token_cap_exceeded():
    b = mr.CallBudget(sample_max_calls=2, max_total_calls=5, max_total_tokens=1000,
                      timeout_s=10.0, per_call_max_tokens=10)
    b.begin_call("s")
    outcome = b.record_failure("s", reason="http_500", tokens=20)
    assert outcome.per_call_token_cap_exceeded is True
    assert b.stats()["degradation"]["call_token_cap_exceeded_count"] == 1
    # 成功路径仍只计数一次
    b2 = mr.CallBudget(sample_max_calls=2, max_total_calls=5, max_total_tokens=1000,
                       timeout_s=10.0, per_call_max_tokens=10)
    b2.begin_call("s")
    assert b2.record_success("s", tokens=20).per_call_token_cap_exceeded is True
    assert b2.stats()["degradation"]["call_token_cap_exceeded_count"] == 1


def test_mr04_circuit_cooldown_half_open_then_reopen_or_success(monkeypatch):
    b = mr.CallBudget(sample_max_calls=6, max_total_calls=6, max_total_tokens=1000,
                      timeout_s=10.0, per_call_max_tokens=100,
                      max_consecutive_failures=1, cooldown_s=30.0)
    assert b.begin_call("s").allowed
    assert b.record_failure("s", reason="error").circuit_opened is True
    assert b.circuit_open and b.begin_call("s").allowed is False

    real_now = time.monotonic()
    monkeypatch.setattr(mr.time, "monotonic", lambda: real_now + 31)
    probe = b.begin_call("s")
    assert probe.allowed is True  # 冷却到期：半开探测
    failed_again = b.record_failure("s", reason="error", elapsed_s=0.1)
    assert failed_again.circuit_opened is True and b.circuit_open is True  # 半开失败立即重开
    assert b.begin_call("s").allowed is False

    monkeypatch.setattr(mr.time, "monotonic", lambda: real_now + 62)
    assert b.begin_call("s").allowed is True
    assert b.record_success("s", tokens=1, elapsed_s=0.1).ok is True
    assert b.circuit_open is False
    assert b.begin_call("s").allowed is True  # 成功后恢复满额


def test_mr05_receipts_require_matching_admission_and_reject_double_receipt():
    b = mr.CallBudget(sample_max_calls=2, max_total_calls=2, max_total_tokens=100, timeout_s=5.0)
    with pytest.raises(ValueError):
        b.record_success("s", tokens=10)
    assert b.calls_recorded == 0 and b.tokens_used == 0
    with pytest.raises(ValueError):
        b.record_failure("s", reason="error", tokens=10)
    with pytest.raises(ValueError):
        b.record_timeout("s")

    assert b.begin_call("s").allowed
    assert b.record_success("s", tokens=10, elapsed_s=0.1).ok is True
    with pytest.raises(ValueError):
        b.record_success("s", tokens=10)  # 同一准入不能回执两次
    assert b.calls_recorded == 1 and b.tokens_used == 10

    assert b.begin_call("s2").allowed
    with pytest.raises(ValueError):
        b.record_success("other-sample", tokens=1)  # 不匹配的 sample
    assert b.record_success("s2", tokens=5).ok is True


# ---------------------------------------------------------------------------
# LLM-07 上游 handoff：attempts[] 摘要必须带每次 try 的 usage（失败/成功都要）
# ---------------------------------------------------------------------------

def test_llm07_attempts_summary_carries_usage_for_failed_and_successful_tries():
    bad = md._ScriptedBackend(
        "bad", model="m-bad", script=[{
            "ok": False, "error_kind": "parse", "error": "bad json",
            "usage": {"prompt_tokens": 100, "completion_tokens": 20},
        }],
    )
    good = md._ScriptedBackend(
        "good", model="m-good", script=[{
            "ok": True, "data": {"result": "ok"}, "text": '{"result": "ok"}',
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        }],
    )
    dispatcher = md.Dispatcher([bad, good], policy="api_only", max_attempts=2, failure_cooldown_s=0)
    result = dispatcher.dispatch_vision("vision", b"img", "p", expect_json=True)

    assert result["ok"] is True
    assert len(result["attempts"]) == 2
    assert result["attempts"][0]["usage"] == {
        "prompt_tokens": 100, "completion_tokens": 20,
    }
    assert result["attempts"][1]["usage"] == {
        "prompt_tokens": 10, "completion_tokens": 5,
    }
    assert result["usage"] == {"prompt_tokens": 10, "completion_tokens": 5}
    assert result["routing_log"]["attempts"][0]["usage"]["prompt_tokens"] == 100
    assert result["routing_log"]["attempts"][1]["usage"]["completion_tokens"] == 5


def test_llm07_dispatcher_llm_accumulates_failed_parse_attempt_usage(tmp_path):
    import dispatcher_llm_r884 as dl

    bad = md._ScriptedBackend(
        "bad", model="m-bad", script=[{
            "ok": False, "error_kind": "parse", "error": "bad json",
            "usage": {"prompt_tokens": 100, "completion_tokens": 20},
        }],
    )
    good = md._ScriptedBackend(
        "good", model="m-good", script=[{
            "ok": True, "data": {"result": "ok"}, "text": '{"result": "ok"}',
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        }],
    )
    dispatcher = md.Dispatcher([bad, good], policy="api_only", max_attempts=2, failure_cooldown_s=0)
    llm = dl.DispatcherLLM(
        settings={"provider": "openai", "base_url": "https://cloud.invalid/v1",
                  "model": "cloud-v1", "api_key": "fake-key", "image_format": "data_uri"},
        policy="api_only", max_attempts=2, dispatcher=dispatcher,
    )
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake-image")
    assert llm.analyze_images("p", [image], task="perception") == {"result": "ok"}

    summary = llm.routing_summary()
    assert summary["usage"]["prompt_tokens"] == 110
    assert summary["usage"]["completion_tokens"] == 25
    assert summary["usage"]["total_tokens"] == 135
    assert summary["usage"]["calls_with_usage"] == 2
    assert [(u["model"], u["total_tokens"]) for u in summary["usage_log"]] == [
        ("m-bad", 120), ("m-good", 15),
    ]


def test_llm07_exception_attempt_summary_still_has_usage_dict():
    class Boom(md.VisionBackend):
        def call_vision(self, *args, **kwargs):
            raise RuntimeError("boom")

    dispatcher = md.Dispatcher([Boom("boom", "m")], policy="api_only", failure_cooldown_s=0)
    result = dispatcher.dispatch_vision("vision", b"img", "p")
    assert result["ok"] is False
    assert isinstance(result["attempts"][0].get("usage"), dict)
    assert result["attempts"][0]["usage"] == {}


# ---------------------------------------------------------------------------
# PREFS-14 上游 handoff：Dispatcher 真读 preferences.model_policy 并影响排序
# ---------------------------------------------------------------------------

def _policy_backend(name: str, cost_tier: str, kind: str = "api"):
    kwargs = {"base_url": "http://127.0.0.1:11434/v1"} if kind == "local" else {}
    b = md._ScriptedBackend(
        name, model=name, script=[{"ok": True, "text": "ok"}], kind=kind, **kwargs
    )
    b.cost_tier = cost_tier
    return b


def _policy_order():
    return [
        _policy_backend("paid", "paid_api", kind="api"),
        _policy_backend("free_api", "free_api", kind="api"),
        _policy_backend("local", "free_local", kind="local"),
    ]


def test_prefs14_model_policy_changes_candidate_order_cheap_quality_auto(monkeypatch, tmp_path):
    import preferences_r885 as pref

    prefs_path = tmp_path / "ux_preferences.json"
    monkeypatch.setattr(pref, "DEFAULT_PATH", prefs_path)

    prefs_path.write_text(json.dumps({"model_policy": "auto"}), encoding="utf-8")
    auto_plan = md.Dispatcher(_policy_order(), policy="auto").candidates()
    assert [b.name for b in auto_plan["selected"]] == ["free_api", "paid", "local"]
    live = md.Dispatcher(_policy_order(), policy="auto")  # 模拟缓存 pipeline 里长存的实例
    assert [b.name for b in live.candidates()["selected"]] == ["free_api", "paid", "local"]

    prefs_path.write_text(json.dumps({"model_policy": "cheap"}), encoding="utf-8")
    cheap_dispatcher = md.Dispatcher(_policy_order(), policy="auto")
    cheap_plan = cheap_dispatcher.candidates()
    assert [b.name for b in cheap_plan["selected"]] == ["local", "free_api", "paid"]
    assert cheap_dispatcher.model_policy == "cheap"
    assert cheap_dispatcher.describe()["model_policy"] == "cheap"
    assert [b.name for b in live.candidates()["selected"]] == ["local", "free_api", "paid"]

    prefs_path.write_text(json.dumps({"model_policy": "quality"}), encoding="utf-8")
    quality_plan = md.Dispatcher(_policy_order(), policy="auto").candidates()
    assert [b.name for b in quality_plan["selected"]] == ["paid", "free_api", "local"]
    live_quality = live.candidates()
    assert [b.name for b in live_quality["selected"]] == ["paid", "free_api", "local"]
    assert live.model_policy == "quality" and live.describe()["model_policy"] == "quality"

    # 显式参数优先于 preferences（也便于 dispatcher_llm/测试注入）
    explicit = md.Dispatcher(_policy_order(), policy="auto", model_policy="cheap")
    assert [b.name for b in explicit.candidates()["selected"]] == ["local", "free_api", "paid"]


def test_prefs14_missing_or_invalid_preferences_fail_open_to_auto(monkeypatch, tmp_path):
    import preferences_r885 as pref

    missing = tmp_path / "missing_ux_preferences.json"
    monkeypatch.setattr(pref, "DEFAULT_PATH", missing)
    assert md.load_model_policy_preference() == "auto"
    assert [b.name for b in md.Dispatcher(_policy_order(), policy="auto").candidates()["selected"]] == [
        "free_api", "paid", "local",
    ]

    invalid = tmp_path / "invalid_prefs.json"
    invalid.write_text(json.dumps({"model_policy": "turbo-unknown"}), encoding="utf-8")
    monkeypatch.setattr(pref, "DEFAULT_PATH", invalid)
    assert md.load_model_policy_preference() == "auto"
    assert [b.name for b in md.Dispatcher(_policy_order(), policy="auto").candidates()["selected"]] == [
        "free_api", "paid", "local",
    ]

    invalid.write_text("{not json", encoding="utf-8")
    assert md.load_model_policy_preference() == "auto"
    assert md.Dispatcher(_policy_order(), policy="auto").model_policy == "auto"

    # 显式非法值同样 fail-open
    assert md.normalize_model_policy("Not-A-Policy") == "auto"
    assert md.Dispatcher(_policy_order(), policy="auto", model_policy="what").model_policy == "auto"


def test_prefs14_policy_tier_still_bound_local_only_and_quality_keeps_tier(monkeypatch):
    import preferences_r885 as pref

    monkeypatch.setattr(pref, "load", lambda *a, **k: {"model_policy": "cheap"})
    dispatcher = md.Dispatcher(_policy_order(), policy="local_only")
    assert [b.name for b in dispatcher.candidates()["selected"]] == ["local"]

    monkeypatch.setattr(pref, "load", lambda *a, **k: {"model_policy": "quality"})
    local_first = md.Dispatcher(_policy_order(), policy="local_first").candidates()
    assert [b.name for b in local_first["selected"]] == ["local", "paid", "free_api"]
