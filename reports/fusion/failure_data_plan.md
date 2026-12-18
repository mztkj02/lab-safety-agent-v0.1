# 从 blind_v1 真实失误反推：下一轮数据与评测改进计划

> 基线 HEAD `864`，分支 `1218noon`。仅基于已读取报告做离线分析；未重跑 blind_v1、未调参。

---

## 一、blind_v1 总览 (19 张风险 / 0 normal)

| 指标 | 值 |
|---|---|
| TP / FP / FN | **11 / 5 / 8** |
| 漏报率 | **42.11%**（Macro P/R/F1 = 0.900/0.650/0.7333） |
| flammable_near_heat | TP=4 / FN=1（R=0.80） |
| reagent_management | TP=7 / FN=7（R=0.50）— **最大缺陷桶** |
| abstain_rate | 26.32%（~5 样本弃权/被拒） |

置信区间（Bootstrap 500 次，macro F1）：**0.45 — 0.90**（19 张下 CI 宽，无法以点估计定优劣）。

---

## 二、8 个 FN 逐样本根因分桶

### A 类：VLM 感知遗漏（4/8 = 50%，最大根因）

| # | Sample ID | GT 类型 | 模型输出 | 根因 |
|---|-----------|---------|----------|------|
| 1 | `blind_005` | reagent | no reagent findings | VLM 完全未检测试剂容器（facts 仅有"other_instrument"）→ **需补容器检测召回** |
| 2 | `blind_007` | reagent | food+flammable | VLM 未看见液体标签破损；有 1 条 inventory-ethanol 但无标签异常事实 → GT-fact 不匹配 |
| 3 | `blind_008` | reagent | spill_or_obstruction | VLM label_text="依侬"（可读）→ fact 显示"有标签"；GT 说标签问题 → GT-fact 冲突 |
| 4 | `blind_015` | reagent | no reagent findings | facts 只有冰箱 + unknown 挂签，无试剂项 → 感知遗漏 |

### B 类：规则门误杀（2/8 = 25%，可修复）

| # | Sample ID | GT 类型 | 模型输出 | 根因 |
|---|-----------|---------|----------|------|
| 5 | `blind_002` | reagent | uncertain | 2 个未确认试剂瓶，label_precheck 可信（illegible/complete=true/ghs=false/conf≥0.7）；但 `name` 含"未确认"触发 c190641 身份门 → 降级为 uncertain。**v0.13 规则回放可救 (+1)** |
| 6 | `blind_013` | reagent | uncertain | 同上机制（标签遮盖），同一身份门拦截。**v0.13 规则回放可救 (+1)** |

### C 类：错类 + GT-fact 冲突各 1

| # | Sample ID | GT | 模型输出 | 根因 |
|---|-----------|-----|----------|------|
| 7 | `blind_012` | reagent | food_or_drink+flammable | 水（娃哈哈矿泉水）被标食品/易燃；**错类**而非漏报——说明 reagent→food 交叉混淆严重 |
| 8 | `blind_004` | flammable | no finding | 无 heat_source 事实、白纸无 material/hazard → **感知遗漏 + prompt 细则缺失（热源 active 正负线索、可燃物材质回退）** |

### D 类 no-input 子桶（3/8，跨 A/C 类）

`blind_004`(flammable)、`blind_005`(reagent)、`blind_015`(reagent)：初始 pipeline 无任何 heat/reagent/obstruction 线索输入 focused_review。**focused 在 triggers=all 时仍可执行但依赖上游 VLM 产出**，不能靠加触发入口解决。

---

## 三、normal30 & real EHS FP 根因概览

### Normal30_secondopinion
- **31 条**全标记 `normal`（用户确认 commons_001~077 全部正常）
- blind_v1 测试集含 0 normal → **无法评估 normal FP 率**
- 当前系统对 real_normal dev 集的 FP 历史 ≈ 13.33%（探针级，非冻结）

### real_ehs_clear_verified_labels.csv（19 条已验证正例）
- 分布：food_or_drink(9)、reagent_management(4)、flammable_near_heat(3)、spill_or_obstruction(1)、ppe_missing(2)
- 来源 NEFU/SHU/UPC/BUCEA 高校实验室
- **FP 根因可核数字**：blind_v1 FP=5 全部在 reagent 和 flammable 类型上（precision 分别 1.0 和 0.80），其中 flammable FP=1 为 `blind_003/004/005` 中的 spillover

### Dev clean residual
- 140 final dev facts 回放：去掉 unconfirmed 身份门后多 1 个 normal FP (`risk_068`)
- 边界：宽松身份门必然引入 FP，需搭配容器证据 gate 使用

---

## 四、下一轮数据采集与标注计划

### 4.1 授权公开图源采集
| 来源 | 状态 | 计划 |
|---|---|---|
| NEFU elab.nefu.edu.cn PDF | ✅ 已有 | 继续抓取，侧重 reagent 存储与加热设备场景 |
| SHU sbc.shu.edu.cn PDF | ✅ 已有 4 条 | 增加覆盖 |
| UPC cmee.upc.edu.cn PDF | ✅ 已有 1 条 | 增加覆盖 |
| BUCEA gzc.bucea.edu.cn PDF | ✅ 已有 1 条 | 增加覆盖 |
| 其他公开来源 | ❌ 待授权 | 征集更多高校 EHS 检查公开 PDF |

### 4.2 目标风险类别比例规划

