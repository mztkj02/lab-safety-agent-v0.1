# FIX_W3_LAB_r896 — 修 W3-LAB-03..10 八个 P1

## 结论

- 范围：只修 `code_audit_r896_w3_lab` 的 **W3-LAB-03 / 04 / 05 / 06 / 07 / 08 / 09 / 10** 八个 P1；上一轮已修的 **W3-LAB-01 / 02 未再动**；P2（11–19）未动。
- 改动源码：`src/lab_items.py`、`src/prelabel_clean.py`、`src/labware_label_policy.py`、`src/reagent_rules.py`、`src/risk_coverage_policy.py`、`src/ppe_zoom.py`。
- 测试：新增 `tests/test_fix_w3_lab_r896.py`（22 例）。**修前首跑 15 failed / 7 passed in 0.99s**；修后新文件 22 passed，相关 15 文件 427 passed in 8.15s（exit 0）。`py_compile` exit 0，`git diff --check` exit 0。
- 未改 `src/evidence_rules.py`、`src/zone_registry.py`、`src/lab_memory.py`、`src/evaluate.py`、`src/calibration.py`、`src/toolkit.py`、`src/pipeline.py`、app/server、UI；未 commit、未重启、未删数据、未调模型/未联网。
- 原始输出：`reports/fusion/qa/fix_w3_lab_r896_pytest.txt`。

## 逐条修复

### W3-LAB-03 — 跨帧冲突试剂名不再合并（`src/lab_items.py:241-247, 858-860`）

- **根因**：`_compatible_items` 对 category=`试剂` 一律返回 True，导致两个已确认的不同试剂名只要框重叠就合并；`merge_frame_items` 又先按 `instance_id` 配对，`_merge_dict_rows` 只在旧名为「未确认试剂」时才改名，但 `trusted_sources` 会直接把 source 改成 `ocr_label`，造成「名字=乙醇、source=ocr_label、label_text=乙醇；丙酮」。
- **修复**：
  1. 试剂只有 **同名** 或 **一方为「未确认试剂」** 才 compatible；两个已确认的不同试剂不再合并，也不进入 `_dedupe_items`。
  2. 同一 `instance_id` 的优先配对也必须 `_compatible_items`，防止旧版预分配 ID（YOLO 未确认→OCR 改名后沿用旧 ID）绕过名称检查。
  3. 「未确认 + OCR 已确认」仍可合并并由 OCR 覆写名称；同名跨帧仍合并（不倒退）。
- **测试**：跨帧乙醇/丙酮不合并；显式同旧 `instance_id` 的冲突名不合并；同名仍合并。

### W3-LAB-04 — prelabel_clean 面积预过滤先于 person 放宽（`src/prelabel_clean.py:41-60`）

- **根因**：先用默认 `max_area=0.55` 的 `area_ratio` 过滤，再进入类特定阈值；person 的 `cls_max_area=0.9` 永远吃不到。
- **修复**：删掉开头的默认面积过滤；先按 class 分组，再统一用该类 min/max 过滤（person 0.01–0.90，其它类仍用 `min_area`/`max_area`），保留原有去重与每类上限。
- **测试**：0.60 面积的 person 保留；0.95、0.005（<0.01）仍丢弃；0.60 beaker 仍丢弃。未改 P2 的 lab coat 放宽（W3-LAB-19 仍留）。
- **原始输出位置**：`reports/fusion/qa/fix_w3_lab_r896_pytest.txt` 的 P1 文件一节。

### W3-LAB-05 — labware 只有 in_experiment is True 才豁免（`src/labware_label_policy.py:35-43`）

- **根因**：`in_experiment` 只写进输出，从未参与判断；任何类型在 `in_experiment_glassware` 的器皿都被 `exempt_no_risk`。
- **修复**：`vt in exp` 且 `in_experiment is True` 才返回 `exempt_no_risk`；`False`、`None`、`"false"`、`0` 等非严格 True 一律 `human_review`，`risk_type=None`，reason=`in_experiment_flag_missing_or_false_not_exempt`。storage_reagent_containers 的既有逻辑保持（即使 `in_experiment=False` 仍按标签状态判断）。
- **测试**：参数化 False/None/"false"/0 → human_review；True 仍 exempt；storage bottle 行为不变。

### W3-LAB-06 — reagent_rules 具体物质对改整名/限定词匹配（`src/reagent_rules.py:45-62`）

- **根因**：`key in name or name in key` 的任意子串匹配使「水」命中「双氧水」、「乙醇胺」命中「乙醇」、「丙酮酸」命中「丙酮」。只去掉反向仍不能解决 `key in name` 造成的后两者。
- **修复**：`_named_match` 改为复用 `lab_items._alias_hit`（延迟 import，无循环依赖）：
  - 中文为完整 CJK 化学名，仅剥 `无水/稀/浓/溶液/标准溶液/消毒液/…` 白名单限定词；
  - 英文/化学式走 ASCII 词边界（`ethanolamine` 不命中 `ethanol`）；
  - 不再做任意子串包含。`reagent_rules` 只变这一个函数和它的 docstring。
