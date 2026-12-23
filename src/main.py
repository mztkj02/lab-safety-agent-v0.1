"""命令行入口。

无论从哪个目录调用都不会因 sys.path 问题失败。
"""

import argparse
import json
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SRC_DIR.parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from evaluate import (  # noqa: E402
    evaluate_run,
    load_costs,
    load_labels,
    load_predictions,
    render_console,
    render_markdown,
)
from llm import describe_backend, get_llm  # noqa: E402
from pipeline import SafetyAnalysisPipeline  # noqa: E402
from continuous_learning import CorrectionStore  # noqa: E402
from lab_memory import LabInventory
from reagent_rules import check_incompatibility, load_rules as load_compat_rules
from reagent_rules import render_markdown as render_compat_markdown
from reagent_rules import render_console as render_compat_console
from self_evolution import (  # noqa: E402
    analyze_cases,
    list_versions,
    promote_strategy,
    propose_strategy_version,
    record_feedback,
)

CURRENT_STRATEGY = PROJECT_ROOT / "configs" / "strategy_current.json"
CORRECTION_STORE = PROJECT_ROOT / "memory" / "yolo_corrections.json"


# ------------------------------------------------------------------ 子命令


def cmd_analyze(args) -> None:
    ablation = {}
    if args.no_rules:
        ablation["use_rules"] = False
    if args.no_memory:
        ablation["use_memory"] = False
    if args.no_review:
        ablation["use_review_agent"] = False
    if args.no_agent_tools:
        ablation["use_agent_tools"] = False

    pipeline = SafetyAnalysisPipeline(
        PROJECT_ROOT,
        CURRENT_STRATEGY,
        force_mock=args.mock,
        ablation=ablation or None,
        max_video_frames=args.max_frames,
        analysis_mode=args.mode,
    )
    out_dir = Path(args.out_dir) if args.out_dir else PROJECT_ROOT / "reports"
    report = pipeline.analyze(Path(args.input), args.scenario, out_dir)

    s = report.summary()
    print(f"系统形态：{report.analysis_mode}｜模式：{report.mode}｜策略：{report.strategy_version}｜帧数：{report.frame_count}")
    print(f"风险条目：{s['total']}（高风险 {s['high_risk']}，需人工优先复核 {s['needs_human_review']}）")
    print(f"状态：{s['by_status']}｜Agent 分歧：{s['conflict_count']} 处")
    print(f"成本：模型调用 {report.model_calls} 次｜工具调用 {report.tool_calls} 次｜耗时 {report.duration_ms} ms")
    print(f"报告：{out_dir / (report.sample_id + '_report.md')}")
    if report.mode == "mock":
        print("注意：当前为模拟模式，结果不可作为真实识别结论。")


def cmd_feedback(args) -> None:
    memory_path = record_feedback(
        PROJECT_ROOT,
        Path(args.report),
        args.original_risk_type,
        args.correct_risk_type,
        args.correct_severity,
        args.note,
        reviewer=args.reviewer or "",
    )
    print(f"纠错案例已写入：{memory_path}")

    # 纠错同时进跨模型数据集，换 Agent 也能继承这条经验
    try:
        import experience_dataset as _ds  # noqa: PLC0415

        ds_info = _ds.record_correction(PROJECT_ROOT)
        print(f"数据集已同步：纠错 {ds_info['corrections']} 条，教训 {ds_info['lessons']} 条")
    except Exception as err:  # noqa: BLE001 - 数据集同步失败不该阻塞纠错主流程
        print(f"数据集同步失败（纠错案例已保存，可稍后跑 dataset --sync 补上）：{err}")

    analysis = analyze_cases(PROJECT_ROOT)
    print(f"案例聚合：共 {analysis['total_cases']} 条，误报 {analysis['false_positive_count']} 条，"
          f"重复误判模式 {len(analysis['confusion_pairs'])} 组")

    version_path = propose_strategy_version(
        PROJECT_ROOT, CURRENT_STRATEGY, args.note, llm=get_llm(force_mock=args.mock)
    )
    draft = json.loads(version_path.read_text(encoding="utf-8"))
    latest = (draft.get("change_log") or [{}])[-1]
    print(f"新策略草案已生成：{version_path}")
    print(f"提案来源：{latest.get('proposal_source')}")
    for change in latest.get("changes", []):
        print(f"  - {change}")
    print(f"确认无误后执行：python src/main.py promote --version {draft.get('version')} "
          f"--approved-by <你的姓名>")