| 类别 | target % | 理由 |
|---|----------|------|
| 真风险 positive | 60% | 覆盖 reagent(30%)、flammable(20%)、food(8%)、ppe(2%) |
| 难负例 hard_neg | 15% | 含液体的实验台、关闭的烘箱、空实验柜、带盖饮料等易混淆正常场景 |
| 遮挡/部分可见 | 10% | 标签部分脱落、半截瓶子、视角受限 |
| 空场景 empty | 15% | 无人无化学品、干净通风橱、空置实验桌 |

### 4.3 主动学习选样策略
1. 用当前模型对 unlabeled pool 打分，取 confidence ∈ [0.5, 0.8] 区间样本 → **最不确定区域**
2. 优先选与已有 FN 同类的（reagent_container 不可见/火焰/食物杯形态）
3. 每轮迭代新增 pool 按 5:1 混合新采集 vs 主动学习

### 4.4 双标仲裁协议
- **每份盲测样本由 ≥2 人独立标注**（可用 Kimi Code vision + 人工复核）
- 分歧 > "yes/partial/no" 三级分档 → 第三方裁决（lead）
- 仲裁结果生成 gold_set_v2 后**一次性冻结**，不可再改

### 4.5 数据泄漏隔离
- train/dev/test 严格按文件哈希 sha256 划分，禁止 cross-page
- blind_v2 必须来自全新 URL 或至少不同页码（p+0）
- 近重复检测：embedding 阈值 + bbox IoU > 0.85 视为重复

### 4.6 合成数据 vs 真实数据配比
- **≥70% 真实采集**（保证域一致性）
- ≤30% 合成增强：仅对 reagent container + flammable storage 两类做几何变换（缩放 ±20%、旋转 ±15°、亮度 ±30%、对比度 ±20%）
- 合成数据不得进入 test/blind set

---

## 五、评测协议（blind_v2）

### 5.1 冻结与一次评价
- 双标完成 → 生成 gold_set_v2 → **冻结**。此后只跑一次 evaluate.py，不再修改/重跑。
- 临时自动标签（如 Kimi vision third pass）明确标注 provisional，不可作为金标。

### 5.2 样本量与 CI 口径
- **最小 n = 59**（使 0 FN 的单侧 95% 上界 ≤ 5%）
- 实际目标 n = **80–120**（覆盖 6 类 × ~15–20 张/类）
- 主指标：per-class recall（≥ 0.70 for reagent, ≥ 0.75 for flammable）、macro-F1
- 报告 95% Bootstrap CI（n_boot=500）

### 5.3 停止条件
- PASS：所有 per-class recall ≥ threshold 且 macro-F1 CI 下界 ≥ 0.65
- FAIL：任一核心类 recall < threshold → 回到 §4 数据补充
- 最多迭代 3 轮（v2 → v3 → v4）

---

## 六、优先级表（Impact × Effort × Evidence）

| 优先级 | 行动 | Impact | Effort | 证据强度 | 预计效果 |
|---|---|---|---|---|---|
| **P0** | VLM 提示词增强：reagent 容器清单 + 可燃物材质回退 + 热源 active 正负线索 | ★★★★★ | ★★☆ | ★★★★☆（§二 A/D 类直接对应） | 有望 FN 减少 3–4 |
| **P0** | 放宽 unconfirmed identity 门 + 移植容器证据 gate（v0.13 cherry-pick） | ★★★☆☆ | ★★☆ | ★★★★★（blind_002/013 回放已验证 +1 FN） | FN 减少 2（确定性） |
| **P1** | blind_v2 数据扩充：重点 reagent+flammable 正例 + 难负例 | ★★★★☆ | ★★★☆☆ | ★★★★☆（CI 宽度证明 19 张不足） | CI 收窄，recall 提升 |
| **P1** | GT 冲突样本复查（blind_007/008）：重新目视判断 GT | ★★★☆☆ | ★☆☆ | ★★★★☆（VLM 事实 vs GT 不一致需澄清） | 可能修正 GT 标签或确认为 FN |
| **P2** | 错类分析（blind_012 reagent→food）：细化 water/饮料排除规则 | ★★☆☆☆ | ★★☆☆☆ | ★★★☆☆ | 减少 reagent↔food 混淆 |
| **P2** | risk_forecast 完整集成（排序功能） | ★☆☆☆☆ | ★★☆☆☆ | ★☆☆☆☆ | 不影响 recall/FN |

---

## 七、明确不做什么

| 禁令 | 原因 |
|---|---|
| ✗ 不调参/重写 prompt/改规则后重跑 blind_v1 | 已冻结、已消费；任何改动都破坏冻结语义 |
| ✗ 不用 blind_v2 临时自动标签当金标 | 无授权（pending_permission）、非 double-blind |
| ✗ 不编造新样本数量或 recall 估计数值 | 无新数据前只能报告已知数字与预期方向 |
| ✗ 不在 src/ 下做任何业务代码改动 | 本任务仅限报告层 |
| ✗ 不提交 git | 纯文档产出 |

---

*报告撰写时间：2026-12-19。数据来源：blind_v1_metrics.json、real_ehs_blind_v1_labels.csv、normal30_secondopinion_labels.csv、real_ehs_clear_verified_labels.csv、release_readiness_round645、post_release_notes.md、no_input_bucket_review.md、v013_strengths_to_adopt.md、focused_review_audit.md。*
