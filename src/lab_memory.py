"""实验室试剂/物品登记表：人工标注一次，之后一直记得。

为什么需要：视觉模型对"这个瓶子里装的是什么"几乎无从判断，而**危险类型取决于
试剂本身**——同一个敞口烧杯，装乙醇是易燃、装盐酸是腐蚀+试剂管理。老师的要求是
「认不出来就人工标注，标完之后要一直记得，哪怕收进柜子」。

设计上的三个取舍：

1. **不按位置记忆，按名字/别名记忆**。位置会变（收进柜子、搬到通风橱），
   名字不会。检索时用名称与别名做包含匹配，位置只作为辅助线索。
2. **不改模型，只改上下文**。登记表会渲染成一小段文字注入感知提示词，
   让模型用登记过的名字称呼物品；同时用于规则化的相容性检查（见 reagent_rules）。
3. **不自动删除**。没有"过期"概念，只有人工 `remove`；删除前要求确认，
   避免"因为没看见就忘了"——这正是老师担心的事。

存储文件：`memory/lab_inventory.json`（默认），结构见 `EMPTY_STORE`。
"""

import copy
import json
import os
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

#: 危害类别，与 configs/reagent_compatibility.json 的 hazard_classes 对应
HAZARD_CLASSES = (
    "flammable", "oxidizer", "acid", "base", "toxic",
    "corrosive", "water_reactive", "organic", "inert",
)
STATES = ("liquid", "solid", "gas", "unknown")

HAZARD_LABELS = {
    "flammable": "易燃",
    "oxidizer": "氧化剂",
    "acid": "酸",
    "base": "碱",
    "toxic": "有毒",
    "corrosive": "腐蚀性",
    "water_reactive": "遇水反应",
    "organic": "有机物",
    "inert": "低风险",
}

#: 与风险类型（risk_types）的默认映射：登记表里填了危害类别，识别时可以直接挂钩
HAZARD_TO_RISK = {
    "flammable": "flammable_near_heat",
    "oxidizer": "flammable_near_heat",
    "organic": "flammable_near_heat",
    "acid": "reagent_management",
    "base": "reagent_management",
    "corrosive": "reagent_management",
    "toxic": "reagent_management",
    "water_reactive": "reagent_management",
}

EMPTY_STORE: Dict[str, Any] = {
    "version": 1,
    "updated_at": "",
    "note": (
        "人工标注的实验室试剂/物品登记表。system 会把它注入识别提示词，并用于"
        "试剂相容性检查。只增不自动删：位置会变，名字不会。"
    ),
    "items": [],
}

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATH = PROJECT_ROOT / "memory" / "lab_inventory.json"


def _now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


class InventoryDataError(RuntimeError):
    """登记表文件损坏/不可读。必须让调用方看到错误，不能当空表继续写。"""


#: 同一个登记表文件（解析后的绝对路径）共用一把进程内可重入锁。Flask app.run 默认
#: threaded=True，每个请求都会新建 LabInventory；锁必须挂在模块级而不是实例上。
_INVENTORY_LOCKS: Dict[str, threading.RLock] = {}
_INVENTORY_LOCKS_GUARD = threading.Lock()


def _inventory_lock_key(path: Path) -> str:
    try:
        return str(Path(path).expanduser().resolve())
    except OSError:
        return str(Path(path).absolute())


def _inventory_lock(path: Path) -> threading.RLock:
    key = _inventory_lock_key(path)
    with _INVENTORY_LOCKS_GUARD:
        lock = _INVENTORY_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _INVENTORY_LOCKS[key] = lock
        return lock


_INVENTORY_TLS = threading.local()


def _empty_store() -> Dict[str, Any]:
    """每次返回全新对象（W3-MISC-15：dict(EMPTY_STORE) 浅拷贝会共享 items 列表）。"""
    data = copy.deepcopy(EMPTY_STORE)
    data["updated_at"] = _now()
    return data