def cmd_correct(args) -> None:
    """记录一条 YOLO 标签纠错，默认 pending，不立即影响识别。"""
    store = CorrectionStore(Path(args.store))
    aliases = [a.strip() for a in (args.aliases or "").replace("，", ",").split(",") if a.strip()]
    record = store.record(
        args.image,
        args.original_label,
        args.corrected_label,
        args.bbox,
        reviewer=args.reviewer or "",
        aliases=aliases,
    )
    print(f"纠错已记录：{record.correction_id}（{record.status}）")
    print(f"文件：{store.path}")
    print(f"人工确认后执行：python src/main.py approve-correction --id {record.correction_id} "
          f"--reviewer <确认人> --store {store.path}")


def cmd_approve_correction(args) -> None:
    store = CorrectionStore(Path(args.store))
    record = store.approve(args.id, args.reviewer)
    print(f"已确认纠错：{record.correction_id}（{record.original_label} -> {record.corrected_label}）")
    print(f"确认人：{record.reviewer}｜文件：{store.path}")


def cmd_list_corrections(args) -> None:
    store = CorrectionStore(Path(args.store))
    records = store.records(args.status)
    if not records:
        print("没有符合条件的 YOLO 纠错记录。")
        return
    print(f"YOLO 纠错记录共 {len(records)} 条：")
    for record in records:
        print(f"- {record.correction_id}｜{record.status}｜{record.original_label} -> "
              f"{record.corrected_label}｜reviewer={record.reviewer or '-'}｜{record.image_path}")


def cmd_review_queue(args) -> None:
    path = Path(args.path)
    if not path.exists():
        print("复核队列为空或尚未生成。")
        return
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(row, dict):
            # 合法 JSON 但不是对象（123 / [] / null）= 坏行，不能让 .get 崩整条命令。
            continue
        if args.reason and row.get("reason") != args.reason:
            continue
        rows.append(row)
    if not rows:
        print("没有符合条件的待复核检测。")
        return
    print(f"待复核检测共 {len(rows)} 条：")
    for row in rows[: args.limit]:
        print(f"- {row.get('timestamp', '')}｜{row.get('label')} {row.get('confidence')}｜"
              f"{row.get('reason')}｜{row.get('image_path')}")


def cmd_promote(args) -> None:
    target = promote_strategy(
        PROJECT_ROOT, args.version,
        approved_by=getattr(args, "approved_by", "") or "",
        note="CLI 人工确认后晋升",
        force=bool(getattr(args, "force", False)),
    )
    print(f"已晋升为当前生效策略：{target}")


def cmd_rollback(args) -> None:
    from self_evolution import rollback_strategy

    target = rollback_strategy(
        PROJECT_ROOT, args.version,
        approved_by=getattr(args, "approved_by", "") or "rollback",
    )
    print(f"已回滚到 {args.version}（配置 + 规则库一起回退）：{target}")


def cmd_versions(args) -> None:
    versions = list_versions(PROJECT_ROOT)
    current = json.loads(CURRENT_STRATEGY.read_text(encoding="utf-8")).get("version")
    print(f"当前生效版本：{current}")
    for v in versions:
        mark = " <- current" if v == current else ""
        print(f"  {v}{mark}")


def cmd_kb(args) -> None:
    """知识库：构建 / 查看。换 Agent 时直接读它，不用重新训练。"""
    from knowledge_base import KnowledgeBase, build

    if args.build:
        info = build(PROJECT_ROOT)
        print("知识库已重建：knowledge/lab_kb.sqlite + knowledge/lab_kb.json")
        print(f"  标注 {info['meta']['counts']['labels']} 条｜登记试剂 "
              f"{info['meta']['counts']['inventory']} 条｜规则 {info['meta']['counts']['rules']} 条")
        return
    kb = KnowledgeBase(PROJECT_ROOT)
    kb.ensure_built()
    print(kb.describe())
    vision = kb.data.get("vision_model") or {}
    if vision:
        print(f"- 轻量视觉先验：测试集准确率 {vision.get('test_accuracy')}｜"
              f"macro F1 {vision.get('test_macro_f1')}｜多数类基线 {vision.get('majority_baseline_accuracy')}"
              f"｜可单独判定：{vision.get('usable_as_standalone_detector')}")
    print(f"- 文件：knowledge/lab_kb.sqlite、knowledge/lab_kb.json（schema "
          f"{kb.data.get('meta', {}).get('schema_version')}）")


