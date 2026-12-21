# P2_FIX_audit-w3-misc_r896 — W3-MISC-05..21（17 条 P2）逐条处置

- 执行：`audit-w3-misc`（2026-12-22 01:4x–02:0x +08:00）
- 依据：`reports/fusion/qa/P2_TRIAGE_r896.md` 的 `## audit-w3-misc` 17 条（W3-MISC-05..21）
- 写范围（本轮唯一写者）：`src/lab_memory.py`、`src/evidence_geometry.py`、`src/zone_registry.py`、`src/evidence_rules.py`、`src/post_arbitration_audit.py` + `tests/`
- 新增测试：`tests/test_fix_p2_w3_misc_r896.py`（35 条）
- 产物：本文件、`p2_status_audit-w3-misc.json`、`p2_tests_audit-w3-misc.txt`
- 未 commit、未重启、未删数据、未联网/调模型、未打印 key；pytest 全程**未设 PYTHONIOENCODING**。
- 未改 `app/server.py`、`ui/index.html`、`src/pipeline.py` 或其他 owner 文件；需要的跨 owner 事项见 §4。

## 0. 结论

**17/17 均已落账，0 条静默丢：fixed 16 / already_fixed 0 / wontfix 1 / handoff 0。**
唯一 wontfix 是 **W3-MISC-13**（evidence_geometry 无生产调用者）——经核对这是有意留在离线 dry-run 的测量工具，写理由见 §2-W3-MISC-13。
另有 **W3-MISC-18** 库层已修（`clear_fields`），但 Web 端 `app/server.py` 未透传、UI 无清空入口，列为 followup handoff（见 §4）。

| ID | 级别 | 状态 | 一句话修法 | 位置 |
|---|---|---|---|---|
| W3-MISC-05 | P2 | fixed | 否定词只在紧邻区域词之前的小句窗口生效（不再全句扫「无/非」） | `src/zone_registry.py:22-45,219-252` |
| W3-MISC-06 | P2 | fixed | `_chinese_number` 严格校验，非规范中文数原样返回不崩 | `src/zone_registry.py:48-76` |
| W3-MISC-07 | P2 | fixed | exact 三索引先并集判歧义，不再 id→name→alias 短路 | `src/zone_registry.py:218-235` |
| W3-MISC-08 | P2 | fixed | `record_post_arbitration` + `post_arbitration_history` 归档被覆盖的上一步 | `src/post_arbitration_audit.py:36-51,87,119,140` |
| W3-MISC-09 | P2 | fixed | `_matched_rules` 返回全部命中，apply_rules 取第一个 enabled 的 | `src/evidence_rules.py:53-80,96-110` |
| W3-MISC-10 | P2 | fixed | 已 rule_downgraded 的 uncertain 项跳过，幂等 | `src/evidence_rules.py:99-102` |
| W3-MISC-11 | P2 | fixed | 非法/空 bbox_xyxy 显式覆盖，不再 setdefault 留旧值 | `src/evidence_geometry.py:101-108` |
| W3-MISC-12 | P2 | fixed | 索引 items/ppe_checks/spills/obstructions（4 个 id 字段） | `src/evidence_geometry.py:59-75` |
| W3-MISC-13 | P2 | **wontfix** | 有意离线 dry-run 工具，无生产调用；上线需 pipeline owner 接线 | 全文件；`scripts/geometry_enrichment_dev_dry_run.py` |
| W3-MISC-14 | P2 | fixed | 重复 instance_id 保留全部候选；框冲突判歧义不猜 | `src/evidence_geometry.py:59-100` |
| W3-MISC-15 | P2 | fixed | `_empty_store()` deepcopy，不再浅拷贝共享 `EMPTY_STORE.items` | `src/lab_memory.py:107-111` |
| W3-MISC-16 | P2 | fixed | `_next_item_id` 用 max+1 查重；更新也返回原 item_id | `src/lab_memory.py:400-422,465-475` |
| W3-MISC-17 | P2 | fixed | load 逐项校验 dict/name/aliases，坏行抛 InventoryDataError 不覆盖原文件 | `src/lab_memory.py:242-268` |
| W3-MISC-18 | P2 | fixed | 新增 `clear_fields` 白名单清空可选文本；空串旧语义保留 | `src/lab_memory.py:315,332-337,400-401,456-462` |
| W3-MISC-19 | P2 | fixed (doc) | 改为精确同名/别名合并的 docstring，明确不做子串合并（避免并掉乙醇/无水乙醇） | `src/lab_memory.py:306-315` |
| W3-MISC-20 | P2 | fixed | `prompt_block(limit=50)` 默认从 12 提到 50；超限提示保留 | `src/lab_memory.py:480-497` |
| W3-MISC-21 | P2 | fixed | 同目录 `.lock` + msvcrt/fcntl 跨进程锁，thread-local 嵌套计数防自锁 | `src/lab_memory.py:114-197` 等 |

