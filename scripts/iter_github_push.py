#!/usr/bin/env python
"""把本地迭代版本上传到 GitHub 分支（无需 git）。

用法：
    python scripts/iter_github_push.py --dry-run        # 只打印将上传的文件
    python scripts/iter_github_push.py --apply          # 实际上传
    python scripts/iter_github_push.py --verify         # 校验远程与本地一致

凭据：从 Windows 凭据管理器读取 `git:https://github.com`（token 只在内存使用，不落盘、不打印）。
分支：默认 `1211noon`（本次迭代的基线分支），非 force 更新。
"""
from __future__ import annotations

import argparse
import base64
import ctypes
import ctypes.wintypes as wt
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "mztkj02/lab-safety-agent-v0.1"
BRANCH = "1211noon"
API = "https://api.github.com"

# 本地运行产物 / 密钥：绝不上传
EXCL_DIRS = {
    ".venv", "Ultralytics", ".pytest_cache", "pytest-of-ASUS", "torchinductor_ASUS",
    "__pycache__", ".cache", ".tmp", ".tools", ".dl", ".pipcache",
}
EXCL_PREFIX = (
    "reports/sessions/", "reports/uploads/", "reports/frames/", "reports/_smoke/",
    "reports/smoke/", "reports/iter_work/",
)
EXCL_FILES = {
    ".env", "configs/llm_config.json", "reports/tool_calls.jsonl", "reports/review_queue.jsonl",
    "reports/iter_dev_baseline_1218.log", "sync_plan.json", "push_result.json",
    "reports/iter_push_receipt.json", "reports/iter_push_log.json",
}
EXCL_SUFFIX = (".pyc", ".pyo", ".log", ".bak")
# 远程是 LFS 指针（.gitattributes: models/*.pt filter=lfs），不能拿本地实体覆盖
EXCL_LFS = {"models/heinsight_chemical.pt", "models/lab_items_yolo.pt"}


def get_token() -> str:
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)

    class CREDENTIAL(ctypes.Structure):
        _fields_ = [
            ("Flags", wt.DWORD), ("Type", wt.DWORD), ("TargetName", wt.LPWSTR),
            ("Comment", wt.LPWSTR), ("LastWritten", wt.FILETIME),
            ("CredentialBlobSize", wt.DWORD),
            ("CredentialBlob", ctypes.POINTER(ctypes.c_byte)),
            ("Persist", wt.DWORD), ("AttributeCount", wt.DWORD),
            ("Attributes", ctypes.c_void_p), ("TargetAlias", wt.LPWSTR),
            ("UserName", wt.LPWSTR),
        ]

    advapi32.CredReadW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.POINTER(ctypes.POINTER(CREDENTIAL))]
    advapi32.CredReadW.restype = wt.BOOL
    advapi32.CredFree.argtypes = [ctypes.c_void_p]
    p = ctypes.POINTER(CREDENTIAL)()
    ok = advapi32.CredReadW("git:https://github.com", 1, 0, ctypes.byref(p))
    if not ok:
        raise SystemExit("无法从凭据管理器读取 github token")
    c = p.contents
    token = ctypes.string_at(c.CredentialBlob, c.CredentialBlobSize).decode("utf-16-le").strip()
    advapi32.CredFree(p)
    return token


class Client:
    def __init__(self, token: str):
        self.token = token
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _req(self, method: str, path: str, body=None, retries: int = 5):
        url = path if path.startswith("http") else API + path
        data = None
        headers = {
            "User-Agent": "lab-safety-sync",
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + self.token,
        }
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        last = None
        for attempt in range(retries):
            try:
                req = urllib.request.Request(url, data=data, headers=headers, method=method)
                with self.opener.open(req, timeout=90) as r:
                    raw = r.read()
                    return json.loads(raw) if raw else {}
            except urllib.error.HTTPError as e:
                last = e
                detail = e.read().decode("utf-8", "replace")[:300]
                if e.code in (403, 429, 500, 502, 503, 504) and attempt < retries - 1:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise RuntimeError(f"{method} {url} -> HTTP {e.code}: {detail}") from e
            except Exception as e:  # 网络抖动
                last = e
                if attempt < retries - 1:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise
        raise RuntimeError(str(last))

    def get(self, path):
        return self._req("GET", path)

    def post(self, path, body):
        return self._req("POST", path, body)

    def patch(self, path, body):
        return self._req("PATCH", path, body)