def cmd_annotate(args) -> None:
    """人工登记一条试剂/物品：登记后长期有效，之后的分析都会带上它。"""
    inventory = LabInventory(PROJECT_ROOT / "memory" / "lab_inventory.json")
    aliases = [a for a in (args.aliases or "").replace("，", ",").split(",") if a.strip()]
    item = inventory.upsert(
        args.name,
        aliases=aliases,
        hazard_class=args.hazard,
        state=args.state,
        container=args.container or "",
        storage=args.storage or "",
        hazard=args.note or "",
        risk_types=[r for r in (args.risk_type or "").split(",") if r.strip()] or None,
        annotated_by=args.by or "",
        notes=args.note or "",
    )
    print(f"已登记：{item['name']}（{item['hazard_class']}，{item['state']}）")
    if item.get("storage"):
        print(f"  存放位置：{item['storage']}")
    if item.get("aliases"):
        print(f"  别名：{'、'.join(item['aliases'])}")
    rules = load_compat_rules()
    warnings = check_incompatibility(inventory.items(), rules)
    mine = [w for w in warnings if item["name"] in w["items"]]
    if mine:
        print("\n这次登记触发了新的相容性提醒：")
        for w in mine:
            print(f"  [{w['severity']}] {' + '.join(w['items'])}：{w['consequence']}")
    print(f"\n登记表共 {len(inventory.items())} 条，文件：memory/lab_inventory.json")


def cmd_inventory(args) -> None:
    inventory = LabInventory(PROJECT_ROOT / "memory" / "lab_inventory.json")
    items = inventory.items()
    if not items:
        print("登记表还是空的。用 python src/main.py annotate --name 乙醇 --hazard flammable 添加。")
        return
    print(f"实验室试剂/物品登记表（{len(items)} 条）")
    for item in items:
        loc = f"｜{item['storage']}" if item.get("storage") else ""
        print(f"  - {item['name']}	{item['state']}	{item['hazard_class']}{loc}")
    warnings = check_incompatibility(items, load_compat_rules())
    if warnings:
        print(f"\n相容性提醒 {len(warnings)} 条：")
        for w in warnings:
            cabinet = "（同柜）" if w.get("same_storage") else ""
            print(f"  [{w['severity']}]{cabinet} {' + '.join(w['items'])}：{w['consequence']}")


def cmd_compat(args) -> None:
    """只做相容性检查，不跑识别——给安全委员查柜子用。"""
    inventory = LabInventory(PROJECT_ROOT / "memory" / "lab_inventory.json")
    warnings = check_incompatibility(inventory.items(), load_compat_rules())
    if not warnings:
        print("登记表里没有发现已知的不相容组合（不代表绝对安全）。")
        return
    print(render_compat_console(warnings))
    if args.out_md:
        Path(args.out_md).write_text(render_compat_markdown(warnings), encoding="utf-8")
        print(f"\n已写入 {args.out_md}")



def cmd_dataset(args) -> None:
    """跨模型经验数据集：构建 / 查看 / 增量同步 / 评测。

    存在的理由：策略版本是绑在提示词上的，换一个 Agent 就读不懂；
    数据集是模型无关的，任何模型拿到 experience_prompt.md 都能继承历史纠错。
    """
    import experience_dataset as ds

    if args.build:
        info = ds.build(PROJECT_ROOT)
        print(ds.summary(PROJECT_ROOT))
        return
    if args.sync:
        info = ds.record_correction(PROJECT_ROOT)
        print(f"已把最新纠错同步进数据集：纠错 {info['corrections']} 条，"
              f"教训 {info['lessons']} 条")
        return
    if args.eval:
        import experience_eval as ev

        argv = ["--models", args.models or "all"]
        if args.limit:
            argv += ["--limit", str(args.limit)]
        if args.modes:
            argv += ["--modes", args.modes]
        argv += ["--concurrency", str(args.concurrency)]
        raise SystemExit(ev.main(argv))
    if args.external:
        # 用外部图片测「经验包是否让不同模型更趋一致」。
        # 与 --eval 的区别：外部图没有可靠金标准，所以不测准确率，只测跨模型一致性（Fleiss' κ）。
        # 这不是退而求其次——「换 Agent 也能继承经验」的可观测推论本来就是「判断趋于一致」。
        import external_agreement as ea

        argv = ["--models", args.models or "all"]
        if args.limit:
            argv += ["--limit", str(args.limit)]
        argv += ["--concurrency", str(args.concurrency)]
        raise SystemExit(ea.main(argv))
    print(ds.summary(PROJECT_ROOT))