## 1. 验什么、怎么验

### 先红（实现前）
- `tests/test_fix_p2_w3_misc_r896.py`：**25 failed, 10 passed in 1.40s**（35 条）。
- 红点对应真实缺口：中文数字 KeyError、跨索引歧义、否定词误杀、post_arbitration 无 history、R5 被 R3 遮、二次规则重复、bbox_xyxy 不一致、5 个 id 字段只读 items、重复 id 取首条、EMPTY_STORE 污染、item_id 重复、畸形 items 漏检、clear_fields 不存在、doc 还写「互相包含」、15 条只列 12 条、跨进程两个子进程丢更新。
- 其中 1 条红断言是**测试自身沿用 P1 修复前预置**（「加热板加热烧瓶，可能是乙醇」当时已因 P1 的 `R1_FLAMMABLE` 不再命中 R1，而是 R4）。已把它改成「只启 R4 仍生效」的正常用例（见 §3 说明）。

### 绿（实现后）
- `tests/test_fix_p2_w3_misc_r896.py`：**35 passed in 1.52s**。
- `tests/test_fix_w3_misc_r896.py`（P1 回归）：23 passed。
- **相关回归 23 个测试文件：475 passed in 10.75s**（含上面两个新文件；原始输出 `p2_tests_audit-w3-misc.txt`，UTF-8 转存）。
  文件：`test_fix_p2_w3_misc_r896`、`test_fix_w3_misc_r896`、`test_zone_registry`、`test_evidence_rules`、`test_lab_memory`、`test_sensor_fusion_integration`、`test_fix_server_r896`、`test_repo_sanity`、`test_sensor_fusion`、`test_tracking`、`test_video_tracking`、`test_video_tracking_r896_leak`、`test_evidence_fix_r896`、`test_pipeline_fixes_r896`、`test_fusion_audit_r896`、`test_active_evidence`、`test_active_evidence_rule_evaluator`、`test_evidence_geometry`、`test_post_arbitration_audit`、`test_p2_pipeline_r896`、`test_risk_rules_integration`、`test_experience_dataset`、`test_lab_items`。
- **全量观察（不作验收）**：`pytest tests -q` → **3975 passed, 53 failed, 2 skipped in 169.12s**。53 条全在其他 owner 正在收尾的 P2 新测试或无关既有失败：`test_p2_llm_r896.py`(18)、`test_p2_rules_r896.py`(13)、`test_p2_evidence_r896.py`(9)、`test_p2_audit_w3_shadow_r896.py`(7)、`test_runtime_p2_r896.py`(3)、`test_p2_video_r896.py`(1)、`test_job_runtime_r882.py`(1)、`test_model_benchmark_r878.py`(1)；经 grep 这些文件**均不 import 本次 5 个模块**，与本次改动无关。
- 环境：`.venv\Scripts\python.exe -B`，`PYTHONDONTWRITEBYTECODE=1`；未设 PYTHONIOENCODING（输出存为 Tee 的 UTF-16 后转 UTF-8）。
- 临时红日志：`D:\XHHinfo\tmp\p2_w3_misc_red.txt`、`p2_w3_misc_green*.txt`、`p2_w3_misc_reg*.txt`、`p2_w3_misc_full.txt`。

### 改动文件（修后 SHA256 前缀 / 行数）

