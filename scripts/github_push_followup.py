"""第二次提交：补上遗漏的新脚本，删掉不该入库的中间产物。

第一次 push 用了 base_tree 叠加，所以远程原有的文件会被保留——
`reports/tool_calls.jsonl` 就是这样残留的（它是每次运行都追加的日志）。
另外 `sync_plan.json` / `sync_plan.log` 是这次上传过程产生的中间文件，
`scripts/github_push.py` 是在生成 plan 之后才写的，所以没进第一次的清单。

Git Data API 里删除一个文件 = 在 tree 里给它一个 `sha: null` 的条目。
"""

from __future__ import annotations

import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OWNER = "mztkj02"
REPO = "lab-safety-agent-v0.1"
BRANCH = "main"
API = "https://api.github.com"

# 需要补传的文件（本地存在、远程没有）
ADD = [
    "scripts/github_push.py",
    "scripts/github_push_followup.py",
    "scripts/secret_scan.py",
    "scripts/github_sync_plan.py",
    "scripts/github_sync_summary.py",
    "scripts/resume_download.py",
    "scripts/analyze_ladder.py",
    "scripts/power_analysis.py",
    "scripts/fetch_eval_images.py",
]

# 需要从远程删除的文件（不该入库）
DELETE = [
    "reports/tool_calls.jsonl",   # 运行日志，每次分析都追加
    "sync_plan.json",             # 本次上传的中间产物
    "sync_plan.log",
    "push.log",
]


class GitHub:
    def __init__(self, token: str) -> None:
        self.token = token
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def request(self, method: str, path: str, payload: Any = None) -> Any:
        url = f"{API}{path}"
        body = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(url, data=body, method=method, headers={
            "User-Agent": "lab-safety-agent-sync/1.0",
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        })
        try:
            with self.opener.open(req, timeout=120) as resp:
                raw = resp.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:400]
            raise RuntimeError(f"{method} {path} -> {exc.code}: {detail}") from exc


def main() -> int:
    token = os.environ.get("GH_SYNC_TOKEN", "")
    if not token:
        print("需要环境变量 GH_SYNC_TOKEN", file=sys.stderr)
        return 2
    gh = GitHub(token)

    ref = gh.request("GET", f"/repos/{OWNER}/{REPO}/git/ref/heads/{BRANCH}")
    base_commit_sha = ref["object"]["sha"]
    base_commit = gh.request("GET", f"/repos/{OWNER}/{REPO}/git/commits/{base_commit_sha}")
    base_tree_sha = base_commit["tree"]["sha"]
    print(f"当前 {BRANCH} = {base_commit_sha[:8]}")

    entries: List[dict] = []

    for rel in ADD:
        path = PROJECT_ROOT / rel
        if not path.is_file():
            print(f"  跳过（本地不存在）: {rel}")
            continue
        blob = gh.request("POST", f"/repos/{OWNER}/{REPO}/git/blobs", {
            "content": base64.b64encode(path.read_bytes()).decode("ascii"),
            "encoding": "base64",
        })
        entries.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        print(f"  + {rel}  ({path.stat().st_size:,} B)")

    for rel in DELETE:
        # 删除不走 tree（tree 里 sha:null 的写法对 mode/type 要求很挑剔，
        # 实测 422 Must supply a valid tree.mode / GitRPC::BadObjectState）。
        # 改用 Contents API 单独删，每个文件一次请求，语义清楚。
        pass

    if not entries:
        print("没有需要新增的文件")
    else:
        tree = gh.request("POST", f"/repos/{OWNER}/{REPO}/git/trees", {
            "base_tree": base_tree_sha,
            "tree": entries,
        })
        commit = gh.request("POST", f"/repos/{OWNER}/{REPO}/git/commits", {
            "message": (
                "补充上传脚本（无 git 环境下用 Git Data API 推送的整套工具）\n\n"
                "github_push.py：建 blob → 一次建 tree → 建 commit → 移动 ref，\n"
                "1000+ 文件只产生 1 个 commit，效果等同 git push。\n"
                "secret_scan.py：上传前扫描密钥，防止 .env 里的 Key 混进公开仓库。\n"
                "github_sync_plan.py / github_sync_summary.py：本地与远程逐文件比对\n"
                "（用 git blob SHA-1 精确判断内容是否相同，不需要下载）。\n"
                "analyze_ladder.py：经验阶梯相邻步 McNemar 检验。\n"
                "power_analysis.py：McNemar 最小可检出效应与功效分析。\n"
                "fetch_eval_images.py：从 Wikimedia 拉外部评测图（带 UA 与缩略图尺寸约束）。\n"
                "resume_download.py：断点续传下载器。"
            ),
            "tree": tree["sha"],
            "parents": [base_commit_sha],
        })
        gh.request("PATCH", f"/repos/{OWNER}/{REPO}/git/refs/heads/{BRANCH}",
                   {"sha": commit["sha"], "force": False})
        print(f"\n✅ commit = {commit['sha']}")
        print(f"   https://github.com/{OWNER}/{REPO}/commit/{commit['sha']}")

    # 删除用 Contents API：GET 拿当前 sha，DELETE 带上它
    for rel in DELETE:
        try:
            cur = gh.request("GET", f"/repos/{OWNER}/{REPO}/contents/{rel}?ref={BRANCH}")
            sha = cur["sha"]
            gh.request("DELETE", f"/repos/{OWNER}/{REPO}/contents/{rel}", {
                "message": f"删除 {rel}（不应入库的运行产物/中间文件）",
                "sha": sha,
                "branch": BRANCH,
            })
            print(f"  - 已删除 {rel}")
        except RuntimeError as exc:
            if "-> 404" in str(exc):
                print(f"  - {rel} 远程本就不存在")
            else:
                print(f"  ! 删除 {rel} 失败：{exc}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
