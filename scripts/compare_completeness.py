"""全量比对本地工作区与 GitHub 仓库，回答「哪边更全」。

与 `github_sync_plan.py` 的区别：那个脚本回答「该传什么」，会把不该进仓库的
文件（.env、模型权重、外部图片、运行日志）直接排除、不统计。这里相反，它把
本地**每一个文件**都算进来，并按「为什么不在 GitHub 上」归类，这样才能如实回答
「本地比远程多了什么、少了什么、多出来的东西重要不重要」。

blob 比对用的是 git 的对象哈希算法 sha1(b"blob <len>\\0" + content)，与远程
tree 里每个 blob 的 sha 直接对比，不需要下载任何内容。
"""

import hashlib
import json
import os
import sys
import urllib.request

TOKEN = os.environ["GH_SYNC_TOKEN"]
REPO = "mztkj02/lab-safety-agent-v0.1"
API = "https://api.github.com"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def api(path):
    headers = {
        "User-Agent": "compare-completeness/1.0",
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + TOKEN,
    }
    request = urllib.request.Request(API + path, headers=headers)
    with OPENER.open(request, timeout=120) as response:
        return json.load(response)


def fetch_remote():
    """返回 {rel: (size, sha)}，sha 是 git blob 哈希，可与本地直接比对。"""
    data = api(f"/repos/{REPO}/git/trees/main?recursive=1")
    files = {}
    for node in data["tree"]:
        if node["type"] == "blob":
            files[node["path"]] = (node.get("size", 0), node["sha"])
    return files, bool(data.get("truncated"))


def blob_sha1(path):
    with open(path, "rb") as handle:
        content = handle.read()
    return hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()


def walk_local():
    files = {}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for name in filenames:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, ROOT).replace("\\", "/")
            try:
                files[rel] = os.path.getsize(full)
            except OSError:
                continue
    return files


def classify(rel):
    """说明一个「本地有、远程没有」的文件为什么没上去。"""
    name = rel.rsplit("/", 1)[-1]
    if rel == ".env":
        return "含 API Key 的密钥文件（.env）"
    if rel.startswith("data/external/"):
        return "外部评测图片（Wikimedia，可由 manifest 重下）"
    if rel.startswith("models/") and name.endswith((".pt", ".pth")):
        return "模型权重（.pt）"
    if rel.startswith("reports/sessions/"):
        return "运行产生的报告快照"
    if rel.startswith(("reports/uploads/", "reports/frames/")):
        return "上传/抽帧的原始图片"
    if name == "tool_calls.jsonl":
        return "工具调用运行日志"
    if "__pycache__" in rel or name.endswith((".pyc", ".pyo", ".pyd")):
        return "Python 字节码缓存"
    if rel.startswith((".isotest", ".probe", ".pt2", ".pt3", ".pytest_tmp")) \
            or "pytest-cache-files" in rel:
        return "临时/测试目录残留"
    if name.endswith(".log"):
        return "运行日志"
    if name.endswith((".sqlite", ".db")):
        return "可重建的索引库"
    if name.endswith((".mp4", ".avi", ".mov")):
        return "视频素材"
    if name.endswith(".gif"):
        return "动图产物"
    if name.endswith(".bak"):
        return "备份文件"
    if rel.startswith("data/inbox/") or rel.startswith("data/raw/") \
            or rel.startswith("data/demo/") or rel.startswith("data/lab/"):
        return "原始/演示数据（体量大）"
    return "其他（需人工确认）"


def main():
    remote, truncated = fetch_remote()
    local = walk_local()
    print(f"远程 main : {len(remote):>5} 个文件 / {sum(v[0] for v in remote.values())/1048576:.1f} MB"
          f"{'  ⚠ tree 被截断，统计不完整' if truncated else ''}")
    print(f"本地工作区: {len(local):>5} 个文件 / {sum(local.values())/1048576:.1f} MB")
    print()

    only_local = sorted(set(local) - set(remote))
    only_remote = sorted(set(remote) - set(local))
    both = sorted(set(local) & set(remote))

    differ = []
    for rel in both:
        try:
            if blob_sha1(os.path.join(ROOT, rel)) != remote[rel][1]:
                differ.append(rel)
        except OSError:
            differ.append(rel)

    print("=" * 78)
    print("差异汇总")
    print("=" * 78)
    print(f"  两边都有且内容相同 : {len(both) - len(differ):>5}")
    print(f"  两边都有但内容不同 : {len(differ):>5}")
    print(f"  仅本地有（远程缺） : {len(only_local):>5}  / {sum(local[r] for r in only_local)/1048576:.1f} MB")
    print(f"  仅远程有（本地缺） : {len(only_remote):>5}  / {sum(v[0] for v in (remote[r] for r in only_remote))/1048576:.1f} MB")
    print()

    if only_remote:
        print("=" * 78)
        print("仅远程有（本地缺）—— 这些是本地不如远程的地方")
        print("=" * 78)
        for rel in only_remote:
            print(f"  {remote[rel][0]:>9,} B  {rel}")
        print()

    if differ:
        print("=" * 78)
        print("两边都有但内容不同")
        print("=" * 78)
        for rel in differ[:60]:
            print(f"  {rel}")
        if len(differ) > 60:
            print(f"  ...（还有 {len(differ) - 60} 个）")
        print()

    groups = {}
    for rel in only_local:
        groups.setdefault(classify(rel), []).append(rel)
    print("=" * 78)
    print("仅本地有（远程缺）—— 按原因归类")
    print("=" * 78)
    for reason, rels in sorted(groups.items(), key=lambda kv: -sum(local[r] for r in kv[1])):
        size = sum(local[r] for r in rels) / 1048576
        print(f"  {size:>8.2f} MB  {len(rels):>4} 个  {reason}")
    print()

    unknown = groups.get("其他（需人工确认）", [])
    if unknown:
        print("=" * 78)
        print("「其他」明细 —— 这些可能真的漏传了")
        print("=" * 78)
        for rel in unknown:
            print(f"  {local[rel]:>9,} B  {rel}")
        print()

    payload = {
        "remote_files": len(remote),
        "remote_bytes": sum(v[0] for v in remote.values()),
        "local_files": len(local),
        "local_bytes": sum(local.values()),
        "both_same": len(both) - len(differ),
        "both_differ": differ,
        "only_local": {r: {"size": local[r], "reason": classify(r)} for r in only_local},
        "only_remote": {r: remote[r][0] for r in only_remote},
    }
    out = os.path.join(ROOT, "reports", "completeness.json")
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    print(f"明细已写入 {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