| 文件 | 修前 | 修后 | 行数 |
|---|---|---|---:|
| `src/lab_memory.py` | `8FBAE28DA4BEEAAD` | `D4513704F6FFBC11` | 511 |
| `src/evidence_geometry.py` | `A8E2FE7881D3231E` | `0E2E5BA0D82F9432` | 126 |
| `src/zone_registry.py` | `2D350481589127F3` | `DC1798849EF1DB00` | 279 |
| `src/evidence_rules.py` | `A2B61DF8270BDE2D` | `DFD854F8056E43AF` | 148 |
| `src/post_arbitration_audit.py` | `7F14623B5DD47F13` | `DFC2676E7DF3E689` | 142 |
| `tests/test_fix_p2_w3_misc_r896.py` | （新） | `DE380E1379B31990` | 336 |

（修前 SHA 为 P1 修复后的快照；完整 SHA256 见 `p2_status_audit-w3-misc.json` 的 `hashes_after`。）

## 2. 逐条处置

### W3-MISC-05 · fixed · zone 否定词作用域
- **修法**：`normalize_location` 不再用 `_NEGATIVE_RE.search(prepared)` 对全句判否定；改为在别名 `match.start()` 前取 ≤16 字窗口（按标点截成同一小句），`_negated_before()` 判断：英文/多字中文否定（not/different/other/不是/并非/不在/未在/除了/除外/其他/别的/不同/另一个/没在）在窗口内即否定；裸「无/非/没有/没有在/没在」只在 `_NEGATIVE_TAIL_RE` 紧邻匹配点前（`\s*$`）才算。
- **修前**：`通风橱1，无异常` / `非常靠近实验台2` / `没有发现异常，位于实验台2` / `无异常，在通风橱1` 返回 unknown。
- **修后**：上四句分别返回 `fume_hood_1/bench_2/bench_2/fume_hood_1`；原 9 条否定（非通风橱1、不是实验台1、不在 fume hood 1、other bench、different…、outside…、not…、无实验台1、其他实验台）仍 unknown。
- **测试**：`test_w3_misc_05_negation_only_applies_to_adjacent_zone`（5）+ `test_w3_misc_05_real_negation_still_unknown`（9）；`test_zone_registry.py` 全过。

### W3-MISC-06 · fixed · 中文数字崩溃
- **修法**：`_chinese_number` 先校验字符都在 `零〇一二三四五六七八九` 且最多一个「十」，十的两侧各 ≤1 字；不合法 `return value` 原样返回。`第十二号→12号`、`二十号→20号` 不变。
- **修前**：`_prepare_text("十十号")` → `KeyError: '十'`；`normalize_location("十十号通风橱")` 抛异常。
- **测试**：`test_w3_misc_06_malformed_chinese_number_does_not_crash`。

### W3-MISC-07 · fixed · 三索引跨索引歧义
- **修法**：exact 匹配对 id/name/alias 三个 `index.get(compact)` 取并集到 `exact: Dict[zone_id, confidence]`（同 zone 取 max）；len==1 返回，len>1 返回 unknown。
- **修前**（临时 zones.json：zone_a alias=共用、zone_b name=共用）：`normalize_location("共用") == ("zone_b", 0.98)`；修后 `("unknown", 0.0)`，「甲区」「乙别名」仍正常。
- **测试**：`test_w3_misc_07_cross_index_same_text_is_ambiguous`。

### W3-MISC-08 · fixed · post_arbitration 单槽覆盖
- **修法**：新增 `record_post_arbitration(audit, record)`：把旧 `post_arbitration` deepcopy 追加到 `post_arbitration_history`，再写新记录；downgrade/ensure/annotate 三处改用该 helper。downgrade/ensure 记录补 `reason`；ensure 仍只在旧键缺失时写入。**最新一条 `post_arbitration` 的结构不变**，旧读取方兼容。
- **修前**：`ensure(ppe_zoom)` → `downgrade(goggles)` 后只剩 goggles；`downgrade(evidence_rule:R1)` → `annotate(temporal persistent)` 后只剩 temporal，早一步的 before/after 无痕。
- **测试**：`test_w3_misc_08_post_arbitration_keeps_history_on_ensure_then_downgrade`、`..._on_downgrade_then_annotate`；`test_post_arbitration_audit.py` 全过。

