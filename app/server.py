"""本地 Web 服务：把命令行能力包装成界面可调用的接口。

启动：
    python src/main.py serve --port 8000
然后浏览器打开 http://127.0.0.1:8000
"""

import json
import math
import os
import re
import sys
import ipaddress
from datetime import datetime
from urllib.parse import urlparse
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict

from flask import Flask, jsonify, request, send_file, send_from_directory

PROJECT_ROOT_DEFAULT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT_DEFAULT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from continuous_learning import CorrectionStore  # noqa: E402
from evaluate import evaluate_run, load_costs, load_labels, load_predictions  # noqa: E402
from events import EventStore, STATUSES, report_id_for_path  # noqa: E402
from human_review_loop import HumanReviewLoop  # noqa: E402
from lab_memory import HAZARD_CLASSES, LabInventory  # noqa: E402
from llm import (  # noqa: E402
    describe_backend,
    load_llm_settings,
    public_llm_settings,
    validate_llm_settings,
)
from reagent_rules import check_incompatibility, load_rules as load_compat_rules  # noqa: E402
from pipeline import IMAGE_SUFFIXES, VIDEO_SUFFIXES, SafetyAnalysisPipeline  # noqa: E402
from ppe_exemption_policy import apply_ppe_exemption_to_findings  # noqa: E402
from models import EFFECTIVE_STATUSES  # noqa: E402
from risk_coverage_policy import apply_coverage_to_findings  # noqa: E402
from runtime import PoolCapacityError, PoolClosedError, PipelinePool, PoolTimeoutError  # noqa: E402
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


def safe_sample_id(value: Any) -> str:
    """只允许单个文件名校，阻断路径穿越和绝对路径。"""
    text = str(value or "").strip()
    if not re.fullmatch(r"[\w.-]+", text, flags=re.UNICODE) or text in {".", ".."}:
        raise ValueError("非法样本 ID")
    return text


def validate_llm_base_url(value: str) -> str:
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"} or not host:
        raise ValueError("接口地址必须是完整的 http(s) URL")
    if os.getenv("SAFETY_ALLOW_PRIVATE_LLM") == "1":
        return value
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local"):
        raise ValueError("默认禁止 localhost/链路本地接口；如确需本地模型请设置 SAFETY_ALLOW_PRIVATE_LLM=1")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None and (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved):
        raise ValueError("默认禁止私网/链路本地接口；如确需本地模型请设置 SAFETY_ALLOW_PRIVATE_LLM=1")
    return value


def resolve_labels_path(project_root: Path) -> Path | None:
    """在 data/ 下按优先级查找测试集标注文件，找不到返回 None。"""
    for name in LABEL_FILE_CANDIDATES:
        candidate = project_root / "data" / name
        if candidate.exists():
            return candidate
    return None


def _resolve_report_image_source(report: Dict[str, Any], project_root: Path) -> Path | None:
    """报告原图只能来自上传目录，解析后的路径也不能越界。"""
    try:
        source = Path(str(report.get("input_path") or "")).expanduser()
        if not source.is_absolute():
            source = project_root / source
        source = source.resolve()
        uploads_root = (project_root / "reports" / "uploads").resolve()
        if (
            not source.is_relative_to(uploads_root)
            or source.suffix.lower() not in IMAGE_SUFFIXES
            or not source.is_file()
        ):
            return None
    except (OSError, RuntimeError, ValueError):
        return None
    return source


