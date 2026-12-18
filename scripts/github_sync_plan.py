"""比较本地工作区与 GitHub 远程仓库，算出需要上传/更新/删除的文件。

没有 git 可用（本机未安装，winget 也装不上），所以直接用 GitHub REST API：
远程 tree 里每个 blob 都带 SHA，那就是 git 对文件内容算的 SHA-1，
本地按同样算法算一遍就能精确判断「内容是否相同」，不需要下载对比。

用法：python scripts/github_sync_plan.py [--json out.json]
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OWNER = "mztkj02"
REPO = "lab-safety-agent-v0.1"
BRANCH = "main"

# 明确不上传的路径前缀/模式。理由写在每一条后面。
EXCLUDE_PREFIXES = (
    ".git/",
    ".venv/",
    "venv/",
    "env/",
    "data/",                # 数据集/候选图体积大且含授权争议，走 release 证据索引
    "models/",              # 权重走 Git LFS/Release，不混入源码同步
    "tmp_",
    "configs/llm_config.json", # 可能含明文 API Key
    ".env",                 # 含 API Key，绝不能传
    "__pycache__/",
    ".pytest_cache/",
    ".isotest",             # 测试临时目录
    ".probe/",
    ".pt2/",
    ".pt3/",
    ".pytest_tmp/",
    "pytest-cache-files-",
    "models/",              # 5.2 MB 的 .pt 权重，二进制且可由脚本重训
    "data/external/",       # 324 张第三方 Wikimedia 图，85 MB，有 manifest 可重下
    "data/inbox/",
    "data/raw/",
    "data/demo/",
    "data/demo_video/",
    "data/lab/",
    "reports/sessions/",    # 每次分析都会新增，运行产物
    "reports/uploads/",
    "reports/frames/",
    "reports/smoke/",
    "reports/_smoke/",
    "reports/tools/",
    "reports/twin/",        # GIF 动图，单个数 MB
    "reports/sheets/",
    "reports/long_video_test/",
    "reports/video_test/",
    "reports/api_test/",
    ".cache/",
)

ALLOW_PREFIXES = (
    "src/", "scripts/", "tests/", "app/", "knowledge/", "rules/",
    "docs/", "plugins/", "web/", "reports/release/",
)
ALLOW_ROOT_FILES = {
    "README.md", "README_RELEASE.md", "VERSION", "pyproject.toml",
    "requirements.txt", "requirements-streaming.txt", "package.json",
    ".gitignore", ".env.example",
}

EXCLUDE_SUFFIXES = (
    ".pyc", ".pyo", ".pyd", ".so", ".dll", ".exe",
    ".mp4", ".avi", ".mov",          # 视频体积大
    ".gif",                          # twin.gif 动图
    ".pt", ".pth", ".onnx", ".ckpt", # 模型权重
    ".sqlite", ".db",                # 可重建的索引
    ".bak",
    ".cache",                        # 训练缓存，可重建
)

EXCLUDE_NAMES = {
    ".env",
    "tool_calls.jsonl",              # 每次运行都会追加，不是成果
    "push_result.json",              # github_push.py 自己写的上传回执
    "sync_plan.json",                # 本脚本自己写的计划文件（否则会自我上传）
    ".DS_Store",
    "Thumbs.db",
}

# .env 系列里唯一要上传的：模板文件（不含真实密钥）
ALLOW_NAMES = {".env.example"}


def blob_sha1(path: Path) -> str:
    """算 git 的 blob SHA：sha1("blob <size>\\0" + content)。"""
    data = path.read_bytes()
    header = f"blob {len(data)}\0".encode()
    h = hashlib.sha1()
    h.update(header)
    h.update(data)
    return h.hexdigest()


def is_excluded(rel: str) -> Tuple[bool, str]:
    """返回 (是否排除, 原因)。"""
    name = rel.rsplit("/", 1)[-1]
    if rel not in ALLOW_ROOT_FILES and not any(rel.startswith(prefix) for prefix in ALLOW_PREFIXES):
        return True, "不在发布 allowlist"
    if name in ALLOW_NAMES:
        return False, ""
    if rel in EXCLUDE_NAMES or name in EXCLUDE_NAMES:
        return True, "敏感文件/运行产物"
    for p in EXCLUDE_PREFIXES:
        if rel == p.rstrip("/") or rel.startswith(p):
            if rel == ".env" or rel.startswith(".env."):
                return True, "含密钥"
            return True, f"排除规则 {p}"
    for s in EXCLUDE_SUFFIXES:
        if rel.endswith(s):
            return True, f"后缀 {s}"
    # 根目录和 reports/ 下的 .log 都是运行日志，不是成果
    if rel.endswith(".log"):
        return True, "运行日志"
    return False, ""


def api_get(url: str, token: str) -> Any:
    req = urllib.request.Request(url, headers={
        "User-Agent": "lab-safety-agent-sync/1.0",
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
    })
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=40) as resp:
        return json.load(resp)


def remote_tree(token: str) -> Tuple[Dict[str, str], str]:
    """返回 ({path: blob_sha}, tree_sha)。"""
    data = api_get(
        f"https://api.github.com/repos/{OWNER}/{REPO}/git/trees/{BRANCH}?recursive=1",
        token,
    )
    if data.get("truncated"):
        raise RuntimeError("远程 tree 被截断，需要分页处理")
    files = {t["path"]: t["sha"] for t in data["tree"] if t["type"] == "blob"}
    return files, data["sha"]


def local_files() -> Dict[str, Path]:
    out: Dict[str, Path] = {}
    for root, dirs, files in os.walk(PROJECT_ROOT):
        root_path = Path(root)
        dirs[:] = [d for d in dirs if d not in {".git", ".venv", "venv", "env", "__pycache__", ".pytest_cache", "data", "models"}]
        for name in files:
            p = root_path / name
            rel = p.relative_to(PROJECT_ROOT).as_posix()
            excluded, _ = is_excluded(rel)
            if excluded:
                continue
            out[rel] = p
    return out


def build_plan(token: str) -> Dict[str, Any]:
    remote, tree_sha = remote_tree(token)
    local = local_files()

    added: List[Dict[str, Any]] = []
    modified: List[Dict[str, Any]] = []
    unchanged: List[str] = []
    missing_locally: List[str] = []

    for rel, path in sorted(local.items()):
        sha = blob_sha1(path)
        size = path.stat().st_size
        if rel not in remote:
            added.append({"path": rel, "sha": sha, "bytes": size})
        elif remote[rel] != sha:
            modified.append({"path": rel, "sha": sha, "bytes": size,
                             "remote_sha": remote[rel]})
        else:
            unchanged.append(rel)

    for rel in sorted(remote):
        if rel not in local:
            missing_locally.append(rel)

    return {
        "meta": {
            "owner": OWNER, "repo": REPO, "branch": BRANCH,
            "remote_tree_sha": tree_sha,
            "remote_files": len(remote),
            "local_files_considered": len(local),
        },
        "added": added,
        "modified": modified,
        "unchanged_count": len(unchanged),
        "missing_locally": missing_locally,
    }


def main(argv: List[str] | None = None) -> int:
    argv = argv or sys.argv[1:]
    token = os.environ.get("GH_SYNC_TOKEN", "")
    if not token:
        print("需要环境变量 GH_SYNC_TOKEN", file=sys.stderr)
        return 2

    plan = build_plan(token)
    total_bytes = sum(i["bytes"] for i in plan["added"] + plan["modified"])
    print(f"远程文件 {plan['meta']['remote_files']}，本地参与比较 {plan['meta']['local_files_considered']}")
    print(f"新增 {len(plan['added'])}，修改 {len(plan['modified'])}，"
          f"未变 {plan['unchanged_count']}，本地缺失 {len(plan['missing_locally'])}")
    print(f"待上传总字节 {total_bytes:,}（{total_bytes/1024/1024:.2f} MB）")

    if plan["added"]:
        print("\n--- 新增 ---")
        for i in plan["added"]:
            print(f"  + {i['path']}  ({i['bytes']:,} B)")
    if plan["modified"]:
        print("\n--- 修改 ---")
        for i in plan["modified"]:
            print(f"  M {i['path']}  ({i['bytes']:,} B)")
    if plan["missing_locally"]:
        print("\n--- 远程有但本地没有（不会删除，仅提示）---")
        for p in plan["missing_locally"]:
            print(f"  ? {p}")

    if "--json" in argv:
        idx = argv.index("--json")
        out = Path(argv[idx + 1]) if idx + 1 < len(argv) else PROJECT_ROOT / "sync_plan.json"
        out.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n已写入 {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
