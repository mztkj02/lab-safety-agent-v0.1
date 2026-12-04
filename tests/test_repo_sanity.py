"""仓库自检：确保「别人 clone 下来就能跑」所依赖的路径和文件真实存在。

这类测试的价值在于拦住一类很隐蔽的退化：
数据集重命名（labels_test.csv → web_labels_test.csv）之后，
代码能跑、测试能过，但 README 里的命令和 Web 界面的评测按钮全部失效。
"""

import re
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
APP_DIR = PROJECT_ROOT / "app"


@pytest.fixture(scope="module")
def labels_path():
    sys.path.insert(0, str(APP_DIR))
    from server import resolve_labels_path  # noqa: E402

    return resolve_labels_path(PROJECT_ROOT)


def test_test_labels_exist(labels_path):
    """测试集标注必须存在，且能被 Web 服务自动找到。"""
    assert labels_path is not None, "data/ 下找不到测试集标注文件"
    assert labels_path.exists()
    assert labels_path.name in {"web_labels_test.csv", "labels_test.csv", "demo_labels_test.csv"}


def test_dev_labels_exist():
    """自进化用的开发集标注必须存在；测试集绝不能被当成开发集。"""
    assert (PROJECT_ROOT / "data" / "web_labels_dev.csv").exists()


def test_label_files_are_disjoint(labels_path):
    """dev / test 的 sample_id 不能有交集，否则自进化会污染测试集。"""
    import csv

    def ids(path: Path) -> set:
        with path.open(encoding="utf-8-sig", newline="") as fh:
            return {row["sample_id"].strip() for row in csv.DictReader(fh)}

    dev = ids(PROJECT_ROOT / "data" / "web_labels_dev.csv")
    test = ids(labels_path)
    assert dev and test
    assert not (dev & test), f"dev/test 有重叠样本：{sorted(dev & test)[:5]}"


def test_readme_data_paths_exist():
    """README 里以 data/ 开头、看起来是输入文件的路径必须真实存在。"""
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    # 只看出现在命令/反引号里的 data/ 路径，跳过明显是产物的 reports/
    candidates = set(re.findall(r"data/[A-Za-z0-9_./-]+\.(?:csv|jpg|png|mp4)", readme))
    assert candidates, "README 里没有解析到任何 data/ 路径，正则可能失效"
    missing = [p for p in sorted(candidates) if not (PROJECT_ROOT / p).exists()]
    assert not missing, f"README 引用了不存在的文件：{missing}"


def test_synthetic_samples_present():
    """合成样本与真实照片都要随仓库提供，否则复现不了报告数字。"""
    synth = list((PROJECT_ROOT / "data" / "synth").glob("*.jpg"))
    web = list((PROJECT_ROOT / "data" / "web_raw").glob("*.jpg"))
    assert len(synth) >= 49, f"data/synth 只有 {len(synth)} 张"
    assert len(web) >= 35, f"data/web_raw 只有 {len(web)} 张"

def test_only_one_active_version():
    """change_log 里同一时刻只能有一个 active，否则「当前生效版本」有歧义。"""
    import json

    data = json.loads((PROJECT_ROOT / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    active = [e for e in data.get("change_log", []) if e.get("status") == "active"]
    assert len(active) == 1, f"active 条目应唯一，实际 {[e.get('to') for e in active]}"
    assert active[0]["to"] == data["version"], "唯一 active 必须是当前版本"


def test_rules_snapshot_for_current_version():
    """当前版本应有规则库快照，回退才能连规则一起还原。"""
    import json

    data = json.loads((PROJECT_ROOT / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    snapshot = PROJECT_ROOT / "versions" / f"rules_{data['version']}.json"
    assert snapshot.exists(), f"缺 {snapshot.name}：回退到 {data['version']} 时规则库不会还原"


def test_inventory_and_compat_rules_parse():
    """试剂登记表与相容性规则必须能被真正解析，而不只是文件存在。"""
    sys.path.insert(0, str(PROJECT_ROOT / "src"))
    from lab_memory import HAZARD_CLASSES, LabInventory
    from reagent_rules import check_incompatibility, load_rules

    inventory = LabInventory(PROJECT_ROOT / "memory" / "lab_inventory.json")
    for item in inventory.items():
        assert item["hazard_class"] in HAZARD_CLASSES, f"{item['name']} 危害类别非法"
    rules = load_rules()
    assert rules["class_pairs"] and rules["named_pairs"]
    check_incompatibility(inventory.items(), rules)  # 不抛异常即可

def test_markdown_local_links_resolve():
    """文档里指向仓库内文件的相对链接必须真实存在（截图改名/文档移动最容易断）。"""
    candidates = [PROJECT_ROOT / "README.md", *sorted((PROJECT_ROOT / "docs").glob("*.md"))]
    broken = []
    for md in candidates:
        text = md.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", text):
            target = target.split("#")[0].strip()
            if not target or "://" in target or target.startswith("mailto:"):
                continue
            resolved = (md.parent / target).resolve()
            if not resolved.exists():
                broken.append(f"{md.relative_to(PROJECT_ROOT)} -> {target}")
    assert not broken, f"文档里有失效链接：{broken}"