def cmd_evaluate(args) -> None:
    labels = load_labels(Path(args.labels))
    # R3-REP-03：--names 校验与 evaluate.py 的独立入口一致（否则重名静默覆盖 out-json）
    if args.names is not None:
        names = [name.strip() for name in args.names.split(",")]
        if len(names) != len(args.reports):
            raise SystemExit("--names 的数量必须与 --reports 相同")
        if any(not name for name in names):
            raise SystemExit("--names 中不能有空名称")
        if len(set(names)) != len(names):
            raise SystemExit("--names 不能有重复名称（会覆盖 out-json 中的结果）")
    else:
        names = [Path(r).name for r in args.reports]
        if len(set(names)) != len(names):
            raise SystemExit("多个 --reports 目录同名，请用 --names 指定唯一实验组名称")
    runs = []
    for idx, reports in enumerate(args.reports):
        reports_dir = Path(reports)
        name = names[idx]
        predictions = load_predictions(reports_dir)
        runs.append((name, reports_dir, evaluate_run(labels, predictions, load_costs(reports_dir))))
    print(render_console(runs))
    if args.out_json:
        payload = {name: metrics for name, _, metrics in runs}
        Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"指标已写入 {args.out_json}")
    if args.out_md:
        Path(args.out_md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_md).write_text(render_markdown(runs), encoding="utf-8")
        print(f"对比表已写入 {args.out_md}")


def cmd_status(args) -> None:
    backend = describe_backend()
    print("=== 运行环境 ===")
    print(f"  模型模式：{backend['mode']}")
    print(f"  接口地址：{backend['base_url']}")
    print(f"  模型名称：{backend['model']}")
    print(f"  API Key：{'已配置' if backend['has_api_key'] else '未配置（将使用模拟模式）'}")
    try:
        import cv2  # noqa: F401
        print("  视频支持：已安装 opencv-python")
    except Exception:
        print("  视频支持：未安装 opencv-python（视频输入不可用）")
    print("=== 项目状态 ===")
    cases = analyze_cases(PROJECT_ROOT)
    print(f"  纠错案例：{cases['total_cases']} 条（误报 {cases['false_positive_count']} 条）")
    print(f"  策略版本：{', '.join(list_versions(PROJECT_ROOT)) or '无'}")
    inventory = LabInventory(PROJECT_ROOT / "memory" / "lab_inventory.json")
    items = inventory.items()
    warnings = check_incompatibility(items, load_compat_rules())
    high = sum(1 for w in warnings if w.get("severity") == "high")
    print(f"  试剂登记：{len(items)} 条｜相容性提醒 {len(warnings)} 条（高风险 {high} 条）")


