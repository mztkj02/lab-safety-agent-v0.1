"""把 sync_plan.json 汇总成人能看的摘要（按目录聚合）。"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
plan_path = Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT_ROOT / "sync_plan.json"
plan = json.loads(plan_path.read_text(encoding="utf-8"))

print(f"远程 {plan['meta']['remote_files']} 个文件，本地参与比较 "
      f"{plan['meta']['local_files_considered']} 个")
print(f"新增 {len(plan['added'])} / 修改 {len(plan['modified'])} / "
      f"未变 {plan['unchanged_count']} / 本地缺失 {len(plan['missing_locally'])}")
total = sum(i["bytes"] for i in plan["added"] + plan["modified"])
print(f"待上传合计 {total:,} 字节（{total / 1024 / 1024:.2f} MB）\n")

for key in ("added", "modified"):
    items = plan[key]
    if not items:
        continue
    size = sum(i["bytes"] for i in items)
    print(f"==== {key}：{len(items)} 个，{size / 1024 / 1024:.2f} MB ====")
    counter = collections.Counter("/".join(i["path"].split("/")[:2]) for i in items)
    for name, count in sorted(counter.items(), key=lambda x: -x[1])[:25]:
        print(f"  {name}: {count}")
    print()

if plan["modified"]:
    print("==== 修改明细（远程已有但内容不同）====")
    for item in plan["modified"]:
        print(f"  M {item['path']}  ({item['bytes']:,} B)")
    print()

if plan["missing_locally"]:
    print("==== 远程有、本地没有（不会自动删除）====")
    for path in plan["missing_locally"]:
        print(f"  ? {path}")
