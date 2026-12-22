"""把项目的「知识」集中成一个 Agent 无关的数据库，换模型不用重新训练。

存两套等价的东西：

- `knowledge/lab_kb.sqlite`：结构化查询（SQL），适合程序化调用；
- `knowledge/lab_kb.json`：同样的内容，适合直接塞进任何 Agent 的上下文。

里面有什么（表名即 JSON 顶层键）：

| 表 | 内容 | 谁会产生 |
| --- | --- | --- |
| `meta` | schema 版本、构建时间、来源文件与 sha256 | 本模块 |
| `labels` | 84 条人工标注（样本、划分、风险类型、证据、图片路径与指纹） | 标注 CSV |
| `inventory` | 试剂/物品登记（名称、别名、危害类别、存放、风险映射） | `memory/lab_inventory.json` |
| `compat_class_pairs` / `compat_named_pairs` | 相容性规则（类别对 / 具体物质对） | `configs/reagent_compatibility.json` |
| `risk_rules` | 安全规则库（含来源） | `rules/lab_safety_rules.json` |
| `risk_types` | 风险类型定义与中文名 | 策略 + 规则库 |
| `vision_model` | 轻量视觉先验的**权重、特征规格、类别、指标** | `scripts/train_vision_kb.py` |
| `class_stats` | 每个风险类型的支持数、样本来源（合成/实拍） | 本模块统计 |

关键约定：**schema_version 变了必须升版本**，并在 `docs/知识库与轻量训练说明.md` 记录。
新 Agent 只需要读 `meta.schema_version` 决定怎么解析，不需要知道训练细节。
"""

import csv
import hashlib
import json
import os
import sqlite3
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = "1.0"
_BUILD_LOCK = threading.RLock()
_KB_LOCK_TIMEOUT_S = 30.0


def _kb_lock_path(root: Path) -> Path:
    # R9-A-04/05：锁路径不能依赖 TEMP / HOME（环境变量可不同，或 home 只读/不存在）。
    # 放到该 root 自己的 knowledge 目录下：同一 root 的所有进程必然一致。
    return Path(root).resolve() / "knowledge" / ".lab_kb.lock"


_kb_lock_state = threading.local()


