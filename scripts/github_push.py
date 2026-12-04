"""用 GitHub Git Data API 上传文件，等价于 git push，但不需要本地装 git。

为什么不用普通 Contents API：它一次只能提交一个文件，
1006 个文件就是 1006 个 commit，历史会被垃圾提交塞满。
Git Data API 的流程是「建 blob → 一次建 tree → 建 commit → 移动 ref」，
1006 个文件只产生 **1 个 commit**，和本地 `git commit && git push` 效果一样。

关键点：`POST /git/trees` 带 `base_tree` 时是在原树上叠加，
只传新增/修改的条目，远程已有但本地没有的文件（如 .env.example、视频）
会自动保留，不会被误删。

用法：
  python scripts/github_push.py --plan sync_plan.json [--dry-run]
"""

from __future__ import annotations

import base64
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OWNER = "mztkj02"
REPO = "lab-safety-agent-v0.1"
BRANCH = "main"
API = "https://api.github.com"

_print_lock = threading.Lock()


def log(msg: str) -> None:
    with _print_lock:
        print(msg, flush=True)


class GitHub:
    def __init__(self, token: str) -> None:
        self.token = token
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _request(self, method: str, path: str, payload: Any = None,
                 retries: int = 5) -> Any:
        url = path if path.startswith("http") else f"{API}{path}"
        body = json.dumps(payload).encode() if payload is not None else None
        last: Exception | None = None
        for attempt in range(retries):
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
                detail = exc.read().decode("utf-8", "replace")[:300]
                # 5xx / 429 值得重试，4xx 是请求本身有问题
                if exc.code >= 500 or exc.code == 429:
                    last = exc
                    time.sleep(2 ** attempt)
                    continue
                raise RuntimeError(f"{method} {path} -> {exc.code}: {detail}") from exc
            except Exception as exc:  # noqa: BLE001  网络抖动
                last = exc
                time.sleep(2 ** attempt)
        raise RuntimeError(f"{method} {path} 重试 {retries} 次仍失败：{last}")

    def get(self, path: str) -> Any:
        return self._request("GET", path)

    def post(self, path: str, payload: Any) -> Any:
        return self._request("POST", path, payload)


def create_blob(gh: GitHub, rel: str, path: Path) -> Tuple[str, str]:
    data = path.read_bytes()
    encoded = base64.b64encode(data).decode("ascii")
    result = gh.post(f"/repos/{OWNER}/{REPO}/git/blobs",
                     {"content": encoded, "encoding": "base64"})
    return rel, result["sha"]


def main(argv: List[str] | None = None) -> int:
    argv = argv or sys.argv[1:]
    token = os.environ.get("GH_SYNC_TOKEN", "")
    if not token:
        print("需要环境变量 GH_SYNC_TOKEN", file=sys.stderr)
        return 2

    plan_file = PROJECT_ROOT / "sync_plan.json"
    if "--plan" in argv:
        plan_file = Path(argv[argv.index("--plan") + 1])
    plan = json.loads(plan_file.read_text(encoding="utf-8"))

    targets = plan["added"] + plan["modified"]
    if not targets:
        print("没有需要上传的文件")
        return 0

    total = sum(i["bytes"] for i in targets)
    print(f"待上传 {len(targets)} 个文件，{total/1024/1024:.2f} MB")

    if "--dry-run" in argv:
        for item in targets[:10]:
            print(f"  {item['path']}")
        print("  ...（dry-run，未实际上传）")
        return 0

    gh = GitHub(token)

    # 1. 确认分支当前指向的 commit
    ref = gh.get(f"/repos/{OWNER}/{REPO}/git/ref/heads/{BRANCH}")
    base_commit_sha = ref["object"]["sha"]
    base_commit = gh.get(f"/repos/{OWNER}/{REPO}/git/commits/{base_commit_sha}")
    base_tree_sha = base_commit["tree"]["sha"]
    print(f"当前 {BRANCH} = {base_commit_sha[:8]}，base_tree = {base_tree_sha[:8]}")

    # 2. 并发上传 blob。串行 1006 个太慢，8 路并发约 2 分钟。
    t0 = time.time()
    tree_entries: List[Dict[str, Any]] = []
    done = 0
    failures: List[str] = []

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {
            pool.submit(create_blob, gh, item["path"],
                        PROJECT_ROOT / item["path"]): item["path"]
            for item in targets
        }
        for fut in as_completed(futures):
            rel = futures[fut]
            try:
                path, sha = fut.result()
                tree_entries.append({
                    "path": path,
                    "mode": "100644",
                    "type": "blob",
                    "sha": sha,
                })
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{rel}: {exc}")
            done += 1
            if done % 100 == 0 or done == len(targets):
                rate = done / max(0.1, time.time() - t0)
                log(f"  blob {done}/{len(targets)}  ({rate:.1f}/s)")

    if failures:
        print(f"\n❌ {len(failures)} 个文件上传失败：")
        for f in failures[:20]:
            print("   ", f)
        return 1
    print(f"blob 全部完成，用时 {time.time()-t0:.0f}s")

    # 3. 一次建 tree（带 base_tree 叠加，不删除远程独有文件）
    new_tree = gh.post(f"/repos/{OWNER}/{REPO}/git/trees", {
        "base_tree": base_tree_sha,
        "tree": tree_entries,
    })
    print(f"新 tree = {new_tree['sha'][:8]}（{len(tree_entries)} 个条目）")

    # 4. 建 commit
    msg = (
        f"同步本地工作区到 GitHub（{len(tree_entries)} 个文件）\n\n"
        f"包含自进化系统改造为模型无关数据集的全部成果：\n"
        f"- dataset/：经验包 + SFT 样本 + 纠错记录 + 留出测试集\n"
        f"- src/experience_dataset.py、experience_eval.py、experience_ablation.py\n"
        f"- src/external_agreement.py：跨模型一致性检验（Fleiss' κ）\n"
        f"- docs/EXPERIENCE_LADDER_REPORT.md：四模型经验阶梯实验结论\n"
        f"- docs/交接文档_数据集改造.md：交接说明\n"
        f"- tests/test_statistics.py：统计函数单元测试\n\n"
        f"上传方式：GitHub Git Data API（本机无 git），单次 commit。"
    )
    commit = gh.post(f"/repos/{OWNER}/{REPO}/git/commits", {
        "message": msg,
        "tree": new_tree["sha"],
        "parents": [base_commit_sha],
    })
    print(f"新 commit = {commit['sha'][:8]}")

    # 5. 移动分支（非 force，万一有人同时推会失败而不是覆盖）
    gh._request("PATCH", f"/repos/{OWNER}/{REPO}/git/refs/heads/{BRANCH}",
                {"sha": commit["sha"], "force": False})
    print(f"\n✅ 已推送到 {BRANCH}")
    print(f"   https://github.com/{OWNER}/{REPO}/commit/{commit['sha']}")

    summary = {
        "commit": commit["sha"],
        "tree": new_tree["sha"],
        "parent": base_commit_sha,
        "files": len(tree_entries),
        "bytes": total,
        "uploaded_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    out = PROJECT_ROOT / "push_result.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"   结果已写入 {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
