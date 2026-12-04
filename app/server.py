"""本地 Web 服务：把命令行能力包装成界面可调用的接口。

启动：
    python src/main.py serve --port 8000
然后浏览器打开 http://127.0.0.1:8000
"""

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict

from flask import Flask, jsonify, request, send_file, send_from_directory

PROJECT_ROOT_DEFAULT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT_DEFAULT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from evaluate import evaluate_run, load_costs, load_labels, load_predictions  # noqa: E402
from lab_memory import HAZARD_CLASSES, LabInventory  # noqa: E402
from llm import describe_backend  # noqa: E402
from reagent_rules import check_incompatibility, load_rules as load_compat_rules  # noqa: E402
from pipeline import IMAGE_SUFFIXES, VIDEO_SUFFIXES, SafetyAnalysisPipeline  # noqa: E402
from self_evolution import (  # noqa: E402
    analyze_cases,
    list_versions,
    promote_strategy,
    propose_strategy_version,
    record_feedback,
)

ALLOWED_SUFFIXES = IMAGE_SUFFIXES | VIDEO_SUFFIXES

#: 评测标注文件的候选名，按优先级排列。数据集重命名后保留旧名兼容。
LABEL_FILE_CANDIDATES = ("web_labels_test.csv", "labels_test.csv", "demo_labels_test.csv")


def resolve_labels_path(project_root: Path) -> Path | None:
    """在 data/ 下按优先级查找测试集标注文件，找不到返回 None。"""
    for name in LABEL_FILE_CANDIDATES:
        candidate = project_root / "data" / name
        if candidate.exists():
            return candidate
    return None


