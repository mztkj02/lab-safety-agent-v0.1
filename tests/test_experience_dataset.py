"""经验数据集的自检：这些不变量一旦破了，「换模型继承经验」就变成自欺欺人。

重点不在覆盖率，而在这几条：
1. **不泄漏**：test 集的图/证据绝不能出现在经验包里，否则涨点全是背答案。
2. **不重叠**：dev 与 test 的 sample_id 无交集。
3. **格式通用**：JSONL 是纯 OpenAI chat 格式，任何框架/模型都能直接读。
4. **教训可执行**：每条纠错教训都得带具体画面特征，不能只说「别报 X」。
"""

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import experience_dataset as ds  # noqa: E402


# ------------------------------------------------------------------ 夹具

@pytest.fixture(scope="module")
def experience():
    path = ds.DATASET_DIR / "experience.json"
    if not path.exists():
        pytest.skip("尚未生成数据集，先跑 python src/experience_dataset.py")
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def dev_labels():
    return ds._load_labels(PROJECT_ROOT, "dev")


@pytest.fixture(scope="module")
def test_labels():
    return ds._load_labels(PROJECT_ROOT, "test")


def _read_jsonl(name: str):
    path = ds.DATASET_DIR / name
    if not path.exists():
        pytest.skip(f"缺少 {path}，先跑 python src/experience_dataset.py")
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _severity_codes():
    """SEVERITY_SPEC 是 [{code,label,meaning}] 列表，取值要取 code。"""
    return {item["code"] for item in ds.SEVERITY_SPEC}


# ------------------------------------------------------------------ 泄漏

def test_no_leakage_of_test_samples(experience, test_labels):
    """经验包里出现任何 test 样本 id 都是泄漏，必须直接失败。"""
    ds.check_no_leakage(experience, {label["sample_id"] for label in test_labels})


def test_dev_and_test_do_not_overlap(dev_labels, test_labels):
    dev_ids = {label["sample_id"] for label in dev_labels}
    test_ids = {label["sample_id"] for label in test_labels}
    assert dev_ids and test_ids
    assert not (dev_ids & test_ids), f"dev 与 test 重叠：{sorted(dev_ids & test_ids)[:5]}"


def test_leakage_check_actually_raises(experience):
    """反向验证：故意塞一个 test id，检查器必须抛错。

    没有这条，check_no_leakage 可能是个永远通过的空函数。
    """
    fake = json.loads(json.dumps(experience))
    fake["hard_negatives"].append({"sample_id": "LEAK_CANARY_001"})
    with pytest.raises(RuntimeError):
        ds.check_no_leakage(fake, {"LEAK_CANARY_001"})


def test_test_evidence_not_in_prompt_block(experience, test_labels):
    """连 test 的标注依据都不该出现在提示块里——那等于把答案抄进提示词。"""
    block = experience["prompt_block"]
    dev_ids = {label["sample_id"] for label in ds._load_labels(PROJECT_ROOT, "dev")}
    leaked = []
    for label in test_labels:
        evidence = (label["evidence"] or "").replace("【易混淆】", "").strip()
        if len(evidence) >= 20 and evidence in block:
            # dev 里恰好有同样描述的图不算泄漏，只要不是 test 独有的就行
            dev_same = any(
                (d["evidence"] or "").replace("【易混淆】", "").strip() == evidence
                for d in ds._load_labels(PROJECT_ROOT, "dev")
                if d["sample_id"] in dev_ids
            )
            if not dev_same:
                leaked.append((label["sample_id"], evidence[:40]))
    assert not leaked, f"test 标注依据泄漏进提示块：{leaked[:3]}"


# ------------------------------------------------------------------ 格式

@pytest.mark.parametrize("name", ["sft_dev.jsonl", "eval_test.jsonl", "corrections.jsonl"])
def test_jsonl_records_have_required_fields(name):
    records = _read_jsonl(name)
    assert records, f"{name} 是空的"
    for record in records:
        assert isinstance(record, dict)
        assert record.get("id")
        assert record.get("task")


def test_sft_records_are_openai_chat_format():
    """训练样本必须是任何框架都认的 role/content 结构。"""
    records = _read_jsonl("sft_dev.jsonl")
    for record in records:
        messages = record["messages"]
        assert [m["role"] for m in messages] == ["system", "user", "assistant"]
        for message in messages:
            assert isinstance(message["content"], str) and message["content"].strip()
        # assistant 必须是能直接解析的 JSON，否则微调学到的就是废话
        answer = json.loads(messages[-1]["content"])
        assert set(answer) == {"risk_type", "severity", "evidence", "location"}
        assert answer["risk_type"] in ds.RISK_LABELS


def test_sft_records_carry_experience_block(experience):
    """训练样本的 system 里必须带经验包，否则学不到「读经验包」这件事。"""
    records = _read_jsonl("sft_dev.jsonl")
    head = experience["prompt_block"][:80]
    assert all(head in record["messages"][0]["content"] for record in records)


