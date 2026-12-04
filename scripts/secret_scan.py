"""上传前安全扫描：找出本地会泄露密钥的文件。

为什么单独做一遍而不只靠 .gitignore：.gitignore 只挡文件名，
挡不住「有人把 Key 粘进了 README 或 docs 里的代码块」这种情况。
一旦推到公开仓库，Key 就泄露了，删 commit 也来不及（有 fork / 缓存）。

用法：python scripts/secret_scan.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# 只扫文本文件，二进制跳过
TEXT_SUFFIXES = {
    ".py", ".md", ".txt", ".json", ".jsonl", ".csv", ".yaml", ".yml",
    ".html", ".js", ".css", ".cfg", ".ini", ".toml", ".sh", ".ps1",
    ".example", "",
}

SKIP_DIRS = {
    "__pycache__", ".git", ".cache", "node_modules", ".pytest_cache",
    "data/external", "data/inbox", "data/raw",
}

# 高置信度密钥模式。宁可误报也不要漏报。
PATTERNS: List[Tuple[str, str, str]] = [
    ("openai_style_key", r"sk-[A-Za-z0-9]{20,}", "OpenAI 风格 API Key"),
    ("github_token", r"gh[pousr]_[A-Za-z0-9]{20,}", "GitHub Token"),
    ("github_pat", r"github_pat_[A-Za-z0-9_]{20,}", "GitHub Fine-grained PAT"),
    ("aws_key", r"AKIA[0-9A-Z]{16}", "AWS Access Key"),
    ("private_key", r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----", "私钥"),
    ("generic_secret_assign",
     r"(?i)(api[_-]?key|secret|token|password|passwd)\s*[:=]\s*['\"][^'\"\s]{16,}['\"]",
     "疑似硬编码密钥赋值"),
]

# 这些是明确的占位符，命中不算泄露
PLACEHOLDER_HINTS = (
    "your-", "your_", "xxx", "***", "...", "<", ">",
    "example", "placeholder", "changeme", "todo", "sk-xxx",
    "在这里填", "填你的", "换成你",
)


def is_placeholder(line: str) -> bool:
    low = line.lower()
    return any(h in low for h in PLACEHOLDER_HINTS)


def should_skip(path: Path) -> bool:
    rel = path.relative_to(PROJECT_ROOT).as_posix()
    for d in SKIP_DIRS:
        if rel.startswith(d + "/"):
            return True
    return False


def scan_file(path: Path) -> List[Tuple[int, str, str, str]]:
    """返回 [(行号, 规则名, 说明, 行内容摘要)]。"""
    hits: List[Tuple[int, str, str, str]] = []
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return hits
    for lineno, line in enumerate(text.splitlines(), 1):
        if len(line) > 4000:
            line = line[:4000]
        for name, pattern, desc in PATTERNS:
            m = re.search(pattern, line)
            if not m:
                continue
            if is_placeholder(line):
                continue
            # 脱敏显示：只露前 8 个字符
            frag = m.group(0)
            shown = frag[:8] + "..." if len(frag) > 8 else frag
            hits.append((lineno, name, desc, shown))
    return hits


def main() -> int:
    findings: List[Tuple[str, int, str, str, str]] = []
    checked = 0
    for path in PROJECT_ROOT.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.suffix != "":
            continue
        if should_skip(path):
            continue
        checked += 1
        for lineno, name, desc, shown in scan_file(path):
            rel = path.relative_to(PROJECT_ROOT).as_posix()
            findings.append((rel, lineno, name, desc, shown))

    print(f"扫描 {checked} 个文本文件，命中 {len(findings)} 处\n")
    if not findings:
        print("✅ 未发现疑似密钥")
        return 0

    # 按文件聚合，方便逐个处理
    by_file: dict[str, list] = {}
    for rel, lineno, name, desc, shown in findings:
        by_file.setdefault(rel, []).append((lineno, name, desc, shown))

    for rel, items in sorted(by_file.items()):
        print(f"⚠ {rel}")
        for lineno, name, desc, shown in items:
            print(f"    行 {lineno}: {desc} → {shown}")
    print("\n❌ 存在疑似密钥，先处理再上传")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
