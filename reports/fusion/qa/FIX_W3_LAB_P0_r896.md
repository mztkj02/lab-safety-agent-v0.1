# FIX_W3_LAB_P0_r896 — 只修两个 P0（W3-LAB-01 / W3-LAB-02）

## 结论

- 范围：只修 `code_audit_r896_w3_lab` 的 **W3-LAB-01**（中文别名子串误命中）与 **W3-LAB-02**（VLM 自报名 + 容器词 + 库存命中即确认、伪造 label_text）。
- 改动文件：`src/lab_items.py`、`tests/test_lab_items.py`（更新一条写死旧 bug 行为的回归）、新增 `tests/test_fix_w3_lab_p0_r896.py`（20 个用例）。
- **没有顺手修任何 P1/P2**；`src/reagent_rules.py` 一行未改（W3-LAB-06 反向包含是 P1，仍留在原审计报告待处理）。未改 app/server/ui，未 commit、未联网、未调模型。
- 红→绿：新回归首次运行（19 例）**11 failed / 8 passed in 0.40s**；修复后新回归 20/20 通过。最终 targeted **42 passed in 2.40s**，相关回归 **334 passed in 4.55s**（exit 0），`py_compile` exit 0。
- 原始输出：`reports/fusion/qa/fix_w3_lab_p0_r896_pytest.txt`。

## 1. W3-LAB-01 — 中文别名必须整名匹配（不再接受更长化学名）

### 根因（修复前）

`src/lab_items.py:69-77` 的 `_alias_hit` 对中文直接用 `alias in text`。三个调用点都受影响：

- `_canonical_reagent`（VLM 名称归一）；
- `_ocr_reagents`（OCR 文本命中）；
- `_inventory_match`（库存名称/别名比对）。

因此 `无水硫酸铜` → 硫酸、`丙酮酸` → 丙酮、`乙醇胺` → 乙醇、`酒精灯` → 酒精都能命中。

### 修法（最小）

`src/lab_items.py:70-131`：

1. 新增 `_CJK_RE`、`_CN_ALIAS_PREFIX_QUALIFIERS` / `_CN_ALIAS_SUFFIX_QUALIFIERS` 白名单（仅限标签上常见、且不改变物质名称的形态/等级词，如 无水、稀、浓、医用、分析纯、溶液、标准溶液、消毒液 等）。
2. `_chinese_alias_hit(text, alias)` 对每个出现位置，向左右扩展为完整连续汉字串（CJK run），只剥离白名单前后缀后，要求**剩余整串等于 alias**。其它未知相邻汉字一律不剥 → fail-closed。
3. `_alias_hit` 的中文分支改为调用 `_chinese_alias_hit`；英文/化学式的 ASCII 边界正则保持原样。
4. 同一 helper 同时服务 VLM 归一、OCR 与库存别名比对，没有再改别的匹配规则。

最终行为：

| 输入 | 旧 | 新 |
| --- | --- | --- |
| 无水硫酸铜 CuSO4 / 硫酸 | 命中 | **不命中** |
| 丙酮酸 / 丙酮 | 命中 | **不命中** |
| 乙醇胺 / 乙醇 | 命中 | **不命中** |
| 酒精灯 / 酒精 | 命中 | **不命中** |
| 磷酸缓冲液 / 磷酸 | 命中 | **不命中** |
| 无水乙醇 / 乙醇 | 命中 | 仍命中 |
| 乙醇（95%） / 乙醇 | 命中 | 仍命中 |
| 稀盐酸 / 盐酸 | 命中 | 仍命中 |
| 乙醇溶液 / 乙醇 | 命中 | 仍命中 |
| 高锰酸钾标准溶液 / 高锰酸钾 | 命中 | 仍命中 |
| Ethanol 99.5% / ethanol | 命中 | 仍命中（英文边界不变） |

**未改**：`reagent_rules.py` 的 `_named_match` 反向包含仍是 W3-LAB-06（P1），不在这次范围。

## 2. W3-LAB-02 — VLM 自报名不再能借库存名“确认”试剂

### 根因（修复前）

`src/lab_items.py`（旧 590-607）在 VLM 分支用

```python
if reagent and inv and _reagent_observation_visible(row):
    ... source = "inventory"; inventory_id = ...
    if not label_text:
        label_text = str(inv.get("name") or "")
```

把「VLM 自己报的名字」反查库存后当成确认；`_reagent_observation_visible` 只要求 evidence/location 里有「瓶」等泛词（或不含火焰）。同时没有 label_text 时用库存名回填，伪造 OCR 证据。

### 修法（最小）

`src/lab_items.py:644-661`：

