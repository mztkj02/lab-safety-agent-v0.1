"""r875 一页纸 PDF 报告 + 分析记录索引的测试。

覆盖：
- `build_report_html` 的关键字段、风险级别排序、驳回隐藏、建议/边界/签字栏；
- UX 文案包（configs/ux_copy_r875.json）驱动与兜底、coverage_gap 提示语；
- 原图与 bbox 叠加（含像素/归一化坐标换算、HTML 转义）；
- `list_analysis_records` / `load_analysis_record` 的时间倒序与按 id 读取；
- Edge 不可用时 PDF 相关测试自动 skip，可用时真打一份 PDF 并校验 `%PDF`、页数、页码。
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))
if str(PROJECT_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import report_pdf_r875 as rpt  # noqa: E402

SESSION_REPORT = (
    PROJECT_ROOT / "reports" / "sessions" / "20261129_153326_台面丙酮_高锰酸钾"
    / "台面丙酮_高锰酸钾_report.json"
)
EDGE = rpt.find_edge()


# ---------------------------------------------------------------------------
# 夹具
# ---------------------------------------------------------------------------


def _sample_result(**overrides):
    """一份最小可用的 report dict（结构对齐 /api/latest）。"""
    result = {
        "sample_id": "unit_sample",
        "input_path": "",
        "scenario": "chemistry_lab",
        "mode": "mock",
        "analysis_mode": "multi_agent",
        "strategy_version": "v0.9-rules-fast",
        "generated_at": "2026-12-21 14:05:37",
        "duration_ms": 1234,
        "frame_count": 1,
        "model_calls": 3,
        "summary": {
            "total": 2, "effective": 2, "high_risk": 1, "needs_human_review": 1,
            "conflict_count": 0, "by_status": {"confirmed": 1, "uncertain": 1},
        },
        "findings": [
            {
                "risk_type": "reagent_management",
                "severity": "medium",
                "status": "uncertain",
                "evidence": "试剂瓶标签缺失，无法确认内容物",
                "location": "台面中间",
                "confidence": 0.52,
                "recommendation": "",
            },
            {
                "risk_type": "flammable_near_heat",
                "severity": "high",
                "status": "confirmed",
                "evidence": "酒精灯旁 10 cm 有敞口乙醇瓶",
                "location": "左侧台面",
                "confidence": 0.81,
            },
        ],
        "conflicts": [],
        "disclaimer": "本结果用于教学与辅助分析，必须人工复核。",
    }
    result.update(overrides)
    return result


def _write_json(path: Path, payload) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def _make_project_root(tmp_path: Path) -> Path:
    (tmp_path / "reports" / "sessions").mkdir(parents=True, exist_ok=True)
    (tmp_path / "configs").mkdir(parents=True, exist_ok=True)
    return tmp_path


# ---------------------------------------------------------------------------
# HTML 渲染
# ---------------------------------------------------------------------------


def test_build_html_contains_core_sections():
    html = rpt.build_report_html(_sample_result(), root=PROJECT_ROOT)
    for needle in (
        "LabScope", "实验室安全分析报告", "报告编号", "R875-20261221140537",
        "unit_sample", "风险概览", "发现清单", "整改建议", "边界声明", "签字确认",
        "检查人", "复核人", "NO-GO", "不替代", "化学实验室",
    ):
        assert needle in html, needle
    # 页脚 + 页脚固定（打印时每页重复）
    assert 'class="foot"' in html and "position: fixed" in html


def test_findings_sorted_by_severity_and_cn_names(tmp_path):
    # 用没有 ux_copy 的临时根目录，断言内置中文名与排序
    html = rpt.build_report_html(_sample_result(), root=_make_project_root(tmp_path))
    high_pos = html.index("热源附近有易燃物")
    medium_pos = html.index("试剂管理异常")
    assert high_pos < medium_pos, "高风险应排在前面"
    assert "高" in html and "中" in html
    assert "酒精灯旁 10 cm 有敞口乙醇瓶" in html


def test_rejected_findings_are_hidden_but_counted():
    result = _sample_result()
    result["findings"].append({
        "risk_type": "ppe_missing", "severity": "medium", "status": "rejected",
        "evidence": "疑似未戴护目镜（复核驳回）", "confidence": 0.3,
    })
    html = rpt.build_report_html(result, root=PROJECT_ROOT)
    assert "疑似未戴护目镜" not in html
    assert "另有 1 条模型候选已被复核驳回" in html


def test_no_findings_states_not_equal_safe():
    html = rpt.build_report_html(
        _sample_result(findings=[], summary={"total": 0, "effective": 0}), root=PROJECT_ROOT
    )
    assert "未识别到明确风险" in html
    assert "不等于" in html


def test_advice_prefers_ux_copy_config(tmp_path):
    root = _make_project_root(tmp_path)
    _write_json(root / "configs" / "ux_copy_r875.json", {
        "schema": "ux_copy_r875",
        "risk_types": {
            "flammable_near_heat": {
                "name": "易燃物贴着热源",
                "advice": "把 30 cm 内的溶剂全部收进柜子。",
                "fixes": ["先移走溶剂", "换加热套"],
            },
            "reagent_management": {"name": "标签不清楚", "advice": "四项写全后重贴标签。"},
        },
        "severity_labels": {"high": "高", "uncertain": "看不准"},
    })
    html = rpt.build_report_html(_sample_result(), root=root)
    assert "易燃物贴着热源" in html
    assert "把 30 cm 内的溶剂全部收进柜子。" in html
    assert "四项写全后重贴标签。" in html
    # uncertain 的通俗写法「看不准」不进正式报告，仍用「待复核」
    assert "看不准" not in html
    assert "待复核" in html


def test_advice_fallback_without_config(tmp_path):
    root = _make_project_root(tmp_path)  # 没有 configs/ux_copy_r875.json
    html = rpt.build_report_html(_sample_result(), root=root)
    assert rpt.DEFAULT_ADVICE["flammable_near_heat"][:12] in html
    assert "试剂管理异常" in html


def test_coverage_gap_notice_is_kept(tmp_path):
    root = _make_project_root(tmp_path)
    _write_json(root / "configs" / "ux_copy_r875.json", {
        "risk_types": {
            "food_or_drink": {
                "name": "实验区吃饭喝水",
                "advice": "把食品饮料移出实验区。",
                "coverage": "coverage_gap",
                "review_level": "必须人工确认（系统不自动判定，只提示）",
            }
        }
    })
    result = _sample_result(findings=[{
        "risk_type": "food_or_drink", "severity": "low", "status": "uncertain",
        "evidence": "台面右上角有一次性水杯", "location": "台面右上角", "confidence": 0.4,
    }])
    html = rpt.build_report_html(result, root=root)
    assert "实验区吃饭喝水" in html
    assert "必须人工确认（系统不自动判定，只提示）" in html
    assert "不必复核" not in html


def test_evidence_is_html_escaped():
    result = _sample_result(findings=[{
        "risk_type": "reagent_management", "severity": "low", "status": "uncertain",
        "evidence": '<script>alert("x")</script>', "confidence": 0.2,
    }])
    html = rpt.build_report_html(result, root=PROJECT_ROOT)
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html


def test_image_and_bbox_overlay(tmp_path):
    from PIL import Image

    root = _make_project_root(tmp_path)
    image = root / "reports" / "uploads" / "demo.jpg"
    image.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (500, 667), (200, 210, 220)).save(image)

    result = _sample_result(
        sample_id="bbox_sample",
        input_path=str(image),
        findings=[{
            "risk_type": "container_bulging", "severity": "high", "status": "confirmed",
            "evidence": "容器鼓胀", "bbox": [250.0, 333.5, 350.0, 433.5], "confidence": 0.9,
        }],
    )
    html = rpt.build_report_html(result, root=root)
    assert 'class="shot"' in html
    assert 'class="box"' in html
    # 像素坐标换算成百分比：left=250/500=50%，top=333.5/667=50%
    assert "left:50.00%" in html and "top:50.00%" in html and "width:20.00%" in html
    assert "<em style=\"background:" in html and ">1</em>" in html
    assert "标注 1 处模型给出的疑似风险区域" in html


def test_normalized_bbox_without_image_size():
    boxes = rpt.collect_boxes(
        {"findings": [{"risk_type": "ppe_missing", "severity": "medium",
                       "bbox_norm_xyxy": [0.1, 0.2, 0.3, 0.5]}]}
    )
    assert len(boxes) == 1
    assert boxes[0]["left"] == pytest.approx(10.0)
    assert boxes[0]["top"] == pytest.approx(20.0)
    assert boxes[0]["width"] == pytest.approx(20.0)
    assert boxes[0]["height"] == pytest.approx(30.0)


def test_real_session_report_renders():
    if not SESSION_REPORT.is_file():
        pytest.skip("样例 session 报告不存在")
    data = json.loads(SESSION_REPORT.read_text(encoding="utf-8"))
    html = rpt.build_report_html(data, root=PROJECT_ROOT, report_path=SESSION_REPORT)
    assert "台面丙酮" in html
    assert "边界声明" in html
    assert "检查人" in html
    assert "R875-" in html


# ---------------------------------------------------------------------------
# 记录索引
# ---------------------------------------------------------------------------


def _build_session_record(root: Path, dirname: str, sample_id: str, *, generated_at: str,
                          findings, mtime: float) -> Path:
    path = root / "reports" / "sessions" / dirname / f"{sample_id}_report.json"
    _write_json(path, {
        "sample_id": sample_id,
        "generated_at": generated_at,
        "mode": "mock",
        "scenario": "chemistry_lab",
        "summary": {"total": len(findings), "effective": len(findings)},
        "findings": findings,
    })
    if path.with_suffix(".md").exists():
        pass
    path.with_suffix(".md").write_text("# demo\n", encoding="utf-8")
    os.utime(path, (mtime, mtime))
    return path


def test_list_analysis_records_sorted_desc(tmp_path):
    root = _make_project_root(tmp_path)
    _build_session_record(
        root, "20261201_100000_old_sample", "old_sample",
        generated_at="2026-12-01 10:00:00",
        findings=[{"risk_type": "ppe_missing", "severity": "medium", "status": "confirmed"}],
        mtime=1000.0,
    )
    _build_session_record(
        root, "20261221_140426_812753_new_sample", "new_sample",
        generated_at="2026-12-21 14:04:26",
        findings=[{"risk_type": "flammable_near_heat", "severity": "high", "status": "confirmed"}],
        mtime=2000.0,
    )
    records = rpt.list_analysis_records(root)
    assert [item["sample_id"] for item in records] == ["new_sample", "old_sample"]
    newest = records[0]
    assert newest["id"] == "20261221_140426_812753_new_sample"
    assert newest["time"] == "2026-12-21 14:04:26"
    assert "高" in newest["summary"] or newest["high_risk"] == 1
    assert newest["has_md"] is True
    assert newest["path"].startswith("reports/")

    limited = rpt.list_analysis_records(root, limit=1)
    assert len(limited) == 1 and limited[0]["id"] == newest["id"]


def test_list_analysis_records_skips_broken_json(tmp_path):
    root = _make_project_root(tmp_path)
    _build_session_record(
        root, "20261202_100000_ok_sample", "ok_sample",
        generated_at="2026-12-02 10:00:00", findings=[], mtime=1000.0,
    )
    broken = root / "reports" / "sessions" / "20261203_100000_bad_sample" / "bad_sample_report.json"
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_text("{ not json", encoding="utf-8")
    records = rpt.list_analysis_records(root)
    assert [item["sample_id"] for item in records] == ["ok_sample"]


def test_load_analysis_record_by_id_and_sample_id(tmp_path):
    root = _make_project_root(tmp_path)
    _build_session_record(
        root, "20261221_140426_812753_flammable_01", "flammable_01",
        generated_at="2026-12-21 14:05:37",
        findings=[{"risk_type": "reagent_management", "severity": "medium", "status": "uncertain"}],
        mtime=2000.0,
    )
    by_id = rpt.load_analysis_record("20261221_140426_812753_flammable_01", root)
    assert by_id["record"]["sample_id"] == "flammable_01"
    assert by_id["report"]["sample_id"] == "flammable_01"

    by_sample = rpt.load_analysis_record("flammable_01", root)
    assert by_sample["record"]["id"] == "20261221_140426_812753_flammable_01"

    with pytest.raises(KeyError):
        rpt.load_analysis_record("no_such_record", root)


def test_load_analysis_record_by_path_requires_explicit_opt_in(tmp_path):
    root = _make_project_root(tmp_path)
    path = _build_session_record(
        root, "20261205_090000_some_sample", "some_sample",
        generated_at="2026-12-05 09:00:00", findings=[], mtime=1500.0,
    )
    with pytest.raises(KeyError):
        rpt.load_analysis_record(str(path), root)
    loaded = rpt.load_analysis_record(str(path), root, allow_path=True)
    assert loaded["report"]["sample_id"] == "some_sample"


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------


def test_inspect_pdf_rejects_non_pdf(tmp_path):
    fake = tmp_path / "fake.pdf"
    fake.write_text("not a pdf", encoding="utf-8")
    info = rpt.inspect_pdf(fake)
    assert info["exists"] is True
    assert info["header_ok"] is False
    missing = rpt.inspect_pdf(tmp_path / "nope.pdf")
    assert missing["exists"] is False


def test_generate_pdf_missing_html(tmp_path):
    result = rpt.generate_pdf(tmp_path / "nope.html", tmp_path / "out.pdf")
    assert result["ok"] is False and "HTML 不存在" in result["error"]


@pytest.mark.skipif(EDGE is None, reason="本机没有 Microsoft Edge，跳过真实 PDF 生成")
def test_generate_pdf_end_to_end(tmp_path):
    html_path = rpt.write_report_html(_sample_result(), tmp_path / "report.html", root=PROJECT_ROOT)
    pdf_path = tmp_path / "report.pdf"
    result = rpt.generate_pdf(html_path, pdf_path)
    assert result["ok"] is True, result.get("error")
    assert result["bytes"] > 1000
    assert result["header_ok"] is True
    assert result["pages"] and result["pages"] >= 1
    assert pdf_path.read_bytes()[:4] == b"%PDF"

    try:
        import pymupdf
    except Exception:
        return
    with pymupdf.open(str(pdf_path)) as doc:
        text = doc[0].get_text()
    assert "第 1 页" in text and "LabScope" in text


@pytest.mark.skipif(EDGE is None, reason="本机没有 Microsoft Edge，跳过真实 PDF 生成")
def test_render_report_pdf_writes_file(tmp_path):
    pdf_path = tmp_path / "demo.pdf"
    result = rpt.render_report_pdf(_sample_result(), pdf_path, root=PROJECT_ROOT)
    assert result["ok"] is True
    assert rpt.inspect_pdf(pdf_path)["header_ok"] is True


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def test_cli_list(tmp_path, capsys):
    import make_report_pdf_r875 as cli

    root = _make_project_root(tmp_path)
    _build_session_record(
        root, "20261221_140426_812753_cli_sample", "cli_sample",
        generated_at="2026-12-21 14:05:37", findings=[], mtime=2000.0,
    )
    original = cli.PROJECT_ROOT
    try:
        cli.PROJECT_ROOT = root
        code = cli.main(["--list", "--json"])
    finally:
        cli.PROJECT_ROOT = original
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload[0]["sample_id"] == "cli_sample"


def test_cli_html_only(tmp_path):
    import make_report_pdf_r875 as cli

    report = _write_json(tmp_path / "x" / "unit_sample_report.json", _sample_result())
    out_html = tmp_path / "out" / "report.html"
    code = cli.main(["--report", str(report), "--no-pdf", "--html-out", str(out_html)])
    assert code == 0
    assert out_html.is_file()
    assert "LabScope" in out_html.read_text(encoding="utf-8")


def test_cli_missing_record_returns_2(capsys):
    import make_report_pdf_r875 as cli

    code = cli.main(["--id", "definitely_missing_record"])
    assert code == 2
    assert "找不到分析记录" in capsys.readouterr().out
