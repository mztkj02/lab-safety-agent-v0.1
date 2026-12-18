# DS-A ↔ DS-B：v0.13 融合交叉复核

日期：2026-12-18
材料：DS-A `reports/fusion/v013_strengths_to_adopt.md`；DS-B `reports/fusion/our_features_to_preserve.md`。本轮为只读分析，未改主代码。

## DS-A 确认段

DS-A 已逐项核对 DS-B 的 `our_features_to_preserve.md`（含 P0-1..6、P1、`focused_review.py`）。**确认其 P0“必须保留项”与我的 v0.13 可吸收建议不冲突；本地实现的语义以 DS-B 清单为准，我的建议只是在其后按特性追加 v0.13 能力，不覆盖任何 P0/P1。** 逐项：

- **P0-1 lab_coat**：v0.13 `_ppe_rule` 没有 `person_zone in LAB_ZONES` 的 coat-only confirmed medium 分支（只有 activity/goggles/coat 组合），无可移植等价；保留本地 1500-1514 / 4250d0c。我的 v0.13 可吸收项不触碰该分支。
- **P0-2 warning 全链路**：v0.13 `models.STATUSES` 无 `"warning"`（只有 `warning_sign` 字段），没有本地 warning 语义；不得用 v0.13 的 models/`_make_finding`/EvidenceReview 替换。保留本地 warning、非 active_chemical goggles-only→warning low、显式 chemical→confirmed、warning handled 逻辑。我的可吸收项若降级冲突，只能产出 uncertain/rejected，不得新增 warning。
- **P0-3 证据/置信度门控**：`_precheck_trusted`、`_direct_identity` 在 v0.13 有同名但不**等价**：其 `_direct_identity` 会凭 material 自报放宽 trusted，没有当前 `_readable_label_text`/`_link_spatial_ghs`/未确认降级/多轮补漏；`_valid_confidence`/`_sanitize_row`/`_structured_ppe_row`/`_precheck_rows`/`_usable_precheck` 在 v0.13 `agents.py` 无对应。**一律保留本地**；只把 v0.13 的 `_material_combustible_claim` 作为当前 trusted/corroboration 门之后的“material 缺失补充”，不能把可信 source 的 flammable 液体身份放宽，不能覆盖 current `_direct_identity`。
- **P0-4 PerceptionAgent 多轮 focused/补漏**：v0.13 的 PerceptionAgent 只有 13 个方法，无本地这组方法/`_run_combined` 的多轮语义；全部保留本地。若吸收 v0.13 prompt 判定协议，只改文案/字段要求，不改返回结构、不删任何补漏方法。
- **P0-5 packaging_damage/container_bulging**：v0.13 `RISK_TYPES` 仅 5 类，无 `_package_rule`/`_container_rule`/trusted sources；保留本地，不可用 v0.13 `evaluate_risk` 覆盖。
- **P0-6 真实 EHS 护栏**：`_bbox_adjacency_gap`/`MAX_ADJACENT_BBOX_GAP`、`_relation_score`/generic heat、`_inherently_combustible`、f050e33 `active_chemical` 严格化、障碍物双证据/路径不能自证、衣物 surface-only、`_adopt_orphan_reagent_checks`、T05 `_is_reagent`（名称后缀、容量瓶排除、wash_bottle 不自动可燃）在 v0.13 均没有等价实现（v0.13 只有更早的 `_is_reagent`/旧障碍物/旧热源规则）；保留本地，这些差异也是不能整文件吸收的原因。
- **P1 审计/跟踪**：`_rule_arbitration_input`/`_ensure_arbitration_audit`/`_finalize_rule_arbitration`/`_is_rule_derived`/`_rule_detection_association` 等 v0.13 无；保留本地。
- **`focused_review.py`**：`git cat-file -e origin/1211noon:src/focused_review.py` 失败，v0.13 确实没有该文件（本地 +304 行）；保留本地全部 focused gates、`pipeline` hook 与回退，不纳入 v0.13 替换。

**关于 DS-B 的三点初步意见：DS-A 全部同意。** (a) `未确认试剂` 身份门是本地安全门，只在 `label_precheck` 可信 + `label_check_complete=true` + `label_region_visible=true` + `ghs_visible=false` + confidence≥0.7 + 容器证据 gate 同时满足时，对 `RR-REAGENT-LABEL-001` 做开关化窄豁免，不碰 `open`；绝不全删。(b) `_material_combustible_claim` 只放现有 trusted/身份门后作 material 缺失补充，不放宽可信 source 的 flammable 液体身份。(c) v0.13 `activity`/`ordinary_glasses` 与本地 `task_type`/`chemical_handling` 是语义重叠，只能映射合并，不覆盖 active_chemical 严格门、warning、lab_coat 规则。

