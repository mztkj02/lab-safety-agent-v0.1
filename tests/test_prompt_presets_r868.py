"""r868：提示词模板（内置预设 + 用户自定义）——模块 / API / GUI 回归。

覆盖：
- configs/prompt_templates.json：7 个内置模板（v31/v32 全文逐字、统一 bbox prompt、
  r867 四份国产/小模型适配短版）与 user_templates=[] 结构；
- src/prompt_templates.py：load/save（原子写 + .bak 备份）、list/get、同名冲突拒绝、
  按 id 更新、user_<slug> 生成、删除（仅 user_*）、复制内置、只读内置、校验；
- API：GET /api/prompt_templates（默认摘要 / ?full=1 全文）、POST 保存/更新、
  DELETE 仅 user_*、POST /<id>/copy；200/400/404 与落盘持久化；
- GUI：设置页入口 + 提示词模板弹窗的 DOM 结构、事件接线、转义与 390px 不溢出约束。
真实浏览器（Edge headless CDP）验证见 reports/fusion/qa/prompt_presets_r868_verify.mjs
与报告 reports/fusion/vlm_bench_r865/adapters/presets_r868.md。
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT / "app", ROOT / "src"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import prompt_templates as pt  # noqa: E402

CONFIG = ROOT / "configs" / "prompt_templates.json"
PROMPT_DIR = ROOT / "reports" / "fusion" / "resident_optimizer" / "risk_recall"
ADAPTER_DIR = ROOT / "reports" / "fusion" / "vlm_bench_r865" / "adapters" / "prompts"
PROTOCOL = ROOT / "reports" / "fusion" / "vlm_bench_r865" / "PROTOCOL.md"

REQUIRED_IDS = [
    "risk_v31_default",
    "risk_v32_alt",
    "bbox_v3_container",
    "risk_glm4v_short",
    "bbox_qwen25vl_short",
    "risk_qwen25vl_short",
    "bbox_gemini_norm",
]
ADAPTER_MAP = {
    "risk_glm4v_short": "glm4v_risk_v1.md",
    "bbox_qwen25vl_short": "qwen25vl_bbox_v1.md",
    "risk_qwen25vl_short": "qwen25vl_risk_v1.md",
    "bbox_gemini_norm": "gemini_bbox_v1.md",
}
LLM_ENV_KEYS = (
    "SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL", "SAFETY_LLM_IMAGE_FORMAT",
)


def _config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def _builtin_text(template_id: str) -> str:
    return next(t["text"] for t in _config()["templates"] if t["id"] == template_id)


def _protocol_bbox_text() -> str:
    text = PROTOCOL.read_text(encoding="utf-8")
    marker = "**统一 prompt**（逐字用，只换 image）："
    start = text.index(marker)
    open_fence = text.index("```", start)
    close_fence = text.index("```", open_fence + 3)
    return text[open_fence + 3:close_fence].strip("\n")


@pytest.fixture()
def store(tmp_path: Path) -> Path:
    """隔离的模板库副本（不读写真实 configs）。"""
    path = tmp_path / "configs" / "prompt_templates.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(CONFIG, path)
    return path


@pytest.fixture()
def api_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for key in LLM_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    root = tmp_path / "proj"
    (root / "ui").mkdir(parents=True)
    shutil.copyfile(ROOT / "ui" / "index.html", root / "ui" / "index.html")
    (root / "configs").mkdir()
    for name in ("prompt_templates.json", "strategy_current.json", "model_registry.json"):
        shutil.copyfile(ROOT / "configs" / name, root / "configs" / name)
    return root


@pytest.fixture()
def client(api_project: Path):
    pytest.importorskip("flask")
    from server import create_app

    return create_app(api_project).test_client()


# =========================================================================== 内置模板配置


def test_builtin_config_contract_and_user_templates_empty():
    cfg = _config()
    assert cfg["schema"] == "prompt_templates_v1"
    assert cfg["user_templates"] == [], "仓库里的默认配置不应带用户模板"
    templates = cfg["templates"]
    assert [t["id"] for t in templates] == REQUIRED_IDS
    for tpl in templates:
        assert tpl["builtin"] is True
        assert tpl["task"] in ("risk", "bbox")
        assert isinstance(tpl["name"], str) and tpl["name"].strip()
        assert isinstance(tpl["provider"], str) and tpl["provider"]
        assert isinstance(tpl["model"], str) and tpl["model"]
        assert isinstance(tpl["notes"], str) and tpl["notes"]
        assert isinstance(tpl["text"], str) and 0 < len(tpl["text"]) <= pt.MAX_TEXT_LEN
    # 任务分布：4 个 risk（v31/v32/GLM/Qwen）+ 3 个 bbox（统一/Qwen/Gemini）
    tasks = [t["task"] for t in templates]
    assert tasks.count("risk") == 4 and tasks.count("bbox") == 3
    by_id = {t["id"]: t for t in templates}
    assert by_id["risk_v31_default"]["provider"] == "commandcode"
    assert by_id["risk_v31_default"]["model"] == "deepseek/deepseek-v4.1-flash"
    assert by_id["risk_v32_alt"]["provider"] == "commandcode"
    assert by_id["bbox_v3_container"]["provider"] == "commandcode"
    assert by_id["risk_glm4v_short"]["provider"] == "zhipu"
    assert by_id["risk_glm4v_short"]["model"] == "glm-4v-flash"
    assert by_id["bbox_qwen25vl_short"]["provider"] == "ollama"
    assert by_id["bbox_qwen25vl_short"]["model"] == "qwen2.5vl:3b"
    assert by_id["risk_qwen25vl_short"]["provider"] == "ollama"
    assert by_id["bbox_gemini_norm"]["provider"] == "gemini"
    assert by_id["bbox_gemini_norm"]["model"] == "gemini-3.5-flash-lite"


def test_risk_v31_and_v32_texts_are_full_source_files():
    by_id = {t["id"]: t for t in _config()["templates"]}
    v31 = (PROMPT_DIR / "prompt_v31_blind_only_r816.md").read_bytes().decode("utf-8")
    v32 = (PROMPT_DIR / "prompt_v32_blind_only_r822.md").read_bytes().decode("utf-8")
    assert by_id["risk_v31_default"]["text"] == v31, "v31 必须是源文件全文（含换行，逐字）"
    assert by_id["risk_v32_alt"]["text"] == v32, "v32 必须是源文件全文（逐字）"
    # r865 冻结的 v31 prompt sha256（qwen_local / gemini_lite REPORT 记录）
    assert hashlib.sha256(by_id["risk_v31_default"]["text"].encode("utf-8")).hexdigest() == (
        "62afdc19af041723f81c38446db513e1062dfbc8611b2a6eaacad98374510fb9"
    )
    # 关键 guard 文案在全文里（不是摘要）
    for needle in ("Stage 1 候选", "Stage 2", "reagent_management guard", "flammable_near_heat guard", "最终自检"):
        assert needle in by_id["risk_v31_default"]["text"]
        assert needle in by_id["risk_v32_alt"]["text"]


def test_bbox_v3_text_is_protocol_section1_verbatim():
    text = _builtin_text("bbox_v3_container")
    assert text == _protocol_bbox_text()
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == (
        "f19fe5c35e3f9f6f28410b4834d82e6fffc2a75a849f049e4e11cbc7d085a29e"
    )
    for needle in ("container-only tight", "整瓶全形", "不框：仪器", "xyxy 用图像像素坐标"):
        assert needle in text


@pytest.mark.parametrize("template_id,filename", sorted(ADAPTER_MAP.items()))
def test_r867_adapter_templates_copy_adapter_prompt_text(template_id: str, filename: str):
    """r867 已写好的 4 份短 prompt：模板正文逐字复制其文件，notes 指明来源路径。"""
    source = ADAPTER_DIR / filename
    assert source.is_file(), f"r867 适配 prompt 缺失：{source}"
    by_id = {t["id"]: t for t in _config()["templates"]}
    tpl = by_id[template_id]
    assert tpl["text"] == source.read_text(encoding="utf-8").rstrip("\n")
    assert f"reports/fusion/vlm_bench_r865/adapters/prompts/{filename}" in tpl["notes"]
    assert len(tpl["text"]) < 1200, "适配短版应保持短小（GLM 1024 token / 小模型上下文受限）"


# =========================================================================== 模块：读取与查询


def test_list_and_get_builtin_templates(store: Path):
    full = pt.list_templates(path=store, full=True)
    assert [t["id"] for t in full] == REQUIRED_IDS
    assert all(t["builtin"] is True and "text" in t for t in full)
    assert all(t["text_len"] == len(t["text"]) for t in full)

    summary = pt.list_templates(path=store, full=False)
    assert all("text" not in t for t in summary)
    assert all(t["text_len"] > 0 for t in summary)

    one = pt.get_template("risk_v31_default", path=store)
    assert one["id"] == "risk_v31_default" and one["builtin"] is True
    assert one["text"] == _builtin_text("risk_v31_default")
    assert pt.get("bbox_gemini_norm", path=store)["task"] == "bbox"


@pytest.mark.parametrize("bad_id", ["", "nope", "user_missing", "../configs/prompt_templates.json", "user_a/b", "user_a\\b", "user_..x"])
def test_get_rejects_missing_or_unsafe_ids(store: Path, bad_id: str):
    with pytest.raises(pt.PromptTemplateError):
        pt.get_template(bad_id, path=store)


def test_missing_store_is_empty_and_corrupt_store_is_not_overwritten(tmp_path: Path):
    empty = tmp_path / "none.json"
    assert pt.load_store(path=empty)["templates"] == []
    assert pt.list_templates(path=empty) == []

    corrupt = tmp_path / "bad.json"
    corrupt.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(pt.PromptTemplateError):
        pt.load_store(path=corrupt)
    with pytest.raises(pt.PromptTemplateError):
        pt.save_user_template("x", "risk", "正文", path=corrupt)
    assert corrupt.read_text(encoding="utf-8") == "{not valid json", "损坏文件不能被静默覆盖"
    assert not list(tmp_path.glob(".*.tmp"))


# =========================================================================== 模块：保存 / 覆盖 / 备份


def test_save_user_template_creates_user_slug_and_atomic_backup(store: Path):
    before = store.read_bytes()
    saved = pt.save_user_template(
        "My Lab Prompt", "risk", "你是实验室审查员，只输出 JSON。",
        provider="openai", model="gpt-4o-mini", notes="r868 test", path=store,
    )
    assert saved["id"] == "user_my-lab-prompt"
    assert saved["builtin"] is False
    assert saved["created"] is True
    assert saved["task"] == "risk" and saved["task_label"] == "风险盲评"
    assert saved["provider"] == "openai" and saved["model"] == "gpt-4o-mini"
    assert saved["text"] == "你是实验室审查员，只输出 JSON。"
    assert saved["text_len"] == len(saved["text"])
    assert saved["created_at"] and saved["updated_at"]

    # 原子写 + 备份：.bak 是写入前旧内容，无残留临时文件
    backup = store.with_name(store.name + ".bak")
    assert backup.is_file() and backup.read_bytes() == before
    assert not list(store.parent.glob(".*.tmp"))
    disk = json.loads(store.read_text(encoding="utf-8"))
    assert len(disk["templates"]) == 7 and len(disk["user_templates"]) == 1
    assert disk["user_templates"][0]["id"] == "user_my-lab-prompt"

    # 重新加载可见
    listed = pt.list_templates(path=store, full=False)
    assert len(listed) == 8 and listed[-1]["id"] == "user_my-lab-prompt"
    assert pt.get_template("user_my-lab-prompt", path=store)["text"] == saved["text"]


def test_new_same_name_is_rejected_ignoring_case_and_extra_spaces(store: Path):
    first = pt.save_user_template("Lab Reviewer", "risk", "第一版", path=store)
    before = store.read_bytes()
    with pytest.raises(pt.PromptTemplateError) as err:
        pt.save_user_template(
            "  lab   reviewer  ", "bbox", "第二版",
            provider="zhipu", model="glm-4v-flash", path=store,
        )
    assert "同名" in str(err.value)
    assert store.read_bytes() == before, "同名冲突失败不能改盘"
    users = pt.load_store(path=store)["user_templates"]
    assert len(users) == 1 and users[0]["text"] == "第一版" and users[0]["task"] == "risk"
    assert users[0]["created_at"] == first["created_at"]

    # 只有显式带 template_id 才允许更新（名称按新输入归一化）
    second = pt.save_user_template(
        "  lab   reviewer  ", "bbox", "第二版",
        provider="zhipu", model="glm-4v-flash", template_id=first["id"], path=store,
    )
    assert second["id"] == first["id"]
    assert second["created"] is False
    assert second["name"] == "lab reviewer"  # 名称按新输入更新，但 id 不变
    assert second["task"] == "bbox" and second["text"] == "第二版"
    users = pt.load_store(path=store)["user_templates"]
    assert len(users) == 1
    assert users[0]["id"] == first["id"] and users[0]["text"] == "第二版"
    assert users[0]["created_at"] == first["created_at"]
    # 第二次写入后 .bak 是第一次保存的内容
    bak = json.loads(store.with_name(store.name + ".bak").read_text(encoding="utf-8"))
    assert bak["user_templates"][0]["text"] == "第一版"


def test_chinese_name_gets_safe_user_slug_and_rejects_duplicate(store: Path):
    a = pt.save_user_template("我的试剂模板", "risk", "第一版正文", path=store)
    assert re.fullmatch(r"user_tpl-[0-9a-f]{8}", a["id"]), a["id"]
    before = store.read_bytes()
    with pytest.raises(pt.PromptTemplateError):
        pt.save_user_template("我的试剂模板", "risk", "第二版正文", path=store)
    assert store.read_bytes() == before
    b = pt.save_user_template("我的试剂模板", "risk", "第二版正文", template_id=a["id"], path=store)
    assert b["id"] == a["id"] and b["created"] is False
    assert len(pt.load_store(path=store)["user_templates"]) == 1
    # 中文 slug 冲突的不同名字也不会撞 id
    c = pt.save_user_template("我的容器模板", "bbox", "另一个模板", path=store)
    assert c["id"] != a["id"] and c["id"].startswith("user_tpl-")


def test_ascii_slug_collision_gets_hash_suffix(store: Path):
    a = pt.save_user_template("A B", "risk", "one", path=store)
    b = pt.save_user_template("A-B", "risk", "two", path=store)
    assert a["id"] == "user_a-b"
    assert b["id"] != a["id"] and b["id"].startswith("user_a-b-")
    assert len(pt.load_store(path=store)["user_templates"]) == 2


def test_update_by_template_id_can_rename_and_guards_duplicates(store: Path):
    a = pt.save_user_template("Alpha", "risk", "aaa", path=store)
    b = pt.save_user_template("Beta", "bbox", "bbb", path=store)
    renamed = pt.save_user_template(
        "Alpha Renamed", "bbox", "aaa v2", template_id=a["id"], path=store,
    )
    assert renamed["id"] == a["id"] and renamed["name"] == "Alpha Renamed"
    assert renamed["created"] is False
    assert len(pt.load_store(path=store)["user_templates"]) == 2

    # 改名撞到另一个用户模板 → 400 类错误，不产生重复
    with pytest.raises(pt.PromptTemplateError):
        pt.save_user_template("beta", "risk", "clash", template_id=a["id"], path=store)
    # 目标是内置 → 只读错误
    with pytest.raises(pt.BuiltinTemplateError):
        pt.save_user_template("X", "risk", "x", template_id="risk_v31_default", path=store)
    # 目标用户不存在 → NotFound
    with pytest.raises(pt.TemplateNotFoundError):
        pt.save_user_template("X", "risk", "x", template_id="user_does-not-exist", path=store)
    assert [t["id"] for t in pt.load_store(path=store)["user_templates"]] == [a["id"], b["id"]]


def test_user_template_count_limit(store: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(pt, "MAX_USER_TEMPLATES", 2)
    one = pt.save_user_template("one", "risk", "1", path=store)
    pt.save_user_template("two", "risk", "2", path=store)
    with pytest.raises(pt.PromptTemplateError):
        pt.save_user_template("three", "risk", "3", path=store)
    # 限额满时同名新建也不能借覆盖绕过；显式 id 更新仍允许
    with pytest.raises(pt.PromptTemplateError) as err:
        pt.save_user_template("one", "risk", "1b", path=store)
    assert "同名" in str(err.value)
    assert pt.save_user_template(
        "one", "risk", "1b", template_id=one["id"], path=store,
    )["id"] == "user_one"


def test_text_length_boundary(store: Path):
    ok = "x" * pt.MAX_TEXT_LEN
    saved = pt.save_user_template("Exact Max", "risk", ok, path=store)
    assert saved["text_len"] == pt.MAX_TEXT_LEN
    assert pt.get_template(saved["id"], path=store)["text"] == ok
    before = store.read_bytes()
    with pytest.raises(pt.PromptTemplateError):
        pt.save_user_template("Too Long", "risk", "x" * (pt.MAX_TEXT_LEN + 1), path=store)
    assert store.read_bytes() == before, "校验失败不应写盘"


@pytest.mark.parametrize(
    "kwargs,needle",
    [
        ({"name": "", "task": "risk", "text": "正文"}, "名称"),
        ({"name": "   ", "task": "risk", "text": "正文"}, "名称"),
        ({"name": "x" * 81, "task": "risk", "text": "正文"}, "名称"),
        ({"name": "bad\nname", "task": "risk", "text": "正文"}, "名称"),
        ({"name": "ok", "task": "other", "text": "正文"}, "task"),
        ({"name": "ok", "task": "risk", "text": ""}, "text"),
        ({"name": "ok", "task": "risk", "text": " \n\t "}, "text"),
        ({"name": "ok", "task": "risk", "text": 123}, "text"),
        ({"name": "ok", "task": "risk", "text": "a\x00b"}, "NUL"),
        ({"name": "ok", "task": "bbox", "text": "正文", "provider": "p" * 121}, "provider"),
        ({"name": "ok", "task": "bbox", "text": "正文", "model": "m" * 121}, "model"),
        ({"name": "ok", "task": "bbox", "text": "正文", "notes": "n" * 501}, "notes"),
    ],
)
def test_save_validation_rejects_bad_fields_without_writing(store: Path, kwargs: dict, needle: str):
    before = store.read_bytes()
    with pytest.raises(pt.PromptTemplateError) as err:
        pt.save_user_template(path=store, **kwargs)
    assert needle.lower() in str(err.value).lower()
    assert store.read_bytes() == before
    assert pt.load_store(path=store)["user_templates"] == []


# =========================================================================== 模块：删除 / 复制 / 重置


def test_delete_only_user_templates(store: Path):
    u = pt.save_user_template("To Delete", "risk", "bye", path=store)
    removed = pt.delete_user_template(u["id"], path=store)
    assert removed["id"] == u["id"] and removed["text"] == "bye"
    assert [t["id"] for t in pt.list_templates(path=store)] == REQUIRED_IDS
    with pytest.raises(pt.TemplateNotFoundError):
        pt.delete_user_template(u["id"], path=store)

    # 内置只读：删除被拒绝，内置原样保留
    with pytest.raises(pt.BuiltinTemplateError):
        pt.delete_user_template("risk_v31_default", path=store)
    assert pt.get_template("risk_v31_default", path=store)["text"] == _builtin_text("risk_v31_default")
    for bad in ("../x", "user_a/b", "user_..", ""):
        with pytest.raises(pt.PromptTemplateError):
            pt.delete_user_template(bad, path=store)


def test_copy_builtin_creates_distinct_user_copies(store: Path):
    copy1 = pt.copy_builtin_to_user("risk_v31_default", path=store)
    assert copy1["id"].startswith("user_") and copy1["builtin"] is False
    assert copy1["copied_from"] == "risk_v31_default"
    assert copy1["text"] == _builtin_text("risk_v31_default")
    assert copy1["name"] == "风险盲评 v3.1（默认基线）（副本）"
    assert copy1["task"] == "risk" and copy1["provider"] == "commandcode"

    copy2 = pt.copy_builtin_to_user("risk_v31_default", path=store)
    assert copy2["id"] != copy1["id"]
    assert copy2["name"] == "风险盲评 v3.1（默认基线）（副本 2）"
    assert len(pt.load_store(path=store)["user_templates"]) == 2
    # 原内置不变
    assert pt.get_template("risk_v31_default", path=store)["text"] == _builtin_text("risk_v31_default")

    # 用户模板不是复制源；不存在/非法 id 报错
    with pytest.raises(pt.BuiltinTemplateError):
        pt.copy_builtin_to_user(copy1["id"], path=store)
    with pytest.raises(pt.TemplateNotFoundError):
        pt.copy_builtin_to_user("nope", path=store)
    with pytest.raises(pt.PromptTemplateError):
        pt.copy_builtin_to_user("../risk_v31_default", path=store)


def test_copy_with_explicit_name_conflict_is_rejected(store: Path):
    first = pt.copy_builtin_to_user("bbox_gemini_norm", name="Gemini 小样本", path=store)
    before = store.read_bytes()
    with pytest.raises(pt.PromptTemplateError) as err:
        pt.copy_builtin_to_user("bbox_gemini_norm", name="Gemini 小样本", path=store)
    assert "同名" in str(err.value)
    assert store.read_bytes() == before
    assert pt.get_template(first["id"], path=store)["text"] == first["text"]
    assert len(pt.load_store(path=store)["user_templates"]) == 1


def test_reset_builtin_is_readonly_and_preserves_user_templates(store: Path):
    u = pt.save_user_template("Keep Me", "risk", "mine", path=store)
    original = _builtin_text("risk_v32_alt")
    result = pt.reset_builtin(path=store)
    assert result["restored"] == REQUIRED_IDS and result["count"] == 7
    assert result["user_templates_preserved"] == 1
    assert pt.get_template("risk_v32_alt", path=store)["text"] == original
    assert pt.get_template(u["id"], path=store)["text"] == "mine"
    assert "只读" in result["note"]


def test_load_store_skips_bad_and_duplicate_entries(tmp_path: Path):
    path = tmp_path / "mixed.json"
    good = {"id": "user_ok", "name": "OK", "task": "risk", "text": "hello", "builtin": False}
    payload = {
        "schema": "prompt_templates_v1",
        "templates": [
            {"id": "user_wrong_side", "name": "x", "task": "risk", "text": "x"},
            {"id": "bad task", "name": "x", "task": "risk", "text": "x"},
        ],
        "user_templates": [
            good,
            dict(good),  # duplicate id
            {"id": "builtin_side", "name": "x", "task": "risk", "text": "x"},
            {"id": "user_bad", "name": "x", "task": "nope", "text": "x"},
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    loaded = pt.load_store(path=path)
    assert loaded["templates"] == []
    assert [t["id"] for t in loaded["user_templates"]] == ["user_ok"]


# =========================================================================== API


def _ids(client) -> list[str]:
    resp = client.get("/api/prompt_templates")
    assert resp.status_code == 200
    return [t["id"] for t in resp.get_json()["templates"]]


def test_api_get_list_summary_and_full(client):
    resp = client.get("/api/prompt_templates")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["ok"] is True
    assert data["count"] == 7 and data["builtin_count"] == 7 and data["user_count"] == 0
    assert [t["id"] for t in data["templates"]] == REQUIRED_IDS
    assert data["max_text_len"] == pt.MAX_TEXT_LEN == 20000
    # r896 PT-04: /api/analyze 已接可选 template_id；未传模板时仍走 strategy_current 原提示词。
    assert data["pipeline_wired"] is True, "模板库已接 /api/analyze 的可选 template_id"
    assert "strategy_current.json" in data["note"]
    for item in data["templates"]:
        assert "text" not in item, "默认摘要不给全文"
        for key in ("name", "task", "provider", "model", "builtin", "updated_at", "text_len", "notes"):
            assert key in item
        assert item["text_len"] > 0

    full = client.get("/api/prompt_templates?full=1")
    assert full.status_code == 200
    fdata = full.get_json()
    assert all("text" in t for t in fdata["templates"])
    by_id = {t["id"]: t for t in fdata["templates"]}
    assert by_id["risk_v31_default"]["text"] == _builtin_text("risk_v31_default")
    assert by_id["bbox_v3_container"]["text"] == _builtin_text("bbox_v3_container")
    assert "text" not in client.get("/api/prompt_templates?full=0").get_json()["templates"][0]


def test_api_post_create_update_and_persist(client, api_project: Path):
    resp = client.post("/api/prompt_templates", json={
        "name": "实验室自定义", "task": "risk", "text": "只输出 JSON。",
        "provider": "openai", "model": "gpt-4o-mini", "notes": "api test",
    })
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["ok"] is True and data["id"].startswith("user_") and data["created"] is True
    tid = data["id"]
    assert data["template"]["text"] == "只输出 JSON。"
    assert data["template"]["builtin"] is False

    listing = client.get("/api/prompt_templates?full=1").get_json()
    assert listing["user_count"] == 1
    saved = next(t for t in listing["templates"] if t["id"] == tid)
    assert saved["text"] == "只输出 JSON。" and saved["provider"] == "openai"

    # 同名新建（无 id）→ 400；原正文、数量、id 均不变，绝不静默覆盖
    resp2 = client.post("/api/prompt_templates", json={
        "name": "实验室自定义", "task": "bbox", "text": "第二版正文",
    })
    assert resp2.status_code == 400
    conflict = resp2.get_json()
    assert conflict["ok"] is False and "同名" in conflict["error"]
    after_conflict = client.get("/api/prompt_templates?full=1").get_json()
    assert after_conflict["user_count"] == 1
    same = next(t for t in after_conflict["templates"] if t["id"] == tid)
    assert same["text"] == "只输出 JSON。" and same["task"] == "risk"

    # 带 id 更新：改名 + 改正文，id 不变
    resp3 = client.post("/api/prompt_templates", json={
        "id": tid, "name": "改名后的模板", "task": "risk", "text": "第三版",
    })
    assert resp3.status_code == 200 and resp3.get_json()["id"] == tid
    assert resp3.get_json()["template"]["name"] == "改名后的模板"
    assert resp3.get_json()["template"]["text"] == "第三版"

    # 落盘：新 app 实例仍读得到（不依赖进程内状态）
    from server import create_app
    client2 = create_app(api_project).test_client()
    again = client2.get("/api/prompt_templates?full=1").get_json()
    assert again["user_count"] == 1
    assert again["templates"][-1]["id"] == tid and again["templates"][-1]["text"] == "第三版"
    assert (api_project / "configs" / "prompt_templates.json.bak").is_file()


def test_api_post_validation_errors(client):
    valid = {"name": "ok", "task": "risk", "text": "正文"}
    bad_payloads = [
        {},
        {"name": "", "task": "risk", "text": "正文"},
        {"name": "x" * 81, "task": "risk", "text": "正文"},
        {"name": "bad\nname", "task": "risk", "text": "正文"},
        {"name": "ok", "task": "other", "text": "正文"},
        {"name": "ok", "task": "risk", "text": ""},
        {"name": "ok", "task": "risk", "text": "   "},
        {"name": "ok", "task": "risk", "text": "x" * 20001},
        {"name": "ok", "task": "risk", "text": 123},
        {"name": "ok", "task": "risk", "text": "正文", "provider": "p" * 121},
        {"name": "ok", "task": "risk", "text": "正文", "model": "m" * 121},
        {"name": "ok", "task": "risk", "text": "正文", "notes": "n" * 501},
        dict(valid, id="risk_v31_default"),
        dict(valid, id="user_does-not-exist"),
        dict(valid, id="user_../evil"),
    ]
    for payload in bad_payloads:
        resp = client.post("/api/prompt_templates", json=payload)
        expected = 404 if payload.get("id") == "user_does-not-exist" else 400
        assert resp.status_code == expected, (payload, resp.status_code, resp.get_data(as_text=True))
        body = resp.get_json()
        assert body["ok"] is False and body["error"]
    assert _ids(client) == REQUIRED_IDS
    assert client.get("/api/prompt_templates").get_json()["user_count"] == 0

    # 非对象 JSON / 坏 JSON 也是 400，不写盘
    assert client.post("/api/prompt_templates", json=["not", "object"]).status_code == 400
    assert client.post("/api/prompt_templates", data="{bad", content_type="application/json").status_code == 400
    assert client.get("/api/prompt_templates").get_json()["user_count"] == 0


def test_api_delete_user_only(client):
    tid = client.post("/api/prompt_templates", json={"name": "Temp", "task": "risk", "text": "x"}).get_json()["id"]
    resp = client.delete(f"/api/prompt_templates/{tid}")
    assert resp.status_code == 200
    assert resp.get_json()["ok"] is True and resp.get_json()["deleted"] == tid
    assert tid not in _ids(client)
    assert client.delete(f"/api/prompt_templates/{tid}").status_code == 404

    # 内置不可删
    protected = client.delete("/api/prompt_templates/risk_v31_default")
    assert protected.status_code == 400
    assert "只读" in protected.get_json()["error"]
    assert "risk_v31_default" in _ids(client)
    # 非法 id / 路径穿越：handler 内非法 id → 400，不存在 → 404；
    # 编码斜杠会在 Flask 路由层被拒（404/405），同样不会触达模板库。
    assert client.delete("/api/prompt_templates/user_..").status_code == 400
    assert client.delete("/api/prompt_templates/nope").status_code == 404
    assert client.delete("/api/prompt_templates/user_a%2F..%2Fb").status_code in (400, 404, 405)
    assert "risk_v31_default" in _ids(client) and len(_ids(client)) == 7


def test_api_copy_builtin_then_edit_and_delete(client):
    c1 = client.post("/api/prompt_templates/risk_v31_default/copy")
    assert c1.status_code == 200
    d1 = c1.get_json()
    assert d1["ok"] is True and d1["copied_from"] == "risk_v31_default"
    id1 = d1["id"]
    assert id1.startswith("user_") and d1["template"]["text"] == _builtin_text("risk_v31_default")
    assert d1["template"]["name"].endswith("（副本）")

    c2 = client.post("/api/prompt_templates/risk_v31_default/copy", json={})
    assert c2.status_code == 200
    id2 = c2.get_json()["id"]
    assert id2 != id1 and c2.get_json()["template"]["name"].endswith("（副本 2）")
    assert client.get("/api/prompt_templates").get_json()["user_count"] == 2

    # 复制后编辑保存（用 copy 返回的 id）
    edited_text = "我改过的提示词：只输出 JSON。"
    up = client.post("/api/prompt_templates", json={
        "id": id1, "name": "我的风险提示词", "task": "risk", "text": edited_text,
        "provider": "commandcode", "model": "deepseek/deepseek-v4.1-flash",
    })
    assert up.status_code == 200 and up.get_json()["id"] == id1
    full = {t["id"]: t for t in client.get("/api/prompt_templates?full=1").get_json()["templates"]}
    assert full[id1]["text"] == edited_text and full[id1]["name"] == "我的风险提示词"
    assert full["risk_v31_default"]["text"] == _builtin_text("risk_v31_default"), "内置不被副本编辑影响"

    # copy 用户模板 / 不存在的内置 → 400 / 404
    assert client.post(f"/api/prompt_templates/{id2}/copy").status_code == 400
    assert client.post("/api/prompt_templates/nope/copy").status_code == 404
    assert client.post("/api/prompt_templates/user_../copy").status_code == 400
    assert client.post("/api/prompt_templates/user_..%2Fevil/copy").status_code in (400, 404, 405)

    # 删除副本，内置仍在
    assert client.delete(f"/api/prompt_templates/{id1}").status_code == 200
    assert client.delete(f"/api/prompt_templates/{id2}").status_code == 200
    assert _ids(client) == REQUIRED_IDS


def test_api_copy_with_explicit_name_conflict_is_400(client):
    a = client.post("/api/prompt_templates/bbox_v3_container/copy", json={"name": "我的容器框"}).get_json()
    assert a["ok"] is True and a["created"] is True
    before_text = a["template"]["text"]
    b = client.post("/api/prompt_templates/bbox_v3_container/copy", json={"name": "我的容器框"}).get_json()
    assert b["ok"] is False and "同名" in b["error"]
    listing = client.get("/api/prompt_templates?full=1").get_json()
    assert listing["user_count"] == 1
    assert next(t for t in listing["templates"] if t["id"] == a["id"])["text"] == before_text


def test_api_works_without_template_config_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """旧项目/临时目录没有 prompt_templates.json 时：GET 仍 200（空库），保存后自动建文件。"""
    for key in LLM_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    import shutil as _shutil
    root = tmp_path / "legacy"
    (root / "ui").mkdir(parents=True)
    _shutil.copyfile(ROOT / "ui" / "index.html", root / "ui" / "index.html")
    (root / "configs").mkdir()
    _shutil.copyfile(ROOT / "configs" / "strategy_current.json", root / "configs" / "strategy_current.json")
    from server import create_app
    c = create_app(root).test_client()
    data = c.get("/api/prompt_templates").get_json()
    assert data["ok"] is True and data["count"] == 0 and data["templates"] == []
    created = c.post("/api/prompt_templates", json={"name": "First", "task": "risk", "text": "正文"}).get_json()
    assert created["id"] == "user_first"
    assert (root / "configs" / "prompt_templates.json").is_file()
    assert c.get("/api/prompt_templates").get_json()["user_count"] == 1


# =========================================================================== GUI（HTML/DOM 结构 + 接线契约）


class _TagCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict[str, str]]] = []

    def handle_starttag(self, tag, attrs):  # noqa: ANN001
        self.tags.append((tag, {k: ("" if v is None else v) for k, v in attrs}))


def _dom(html: str) -> tuple[dict[str, tuple[str, dict[str, str]]], list[tuple[str, dict[str, str]]]]:
    parser = _TagCollector()
    parser.feed(html)
    by_id = {a["id"]: (t, a) for t, a in parser.tags if "id" in a}
    return by_id, parser.tags


def test_gui_settings_entry_and_prompt_dialog_dom(client):
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    by_id, _tags = _dom(html)

    # 设置页入口（不是新 tab）
    assert by_id["settingsOpenPrompts"][0] == "button"
    assert "tab-prompts" not in html
    panel_start = html.index('id="panel-settings"')
    panel_end = html.index('id="panel-report"')
    assert 'id="settingsOpenPrompts"' in html[panel_start:panel_end]
    assert "提示词模板" in html[panel_start:panel_end]

    # 弹窗结构 / 可访问性
    assert by_id["promptTemplates"][0] == "dialog"
    dialog_attrs = by_id["promptTemplates"][1]
    assert dialog_attrs.get("aria-labelledby") == "ptTitle"
    assert by_id["ptTitle"][0] == "h2"
    assert by_id["ptList"][0] == "div"
    assert by_id["ptEditor"][0] == "div" and "hidden" in by_id["ptEditor"][1]
    assert by_id["ptMsg"][0] == "div" and by_id["ptMsg"][1].get("aria-live") == "polite"
    assert by_id["ptNew"][0] == "button"
    # 筛选按钮 3 个：全部 / 内置 / 我的模板
    filters = [a for _t, a in _tags if "data-pt-filter" in a]
    assert sorted(a["data-pt-filter"] for a in filters) == ["all", "builtin", "user"]
    # 弹窗内有关闭按钮（既有 data-close 机制）
    dialog_html = html[html.index('<dialog id="promptTemplates"'):html.index("</dialog>", html.index('<dialog id="promptTemplates"'))]
    assert "data-close" in dialog_html
    # r896 final-integrations：server 已接 /api/analyze 的 template_id；旧“模板仅参考”文案过时。
    assert "模板库不会自动改分析提示词" in dialog_html
    assert "本次分析使用的提示词模板" in dialog_html


def test_gui_prompt_templates_js_wiring_and_escaping(client):
    html = client.get("/").get_data(as_text=True)
    script = html[html.index("<script>"):]
    # 读取全文 + CRUD 接线（都用既有 api() / fetch 相对路径）
    assert "/api/prompt_templates?full=1" in script
    assert "/api/prompt_templates/${encodeURIComponent(" in script  # DELETE / copy 拼 id 时编码
    assert "method: 'DELETE'" in script
    assert "method: 'POST'" in script
    assert "/copy`" in script
    assert "openPromptTemplates" in script and "loadPromptTemplates" in script
    assert "ptEditing" in script and "ptViewId" in script and "ptFilter" in script
    # 文本必须经过 esc() 再进 innerHTML（全文/名称/备注含 < > & 等）
    assert "esc(t.text)" in script and "esc(t.name)" in script and "esc(t.notes)" in script
    # 编辑器字段与 20000 上限
    for field in ("ptName", "ptTask", "ptProvider", "ptModel", "ptText", "ptNotes"):
        assert f'id="{field}"' in script
    assert 'maxlength="20000"' in script and "MAX_TEXT_LEN" in script
    # 设置页入口绑定
    assert "$('settingsOpenPrompts').addEventListener('click', openPromptTemplates)" in script


def test_gui_prompt_templates_mobile_css_guards(client):
    html = client.get("/").get_data(as_text=True)
    # 弹窗宽度限制在视口内；列表最小列宽 min(100%, …) 避免 390px 溢出
    assert "dialog.pt-dialog{width:min(940px,96vw)" in html
    assert "minmax(min(100%,260px),1fr)" in html
    # 全文/编辑区能断行，不撑破弹窗
    assert ".pt-full{" in html
    full_rule = html[html.index(".pt-full{"):html.index("}", html.index(".pt-full{"))]
    for prop in ("white-space:pre-wrap", "overflow-wrap:anywhere", "word-break:break-word"):
        assert prop in full_rule
    # 390px 媒体查询内有专门的单列/换行规则
    assert "@media (max-width: 640px)" in html
    mobile = html[html.index("@media (max-width: 640px)"):html.index("@media (prefers-reduced-motion", html.index("@media (max-width: 640px)"))]
    assert ".pt-grid{grid-template-columns:minmax(0,1fr)}" in mobile
    assert ".pt-dialog" in mobile


def test_no_external_libraries_introduced_for_prompt_templates(client):
    html = client.get("/").get_data(as_text=True)
    dialog = html[html.index('<dialog id="promptTemplates"'):html.index("</dialog>", html.index('<dialog id="promptTemplates"'))]
    for bad in ("http://", "https://", "cdn.", "unpkg", "jsdelivr", "googleapis"):
        assert bad not in dialog.lower(), f"提示词模板弹窗不应引入外部资源：{bad}"
    script = html[html.index("<script>"):]
    pt_js = script[script.index("/* ---------------- 提示词模板"):] if "/* ---------------- 提示词模板" in script else script
    for bad in ("https://cdn", "unpkg.com", "jsdelivr.net"):
        assert bad not in pt_js