@contextmanager
def _kb_process_lock(root: Path):
    """R5-A-01：跨进程串行化首次构建（threading.RLock 只管同进程线程）。"""
    if getattr(_kb_lock_state, "depth", 0) > 0:
        # R6-A-02：build() 也拿锁；ensure_built() 已持锁时同线程可重入。
        _kb_lock_state.depth += 1
        try:
            yield
        finally:
            _kb_lock_state.depth -= 1
        return
    _lock_path = _kb_lock_path(root)
    _lock_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(_lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    locked = False
    try:
        if os.name == "nt":
            import msvcrt
            # R6-A-01：不再在拿锁前写初始字节（两个进程同时写会 PermissionError）。
            # msvcrt.locking 对 0 字节文件也能锁第 1 个字节。
            deadline = time.monotonic() + _KB_LOCK_TIMEOUT_S
            while True:
                try:
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    locked = True
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise RuntimeError("knowledge base is being rebuilt by another process")
                    time.sleep(0.02)
        else:
            import fcntl
            # R6-A-04：POSIX 也要有超时（LOCK_NB 轮询），不能无限等。
            _deadline = time.monotonic() + _KB_LOCK_TIMEOUT_S
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    locked = True
                    break
                except OSError:
                    if time.monotonic() >= _deadline:
                        raise RuntimeError("knowledge base is being rebuilt by another process")
                    time.sleep(0.02)
        _kb_lock_state.depth = 1
        try:
            yield
        finally:
            _kb_lock_state.depth = 0
    finally:
        if locked:
            try:
                os.lseek(fd, 0, os.SEEK_SET)
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
        os.close(fd)


DB_PATH = PROJECT_ROOT / "knowledge" / "lab_kb.sqlite"
JSON_PATH = PROJECT_ROOT / "knowledge" / "lab_kb.json"

RISK_LABELS = {
    "normal": "正常",
    "ppe_missing": "PPE 缺失",
    "reagent_management": "试剂管理异常",
    "flammable_near_heat": "热源附近易燃物",
    "food_or_drink": "实验区饮食",
    "spill_or_obstruction": "洒漏或通道阻塞",
    "packaging_damage": "包装破损",
    "container_bulging": "容器鼓胀",
}


def _sha256(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    except OSError:
        return ""


def _load_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return [row for row in csv.DictReader(fh)]


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _build_unlocked(root: Optional[Path] = None) -> Dict[str, Any]:
    """重建知识库，返回汇总信息。"""
    root = Path(root or PROJECT_ROOT)
    kb_dir = root / "knowledge"
    kb_dir.mkdir(parents=True, exist_ok=True)

    labels: List[Dict[str, Any]] = []
    for split, name in (("dev", "web_labels_dev.csv"), ("test", "web_labels_test.csv")):
        for row in _load_csv(root / "data" / name):
            sid = (row.get("sample_id") or "").strip()
            if not sid:
                continue
            labels.append({
                "sample_id": sid,
                "split": split,
                "risk_type": (row.get("risk_type") or "").strip(),
                "severity": (row.get("severity") or "").strip(),
                "evidence": (row.get("evidence") or "").strip(),
                "location": (row.get("location") or "").strip(),
                "file_path": (row.get("file_path") or "").strip(),
                "source": "web_photo" if sid.startswith("web_") else "synth",
            })

    inventory = _read_json(root / "memory" / "lab_inventory.json", {}).get("items", [])
    compat = _read_json(root / "configs" / "reagent_compatibility.json", {})
    rules_raw = _read_json(root / "rules" / "lab_safety_rules.json", {})
    rules = rules_raw.get("rules", []) if isinstance(rules_raw, dict) else (rules_raw or [])
    vision = _read_json(kb_dir / "vision_model.json", None)
    external = _load_csv(root / "data" / "external_labels.csv")

    class_stats: Dict[str, Dict[str, Any]] = {}
    for row in labels:
        rt = row["risk_type"] or "unknown"
        bucket = class_stats.setdefault(rt, {"support": 0, "dev": 0, "test": 0,
                                             "synth": 0, "web_photo": 0})
        bucket["support"] += 1
        bucket[row["split"]] = bucket.get(row["split"], 0) + 1
        bucket[row["source"]] = bucket.get(row["source"], 0) + 1

    meta = {
        "schema_version": SCHEMA_VERSION,
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "sources": {
            "labels_dev": {"path": "data/web_labels_dev.csv",
                           "sha256": _sha256(root / "data" / "web_labels_dev.csv")},
            "labels_test": {"path": "data/web_labels_test.csv",
                            "sha256": _sha256(root / "data" / "web_labels_test.csv")},
            "inventory": {"path": "memory/lab_inventory.json",
                          "sha256": _sha256(root / "memory" / "lab_inventory.json")},
            "compat": {"path": "configs/reagent_compatibility.json",
                       "sha256": _sha256(root / "configs" / "reagent_compatibility.json")},
            "rules": {"path": "rules/lab_safety_rules.json",
                      "sha256": _sha256(root / "rules" / "lab_safety_rules.json")},
            "vision_model": {"path": "knowledge/vision_model.json",
                             "sha256": _sha256(kb_dir / "vision_model.json")},
            # R2-SRC-LAB-06：external_labels.csv 也参与构建，必须进 sources，否则改了它不重建。
            "external_labels": {"path": "data/external_labels.csv",
                                "sha256": _sha256(root / "data" / "external_labels.csv")},
        },
        "counts": {
            "labels": len(labels),
            "inventory": len(inventory),
            "class_pairs": len(compat.get("class_pairs", [])),
            "named_pairs": len(compat.get("named_pairs", [])),
            "rules": len(rules),
            "risk_types": len(RISK_LABELS),
            "external_images": len(external),
            "external_normal": sum(1 for r in external if r.get("label") == "normal"),
            "external_hazard_weak": sum(1 for r in external if r.get("label") == "hazard?"),
        },
        "note": (
            "本库是 Agent 无关的知识快照：换模型/换 Agent 时直接读这里，不需要重训。"
            "vision_model 只是轻量先验（特征+逻辑回归），不是深度视觉模型。"
        ),
    }

    payload = {
        "meta": meta,
        "labels": labels,
        "inventory": inventory,
        "compat_class_pairs": compat.get("class_pairs", []),
        "compat_named_pairs": compat.get("named_pairs", []),
        "risk_rules": rules,
        "risk_types": [{"code": code, "label": label} for code, label in RISK_LABELS.items()],
        "vision_model": vision,
        "class_stats": class_stats,
        "external_images": external,
    }

    JSON_PATH_ = root / "knowledge" / "lab_kb.json"
    JSON_PATH_.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    db_path = root / "knowledge" / "lab_kb.sqlite"
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
        for key, value in meta.items():
            conn.execute("INSERT INTO meta VALUES (?, ?)",
                         (key, json.dumps(value, ensure_ascii=False)))

        conn.execute("""CREATE TABLE labels (
            sample_id TEXT PRIMARY KEY, split TEXT, risk_type TEXT, severity TEXT,
            evidence TEXT, location TEXT, file_path TEXT, source TEXT)""")
        conn.executemany(
            "INSERT INTO labels VALUES (?,?,?,?,?,?,?,?)",
            [(r["sample_id"], r["split"], r["risk_type"], r["severity"], r["evidence"],
              r["location"], r["file_path"], r["source"]) for r in labels])

        conn.execute("""CREATE TABLE inventory (
            item_id TEXT PRIMARY KEY, name TEXT, aliases TEXT, hazard_class TEXT,
            state TEXT, storage TEXT, hazard TEXT, risk_types TEXT, annotated_by TEXT)""")
        for item in inventory:
            conn.execute("INSERT OR REPLACE INTO inventory VALUES (?,?,?,?,?,?,?,?,?)", (
                item.get("item_id") or item.get("name"), item.get("name"),
                json.dumps(item.get("aliases") or [], ensure_ascii=False),
                item.get("hazard_class", ""), item.get("state", ""), item.get("storage", ""),
                item.get("hazard", ""),
                json.dumps(item.get("risk_types") or [], ensure_ascii=False),
                item.get("annotated_by", "")))

        conn.execute("""CREATE TABLE compat_pairs (
            kind TEXT, left TEXT, right TEXT, severity TEXT, consequence TEXT,
            mechanism TEXT, advice TEXT)""")
        for rule in compat.get("class_pairs", []):
            conn.execute("INSERT INTO compat_pairs VALUES (?,?,?,?,?,?,?)", (
                "class", json.dumps(rule.get("classes", [])), "",
                rule.get("severity", ""), rule.get("consequence", ""),
                rule.get("mechanism", ""), rule.get("advice", "")))
        for rule in compat.get("named_pairs", []):
            conn.execute("INSERT INTO compat_pairs VALUES (?,?,?,?,?,?,?)", (
                "named", json.dumps(rule.get("items", [[], []])[0], ensure_ascii=False),
                json.dumps(rule.get("items", [[], []])[1], ensure_ascii=False),
                rule.get("severity", ""), rule.get("consequence", ""),
                rule.get("mechanism", ""), rule.get("advice", "")))

        conn.execute("""CREATE TABLE risk_rules (
            rule_id TEXT PRIMARY KEY, risk_type TEXT, title TEXT, description TEXT,
            default_severity TEXT, keywords TEXT, source TEXT)""")
        for rule in rules:
            conn.execute("INSERT OR REPLACE INTO risk_rules VALUES (?,?,?,?,?,?,?)", (
                rule.get("rule_id"), rule.get("risk_type"), rule.get("title"),
                rule.get("description"), rule.get("default_severity"),
                json.dumps(rule.get("keywords") or [], ensure_ascii=False), rule.get("source", "")))

        conn.execute("""CREATE TABLE external_images (
            file TEXT PRIMARY KEY, title TEXT, label TEXT, weak_label TEXT, query TEXT,
            note TEXT, license TEXT, page TEXT)""")
        for row in external:
            conn.execute("INSERT OR REPLACE INTO external_images VALUES (?,?,?,?,?,?,?,?)", (
                row.get("file"), row.get("title"), row.get("label"), row.get("weak_label"),
                row.get("query"), row.get("note"), row.get("license"), row.get("page")))

        conn.execute("CREATE TABLE vision_model (id INTEGER PRIMARY KEY, payload TEXT)")
        conn.execute("INSERT INTO vision_model (payload) VALUES (?)",
                     (json.dumps(vision, ensure_ascii=False) if vision else None,))

        conn.execute("CREATE TABLE class_stats (risk_type TEXT PRIMARY KEY, payload TEXT)")
        for rt, stats in class_stats.items():
            conn.execute("INSERT INTO class_stats VALUES (?,?)",
                         (rt, json.dumps(stats, ensure_ascii=False)))
        conn.commit()
    finally:
        conn.close()

    return {"meta": meta, "json": str(JSON_PATH_), "sqlite": str(db_path)}


def build(root: Optional[Path] = None) -> Dict[str, Any]:
    """R6-A-02：build() 自身也拿跨进程锁（kb --build 直连 build 不再与 ensure_built 竞态）。"""
    with _kb_process_lock(Path(root) if root is not None else PROJECT_ROOT):
        return _build_unlocked(root)


class KnowledgeBase:
    """读取知识库的最小查询接口；模型侧的工具也走这里。"""

    def __init__(self, root: Optional[Path] = None):
        self.root = Path(root or PROJECT_ROOT)
        self.json_path = self.root / "knowledge" / "lab_kb.json"
        self.data: Dict[str, Any] = {}
        self.reload()

    def reload(self) -> None:
        self.data = _read_json(self.json_path, {})
        self._vision = None

    def _is_fresh(self) -> bool:
        """库存在、schema 对、所有来源 sha 一致 → 不需要重建。"""
        # R2-SRC-LAB-07：SQLite 也是产物；只检查 JSON 会留下“JSON 有、SQLite 没”的残状态。
        if not self.json_path.exists() or not (self.root / "knowledge" / "lab_kb.sqlite").exists():
            return False
        meta = self.data.get("meta") or {}
        if meta.get("schema_version") != SCHEMA_VERSION:
            return False
        sources = meta.get("sources") or {}
        for info in sources.values():
            if not isinstance(info, dict) or not info.get("path"):
                continue
            if _sha256(self.root / str(info["path"])) != str(info.get("sha256") or ""):
                return False
        return True

    def ensure_built(self) -> None:
        """库不存在或比来源旧时自动重建，避免 Agent 读到空库。"""
        # R10-A-03：已是最新就不需要写锁（root 只读时也能正常用）
        if self._is_fresh():
            return
        # R4-EL-04：并发首次使用（sqlite 缺失）会同时 build → PermissionError/表已存在；串行化。
        with _BUILD_LOCK, _kb_process_lock(self.root):
            if not self._is_fresh():
                build(self.root)
                self.reload()

    # ------------------------------------------------------------ 查询
    def stats(self) -> Dict[str, Any]:
        return self.data.get("meta", {}).get("counts", {})

    def class_stats(self) -> Dict[str, Any]:
        return self.data.get("class_stats", {})

    def nearest(self, image_path: Path, k: int = 3) -> List[Dict[str, Any]]:
        """用轻量视觉特征找最像的历史标注样本（任何 Agent 都能用的检索）。"""
        vision = self.data.get("vision_model") or {}
        if not vision or not vision.get("classes"):
            return []
        try:
            from scripts.train_vision_kb import features  # 复用同一套特征，避免口径漂移
        except Exception:  # noqa: BLE001
            import sys
            if str(self.root) not in sys.path:
                sys.path.insert(0, str(self.root))
            try:
                from scripts.train_vision_kb import features
            except Exception:  # noqa: BLE001
                return []
        classes = vision["classes"]
        mean = np.array(vision["mean"], dtype=np.float32)
        std = np.array(vision["std"], dtype=np.float32)
        W = np.array(vision["weights"], dtype=np.float32)
        b = np.array(vision["bias"], dtype=np.float32)
        vec = (features(Path(image_path)) - mean) / std
        probs = vec @ W + b
        probs -= probs.max()
        exp = np.exp(probs)
        probs = exp / exp.sum()

        # 特征空间最近邻：在标注样本上重算一次特征（84 张，毫秒级）
        labels = self.data.get("labels", [])
        query_resolved = Path(image_path).resolve()
        scored = []
        for row in labels:
            path = self.root / (row.get("file_path") or "")
            if not path.exists():
                continue
            if path.resolve() == query_resolved:
                # 查询图本身就是标注样本时，别把自己当「最相似的历史样本」返回
                continue
            try:
                other = (features(path) - mean) / std
            except Exception:  # noqa: BLE001
                continue
            dist = float(np.linalg.norm(vec - other))
            scored.append((dist, row))
        scored.sort(key=lambda x: x[0])
        neighbours = [{
            "sample_id": row["sample_id"],
            "risk_type": row["risk_type"],
            "split": row.get("split", ""),
            "distance": round(dist, 3),
            "note": (row.get("evidence") or "")[:60],
        } for dist, row in scored[:k]]
        return [{
            "prior": [{"risk_type": c, "prob": round(float(p), 3)}
                      for c, p in sorted(zip(classes, probs), key=lambda x: -x[1])],
            "neighbours": neighbours,
            "model_note": vision.get("honest_note", ""),
        }]

    def describe(self) -> str:
        """渲染成一段可注入提示词的文字。"""
        counts = self.stats()
        lines = [
            "【实验室知识库】",
            f"- schema {self.data.get('meta', {}).get('schema_version', '?')}｜"
            f"标注 {counts.get('labels', 0)} 条（dev/test 固定划分）｜登记试剂 {counts.get('inventory', 0)} 条"
            f"｜规则 {counts.get('rules', 0)} 条",
        ]
        stats = self.class_stats()
        if stats:
            parts = [f"{RISK_LABELS.get(rt, rt)} {v.get('support', 0)}" for rt, v in stats.items()]
            lines.append("- 每类标注数：" + "、".join(parts))
        return "\n".join(lines)


if __name__ == "__main__":
    info = build()
    print(json.dumps(info["meta"], ensure_ascii=False, indent=1))
