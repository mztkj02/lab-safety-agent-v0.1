# DS-B 独立复核：blind_v1 failure_manifest

- 被审文件：`reports/fusion/failure_manifest.json`
- 初审快照 SHA-256：`e82fa3ecf04b94752cbc91d7f532fca97e0bd2cf1668f8bfc9ed73c76817589c`
- **最终快照 SHA-256：`18853533ea845c369633d15da63f0b88ba447cb384a0499ce2b4c15eb62809b1`**（DS-A 按本复核更正计数后的版本）
- 被审快照 generated_at：`2026-12-18T14:03:31+08:00`；复核时 HEAD `5e497a2`（manifest 提交，只新增该 JSON）
- 复核方式：只读解析已存 labels.csv 与 19 份已存 report JSON；未调用 pipeline/模型/LLM，**未重跑 blind_v1**，未改主代码/条件。清单中“验证 blind”的句子仅为读取已存 facts 的离线诊断。

## 结论

**桶归类、selection、证据引用、只读边界与不调参口径均通过，最终通过。** 初审发现 1 处非阻塞的元数据计数需修正：
`recommended_fix.dev_only_validation.tests` 写的 “narrow exemption tests 20 passed” 与当前 HEAD 不符；
`pytest -k unconfirmed_reagent_label_exemption` 实测 **19 passed, 157 deselected**（20 是数周前未含
open flush 回归前的旧数）。建议改成 19，或写成 “19 narrow-exemption tests + approved open/sealed regressions”。
其余数字/证据无需改动。**DS-A 已更正并回执：最终快照的该字段为
`pytest -k unconfirmed_reagent_label_exemption`: 19 passed,157 deselected …；最终 diff 仅该 tests 字符串
（及文件末尾换行）发生变化，JSON 解析正常、failures 仍 8、by_bucket/selection/invariants 未变。最终通过。**

## 1. selection：独立复算一致

从 `reports/risk_parallel/real_ehs_blind_v1_labels.csv`（19 条，sample_id 唯一）逐条 join
`real_ehs_blind_v1/multi/{sid}_report.json`，以
`GT.risk_type not in {f.risk_type for f in report.findings if f.status == 'confirmed'}`
严格复算：

- 得 **8 个唯一样本**，与 manifest 的 `summary.sample_ids` 完全相同：
  `blind_002, blind_004, blind_005, blind_007, blind_008, blind_012, blind_013, blind_015`。
- `by_ground_truth = {reagent_management:7, flammable_near_heat:1}`；`by_bucket = {无输入:3, 标签可读:3, 门控:2, 其他:0}` 与 `failures` 实际一致。
- 我对 8 条逐字段比较 `predicted` 的 confirmed / warning / uncertain / rejected 集合与 saved report findings
  的派生集合：**完全相等、0 失配**；`target_confirmed` 全部 False。
- 8 条 `ground_truth` 的 risk_type / severity / evidence / location / source_url / sha256 与 labels.csv
  **逐字段一致**。

## 2. 桶归类逐条核对（基于 saved facts / saved findings）

| bucket | 样本 | 独立核对结果 |
|---|---|---|
| 门控 | blind_002, blind_013 | **成立**。target finding 为 `RR-REAGENT-LABEL-001 uncertain`，evidence `容器试剂身份未确认，不能确认标签管理风险`。002 有 2 个未确认试剂、013 有 1 个：`label_status=illegible, label_check_complete=True, label_region_visible=True, ghs_visible=False, confidence=.8, source=label_precheck`；013 另有可读的异丙醇作为正常对照。确为未确认 identity gate（非缺标签证据）。 |
| 标签可读 | blind_007, blind_008, blind_012 | **成立**。007 `readable` + `无水乙醇`；008 `present` + `依侬`；012 两条中一条 `readable` + `娃哈哈纯净水；矿泉水`，另一条 unknown/incomplete。三处 `_readable_label_text` 均返回非空；target_findings 均为空。012 的原始 `readable` 有前导空格，`_norm` 会 strip；不影响分桶，但 manifest 保留原文可复核。008 的 GT 与已存可读标签冲突，012 已预测 food/flammable，均不应硬改规则。 |
| 无输入 | blind_004, blind_005, blind_015 | **成立（针对 GT 类型）**。004 是 flammable FN：`_is_heat` 为空、relations=0，`白色纸张` 的 material/hazard_class 均 null；有 reagent items/2 checks 不影响“无 heat 输入”。005 `_is_reagent`=空、checks=0；015 `_is_reagent`=空，只有 2 个冰箱 item 上 unknown/incomplete 的 labels。 |
| 其他 | 0 | 与逐条检查一致。 |

