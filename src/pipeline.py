"""分析主流程：输入 -> 预处理 -> 多 Agent 协作（含自主工具调用）-> 时间融合 -> 报告落盘。"""

import copy
import json
import os
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import prompt_templates
from agents import (
    DEFAULT_BASELINE_PROMPT,
    BaselineAnalyzer,
    EvidenceReviewAgent,
    PerceptionAgent,
    RiskAnalysisAgent,
)
from llm import get_llm
from models import AgentTrace, AnalysisReport, RiskFinding
from toolkit import ToolRegistry
from tools import CaseMemory, SafetyRuleRetriever, ToolLogger, VideoFrameExtractor
from lab_memory import LabInventory
from lab_items import LabItem, LabItemRecognizer, fuse_lab_items, merge_frame_items, render_prompt_block
from lab_yolo import LabYoloDetector, default_weights as default_lab_yolo_weights
from chemical_phase import (
    ChemicalPhaseDetector,
    default_weights as default_chem_phase_weights,
    merge_frame_states,
    render_prompt_block as render_process_block,
)
from reagent_rules import check_incompatibility, load_rules as load_compat_rules
from reagent_rules import render_markdown as render_compat_markdown
from risk_rules import evaluate_risk, normalize_item_rows
from sensor_fusion import _parse_timestamp, fuse_events

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
VIDEO_SUFFIXES = {".mp4", ".mov", ".avi", ".mkv", ".webm"}

#: 风险在少数帧中“一闪而过”时的置信度折扣
TRANSIENT_PENALTY = 0.7
#: 风险在多数帧中持续出现时的置信度加成
PERSISTENT_BONUS = 0.05
#: 全局传感器事件文件只保留当前样本观测时间窗内的事件
SENSOR_EVENT_WINDOW_SECONDS = 30.0


