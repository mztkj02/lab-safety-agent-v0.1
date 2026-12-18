# B1d bb 叠图目视抽检 + facts_v2_guard 回放（round661）

- 日期：2026-12-19；基线 `1218noon @ 13e13e0`
- 输入：`reports/fusion/prompt_ab_compact_bb_pilot_work/raw_responses.json`（B1d 两轮×4 图，8 条）
- 方法：用 `facts_v2_guard.guard_facts_response` 回放 8 条；把 **round2** 的 4 张图 bb 叠到 `data/synth/*.jpg` 上，2× 放大后由 Lead 单评审目视看框是否落在对象/标签上。叠图：`reports/fusion/prompt_ab_compact_bb_pilot_work/overlays/*_r2_overlay.png`；逐框数据：`reports/fusion/prompt_ab_compact_bb_pilot_spotcheck.json`。
- **性质：单评审目视、无 bbox 金标、无 IoU/多人一致性；只是“格式合法≠定位准确”的风险检查，不是定位准确率或验收。**

## 1. guard 回放（8 条真实 B1d 输出）

| 指标 | 结果 |
|---|---|
| status=ok / parse_ok | **8/8** |
| 风险候选（两轮一致） | `flammable_near_heat`（flammable_02）、`reagent_management`（reagent_01）；confuse_03 / confuse_02 无候选 |
| `evidence_missing` | 每轮 12（flammable 3、reagent 5、confuse_03 1、confuse_02 3）；**B1d 实际把 flags 对应 ev 全省了** |
| `needs_human_review` | 8/8 为 True |
| candidate 绑定 | flammable / reagent 的 `candidate_objects` 均**未带 `:oX` 对象 id** → guard 标 `binding_missing=True`；`valid_object_ids=[]` |

→ guard 正确把“可解析但证据/绑定弱”的候选留下来并标人审；**不能拿 B1d 候选直接进规则终判**，需先补 ev、绑对象 id 或解析侧降级。

## 2. 叠图目视结论（round2，13 个 bb，全部合法 0..1）

| 图 | 框数 | 目视评价（Lead 单评审） |
|---|---:|---|
| `synth_flammable_near_heat_02` | 3 | o1 左侧大瓶贴合（但只 flag liq，未标容器标签）；**o2 绿色窄框偏到加热管下半段+台面**，未覆盖火焰/上部；**o3 蓝色框压到右下纸巾/台面下部**，只部分落在纸巾卷。 |
| `synth_reagent_management_01` | 5 | **o1 红框落在左下金属支架/底座（被标 container）——明显错位/伪对象**；o2/o3/o4 框基本落在三个大瓶，但都只框到瓶身下半段，**没有覆盖顶部中文标签带**；o5 最右窄框只擦到小瓶边缘（部分）。 |
| `synth_confuse_03` | 2 | o1 红框只框到电热板前部旋钮/显示区下半，不是整机；**o2 绿框在右下塑料台面/桌沿，被标 paper_textile，疑似错位**。 |
| `synth_confuse_02` | 3 | o1 红框基本落在左侧大烧杯瓶身；o2 绿框基本落在塑料袋/试剂瓶；**o3 蓝框落在右侧空白墙/窗区域，被标 container——明显空框/幻觉**。 |

**粗分类（主观、仅供参考）**：13 框里约 **6 个基本贴合对象、4 个局部偏移/只盖一半、3 个明显错位或空框**；且 3 个试剂大瓶都**未覆盖标签区域**。

## 3. 结论（对扩量的约束）

1. **100% 格式合法 ≠ 可用于裁剪/定位**：如果把 B1d `bb` 直接当 active evidence 的 crop 目标，约三成框会裁错/裁空，试剂标签 crop 也会漏掉标签带。
2. **当前 bbox 只能当“候选搜索区域”，不能当证据**：接 active evidence 前需在调用层加 padding/对象扩张（或对瓶类扩到全高），并保留原图上下文；先人工/多人抽检 ≥20-30 框再扩 synth 全量。
3. **`ev_missing` 是真问题**：B1d 为压 token 把 ev 全省了，risk candidate 没有可见依据；guard 已标 `needs_human_review=True`，不能绕过。下一步要么提示词恢复短 `ev`（B1c 本来有，B1d 却被省略），要么解析侧把无 ev 对象降为弱候选。
4. **guard 可回放但未接 pipeline**；本报告不改变任何运行指标/默认配置。

## 4. 下一步可接活

1. **B1e 提示词**：要求 `flags` 必有短 `ev`（≤24字）+ candidate 必带 `:oX` 绑定；bb 可选但框类要覆盖整对象（尤其瓶身+标签带），先 4 图复跑验证 `ev_missing` 下降。
2. **bbox 扩边策略**：对 glassware/container 框做 1.2~1.5× 扩边或按标签带规则，接 active evidence 前用本叠图集回归。
3. **人工/双评审抽检**：对 B1d bb 22+ 个框做“对/偏/空”三档标记，作为后续 bbox 精度基线（不是金标）。
4. **再扩 synth 全量 47**：仅当 ev_missing 下降且 bb 抽检通过后；仍是方向性 pilot，不是验收。 