### W3-MISC-09 · fixed · 启用规则被前序未启用规则遮住
- **修法**：拆 `_matched_rules()` 按原优先级返回**全部**命中；`match_rule()` 仍返回首个（API 兼容）；`apply_rules` 在候选里取第一个 `in enabled` 的。
- **说明**：P1 的 `R1_FLAMMABLE` 之后 R1 与 R4 已互斥，`加热板加热烧瓶，可能是乙醇` 已先命中 R4 不再命中 R1；本 P2 真正可复现的是 **R5 被 R3 遮**（`锥形瓶装有不明液体，可能管理不当`：match_rule 返回 R3，enabled=("R5",) 时修前 counts=={}）。修后 R5 生效。R4 单独启用的用例也保留。
- **测试**：`test_w3_misc_09_enabled_r4_still_applies_alone`、`test_w3_misc_09_enabled_r5_not_masked_by_r3`。

### W3-MISC-10 · fixed · apply_rules 非幂等
- **修法**：循环里 `status=="uncertain" and review_verdict=="rule_downgraded"` 直接 continue；不重复 count、不重复追加 note。
- **修前**：同一 confirmed+R1 证据调两次 → uncertainty 两遍「证据规则降级（R1）」，两次 counts 都是 `{"R1":1}`。
- **测试**：`test_w3_misc_10_apply_rules_is_idempotent`（第二次 counts=={}、note 只出现 1 次、review_verdict 不变）。

### W3-MISC-11 · fixed · bbox_xyxy 被 setdefault 保留旧空值
- **修法**：`if not valid_bbox(f.get("bbox_xyxy")): f["bbox_xyxy"] = list(box)`，取代 `setdefault`。
- **修前**：`{bbox_xyxy: [], bbox: []}`+facts 有效框 → `bbox` 已回填而 `bbox_xyxy` 仍 `[]`。修后两字段都为 `[10,20,100,120]`。
- **测试**：`test_w3_misc_11_enrich_replaces_invalid_bbox_xyxy`。

### W3-MISC-12 · fixed · 只索引 facts.items
- **修法**：`for source_name in ("items","ppe_checks","spills","obstructions")`，每行从 `instance_id/id/item_id/person_id` 取非空 key 建索引（同一行同 id 用 set 去重）；docstring 同步。
- **修前**：`ppe_checks[{person_id:"p1",bbox_xyxy:...}]` + finding `instance_id:"p1"` → enriched_count=0。
- **测试**：`test_w3_misc_12_enrich_indexes_ppe_checks_spills_obstructions`（ppe_checks/spills/obstructions 各 1 条，全部 enriched 且 bbox 正确）。

### W3-MISC-13 · **wontfix** · evidence_geometry 无生产调用者
- **不改代码的理由**：该模块在仓库里只有 `tests/test_evidence_geometry.py` 与 `scripts/geometry_enrichment_dev_dry_run.py` 两个调用方。dry-run 脚本头写明「Zero-API measurement: how much does exact instance-id geometry enrichment unlock for active evidence?」；同目录 dry-run 报告结论写「本 dry-run 不宣称召回提升」「下一步在感知提示词/检测器层输出 approx bbox」，即它是**离线测量工具**，没有承诺生产接线。本轮写范围也不含 `src/pipeline.py`（owner：audit-pipeline），在 evidence_geometry 内部无法自接线。
- **若要上线**：需 audit-pipeline 在 findings 合并后调用 `enrich_findings_from_facts` 并把 dict 结果回填（跨 owner handoff）。本报告记录该后续项，不静默丢。
- 既有 11 条 `test_evidence_geometry.py` 全过（在 475 里）。