class SafetyAnalysisPipeline:
    def __init__(
        self,
        project_root: Path,
        strategy_path: Path,
        force_mock: bool = False,
        ablation: Dict[str, bool] | None = None,
        max_video_frames: int = 4,
        analysis_mode: str = "multi_agent",
        sensor_events: Optional[Sequence[Any]] = None,
        template_id: Optional[str] = None,
        prompt_template_path: Optional[Path] = None,
    ):
        self.project_root = project_root
        self.strategy_path = strategy_path
        self.strategy = json.loads(strategy_path.read_text(encoding="utf-8"))
        self.template_id = (
            str(template_id).strip()
            if template_id is not None and str(template_id).strip() else None
        )
        self.prompt_template_path = (
            Path(prompt_template_path) if prompt_template_path is not None else None
        )
        self.prompt_template: Optional[Dict[str, Any]] = None
        self._applied_template_prompt = ""
        self._apply_prompt_template()
        # r896 MR-01：agents.roles 有 enabled 角色时不再静默无效；默认无 agents.roles → None。
        from dispatcher_llm_r884 import build_model_role_runtime
        self.model_role_runtime = build_model_role_runtime(self.strategy)
        self.llm = get_llm(force_mock=force_mock)
        self.max_video_frames = max_video_frames
        self.analysis_mode = analysis_mode
        self.sensor_events = list(sensor_events) if sensor_events is not None else None

        flags = dict(self.strategy.get("ablation", {}))
        flags.update(ablation or {})
        self.flags = {
            "use_rules": bool(flags.get("use_rules", True)),
            "use_memory": bool(flags.get("use_memory", True)),
            "use_review_agent": bool(flags.get("use_review_agent", True)),
            "use_agent_tools": bool(flags.get("use_agent_tools", True)),
            "use_risk_rules": bool(flags.get("use_risk_rules", True)),
        }

        # 工具调用日志默认写 reports/tool_calls.jsonl；
        # 可用 SAFETY_TOOL_LOG 覆盖，方便测试跑在临时目录、不弄脏仓库。
        tool_log_path = os.environ.get("SAFETY_TOOL_LOG")
        self.tool_logger = ToolLogger(
            Path(tool_log_path) if tool_log_path else project_root / "reports" / "tool_calls.jsonl"
        )
        self.rules = SafetyRuleRetriever(project_root / "rules" / "lab_safety_rules.json")
        self.memory = CaseMemory(project_root / "memory" / "cases.json")
        # 人工登记的试剂/物品清单：注入提示词（让模型用登记名），并用于相容性检查。
        # 这是「人工标注一次、以后一直记得」的载体，位置会变，按名字检索。
        self.inventory = LabInventory(project_root / "memory" / "lab_inventory.json")
        self.inventory_block = self.inventory.prompt_block()
        self.lab_item_recognizer: Optional[LabItemRecognizer] = None
        taxonomy_path = project_root / "knowledge" / "lab_items_taxonomy.json"
        if taxonomy_path.exists():
            self.lab_item_recognizer = LabItemRecognizer(
                self.llm,
                taxonomy_path,
                project_root / "memory" / "lab_inventory.json",
                yolo_detector=LabYoloDetector(default_lab_yolo_weights(project_root)),
            )
        self.compat_rules = load_compat_rules()
        self.chem_phase_detector = ChemicalPhaseDetector(default_chem_phase_weights(project_root))

    def _apply_prompt_template(self) -> None:
        """PT-04：只在显式 template_id 时把 risk 模板应用到风险感知/基线 prompt。

        - 仅改 `strategy['prompts']['perception'|'baseline']`，analysis/review、ablation、
          rules、flags 均保持原样（模板不能关闭证据复核/风险规则等安全检查）；
        - 每次 analyze 前重读，PipelinePool 复用旧实例也能看到模板编辑；
        - 模板不存在/任务不适用/注入信号 -> 直接抛 PromptTemplateError（服务端按 400 处理）。
        """
        if not self.template_id:
            return
        resolved = prompt_templates.resolve_analysis_template(
            self.template_id, path=self.prompt_template_path, project_root=self.project_root,
        )
        prompts = dict(self.strategy.get("prompts") or {})
        for key in resolved.get("targets") or ():
            prompts[key] = resolved["text"]
        self.strategy = {**self.strategy, "prompts": prompts}
        # R2-SC-01：默认 combined_precheck 路径用硬编码 _combined_prompt，不读 prompts.perception；
        # 把模板正文单独存一份，交给 PerceptionAgent 追加到 combined prompt，报告 provenance 才真实。
        self._applied_template_prompt = (
            resolved["text"] if "perception" in (resolved.get("targets") or ()) else ""
        )
        self.prompt_template = {
            key: resolved.get(key)
            for key in ("id", "template_id", "name", "task", "version", "updated_at",
                        "hash", "sha256", "chars", "targets", "builtin")
        }

    # ------------------------------------------------------------ 主入口
    def analyze(
        self, input_path: Path, scenario: str, output_dir: Path,
        sensor_events: Optional[Sequence[Any]] = None,
        timestamp: Optional[Union[str, datetime, int, float]] = None,
    ) -> AnalysisReport:
        started = time.time()
        input_path = Path(input_path)
        if not input_path.exists():
            raise FileNotFoundError(f"输入文件不存在：{input_path}")
        self._apply_prompt_template()

        # 复用同一个 pipeline 连续分析多个样本时，成本要按本次增量计算
        calls_before = int(getattr(self.llm, "calls", 0))
        tools_before = len(self.tool_logger.calls)

        output_dir.mkdir(parents=True, exist_ok=True)
        sample_id = input_path.stem
        # r896 P2-PIPE-11：以下三个 self 上的统计只被累加、从未被读取/写入报告；
        # 池复用同一实例时会跨样本累计。每次分析开始清零，保持“本次分析”语义。
        self.rule_counts = {}
        self.ppe_zoom_hits = 0
        self.goggles_veto = 0
        traces: List[AgentTrace] = []
        image_paths = self._resolve_inputs(input_path, output_dir)
        sensor_rows, sensor_source, sensor_context = self._resolve_sensor_events(
            sensor_events, sample_id, image_paths, input_path, timestamp,
        )
        # 先只融合传感器，得到可注入 Prompt 的独立报警上下文；视觉结果到达后再做最终融合。
        sensor_fusion = fuse_events([], sensor_rows) if sensor_rows is not None else {}
        sensor_prompt = _render_sensor_fusion_prompt(sensor_fusion)

        frame_results: List[Tuple[int, str, List[RiskFinding]]] = []
        frame_lab_items: List[Tuple[str, List[LabItem]]] = []
        frame_process_states: List[Tuple[str, List[Dict[str, Any]]]] = []
        frame_risk_facts: List[Dict[str, Any]] = []
        frame_rule_findings: List[Dict[str, Any]] = []
        lab_item_notes: List[str] = []
        self._inventory_items = self.inventory.items()
        # r896 P2-PIPE-07：inventory_block 原只在 __init__ 生成，PipelinePool 复用实例时
        # 新登记的试剂/物品进不了 Perception 提示词（最长 idle_ttl=300s 陈旧）。每次刷新。
        self.inventory_block = self.inventory.prompt_block()
        self._frame_risk_facts = frame_risk_facts
        self._frame_rule_findings = frame_rule_findings

        if self.analysis_mode == "baseline":
            baseline_strategy = self.strategy
            if sensor_prompt:
                prompts = dict(self.strategy.get("prompts") or {})
                prompts["baseline"] = (
                    prompts.get("baseline") or DEFAULT_BASELINE_PROMPT
                ) + "\n\n" + sensor_prompt
                baseline_strategy = {**self.strategy, "prompts": prompts}
            analyzer = BaselineAnalyzer(self.llm, baseline_strategy)
            for idx, (image_path, _ts) in enumerate(image_paths):
                findings, trace = analyzer.run(image_path, scenario)
                traces.append(trace)
                frame_results.append((idx, image_path.name, findings))
        else:
            registry = self._build_registry(output_dir) if self.flags["use_agent_tools"] else None
            for idx, (image_path, _ts) in enumerate(image_paths):
                lab_items, lab_note, process_states = self._recognize_frame_items(image_path)
                frame_lab_items.append((image_path.name, lab_items))
                if registry is not None:
                    registry.set_object_results(image_path, normalize_item_rows([x.to_dict() for x in lab_items]))
                if lab_note:
                    lab_item_notes.append(lab_note)
                frame_process_states.append((image_path.name, process_states))
                findings, frame_traces = self._analyze_frame(
                    image_path, scenario, registry, frame_index=idx,
                    lab_items=lab_items, lab_items_note=lab_note,
                    process_states=process_states,
                    sensor_fusion_prompt=sensor_prompt,
                )
                traces.extend(frame_traces)
                frame_results.append((idx, image_path.name, findings))

        total_frames = len(image_paths)
        merged = self._temporal_fuse(frame_results, image_paths)
        if sensor_rows is not None:
            visual_events = self._fusion_visual_events(
                merged, image_paths, sensor_context,
            )
            sensor_fusion = fuse_events(visual_events, sensor_rows)
            # 融合结论在 VLM 复核与跨帧降级之后写入，视觉“未见异常”不能覆盖传感器高危报警。
            merged.extend(
                _fusion_risk_to_finding(row, sensor_fusion.get("observed_facts", []))
                for row in sensor_fusion.get("inferred_risks", [])
            )
            merged.sort(key=lambda f: (f.severity != "high", f.severity != "medium", -f.confidence))
        merged_lab_items = merge_frame_items(frame_lab_items)
        merged_process_states = merge_frame_states(frame_process_states)
        lab_items_note = "；".join(dict.fromkeys(lab_item_notes))
        conflicts = self._collect_conflicts(merged)

        # 登记表命中：把「画面里出现了哪些登记过的试剂」找出来。
        # 文本来源包括物品识别结果，但仍只做保守匹配，不凭空补试剂名。
        # R2-SC-06：不能把输入文件名（如“乙醇泄漏现场.jpg”）当画面证据；被驳回结论的
        # evidence 也不能拿来命中登记试剂/相容性告警。
        scene_text = " ".join(
            [f"{f.evidence} {f.location}" for f in merged
             if str(getattr(f, "status", "") or "") != "rejected"]
            + [f"{x.get('name', '')} {x.get('label_text', '')} {x.get('evidence', '')}" for x in merged_lab_items]
        )
        inventory_hits = self.inventory.find(scene_text)
        scene_warnings = check_incompatibility(inventory_hits, self.compat_rules)
        # 登记表级别的「同柜混存」：与本次画面无关，但每次报告都提醒一次。
        # 只在两条都登记了同一个 storage 时才出现，避免刷屏。
        cabinet_warnings = [
            w for w in check_incompatibility(self.inventory.items(), self.compat_rules)
            if w.get("same_storage")
        ]
        known = {tuple(w["items"]) for w in scene_warnings}
        cabinet_warnings = [w for w in cabinet_warnings if tuple(w["items"]) not in known]
        # 报告里要能区分「本次画面里同时出现」与「登记表里同柜混存」，
        # 否则读者会以为柜子里的东西都在照片里。
        for w in scene_warnings:
            w["scope"] = "scene"
        for w in cabinet_warnings:
            w["scope"] = "cabinet"

        # 收集失败轨迹：一帧彻底没跑成，就不能把「无风险」当成结论
        analysis_errors = [
            f"{t.agent}：{t.error}" for t in traces if getattr(t, "error", "")
        ]
        # r896 PIPE-02：失败兜底下沉到 pipeline（此前只在 server 的 wire_analysis 里）。
        # CLI `main.py analyze` / 直接调 analyze() 不走 server，模型失败时这里也要落成
        # analysis_failed 伪 finding，不能只留 analysis_errors 让主结论显示 0 条。
        # mock 模式不造 fallback（server 的 wire_analysis 也只在非 mock 时追加）。
        if analysis_errors and str(getattr(self.llm, "mode", "") or "").strip().lower() != "mock":
            if not any(getattr(f, "risk_type", "") == "analysis_failed" for f in merged):
                try:
                    from mainpath_wiring_r884 import build_analysis_failed_finding
                    merged.append(RiskFinding.from_dict(build_analysis_failed_finding(analysis_errors)))
                except Exception:  # noqa: BLE001 - 兜底失败也不能丢 analysis_errors（仍会写进报告）
                    pass

        # r896 MR-01：review.secondary 的 shadow 第二意见（默认 off）。真调 + CallBudget；
        # 只写 report.config["model_roles"] 审计，不把评估副本写回 findings。
        model_role_audit = None
        role_runtime = getattr(self, "model_role_runtime", None)
        if role_runtime is not None:
            try:
                model_role_audit = role_runtime.review(
                    sample_id, merged, [p for p, _ in image_paths],
                )
            except Exception as exc:  # noqa: BLE001 - 影子失败不能拖垮主分析
                model_role_audit = {
                    "schema": "model-role-runtime-r896-v1",
                    "role": "review.secondary",
                    "wired": True,
                    "mode": "shadow_only",
                    "applied": False,
                    "error": f"{type(exc).__name__}: {exc}"[:300],
                }
        secondary_role_calls = 0
        if isinstance(model_role_audit, dict):
            role_call = model_role_audit.get("call")
            if isinstance(role_call, dict) and role_call.get("attempted"):
                secondary_role_calls = 1

        report = AnalysisReport(
            sample_id=sample_id,
            input_path=str(input_path),
            scenario=scenario,
            mode=self.llm.mode,
            analysis_mode=self.analysis_mode,
            strategy_version=self.strategy.get("version", "unknown"),
            findings=merged,
            traces=traces,
            config={
                "ablation": self.flags,
                "max_video_frames": self.max_video_frames,
                "model": getattr(self.llm, "model", "mock"),
                # r884：DispatcherLLM 的 routing_log 汇总（候选/尝试/降级/耗时）；旧直连/Mock 为 None
                "dispatch": (self.llm.routing_summary() if hasattr(self.llm, "routing_summary") else None),
                "analysis_mode": self.analysis_mode,
                "lab_item_recognition": self.analysis_mode != "baseline",
                "chemical_phase_recognition": self.analysis_mode != "baseline" and self.chem_phase_detector.available,
                "deterministic_risk_rules": self.flags["use_risk_rules"],
                "risk_facts": frame_risk_facts,
                "rule_findings": frame_rule_findings,
            },
            frame_count=total_frames,
            generated_at=time.strftime("%Y-%m-%d %H:%M:%S"),
            duration_ms=int((time.time() - started) * 1000),
            # 主 LLM 调用增量 + 本轮 review.secondary shadow 真调次数（默认 off 时为 0）
            model_calls=int(getattr(self.llm, "calls", 0)) - calls_before + secondary_role_calls,
            tool_calls=self._agent_tool_count(tools_before),
            conflicts=conflicts,
            analysis_errors=analysis_errors,
            inventory_hits=inventory_hits,
            lab_items=merged_lab_items,
            lab_items_note=lab_items_note,
            process_states=merged_process_states,
            sensor_fusion=sensor_fusion,
            incompatibility=scene_warnings + cabinet_warnings,
        )
        if self.prompt_template is not None:
            report.config["prompt_template"] = copy.deepcopy(self.prompt_template)
        if model_role_audit is not None:
            report.config["model_roles"] = model_role_audit
        if sensor_context:
            report.config.update({
                "sensor_events_source": sensor_source,
                **sensor_context,
            })
        if (os.getenv("RISK_FORECAST_ENABLED") or "").strip().lower() in {"1", "true", "on", "yes"} and not getattr(self.llm, "is_simulated", False):
            try:
                from risk_forecast import RiskForecaster
                forecast_path = Path(__file__).resolve().parents[1] / "models" / "risk_forecast.json"
                forecast = RiskForecaster.load(forecast_path).forecast(report.to_dict())
                json.dumps(forecast, ensure_ascii=False, allow_nan=False)
                report.risk_forecast = forecast
                report.config["risk_forecast"] = forecast
            except Exception as exc:  # noqa: BLE001 - 可选后处理失败不能影响主报告
                report.config["risk_forecast_error"] = f"{type(exc).__name__}: {exc}"
        self._save_report(report, output_dir)
        self.tool_logger.record(
            "report.save",
            {"sample": sample_id, "dir": str(output_dir)},
            f"落盘 {sample_id}_report.json / .md",
        )
        return report

    # ------------------------------------------------------------ 单帧处理
    def _detect_process_states(self, image_path: Path) -> List[Dict[str, Any]]:
        if self.chem_phase_detector.available and not self.llm.is_simulated:
            return self.chem_phase_detector.detect(image_path)
        return []

    def _recognize_frame_items(
        self, image_path: Path,
    ) -> Tuple[List[LabItem], str, List[Dict[str, Any]]]:
        """物品识别的三个分支与化学相检测互不依赖，并行后按原顺序合并。"""
        recognizer = self.lab_item_recognizer
        if recognizer is None:
            return [], "实验室物品词表缺失，本轮跳过物品识别", self._detect_process_states(image_path)
        if getattr(recognizer.llm, "is_simulated", False):
            items, note = recognizer.recognize(image_path)
            return items, note, self._detect_process_states(image_path)

        with ThreadPoolExecutor(max_workers=4) as pool:
            yolo_future = pool.submit(recognizer._yolo_items, image_path)
            ocr_future = pool.submit(recognizer._ocr_reagents, image_path)
            vlm_future = pool.submit(recognizer._vlm_items, image_path)
            phase_future = pool.submit(self._detect_process_states, image_path)
            yolo_items, yolo_note = yolo_future.result()
            ocr_items, ocr_note = ocr_future.result()
            vlm_items, vlm_note = vlm_future.result()
            process_states = phase_future.result()

        # 与串行 recognize() 共用几何融合，避免并行路径按名称折叠多实例。
        items = fuse_lab_items(yolo_items, vlm_items, ocr_items)
        note = "；".join(x for x in (yolo_note, vlm_note, ocr_note) if x)
        return items, note, process_states

    def _analyze_frame(
        self, image_path: Path, scenario: str, registry: ToolRegistry | None, frame_index: int,
        lab_items: Optional[List[LabItem]] = None, lab_items_note: str = "",
        process_states: Optional[List[Dict[str, Any]]] = None,
        sensor_fusion_prompt: str = "",
    ) -> Tuple[List[RiskFinding], List[AgentTrace]]:
        traces: List[AgentTrace] = []

        feedback_block = ""
        try:
            feedback_block = self.memory.perception_hints() if self.memory else ""
        except Exception:  # noqa: BLE001
            feedback_block = ""
        perception_agent = PerceptionAgent(
            self.llm, self.strategy, registry=registry,
            inventory_block=self.inventory_block,
            feedback_block=feedback_block,
            lab_items_block=render_prompt_block(lab_items or []),
            process_states_block=_join(
                render_process_block(process_states or []), sensor_fusion_prompt,
            ),
            # 只有多 Agent 形态才做工具规划；baseline 保持「单模型直出」不变
            plan_tools=self.analysis_mode != "baseline",
            lab_items=normalize_item_rows([x.to_dict() for x in (lab_items or [])]),
            inventory_items=getattr(self, "_inventory_items", []),
            template_prompt=getattr(self, "_applied_template_prompt", ""),
            use_risk_rules=bool(self.flags.get("use_risk_rules", True)),
        )
        perception, trace = perception_agent.run(image_path, scenario)
        traces.append(trace)
        self.tool_logger.record(
            "llm.analyze_image",
            {"image": str(image_path)},
            perception.get("scene_description", "")[:200],
        )

        facts = getattr(perception_agent, "last_facts", {}) or perception.get("facts", {})
        rule_findings = getattr(perception_agent, "last_rule_findings", [])
        if self.flags["use_risk_rules"] and not self.llm.is_simulated:
            if facts and not rule_findings and "rule_findings" not in perception:
                rule_findings = evaluate_risk(facts)
            perception["facts"] = facts
            perception["rule_findings"] = rule_findings
            perception["findings"] = rule_findings
            self._frame_risk_facts.append({"frame": image_path.name, "facts": facts})
            self._frame_rule_findings.append({"frame": image_path.name, "findings": rule_findings})

        verified = getattr(perception_agent, "last_verified", "")
        verified = _join(verified, sensor_fusion_prompt)
        risk_agent = RiskAnalysisAgent(
            self.llm, self.rules, self.memory, self.strategy,
            use_rules=self.flags["use_rules"], use_memory=self.flags["use_memory"],
            use_risk_rules=self.flags["use_risk_rules"],
        )
        risk_agent.set_verified(verified)
        analyzed, trace = risk_agent.run(perception)
        traces.append(trace)

        review_agent = EvidenceReviewAgent(self.llm, self.strategy, enabled=self.flags["use_review_agent"])
        review_agent.set_verified(verified)
        reviewed, trace = review_agent.run(analyzed, image_path=image_path)
        traces.append(trace)

        # RULES-09（r896 P2）：旧的本地/云端双候选 arbitrate_findings 通道已废弃，
        # pipeline 不再读取 perception["arbitration"]（全库无任何生产者，死分支已删）。
        # 默认单一规则候选链路的调度审计由 EvidenceReviewAgent._finalize_rule_arbitration
        # 写入 finding.arbitration（selected_source 为 rules/review/simulated）。
        # 详见 docs/AGENT_ARCHITECTURE.md §3 的 DEPRECATED 说明。

        from evidence_rules import DEFAULT_RULES, apply_rules

        # 确定性证据规则默认只启用已验证的 R1/R2：把「规范操作/推断」类结论降级为 uncertain。
        # dev 4 份重复跑上误报 0.073→0.024，test 4 份上 0.070→0.047，F1 仅 -0.03。
        enabled_rules = DEFAULT_RULES
        try:
            configured = (self.strategy.get("agents", {}).get("review", {})
                          .get("evidence_rules"))
            if isinstance(configured, list):
                enabled_rules = tuple(str(r) for r in configured)
            elif configured is False:
                enabled_rules = ()
        except Exception:  # noqa: BLE001
            pass
        reviewed, rule_counts = apply_rules(reviewed, enabled_rules)
        if rule_counts:
            self.rule_counts = getattr(self, "rule_counts", {})
            for rule, n in rule_counts.items():
                self.rule_counts[rule] = self.rule_counts.get(rule, 0) + n
            # 证据规则是仲裁后的降级：同步规则快照，避免 config.rule_findings 仍宣称 confirmed。
            if self._frame_rule_findings:
                snapshots = self._frame_rule_findings[-1].get("findings") or []
                for finding in reviewed:
                    if getattr(finding, "review_verdict", "") != "rule_downgraded":
                        continue
                    for row in snapshots:
                        if (
                            isinstance(row, dict)
                            and row.get("rule_id") == getattr(finding, "rule_id", "")
                            and row.get("risk_type") == getattr(finding, "risk_type", "")
                            and row.get("evidence") == getattr(finding, "evidence", "")
                        ):
                            for field in (
                                "status", "severity", "confidence", "review_verdict",
                                "uncertainty", "needs_human_review", "rule_status", "arbitration",
                            ):
                                row[field] = copy.deepcopy(getattr(finding, field, None))

        import os

        # 证据复审默认关闭：两次 dev A/B 都没证明它净收益（F1 0.554→0.505 / 0.423，
        # 误报率反而 0.146→0.171），只在显式开启时启用。
        if (os.getenv("SAFETY_RECHECK") or "").strip().lower() in ("1", "true", "on", "yes"):
            from agents import evidence_recheck

            reviewed = evidence_recheck(self.llm, reviewed, image_path)
        # 护目镜头部复核：整图里护目镜太小，模型 5/5 全漏；裁头放大单独问能到 5/5。
        # 缺 ultralytics 时返回 unavailable 并跳过，不影响其它结论。
        from ppe_zoom import enabled as ppe_zoom_enabled
        from ppe_zoom import has_goggles, scan_image

        _zoom_ran_combined = bool(getattr(perception_agent, "last_ppe_zoom_ran", False))
        zoom = getattr(perception_agent, "last_ppe_zoom_raw", {}) or {} if _zoom_ran_combined else {}
        if ppe_zoom_enabled(self.strategy):
            if not _zoom_ran_combined:
                import tempfile

                crop_dir = Path(tempfile.gettempdir()) / "safety_ppe_zoom"
                crop_dir.mkdir(parents=True, exist_ok=True)
                zoom = scan_image(self.llm, image_path, work_dir=crop_dir)
            if zoom.get("status") == "ok" and zoom.get("any_without_goggles"):
                if self.flags["use_risk_rules"] and facts:
                    from post_arbitration_audit import ensure_post_arbitration_audit

                    # R2-SC-04：combined 路径已经把这个 ppe_zoom 行并进 facts 时不重复 append；
                    # 但仍走这里的 rule_reentry 审计路径（避免启用后扫描两次）。
                    if not any(isinstance(r, dict) and r.get("source") == "ppe_zoom"
                               for r in (facts.get("ppe_checks") or [])):
                        facts.setdefault("ppe_checks", []).append({
                            "person_id": "ppe_zoom", "location": "人物头部", "visible": True,
                            "face_visible": True, "goggles": False, "gloves": None, "coat": None,
                            "confidence": 0.85, "check_type": "ppe", "source": "ppe_zoom",
                        })
                    zoom_findings = evaluate_risk(facts)
                    ppe_rows = [row for row in zoom_findings if row["risk_type"] == "ppe_missing"]
                    if ppe_rows:
                        zoom_items = [
                            ensure_post_arbitration_audit(
                                _rule_finding_to_risk(row, image_path.name, facts),
                                source="ppe_zoom:rule_reentry",
                                action="rule_reentry",
                                reason="头部裁剪复核补充 ppe_zoom 结构化事实并重入确定性规则",
                            )
                            for row in ppe_rows
                        ]
                        reviewed = [f for f in reviewed if f.risk_type != "ppe_missing"]
                        reviewed.extend(zoom_items)
                        if self._frame_risk_facts:
                            self._frame_risk_facts[-1]["facts"] = facts
                        if self._frame_rule_findings:
                            self._frame_rule_findings[-1]["findings"] = zoom_findings
                elif not any(f.risk_type == "ppe_missing" for f in reviewed):
                    from post_arbitration_audit import ensure_post_arbitration_audit

                    zoom_fallback = RiskFinding(
                        risk_type="ppe_missing", severity="medium", confidence=0.85,
                        evidence=f"头部裁剪放大后判定：{zoom['people']} 人中有人未佩戴护目镜",
                        location="人物头部", status="uncertain",
                        source_image=image_path.name, rule_ids=["PPE-ZOOM"],
                    )
                    ensure_post_arbitration_audit(
                        zoom_fallback,
                        source="ppe_zoom:second_opinion",
                        action="append_uncertain",
                        reason="头部裁剪复核命中但未形成规则事实，仅作 uncertain 第二意见转人工复核",
                    )
                    zoom_fallback.needs_human_review = True
                    reviewed.append(zoom_fallback)
                self.ppe_zoom_hits = getattr(self, "ppe_zoom_hits", 0) + 1

        # 检测器否决闸门：画面里检到护目镜，就不维持 PPE 缺失结论。
        # 但若头部复核明确看到护目镜在额头/脖子上，检测器命中不能否决。
        if ppe_zoom_enabled(self.strategy):
            goggles_visible = has_goggles(image_path)
            zoom_positions = zoom.get("goggles_positions") or []
            goggles_misplaced = any(pos in {"on_forehead", "around_neck", "in_hand"} for pos in zoom_positions)
            if goggles_visible and not goggles_misplaced:
                from post_arbitration_audit import downgrade_with_audit

                for finding in reviewed:
                    if finding.risk_type == "ppe_missing" and finding.status == "confirmed":
                        downgrade_with_audit(
                            finding,
                            source="goggles_detected_veto",
                            reason="检测器在画面中检到护目镜，按保守口径降级为 uncertain 并转人工复核",
                            review_verdict="goggles_detected_veto",
                            confidence_cap=0.49,
                            append_uncertainty="检测器在画面中检到护目镜，按保守口径降级",
                        )
                        self.goggles_veto = getattr(self, "goggles_veto", 0) + 1

        if (os.getenv("SAFETY_FOCUSED_DS_REVIEW") or "").strip().lower() in {"1", "true", "on", "yes", "triggered", "all"}:
            from focused_review import review_image

            reviewed.extend(review_image(image_path, reviewed, normalize_item_rows([x.to_dict() for x in (lab_items or [])])))

        for item in reviewed:
            item.source_image = image_path.name
        return reviewed, traces

    def _build_registry(self, output_dir: Path) -> ToolRegistry:
        return ToolRegistry(
            self.project_root,
            self.tool_logger,
            self.rules,
            self.memory,
            output_dir / "tools",
            max_rounds=int((self.strategy.get("agents", {}).get("perception", {}) or {}).get("max_tool_rounds", 1)),
            enabled={
                "search_rules": self.flags["use_rules"],
                "search_cases": self.flags["use_memory"],
            },
        )

    def _agent_tool_count(self, since: int = 0) -> int:
        """只数 Agent 真正调用的工具（agent_tool.*）。

        早前把 `llm.analyze_image` 也写进同一份日志再用总条数当“工具调用”，
        于是每个样本恒为 1 次，看起来像“用了工具”，实际一次都没用。
        """
        return sum(
            1 for call in self.tool_logger.calls[since:]
            if str(call.get("tool", "")).startswith("agent_tool.")
        )

    # ------------------------------------------------------------ 传感器事件
    def _resolve_sensor_events(
        self, sensor_events: Optional[Sequence[Any]], sample_id: str,
        frames: List[Tuple[Path, float]], input_path: Path,
        timestamp: Optional[Union[str, datetime, int, float]],
    ) -> Tuple[Optional[List[Any]], str, Dict[str, Any]]:
        """显式事件优先；文件事件按 sample_id 与观测时间窗过滤，无相关事件时跳过融合。"""
        from_file = False
        file_sample_id = ""
        if sensor_events is not None:
            rows = list(sensor_events)
            source = "explicit"
        elif self.sensor_events is not None:
            rows = list(self.sensor_events)
            source = "explicit"
        else:
            path = self.project_root / "reports" / "sensor_events.json"
            if not path.exists():
                return None, "", {}
            from_file = True
            source = str(path)
            try:
                payload = json.loads(path.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError) as exc:
                raise ValueError(f"传感器事件文件读取失败：{path}（{exc}）") from exc
            if isinstance(payload, dict):
                file_sample_id = str(payload.get("sample_id") or "")
                payload = payload.get("sensor_events", payload.get("events"))
            if not isinstance(payload, list):
                raise ValueError(f"传感器事件文件必须是数组或包含 sensor_events 数组：{path}")
            rows = payload

        if not rows:
            # 显式空列表与“文件无相关事件”一致：不启用融合，避免重复 visual_inferred_risk。
            return None, source, {
                "sensor_sample_id": sample_id,
                "sensor_events_used": 0,
            }

        observed_at, time_quality, time_score, time_source = self._observation_time(
            input_path, timestamp,
        )
        context = {
            "sensor_sample_id": sample_id,
            "sensor_observed_at": observed_at.isoformat(),
            "sensor_timestamp_quality": time_quality,
            "sensor_timestamp_quality_score": time_score,
            "sensor_timestamp_source": time_source,
            "sensor_time_window_seconds": SENSOR_EVENT_WINDOW_SECONDS,
        }
        if not from_file:
            context["sensor_events_used"] = len(rows)
            return rows, source, context

        frame_times = [observed_at + timedelta(seconds=float(ts)) for _, ts in frames]
        window_start = min(frame_times) - timedelta(seconds=SENSOR_EVENT_WINDOW_SECONDS)
        window_end = max(frame_times) + timedelta(seconds=SENSOR_EVENT_WINDOW_SECONDS)
        filtered: List[Any] = []
        for row in rows:
            row_sample = str(row.get("sample_id") or "") if isinstance(row, dict) else ""
            if file_sample_id and file_sample_id != sample_id:
                continue
            if row_sample and row_sample != sample_id:
                continue
            raw_time = ""
            if isinstance(row, dict):
                raw_time = row.get("timestamp") or row.get("observed_at") or row.get("time") or ""
            try:
                event_time = _parse_timestamp(raw_time)
            except (TypeError, ValueError):
                # 保留非法事件让融合器的 schema 校验显式失败，不静默吞掉报警数据。
                filtered.append(row)
                continue
            if window_start <= event_time <= window_end:
                filtered.append(row)
        context.update({
            "sensor_events_file_total": len(rows),
            "sensor_events_used": len(filtered),
        })
        if not filtered:
            return None, source, context
        return filtered, source, context

    @staticmethod
    def _observation_time(
        input_path: Path, timestamp: Optional[Union[str, datetime, int, float]],
    ) -> Tuple[datetime, str, float, str]:
        if timestamp is not None:
            try:
                return _parse_timestamp(timestamp), "explicit", 1.0, "analyze.timestamp"
            except (TypeError, ValueError) as exc:
                raise ValueError(f"显式观测时间无效：{exc}") from exc

        candidates = [
            input_path.with_suffix(input_path.suffix + ".metadata.json"),
            input_path.with_suffix(".metadata.json"),
            input_path.parent / f"{input_path.stem}_metadata.json",
        ]
        for path in candidates:
            if not path.exists():
                continue
            try:
                metadata = json.loads(path.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(metadata, dict):
                continue
            for key in ("timestamp", "observed_at", "capture_time", "created_at"):
                if metadata.get(key) is None:
                    continue
                try:
                    return _parse_timestamp(metadata[key]), "metadata", 0.9, str(path)
                except (TypeError, ValueError):
                    continue
        return (
            datetime.fromtimestamp(input_path.stat().st_mtime, tz=timezone.utc),
            "fallback_mtime", 0.2, "input.mtime",
        )

    @staticmethod
    def _fusion_visual_events(
        findings: List[RiskFinding], frames: List[Tuple[Path, float]], context: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        observed_at = _parse_timestamp(context["sensor_observed_at"])
        frame_times = {
            path.name: observed_at + timedelta(seconds=float(timestamp))
            for path, timestamp in frames
        }
        events: List[Dict[str, Any]] = []
        for index, finding in enumerate(findings):
            status = finding.status
            quality = finding.confidence
            if status == "simulated":
                # 模拟视觉不能确认真实传感器报警；仍保留为线索，但强制走 uncertain。
                status = "uncertain"
                quality = 0.0
            events.append({
                "event_id": f"visual:{finding.source_image or index}:{finding.risk_type}:{index}",
                "type": finding.risk_type,
                "value": finding.evidence,
                "timestamp": frame_times.get(finding.source_image, observed_at).isoformat(),
                "timestamp_quality": context["sensor_timestamp_quality"],
                "timestamp_quality_score": context["sensor_timestamp_quality_score"],
                "zone": finding.location,
                "severity": finding.severity,
                "source": "vlm" if finding.source_image else "visual",
                "quality": quality,
                "status": status,
                "evidence": finding.evidence,
            })
        return events

    # ------------------------------------------------------------ 输入解析
    def _resolve_inputs(self, input_path: Path, output_dir: Path) -> List[Tuple[Path, float]]:
        """返回 (帧文件, 该帧在原始视频中的秒数)；图片的秒数固定为 0。"""
        suffix = input_path.suffix.lower()
        if suffix in IMAGE_SUFFIXES:
            return [(input_path, 0.0)]
        if suffix in VIDEO_SUFFIXES:
            frames_dir = output_dir / "frames"
            extractor = VideoFrameExtractor(max_frames=self.max_video_frames)
            frames = extractor.extract_with_times(input_path, frames_dir)
            if not frames:
                if not extractor.available():
                    raise RuntimeError("视频抽帧失败：未安装 opencv-python，请先 `pip install opencv-python`。")
                raise RuntimeError("视频抽帧失败：无法读取该视频文件。")
            stamps = "、".join(f"{ts:.1f}s" for _, ts in frames)
            self.tool_logger.record(
                "video.extract_frames",
                {"video": str(input_path), "max_frames": self.max_video_frames},
                f"按时间轴均匀抽取 {len(frames)} 帧（时间点：{stamps}）",
            )
            return frames
        raise ValueError(
            f"不支持的文件类型：{suffix}（支持图片 {'/'.join(sorted(IMAGE_SUFFIXES))} "
            f"与视频 {'/'.join(sorted(VIDEO_SUFFIXES))}）"
        )

    # ------------------------------------------------------------ 时间融合
    @staticmethod
    def _temporal_fuse(
        frame_results: List[Tuple[int, str, List[RiskFinding]]],
        frames: List[Tuple[Path, float]],
    ) -> List[RiskFinding]:
        """跨帧融合：按「去重后的不同画面」统计风险在时间轴上的持续情况。

        这里修掉两个会让指标虚高的问题：

        1. **重复帧**：视频里同一张图被重复拼接时，早前用
           `出现帧数 / 总帧数` 会把「同一个画面」读成「风险持续存在」，
           还叠加置信度加成（实测出现过置信度 1.0 的误报）。现在按文件内容
           去重后再算占比，并在报告里写明去重了几帧。
        2. **没有时间戳**：早前只能写「第 2~4 帧」，而课程要求输出「时间段」。
           现在每帧都带秒数，报告直接给「3.0~9.0 秒」。
        """
        total_frames = len(frames) or len(frame_results)
        times = [ts for _, ts in frames]
        # 画面去重分两层：先比内容摘要（字节完全相同），再比 16×16 灰度图的平均差。
        # 只比 md5 不够——同一张图被重复编码/拼接后字节不同（实测 240 s 长视频抽 4 帧
        # 得到 2 个不同 md5），会被误当成「风险持续存在」而加成置信度。
        digests = [_file_digest(path) for path, _ in frames]
        signatures = [_frame_signature(path) for path, _ in frames]
        cluster_ids, cluster_count = _cluster_frames(digests, signatures)
        unique_total = cluster_count or total_frames

        buckets: Dict[Tuple[str, str, str], List[Tuple[int, str, RiskFinding]]] = {}
        for frame_index, frame_name, findings in frame_results:
            for finding in findings:
                key = (finding.risk_type, finding.location, getattr(finding, "rule_id", ""))
                buckets.setdefault(key, []).append((frame_index, frame_name, finding))

        # r896 P2-PIPE-10：base key 在同一帧里撞到多个实例（例如同位置两处液流，
        # 不同 bbox/evidence）时不能按 type/location/rule_id 合并成 1 条。只在该
        # base bucket 确实存在同帧碰撞时才细分实例桶；每帧最多 1 条的常规场景
        # 仍走旧的跨帧合并行为（大量存量测试/统计依赖它）。
        def _instance_key(finding: RiskFinding, ordinal: int) -> Tuple[Any, ...]:
            iid = str(getattr(finding, "instance_id", "") or "").strip()
            if iid:
                return ("instance_id", iid)
            tid = str(getattr(finding, "track_id", "") or "").strip()
            if tid:
                return ("track_id", tid)
            bbox = getattr(finding, "bbox", None)
            if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
                try:
                    return ("bbox", tuple(round(float(v), 1) for v in bbox))
                except (TypeError, ValueError):
                    pass
            evidence = str(getattr(finding, "evidence", "") or "").strip()
            if evidence:
                return ("evidence", evidence)
            return ("ordinal", ordinal)

        groups: List[List[Tuple[int, str, RiskFinding]]] = []
        for _base_key, items in buckets.items():
            per_frame: Dict[int, int] = {}
            for frame_index, _frame_name, _finding_obj in items:
                per_frame[frame_index] = per_frame.get(frame_index, 0) + 1
            if not any(n > 1 for n in per_frame.values()):
                groups.append(items)
                continue
            sub: Dict[Tuple[Any, ...], List[Tuple[int, str, RiskFinding]]] = {}
            ordinals: Dict[int, int] = {}
            for frame_index, frame_name, finding_obj in items:
                ordinal = ordinals.get(frame_index, 0)
                ordinals[frame_index] = ordinal + 1
                sub.setdefault(_instance_key(finding_obj, ordinal), []).append(
                    (frame_index, frame_name, finding_obj)
                )
            groups.extend(sub.values())

        # R2-SC-05：best 不能只按 confidence —— rejected 0.9 会覆盖 confirmed 0.7，
        # 已确认风险被跨帧静默吞掉。先按状态优先级，再按置信度。
        _status_rank = {"confirmed": 4, "warning": 3, "uncertain": 2, "candidate": 1,
                        "analyzed": 1, "rejected": 0, "simulated": 0}
        merged: List[RiskFinding] = []
        for items in groups:
            best = max(items, key=lambda x: (_status_rank.get(str(x[2].status or ""), 1),
                                             float(x[2].confidence or 0.0)))[2]
            item = RiskFinding.from_dict(best.to_dict())
            for attr in ("rule_id", "evidence_chain", "rule_status", "rule_facts", "arbitration"):
                if hasattr(best, attr):
                    setattr(item, attr, getattr(best, attr))

            frame_ids = sorted({idx for idx, _, _ in items})
            unique_seen = len({
                cluster_ids[i] for i in frame_ids if i < len(cluster_ids)
            }) or len(frame_ids)

            item.frames_seen = len(frame_ids)
            item.frames_total = total_frames
            item.persistence = round(unique_seen / unique_total, 3) if unique_total else 0.0

            if total_frames > 1:
                t_first = times[frame_ids[0]] if frame_ids[0] < len(times) else 0.0
                t_last = times[frame_ids[-1]] if frame_ids[-1] < len(times) else t_first
                span = (f"第 {frame_ids[0] + 1}~{frame_ids[-1] + 1} 帧"
                        if len(frame_ids) > 1 else f"仅第 {frame_ids[0] + 1} 帧")
                item.temporal_note = (
                    f"{span}（{t_first:.1f}~{t_last:.1f} 秒）；"
                    f"去重后出现在 {unique_seen}/{unique_total} 个不同画面中"
                )
                item.time_range = (f"{t_first:.1f}~{t_last:.1f} 秒" if len(frame_ids) > 1
                                   else f"{t_first:.1f} 秒（单帧）")

                if unique_total < total_frames:
                    item.temporal_note += (
                        f"；该视频只有 {unique_total} 个不同画面（其余 {total_frames - unique_total} 帧"
                        f"重复或几乎相同），跨帧持续按去重口径计算"
                    )
                if unique_total == 1:
                    item.uncertainty = _join(
                        item.uncertainty,
                        "视频各帧为同一画面，无法提供时间维度证据，本结论只代表单张画面",
                    )
                elif unique_seen * 2 <= unique_total:
                    # 只出现在一半及以下的不同画面 = 不构成「多数」，按瞬时/弱证据降级。
                    # r896 PIPE-04：原条件只覆盖 unique_total>=3 的单帧；2 个画面的 1/2
                    # 会被下面的 persistence>=0.5 误加成（还写「多数帧持续」）。
                    prior_confidence = item.confidence
                    prior_status = item.status
                    prior_severity = item.severity
                    prior_needs_human = bool(getattr(item, "needs_human_review", False))
                    item.confidence = round(item.confidence * TRANSIENT_PENALTY, 3)
                    item.uncertainty = _join(item.uncertainty, "该风险仅在单帧出现，可能是瞬时误检，已降低置信度")
                    if item.status == "confirmed":
                        from post_arbitration_audit import downgrade_with_audit

                        downgrade_with_audit(
                            item,
                            source="temporal_fusion:transient",
                            reason="该风险仅在单帧出现，可能是瞬时误检，已降低置信度并降为 uncertain 转人工复核",
                            review_verdict="temporal_transient_downgraded",
                            confidence_cap=None,
                        )
                        audit = item.arbitration if isinstance(item.arbitration, dict) else {}
                        post = audit.get("post_arbitration")
                        if isinstance(post, dict):
                            post["before"] = {
                                "status": prior_status,
                                "severity": prior_severity,
                                "confidence": prior_confidence,
                                "needs_human_review": prior_needs_human,
                            }
                elif unique_seen * 2 > unique_total:
                    # 严格多数（>1/2）才加持续置信度；恰好一半（如 2/4）走瞬态分支。
                    prior_confidence = item.confidence
                    item.confidence = round(min(item.confidence + PERSISTENT_BONUS, 1.0), 3)
                    item.uncertainty = _join(item.uncertainty, "该风险在多数帧中持续出现，证据较强")
                    from post_arbitration_audit import annotate_post_arbitration

                    annotate_post_arbitration(
                        item,
                        source="temporal_fusion:persistent",
                        action="confidence_bonus",
                        reason="该风险在多数帧中持续出现，证据较强；仅调整置信度，不改变状态与等级",
                        before={"confidence": prior_confidence, "status": item.status},
                    )
            else:
                item.temporal_note = "单帧图像输入"

            merged.append(item)

        merged.sort(key=lambda f: (f.severity != "high", f.severity != "medium", -f.confidence))
        return merged

    # ------------------------------------------------------------ 冲突汇总
    @staticmethod
    def _collect_conflicts(findings: List[RiskFinding]) -> List[Dict[str, Any]]:
        records = []
        for f in findings:
            if not f.disagreement:
                continue
            records.append({
                "risk_type": f.risk_type,
                "analysis_view": f.analysis_severity or f.severity,
                "review_verdict": f.review_verdict,
                "disagreement": f.disagreement,
                "resolution": {
                    "rejected": "采纳复核意见，判定为误报，交人工确认",
                    "uncertain": "按保守原则降级为不确定" + ("，并列入人工优先复核" if f.needs_human_review else ""),
                    "confirmed": "采纳复核意见，但列入人工抽查",
                }.get(f.review_verdict, "记录待人工判定"),
                "needs_human_review": f.needs_human_review,
            })
        return records

    # ------------------------------------------------------------ 报告落盘
    def _save_report(self, report: AnalysisReport, output_dir: Path) -> None:
        json_path = output_dir / f"{report.sample_id}_report.json"
        md_path = output_dir / f"{report.sample_id}_report.md"
        # r896 P2-PIPE-12：原 write_text 非原子，写一半/磁盘满会留下半截 JSON/MD；
        # 改为同目录临时文件 + fsync + os.replace。失败时旧文件保持可读、临时文件清理。
        _atomic_write_text(
            json_path, json.dumps(report.to_dict(), ensure_ascii=False, indent=2)
        )
        _atomic_write_text(md_path, self._render_markdown(report))

    @staticmethod
    def _render_markdown(report: AnalysisReport) -> str:
        s = report.summary()
        mode_label = "模拟模式（不可作为真实识别结论）" if report.mode == "mock" else "真实模型 API"
        approach = {
            "baseline": "基础识别系统（单模型直出，无 Agent / 无工具 / 无规则）",
            "multi_agent": "多 Agent 协作 + 自主工具调用",
        }.get(report.analysis_mode, report.analysis_mode)

        lines = [
            f"# 安全分析报告：{report.sample_id}",
            "",
            f"- 输入：`{report.input_path}`",
            f"- 场景：{report.scenario}",
            f"- 系统形态：{approach}",
            f"- 运行模式：{mode_label}",
            f"- 策略版本：{report.strategy_version}",
            f"- 处理帧数：{report.frame_count}",
            f"- 生成时间：{report.generated_at}",
            f"- 处理耗时：{report.duration_ms} ms",
            f"- 模型调用：{report.model_calls} 次｜工具调用：{report.tool_calls} 次",
            "",
            "## 结论概览",
            "",
        ]
        if report.analysis_errors:
            lines.extend([
                "> **⚠ 本次分析失败（未完成）**：模型调用失败/超时/限流或内部错误。"
                "以下内容不能当作「未发现风险」，请先修复模型或人工直接复核原图。",
                "",
            ])
        lines.extend([
            f"- 风险条目：{s['total']}（其中高风险 {s['high_risk']}）",
            f"- 状态分布：{_fmt_counter(s['by_status'])}",
            f"- 等级分布：{_fmt_counter(s['by_severity'])}",
            f"- 需人工优先复核：{s['needs_human_review']} 条",
            f"- Agent 意见分歧：{s['conflict_count']} 处",
            "",
        ])
        if report.analysis_errors:
            lines.extend(["## 分析失败 / 分析错误", ""])
            lines.extend(f"- {str(e).replace(chr(10), ' ')}" for e in report.analysis_errors)
            lines.append("")
        lines.append("## 风险明细")

        effective = [f for f in report.findings if f.status != "rejected"]
        rejected = [f for f in report.findings if f.status == "rejected"]

        if not effective:
            if report.analysis_errors:
                lines.extend(["", "本次分析失败，未形成有效风险结论（不能理解为「未发现风险」）。"])
            else:
                lines.extend(["", "未识别到明确风险。注意：这不等于场景安全。"])

        for idx, item in enumerate(effective, 1):
            flags = []
            if item.needs_human_review:
                flags.append("⚠ 需人工优先复核")
            lines.extend([
                "",
                f"### {idx}. {item.risk_type}" + ("　" + " ".join(flags) if flags else ""),
                f"- 等级：{item.severity}",
                f"- 状态：{item.status}",
                f"- 置信度：{item.confidence:.2f}",
                f"- 位置 / 来源帧：{item.location} / {item.time_range}",
                f"- 时间维度：{item.temporal_note or '不适用'}",
                f"- 证据：{item.evidence}",
                f"- 建议：{item.recommendation}",
                f"- 不确定性：{item.uncertainty or '无'}",
                f"- 判定依据：规则 {item.rule_ids or '无'}；案例 {item.case_ids or '无'}",
                f"- 规则 ID：{getattr(item, 'rule_id', '') or '无'}",
            ])
            arbitration = getattr(item, "arbitration", {}) or {}
            if arbitration:
                lines.append(f"- 调度仲裁：{arbitration.get('reason', '')}（来源 {arbitration.get('selected_source', '')}）")
            if item.disagreement:
                lines.append(f"- **Agent 分歧**：{item.disagreement}（复核判定：{item.review_verdict}）")
            if item.fusion:
                lines.append(
                    f"- 融合规则：{item.fusion.get('rule_id', '')}；"
                    f"证据 ID：{'、'.join(item.fusion.get('evidence_ids', [])) or '无'}"
                )

        if report.sensor_fusion:
            fusion = report.sensor_fusion
            facts = fusion.get("observed_facts", [])
            risks = fusion.get("inferred_risks", [])
            lines.extend([
                "", "## 传感器融合", "",
                f"- 观测事实：{len(facts)} 条；推断风险：{len(risks)} 条（已并入风险明细）",
            ])
            for fact in facts:
                lines.append(
                    f"  - {fact.get('kind', '')} / {fact.get('type', '')}："
                    f"{fact.get('value', '')} {fact.get('unit', '')}；"
                    f"区域 {fact.get('zone', '')}；时间 {fact.get('timestamp', '')}；"
                    f"时间质量 {fact.get('timestamp_quality', '')}；"
                    f"等级 {fact.get('severity', '')}；质量 {fact.get('quality', '')}"
                )
            missing = fusion.get("missing_evidence", [])
            if missing:
                lines.extend(["", "### 缺失证据", ""])
                lines.extend(f"- {item}" for item in missing)
            checks = fusion.get("recommended_check", [])
            if checks:
                lines.extend(["", "### 建议现场检查 / 处置", ""])
                lines.extend(f"- {item}" for item in checks)

        if report.lab_items or report.lab_items_note:
            lines.extend(["", "## 实验室物品识别", ""])
            if report.lab_items_note:
                lines.append(f"> 识别说明：{report.lab_items_note}")
                lines.append("")
            instruments = [x for x in report.lab_items if x.get("category") != "试剂"]
            reagents = [x for x in report.lab_items if x.get("category") == "试剂" and x.get("name") != "未确认试剂"]
            unknown = [x for x in report.lab_items if x.get("name") == "未确认试剂"]
            if instruments:
                lines.append("### 仪器 / 设施")
                lines.append("")
                lines.append("| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |")
                lines.append("| --- | --- | --- | --- | --- | --- |")
                for item in instruments:
                    frames = "、".join(item.get("source_images") or [])
                    lines.append(
                        f"| {item.get('name')} | {item.get('category')} | {float(item.get('confidence') or 0):.2f} "
                        f"| {item.get('location') or '未知'} | {frames} | {item.get('evidence') or '—'} |"
                    )
                lines.append("")
            if reagents:
                lines.append("### 试剂（仅标签 / 登记表确认）")
                lines.append("")
                for item in reagents:
                    label = item.get("label_text") or "登记表命中"
                    lines.append(
                        f"- **{item.get('name')}**｜标签：{label}｜置信度 {float(item.get('confidence') or 0):.2f}"
                        + (f"｜登记号 {item.get('inventory_id')}" if item.get("inventory_id") else "")
                    )
                lines.append("")
            if unknown:
                lines.append("### 未确认试剂容器")
                lines.append("")
                for item in unknown:
                    lines.append(
                        f"- {item.get('location') or '位置未知'}：{item.get('uncertainty') or '标签不清，禁止猜测名称'}"
                    )
                lines.append("")

        if report.process_states:
            lines.extend(["", "## 容器内化学相 / 过程状态", ""])
            lines.append("> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。")
            lines.append("")
            for item in report.process_states:
                frames = "、".join(item.get("source_images") or [])
                lines.append(
                    f"- **{item.get('phase')}**｜置信度 {float(item.get('confidence') or 0):.2f}"
                    f"｜来源帧：{frames}"
                )

        if report.inventory_hits:
            lines.extend(["", "## 试剂/物品登记表命中", ""])
            for item in report.inventory_hits:
                lines.append(
                    f"- {item.get('name')}（{item.get('state', 'unknown')}）"
                    f"｜危害类别：{item.get('hazard_class')}"
                    + (f"｜存放：{item['storage']}" if item.get("storage") else "")
                    + (f"｜备注：{item['hazard']}" if item.get("hazard") else "")
                )

        if rejected:
            lines.extend(["", "## 复核驳回的误报"])
            for item in rejected:
                lines.append(f"- {item.risk_type}：{item.uncertainty}")

        if report.conflicts:
            lines.extend(["", "## Agent 意见冲突与仲裁", ""])
            lines.append("| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |")
            lines.append("| --- | --- | --- | --- | --- |")
            for c in report.conflicts:
                lines.append(
                    f"| {c['risk_type']} | {c['analysis_view']} | {c['review_verdict']} "
                    f"| {c['disagreement']} | {c['resolution']} |"
                )

        scene_warnings = [w for w in report.incompatibility if w.get("scope") != "cabinet"]
        cabinet_warnings = [w for w in report.incompatibility if w.get("scope") == "cabinet"]
        if scene_warnings:
            lines.append(render_compat_markdown(scene_warnings))
        if cabinet_warnings:
            lines.extend(["", "## 试剂柜混存提醒（登记表级，与本次画面无关）", ""])
            lines.append(render_compat_markdown(cabinet_warnings).replace(
                "## 试剂相容性检查（基于人工登记表）", "").strip())

        lines.extend(["", "## Agent 执行过程"])
        for trace in report.traces:
            ms = f"（{trace.duration_ms} ms）" if trace.duration_ms else ""
            lines.append(f"- **{trace.agent}**{ms}：{trace.output_summary}")
            for call in trace.tool_calls:
                if call.get("tool") and "enabled" not in call:
                    reason = str(call.get("reason") or "").strip()
                    lines.append(
                        f"  - 工具调用：{call['tool']} → {'成功' if call.get('ok') else '失败'}"
                        + (f"（申请理由：{reason}）" if reason else "（申请理由：未说明）")
                    )
            for conflict in trace.conflicts:
                lines.append(f"  - {conflict}")

        lines.extend([
            "",
            "## 运行配置",
            "",
            "```json",
            json.dumps(report.config, ensure_ascii=False, indent=2),
            "```",
            "",
            "## 免责声明",
            "",
            report.disclaimer,
            "",
        ])
        return "\n".join(lines)



def _render_sensor_fusion_prompt(result: Dict[str, Any]) -> str:
    if not result:
        return ""
    payload = {
        "observed_facts": result.get("observed_facts", []),
        "inferred_risks": result.get("inferred_risks", []),
        "missing_evidence": result.get("missing_evidence", []),
        "recommended_check": result.get("recommended_check", []),
    }
    return (
        "【传感器融合预警（独立证据）】\n"
        "以下内容由传感器事件确定性规则产生。高危报警的 severity=high 不得因视觉正常或缺失被降级；"
        "status=uncertain 表示需现场复核。不要把传感器报警写成画面中可见的事实。\n"
        + json.dumps(payload, ensure_ascii=False)
    )


def _fusion_risk_to_finding(
    row: Dict[str, Any], observed_facts: List[Dict[str, Any]],
) -> RiskFinding:
    facts = {str(fact.get("event_id", "")): fact for fact in observed_facts}
    evidence_parts: List[str] = []
    sensor_times: List[str] = []
    for event_id in row.get("evidence_ids", []):
        fact = facts.get(str(event_id), {})
        if not fact:
            continue
        evidence_parts.append(
            f"{fact.get('kind', '')}:{fact.get('type', '')}="
            f"{fact.get('value', '')} {fact.get('unit', '')}".strip()
            + f"（区域 {fact.get('zone', '')}，时间 {fact.get('timestamp', '')}）"
        )
        if fact.get("kind") == "sensor" and fact.get("timestamp"):
            sensor_times.append(str(fact["timestamp"]))
    rule_id = str(row.get("rule_id", ""))
    finding = RiskFinding(
        risk_type=str(row.get("risk_type", "sensor_fusion_risk")),
        severity=str(row.get("severity", "uncertain")),
        evidence="；".join(evidence_parts) or "传感器融合规则触发",
        location=str(row.get("zone") or "unknown"),
        time_range=sensor_times[0] if sensor_times else "unknown",
        confidence=float(row.get("confidence", 0.0)),
        recommendation=str(row.get("recommended_check", "")),
        uncertainty="；".join(str(x) for x in row.get("missing_evidence", [])),
        status=str(row.get("status", "uncertain")),
        rule_ids=[rule_id] if rule_id else [],
        needs_human_review=row.get("severity") == "high",
        temporal_note="传感器事件融合；未经过视觉复核降级",
        fusion=dict(row),
    )
    finding.rule_id = rule_id
    finding.analysis_severity = finding.severity
    finding.review_verdict = "sensor_fusion"
    return finding


def _rule_finding_to_risk(row: Dict[str, Any], image_name: str, facts: Dict[str, Any]) -> RiskFinding:
    finding = RiskFinding.from_dict({
        **row,
        "source_image": image_name,
        "rule_ids": row.get("matched_rule_ids") or [row.get("rule_id", "")],
    })
    finding.rule_id = row.get("rule_id", "")
    finding.evidence_chain = row.get("evidence_chain", [])
    finding.rule_status = row.get("status", "uncertain")
    finding.rule_facts = facts
    finding.arbitration = row.get("arbitration", {})
    return finding



def _frame_signature(path: Path, size: int = 16):
    """把帧压成 size×size 灰度像素列表；没有 Pillow 时返回 None。"""
    try:
        from PIL import Image

        with Image.open(path) as img:
            gray = img.convert("L").resize((size, size))
            # 用字节序列而不是 getdata()：后者在 Pillow 14 会被移除
            return list(gray.tobytes())
    except Exception:  # noqa: BLE001
        return None


def _scene_diff(a, b) -> float:
    """两张缩略灰度图的平均绝对差（0~255）。"""
    if not a or not b or len(a) != len(b):
        return 255.0
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def _cluster_frames(digests, signatures, threshold: float = 2.5):
    """把「重复或几乎相同」的帧归到同一个画面簇，返回（每帧簇号, 簇数）。

    阈值 2.5（16×16 灰度平均绝对差）是经验值：同一画面重复编码/轻微压缩噪声
    一般在 1 以内会被合并；真正的场景切换远大于该值。
    """
    ids = []
    reps = []  # [(digest, signature)]
    for idx, digest in enumerate(digests):
        sig = signatures[idx] if idx < len(signatures) else None
        assigned = None
        for cluster, (rep_digest, rep_sig) in enumerate(reps):
            if digest and rep_digest and digest == rep_digest:
                assigned = cluster
                break
            if sig is not None and rep_sig is not None and _scene_diff(sig, rep_sig) <= threshold:
                assigned = cluster
                break
        if assigned is None:
            reps.append((digest, sig))
            assigned = len(reps) - 1
        ids.append(assigned)
    return ids, len(reps)


def _fmt_counter(counter: Dict[str, int]) -> str:
    if not counter:
        return "无"
    return "，".join(f"{k} {v}" for k, v in sorted(counter.items()))


def _file_digest(path: Path) -> str:
    """帧文件的内容摘要：用来识别「重复画面」。

    读不到文件时返回空串，调用方会退回按帧序号统计（与旧行为一致）。
    """
    try:
        import hashlib

        hasher = hashlib.md5()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                hasher.update(chunk)
        return hasher.hexdigest()
    except OSError:
        return ""


def _atomic_write_text(path: Path, text: str) -> None:
    """原子写文本：同目录 mkstemp → flush/fsync → os.replace；异常清 temp。"""
    path = Path(path)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _join(a: str, b: str) -> str:
    parts = [p for p in [str(a).strip(), str(b).strip()] if p]
    return "；".join(parts)
