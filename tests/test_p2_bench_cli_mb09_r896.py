# -*- coding: utf-8 -*-
"""MB-09 CLI handoff：scripts/model_benchmark_r878.py --pilot 必须在 stdin 二次确认。

红线：当前 CLI 把 --yes 当成 pilot + 全量的一次性确认；pilot 跑完直接继续全量。
修复后：pilot 跑完、全量任何请求之前打印校准价并通过 sys.stdin 问一次；
        只有 y/yes 才继续；n、空行、EOF 都只保留 pilot（不调全量模型）。
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import model_benchmark_r878 as cli  # noqa: E402


def _fake_call(calls):
    def call(path, prompt):
        calls.append(path)
        return {
            "text": '{"boxes": []}',
            "usage": {"prompt_tokens": 1000, "completion_tokens": 600},
            "latency_s": 0.01, "error": None,
        }
    call.model = "fake-pilot-model"
    return call


def _run(monkeypatch, answer: str):
    calls = []
    fake = _fake_call(calls)
    monkeypatch.setattr(cli, "build_llm_call", lambda **kwargs: fake)
    monkeypatch.setattr(sys, "stdin", io.StringIO(answer))
    rc = cli.main(["--model", "fake-pilot-model", "--n", "2", "--workers", "1",
                   "--pilot", "--yes"])
    return rc, calls


def test_cli_pilot_stdin_yes_runs_full(monkeypatch, capsys):
    rc, calls = _run(monkeypatch, "y\n")
    out = capsys.readouterr().out
    assert rc == 0
    assert len(calls) == 2, "n=2 + pilot=1：确认后总调用应正好 2 张（pilot 那张复用）"
    assert "继续跑全量" in out


def test_cli_pilot_stdin_no_stops_after_pilot(monkeypatch, capsys):
    rc, calls = _run(monkeypatch, "n\n")
    out = capsys.readouterr().out
    assert rc == 0
    assert len(calls) == 1, "回答 n 后不能再调全量模型"
    assert "停在 pilot" in out


def test_cli_pilot_stdin_eof_fails_closed(monkeypatch, capsys):
    rc, calls = _run(monkeypatch, "")
    out = capsys.readouterr().out
    assert rc == 0
    assert len(calls) == 1, "stdin 关闭/EOF 一律不继续全量"
    assert "停在 pilot" in out