def _resolve_report_frame_source(report_path: Path, frame: Any) -> Path | None:
    """视频帧必须是报告会话 frames 目录解析后的直接子文件。"""
    frame = safe_sample_id(frame)
    try:
        report_dir = report_path.parent.resolve()
        frames_dir = (report_dir / "frames").resolve()
        source = (frames_dir / frame).resolve()
        if (
            frames_dir.parent != report_dir
            or source.parent != frames_dir
            or source.suffix.lower() not in IMAGE_SUFFIXES
            or not source.is_file()
        ):
            return None
    except (OSError, RuntimeError, ValueError):
        return None
    return source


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
    event_store = EventStore(project_root / "reports" / "events.sqlite3")
    event_store.sync_reports(sessions_dir)
    review_loop = HumanReviewLoop(event_store)
    app.config["EVENT_DB"] = str(event_store.path)
    app.config["PIPELINE_POOL"] = PipelinePool(
        max_size=int(os.getenv("SAFETY_PIPELINE_MAX_SIZE", "4")),
        global_limit=int(os.getenv("SAFETY_PIPELINE_GLOBAL_LIMIT", "2")),
        project_limit=int(os.getenv("SAFETY_PIPELINE_PROJECT_LIMIT", "1")),
        acquire_timeout=float(os.getenv("SAFETY_PIPELINE_ACQUIRE_TIMEOUT", "5")),
        factory=lambda *args, **kwargs: SafetyAnalysisPipeline(*args, **kwargs),
    )

    current_strategy = project_root / "configs" / "strategy_current.json"
    llm_config_path = project_root / "configs" / "llm_config.json"

    allowed_hosts = {
        h.strip().lower()
        for h in os.getenv("SAFETY_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
        if h.strip()
    }

    @app.before_request
    def guard_local_host():
        host = (request.host or "").split(":")[0].lower()
        origin = request.headers.get("Origin")
        origin_host = urlparse(origin).hostname if origin else ""
        if host not in allowed_hosts or (origin_host and origin_host.lower() not in allowed_hosts):
            return jsonify({"ok": False, "error": "Host/Origin 不在允许列表"}), 403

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
        try:
            sample_id = safe_sample_id(data.get("sample_id"))
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        report_path = _find_report_json(sessions_dir, sample_id, data.get("report_id"))
        if report_path is None:
            return jsonify({"ok": False, "error": "找不到该样本的报告"}), 404

        report_key = safe_sample_id(data.get("report_id") or sample_id)
        out_dir = project_root / "reports" / "twin" / report_key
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
            "gif": f"/twin/{report_key}/twin.gif",
            "contact_sheet": f"/twin/{report_key}/contact_sheet.png",
            "meta": "2D 示意性推演：非 Blender、非物理仿真、不参与风险判定",
        })

    @app.get("/twin/<sample_id>/<path:filename>")
    def twin_files(sample_id: str, filename: str):
        try:
            sample_id = safe_sample_id(sample_id)
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        return send_from_directory(project_root / "reports" / "twin" / sample_id, filename)

    # ------------------------------------------------------------ 状态

    @app.get("/api/status")
    def api_status():
        backend = describe_backend(project_root)
        return jsonify({
            "backend": backend,
            "versions": list_versions(project_root),
            "cases": analyze_cases(project_root),
            "strategy": json.loads(current_strategy.read_text(encoding="utf-8")).get("version"),
        })

    # ------------------------------------------------------------ 模型设置

    MASKED_LLM_API_KEY = "********"

    def _llm_settings():
        return load_llm_settings(project_root)

    def _saved_llm_settings() -> Dict[str, str]:
        """只读 configs/llm_config.json（不叠加环境变量），用于确认旧 Key 的归属。"""
        if not llm_config_path.exists():
            return {}
        try:
            raw = json.loads(llm_config_path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return {}
            return validate_llm_settings(raw)
        except (OSError, ValueError, TypeError):
            return {}

    def _placeholder_api_key(data: Dict[str, Any]) -> bool:
        """留空与回显掩码都表示“未重新输入 Key”，不是可提交的新凭据。"""
        return str(data.get("api_key") or "").strip() in ("", MASKED_LLM_API_KEY)

    def _same_base_url(left: str, right: str) -> bool:
        return str(left or "").rstrip("/") == str(right or "").rstrip("/")

    @app.get("/api/settings")
    def api_settings_get():
        settings = _llm_settings()
        return jsonify({"ok": True, "settings": public_llm_settings(settings)})

    @app.post("/api/settings")
    def api_settings_save():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "设置必须是 JSON 对象"}), 400
        try:
            current = _llm_settings()
            saved = _saved_llm_settings()
            saved_key = saved.get("api_key", "")
            placeholder = _placeholder_api_key(data)
            # 掩码/留空只保留 config 里同一 base_url 下的旧 Key：绝不以 env Key 兜底，
            # 也不允许把旧 Key 迁移到新的 base_url。显式新 Key 才允许更换端点。
            settings = validate_llm_settings(data, saved_key if placeholder else "")
            validate_llm_base_url(settings["base_url"])
            if placeholder:
                same_as_current = _same_base_url(settings["base_url"], current["base_url"])
                same_as_saved = bool(saved) and _same_base_url(settings["base_url"], saved["base_url"])
                if not same_as_current:
                    raise ValueError("更换接口地址时必须重新输入 API Key")
                if saved_key and not same_as_saved:
                    # env 生效的 base_url 与旧 Key 保存时的 base_url 不同：
                    # 若沿用旧 Key 落盘，就会把旧 Key 绑定到它从未被授权的端点。
                    raise ValueError("更换接口地址时必须重新输入 API Key")
                if not same_as_saved:
                    # 没有旧 Key 可保留（如仅 env 配置后的首次保存），绝不把 env Key 写入 config。
                    settings["api_key"] = ""
            if settings.get("override_env") and os.getenv("SAFETY_LLM_API_KEY") and placeholder:
                raise ValueError("启用页面覆盖环境变量时必须重新输入 API Key，避免把环境变量中的 Key 复制到配置文件")
            llm_config_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = llm_config_path.with_suffix(llm_config_path.suffix + ".tmp")
            tmp_path.write_text(
                json.dumps(settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            if hasattr(os, "chmod"):
                os.chmod(tmp_path, 0o600)
            tmp_path.replace(llm_config_path)
        except (ValueError, OSError) as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        # 环境变量仍优先；界面明确提示当前实际生效的来源。
        return jsonify({"ok": True, "settings": public_llm_settings(_llm_settings())})

    @app.post("/api/settings/test")
    def api_settings_test():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "设置必须是 JSON 对象"}), 400
        settings: Dict[str, Any] = {}
        try:
            current = _llm_settings()
            saved = _saved_llm_settings()
            placeholder = _placeholder_api_key(data)
            if placeholder:
                # 先只校验提交的 base/model 等；留空/掩码不是新 Key，不参与端点变更。
                probe = validate_llm_settings({**data, "api_key": ""})
                validate_llm_base_url(probe["base_url"])
                if not _same_base_url(probe["base_url"], current["base_url"]):
                    if not (current.get("api_key") or saved.get("api_key")):
                        raise ValueError("请先填写 API Key")
                    raise ValueError("更换接口地址时必须重新输入 API Key")
                env_key_active = bool(os.getenv("SAFETY_LLM_API_KEY")) and not bool(current.get("override_env"))
                if (not env_key_active and saved.get("api_key")
                        and current.get("api_key") == saved.get("api_key")
                        and not _same_base_url(current["base_url"], saved["base_url"])):
                    # 只有 env base_url 覆盖、没有 env Key 时，生效配置会把旧保存 Key 带到
                    # 另一个端点；连接测试同样不能借留空/掩码把它发过去。
                    raise ValueError("更换接口地址时必须重新输入 API Key")
                # 同当前生效 base_url：留空/掩码沿用当前生效 Key（无 env/已勾选覆盖时即已保存 Key）。
                settings = validate_llm_settings(data, current["api_key"])
            else:
                settings = validate_llm_settings(data, "")
            validate_llm_base_url(settings["base_url"])
            if not settings["api_key"]:
                raise ValueError("请先填写 API Key")
            payload = json.dumps({
                "model": settings["model"],
                "messages": [{"role": "user", "content": "Reply OK"}],
                "max_tokens": 1,
                "temperature": 0,
            }).encode("utf-8")
            req = urllib.request.Request(
                settings["base_url"].rstrip("/") + "/chat/completions", data=payload,
                headers={"Authorization": f"Bearer {settings['api_key']}",
                         "Content-Type": "application/json"}, method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                result = json.loads(resp.read().decode("utf-8"))
            if not result.get("choices"):
                raise ValueError("接口已连通，但返回结构中没有 choices")
        except urllib.error.HTTPError as err:
            return jsonify({"ok": False, "error": f"连接失败（HTTP {err.code}），请检查地址、模型和 Key"}), 400
        except (ValueError, OSError, urllib.error.URLError) as err:
            message = str(err)
            if settings.get("api_key"):
                message = message.replace(settings["api_key"], "********")
            return jsonify({"ok": False, "error": f"连接失败：{message}"}), 400
        return jsonify({"ok": True, "message": f"连接成功：{settings['model']}"})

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
        # r773: GUI toggle "此时为高危实验". False/absent => PPE missing waived (not counted);
        # only explicit user toggle true => require full PPE and keep ppe_missing findings.
        high_risk_experiment = request.form.get("high_risk_experiment", "false").strip().lower() in ("true", "1", "yes", "on")
        experiment_risk_level = "high" if high_risk_experiment else "unknown"
        observed_at = request.form.get("observed_at", "").strip() or None
        if observed_at and (len(observed_at) > 100 or any(ord(ch) < 32 for ch in observed_at)):
            return jsonify({"ok": False, "error": "observed_at 格式不合法"}), 400
        raw_sensor_events = request.form.get("sensor_events", "").strip()
        sensor_events = None
        if raw_sensor_events:
            try:
                sensor_events = json.loads(raw_sensor_events)
            except json.JSONDecodeError:
                return jsonify({"ok": False, "error": "sensor_events 必须是有效 JSON"}), 400
            if isinstance(sensor_events, dict):
                sensor_events = sensor_events.get("sensor_events", sensor_events.get("events"))
            if sensor_events is None:
                sensor_events = []
            if not isinstance(sensor_events, list) or any(not isinstance(row, dict) for row in sensor_events):
                return jsonify({"ok": False, "error": "sensor_events 必须是 JSON 对象数组"}), 400
            if len(sensor_events) > 1000:
                return jsonify({"ok": False, "error": "sensor_events 单次最多 1000 条"}), 400

        ablation: Dict[str, bool] = {}
        for key, flag in (("use_rules", "no_rules"), ("use_memory", "no_memory"),
                          ("use_review_agent", "no_review"),
                          ("use_agent_tools", "no_agent_tools")):
            if request.form.get(flag, "false").lower() == "true":
                ablation[key] = False

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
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
            report = app.config["PIPELINE_POOL"].analyze(
                saved,
                project_root=project_root,
                strategy_path=current_strategy,
                scenario=scenario,
                output_dir=out_dir,
                force_mock=force_mock,
                ablation=ablation or None,
                sensor_events=sensor_events,
                timestamp=observed_at,
            )
        except (PoolTimeoutError, PoolCapacityError, PoolClosedError) as err:
            return jsonify({"ok": False, "error": str(err)}), 503
        except ValueError as err:
            return jsonify({"ok": False, "error": f"分析参数无效：{err}"}), 400
        except Exception as err:  # noqa: BLE001
            return jsonify({"ok": False, "error": f"分析失败：{err}"}), 500

        payload = report.to_dict()
        # r773 PPE exemption (user-controlled high-risk experiment toggle).
        # Apply BEFORE persisting report + importing into event store so everything is consistent.
        ppe_result = apply_ppe_exemption_to_findings(payload.get("findings") or [], experiment_risk_level)
        payload["findings"] = ppe_result["findings"]
        payload["high_risk_experiment"] = high_risk_experiment
        payload["experiment_risk_level"] = experiment_risk_level
        payload["ppe_exemption_policy"] = ppe_result["policy"]
        payload["ppe_exempted_findings"] = ppe_result["exempted_findings"]
        payload["ppe_exemption_applied"] = True
        if ppe_result["exempted_count"] and isinstance(payload.get("summary"), dict):
            # Recompute summary counts from the post-exemption findings (keep dict schema).
            _fs = payload["findings"]
            _bs: Dict[str, int] = {}
            _bv: Dict[str, int] = {}
            for _f in _fs:
                _st = _f.get("status"); _sv = _f.get("severity")
                if isinstance(_st, str):
                    _bs[_st] = _bs.get(_st, 0) + 1
                if isinstance(_sv, str):
                    _bv[_sv] = _bv.get(_sv, 0) + 1
            payload["summary"].update({
                "total": len(_fs),
                "effective": sum(1 for _f in _fs if _f.get("status") in EFFECTIVE_STATUSES),
                "by_status": _bs,
                "by_severity": _bv,
                "high_risk": sum(1 for _f in _fs if _f.get("severity") == "high"),
                "needs_human_review": sum(1 for _f in _fs if _f.get("needs_human_review")),
                "ppe_exempted_count": ppe_result["exempted_count"],
                "high_risk_experiment": high_risk_experiment,
            })
        # r778 coverage-gap policy: food_or_drink / container_bulging (zero real labeled
        # evidence) and unmapped risk types must NOT be auto-positively asserted; route them
        # to human review/abstain. Findings are annotated (not deleted).
        cov_result = apply_coverage_to_findings(payload.get("findings") or [])
        payload["findings"] = cov_result["findings"]
        payload["risk_coverage_policy"] = cov_result["policy"]
        payload["coverage_gap_findings"] = cov_result["coverage_gap_findings"]
        payload["coverage_gap_count"] = cov_result["coverage_gap_count"]
        payload["coverage_gap_flagged"] = bool(cov_result["coverage_gap_count"])
        payload["auto_decision_allowed_count"] = cov_result["auto_decision_allowed_count"]
        if cov_result["coverage_gap_count"] and isinstance(payload.get("summary"), dict):
            payload["summary"]["needs_human_review"] = sum(1 for _f in payload["findings"] if isinstance(_f, dict) and _f.get("needs_human_review"))
            payload["summary"]["coverage_gap_count"] = cov_result["coverage_gap_count"]
            payload["summary"]["auto_decision_allowed_count"] = cov_result["auto_decision_allowed_count"]
        payload["report_id"] = out_dir.name
        report_path = out_dir / f"{sample_id}_report.json"
        tmp_report = report_path.with_suffix(".json.tmp")
        tmp_report.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        tmp_report.replace(report_path)
        md_path = report_path.with_suffix(".md")
        if md_path.exists():
            md_lines = md_path.read_text(encoding="utf-8").splitlines()
            if md_lines and not any(line.startswith("- 报告 ID：") for line in md_lines[:5]):
                md_lines.insert(1, f"- 报告 ID：{payload['report_id']}")
                md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
        try:
            event_store.import_report(payload, report_id=payload["report_id"])
        except Exception as err:  # noqa: BLE001 - 事件库故障不应隐藏已生成的分析报告
            payload["event_error"] = f"事件入库失败：{err}"
        payload["ok"] = True
        payload["report_dir"] = str(out_dir)
        payload["event_count"] = len(payload.get("findings") or [])
        return jsonify(payload)

    # ------------------------------------------------------------ 事件与人工复核

    @app.get("/api/events")
    def api_events():
        status = request.args.get("status", "")
        if status and status not in STATUSES:
            return jsonify({"ok": False, "error": "非法事件状态"}), 400
        try:
            limit = int(request.args.get("limit", "200"))
        except ValueError:
            return jsonify({"ok": False, "error": "limit 必须是整数"}), 400
        events = event_store.list_events(
            status=status,
            sample_id=request.args.get("sample_id", ""),
            severity=request.args.get("severity", ""),
            query=request.args.get("q", ""),
            review_queue=request.args.get("review_queue", "false").lower() == "true",
            limit=limit,
        )
        queue_count = len(event_store.list_events(review_queue=True, limit=1000))
        return jsonify({"ok": True, "events": events, "count": len(events), "queue_count": queue_count})

    @app.get("/api/events/review-queue")
    def api_event_review_queue():
        try:
            limit = int(request.args.get("limit", "200"))
        except ValueError:
            return jsonify({"ok": False, "error": "limit 必须是整数"}), 400
        events = review_loop.list_pending(limit=limit)
        return jsonify({"ok": True, "events": events, "count": len(events)})

    @app.get("/api/events/<event_id>")
    def api_event_detail(event_id: str):
        event = event_store.get_event(event_id)
        if event is None:
            return jsonify({"ok": False, "error": "找不到事件"}), 404
        event["review_actions"] = review_loop.history(event_id)
        return jsonify({"ok": True, "event": event})

    @app.get("/api/review-loop/feedback")
    def api_review_loop_feedback():
        try:
            limit = int(request.args.get("limit", "1000"))
        except ValueError:
            return jsonify({"ok": False, "error": "limit 必须是整数"}), 400
        return jsonify({"ok": True, **review_loop.feedback(limit=limit)})

    @app.post("/api/events/<event_id>/review")
    @app.post("/api/events/<event_id>/<action>")
    def api_event_review(event_id: str, action: str = ""):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "请求必须是 JSON 对象"}), 400
        action = action or str(data.get("action") or "confirm")
        try:
            reviewer = data.get("reviewer") or data.get("approved_by") or ""
            note = data.get("review_note") or data.get("note") or ""
            if action == "resolve":
                result = {"event": event_store.review_event(
                    event_id, action, reviewer, note, data.get("resolution") or "",
                )}
            else:
                result = review_loop.submit(
                    event_id, action, reviewer, note,
                    risk_type=data.get("correct_risk_type") or data.get("risk_type"),
                    risk_types=data.get("correct_risk_types") or data.get("risk_types"),
                )
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        if not result or result["event"] is None:
            return jsonify({"ok": False, "error": "找不到事件"}), 404
        return jsonify({"ok": True, **result})

    @app.post("/api/events/<event_id>/review/undo")
    def api_event_review_undo(event_id: str):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "请求必须是 JSON 对象"}), 400
        try:
            result = review_loop.undo(
                event_id, data.get("reviewer") or data.get("approved_by") or "",
                data.get("review_note") or data.get("note") or "", data.get("review_id") or "",
            )
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        if not result or result["event"] is None:
            return jsonify({"ok": False, "error": "找不到事件"}), 404
        return jsonify({"ok": True, **result})

    # ------------------------------------------------------------ YOLO 框选纠错

    def _correction_store() -> CorrectionStore:
        return CorrectionStore(project_root / "memory" / "yolo_corrections.json")

    @app.get("/api/yolo/corrections")
    def api_yolo_corrections():
        status = request.args.get("status", "")
        if status and status not in {"pending", "approved", "rejected"}:
            return jsonify({"ok": False, "error": "非法纠错状态"}), 400
        try:
            records = _correction_store().records(status or None)
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 500
        return jsonify({"ok": True, "corrections": [row.to_dict() for row in records]})

    @app.post("/api/yolo/corrections")
    def api_yolo_correction_create():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "请求必须是 JSON 对象"}), 400
        try:
            sample_id = safe_sample_id(data.get("sample_id"))
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        report_path = _find_report_json(sessions_dir, sample_id, data.get("report_id"))
        if report_path is None:
            return jsonify({"ok": False, "error": "找不到该样本的报告"}), 404
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return jsonify({"ok": False, "error": "报告损坏"}), 500

        frame = str(data.get("frame") or "").strip()
        if frame:
            try:
                source = _resolve_report_frame_source(report_path, frame)
            except ValueError as err:
                return jsonify({"ok": False, "error": str(err)}), 400
            if source is None:
                return jsonify({"ok": False, "error": "非法视频帧"}), 400
        else:
            source = _resolve_report_image_source(report, project_root)
            if source is None:
                return jsonify({"ok": False, "error": "当前报告没有可框选的图片；视频请先选择抽帧"}), 400
        if source.suffix.lower() not in IMAGE_SUFFIXES or not source.is_file():
            return jsonify({"ok": False, "error": "当前报告没有可框选的图片；视频请先选择抽帧"}), 400

        bbox = data.get("bbox")
        if not isinstance(bbox, list) or len(bbox) != 4:
            return jsonify({"ok": False, "error": "bbox 必须是四个数字"}), 400
        try:
            from PIL import Image

            with Image.open(source) as image:
                width, height = image.size
            x1, y1, x2, y2 = (float(v) for v in bbox)
        except (ImportError, OSError, TypeError, ValueError):
            return jsonify({"ok": False, "error": "bbox 必须是四个有效数字，且图片可读取"}), 400
        if not all(math.isfinite(v) for v in (x1, y1, x2, y2)):
            return jsonify({"ok": False, "error": "bbox 必须是有限数字"}), 400
        if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
            return jsonify({"ok": False, "error": f"bbox 超出图片范围（{width}×{height}）"}), 400

        original = str(data.get("original_label") or data.get("original_risk_type") or "").strip()
        corrected = str(data.get("corrected_label") or data.get("correct_risk_type") or "").strip()
        reviewer = str(data.get("reviewer") or "").strip()
        if not original or not corrected:
            return jsonify({"ok": False, "error": "请填写原标签和正确标签"}), 400
        if len(reviewer) > 50:
            return jsonify({"ok": False, "error": "提交人不能超过 50 个字符"}), 400
        aliases = data.get("aliases") or []
        if isinstance(aliases, str):
            aliases = [item.strip() for item in aliases.replace("，", ",").split(",") if item.strip()]
        if not isinstance(aliases, list):
            return jsonify({"ok": False, "error": "aliases 必须是字符串或列表"}), 400
        try:
            record = _correction_store().record(
                source,
                original,
                corrected,
                [x1, y1, x2, y2],
                reviewer=reviewer,
                aliases=aliases,
            )
        except (ValueError, OSError) as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        return jsonify({"ok": True, "correction": record.to_dict()})

    @app.post("/api/yolo/corrections/<correction_id>/<action>")
    def api_yolo_correction_review(correction_id: str, action: str):
        if action not in {"approve", "reject"}:
            return jsonify({"ok": False, "error": "纠错操作必须是 approve / reject"}), 400
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "请求必须是 JSON 对象"}), 400
        reviewer = str(data.get("reviewer") or "").strip()
        if not reviewer:
            return jsonify({"ok": False, "error": "人工确认必须填写复核人"}), 400
        try:
            store = _correction_store()
            record = store.approve(correction_id, reviewer) if action == "approve" else store.reject(
                correction_id, reviewer
            )
        except KeyError as err:
            return jsonify({"ok": False, "error": str(err)}), 404
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        return jsonify({"ok": True, "correction": record.to_dict()})

    @app.get("/api/report/<sample_id>/frames")
    def api_report_frames(sample_id: str):
        report_path = _find_report_json(sessions_dir, sample_id, request.args.get("report_id"))
        if report_path is None:
            return jsonify({"ok": False, "error": "找不到报告"}), 404
        frames_dir = report_path.parent / "frames"
        frames = []
        if frames_dir.is_dir():
            for path in frames_dir.iterdir():
                try:
                    source = _resolve_report_frame_source(report_path, path.name)
                except ValueError:
                    continue
                if source is not None:
                    frames.append(path.name)
        frames.sort()
        return jsonify({"ok": True, "frames": frames})

    @app.get("/api/report/<sample_id>/media")
    def api_report_media(sample_id: str):
        report_path = _find_report_json(sessions_dir, sample_id, request.args.get("report_id"))
        if report_path is None:
            return jsonify({"ok": False, "error": "找不到报告"}), 404
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return jsonify({"ok": False, "error": "报告损坏"}), 500
        frame = request.args.get("frame", "")
        if frame:
            try:
                source = _resolve_report_frame_source(report_path, frame)
            except ValueError as err:
                return jsonify({"ok": False, "error": str(err)}), 400
            if source is None:
                return jsonify({"ok": False, "error": "找不到合法视频帧"}), 404
            return send_file(source)
        source = _resolve_report_image_source(report, project_root)
        if source is None:
            return jsonify({"ok": False, "error": "该报告没有图片源文件；视频请选择抽帧"}), 404
        return send_file(source)

    # ------------------------------------------------------------ 反馈与进化

    @app.post("/api/feedback")
    def api_feedback():
        data: Dict[str, Any] = request.get_json(silent=True) or {}
        sample_id = data.get("sample_id")
        if not sample_id:
            return jsonify({"ok": False, "error": "缺少 sample_id"}), 400

        report_json = _find_report_json(sessions_dir, sample_id, data.get("report_id"))
        if report_json is None:
            return jsonify({"ok": False, "error": f"找不到样本 {sample_id} 的报告"}), 404

        original = data.get("original_risk_type")
        if not original:
            return jsonify({"ok": False, "error": "请选择要纠正的风险类型"}), 400

        note = (data.get("note") or "").strip()
        if not note:
            return jsonify({"ok": False, "error": "请填写纠错说明，它将作为自进化的依据"}), 400
        if len(note) > 500 or any(ord(ch) < 32 for ch in note):
            return jsonify({"ok": False, "error": "纠错说明过长或包含非法控制字符"}), 400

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
        if not re.fullmatch(r"v\d+\.\d+", str(version)):
            return jsonify({"ok": False, "error": "非法策略版本号"}), 400
        # 课程要求「经组员确认后更新系统」：确认人要写进 change_log。
        # 没填确认人 = 没确认，直接拒绝，避免界面之外的调用悄悄晋升。
        reviewer = (data.get("reviewer") or "").strip()
        if not reviewer or len(reviewer) > 50:
            return jsonify({
                "ok": False,
                "error": "晋升必须填写确认人姓名（reviewer / approved_by）",
            }), 400
        # r790 修复：GUI「反馈纠错→确认并晋升」必须真过开发集统计闸门。
        # 旧逻辑只在 accepted is False 时拦；纠错草案没有 dev_metrics 字段，
        # 会被当成“没拒绝=可晋升”，直接绕过闸门。缺 accepted=true 一律不许晋升；
        # 历史版本（包括带 -rules-fast 后缀的当前版）走 /api/rollback。
        meta = _version_meta(version, _current_version())
        if not meta.get("exists"):
            return jsonify({"ok": False, "error": f"找不到策略版本: {version}"}), 404
        if meta.get("gate_accepted") is not True:
            return jsonify({
                "ok": False,
                "error": (
                    f"{version} 未通过开发集统计闸门（accepted≠true），不能晋升。"
                    "请先在同一开发集跑闸门；只是回到历史版本请用回滚。"
                ),
            }), 400
        try:
            target = promote_strategy(
                project_root, version, approved_by=reviewer,
                force=False,
            )
        except FileNotFoundError as err:
            return jsonify({"ok": False, "error": str(err)}), 404
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        return jsonify({"ok": True, "current": str(target), "version": version})

    @app.post("/api/rollback")
    def api_rollback():
        """历史版本回滚（配置 + 规则库快照一起回退）；与晋升闸门分开。"""
        data = request.get_json(silent=True) or {}
        version = str(data.get("version") or "").strip()
        if not version:
            return jsonify({"ok": False, "error": "缺少 version"}), 400
        if not re.fullmatch(r"v\d+\.\d+(?:-[A-Za-z0-9._-]+)?", version):
            return jsonify({"ok": False, "error": "非法策略版本号"}), 400
        reviewer = (data.get("reviewer") or "").strip()
        if not reviewer or len(reviewer) > 50:
            return jsonify({"ok": False, "error": "回滚必须填写确认人姓名"}), 400
        meta = _version_meta(version, _current_version())
        if not meta.get("exists"):
            return jsonify({"ok": False, "error": f"找不到策略版本: {version}"}), 404
        if not meta.get("can_rollback"):
            return jsonify({
                "ok": False,
                "error": (
                    f"{version} 是未生效草案/未过闸门/被拒版本，不能当回滚目标；"
                    "只能回滚到曾经生效的历史版本。"
                ),
            }), 400
        try:
            from self_evolution import rollback_strategy  # noqa: PLC0415
            target = rollback_strategy(project_root, version, approved_by=reviewer)
        except FileNotFoundError as err:
            return jsonify({"ok": False, "error": str(err)}), 404
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        return jsonify({"ok": True, "current": str(target), "version": version, "rollback": True})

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

    def _current_version() -> str:
        try:
            return str(json.loads(current_strategy.read_text(encoding="utf-8")).get("version") or "")
        except (OSError, json.JSONDecodeError):
            return ""

    def _version_meta(version: str, current: str) -> Dict[str, Any]:
        """版本的真实状态：闸门/审批人/能否晋升/能否回滚（给 GUI 与 DIY 用）。"""
        path = project_root / "versions" / f"strategy_{version}.json"
        meta: Dict[str, Any] = {
            "version": version, "exists": path.exists(), "current": version == current,
            "status": "unknown", "gate_accepted": None, "approved_by": "",
            "changes": [], "can_promote": False, "can_rollback": False,
        }
        if not path.exists():
            return meta
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return meta
        entries = [e for e in (data.get("change_log") or []) if isinstance(e, dict) and e.get("to") == version]
        entry = entries[-1] if entries else {}
        gate = entry.get("dev_metrics") or {}
        accepted = gate.get("accepted") if isinstance(gate, dict) else None
        status = str(entry.get("status") or "draft")
        meta.update({
            "status": status,
            "gate_accepted": accepted,
            "approved_by": str(entry.get("approved_by") or ""),
            "changes": list(entry.get("changes") or []),
        })
        # 晋升：必须 accepted=true 且不是被闸门拒的草案；回滚：只允许曾生效历史版本。
        meta["can_promote"] = bool(
            version != current and accepted is True and status != "rejected_by_dev_gate"
        )
        # r791 修复（GUI验证 r799）：v0.13 active 但 gate=None/“待人工验收”，
        # 不能当回滚目标。只允许：明确过闸门 accepted=True 的历史生效版，
        # 或声明的生产基线 v0.9-rules-fast。
        meta["can_rollback"] = bool(
            version != current and (
                (accepted is True and status in ("active", "superseded", "retired"))
                or version == "v0.9-rules-fast"
            )
        )
        return meta

    @app.get("/api/versions")
    def api_versions():
        current = _current_version()
        versions = list_versions(project_root)
        return jsonify({
            "ok": True, "current": current, "versions": versions,
            "details": [_version_meta(v, current) for v in versions],
        })

    # ------------------------------------------------------------ 报告与评测

    @app.get("/api/report/<sample_id>")
    def api_report(sample_id: str):
        fmt = request.args.get("format", "json")
        path = _find_report_json(sessions_dir, sample_id, request.args.get("report_id"))
        if path is None:
            return jsonify({"ok": False, "error": "找不到报告"}), 404
        if fmt == "md":
            md = path.with_suffix(".md")
            if not md.exists():
                return jsonify({"ok": False, "error": "Markdown 报告不存在"}), 404
            data = json.loads(path.read_text(encoding="utf-8"))
            report_id = data.get("report_id") or report_id_for_path(path, sessions_dir, data)
            return send_file(md, mimetype="text/markdown; charset=utf-8", as_attachment=True,
                             download_name=f"{report_id}_{sample_id}_report.md")
        data = json.loads(path.read_text(encoding="utf-8"))
        data["ok"] = True
        data["report_id"] = data.get("report_id") or report_id_for_path(path, sessions_dir, data)
        return jsonify(data)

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
        data["report_id"] = data.get("report_id") or report_id_for_path(newest, sessions_dir, data)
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
        try:
            labels = load_labels(labels_path)
            predictions = load_predictions(sessions_dir)
            metrics = evaluate_run(labels, predictions, load_costs(sessions_dir))
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        return jsonify({"ok": True, "metrics": metrics})

    # ------------------------------------------------------------ 错误兜底

    @app.errorhandler(404)
    def not_found(_):
        return jsonify({"ok": False, "error": "接口不存在"}), 404

    @app.errorhandler(413)
    def too_large(_):
        return jsonify({"ok": False, "error": "文件过大，请上传 64 MB 以内的文件"}), 413

    @app.errorhandler(500)
    def server_error(err):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "服务器处理失败，请查看服务端日志"}), 500
        return err

    return app


