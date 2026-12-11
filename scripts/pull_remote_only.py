"""把远程独有的 2 个文件拉回本地，让本地成为远程的严格超集。

这 2 个是 2026-10-23「84 样本两路数据集与真实模型三组对比实验」的报告
（策略 v0.2 时代的消融：完整系统 / 关闭证据复核 Agent / 关闭 Agent 自主工具调用）。
CCYX 分支后来把它们改名挪走了，main 里留着旧路径的副本，本地反而没有。
内容有独立价值（记录了 v0.2 时期三组消融的完整指标），拉回来比删远程更合适。
"""

import json
import os
import urllib.parse
import urllib.request

TOKEN = os.environ["GH_SYNC_TOKEN"]
REPO = "mztkj02/lab-safety-agent-v0.1"
API = "https://api.github.com"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TARGETS = [
    "reports/experiments/ablation/ablation_comparison.json",
    "reports/experiments/ablation/ablation_comparison.md",
]


def fetch(rel):
    headers = {
        "User-Agent": "pull-remote/1.0",
        "Accept": "application/vnd.github.raw",
        "Authorization": "Bearer " + TOKEN,
    }
    url = f"{API}/repos/{REPO}/contents/{urllib.parse.quote(rel)}"
    request = urllib.request.Request(url, headers=headers)
    with OPENER.open(request, timeout=120) as response:
        return response.read()


def main():
    for rel in TARGETS:
        content = fetch(rel)
        dest = os.path.join(ROOT, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as handle:
            handle.write(content)
        print(f"  {len(content):>7,} B  {rel}")
    print(f"\n已拉回 {len(TARGETS)} 个文件到本地")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