### W3-MISC-14 · fixed · 重复 instance_id 静默取首条
- **修法**：`by_key: Dict[str, List[row]]`；匹配时遍历候选有效框：全部相等 → 用；出现不同框 → 判歧义，不 enrich、unresolved_count+1、不写 geometry_source；同 id 同框重复行仍可正常 enrich（老数据容忍）。
- **修前**：两条 i1（[1,2,3,4] 与 [10,20,30,40]）→ 取第一条的框，enriched_count=1、无提示。
- **测试**：`test_w3_misc_14_duplicate_instance_id_is_not_guessed`、`test_w3_misc_14_duplicate_id_same_box_is_still_ok`。

### W3-MISC-15 · fixed · EMPTY_STORE 浅拷贝污染
- **修法**：新增 `_empty_store()`（`copy.deepcopy(EMPTY_STORE)` + `updated_at=_now()`）；`__init__`、`_load_unlocked` 的 FileNotFound 分支都用它。
- **修前**：p1 unlink → `a.upsert("乙醇")` → 全局 `EMPTY_STORE["items"]==['乙醇']`；新建 p2 `LabInventory` 直接带 `['乙醇']`；再删 p1 后 `a.load()` 复活乙醇。修后全局 items 保持原始（[]），p2 为空，p1 删后 load() 为空。
- **测试**：`test_w3_misc_15_empty_store_is_not_shared`。

### W3-MISC-16 · fixed · item_id 复用 + 更新缺 item_id
- **修法**：`_next_item_id(items)` 取已有 `item_###` 的 max+1 并查重（不回收已删 id 空位）；新建分支用它；更新分支 `payload["item_id"] = item.get("item_id") or self._next_item_id(...)`。
- **修前**：A(item_001)/B(item_003)→remove(A)→upsert(C) 得 item_002 撞已有（实测 stored ids `['item_001','item_003','item_003']`）；更新返回 payload 无 `item_id`。
- **测试**：`test_w3_misc_16_item_id_not_reused_after_remove`。

### W3-MISC-17 · fixed · load 不校验 items 元素
- **修法**：items 逐项校验：元素 dict、name 非空 str、aliases 为 None 或 list[str]；否则 `InventoryDataError`（带 items[index] 与「原文件未改动」提示）。与 JSON 损坏同口径且不改原文件。
- **修前**：`{"version":1,"items":[{"aliases":["x"]}]}` load 成功，`prompt_block()` 抛 `KeyError: 'name'`；元素为 str → upsert AttributeError；aliases 非 list 也会漏过。
- **测试**：`test_w3_misc_17_malformed_item_rows_raise_inventory_data_error`（4 类坏行；load()/prompt_block() 均抛 InventoryDataError，且原文件字节不变）。

### W3-MISC-18 · fixed（库层）+ followup handoff（Web）· 空串清不掉可选字段
- **修法**：`upsert(..., clear_fields: Optional[Iterable[str]] = None)`；白名单 `_CLEARABLE_FIELDS = ("container","storage","hazard","annotated_by","notes")`；传入的字段置 `""`；未知字段抛 ValueError。**不传 clear_fields 时维持原「空串=沿用旧值」语义**，避免 Web/API 空表单误清空。
- **修前**：`upsert(storage="A柜", hazard="易挥发", notes="n1")` 后再 `upsert(storage="",hazard="",notes="")` → 仍 `A柜 | 易挥发 | n1`。修后 `clear_fields=("storage","hazard","notes")` → 三字段变 `""`。
- **测试**：`test_w3_misc_18_clear_fields_allows_empty_text`。
- **followup handoff**：`app/server.py` 的 `/api/inventory` POST 目前用 `data.get(...) or ""`，还没把 `clear_fields` 透传；`ui/index.html` 也没有清空入口。要让 Web 用户真正能清空，需 **audit-server-4**（api_inventory_add 接收并校验 clear_fields 数组，缺省时不传）和 **audit-ui-1**（清空按钮/显式空提交）接手。

### W3-MISC-19 · fixed（doc-only）· 「别名互相包含就更新」措辞
- **决定**：不改代码为子串合并——那会把「乙醇」与「无水乙醇」、「硫酸」与「硫酸铜」并成一条，正好与 W3-MISC-04 的假朋友过滤相反。改 `upsert` docstring 为「同名（或新给出的别名与已有名称/别名完全相同）就更新」，并写明「不做子串合并（乙醇与无水乙醇是两条）」。
- 无新增测试（doc-only）；`test_lab_memory.py::test_same_name_updates_instead_of_duplicating`、`::test_alias_is_matched_and_merged` 仍通过。

