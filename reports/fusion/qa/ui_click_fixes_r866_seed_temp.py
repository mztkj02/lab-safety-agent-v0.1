"""r866 browser verification: seed an isolated temp project root (mock mode, fake key).

Never touches the live project root. Usage: python ui_click_fixes_r866_seed_temp.py <root>
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

root = Path(sys.argv[1]).resolve()

# 1) mock mode: no real API key in the temp copy (never print key values).
llm_cfg = root / "configs" / "llm_config.json"
if llm_cfg.is_file():
    try:
        cfg = json.loads(llm_cfg.read_text(encoding="utf-8-sig"))
    except Exception:
        cfg = {}
    cfg["api_key"] = ""
    cfg["api_key_env"] = ""
    cfg.pop("override_env", None)
    llm_cfg.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

# 2) seed exactly one "latest" report whose report_id already contains sample_id
#    (as produced by current runs) so the P3 download filename can be verified.
sample_id = "synth_ppe_missing_01"
report_id = "20261221_130000_123456_" + sample_id
old = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\sessions\20261211_103051_synth_ppe_missing_01")
session = root / "reports" / "sessions" / report_id
session.mkdir(parents=True, exist_ok=True)
data = json.loads((old / f"{sample_id}_report.json").read_text(encoding="utf-8"))
data["report_id"] = report_id
data["generated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
data["input_path"] = "reports/uploads/20261211_103051/synth_ppe_missing_01.jpg"
(session / f"{sample_id}_report.json").write_text(
    json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
(session / f"{sample_id}_report.md").write_text(
    f"# 安全分析报告：{sample_id}\n\n- 报告 ID：{report_id}\n- r866 browser verification seed\n",
    encoding="utf-8",
)
print("seeded", report_id)