def remote_tree(client: Client, ref: str):
    branch = client.get(f"/repos/{REPO}/branches/{ref}")
    head = branch["commit"]["sha"]
    tree_sha = branch["commit"]["commit"]["tree"]["sha"]
    tree = client.get(f"/repos/{REPO}/git/trees/{tree_sha}?recursive=1")
    if tree.get("truncated"):
        raise SystemExit("远程 tree 被截断，无法对比")
    blobs = {t["path"]: t["sha"] for t in tree["tree"] if t["type"] == "blob"}
    return head, tree_sha, blobs


def local_candidates():
    out = []
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        parts = rel.split("/")
        if parts[0] in EXCL_DIRS or any(rel == d or rel.startswith(d + "/") for d in EXCL_DIRS):
            continue
        if any(rel.startswith(x) for x in EXCL_PREFIX):
            continue
        if rel in EXCL_FILES or rel in EXCL_LFS:
            continue
        if p.suffix in EXCL_SUFFIX or "__pycache__" in parts:
            continue
        out.append((rel, p))
    return out


def blob_sha(data: bytes) -> str:
    h = hashlib.sha1()
    h.update(f"blob {len(data)}\0".encode())
    h.update(data)
    return h.hexdigest()


def diff_local(client: Client, ref: str):
    head, tree_sha, rt = remote_tree(client, ref)
    added, modified, unchanged = [], [], 0
    for rel, p in local_candidates():
        data = p.read_bytes()
        if rel not in rt:
            added.append((rel, p, data))
        elif rt[rel] != blob_sha(data):
            modified.append((rel, p, data))
        else:
            unchanged += 1
    missing = [r for r in rt if not (ROOT / r).exists()]
    return head, tree_sha, rt, added, modified, unchanged, missing