def _find_report_json(sessions_dir: Path, sample_id: str, report_id: str = ""):
    """按 sample_id 找报告；传 report_id 时精确寻址，否则选最新一份。"""
    sample_id = str(sample_id or "").strip()
    if not re.fullmatch(r"[\w.-]+", sample_id, flags=re.UNICODE) or sample_id in {".", ".."}:
        return None
    report_id = str(report_id or "").strip()
    if report_id and (not re.fullmatch(r"[\w.-]+", report_id, flags=re.UNICODE)
                      or report_id in {".", ".."}):
        return None

    if report_id:
        direct = sessions_dir / report_id
        candidates = []
        if direct.is_dir():
            candidates.append(direct / f"{sample_id}_report.json")
            candidates.extend(sorted(direct.glob("*_report.json")))
        for path in candidates:
            if not path.is_file():
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if data.get("sample_id") == sample_id and (
                not data.get("report_id") or data.get("report_id") == report_id
            ):
                return path
        # 旧报告没有 report_id 字段，使用稳定散列 ID 精确回查。
        for path in sessions_dir.rglob("*_report.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if data.get("sample_id") != sample_id:
                continue
            if report_id_for_path(path, sessions_dir, data) == report_id:
                return path
        return None

    candidates = [
        sessions_dir / sample_id / f"{sample_id}_report.json",
        sessions_dir / f"{sample_id}_report.json",
    ]
    candidates.extend(
        path for path in sessions_dir.glob(f"*_{sample_id}/*_report.json")
        if path.parent.name.endswith("_" + sample_id)
    )
    matches = [path for path in candidates if path.is_file()]
    return max(matches, key=lambda path: path.stat().st_mtime) if matches else None
