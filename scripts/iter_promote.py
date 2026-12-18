"""把 2026-12-18 自主迭代的规则/提示词/模块变更登记为策略版本 v0.13。

用法：
    python scripts/iter_promote.py                 # 执行晋升（幂等：已晋升则跳过）
    python scripts/iter_promote.py --dry-run       # 只打印将写入的内容

做三件事：
1. 把 configs/strategy_current.json 的 version 从 v0.9-rules-fast 升到 v0.13；
2. 在 change_log 追加一条 active 记录（旧 active 标 superseded），写明诊断、变更、证据；
3. 写入 versions/strategy_v0.13.json 与 versions/rules_v0.13.json（规则库快照，供回滚）。

说明：自动迭代产出的候选版本，approved_by 标注为“待人工验收”，不冒充人工审批。
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "v0.13"


def build_entry(prev: str) -> dict:
    return {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "from": prev,
        "to": VERSION,
        "proposal": "2026-12-18 自主迭代：规则引擎证据门控 + 提示词事实协议 + 风险预测/校准/统计闸门",
        "proposal_source": "agent_iteration_20261218",
        "diagnosis": (
            "基线 test Macro F1 0.321 / 正常样本误报率 0.419 / 漏报 0.186：VLM 把普通玻璃器皿内液体标成"
            "未确认试剂并触发标签/敞口规则；PPE 仅缺护目镜或手套被一律确认；易燃物身份未验证与距离缺失"
            "导致漏报；洒漏反光/门帘/维护场景误报；缺统计闸门与风险概率输出。"
        ),
        "changes": [
            "试剂规则：未确认试剂/样品瓶按容器证据门控，普通器皿不触发；GHS 可见否决；蒸馏水/去离子水敞口豁免；样品瓶仅在标签磨损/污损/缺失时确认；标签被手遮挡降级 uncertain；同画面可读标签文本冲突降级",
            "易燃规则：材质/类别可佐证的可爱物身份回退（纸/纸板/塑料/织物/木）；near_heat+同台面+无隔挡时接受紧邻；加热设备 active 依据火焰/红热/加热丝/指示灯/红绿指示线索并排除否定表述",
            "PPE 规则：场景活动感知（recording_data/microscope/instrument_operation/biosafety_cabinet/cleaning/observing/drinking_eating）与化学操作判定；仅缺手套/仅缺护目镜/仅缺实验服且非化学操作时降级 uncertain",
            "食品规则：LAB_ZONES 增补实验台面/操作台/通风橱/workbench；人物手持等非标准区域回退 scene_zone；食品饮料证据线索补全",
            "洒漏规则：局部液滴/挂滴/冷凝水不构成地面洒漏；门帘/隔断不算通道障碍；维护+警示牌场景按已处置驳回；反光/阴影/纹理证据驳回",
            "感知提示词：普通眼镜≠护目镜；热源用设备名；可燃物/食品/试剂容器/标签遮挡/activity 字段协议；警示牌≠maintenance；门帘不报 obstruction",
            "新增风险预测模块 src/risk_forecast.py（逐类概率+总体等级+驱动因素+处置建议，规则混合兜底）并接入 pipeline 报告 risk_forecast 字段",
            "新增校准与统计检验 src/calibration.py（ECE/MCE/Brier/AURC/风险-覆盖曲线、McNemar 精确检验、配对 bootstrap）",
            "新增自进化 v2 src/evolution_v2.py + scripts/iter_evolve_v2.py（困难样本挖掘 + McNemar/bootstrap 统计闸门）",
            "新增视觉探测 scripts/iter_yolo_probe.py（YOLO TTA/多尺度/分块与 OCR/GHS 量化评估，结论：不改检测器，改提示词）",
        ],
        "evidence": {
            "test_baseline_macro_f1": 0.321,
            "test_baseline_fpr_normal": 0.419,
            "test_baseline_miss": 0.186,
            "test_iter_macro_f1": 0.891,
            "test_iter_fpr_normal": 0.08,
            "test_iter_miss": 0.023,
            "dev_baseline_macro_f1": 0.391,
            "dev_iter_macro_f1": 0.88,
            "mcnemar_p": 0.000519,
            "paired_bootstrap_delta": 0.3256,
            "stability_test_macro_f1_range": [0.859, 0.911],
            "reports": [
                "reports/ITERATION_REPORT.md",
                "reports/iter_baseline_1218/multi",
                "reports/iter_v11_1218/multi",
                "reports/iter_v13_1218/multi",
            ],
        },
        "status": "active",
        "approved_by": "agent_iteration_20261218（待人工验收）",
        "approved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "decision_note": "自动迭代产出的候选版本；需人工验收确认。",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--version", default=VERSION)
    args = parser.parse_args(argv)

    path = ROOT / "configs" / "strategy_current.json"
    cur = json.loads(path.read_text(encoding="utf-8"))
    if cur.get("version") == args.version:
        print(f"已是 {args.version}，跳过")
        return 0
    prev = cur["version"]
    cur["version"] = args.version
    for entry in cur.get("change_log", []):
        if entry.get("status") == "active":
            entry["status"] = "superseded"
    cur.setdefault("change_log", []).append(build_entry(prev))
    text = json.dumps(cur, ensure_ascii=False, indent=2)
    if args.dry_run:
        print(text[:800])
        print("... (dry-run)")
        return 0
    path.write_text(text, encoding="utf-8")
    (ROOT / "versions" / f"strategy_{args.version}.json").write_text(text, encoding="utf-8")
    shutil.copyfile(
        ROOT / "rules" / "lab_safety_rules.json",
        ROOT / "versions" / f"rules_{args.version}.json",
    )
    print(f"promoted {prev} -> {args.version}; change_log={len(cur['change_log'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
