"""r877：从 configs/ux_copy_r875.json 生成 UI 内嵌的 UX 文案快照并写回 ui/index.html。

为什么内嵌：首屏「三步开始 / 诚实边界 / 人话错误」必须离线（file:// 或后端断开）也能显示；
UX_COPY 是 ux_copy JSON 的紧凑快照（只取界面用到的字段），单一文案源仍是 configs/ux_copy_r875.json。

用法（在仓库根目录）：
    .venv\\Scripts\\python.exe reports\\fusion\\qa\\ui_frontdoor_r877_embed_ux.py
幂等：重复运行结果不变。改完 ux_copy 后重跑本脚本即可同步 UI。

注意：tests/test_gui.py::test_gui_script_has_balanced_braces 会对第一个 <script> 做朴素 { } ( ) 计数，
所以字符串值里的 ASCII 圆括号/花括号统一替换成全角（不影响中文阅读）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "configs" / "ux_copy_r875.json"
HTML_PATH = ROOT / "ui" / "index.html"
BLOCK_START = "/* r877：人话文案快照"

# 「它会出错吗」面板：挑 6 条带实测数字的失效场景。
FAILURE_IDS = [
    "crowded_shelf_small_bottles",
    "reflective_transparent_glass",
    "occlusion",
    "low_resolution_blur_far_shot",
    "fast_motion_video",
    "demo_mode_no_key",
]

# ux_copy 里没有、但界面必须翻译的本地错误（Key 守卫 / 离线 / 未预期异常）。
EXTRA_ERRORS = {
    "missing_key": {
        "label": "还没填密钥",
        "reason": "这个接口需要 Key，但当前没有可用的 Key。",
        "action": "去「模型设置」把 Key 贴进 API Key 框，再点「测试连接」。",
    },
    "key_change_guard": {
        "label": "换了接口地址",
        "reason": "换了接口地址却沿用了旧 Key，程序拒绝把旧 Key 发到新地址。",
        "action": "在新地址那一栏重新贴一次 Key，再点「测试连接」。",
    },
    "bad_request": {
        "label": "请求内容不对",
        "reason": "参数或文件不合规，服务端没有受理这次请求。",
        "action": "换一张 jpg/png 图片重试；持续失败就重启本地服务再看提示。",
    },
    "internal": {
        "label": "系统内部出错",
        "reason": "分析流程里出现了未预期的异常，这次没有产出结果。",
        "action": "先重试一次；反复失败请把这一条截图发给维护者（详细堆栈只在日志里）。",
    },
    "offline": {
        "label": "连不上本地服务",
        "reason": "页面连不到本机后端，可能服务没启动或端口变了。",
        "action": "重新运行 python src/main.py serve 后刷新页面。",
    },
}


def sanitize(value):
    """把字符串里的 ASCII ( ) { } 换成全角，保证主脚本朴素括号计数不失衡。"""
    if isinstance(value, str):
        return (value.replace("(", "（").replace(")", "）")
                     .replace("{", "｛").replace("}", "｝"))
    if isinstance(value, list):
        return [sanitize(v) for v in value]
    if isinstance(value, dict):
        return {k: sanitize(v) for k, v in value.items()}
    return value


def build_block() -> str:
    raw = json.loads(SRC.read_text(encoding="utf-8"))

    risk_types = {}
    for key, card in raw["risk_types"].items():
        risk_types[key] = {
            "name": card.get("name_zh") or card.get("name") or key,
            "one_liner": card.get("one_liner", ""),
            "fixes": (card.get("fixes") or [])[:4],
            "review_level": card.get("review_level", ""),
            "report_level": card.get("report_level", ""),
            "coverage": card.get("coverage", ""),
        }

    modes = {m["id"]: m for m in raw["failure_modes"]}
    failure_modes = [
        {
            "scene": modes[i]["scene"],
            "why": modes[i]["why"],
            "evidence": modes[i]["evidence"],
            "todo": modes[i]["what_to_do"],
        }
        for i in FAILURE_IDS
    ]

    errors = {k: v for k, v in raw["errors"].items()}
    errors.update(EXTRA_ERRORS)

    recs = [
        {
            "tier": r["tier"],
            "tier_label": r["tier_label"],
            "model_name": r["model_name"],
            "cost": r["cost"],
            "ap50": (r.get("measured") or {}).get("bbox_ap50"),
            "note": (r.get("measured") or {}).get("note", ""),
            "best_for": r.get("best_for", ""),
        }
        for r in raw["model_recommendations"]
    ]

    hon = raw["honesty"]
    data = sanitize({
        "risk_types": risk_types,
        "failure_modes": failure_modes,
        "honesty": {
            "badge": hon["badge"],
            "status": hon["status"],
            "one_line": hon["one_line_disclaimer"],
            "short_lines": hon["short_lines"],
            "must_stop": hon["must_stop_and_ask"],
            "must_stop_action": hon["must_stop_action"],
        },
        "errors": errors,
        "model_recommendations": recs,
        "model_caveat": raw["model_accuracy_caveat"],
        "model_verdict": raw["model_verdict_line"],
        "onboarding": {
            "title": raw["onboarding"]["title"],
            "steps": raw["onboarding"]["steps"],
            "sample_check_hint": raw["onboarding"]["sample_check_hint"],
        },
        "severity_labels": raw["severity_labels"],
        "status_labels": raw["status_labels"],
    })

    body = json.dumps(data, ensure_ascii=False, indent=1)
    return (
        f"{BLOCK_START}，源文件 configs/ux_copy_r875.json（由 reports/fusion/qa/ui_frontdoor_r877_embed_ux.py 生成，别手改）。\n"
        "   内嵌是为了离线/断网时首屏也能显示诚实边界与人话错误。 */\n"
        f"const UX_COPY = {body};\n"
    )


def apply_block(html: str, block: str) -> str:
    marker = "/*__UX_COPY_INJECT__*/"
    if marker in html:
        return html.replace(marker, block.rstrip("\n"))
    start = html.index(BLOCK_START)
    head = html[:start]
    rest = html[start:]
    # 块以 "\n};\n" 结束（顶层 const 字面量收尾）。
    end = rest.index("\n};\n") + len("\n};\n")
    return head + block + rest[end:]


def main() -> None:
    html = HTML_PATH.read_text(encoding="utf-8")
    block = build_block()
    new_html = apply_block(html, block)
    if new_html != html:
        HTML_PATH.write_text(new_html, encoding="utf-8")
    script = re.search(r"<script>(.*?)</script>", new_html, re.S).group(1)
    assert script.count("{") == script.count("}"), "主脚本花括号不平衡，检查 UX_COPY 文案里的 ASCII 花括号"
    assert script.count("(") == script.count(")"), "主脚本圆括号不平衡，检查 UX_COPY 文案里的 ASCII 圆括号"
    print(f"UX_COPY block: {len(block)} chars; ui/index.html {'updated' if new_html != html else 'unchanged'}")


if __name__ == "__main__":
    main()