def create_app(project_root: Path | None = None) -> Flask:
    project_root = Path(project_root or PROJECT_ROOT_DEFAULT).resolve()
    app = Flask(__name__, static_folder=None)
    app.config["PROJECT_ROOT"] = str(project_root)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024  # 64 MB

    ui_dir = project_root / "ui"
    sessions_dir = project_root / "reports" / "sessions"
    uploads_dir = project_root / "reports" / "uploads"
    sessions_dir.mkdir(parents=True, exist_ok=True)
    uploads_dir.mkdir(parents=True, exist_ok=True)

    current_strategy = project_root / "configs" / "strategy_current.json"

    # ------------------------------------------------------------ 基础页面

    @app.get("/")
    def index():
        return send_from_directory(ui_dir, "index.html")

    @app.get("/<path:filename>")
    def static_files(filename: str):
        return send_from_directory(ui_dir, filename)

    # ------------------------------------------------------------ 风险推演

    @app.post("/api/twin")
    def api_twin():
        """对某次分析结果做示意性风险推演（2D 运动学沙盘）。

        只用于把识别结论讲清楚：不是物理仿真，不能作为预测正确的证据，
        边界写在 twin.json 的 schematic / physics 字段里。
        """
        data = request.get_json(silent=True) or {}
        sample_id = data.get("sample_id")
        report_path = _find_report_json(sessions_dir, sample_id) if sample_id else None
        if report_path is None:
            return jsonify({"ok": False, "error": "找不到该样本的报告"}), 404

        out_dir = project_root / "reports" / "twin" / str(sample_id)
        out_dir.mkdir(parents=True, exist_ok=True)
        try:
            import twin

            scene = twin.load_scene_from_report(report_path)
            results = twin.simulate_all(scene)
            cf = twin.counterfactual(scene)
            base = results.get("不干预") or next(iter(results.values()), None)
            if base is None:
                return jsonify({"ok": False, "error": "推演没有生成任何情景"}), 500
            frames = twin.build_frames(scene, base)
            outcome = [twin.build_frames(scene, res)[-1] for res in results.values() if res]
            if not frames or not outcome:
                return jsonify({"ok": False, "error": "推演帧为空"}), 500
            twin.render_animation(frames, out_dir / "twin.gif", fps=10, outcome_frames=outcome)
        except Exception as err:  # noqa: BLE001
            return jsonify({"ok": False, "error": f"推演失败：{err}"}), 500

        return jsonify({
            "ok": True,
            "sample_id": sample_id,
            "rows": cf.get("rows"),
            "summary": cf.get("summary"),
            "schematic": True,
            "gif": f"/twin/{sample_id}/twin.gif",
            "contact_sheet": f"/twin/{sample_id}/contact_sheet.png",
            "meta": "2D 示意性推演：非 Blender、非物理仿真、不参与风险判定",
        })

    @app.get("/twin/<sample_id>/<path:filename>")
    def twin_files(sample_id: str, filename: str):
        return send_from_directory(project_root / "reports" / "twin" / sample_id, filename)

    # ------------------------------------------------------------ 状态

    @app.get("/api/status")
    def api_status():
        backend = describe_backend()
        return jsonify({
            "backend": backend,
            "versions": list_versions(project_root),
            "cases": analyze_cases(project_root),
            "strategy": json.loads(current_strategy.read_text(encoding="utf-8")).get("version"),
        })

    # ------------------------------------------------------------ 分析

    @app.post("/api/analyze")
    def api_analyze():
        upload = request.files.get("file")
        if not upload or not upload.filename:
            return jsonify({"ok": False, "error": "请先选择一张图片或一段视频"}), 400

        suffix = Path(upload.filename).suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            return jsonify({
                "ok": False,
                "error": f"不支持的文件类型 {suffix}，请上传图片或视频",
            }), 400

        scenario = request.form.get("scenario", "chemistry_lab")
        force_mock = request.form.get("mock", "false").lower() == "true"

        ablation: Dict[str, bool] = {}
        for key, flag in (("use_rules", "no_rules"), ("use_memory", "no_memory"),
                          ("use_review_agent", "no_review"),
                          ("use_agent_tools", "no_agent_tools")):
            if request.form.get(flag, "false").lower() == "true":
                ablation[key] = False

        stamp = time.strftime("%Y%m%d_%H%M%S")
        safe_name = Path(upload.filename).name
        # 时间戳放目录名，文件名保持原样：pipeline 用文件名 stem 作 sample_id，
        # 加了前缀就会和标注 CSV 对不上（评测全漏报的根因）。
        upload_dir = uploads_dir / stamp
        upload_dir.mkdir(parents=True, exist_ok=True)
        saved = upload_dir / safe_name
        upload.save(saved)

        # 目录名带时间戳（避免同图多次上传互相覆盖），但 report 里的 sample_id
        # 必须是原始文件名 stem —— 否则和标注 CSV 对不上，/api/compare 会把
        # 每个样本都算成"没有预测"，界面上显示 100% 漏报。
        sample_id = Path(safe_name).stem
        out_dir = sessions_dir / f"{stamp}_{sample_id}"

        try:
            pipeline = SafetyAnalysisPipeline(
                project_root, current_strategy, force_mock=force_mock, ablation=ablation or None
            )
            report = pipeline.analyze(saved, scenario, out_dir)
        except Exception as err:  # noqa: BLE001
            return jsonify({"ok": False, "error": f"分析失败：{err}"}), 500

        payload = report.to_dict()
        payload["ok"] = True
        payload["report_dir"] = str(out_dir)
        return jsonify(payload)

    # ------------------------------------------------------------ 反馈与进化

    @app.post("/api/feedback")
    def api_feedback():
        data: Dict[str, Any] = request.get_json(silent=True) or {}
        sample_id = data.get("sample_id")
        if not sample_id:
            return jsonify({"ok": False, "error": "缺少 sample_id"}), 400

        report_json = _find_report_json(sessions_dir, sample_id)
        if report_json is None:
            return jsonify({"ok": False, "error": f"找不到样本 {sample_id} 的报告"}), 404

        original = data.get("original_risk_type")
        if not original:
            return jsonify({"ok": False, "error": "请选择要纠正的风险类型"}), 400

        note = (data.get("note") or "").strip()
        if not note:
            return jsonify({"ok": False, "error": "请填写纠错说明，它将作为自进化的依据"}), 400

        try:
            memory_path = record_feedback(
                project_root,
                report_json,
                original,
                data.get("correct_risk_type"),
                data.get("correct_severity"),
                note,
                reviewer=data.get("reviewer", ""),
            )
            version_path = propose_strategy_version(project_root, current_strategy, note)
        except Exception as err:  # noqa: BLE001
            return jsonify({"ok": False, "error": f"生成策略草案失败：{err}"}), 500

        # 纠错同时进数据集：策略版本只对当前提示词有效，换 Agent 就失效；
        # 数据集是模型无关的，新模型拿到 experience_prompt.md 即可继承这次纠错。
        # 失败不能让整个纠错请求失败——案例已经落盘了，数据集可以之后补同步。
        dataset_info: Dict[str, Any] = {}
        dataset_error = ""
        try:
            import experience_dataset as _ds  # noqa: PLC0415

            dataset_info = _ds.record_correction(project_root)
        except Exception as err:  # noqa: BLE001
            dataset_error = str(err)

        strategy = json.loads(version_path.read_text(encoding="utf-8"))
        latest = (strategy.get("change_log") or [{}])[-1]
        return jsonify({
            "ok": True,
            "memory_path": str(memory_path),
            "draft": str(version_path),
            "version": strategy.get("version"),
            "changes": latest.get("changes", []),
            "evidence": latest.get("evidence", {}),
            "cases": analyze_cases(project_root),
            "dataset": dataset_info,
            "dataset_error": dataset_error,
        })

    @app.post("/api/promote")
    def api_promote():
        data = request.get_json(silent=True) or {}
        version = data.get("version")
        if not version:
            return jsonify({"ok": False, "error": "缺少 version"}), 400
        # 课程要求「经组员确认后更新系统」：确认人要写进 change_log。
        # 没填确认人 = 没确认，直接拒绝，避免界面之外的调用悄悄晋升。
        reviewer = (data.get("reviewer") or "").strip()
        if not reviewer:
            return jsonify({
                "ok": False,
                "error": "晋升必须填写确认人姓名（reviewer / approved_by）",
            }), 400
        try:
            target = promote_strategy(
                project_root, version, approved_by=reviewer,
                force=bool(data.get("force")),
            )
        except FileNotFoundError as err:
            return jsonify({"ok": False, "error": str(err)}), 404
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        return jsonify({"ok": True, "current": str(target), "version": version})

    # ------------------------------------------------------------ 试剂登记表
    def _inventory():
        return LabInventory(project_root / "memory" / "lab_inventory.json")

    def _inventory_payload() -> Dict[str, Any]:
        inv = _inventory()
        items = inv.items()
        warnings = check_incompatibility(items, load_compat_rules())
        return {
            "ok": True,
            "items": items,
            "count": len(items),
            "warnings": warnings,
            "hazard_classes": list(HAZARD_CLASSES),
        }

    @app.get("/api/inventory")
    def api_inventory():
        """人工登记的试剂/物品 + 当前所有相容性提醒。"""
        return jsonify(_inventory_payload())

    @app.post("/api/inventory")
    def api_inventory_add():
        data = request.get_json(silent=True) or {}
        name = str(data.get("name") or "").strip()
        if not name:
            return jsonify({"ok": False, "error": "试剂名称不能为空"}), 400
        aliases = data.get("aliases") or []
        if isinstance(aliases, str):
            aliases = [a for a in aliases.replace("，", ",").split(",") if a.strip()]
        try:
            item = _inventory().upsert(
                name,
                aliases=aliases,
                hazard_class=str(data.get("hazard_class") or "inert"),
                state=str(data.get("state") or "liquid"),
                container=str(data.get("container") or ""),
                storage=str(data.get("storage") or ""),
                hazard=str(data.get("hazard") or ""),
                annotated_by=str(data.get("by") or ""),
                notes=str(data.get("notes") or ""),
            )
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        payload = _inventory_payload()
        payload["item"] = item
        return jsonify(payload)

    @app.delete("/api/inventory/<path:name>")
    def api_inventory_remove(name: str):
        if not _inventory().remove(name):
            return jsonify({"ok": False, "error": f"登记表里没有「{name}」"}), 404
        return jsonify(_inventory_payload())

    @app.get("/api/versions")
    def api_versions():
        current = json.loads(current_strategy.read_text(encoding="utf-8")).get("version")
        return jsonify({"ok": True, "current": current, "versions": list_versions(project_root)})

    # ------------------------------------------------------------ 报告与评测

    @app.get("/api/report/<sample_id>")
    def api_report(sample_id: str):
        fmt = request.args.get("format", "json")
        path = _find_report_json(sessions_dir, sample_id)
        if path is None:
            return jsonify({"ok": False, "error": "找不到报告"}), 404
        if fmt == "md":
            md = path.with_suffix(".md")
            if not md.exists():
                return jsonify({"ok": False, "error": "Markdown 报告不存在"}), 404
            return send_file(md, mimetype="text/markdown; charset=utf-8", as_attachment=True,
                             download_name=f"{sample_id}_report.md")
        return jsonify(json.loads(path.read_text(encoding="utf-8")))

    @app.get("/api/latest")
    def api_latest():
        """返回最近一次分析结果，便于刷新页面后继续看（也方便演示时恢复现场）。"""
        newest, newest_mtime = None, -1.0
        for path in sessions_dir.rglob("*_report.json"):
            try:
                mtime = path.stat().st_mtime
            except OSError:
                continue
            if mtime > newest_mtime:
                newest, newest_mtime = path, mtime
        if newest is None:
            return jsonify({"ok": False, "error": "还没有任何分析结果"}), 404
        data = json.loads(newest.read_text(encoding="utf-8"))
        data["ok"] = True
        return jsonify(data)

    @app.get("/api/compare")
    def api_compare():
        """把 reports/sessions 下所有结果汇总成一次评测，用于消融对比。"""
        labels_path = resolve_labels_path(project_root)
        if labels_path is None:
            return jsonify({
                "ok": False,
                "error": "找不到测试集标注文件，已尝试 data/"
                         + "、data/".join(LABEL_FILE_CANDIDATES),
            }), 400
        labels = load_labels(labels_path)
        predictions = load_predictions(sessions_dir)
        return jsonify({"ok": True, "metrics": evaluate_run(labels, predictions, load_costs(sessions_dir))})

    # ------------------------------------------------------------ 错误兜底

    @app.errorhandler(404)
    def not_found(_):
        return jsonify({"ok": False, "error": "接口不存在"}), 404

    @app.errorhandler(413)
    def too_large(_):
        return jsonify({"ok": False, "error": "文件过大，请上传 64 MB 以内的文件"}), 413

    return app


def _find_report_json(sessions_dir: Path, sample_id: str):
    """按 sample_id 找报告。

    sample_id 直接来自请求，早前被拼进 `glob(f"*{sample_id}*/*_report.json")`：
    传一个 `*` 就能命中任意报告。这里只保留安全字符。
    """
    sample_id = "".join(ch for ch in str(sample_id) if ch.isalnum() or ch in "-_.")
    if not sample_id:
        return None
    candidates = [
        sessions_dir / sample_id / f"{sample_id}_report.json",
        sessions_dir / f"{sample_id}_report.json",
    ]
    for path in candidates:
        if path.exists():
            return path
    matches = sorted(sessions_dir.glob(f"*{sample_id}*/*_report.json"))
    return matches[0] if matches else None