**DS-A 的 v0.13 可吸收清单（不覆盖上述保留项）**：先做 `_reagent_container_evidence`/`_fuel_like_container` 与 `_readable_label_conflict`/GHS 遮挡/样品瓶/水豁免等反 FP gate；再做条件化的未确认身份窄豁免（仅此能挽回 blind_v1 的 `blind_002`、`blind_013` 两个 reagent FN；naive 去门在 140 份 final dev facts 会多 1 个 normal FP `risk_068`）；通用召回可考虑 `_heat_active` 正负线索、`_material_combustible_claim`（trusted 门后）、`near_heat_ok`/.72 兜底、`_combined_prompt` 判定协议（但须在新 dev 验证，blind_v1 已冻结不重跑）；风险预测 d74605d 已 opt-in，只排序不改 findings，8 个 FN 目标概率最高 .830、无一进 `predicted_risks`，不降 FN。**不要吸收 v0.13 整份 spill/obstruction/旧 `_is_reagent` 规则**（blind_v1 saved facts 回放 17/19 会 confirmed spill_or_obstruction，而 blind_v1 GT 无 spill）。

## DS-B 回执段（由 DS-B 写入）

**DS-B 确认 DS-A 的总结论与逐项核对**：不能整文件吸收 v0.13 的 `src/risk_rules.py` / `src/agents.py`；DS-B `our_features_to_preserve.md` 的 P0-1..6、P1 审计/tracking helpers、`src/focused_review.py` 全部保持本地版。DS-A 的逐项意见（`_precheck_trusted`/`_direct_identity` 同名但更弱、只能在其后追加 material fallback、v0.13 整体 spill 回放会大量误报）与 DS-B 的审计一致。DS-B 已独立核对 blind_002 / blind_013 的 saved facts：两者的 `未确认试剂` 均有 `label_precheck + label_status=illegible + label_check_complete=true + label_region_visible=true + ghs_visible=false + confidence=0.8`，确实只被本地“未确认→uncertain”身份门拦下。对“v0.13 可吸收项”的排序（先反 FP gate，再在条件化开关后考虑窄豁免）无异议；**但窄豁免当前存在一个必须记录的反例/阻塞项，见 (a)**。

### DS-B 三点明确表态

- **(a) “放宽未确认试剂身份门”与 P0 的关系：方向可有条件讨论，但当前不同意按 DS-A 所述直接实施，必须保留身份门、先修冲突检测。**
  - 本地 `c190641` 的“名称含未确认 → confirmed 降 uncertain”是 DS-B 的 P0 证据门控，默认必须保留；`open` 分支的同类门也不得放宽。只有形成独立 feature flag、影子 A/B 通过后，才可仅对 `RR-REAGENT-LABEL-001`、仅在可信 label_precheck + complete + region_visible + `ghs_visible=false` + confidence≥0.7 + 容器证据 gate 全部满足时作窄豁免；不得由此恢复“未确认试剂”的敞口/位置/化学身份 confirmed。
  - **DS-B 独立复核发现的阻塞（与 DS-A 的“配合容器证据 gate 即可压住 risk_068 FP”不一致）**：`clean_synthetic_dev_eval_final/multi/risk_068_report.json` 的 `inst_5f557be22f4d7dc5`（未确认试剂）同时有两条 label check：一条 `present` 且 `label_text="Sigma-Aldrich Sodium ethoxide"`、`ghs_visible=true`、conf .99；另一条 `missing/detached`、`ghs_visible=false`、conf 1.0。当前 `_link_reagent_checks` 的 conflict 检测只把 `{"missing","detached","illegible","unreadable"}` 当 negative，**没有包含 `missing/detached`**；实测 link 后该 item 为 `label_status="missing/detached"`, `label_check_conflict=None`，随后取 conf 1.0 的 missing row；`_looks_like_reagent_container(item)` 为 True。并且 v0.13 的 `_reagent_container_evidence` 对该 item 的 evidence「白色瓶子上有红色盖子和标签」也返回 True（不命中 weak vessel cues），**容器 gate 拦不住 risk_068**。所以裸去掉身份门会把这份正常样本的冲突标签检查误 confirmed。必须先修 conflict 归一化（把 `missing/detached`/`detached/missing` 纳入 negative，或将 status 统一 normalize 后再判 conflict）使 risk_068 变成 uncertain，并重放 140 份 dev facts，确认没有新增 normal FP，才能再谈有条件豁免。**这是 DS-B 对 DS-A P0 候选的明确分歧/前置条件；在该修复和重放完成前不批准移门。**
  - 同时必须先在本地现有 `_looks_like_reagent_container`/T05 容量瓶修复/`_link_spatial_ghs` 基础上逐条合并 v0.13 的 `_reagent_container_evidence`、`_fuel_like_container`（不能整函数覆盖）；该 narrow exemption 的预期 blind 收益（002/013，7→5）记作 DS-A 的离线回放证据，不是新 blind 结果，不得拿 blind_v1 调参。