def _acquire_process_lock(path: Path):
    """同一登记表的跨进程锁（W3-MISC-21）：Web 进程与 CLI annotate 共用 <name>.lock。"""
    lock_path = path.parent / (path.name + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(lock_path, "a+b")
    try:
        try:
            import msvcrt
        except ImportError:  # pragma: no cover - 非 Windows
            msvcrt = None
        if msvcrt is not None:
            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b"\0")
                handle.flush()
            deadline = time.monotonic() + 60.0
            while True:
                try:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise InventoryDataError("登记表正被另一个进程写入，等待超时，请稍后重试")
                    time.sleep(0.02)
            return handle
        import fcntl  # pragma: no cover - 非 Windows
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        return handle
    except BaseException:
        handle.close()
        raise


def _release_process_lock(handle) -> None:
    try:
        try:
            import msvcrt
        except ImportError:  # pragma: no cover - 非 Windows
            msvcrt = None
        if msvcrt is not None:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:  # pragma: no cover - 非 Windows
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass
    finally:
        handle.close()


@contextmanager
def _inventory_guard(path: Path):
    """线程锁 + 跨进程文件锁；同线程嵌套调用只加一次文件锁（W3-MISC-21）。"""
    with _inventory_lock(path):
        depths = getattr(_INVENTORY_TLS, "depths", None)
        if depths is None:
            depths = {}
            _INVENTORY_TLS.depths = depths
        key = _inventory_lock_key(path)
        if depths.get(key):
            depths[key] += 1
            try:
                yield
            finally:
                depths[key] -= 1
            return
        handle = _acquire_process_lock(path)
        depths[key] = 1
        try:
            yield
        finally:
            depths.pop(key, None)
            _release_process_lock(handle)