- 对进入 VLM 试剂分支的每个 item，**一律**：`name="未确认试剂"`、`category="试剂"`、`source="vlm_unconfirmed"`、`inventory_id=""`，uncertainty 追加「试剂名称未经 OCR 标签或人工确认」。
- **不再**在 VLM 路径查 `_inventory_match` 来确认；**不删除** VLM 自报的 label_text（保留供人工复核），但绝不用库存名回填。
- OCR 独立确认不变：`_ocr_reagents` 命中标签后仍可设 `source="ocr_label"` 并通过 `_inventory_match` 关联 `inventory_id`；`fuse_lab_items` 仍会在 OCR 标签存在时做名称确认。
- **没有新增人工确认 API**：本次修的是 P0 的“误确认/伪造”，人工确认登记表作为后续功能不在范围内。
- 同步更新模块顶层 docstring 的两行说明（`src/lab_items.py:1-6`）。

## 3. 测试（先失败后修复）

新增 `tests/test_fix_w3_lab_p0_r896.py`：

- 7 个中文别名负例（无水硫酸铜、丙酮酸、乙醇胺、硫酸铜溶液、酒精灯、磷酸缓冲液 + 带 CuSO4 文本）；
- 7 个仍应命中的正例（无水乙醇、乙醇（95%）、乙醇溶液、稀盐酸、高锰酸钾标准溶液、医用酒精、Ethanol 99.5%）；
- `_canonical_reagent` 不再把三种杂质名归一为试剂；合法形态仍归一；
- OCR「无水硫酸铜 CuSO4」→ 不确认任何试剂（`确认 0 个`），OCR「Ethanol 99.5%」→ 仍确认乙醇并关联 `inventory_id`；
- VLM evidence=「透明玻璃瓶」+ 库存有乙醇 → 未确认试剂 / `vlm_unconfirmed` / `inventory_id == ""` / label_text 仍为空；
- VLM label_text="" 或 "Ethanol" 两种自报 → 都不得确认；label_text 原样保留但不产生 inventory_id。

更新既有 `tests/test_lab_items.py`：把写死旧行为的 `test_missing_bbox_inventory_confirmation_uses_unique_reagent_fallback` 改名为 `test_missing_bbox_vlm_self_report_is_not_inventory_confirmed`，断言未确认、无 inventory_id，保留 VLM 的 label_text 供复核。旧断言期望的正是 W3-LAB-02 的 bug。

### 运行结果

| 运行 | 结果 |
| --- | --- |
| 修复前：`tests/test_fix_w3_lab_p0_r896.py`（首轮 19 例） | **11 failed, 8 passed in 0.40s**（exit 1） |
| 修复后：`tests/test_fix_w3_lab_p0_r896.py tests/test_lab_items.py -q` | **42 passed in 2.40s** |
| 相关回归 8 文件（见下） | **334 passed in 4.55s**（exit 0） |
| `python -m py_compile src/lab_items.py tests/test_fix_w3_lab_p0_r896.py tests/test_lab_items.py` | exit 0 |

相关回归命令（输出完整保存在 `fix_w3_lab_p0_r896_pytest.txt`）：

```text
.\.venv\Scripts\python.exe -m pytest tests\test_fix_w3_lab_p0_r896.py tests\test_lab_items.py tests\test_lab_items_bbox_fail_closed.py tests\test_chemeq25_risk_consumption.py tests\test_speed_pipeline.py tests\test_crop_ocr_reentry.py tests\test_risk_rules.py tests\test_risk_rules_integration.py -q
```

## 4. 未改 / 残留（明确不算本次完成）

- W3-LAB-03（跨帧旧名配 OCR 来源）、W3-LAB-04（prelabel 面积预过滤）、W3-LAB-05（in_experiment 被忽略）、W3-LAB-06（reagent_rules 反向包含）、W3-LAB-07（库存新试剂不能确认）、W3-LAB-08（传感器类型判 unmapped）、W3-LAB-09（全图护目镜否决）、W3-LAB-10（OCR 低置信度无门）等 P1/P2 全部保持原样，未顺手修改。
- 未改 `src/reagent_rules.py`、app/server、UI、configs、data；未 commit，未重启，未删数据，未打印 key。
- 依赖 run 后临时目录：`D:\XHHinfo\tmp\w3_lab_fix_prefix_pytest.txt`（首次红测）与 `w3_lab_fix_related_pytest.txt`；交付报告的原始输出以 `reports/fusion/qa/fix_w3_lab_p0_r896_pytest.txt` 为准。

## 5. 文件清单

| 文件 | 动作 |
| --- | --- |
| `src/lab_items.py` | 新增中文整名白名单匹配 helper；VLM 分支不再用库存确认，不再回填 label_text；docstring 同步 |
| `tests/test_fix_w3_lab_p0_r896.py` | 新增 20 个回归用例 |
| `tests/test_lab_items.py` | 把一条旧 bug 期望改为未确认行为的回归 |
| `reports/fusion/qa/fix_w3_lab_p0_r896_pytest.txt` | 原始 pytest 输出（targeted + 相关 8 文件，含开头红测计数） |
| `reports/fusion/qa/FIX_W3_LAB_P0_r896.md` | 本报告 |