def cmd_serve(args) -> None:
    sys.path.insert(0, str(PROJECT_ROOT))
    from app.server import create_app  # noqa: PLC0415

    import os
    local_unlock = os.environ.pop("LABSCOPE_LOCAL_UNLOCK", "") == "1"
    if local_unlock:
        import socket
        import webbrowser
        from http.client import HTTPConnection
        from werkzeug.serving import make_server
        from secret_store_r896 import prepare_local_vault

        host = "127.0.0.1"
        url = f"http://{host}:{args.port}/"
        with socket.socket() as probe:
            probe.settimeout(0.5)
            busy = probe.connect_ex((host, args.port)) == 0
        if busy:
            conn = HTTPConnection(host, args.port, timeout=5)
            try:
                conn.request("GET", "/api/status")
                status = json.loads(conn.getresponse().read(1048576))
                if not {"backend", "strategy", "local_weights"}.issubset(status):
                    raise ValueError
            except (OSError, ValueError, TypeError):
                raise SystemExit(f"端口 {args.port} 已被占用或服务未响应，请检查后重新启动。")
            finally:
                conn.close()
            webbrowser.open(url)
            return
        prepare_local_vault(PROJECT_ROOT)
        app = create_app(PROJECT_ROOT)
        with make_server(host, args.port, app, threaded=True) as server:
            print(f"LabScope {url}  请最小化此窗口，关闭会停止服务。", flush=True)
            webbrowser.open(url)
            server.serve_forever()
        return
    app = create_app(PROJECT_ROOT)
    print(f"启动服务：http://{args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=args.debug)


# ------------------------------------------------------------------ 解析器


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="safety-agent",
        description="实验室危险场景识别与自进化 Agent 原型",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("analyze", help="分析图片或视频")
    p.add_argument("--input", required=True, help="图片或视频路径")
    p.add_argument("--scenario", default="chemistry_lab", help="场景名称")
    p.add_argument("--mock", action="store_true", help="强制使用模拟模式")
    p.add_argument("--mode", default="multi_agent", choices=["multi_agent", "baseline"],
                   help="multi_agent=多 Agent 协作（默认）；baseline=基础对照系统（单模型直出）")
    p.add_argument("--out-dir", default=None, help="报告输出目录")
    p.add_argument("--max-frames", type=int, default=4, help="视频最多抽帧数")
    p.add_argument("--no-rules", action="store_true", help="消融：关闭规则检索")
    p.add_argument("--no-memory", action="store_true", help="消融：关闭案例记忆")
    p.add_argument("--no-review", action="store_true", help="消融：关闭证据复核 Agent")
    p.add_argument("--no-agent-tools", action="store_true", help="消融：关闭 Agent 自主工具调用")
    p.set_defaults(func=cmd_analyze)

    p = sub.add_parser("feedback", help="记录人工纠错并生成策略草案")
    p.add_argument("--report", required=True, help="分析报告 JSON 路径")
    p.add_argument("--original-risk-type", required=True, help="系统原始风险类型")
    p.add_argument("--correct-risk-type", default=None, help="人工修正后的风险类型（填 normal 表示应为正常）")
    p.add_argument("--correct-severity", default=None, help="人工修正后的风险等级")
    p.add_argument("--note", required=True, help="纠错说明")
    p.add_argument("--reviewer", default=None, help="纠错人")
    p.add_argument("--mock", action="store_true", help="不调用模型，使用确定性规则提案")
    p.set_defaults(func=cmd_feedback)

    p = sub.add_parser("correct", help="记录一条 YOLO 标签纠错（pending，不立即生效）")
    p.add_argument("--image", required=True, help="纠错图片路径")
    p.add_argument("--original-label", required=True, help="系统原标签")
    p.add_argument("--corrected-label", required=True, help="人工修正标签")
    p.add_argument("--bbox", required=True, nargs=4, type=float, metavar=("X1", "Y1", "X2", "Y2"),
                   help="像素坐标 x1 y1 x2 y2")
    p.add_argument("--aliases", default="", help="逗号分隔别名")
    p.add_argument("--reviewer", default="", help="提交人")
    p.add_argument("--store", type=Path, default=CORRECTION_STORE, help="纠错记录 JSON")
    p.set_defaults(func=cmd_correct)

    p = sub.add_parser("approve-correction", help="人工确认一条 YOLO 纠错")
    p.add_argument("--id", required=True, help="correction_id")
    p.add_argument("--reviewer", required=True, help="确认人姓名")
    p.add_argument("--store", type=Path, default=CORRECTION_STORE, help="纠错记录 JSON")
    p.set_defaults(func=cmd_approve_correction)

    p = sub.add_parser("list-corrections", help="查看 YOLO 纠错记录")
    p.add_argument("--status", choices=["pending", "approved", "rejected"], default=None)
    p.add_argument("--store", type=Path, default=CORRECTION_STORE, help="纠错记录 JSON")
    p.set_defaults(func=cmd_list_corrections)

    p = sub.add_parser("review-queue", help="查看 YOLO 低置信度/冲突复核队列")
    p.add_argument("--path", type=Path, default=PROJECT_ROOT / "reports" / "review_queue.jsonl")
    p.add_argument("--reason", default="", help="按原因过滤，如 below_threshold")
    p.add_argument("--limit", type=int, default=50)
    p.set_defaults(func=cmd_review_queue)

    p = sub.add_parser("promote", help="把草案晋升为当前生效策略")
    p.add_argument("--version", required=True, help="例如 v0.2")
    p.add_argument("--approved-by", required=True,
                   help="确认人姓名（写入 change_log，课程要求“经组员确认”，必填）")
    p.add_argument("--force", action="store_true",
                   help="闸门拒绝的草案仍要晋升（会记入 change_log 的 gate_override）")
    p.set_defaults(func=cmd_promote)

    p = sub.add_parser("rollback", help="回退策略版本")
    p.add_argument("--version", required=True, help="例如 v0.1")
    p.add_argument("--approved-by", default="", help="操作人姓名")
    p.set_defaults(func=cmd_rollback)

    p = sub.add_parser("kb", help="知识库：构建/查看（Agent 无关，换模型不用重训）")
    p.add_argument("--build", action="store_true", help="从标注/登记表/规则/视觉先验重建知识库")
    p.set_defaults(func=cmd_kb)

    p = sub.add_parser("annotate", help="人工登记一条试剂/物品（长期记忆）")
    p.add_argument("--name", required=True, help="名称，如 丙酮")
    p.add_argument("--hazard", default="inert",
                   choices=["flammable", "oxidizer", "acid", "base", "toxic",
                            "corrosive", "water_reactive", "organic", "inert"],
                   help="危害类别（用于相容性检查）")
    p.add_argument("--state", default="liquid", choices=["liquid", "solid", "gas", "unknown"])
    p.add_argument("--storage", default="", help="存放位置，如 试剂柜A-1")
    p.add_argument("--container", default="", help="容器，如 棕色玻璃瓶")
    p.add_argument("--aliases", default="", help="别名，逗号分隔，如 酒精,ethanol")
    p.add_argument("--risk-type", default="", help="关联的风险类型，逗号分隔（默认按危害类别推断）")
    p.add_argument("--note", default="", help="备注，如 易燃闪点13℃")
    p.add_argument("--by", default="", help="登记人姓名")
    p.set_defaults(func=cmd_annotate)

    p = sub.add_parser("inventory", help="查看试剂/物品登记表与相容性提醒")
    p.set_defaults(func=cmd_inventory)

    p = sub.add_parser("compat", help="只查试剂相容性（不跑识别）")
    p.add_argument("--out-md", default="", help="把结果写成 Markdown")
    p.set_defaults(func=cmd_compat)

    p = sub.add_parser("versions", help="列出所有策略版本")
    p.set_defaults(func=cmd_versions)

    p = sub.add_parser("dataset", help="跨模型经验数据集：构建/同步/评测（换 Agent 不用重训）")
    p.add_argument("--build", action="store_true", help="从标注/纠错/规则/登记表重建数据集")
    p.add_argument("--sync", action="store_true", help="只把最新人工纠错同步进数据集")
    p.add_argument("--eval", action="store_true", help="跑跨模型经验继承评测（零样本 vs 带经验包）")
    p.add_argument("--external", action="store_true",
                   help="用外部图片测跨模型一致性（无金标准，只测 κ）")
    p.add_argument("--models", default="", help="评测用的模型，逗号分隔；留空=all")
    p.add_argument("--limit", type=int, default=0, help="评测只跑 N 条（按类别分层抽样）")
    p.add_argument("--modes", default="", help="评测条件：zero_shot,with_exp")
    p.add_argument("--concurrency", type=int, default=4)
    p.set_defaults(func=cmd_dataset)

    p = sub.add_parser("evaluate", help="评测识别结果")
    p.add_argument("--labels", required=True)
    p.add_argument("--reports", required=True, nargs="+")
    p.add_argument("--names", default=None)
    p.add_argument("--out-json", default=None)
    p.add_argument("--out-md", default=None)
    p.set_defaults(func=cmd_evaluate)

    p = sub.add_parser("status", help="查看运行环境与项目状态")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("serve", help="启动本地 Web 演示界面")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--debug", action="store_true")
    p.set_defaults(func=cmd_serve)

    return parser


if __name__ == "__main__":
    parsed = build_parser().parse_args()
    parsed.func(parsed)
