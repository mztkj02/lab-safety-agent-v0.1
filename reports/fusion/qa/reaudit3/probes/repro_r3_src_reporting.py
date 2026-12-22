#!/usr/bin/env python3
"""R3 src-reporting 复审探针（只读生产代码，只写系统临时目录）。

运行：
    .venv\\Scripts\\python.exe -X utf8 reports/fusion/qa/reaudit3/probes/repro_r3_src_reporting.py

每条探针独立、可单独运行：`... <section>`（不传则全部跑）。
输出为 JSON 行，供 reaudit3_src-reporting.md 引用。
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parents[5]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def _emit(tag: str, **kv) -> None:
    print(json.dumps({"probe": tag, **kv}, ensure_ascii=False, default=str))


def _tempdir() -> tempfile.TemporaryDirectory:
    return tempfile.TemporaryDirectory(prefix="r3src_rep_")


# --------------------------------------------------------------------------
# PT-01: 单个条目的 provider/model/notes 非法 → 整库读不出来
# --------------------------------------------------------------------------
def probe_prompt_templates_metadata() -> None:
    import prompt_templates as pt

    base = json.loads((ROOT / "configs" / "prompt_templates.json").read_text(encoding="utf-8"))
    _emit("PT-01 baseline", templates=len(pt.load_store(path=ROOT / "configs" / "prompt_templates.json")["templates"]))

    cases = [
        ("provider=int", "provider", 123),
        ("model=dict", "model", {"x": 1}),
        ("notes=newline", "notes", "a\nb"),
        ("notes=too_long", "notes", "x" * 501),
    ]
    for label, field, value in cases:
        data = json.loads(json.dumps(base))
        data["templates"][0][field] = value
        with _tempdir() as td:
            p = Path(td) / "prompt_templates.json"
            p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            try:
                store = pt.load_store(path=p)
                out = {"load_store": "OK", "templates": len(store["templates"])}
            except Exception as err:  # noqa: BLE001
                out = {"load_store": f"RAISED {type(err).__name__}: {err}"}
            try:
                pt.list_templates(path=p)
                out["list_templates"] = "OK"
            except Exception as err:  # noqa: BLE001
                out["list_templates"] = f"RAISED {type(err).__name__}: {err}"
            try:
                pt.resolve_analysis_template("risk_v31_default", path=p)
                out["resolve"] = "OK"
            except Exception as err:  # noqa: BLE001
                out["resolve"] = f"RAISED {type(err).__name__}: {err}"
            _emit(f"PT-01 {label}", **out)

    # 对照：bad task 之类的“内层校验”确实被跳过（证明契约本身是“坏条目跳过”）
    data = json.loads(json.dumps(base))
    data["templates"].append({"id": "bad_task_entry", "name": "x", "task": "nope", "text": "x"})
    with _tempdir() as td:
        p = Path(td) / "prompt_templates.json"
        p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        store = pt.load_store(path=p)
        _emit("PT-01 control bad-task-entry", templates=len(store["templates"]))


# --------------------------------------------------------------------------
# RT-01: 等实例锁的 waiter 持有旧 key；LLM 配置 A→B→A 后命中“用 B 配置建的”实例
# --------------------------------------------------------------------------
class _FP:
    def __init__(self, root, strategy, **kwargs):
        self.kwargs = kwargs
        cfg_path = Path(root) / "configs" / "llm_config.json"
        try:
            self.model_at_creation = json.loads(cfg_path.read_text(encoding="utf-8")).get("model")
        except Exception:  # noqa: BLE001
            self.model_at_creation = None
        self.closed = 0
        self.calls = 0
        self.block = False
        self.started = threading.Event()
        self.release = threading.Event()

    def analyze(self, image_path, scenario, output_dir, sensor_events=None, **kw):
        self.calls += 1
        if self.block:
            self.started.set()
            assert self.release.wait(15)
        return {"pipeline": self}

    def close(self):
        self.closed += 1


def _write_llm_config(root: Path, model: str) -> None:
    (root / "configs").mkdir(parents=True, exist_ok=True)
    payload = {
        "provider": "openai",
        "base_url": "https://llm-a.example.invalid/v1",
        "model": model,
        "image_format": "data_uri",
        "api_key": "sk-probe",
        "override_env": False,
    }
    (root / "configs" / "llm_config.json").write_text(json.dumps(payload), encoding="utf-8")


def probe_runtime_stale_key() -> None:
    import runtime as rt

    for k in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
              "SAFETY_LLM_IMAGE_FORMAT", "SAFETY_LLM_PROVIDER"):
        os.environ.pop(k, None)

    with _tempdir() as td:
        root = Path(td) / "proj"
        root.mkdir()
        strategy = Path(td) / "strategy.json"
        strategy.write_text('{"version":"v1"}', encoding="utf-8")
        image = Path(td) / "x.jpg"
        image.write_bytes(b"fake")
        out = Path(td) / "out"
        _write_llm_config(root, "model-a")

        created: list[_FP] = []
        lock = threading.Lock()

        def factory(*args, **kwargs):
            p = _FP(*args, **kwargs)
            with lock:
                p.block = len(created) == 0
                created.append(p)
            return p

        pool = rt.PipelinePool(
            max_size=4, idle_ttl=None, global_limit=8, project_limit=8,
            acquire_timeout=5, factory=factory,
        )

        def run():
            return pool.analyze(image, project_root=root, strategy_path=strategy,
                                scenario="chemistry_lab", output_dir=out)

        errors = []

        def bg(name, fn):
            def wrapped():
                try:
                    fn()
                except BaseException as err:  # noqa: BLE001
                    errors.append((name, type(err).__name__, str(err)))
            t = threading.Thread(target=wrapped, daemon=True)
            t.start()
            return t

        t1 = bg("t1", run)
        _deadline = time.time() + 10
        while time.time() < _deadline and not (created and created[0].started.is_set()):
            time.sleep(0.01)
        _ok = bool(created) and created[0].started.is_set()
        if not _ok:
            _emit("RT-01 debug", created=len(created), errors=errors,
                  entries=len(pool._entries))
            created and created[0].release.set()
            t1.join(5)
            pool.close()
            return
        t2 = bg("t2", run)
        # 等 t2 进入 entry 锁等待（users=2）
        deadline = time.time() + 5
        while time.time() < deadline:
            with pool._condition:
                es = list(pool._entries.values())
            if es and es[0].users >= 2:
                break
            time.sleep(0.01)
        with pool._condition:
            users_before = [e.users for e in pool._entries.values()]

        _write_llm_config(root, "model-b")      # 设置改为 B
        res_b = run()                            # t3：新 key → 新建 B
        b_pipe = res_b["pipeline"]

        created[0].release.set()                 # 放行 t1 → t2 拿到锁、发现 retired、用旧 key 重试
        t1.join(15)
        t2.join(15)
        time.sleep(0.1)

        _write_llm_config(root, "model-a")      # 设置改回 A
        res_a2 = run()                            # t4：key 与 t2 重试后留下的 entry 相同 → 直接命中
        hit_pipe = res_a2["pipeline"]

        _emit(
            "RT-01",
            users_before=users_before,
            errors=errors,
            created=[{"model_at_creation": p.model_at_creation, "closed": p.closed, "calls": p.calls} for p in created],
            current_config="model-a",
            t4_pipeline_model_at_creation=hit_pipe.model_at_creation,
            t4_is_same_as_B=(hit_pipe is b_pipe),
            t4_is_new=hit_pipe not in created[:-1],
            stats=pool.stats(),
        )
        pool.close()


# --------------------------------------------------------------------------
# MAIN-01: src/main.py evaluate 没有 evaluate.py main 的 --names 校验 → out-json 静默覆盖
# --------------------------------------------------------------------------
def _write_eval_fixture(td: Path):
    labels = td / "labels.csv"
    labels.write_text("sample_id,risk_type\ns1,ppe_missing\n", encoding="utf-8")
    dirs = []
    for name in ("a", "b"):
        d = td / name
        d.mkdir()
        (d / "s1_report.json").write_text(json.dumps({
            "sample_id": "s1",
            "findings": [{"risk_type": "ppe_missing", "status": "confirmed"}],
            "analysis_errors": [],
        }), encoding="utf-8")
        dirs.append(d)
    return labels, dirs


def probe_main_evaluate_names() -> None:
    import main as cli

    with _tempdir() as td:
        td = Path(td)
        labels, dirs = _write_eval_fixture(td)
        out_json = td / "out.json"
        args = argparse.Namespace(
            labels=str(labels), reports=[str(d) for d in dirs], names="dup,dup",
            out_json=str(out_json), out_md=None,
        )
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.cmd_evaluate(args)
        payload = json.loads(out_json.read_text(encoding="utf-8"))
        _emit("MAIN-01 duplicate-names", out_json_keys=list(payload), reports=2,
              stdout_has_both=("dup" in buf.getvalue()))

        # 对照：evaluate.py 自己的 main 会 parser.error（rc=2）
        proc = subprocess.run(
            [sys.executable, str(SRC / "evaluate.py"), "--labels", str(labels),
             "--reports", str(dirs[0]), str(dirs[1]), "--names", "dup,dup",
             "--out-json", str(td / "out2.json")],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=120,
        )
        _emit("MAIN-01 evaluate.main contrast", returncode=proc.returncode,
              stderr_tail=(proc.stderr or "")[-160:])

    # 默认 names 撞名（两个目录同名 run）也会覆盖
    with _tempdir() as td:
        td = Path(td)
        labels, _ = _write_eval_fixture(td)
        d1 = td / "x" / "run"; d2 = td / "y" / "run"
        d1.mkdir(parents=True); d2.mkdir(parents=True)
        for d in (d1, d2):
            (d / "s1_report.json").write_text(json.dumps({
                "sample_id": "s1", "findings": [], "analysis_errors": [],
            }), encoding="utf-8")
        out_json = td / "out.json"
        args = argparse.Namespace(labels=str(labels), reports=[str(d1), str(d2)], names=None,
                                  out_json=str(out_json), out_md=None)
        with contextlib.redirect_stdout(io.StringIO()):
            cli.cmd_evaluate(args)
        payload = json.loads(out_json.read_text(encoding="utf-8"))
        _emit("MAIN-01 default-dirname-collision", out_json_keys=list(payload))


# --------------------------------------------------------------------------
# RP-01: _default_session_roots 重复 pattern → 同一 session root 扫描两次
# --------------------------------------------------------------------------
def probe_report_pdf_dup_roots() -> None:
    import report_pdf_r875 as rp

    with _tempdir() as td:
        root = Path(td)
        sess = root / "reports" / "fusion" / "run1" / "run_artifacts" / "sessions"
        sd = sess / "20261222_010101_000001_s1"
        sd.mkdir(parents=True)
        (sd / "s1_report.json").write_text(json.dumps({
            "sample_id": "s1", "generated_at": "2026-12-22 01:01:01",
            "summary": {"total": 0, "effective": 0}, "findings": [],
        }), encoding="utf-8")
        roots = rp._default_session_roots(root)
        _emit("RP-01", roots=[str(p) for p in roots], count=len(roots),
              duplicate=(len(roots) != len(set(roots))))
        # list_analysis_records 仍按 id 去重，最终记录只有 1 条（影响只是重复 IO）
        recs = rp.list_analysis_records(root)
        _emit("RP-01 records", count=len(recs), ids=[r["id"] for r in recs])


# --------------------------------------------------------------------------
# RP-02: 无 summary 的 report dict：_summary_counts 把 rejected 计入 total/effective
# --------------------------------------------------------------------------
def probe_report_pdf_no_summary() -> None:
    import report_pdf_r875 as rp

    result = {
        "sample_id": "s1",
        "findings": [
            {"risk_type": "ppe_missing", "severity": "high", "status": "rejected",
             "needs_human_review": True},
            {"risk_type": "spill_or_obstruction", "severity": "low", "status": "confirmed"},
        ],
    }
    counts = rp._summary_counts(result)
    _emit("RP-02", counts=counts)
    html = rp.build_report_html(result, root=ROOT)
    _emit("RP-02 html", has_no_risk_banner=("未识别到明确风险" in html),
          mentions_rejected=("已被复核驳回" in html))


# --------------------------------------------------------------------------
# TOOL-01: VideoFrameExtractor 在 max_frames > frame_count 时重复采样同一帧
# --------------------------------------------------------------------------
def probe_video_frames_duplicate() -> None:
    import tools

    try:
        import cv2
        import numpy as np
    except Exception as err:  # noqa: BLE001
        _emit("TOOL-01", skipped=f"no cv2/numpy: {err}")
        return

    with _tempdir() as td:
        td = Path(td)
        video = td / "two_frames.mp4"
        writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 5.0, (64, 64))
        if not writer.isOpened():
            _emit("TOOL-01", skipped="VideoWriter unavailable")
            return
        writer.write(np.full((64, 64, 3), 50, dtype=np.uint8))
        writer.write(np.full((64, 64, 3), 200, dtype=np.uint8))
        writer.release()

        cap = cv2.VideoCapture(str(video))
        actual = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.release()
        out = tools.VideoFrameExtractor(max_frames=4).extract_with_times(video, td / "frames")
        import hashlib
        digests = [hashlib.md5(p.read_bytes()).hexdigest()[:8] for p, _ in out]
        _emit("TOOL-01", cap_frame_count=actual, returned=len(out),
              timestamps=[ts for _, ts in out], digests=digests,
              duplicate_frames=(len(digests) != len(set(digests))))


# --------------------------------------------------------------------------
# TOOL-02: _search_cases 对 note=None 的 case 抛 TypeError → 工具失败
# --------------------------------------------------------------------------
def probe_tool_search_cases_none_note() -> None:
    import tools
    import toolkit as tk

    with _tempdir() as td:
        td = Path(td)
        mem = tools.CaseMemory(td / "cases.json")
        mem.add_case({"original_risk_type": "ppe_missing", "correct_risk_type": "ppe_missing",
                      "note": None, "case_id": "c1"})
        logger = tools.ToolLogger(td / "calls.jsonl")
        rules = tools.SafetyRuleRetriever(ROOT / "rules" / "lab_safety_rules.json")
        reg = tk.ToolRegistry(ROOT, logger, rules, mem, td / "work")
        res = reg.execute({"tool": "search_cases", "args": {"risk_type": "ppe_missing"}}, td / "x.jpg")
        _emit("TOOL-02", ok=res.ok, summary=res.summary, observation=res.observation[:160])


def main() -> int:
    probes = {
        "pt": probe_prompt_templates_metadata,
        "rt": probe_runtime_stale_key,
        "main": probe_main_evaluate_names,
        "rproots": probe_report_pdf_dup_roots,
        "rpsum": probe_report_pdf_no_summary,
        "frames": probe_video_frames_duplicate,
        "cases": probe_tool_search_cases_none_note,
    }
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*", help="probe keys (default all)")
    args = parser.parse_args()
    for key, fn in probes.items():
        if args.names and key not in args.names:
            continue
        try:
            fn()
        except Exception as err:  # noqa: BLE001
            _emit(f"{key} FAILED", error=f"{type(err).__name__}: {err}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