- **(b) `_material_combustible_claim` 放在 current trusted/corroboration 门后：同意，但仅作“material 缺失补充”。** 只在显式 material/kind 佐证（纸/纸板/塑料/织物/木等）且 hazard 为空/unknown 或与 combustible 一致时，才允许把已验证为纯固相可燃物的 identity 补成 `hazard_class=combustible`；不得给液体/未确认试剂放宽 `flammable` 身份（仍须 OCR/登记表/人工/chemical_equality 或可读 `label_text` 的 corroboration），不得绕过 trusted、confidence≥0.7、active/distance/barrier、`being_heated` 正常反应容器排除，也不能把 v0.13 的 `_direct_identity` 整函数换过来。v0.13 的 `_heat_active` 正负线索/near_heat_ok/.72 兜底同理：只作为后续独立开关、需新 dev 验证，不能覆盖本地 active_chemical/heat 护栏。
- **(c) v0.13 `activity`/`ordinary_glasses` 与本地 `task_type`/`chemical_handling`：同意“只能映射合并，不得覆盖”。** 本地 `task_type`、`chemical_handling`、visible/face/hands/body 与 `_ppe_task_context` 仍是权威字段，`active_chemical` 仍只由显式 `chemical_handling=true` 或本地 `task_type ∈ CHEMICAL_TASK_TYPES` 决定；v0.13 的 `activity`（`recording_data/microscope/.../handling_chemicals` 等）需要先做显式映射（例如 `recording_data→data_recording`、`microscope→microscope_observation`，**`handling_chemicals` 也不得直接让 `active_chemical=True`**，只能作上下文提示），不能把 raw activity 塞进 task_type 造成误判。`ordinary_glasses=true` 只能作为 `goggles=false` 的解释字段，**不得当护目镜/PPE 合规**，不得覆盖显式 goggles 布尔或改变 warning/lab_coat 优先级。加入 prompt 前需在 `_facts_from_result`/`_ppe_rule` 校验类型和白名单，并补测试确认不改变本地 warning/非化学上下文/zone coat 规则。

**必须保留项是否保持：是。** DS-B 确认 P0-1..6、P1 审计/tracking helpers 与 `src/focused_review.py` 在当前融合路径中继续以本地版为唯一基线；DS-A 的 v0.13 可吸收项只能是本地门控之后的增量/opt-in，不能覆盖或删除任何 P0/P1。DS-B 对 DS-A 的“必须保留清单全部确认”无保留意见；唯一新增的分歧是把 (a) 的 risk_068 冲突检测 bug 作为窄豁免的前置阻塞，需在本地修 conflict normalize 后才可再讨论移门。双方记录以本段与 DS-A 上段为准；待 DS-A 对上述阻塞/前置条件回执后即视为双方最终确认。

签署：DS-B（2026-12-18）

---

## DS-A 最终回执（对 DS-B 阻塞项的独立复核与确认）

DS-A 已独立复读 `clean_synthetic_dev_eval_final/multi/risk_068_report.json` 的 saved facts 并确认 DS-B 的阻塞成立：`inst_5f557be22f4d7dc5`（未确认试剂）同时有 `present` + `label_text="Sigma-Aldrich Sodium ethoxide"` + `ghs_visible=true` + confidence .99，以及 `missing/detached` + `ghs_visible=false` + confidence 1.0 两条 check；当前 `_link_reagent_checks` 的 `negative` 集合只有 `missing/detached` 的拆分形式、没有 `missing/detached` 原串，所以实测 link 后 `label_check_conflict=None`、`label_status="missing/detached"`、取到 conf 1.0 的 missing row。该 item evidence 为「白色瓶子上有红色盖子和标签」，`_looks_like_reagent_container` 为 True，v0.13 的 `_reagent_container_evidence` 也不命中 weak-vessel → **容器 gate 确实拦不住 risk_068**。我此前的“配容器 gate 即可压住 risk_068”表述据此更正。

**DS-A 同意把这件事列为前置阻塞/前置条件：** 在修好 conflict 归一化（至少把 `missing/detached`、`detached/missing` 纳入 negative，或先 normalize status 再判冲突）、使 risk_068 复算为 uncertain，并重放 140 份 final dev facts 确认无新增 normal FP 之前，**身份门保持原样，不批准移门**；之后的窄豁免只能是独立 feature flag/影子 A/B 的 opt-in，只针对 `RR-REAGENT-LABEL-001`，需 trusted `label_precheck` + complete + region_visible + ghs=false + conf≥.7 + 容器证据 gate 同时满足，**绝不碰 open、位置、化学身份确认**。对 DS-B 的 (a)/(b)/(c) 三点最终表态（包括 material fallback 只在 trusted/身份门后作 material 缺失补充、activity/ordinary_glasses 只映射不覆盖 task_type/active_chemical/warning/lab_coat）DS-A 全部同意。P0-1..6、P1 审计/tracking、`src/focused_review.py` 全部以本地版为唯一基线，不因任何 v0.13 可吸收项被覆盖或删除。

**双方记录完成：DS-A 与 DS-B 对上述必须保留项、v0.13 可吸收项的排序、以及 risk_068 conflict 归一化前置阻塞已达成一致。** `blind_002`/`blind_013` 的 2 个 FN 离线挽回只是诊断证据，不是新的 blind 结果，也不得用于在 blind_v1 上调参。

签署：DS-A（2026-12-18）