class LabInventory:
    """登记表的读写与检索。

    r896：同一文件的 load→修改→save 必须整段持锁（线程级；Flask 默认多线程）；
    save 走同目录临时文件 + fsync + os.replace，读者不会看到半截 JSON。
    文件损坏时 load/upsert/remove 抛 :class:`InventoryDataError` 且**不覆盖原文件**，
    绝不把损坏当空表再反手用新表盖掉。
    """

    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path or DEFAULT_PATH)
        with _inventory_guard(self.path):
            if not self.path.exists():
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self._save_unlocked(_empty_store())

    # ---------------------------------------------------------------- 读写
    def load(self) -> Dict[str, Any]:
        with _inventory_guard(self.path):
            return self._load_unlocked()

    def _load_unlocked(self) -> Dict[str, Any]:
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            # 初始化后文件被外部删了：按空表读（下一次 upsert 会创建），不算损坏。
            return _empty_store()
        except OSError as exc:
            raise InventoryDataError(
                f"登记表读取失败（{self.path.name}）：{type(exc).__name__}；"
                "原文件未改动，请检查权限/占用后重试"
            ) from exc
        if not raw.strip():
            raise InventoryDataError(
                f"登记表 {self.path.name} 为空或损坏（无法解析为 JSON）；"
                "原文件未改动，请修复或恢复备份后再保存"
            )
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise InventoryDataError(
                f"登记表 {self.path.name} 已损坏：不是合法 JSON（{exc.msg}，第 {exc.lineno} 行）；"
                "原文件未改动，请修复或恢复备份后再保存"
            ) from exc
        if not isinstance(data, dict):
            raise InventoryDataError(
                f"登记表 {self.path.name} 内容不是 JSON 对象；"
                "原文件未改动，请修复或恢复备份后再保存"
            )
        if not isinstance(data.get("items"), list):
            raise InventoryDataError(
                f"登记表 {self.path.name} 的 items 不是列表（文件损坏）；"
                "原文件未改动，请修复或恢复备份后再保存"
            )
        # W3-MISC-17：只校验 items 是 list 不够——缺 name 的行会让 prompt_block KeyError。
        for index, item in enumerate(data["items"]):
            if not isinstance(item, dict):
                raise InventoryDataError(
                    f"登记表 {self.path.name} 的 items[{index}] 不是对象（文件损坏）；"
                    "原文件未改动，请修复或恢复备份后再保存"
                )
            if not isinstance(item.get("name"), str) or not item["name"].strip():
                raise InventoryDataError(
                    f"登记表 {self.path.name} 的 items[{index}] 缺少有效 name（文件损坏）；"
                    "原文件未改动，请修复或恢复备份后再保存"
                )
            aliases = item.get("aliases", [])
            if aliases is not None and (
                not isinstance(aliases, list) or any(not isinstance(alias, str) for alias in aliases)
            ):
                raise InventoryDataError(
                    f"登记表 {self.path.name} 的 items[{index}].aliases 不是字符串列表（文件损坏）；"
                    "原文件未改动，请修复或恢复备份后再保存"
                )
        return data

    def save(self, data: Dict[str, Any]) -> None:
        with _inventory_guard(self.path):
            self._save_unlocked(data)

    def _save_unlocked(self, data: Dict[str, Any]) -> None:
        data["version"] = 1
        data["updated_at"] = _now()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, ensure_ascii=False, indent=2)
        fd, tmp_name = tempfile.mkstemp(
            prefix=self.path.name + ".", suffix=".tmp", dir=str(self.path.parent)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            # Windows 上杀软/索引器可能短暂占用新文件 → os.replace 报 WinError 5/32；
            # 短重试几次（所有本进程线程已被锁串行化，这里只应对进程外瞬态）。
            for attempt in range(6):
                try:
                    os.replace(tmp_name, self.path)
                    break
                except PermissionError:
                    if attempt >= 5:
                        raise
                    time.sleep(0.01 * (attempt + 1))
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    # ---------------------------------------------------------------- 增改
    def upsert(
        self,
        name: str,
        *,
        aliases: Optional[Iterable[str]] = None,
        hazard_class: Optional[str] = None,
        state: Optional[str] = None,
        container: str = "",
        storage: str = "",
        hazard: str = "",
        risk_types: Optional[Iterable[str]] = None,
        annotated_by: str = "",
        notes: str = "",
        clear_fields: Optional[Iterable[str]] = None,
    ) -> Dict[str, Any]:
        """按名字新增或更新一条登记。

        同名（或新给出的别名与已有名称/别名完全相同）就更新，不新增重复条目——
        否则登记表会被同一个试剂的多条记录淹没，相容性检查也会重复报警。
        注意：不做子串合并（「乙醇」与「无水乙醇」是两条），这是有意的（见 find）。

        可选文本字段（container/storage/hazard/annotated_by/notes）传 "" 仍表示沿用旧值
        （兼容 Web/API 的空表单）；要清空请把字段名放进 clear_fields（W3-MISC-18）。
        """
        name = (name or "").strip()
        if not name:
            raise ValueError("试剂名称不能为空")
        if hazard_class is not None and hazard_class not in HAZARD_CLASSES:
            raise ValueError(f"未知危害类别 {hazard_class}，可选：{'、'.join(HAZARD_CLASSES)}")
        if state is not None and state not in STATES:
            raise ValueError(f"未知形态 {state}，可选：{'、'.join(STATES)}")

        clear = {str(field) for field in (clear_fields or ())}
        unknown_clear = clear - set(self._CLEARABLE_FIELDS)
        if unknown_clear:
            raise ValueError(
                f"clear_fields 只能包含：{'、'.join(self._CLEARABLE_FIELDS)}；未知：{'、'.join(sorted(unknown_clear))}"
            )

        with _inventory_guard(self.path):
            data = self.load()
            alias_list = [a.strip() for a in (aliases or []) if a and a.strip()]
            item = None
            for candidate in data["items"]:
                names = {candidate.get("name", ""), *(candidate.get("aliases") or [])}
                if name in names or any(a in names for a in alias_list):
                    item = candidate
                    break

            # R2F-04：部分更新（如只补备注）没给 hazard_class/state/risk_types 时必须保留旧值；
            # 旧默认 inert/unknown 会把“乙醇 flammable”静默降成低风险并清空 risk_types。
            existing = item or {}
            _old_hazard = existing.get("hazard_class")
            _hazard_explicit = hazard_class is not None
            if hazard_class is None:
                hazard_class = _old_hazard or "inert"
            if state is None:
                state = existing.get("state") or "unknown"
            if hazard_class not in HAZARD_CLASSES:
                raise ValueError(f"未知危害类别 {hazard_class}，可选：{'、'.join(HAZARD_CLASSES)}")
            _hazard_changed = _hazard_explicit and hazard_class != _old_hazard
            if risk_types:
                risk_list = sorted({str(r).strip() for r in risk_types if str(r).strip()})
            elif (risk_types is None and item is not None and existing.get("risk_types")
                  and not _hazard_changed):
                # R3-FB-06：只有危害类别没变时才沿用旧 risk_types；显式改类别要重新映射。
                risk_list = list(existing.get("risk_types") or [])
            elif HAZARD_TO_RISK.get(hazard_class):
                risk_list = [HAZARD_TO_RISK[hazard_class]]
            else:
                risk_list = []

            merged_aliases = set(alias_list)
            if item:
                merged_aliases |= set(item.get("aliases") or [])
                merged_aliases.add(item.get("name", ""))
            merged_aliases.discard(name)

            payload = {
                "name": name,
                "aliases": sorted(a for a in merged_aliases if a),
                "hazard_class": hazard_class,
                "state": state,
                "container": "" if "container" in clear else (container or (item or {}).get("container", "")),
                "storage": "" if "storage" in clear else (storage or (item or {}).get("storage", "")),
                "hazard": "" if "hazard" in clear else (hazard or (item or {}).get("hazard", "")),
                "risk_types": risk_list,
                "annotated_by": "" if "annotated_by" in clear else (annotated_by or (item or {}).get("annotated_by", "")),
                "annotated_at": _now(),
                "notes": "" if "notes" in clear else (notes or (item or {}).get("notes", "")),
                "times_updated": int((item or {}).get("times_updated", 0)) + 1,
            }
            if item is None:
                payload["item_id"] = self._next_item_id(data["items"])
                data["items"].append(payload)
            else:
                # W3-MISC-16：更新路径也要返回 item_id（新建/更新形状一致）；旧条目缺 id 时补一个。
                payload["item_id"] = item.get("item_id") or self._next_item_id(data["items"])
                item.update(payload)
            self.save(data)
            return payload

    def remove(self, name: str) -> bool:
        with _inventory_guard(self.path):
            data = self.load()
            before = len(data["items"])
            data["items"] = [
                it for it in data["items"]
                if name not in {it.get("name", ""), *(it.get("aliases") or [])}
            ]
            if len(data["items"]) == before:
                return False
            self.save(data)
            return True

    # ---------------------------------------------------------------- 检索
    #: W3-MISC-18：只有这些可选文本字段能通过 clear_fields 显式清空。
    _CLEARABLE_FIELDS = ("container", "storage", "hazard", "annotated_by", "notes")

    @staticmethod
    def _next_item_id(items: Iterable[Dict[str, Any]]) -> str:
        """用已有序号最大值 +1（W3-MISC-16：len+1 在删除后会复用已有 item_id）。"""
        used = set()
        maximum = 0
        for row in items:
            if not isinstance(row, dict):
                continue
            value = str(row.get("item_id") or "")
            if value:
                used.add(value)
            if value.startswith("item_") and value[5:].isdigit():
                maximum = max(maximum, int(value[5:]))
        number = maximum + 1
        while f"item_{number:03d}" in used:
            number += 1
        return f"item_{number:03d}"

    def items(self) -> List[Dict[str, Any]]:
        return list(self.load().get("items") or [])

    #: 别名后面跟这些字时，说明是器具/耗材而不是试剂本身。
    #: 典型例子：「酒精灯」是加热器具，不能据此判定画面里有乙醇。
    _UTENSIL_SUFFIX = ("灯", "棉", "棉球", "炉", "喷灯", "温度计")
    #: W3-MISC-04：别名紧邻这些字时说的已经是另一种化合物——
    #: 硫酸→硫酸铜/硫酸钠/硫酸铵，乙醇→乙醇胺/乙醇钠，丙酮→丙酮酸。
    #: 只判断紧邻字符（tail 的前 1–3 个字），不看整句，避免把「硫酸和铜反应」误吞。
    _COMPOUND_SUFFIX = (
        "铜", "亚铜", "钠", "钾", "钙", "镁", "铵", "锌", "铁", "亚铁", "铝", "钡", "铅",
        "银", "锰", "铬", "镍", "钴", "锶", "锂", "铯", "铷", "氢", "盐", "酯", "胺",
        "酐", "根", "酸", "醛", "酮", "醚", "酚",
    )
    #: 另一类：乙酸→乙酸乙酯/乙酸甲酯（紧邻两个是「烷基+酯」）。
    _ESTER_ALKYL = ("甲", "乙", "丙", "丁", "异丙", "异丁", "正丁", "叔丁", "苯", "苄")

    def find(self, text: str) -> List[Dict[str, Any]]:
        """在一段文本里找登记过的试剂（名称或别名出现即算命中）。

        会排除「酒精灯 / 酒精棉 / 酒精炉」这类器具词：它们含试剂别名，
        但指的是器材，命中会导致「场景里出现乙醇」这种不实结论。
        """
        text = (text or "").lower()
        if not text:
            return []
        hits = []
        for item in self.items():
            names = [item.get("name", ""), *(item.get("aliases") or [])]
            if any(n and self._match_name(text, n.lower()) for n in names):
                hits.append(item)
        return hits

    @classmethod
    def _is_false_friend_tail(cls, tail: str) -> bool:
        """别名后面紧跟的是器具或另一个化合物词尾（W3-MISC-04）？"""
        if tail.startswith(cls._UTENSIL_SUFFIX) or tail.startswith(cls._COMPOUND_SUFFIX):
            return True
        return len(tail) >= 2 and tail[1] == "酯" and tail[0] in cls._ESTER_ALKYL

    @classmethod
    def _match_name(cls, text: str, name: str) -> bool:
        start = text.find(name)
        while start != -1:
            tail = text[start + len(name): start + len(name) + 3]
            if not cls._is_false_friend_tail(tail):
                return True
            start = text.find(name, start + len(name))
        return False

    def by_storage(self) -> Dict[str, List[Dict[str, Any]]]:
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for item in self.items():
            key = (item.get("storage") or "").strip()
            if key:
                grouped.setdefault(key, []).append(item)
        return grouped

    # ---------------------------------------------------------------- 提示词
    def prompt_block(self, limit: int = 50) -> str:
        """渲染成提示词里的一小段。没有登记时返回空串（不占 token）。

        W3-MISC-20：默认上限 50（原 12 会把第 13 条起的新登记静默挡在提示词外）；
        超过上限仍显式写「另有 N 条未列出」。
        """
        items = self.items()
        if not items:
            return ""
        lines = []
        for item in items[:limit]:
            bits = [item["name"]]
            if item.get("state") and item["state"] != "unknown":
                bits.append({"liquid": "液体", "solid": "固体", "gas": "气体"}.get(
                    item["state"], item["state"]))
            bits.append(HAZARD_LABELS.get(item.get("hazard_class", ""), "未分类"))
            if item.get("storage"):
                bits.append(f"存于{item['storage']}")
            if item.get("hazard"):
                bits.append(item["hazard"])
            lines.append("- " + "｜".join(bits))
        more = f"\n（另有 {len(items) - limit} 条未列出）" if len(items) > limit else ""
        return (
            "【本实验室试剂/物品登记表（人工标注，长期有效）】\n"
            + "\n".join(lines)
            + more
            + "\n如画面中出现上述物品，请用登记表里的名称称呼它，并按它的危害类别判断风险类型；"
            "登记表里没有的物品，不要臆测名称，按外观描述即可。"
        )

    def as_context(self) -> Dict[str, Any]:
        return {"items": self.items(), "count": len(self.items()), "path": str(self.path)}