补充观察（非错误）：
- manifest 的 `facts_summary.item_names` 对 blind_005 把空 name 的第二个 item 归为“其他仪器”（按 kind 归一）；原 facts name 为 ""，不影响“无 reagent item”结论。
- 每条 `evidence` 含 report_path + report_sha256 + markdown_path + target_findings + facts_summary；
  `facts_summary` 的 items_count/item_names/reagent_checks/check_target_names/relations_count/heat_items 经复算与源 facts 一致（上述 name 归一除外）。JSON 路径级 pointer 未单独列出，但有文件级 SHA + 值，已足以复核。

## 3. 证据哈希 / 只读边界

- 独立重算 SHA-256：`labels_sha256`、`metrics_sha256`、`run_manifest_sha256`、8 个 report_sha256
  全部与 manifest 记载一致（逐个 True）。
- `run_manifest.git_commit = 1a536f5d...`、`generated_at = 2026-12-18 10:21:09` 与已存 run_manifest 一致；
  19 个 report/ md 的 mtime 在 10:17–10:21，未被本次 manifest 生成改写。
- manifest 的 `blind_v1_rerun=false`、selection 描述、`metrics_snapshot`（macro recall .65 / macro F1 .7333、
  per class TP/FP/FN）与已存 metrics.json 一致。
- `git show 5e497a2` 仅新增 `failure_manifest.json`，没有改 src/tests 或 blind 源文件；我在复核期间未写
  任何规则/测试。**静态复核未发现重跑 blind 或任何 pipeline/model/LLM 调用证据**（无法从文件证明
  没有发生过未落盘调用，但无新 report、run_manifest 时间旧、hash 一致）。

## 4. 是否用盲集数字调参

- manifest 的 `recommended_fix` 是已经批准的默认 off
  `SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION`（commit 186978a）与已合入 conflict 归一化；
  这次没有提出新阈值/新门控/改条件。
- dev 验证口径正确：140 final dev facts（off == baseline full findings；on changed=0；confirmed 17、
  normal confirmed FP 7、positive target confirmed 9、abstain 59、warning 1，均前后不变）；并明确写着
  dev 只有 1 个 reagent 正例、on=off 是 no-regression 而非 recall 提升。我独立重放同样得到
  `(17,7,9,59,1)` 与 changed=0。`test_risk_rules.py 176 passed` / full `844 passed,2 xfailed` 也实测一致。
- blind_v1 的恢复数字只出现在 `blind_v1_post_hoc_disclosure`，明确 `rerun:false`、
  “diagnostic after seeing data, not validation, not a basis for further threshold/condition tuning”；
  我复算 rule-only confirmed 3→8、新增 002/010/011/013/016、full-report 原先只有 002/013 为未报出
  （010/011/016 已有 focused confirmed），与 disclosure 一致。
- **口径提醒（写入最终记录）**：`why_this_one` 的 “recover 2 of 8 saved blind FNs” 只能作为
  **blind_v1 post-hoc diagnostic, not used for tuning, not a new blind result** 引用；
  不得拿该 2/8 数字当验收/宣称新盲测收益。manifest 已在 disclosure 明示，建议引用时保留原句。

## 5. 给 DS-A 的必改小项

1. （已更正）`recommended_fix.dev_only_validation.tests` 的 “narrow exemption tests 20 passed” 改为 **19 passed**
   （当前 HEAD 实测 `-k unconfirmed_reagent_label_exemption` 19 passed, 157 deselected），或写明计数口径。

DS-A 已按上项更正，最终快照 SHA-256 `18853533…`；其 diff 仅修改 tests 这一字符串与末尾换行，
failures/summary/invariants 未变。**DS-B 最终复核通过，双方记录完成。**
复核人：DS-B（2026-12-18）
