# B1f pilot + guard 解析侧降级审计（round664）

- 日期：2026-12-19；基线 `1218noon @ d840714`
- B1f：4 张合成图×2 轮，真实 HTTP 8/8 200（≤12 预算），0×429、0 降级、0 截断；同 glm-4v-flash/temp0/base64/json_object、未发 max_tokens（默认1024）
- 依据：`scripts/prompt_ab_compact_bb_evidence_f_pilot.py`、`reports/fusion/prompt_ab_compact_bb_evidence_f_pilot.json/.md`、`_work/`

## 1. B1f 做了什么

在 B1e 基础上强约束证据措辞：
- label（illegible/absent/back/occluded）的 ev 必须含标签/字迹可见依据，不得只写“瓶内有液体”；
- flags（liq/heat/comb）的 ev 须对应液体/火焰热源/可燃材质词；
- 正常量筒/培养皿/烧杯/密封袋不得乱贴 label 或化学身份；
- candidate 仍须绑 `:oX`；bb 仍求整对象含标签带；保持单行紧凑/7类三态。

## 2. 真实指标（informational，不是准确率/验收；manifest 自标）

| 指标 | B1e | B1f |
|---|---|---|
| HTTP | 8/8 200 | **8/8 200** |
| parse_ok / strict_json | 4/4 ×2 | **4/4 ×2** |
| truncation | 0 | **0** |
| completion 峰值（1024上限） | 555 | **572 / 466**（仍<1024） |
| total tokens/轮 | ~11.4k | ~12.1k（+6%） |
| 中位延迟 | ~7.5–7.8s | ~7.8s |
| ev_missing | 0 | **0** |
| candidate 绑定合法率 / bare | 1.0 / 0 | **1.0 / 0** |
| bb 覆盖 / 合法 | 100% / 100% | **100% / 100%** |
| class_checks 7/7 | ✓ | **✓** |
| 正例命中（2张，粗判） | 2/2 | **2/2** |
| 正常对照误报（2张，粗判） | 1/2 | **1/2（未消）** |

## 3. guard 实时回放（同一增强版 guard，各8帧）

| guard 指标 | B1e | B1f | 变化 |
|---|---:|---:|---:|
| `evidence_property_mismatch` | 19 | **13** | −32% |
| `candidate_weak_evidence` | 5 | **3** | −2 |
| `needs_human_frames` | 7/8 | **5/8** | −2 |
| `accepted_clean_frames` | 1/8 | **3/8** | +2 |
| `evidence_missing` | 0 | 0 | — |

**残留①（mismatch 13 未清零）**：模型把 label 从 `illegible` 换成 `absent`，但 ev 仍只写“瓶内装满液体”，无标签/字迹词（guard label_absent 词表仍不匹配）；甚至把 `label:absent` 贴到 paper_textile 卫生纸卷上。**纯改措辞不够**，需要解析侧降级 + 自纠/重问。

**残留②（正常对照误报 1/2 未消，且 guard 判该帧干净）**：`confuse_02` 两轮仍被某模型标 `reagent_management` 候选；该帧证据自洽（label/ev 匹配）所以 guard 不拦——这是**语义层“该不该报”**，不是 schema/措辞层；必须交下游仲裁 / 人审分诊（A5/A8）复核，不能靠 parse_ok 或 facts guard 当成正确。

## 4. guard 解析侧 fail-closed 降级（本轮新增）

对 `unsupported_properties` 中的属性，guard 现在不仅标记，还**从归一化 facts 清空**：
- 不支持 label → `label=""`；不支持 flag → 从 `flags` 移除；
- 原声明保留为 `claimed_label` / `claimed_flags`，`unsupported_properties` 保留，供审计；
- 引用该对象的 candidate 仍为 `weak_evidence=True`、整体 `needs_human_review=True`。
- `tests/test_facts_v2_guard.py` 16 tests 全过（更新一条测试断言清空语义）。

真实回放降级统计：
- **B1e**：19 个 label 声明 → **17 个被清空**；24 个 flags 声明 → 2 个被清空；mismatch 19、weak候选 5、human 7/8、clean 1/8。
- **B1f**：18 个 label 声明 → **12 个被清空**；24 个 flags 声明 → 2 个被清空；mismatch 13、weak候选 3、human 5/8、clean 3/8。

→ 下游适配器/规则/主动取证拿到的是清空后的安全归一化属性；无依据的标签/热源/可燃声明不会流入规则确认或裁剪取证。

## 5. 结论与下一步

- B1f 方向有小幅改善（mismatch 19→13、weak 5→3、clean 1→3），但远未解决：label 证据与语义误报；
- **不要在 B1f 上直接扩 synth 全量/dev**；下一步要么：
  1. guard-in-the-loop 自纠/重问：对 `unsupported_properties` 对象弹回一次只问“标签/字迹依据”或二次裁剪；预算由 A5 控制；
  2. 解析侧直接降级（已完成）并把该对象标 unable_to_check，不进入 candidate 绑定；
  3. 语义误报交给 A4/A5/A8：该 confuse_02 候选→needs_human_review→人审队列，不直接 confirmed；
  4. 真实 dev（非 blind）小规模 FPR shadow 才决定是否扩量；
- blind_v1 不碰；全量回归见 POST_RELEASE。**B1f 不是准确率、不是验收。**

## 可接活

1. guard-in-the-loop：一次回喂自纠（≤1次/样本，硬预算），只问 unsupported 属性对应可见证据，输出仍过 guard；不接主线前先 4 图 pilot。
2. 在 facts-v2→rule adapter 中显式消费 claimed_/unsupported 并写审计；确保不送 weak 对象（已有排除）。
3. 合成对照 confuse_02 的语义误报分析：记录候选→A8 队列；由 A4/A5 复核，勿改标签当金标。

## 6. B1f → 增强 guard → A1 适配器 零 API 联调（追加）

对 B1f 8 条真实输出，逐一走 `facts_v2_guard → facts_v2_rule_adapter.run_rule_reentry_shadow(allow_rule_upgrade=False)`：

| 帧 | 候选 | 适配器 outcome | patch_keys | applied |
|---|---|---||---|
| flammable_02_r1 | flammable_near_heat | all_candidates_excluded | [] | False |
| reagent_01_r1 | reagent_management | **rule_candidate_not_adoptable** | items,reagent_checks | False |
| confuse_03_r1 | — | 无候选（guard human=True） | — | — |
| confuse_02_r1 | reagent_management | no_rule_candidate | items | False |
| flammable_02_r2 | flammable_near_heat | all_candidates_excluded | [] | False |
| reagent_01_r2 | reagent_management | all_candidates_excluded | [] | False |
| confuse_03_r2 | — | 无候选（guard human=True） | — | — |
| confuse_02_r2 | reagent_management | no_rule_candidate | items,reagent_checks | False |

→ 8 条里 **applied=0**；即使 reagent r1 已生成 items+reagent_checks、规则也返回候选，但来源为 `second_opinion_vlm` 不在可信预检词表，规则只回 uncertain/不可采纳；桥接器如实回退。**A1 链路能安全走到规则，但现有规则口径下不会产生“合规 confirmed 救回”。** 下一步必须先评审可信来源/规则口径（或由独立 provider 的第二意见 + 人审链），不能绕过信任门。