def upload_blobs(client: Client, files, workers: int = 10):
    """并发创建 blob，返回 {path: sha}。"""
    result = {}
    errors = []

    def one(item):
        rel, p, data = item
        resp = client.post(f"/repos/{REPO}/git/blobs", {
            "content": base64.b64encode(data).decode("ascii"),
            "encoding": "base64",
        })
        return rel, resp["sha"]

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(one, item): item[0] for item in files}
        done = 0
        for fut in as_completed(futs):
            rel = futs[fut]
            try:
                r, sha = fut.result()
                result[r] = sha
            except Exception as e:
                errors.append((rel, str(e)))
            done += 1
            if done % 50 == 0 or done == len(files):
                print(f"  blob {done}/{len(files)}  errors={len(errors)}", flush=True)
    if errors:
        for rel, msg in errors[:10]:
            print("  ERROR", rel, msg[:200])
        raise SystemExit(f"{len(errors)} 个 blob 上传失败")
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--branch", default=BRANCH)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--message-file", default="")
    args = ap.parse_args()
    if not (args.apply or args.dry_run or args.verify):
        ap.error("需要 --dry-run / --apply / --verify 之一")

    token = get_token()
    client = Client(token)
    head, tree_sha, rt, added, modified, unchanged, missing = diff_local(client, args.branch)
    total = sum(len(d) for _, _, d in added) + sum(len(d) for _, _, d in modified)
    print(f"branch={args.branch} head={head} remote_blobs={len(rt)}")
    print(f"unchanged={unchanged} added={len(added)} modified={len(modified)} remote_only={len(missing)}")
    print(f"upload_bytes={total} ({total/1024/1024:.2f} MiB)")
    if missing:
        print("remote-only:", missing[:10], "..." if len(missing) > 10 else "")

    if args.dry_run:
        for rel, p, data in sorted(added + modified):
            print(f"  {'A' if rel in {a[0] for a in added} else 'M'} {rel}  {len(data)}")
        # 安全自检
        bad = [r for r, _, _ in added + modified if r in EXCL_FILES or r.startswith("reports/sessions/") or r.startswith("reports/uploads/")]
        print("SECRET/EXCLUDED LEAK:", bad or "none")
        return

    if args.verify:
        # 重新拉取远程 tree 对比
        head2, _, rt2 = remote_tree(client, args.branch)
        bad = []
        for rel, p in local_candidates():
            data = p.read_bytes()
            want = blob_sha(data)
            got = rt2.get(rel)
            if got != want:
                bad.append((rel, "missing" if got is None else "sha-mismatch"))
        for rel in EXCL_FILES:
            if rel in rt2:
                bad.append((rel, "SECRET-PRESENT"))
        for rel in EXCL_LFS:
            if rel in rt2 and rt2[rel] != rt.get(rel):
                bad.append((rel, "LFS-POINTER-CHANGED"))
        print(f"verify head={head2} remote_blobs={len(rt2)} mismatches={len(bad)}")
        for rel, why in bad[:20]:
            print("  BAD", rel, why)
        raise SystemExit(1 if bad else 0)

    # ---- apply ----
    files = added + modified
    if not files:
        print("没有需要上传的文件")
        return
    # 再确认一次 head 未变化（避免覆盖别人新提交）
    head_now, _, _ = remote_tree(client, args.branch)
    if head_now != head:
        raise SystemExit(f"远程分支在对比期间发生变化：{head} -> {head_now}，请重跑")
    print("上传 blob ...")
    shas = upload_blobs(client, files, workers=args.workers)
    tree_entries = [{"path": rel, "mode": "100644", "type": "blob", "sha": shas[rel]} for rel, _, _ in files]
    print("创建 tree ...")
    new_tree = client.post(f"/repos/{REPO}/git/trees", {"base_tree": tree_sha, "tree": tree_entries})
    msg = "Release v0.13: 规则证据门控 + 提示词事实协议 + 风险预测/校准/自进化 v2\n\n"
    msg += ("- test 43 样本 Macro F1 0.321 -> 0.891, FPR 0.440 -> 0.080, miss 0.186 -> 0.023\n"
            "- McNemar p=1.5e-05; paired bootstrap accuracy delta 0.395 [0.256, 0.558]\n"
            "- new: src/risk_forecast.py, src/calibration.py, src/evolution_v2.py\n"
            "- docs: reports/ITERATION_REPORT.md; strategy snapshot versions/strategy_v0.13.json\n")
    if args.message_file:
        msg = Path(args.message_file).read_text(encoding="utf-8")
    print("创建 commit ...")
    commit = client.post(f"/repos/{REPO}/git/commits", {
        "message": msg, "tree": new_tree["sha"], "parents": [head],
    })
    print("更新 ref ...")
    # 非 force：只有远程仍在 head 上时才成功
    try:
        ref = client.patch(f"/repos/{REPO}/git/refs/heads/{args.branch}", {
            "sha": commit["sha"], "force": False,
        })
    except RuntimeError as e:
        print("ref 更新失败（可能有新提交），需人工合并：", str(e)[:300])
        raise SystemExit(2)
    out = {
        "branch": args.branch, "previous_head": head, "commit": commit["sha"],
        "tree": new_tree["sha"], "files": len(files), "bytes": total,
        "added": len(added), "modified": len(modified),
        "ref": ref.get("ref"), "url": f"https://github.com/{REPO}/commit/{commit['sha']}",
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    (ROOT / "reports" / "iter_push_receipt.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