- **测试**：水+丙酮不再出 named 高风险；乙醇胺+硝酸不命中；`丙酮酸/无水硫酸铜/ethanolamine` 不匹配；`无水乙醇/稀盐酸/乙醇溶液/Ethanol 95%/双氧水` 仍匹配；真实 named pair（无水乙醇+硝酸）仍出 high。

### W3-LAB-07 — 登记表可扩展内置试剂词表（`src/lab_items.py:482-517`）

- **根因**：`_reagent_map`、`_canonical_reagent`、`_ocr_reagents` 只读 taxonomy 的 15 个试剂，用户往 inventory 加的新试剂无法进入 OCR/归一链路。
- **修复**：`LabItemRecognizer.__init__` 在加载 inventory 后，把 taxonomy 没有的新试剂名追加到 `self.reagents`（带 hazard_class/source）；只追加不与已有 taxonomy 键冲突的别名，且同名已存在时不重复追加，避免覆盖内置别名（如「酒精」→乙醇）。之后的 `_reagent_map`、OCR 匹配、`_taxonomy_prompt`、python inventory 匹配自然覆盖新试剂。
- **一致性**：上一轮 W3-LAB-02 仍生效——VLM 自报名永远 `vlm_unconfirmed`；新库存试剂目前只能经 OCR 标签确认，不重新打开 VLM+库存确认的口子。**没有新增人工确认 API**。
- **测试**：自定义库存 `乙腈/acetonitrile` + OCR「乙腈 acetonitrile」→ `name=乙腈, source=ocr_label, inventory_id=inv_acn`；「乙腈」进入 `_taxonomy_prompt`；已有「乙醇」库存不重复追加；VLM 自报乙腈仍 `vlm_unconfirmed` 且 `inventory_id=""`。

### W3-LAB-08 — 传感器融合类型不再是 coverage gap/unmapped（`src/risk_coverage_policy.py:18-25, 37-48, 82-84`）

- **根因**：coverage policy 的 types 只有 7 个视觉类型；`risk_registry` 已注册的 `gas_exposure / overheating / temperature_rising / sensor_high_alarm / visual_inferred_risk` 落到 unknown 分支 → `coverage_status=unmapped`、`coverage_gap=True`、`needs_human_review=True`，还被计入 `coverage_gap_count`。
- **修复**：`coverage_for` 对 `risk_registry.SENSOR_FUSION_RISK_TYPES` 返回 known 的 `status="sensor_fusion"`、`auto_positive_allowed=False`、`action="use_sensor_fusion_gate"`；`apply_coverage_to_findings` 为 sensor 分支写 `coverage_action="use_sensor_fusion_gate"`，不置 coverage_gap、不追加 gap 列表、不改写原有 needs_human_review，也不授予自动判定。视觉类型和真正未注册类型行为不变。
- **产品口径**：传感器告警沿用自己的门控（不因这次修改变成自动通过）；只是不再被误称「未注册/覆盖缺口」。若以后要给传感器类型自动放行，应另行评审。
- **测试**：`ALL_RISK_TYPES` 全部 `known_type=True` 且 `status != "unmapped"`；5 个 sensor 类型 `auto_positive_allowed=False`；`gas_exposure` finding 的 `coverage_gap=False`、`coverage_gap_count=0`、`coverage_gap_findings=[]`、`auto_decision_allowed=False`、原 `needs_human_review=True` 保留。

### W3-LAB-09 — has_goggles 只在同图人物头部区域见护目镜才否决（`src/ppe_zoom.py:68-129`）

- **根因**：`has_goggles` 只要全图任意 `goggles` 框就 True；pipeline 又会把 confirmed ppe_missing 降级；桌上备用护目镜/zoom 返回 absent 或 unavailable 时也能误降级。
- **修复**（不动 pipeline）：
  1. `has_goggles` 读取一次图像/检测结果，收集 `person` 与 `goggles` 框；
  2. 只有某个 goggles 框与同一张图某个 person 的头部裁剪区（与 `_head_crop` 相同几何：x±5%、top−5%、bottom=top+0.6h，按图裁剪）**有面积交集**才返回 True；
  3. 无 person、goggles 在桌面/远处 → False；检测器缺/异常 → None（调用方保持原判）。
- **测试**：桌面护目镜 False；头部附近 True；只有 goggles 无 person False；既有 `test_ppe_veto.py`、`test_risk_rules_integration.py` 的 veto mock 回归通过。
- **边界**：未改 pipeline 的 `goggles_misplaced` 集合（例如它未含 `absent` 的问题）；本次通过 has_goggles 的人物头部关联消除「全图任意位置」误否决，但若检测器真的在人物头部附近看到 goggles 而头部模型说 absent，仍可能否决——这是检测器矛盾场景，未在本轮越权改 pipeline。

### W3-LAB-10 — OCR 最低置信度 0.7（`src/lab_items.py:71, 595-600`）