def test_eval_records_do_not_contain_answer():
    """留出题绝不能把答案放在 messages 里，只能放 gold。"""
    records = _read_jsonl("eval_test.jsonl")
    for record in records:
        joined = " ".join(m["content"] for m in record["messages"])
        assert "assistant" not in [m["role"] for m in record["messages"]]
        # 允许出现 risk_type 列表（任务说明里本来就列了全部类别），
        # 但不能出现「答案：xxx」这类直给
        assert "答案" not in joined and "正确答案" not in joined
        assert record["gold"]["severity"] in _severity_codes()


def test_eval_records_use_zero_shot_system_prompt():
    records = _read_jsonl("eval_test.jsonl")
    for record in records:
        assert record["messages"][0]["content"] == ds._SYSTEM_ZERO_SHOT


# ------------------------------------------------------------------ 语义

def test_risk_type_and_severity_are_consistent(experience):
    """normal 必须配 normal 等级——这是判定口径第 5 条，也是统计误报率的前提。"""
    for record in _read_jsonl("eval_test.jsonl"):
        gold = record["gold"]
        if gold["risk_type"] == "normal":
            assert gold["severity"] == "normal", record["id"]
        else:
            assert gold["severity"] in ("low", "medium", "high"), record["id"]


def test_every_lesson_has_concrete_evidence(experience):
    """教训必须带具体画面特征，不能只是「看到类似画面别报 X」。

    第一版就是栽在这里：泛泛的建议对任何模型都没有增量信息。
    """
    lessons = experience["confusion_lessons"]
    assert lessons
    for lesson in lessons:
        if lesson["kind"] == "confirmed":
            continue  # 确认类教训本身就是「维持判定」，不需要 avoid_when
        if lesson["kind"] == "misclassification":
            # R11-EVAL-01：改判类的标注证据是「应报 correct 的依据」，不是「不要报」
            assert lesson["correct_evidence"], f"{lesson['lesson_id']} 缺少具体画面特征"
            assert all(len(text) >= 6 for text in lesson["correct_evidence"])
            assert not lesson["avoid_when"]
        else:
            assert lesson["avoid_when"], f"{lesson['lesson_id']} 缺少具体画面特征"
            assert all(len(text) >= 6 for text in lesson["avoid_when"])
        assert lesson["report_when"], f"{lesson['lesson_id']} 缺少「什么时候才真算」"


def test_lesson_kinds_are_valid(experience):
    for lesson in experience["confusion_lessons"]:
        assert lesson["kind"] in ("confirmed", "false_positive", "misclassification")
        assert lesson["support"] >= 1


def test_false_positive_lessons_come_first(experience):
    """误报教训最有价值，渲染时应该排在前面，别被确认类的噪声挤下去。"""
    kinds = [lesson["kind"] for lesson in experience["confusion_lessons"]]
    if "false_positive" in kinds:
        first_non_fp = next(i for i, k in enumerate(kinds) if k != "false_positive")
        assert all(k == "false_positive" for k in kinds[:first_non_fp])


def test_hard_negatives_are_all_normal(experience, dev_labels):
    """硬负样本必须是 dev 里判定为 normal 的图，否则会教模型「正常画面也有风险」。"""
    normal_ids = {l["sample_id"] for l in dev_labels if l["risk_type"] == "normal"}
    for item in experience["hard_negatives"]:
        assert item["sample_id"] in normal_ids, item["sample_id"]


def test_prompt_block_within_budget(experience):
    """提示块要塞进每一次调用，太长会挤占图片和正文的 token 预算。"""
    compact = experience["prompt_block"]
    assert 1000 <= len(compact) <= 6000, f"提示块 {len(compact)} 字符，超出预算"
    assert len(experience["prompt_block_full"]) >= len(compact)


def test_prompt_block_lists_all_risk_types(experience):
    block = experience["prompt_block"]
    for code, label in ds.RISK_LABELS.items():
        assert code in block and label in block, f"提示块缺少 {code}"


# ------------------------------------------------------------------ 一致性

def test_manifest_matches_files():
    manifest_path = ds.DATASET_DIR / "manifest.json"
    if not manifest_path.exists():
        pytest.skip("尚未生成 manifest")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for name, info in manifest.get("files", {}).items():
        path = ds.DATASET_DIR / name
        assert path.exists(), f"manifest 记录了 {name} 但文件不存在"
        assert path.stat().st_size == info["bytes"], f"{name} 大小与 manifest 不符"
        assert ds._sha256(path) == info["sha256"], f"{name} 内容已变但未重建 manifest"


def test_corrections_match_case_memory():
    """corrections.jsonl 必须与 memory/cases.json 条数一致，否则同步漏了。"""
    cases = ds._load_cases(PROJECT_ROOT)
    records = _read_jsonl("corrections.jsonl")
    assert len(records) == len(cases)
    assert {r["case_id"] for r in records} == {c["case_id"] for c in cases}


def test_stratified_limit_covers_all_classes():
    """--limit 冒烟测试必须覆盖全部类别，否则测不到风险判定能力。"""
    import experience_eval as ev

    records = _read_jsonl("eval_test.jsonl")
    available = {r["gold"]["risk_type"] for r in records}
    sample = ev.stratified_limit(records, len(available))
    classes = {r["gold"]["risk_type"] for r in sample}
    assert len(sample) == len(available)
    assert classes == available, f"分层抽样漏了类别：{available - classes}"