### W3-MISC-20 · fixed · prompt_block 12 条硬上限
- **修法**：`def prompt_block(self, limit: int = 50)`（12→50）；超限时仍写「另有 N 条未列出」；显式 `limit=2` 时也仍按旧行为截断。`pipeline` 的无参调用自动拿新上限。
- **修前**：登记 15 条只列前 12 个名称，后 3 条只在「另有 3 条未列出」计数。修后 15 条全出现。
- **测试**：`test_w3_misc_20_prompt_block_includes_more_than_12_items`。
- 备注：`pipeline` 缓存旧 `inventory_block` 的 PIPE-07 是 audit-pipeline 的条目（已由他们修），与本条不同。

### W3-MISC-21 · fixed · 线程锁不跨进程
- **修法**：在进程内 RLock 之外加同目录锁文件 `<inventory>.lock` 的跨进程锁：Windows `msvcrt.locking(LK_NBLCK/LK_UNLCK)` 每 0.02s 重试、60s 超时抛 `InventoryDataError`；非 Windows `fcntl.flock(LOCK_EX)`。`_inventory_guard` 用 thread-local depth dict 实现同线程嵌套只加一次文件锁（upsert→load→save 不会自锁死）；`__init__/load/save/upsert/remove` 全改用 `_inventory_guard`。
- **修前**：子进程 A 在 upsert 的 save 里停 1s（已读旧 JSON），子进程 B 此时 upsert 保存；A 随后保存覆盖 → 只剩 A 的条目。修后同脚本最终 `{"慢登记A","快登记B"}` 两条都在。
- **测试**：`test_w3_misc_21_cross_process_upsert_keeps_both`（真实 subprocess；A 进入 save 写 marker 后父进程才启动 B，确保 B 在 A 持锁时发起）。
- 兼容：`tests/test_fix_server_r896.py::test_inventory_concurrent_upserts_are_not_lost` 等线程并发用例全过；锁文件只在真实使用登记表时于 memory 目录生成 `.lock` 伴生文件（非数据、不删）。

## 3. 过程中的一个小修正（透明记录）

- 首次实现后跑新测试：34 passed / 1 failed —— 该 1 条断言 `match_rule("flammable_near_heat", "加热板加热烧瓶，可能是乙醇") == "R1"`，但 P1 的 `R1_FLAMMABLE` 已使该句改为命中 R4（互斥）。属于测试沿用旧预置，已改成「只启 R4 单独仍生效」，不是放宽产品修复。
- 最终：新测试 35 passed；无 `.skip`/xfail 用来绕过。

## 4. Handoff / 后续（不属本轮 17 条范围）

1. **W3-MISC-18 Web 清空入口**：audit-server-4（`app/server.py` `/api/inventory` 透传 `clear_fields`）、audit-ui-1（UI 清空按钮）。
2. **W3-MISC-13 若决定上线**：audit-pipeline 在 `src/pipeline.py` 合并后调用 `enrich_findings_from_facts`；
3. 其它 owner 的 P2 事项与我无关（例如 audit-pipeline 已修 PIPE-07）。本轮也**未修改** `src/pipeline.py`。

## 5. 未做 / 风险

- 未 commit、未重启、未删数据；未改 `app/server.py`、`ui/index.html`、`src/pipeline.py`。
- 未做真实浏览器/HTTP 端到端（`clear_fields` 只到库 API；Web 透传是 handoff）。
- 全量 53 failed 属其他 owner 在途 P2 新测试/既有无关失败（见 §1），未声称「全量绿」；本轮验收以 475 passed 相关回归为准。
- `W3-MISC-21` 的 60s 锁超时值写死常量（`_acquire_process_lock` 内 `60.0`），未做配置项；若另一进程卡死 60s 后调用方会收到 InventoryDataError（500 文案），不会静默丢数据。