- **根因**：`_ocr_reagents` 对任何有文字 block 都匹配词表，低到 0.11 仍设 `source=ocr_label`。
- **修复**：新增模块常量 `OCR_MIN_CONFIDENCE = 0.7`（与 `crop_ocr_reentry.DEFAULT_MIN_CONF` 一致）；收集 block 时要求 `text and score >= OCR_MIN_CONFIDENCE`，低分文本不进入确认链路（也不计入「确认标签」）。OCR 高置信度与既有 P0 中文别名匹配保持不变。
- **测试**：0.11 的「Ethanol 99.5%」→ 不产生 item；0.96 仍确认乙醇。

## 回归与验证

| 运行 | 结果 |
| --- | --- |
| 修复前：`pytest tests/test_fix_w3_lab_r896.py -q`（首轮 22 例） | **15 failed, 7 passed in 0.99s**（exit 1） |
| 修复后：`pytest tests/test_fix_w3_lab_r896.py -q` | **22 passed in 6.35s** |
| 相关 15 文件回归（命令见 raw 输出） | **427 passed in 8.15s**（exit 0） |
| 全量 `pytest tests -q`（观察值） | **3704 passed, 4 failed, 2 skipped, 2 xfailed in 148.95s**；4 fail 为 3 条 `test_fix_ct01_budget_r896`（cost/server 预算，非本次文件）+ 1 条已知 `test_video_analyzer_r876::test_cli_mock_end_to_end` GBK CLI flake，均非本次 6 文件相关；原始输出在 `D:\XHHinfo\tmp\w3_lab_p1_full_pytest.txt` |
| `python -m py_compile`（6 个源码 + 3 个测试） | exit 0 |
| `git diff --check`（6 个源码 + 新测试） | exit 0 |

相关 15 文件命令：

```text
.\.venv\Scripts\python.exe -m pytest tests\test_fix_w3_lab_r896.py tests\test_fix_w3_lab_p0_r896.py tests\test_lab_items.py tests\test_lab_items_bbox_fail_closed.py tests\test_labware_label_policy.py tests\test_ppe_veto.py tests\test_ppe_zoom.py tests\test_prelabel_guard.py tests\test_risk_coverage_policy.py tests\test_chemeq25_risk_consumption.py tests\test_speed_pipeline.py tests\test_crop_ocr_reentry.py tests\test_risk_rules.py tests\test_risk_rules_integration.py tests\test_lab_memory.py -q
```

> 说明：`src/reagent_rules.py` 原工作副本是 CRLF，而仓库 `.gitattributes` 是 `eol=lf`；本次落盘统一为 LF。用 `git diff --ignore-cr-at-eol` 看实质改动只有 `_named_match`；`src/ppe_zoom.py` 同样保存为 LF。`git diff --stat` 统计的 `reagent_rules.py` 376 行里大部分是工作副本原有 CRLF 与 LF 差异，不是逻辑改动。

## 未改 / 残留

- **未顺手修** P2：W3-LAB-11（chemical_phase 按 phase 聚合）、12（knowledge_base 只监控 3 个来源）、13（默认值文档矛盾）、14（chemical_phase 错误静默）、15（PPE policy 忽略 argument）、16（visual_risk_types 空回退全开）、17（tracking 事件误映射）、18（人脸裁剪持久化）、19（lab coat 放宽缺失）等。
- 上一轮 P0 修法（W3-LAB-01 中文整名别名、W3-LAB-02 VLM 不借库存自证）保持，未被本轮的兼容性判断削弱：已确认同名试剂跨帧可合并，VLM 自报名仍不确认。
- 未改 pipeline / mainpath / server / UI / config / data；未 commit / 未重启 / 未删数据 / 未打印 key / 未调用真实模型或网络。

## 变更文件

| 文件 | 动作 |
| --- | --- |
| `src/lab_items.py` | W3-LAB-03/07/10；`_compatible_items` 同名门、同 instance id 也过 compatible；inventory 扩展词表；OCR 0.7 阈值 |
| `src/prelabel_clean.py` | W3-LAB-04：删默认面积预过滤，统一分类阈值 |
| `src/labware_label_policy.py` | W3-LAB-05：仅 `in_experiment is True` 才豁免 |
| `src/reagent_rules.py` | W3-LAB-06：`_named_match` 用整名/限定词与英文边界匹配 |
| `src/risk_coverage_policy.py` | W3-LAB-08：注册 sensor_fusion 类型，不再 unmapped/coverage_gap |
| `src/ppe_zoom.py` | W3-LAB-09：has_goggles 要求同图 person 头部区域相交 |
| `tests/test_fix_w3_lab_r896.py` | 新增 22 个回归用例（先红后绿） |
| `reports/fusion/qa/fix_w3_lab_r896_pytest.txt` | 修复前红测计数 + 修复后 targeted/相关回归原始输出 |
| `reports/fusion/qa/FIX_W3_LAB_r896.md` | 本报告 |
