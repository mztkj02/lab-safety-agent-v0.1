# 无人值守自动安全员：上线 / 值班 / 回滚运行手册（r745 · 计划草案）

> **状态：计划 / 提案，未上线、未部署、非验收、未获上线批准。**
> 本手册不是“可生产自动确认”的声明，也不授予任何阶段放行权限。文中所有阈值、SLA、保留期、feature flag 名与审批角色均为**待审批建议初值**；没有任何用户承诺、预算、授权或上线签字被本手册新增或推断。现有 `confirmed_findings=0`、`auto_confirm_allowed` 恒 False 是设计不变式，不是安全准确率。

| 项 | 值 |
|---|---|
| 文档 | `reports/fusion/unattended_rollout_runbook_r745.md`（+ 同名 `.json` 摘要） |
| 生成 | 2026-12-19（Asia/Shanghai），task-92，作者 `rollout-runbook-r745` |
| 操作边界 | 只读整理 + 新增本报告；零 API、零模型推理；**未改源码 / 测试 / 默认 / blind_v1 / blind_v2 / 数据**；未 `git commit` / `push` |
| 证据主源 | `risk_type_capability_matrix_r744.md`、`a3_reconciled_eval_gt245_r743.md`、`a4_normal_candidate_policy_r743.md`、`autonomous_risk_shadow.md`、`dual_path_async_prototype.md`、`rollback_regression_audit_r744.md`、`round731_status_brief.md`（旧稿，仅作对照）、`acceptance_gap_register.md`（滚动更新，最新至 19:45 条目）、`v2_tiled_fusion_probe_r744.md` / `fusion_robustness_r744.md`、`heat_specialist_pilot_r744.md/.json`（task-83 r745 恢复/完成报告，19:56）、`risk_definition_proposal_r744.md/.json`（19:57 风险定义/灰区提案） |
| 代码状态快照 | 回滚审计锚点 `7aaa46c`，审计后 `40d238f` / `e59e306` 仅动 `reports/` 与 `scripts/`、零 `src/`/`tests/` 改动；本报告落盘时 `git log` 顶部见到 `621fc05` / `59f3e77` / `e59e306`，工作区仍在并行演进、未提交产物近千行。**发布前必须以届时实际 SHA 重新钉住**（快照不是发布标签） |
| 一句话 | **当前唯一可推荐的是默认关闭的 Phase0 shadow；Phase1 canary 需要先补齐独立证据与值班/回滚演练；Phase2 limited autonomous 当前 0/7 类合格；Phase3 无资格。** |

---

## 0. 一页结论（先看）

1. **整体 NO-GO**：7 类风险没有任何一类具备“端到端漏报 <10%”的达标证据；没有独立冻结的盲金标；没有任何一类可自动确认。现有最强数字是**容器计数 post-hoc dev**（GT245），**不是试剂管理风险准确率**；热源零样本高置信路线 ≤2/10；A4 正常图 22/30 帧仍出候选；guard/shadow 48 帧仅证明路由、`confirmed=0`、`auto_confirm_allowed` 从未 True。
2. **当前只到 shadow / 原型**：`autonomous_risk_shadow`、A4/guard/gateway、A2 rule evaluator、A1-D、双路异步原型、证据账本均为默认 off / 未接主线；r724 全链影子 9.24–9.35 FPS、掉帧约 7%（251/270）也只证明调度/时延 smoke（慢路模拟、sensor unavailable），不是精度或生产 SLA 证据。
3. **放行总则**：默认关闭、默认拒绝、逐阶段书面放行、自动到期；**永不跳过 Phase0**；任何阶段不得自动升级；任一“立即回滚”触发条件成立时，值班 **先降级/回滚、后补审批**。
4. **现在建议的阶段**：**Phase0 shadow-only（默认 off，开启后仅记录，零告警零 finding）**。Phase1 canary 仅建议在“单路 + 低风险风险类型 + 每一候选人审 + 值班在岗 + 回滚开关已演练”全部满足且书面批准后考虑；**当前无任何 risk type 达到该入口**。Phase2 仅限通过独立 test / 盲测 / 每类 Gate 的类型，其余永不离开 human_review；当前合格类型 **0/7**。
5. **回滚现状**：git 层已验证旧提交 `b5dcab7` / `e0f8757` / `43d7a48` 有效；临时 worktree 实际回退到 `b5dcab7` 后 26 条 smoke 通过、文件级 restore 往返成功、四份快照 16/16 清单 SHA-256 OK；HEAD 干净检出 1973 passed/3 skipped/2 xfailed，主树 1974 passed/2 skipped/2 xfailed。**但配置 / 服务 / 权重 / 数据层回滚未演练，线上服务不存在“可回滚对象”；完整生产回滚演练仍是 Gate 工作，不是既成事实。**

---

## 1. 当前成熟度与证据基线

### 1.1 标注 / GT 口径（先钉口径，防止混用旧数）

- A3 人工标注 **45/45 行**（用户人工录入）：`container_count_gt` 数值 **37 行、GT=245**（26 正图 / 11 零 GT 图）；`heat_source_count_gt` 数值 **43 行、GT=10**（8 正例图 / 35 零热源图）；`active_heat_visible=true` 仅 **#08、#43**（合计 4 个热源）；`risk_types_gt` **空 45/45**（没有 per-risk 风险类型金标）；`label_region_visible_for_containers` 为容器标签区域可见性（some 20 / none 15 / all 8 / 空 2），**不是风险标签**。
- **GT 沿革**：历史 GT241 / GT240 已作废，不得与新数混用；GT240→GT245 唯一改动为 **#25 由 2 调到 7（+5）**；**#36 用户确认「漏 6 个」→ confirmed 1 + missing 6 = GT 7**。现行唯一口径为 **GT245**。
- A3 是**单标（部分）、非盲 dev、场景计数粗评、含 7 行 `approx` 近似**；TP=`min(pred,gt)`、FP=`max(0,pred-gt)`、FN=`max(gt-pred)`；**不是 bbox IoU / mAP，不是独立 test，不是验收金标**。
- `blind_v2` 内部快照 **147 行**：human no 26 / partial 8 / yes 9；merged yes 96 / partial 25 / no 26；**104 provisional-only**；source 授权 **147 pending**；`is_gold=false`、`blind_metric_eligible=false`；未冻结、未运行 blind。`blind_v1` 已冻结 FAIL（19 图 TP11/FP5/FN8，漏报 **42.11%**、条件召回 57.89%、弃权 26.32%），**绝不重跑/调参**。

### 1.2 容器 proposal：GT245 post-hoc dev 基线（非验收）

| 方法 | TP/FP/FN | P | R | F1 | 零GT 图/框 | 备注 |
|---|---:|---:|---:|---:|---|---|
| COCO-s@640（单模型单尺度，流式候选） | 118/1/127 | 99.16% | 48.16% | .6484 | 0/0 | A3 容器过滤；**代理模型，非 EHS 域模型** |
| V2 bbox proposals（NMS 后） | 158/12/87 | **92.94%** | **64.49%** | .7614 | 0/0 | 框池，离线/异步候选；旧基线可引用 |
| tiled union full+2×2 | 163/30/82 | 84.46% | 66.53% | .7443 | 0/0 | 切块 union |
| tiled union full+3×3 | 188/38/57 | 83.19% | 76.73% | .7983 | 1/1 | 切块 union；延迟高 |
| **融合 zeroGT0 最佳** `supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=tile_only` | **194/27/51** | **87.78%** | **79.18%** | **.8326** | **0/0** | 37 图 / 221 框；anyhit 23/26；Go3 PASS 仅容器子门槛；**下一轮候选池** |
| 融合最高 F1 `prio::full>tiles3x3>V2::iou=0.4::cut=none::scope=all` | 206/42/39 | 83.06% | 84.08% | .8357 | 1/1 | 最高 F1 但零 GT 1 图 1 框 |

- 上述来自 **769 配置 / 121 个等价 pred 向量**在**同一批 GT245 dev 图**上事后搜索（`v2_tiled_fusion_probe_r744`），**非预注册、易过拟合**；`R≥70% 且 P≥90% 且零GT=0` 的等价类 **0 个**；不能宣称“融合稳定优于 V2/full+3×3”。
- 稳健性（`fusion_robustness_r744`）：主方案 37 图 221 框；bootstrap by image（B=2000）F1 95% CI **[0.7506, 0.8896]**、P CI [78.67%, 95.03%]、R CI [67.02%, 90.68%]；相对 V2-only ΔF1 +0.0648，CI 跨 0（P>0=0.8585），仅 ΔR 名义 CI 为正；bootstrap 中同一“zeroGT0 下 F1 最高”规则仅 738/2000=36.9% 选中主方案，探索性 winner's-curse 平均乐观偏差 +0.0165 F1。**这些 CI 未计选择偏差/标注噪声。**
- 口径红线：容器计数/定位 **≠ 试剂管理风险**；`reagent_management` 仍需规则、证据与 per-risk 标签。

### 1.3 热源：当前最大短板（L0，仅人审分诊）

- 高置信零样本：`lab_items` **0/10**、`chemeq25` **0/10**、`YW-l` **1/10**、YW-l 2×2 切块 **2/10**（零热源 FP 0），3×3 **0/10 + 1 FP**；**高置信/零样本路线 ≤2/10**。
- 低阈值换召回的代价：YW-l @0.05 **TP5/10（R50%）但零热源 FP 4 图/5 框**；@0.10 TP3/10、FP1 图；@0.02 TP7/10 但 FP9 图/12 框。→ **不可直接改默认**，不继续 prompt/低阈值刷 dev。
- VLM 裁切复核：11 个候选 **true0 / false6 / unclear5 → 人审路由 4/10、auto-true0、零热源 FP0**；VLM 只能路由，不能 auto-true。
- 仅 **8 张正例图 / GT10 计数、active 仅 #08/#43**，**没有人工热源/active bbox**；`heat_review_sheet_r743` 的 11 个 YW-l 候选仅参考、非 GT。**热源专项人工框 + 微调为 P0 第一优先。**

### 1.4 A4 独立视觉、normal30 与 R1 门（post-hoc，不是 FPR）

- A4 normal30：30/30 执行、**28 有效 parse（2 例 HTTP400 失败 → abstain）**；**22/30 正常图仍出候选**（**28 槽：reagent 22 / ppe 4 / spill 2**）；gateway rule 16 / human 12、**confirmed 0**；tokens 122,432，中位约 39.1s。normal30 是用户确认正常图的 **非盲 dev**，22/30 **不能当 FPR 或误报率**。
- 置信门基本无效：normal30 的 **27/28** 候选槽 `max_confidence≥0.7`；阈值 0.5–0.7 时候选帧仍 **22→22**；0.8/0.9 虽压到 12/11 帧，却把 A4 正例 4→1、shadow 正例 3→1（不可接受）。`guard ok/needs_human=0` 不等于风险成立。
- 当前唯一可进下一轮预注册 shadow 的保守语义门 **R1 `F_reagent_label_nonempty`**（reagent_management 需绑定对象有至少一个被记录的 label 状态）：normal30 候选帧 **22→14**（−8）、候选槽 **28→19**（−9）；A4 正例 **4/4 帧、7/7 槽、ref-hit 3/4 不变**；GLM shadow 正例 **3/4 帧、3/3 槽、ref-hit 1/4 不变**。加 `C_cap1`（每帧至多 1 候选）为 14 帧/14 槽。
  - **这是 post-hoc 小 dev 假设，不是 FPR 改善，不是预注册测试，未改默认**；必须走独立预注册（task-91 正在做协议/评分脚本），不能直接上线。被否决门：`A_max_conf>=0.8/0.9`、`E_frame_any_conf>=0.8/0.9`、`F_reagent_illegible`、`F_reagent_not_liq`、`F_drop_spill`、`F_only_reagent`、`G_reagent_basis_missing`、`G_any_basis_missing` 等（杀正例或杀 shadow 唯一可读候选）。
- 其他风险类型：PPE 只有流式事件 smoke（ppe 视频 1 event，事件≠精度）与 A4 候选；spill/food 视频 0 events；packaging_damage、container_bulging normal30 0 候选、无正例实测，仅规则卡/A4 schema。**不能写“已覆盖/已通过”。**

### 1.5 自主影子 pipeline（路由，不是确认）

- `run_autonomous_risk_shadow` **shadow-only**：**43 passed**（21 个 test 函数参数化）；零 API、零 finding、零账本写入、默认未接主线；`auto_confirm_allowed` 从未 True、`confirmed_total=0`、`errors=0`。
- 回放数据：4 个已有 raw 归档，记录 **50 条 / 处理 48 帧**（2 条 HTTP400 跳过）；帧级路由 **auto_candidate 13 / human_review_required 27 / no_candidate_with_abstention 3 / no_candidate 5**（合计 48）；候选 52 = auto_candidate **21** / human_review **31**；`auto_candidate` **不是确认/正确性/准确率**。
- 子集：normal30 为 11 帧 auto + 11 帧 human + 1 帧 abst（+5 帧 none 凑 28）；clean v2 为 0 auto / 2 human / 2 abst；**两帧 auto 与 abstention class 并存**（`commons_005` ppe、`commons_035` container_bulging）策略待定；不得把 auto_candidate 当自动 finding。
- guard/gateway 护栏：`confirmed_findings=0` 是设计不变式；低置信/`unable`/分歧只升人审，不删候选；**不构成“没有误报”的证据**。

### 1.6 快慢双路原型与 r724 整链影子（两套口径，不能直接比）

| 口径 | 数据/范围 | 实测 | 边界 |
|---|---|---|---|
| **双路异步原型**（`dual_path_async_prototype`，r743） | 3 段项目真实视频 × 120 帧 / 12s / 10fps / 1024×768；CPU-only 24 核、单次 run；快路**仅读帧 + COCO-s@640 检测**，无 tracker/rules/gateway/VLM/整链 | 快路 fast-only **10.04–10.05 FPS、120/120、drop 0**；dual fast **10.04–10.05 FPS**（burst 10.03、timeout 10.04）、drop 0；慢路 **21/21 完成、覆盖 100%**（源时间与 union 均 100%）、detect p50 **318.79 / 335.42 / 328.52 ms**；普通 dual 场景快路逐帧 detect p50 约 **57–59 ms**（基线约 42–49 ms，**+8–16 ms**，+17–38%，仍 <100ms 帧间隔；burst 60.83 ms、timeout 53.67 ms）；119 条证据 | 原型/影子；快路不等待慢路；**不是默认 runtime、不测精度、不是验收** |
| 双路压力 | spill 视频 burst：interval 0.2s；timeout 注入 | burst 提交 60 / 完成 35 / **被覆盖丢 25** / 源覆盖 58.3% / 回退 0 / 快路仍 120、drop0；timeout 注入提交 21 / 完成 0 / **超时 21 → 回退 21（同帧快路）** / 覆盖 0% / 快路仍 120、drop0 | latest-wins 丢旧帧；timeout 回退 `fast_only_same_frame`；用于降级语义验证 |
| **r724 整链流式影子**（`streaming_coco_s_shadow_r724`） | 3 段真实项目视频各 90 帧、共 270；真实 YOLO + ByteTrack + rules + fusion(available) + slow **模拟 sleep**；sensor provider unavailable | COCO-s@640 处理 **251/270、drop 19 ≈7.0%**（分视频 6.7% / 6.7% / 7.8%），**9.24–9.35 FPS**；p50 68.1–77.1 ms、p95 96.0–131.4 ms；validation/passed 全 True；事件 ppe 1、spill 0、food 0 | 整链操作/延迟 smoke；短 run 3×90 帧；不测精度；事件数不是正确率；与双路原型测量口径不同，**不能声称复现/优于** |

### 1.7 工程回归、证据链与回滚审计（r744，锚点 `7aaa46c` / `e59e306`）

- 主工作树全量 pytest：**exit 0，1974 passed / 2 skipped / 2 xfailed**（95.33s；wall 99.2s；0 failed/0 error）。
- HEAD clean worktree：**exit 0，1973 passed / 3 skipped / 2 xfailed**；恰差 1 条 `test_default_weights_prefer_person_capable_yolo`，因 clean worktree 缺 `.gitignore` 掉的 `models/yolo11n.pt`（5,613,764 B，SHA-256 `0ebbc80d…64ee1`），属环境资产生差异、非代码回归。
- 旧提交 `b5dcab7` / `e0f8757` / `43d7a48` 均为有效 commit；临时 worktree 整树回退 `b5dcab7` 成功、该点 **26 条 smoke passed**（**不是旧版全量回归**）；文件级 restore 往返成功；后续提交 `40d238f` / `e59e306` 只动 `reports/` 与 `scripts/`、零 `src/`/`tests/` 改动（未在它们上重跑 clean 全量，代码面与 `7aaa46c` 逐字节相同）。
- 证据快照 v2.0–v2.3 四目录保留、git-tracked、干净；**16/16 清单文件 SHA-256 校验 OK**。
- **未完成/风险**：352 个 tracked modified 全在 `reports/`（349 仅行尾；3 个有真实内容变化，其中 1 个疑似证据回退待 Lead 复核）；大量未提交/未跟踪产物与 1 处待裁决冲突；**配置/策略/权重/数据/服务层回滚未演练**；HEAD 可复现只证明工程可运行，不证明安全指标。

### 1.8 7 类风险成熟度速览（r744 矩阵；能力 L0=原型/未测、L1=影子候选、L2=自动确认——当前无 L2）

| risk_type | 当前能力 | 可自动确认 | 关键证据/缺口（不得混写为验收） |
|---|---|---|---|
| `ppe_missing` | L0 | 否 | A4 normal30 ppe 4 帧/4 槽（正常图上）；clean v2 正常 2/4 候选含 ppe；流式 ppe 1 event 仅 smoke；无 per-risk 正负例人工标签/无 recall/precision |
| `reagent_management` | L1（弱，影子候选） | 否 | GT245 容器融合 R79.18/P87.78/F1 .8326 但仅计数 post-hoc dev；normal30 reagent 22/30 候选；A4 语义 FP 未解；容器≠试剂管理风险 |
| `flammable_near_heat` | L0 | 否 | 高置信 0–1/10、切块 2/10；@0.05 TP5/10 但零热源 FP 4 图/5 框；VLM auto-true0；无人工热源/active bbox |
| `food_or_drink` | L0 | 否 | 90 类无 food；流式 0 event smoke；仅 A4 候选；无 per-risk 标签 |
| `spill_or_obstruction` | L0 | 否 | 流式 0 event smoke；A2 facts-only changed=False；A4 normal30 spill 2/30 候选；legacy 35 spill 框缺图不可用 |
| `packaging_damage` | L0（接口/规则卡，未实测） | 否 | normal30 0/30 候选；无正例实测；仅 41 合成规则测试 |
| `container_bulging` | L0（仅定位 enabler，无鼓胀判别） | 否 | 容器对象 GT/框仅定位计数，不是鼓胀 GT；normal30 0/30 候选；无鼓胀实测；仅规则卡/A4 schema |

**结论：7 类中 0 类有端到端漏报 <10% 的达标证据；0 类可自动确认；不得写“已覆盖/已通过”。**

### 1.9 晚于 r744 矩阵快照的滚动增量（截至 `acceptance_gap_register` 19:45 条目，并补充 19:45–19:57 并行完成报告；未纳入本表之处以原报告为准）

- **19:35 对象 IoU 评估**（GT36 确认框，特选非独立、非验收）：V2 循环上限 AP50 .9685 / P90 / R100；非 V2 最佳 `ms 640+960` F1 .712 / P91.3 / R58.3 / AP .575；`tiled full+2×2` TP24 / R66.7 / P60 / AP .493；COCO-s@640 P90.9 / R55.6 / AP .544；**11/36 框被 12 法全部漏掉**；missing15 无坐标、Rec@51 最高 47.1%。仍是 tiny/非独立/非验收。
- **19:45 容器微调第二轮仍为负结果**：切块高召回教师伪框 + 人工框、val 20 框；最佳 mAP50 **.5719** / P.2917 / R.70 / F1 .4118 / FP34，对比 COCO-s 基线 mAP50 .8942 / P.923 / R.60 / FP1；**不采用、不改默认**（且 `auto` 忽略 lr0 导致 A/B 实为同配置 AdamW.002，非严格 lr 对比）。
- **19:54–19:56 热源专项训练恢复/完成（task-83 r745 恢复/完成报告 `heat_specialist_pilot_r744.md/.json`；原 owner `heat-specialist`、恢复/完成 `heat-recover-r745`，rev4 completed）**：**INCOMPLETE_ABORTED_NO_VALID_HEAT_DETECTOR——0/14 epochs 真实训练完成，无最终权重、无 A/B 的 A3 指标**。数据准备已完成（v13 `heat_core` train 140 图/191 框；ChemEq25 零下载回加 +133 图/+133 框；A 540 train / B 673 train / val 150），泄漏检查干净（basename 0 / SHA256 0 / 确认近重 0）。A/B 实际 `epochs=14`（不是脚本默认 24）、yolo11n，19:28:43 启动；A 中断于 epoch1 val 1/10、B 中断于 epoch1 train 62/85，两者无 `weights/*.pt` / `results.csv` / `train_*.json`。用 A 的 1-epoch bench 权重快速复评 A3 43 图：**43/43 图输出饱和框（max_conf=1.0），35/35 零热源图在 7 个阈值上全部误报**；最佳 F1 仅 **0.001549（yolo11s @0.10）/ 0.007485（yolo11n @0.50）**；TP≥5/10 且零热源 FP 图≤1 的 **0/7 阈值达标**。**TP=10/10、anyhit 8/8、Recall 1.0 是框数饱和假象，不是有效检测器**；不采用、不改默认/blind。→ 热源仍为 L0，**无改善证据**；下一步需在批准更长运行后显式 optimizer/预算/断点续训并重评（不是路线定论）。
- **19:40 PPE pilot HOLD**：HB1204（CC BY 4.0）3086 图 / 24885 框 / 11 类 / 0 坏标签；增强兄弟跨 split 泄漏已按源 stem 分组；训练被 DSH 崩溃中断，部分 sub16 模型 mAP50 .0201 / P.034 极低；**工地域数据，非 EHS、非验收、不改默认**。
- **19:57 风险定义/灰区提案（`risk_definition_proposal_r744.md/.json`，task-90，`riskdef2-r745`）**：为 7 类各给一句草案定义、可见正例触发、排除/近似正常、灰区→人审、归属、≤2 个用户拍板点与证据现状；文末 7 条 `1A..7A` **待用户一句话拍板，尚未见用户确认**。其口径与上文一致（A3 `risk_types_gt` 空 45/45；容器 GT245/对象框仅 enabler 非风险 GT；normal30 22/28 有效帧出候选/28 槽；R1 post-hoc 22→14 帧/28→19 槽不是 FPR；0097 内部快照仅 partial/spill 非金标；`commons_035` 的 auto_candidate 是 ppe/reagent auto 且带 container_bulging abstention、0 鼓胀候选，非鼓胀正例；packaging/bulging/food/spill 无 per-risk 正例未测）。**未冻结风险定义前，任何 canary 类型选择/自动确认都不得视为已定义或已批准。**
- 这些增量不改变任何放行结论：**Phase2 仍 0/7，Phase1 仍无 risk type 达标**。

---

## 2. 分阶段 rollout（Phase0 → Phase1 → Phase2 → Phase3）

### 2.0 阶段总览

| 阶段 | 建议模式名 | 范围 | 告警 | finding | 人审 | 当前是否可进入 |
|---|---|---|---|---|---|---|
| **Phase0** | `shadow_only` | 默认关闭；授权后可在 1–N 路影子流开启 | **零外部告警** | **零 finding / 零账本确认** | 仅离线审影子记录（值班在岗可选） | **建议仅可做此阶段**（工程/值班/回滚前置完成后） |
| **Phase1** | `canary_review` | **1 路**、1 个低风险 risk type、指定站点/区域/时段（建议仅有人值守时段） | 仅内部人审队列/值班通知；**无外部自动告警** | 仅人审确认后人工发 finding；`auto_confirm_allowed=false` | **100% 候选人审** | **否**：无 risk type 通过入口 + 演练未完成 |
| **Phase2** | `limited_autonomous` | 1–2 路/站点；**仅 allowlist 中通过独立 test+盲测+每类 Gate 的 risk types**；其余 `human_review` | 仅自动 findings 按严重度通知；外部告警须专项批准 | 通过类型可按门控自动 finding；其余人审 | 自动 findings **100% 事后审计**；其余 100% 人审 | **否：合格 0/7** |
| **Phase3** | `wide` | 多路/多站点；各类型分别按 Gate 放行 | 按审批的告警矩阵 | 仅已放行类型自动；未通过类型永远人审 | 抽样审计 + 争议复核 | **否** |

> 阶段不是时间表而是**证据门**；Phase0 可随时回退到 `disabled`；任何违规/越权/可靠性事件可跨级回退到 Phase0 或 `disabled`。**没有“默认自动升级”。**

### 2.1 Phase0 — Shadow only（默认 off）

**入口（工程/治理，逐项打勾）：**
- P0-ENTRY-1：发布/部署工单写明模式 `disabled`（默认）与 `shadow_only` 的配置路径、负责人、到期时间；所有新模块 flag 默认 **false**；未接主线的模块不得偷偷接线。
- P0-ENTRY-2：证据 schema/账本/保留/脱敏方案评审通过；证据写入失败时 fail-closed（不得静默继续当正常）；只读/访问控制就位。
- P0-ENTRY-3：固定代码 commit + 权重 SHA-256 + 配置 hash + 标注快照版本；回滚点标签已建；回滚开关所在位置与值班人已演练过（至少 staging / 本地 dry-run）。
- P0-ENTRY-4：值班角色与升级联系人、日志/监控看板、告警通道（内部）、数据保留/删除任务已配置；隐私/授权 caveat 已提交合规评审（不阻塞只读影子记录）。
- P0-ENTRY-5：评估协议**预注册**（候选帧/槽/事件分母、阈值、停止规则、不得事后改指标），与将来放行条件分开记录。

**运行语义：** 记录每帧快路/慢路预测、路由、guard/gateway 决策、abstain、fallback、丢帧、证据帧与哈希到**影子账本**；`confirmed_findings=0` 恒成立；**零告警、零外部通知、零 finding、零自动动作**。若影子原型无法承诺“零外部副作用”，则保持 `disabled`。

**出口（→ Phase1 申请包；全部满足才可提交审批）：**
- P0-EXIT-1：连续影子观察窗（建议 ≥7 天，或审批时按流量定，覆盖 ≥3 路真实流/≥3 个时段），完整性：帧账目核对 ≥99.9%，账本/哈希抽检 100% 可复算；无未关闭 P0 缺陷。
- P0-EXIT-2：预注册的 per-risk dev/独立集证据（非 blind_v1、未冻结 blind_v2 不得用于选模/评测）：候选召回/命中、候选帧率（正常样本）、abstain、时延/丢帧/fallback、人审工作量均达标——**建议初值**：目标 risk type 候选命中 ≥90% 的已标正例且正常样本候选帧率 ≤20%；若为 `reagent_management`，R1 门必须先在独立预注册测试中重复成立（当前仅 22→14 帧 post-hoc，不合格）。
- P0-EXIT-3：人审队列模拟工作量在可承载范围（例如每班 ≤ 20 个候选帧或审批时定）；值班/回滚演练完成并留档；回滚负责人可 5 分钟内执行软停（目标初值）。
- P0-EXIT-4：业务安全负责人 + ML/平台负责人 + 值班负责人 +（涉个人信息时）合规/DPO 书面签署；写明**仅 1 路、仅 allowlist risk type、仅人审、有效期**（建议 14 天自动到期；续期须复核）。

**停止/回滚：** 任何越权告警/finding、证据丢失/不可复算、敏感数据外泄、自动确认位意外为 True、未演练项暴露 → 立即 `disabled` 或回退至上一已批准影子配置；24h 内出事件记录。

**审批/负责人：** 上线/模式切换由业务安全负责人批准；平台值班负责人执行；ML 负责人确认权重/阈值；数据/隐私归合规/DPO。**当前没有任何签署。**

### 2.2 Phase1 — Canary（单路、低风险类型、全程人审、值班在岗）

**入口（同时满足）：**
- P1-ENTRY-1：全部 Phase0 出口满足；Phase1 决策记录签署；限定 **1 路摄像头/流**（若有多路，明确 stream ID/站点/区域/生效时段）；只允许 **1 个** risk type（且必须是 allowlist 内、低操作风险、可由人快速核验的类型）。
  - 建议首个候选 `reagent_management`（管理类/低即时伤害、已有容器候选基础与 RR 规则卡）——但**仅当**预注册独立测试通过 R1/语义 FP 门、且 normal30 式高候选率被压到可接受；**当前不满足**。
  - `flammable_near_heat` 虽为 P0 最高优先，但当前零样本 ≤2/10、无热源框、严重度高 → **不得进入 canary 自动提示**；其余 `ppe_missing` / `spill_or_obstruction` / `food_or_drink` / `packaging_damage` / `container_bulging` 均无资格。
- P1-ENTRY-2：**所有**候选先进入人审队列；系统只能显示候选/证据，不得自动 finding、不得外部告警；`auto_confirm_allowed=false` 硬编码/配置双保险，启动自检强制校验。
- P1-ENTRY-3：值班在岗（建议仅白班/有人值守时段；Phase1 不承诺 7×24）；每一候选按 SLA 复核；回滚负责人/升级联系人就位；当日至少一次开关巡检。
- P1-ENTRY-4：影子/缓存/降级有兜底：慢路超时→同帧快路并且标 `fallback`，fallback 帧不得作为 finding 依据；latest-wins 丢帧可见；`confirmed_findings` 仍只由**人工**产生；隐私通知/告知与数据保留合规完成。

**运行语义：** 低风险 allowlist risk type 的候选可进入人审快路；人审决定 `confirmed_finding` / `false_alarm` / `unable` 并写理由；auto finding=0；外部告警=0。**Phase1 的产出是“人审辅助”与可审计数据，不是无人值守。**

**出口（→ Phase2 申请；缺一不可）：**
- P1-EXIT-1：**独立盲测金标**（授权已获、双标/仲裁/QC 完成、冻结 manifest）上，该 risk type：端到端漏报 **<10%** 且 95% CI 上限 <10%；precision **≥90%**（或审批的等价严格门）；高严重度漏报 **0**；证据来自独立 test，而非 GT245 容器计数/A4 dev/A3 非盲 dev。
  - 检测器子目标另需：独立干净 test 的 YOLO mAP@50/准确率 **≥90%**（当前 ChemEq25 25 类独立 test mAP50 0.9859 只是**域内子目标**，真实 EHS 域未达）。
- P1-EXIT-2：prospective canary 至少连续 2 周（或审批窗）内：自动候选经人审的 precision 下界/点估计达到约定（建议 ≥95%，n≥30 或审批最小样本）；无漏掉的人审确认正例；`abstain`、`fallback`、丢帧、超时、人审积压均在阈值内。
- P1-EXIT-3：人审抽审一致性 ≥95%（双人复核或 QC 抽检）；全部人工标注/理由/证据可追溯；无 P0 事件；无数据/隐私事故。
- P1-EXIT-4：Phase2 逐类 Gate 评审通过（业务安全负责人、ML 负责人、平台负责人、DPO/合规、独立评审人）；**扩大的类型、路数、时段逐一写明**；回滚演练（配置/模型/代码/数据）通过且 RTO 达标。
- **当前状态：P1-EXIT 未满足；无法进入 Phase2。**

**停止/回滚触发（任一命中 → 降级/暂停）：**
- **立即回滚到 Phase0/disabled**：确认漏掉一个应报风险（尤其高严重度）；确认错误 finding 且造成外部影响；自动 finding 被证实为假；`auto_confirm_allowed` 意外为 True；证据丢失/篡改/哈希不可验；隐私/数据越权；监控流中断超 60s 且未显式标 `no_data`/abstain（静默失败）。
- **暂停新候选/降级（保留影子）**：候选 FP 率持续超约定（建议：正常抽检帧候选帧率 >20% 连续 24h，或人审推翻率 >20%）；人审积压 oldest >4h 或队列 >20；abstain 率 >15%（24h）；worker timeout/fallback >10%（1h）；快路 p95 延迟 >150ms 或丢帧 >10%（1h）；异常/未授权外发。恢复须根因关闭 + 书面批准。
- **重新放行**：仅由安全负责人/ML 负责人共同批准；任何单点调参不自动恢复；事故后 3 天内出 postmortem（建议）。

**审批/负责人：** 安全负责人（批准范围/停止）；值班负责人（执行开关/回滚）；ML 负责人（模型、阈值、评估）；数据/隐私（授权、留存）。**值班负责人有权无等待先执行低一级回滚。**

### 2.3 Phase2 — Limited autonomous（仅通过 Gate 的 risk types；其余永久 human_review）

**入口：**
- P2-ENTRY-1：仅 **per-risk allowlist** 中类型可自动；未在 allowlist 的 7 类一律 `human_review_required`（或 `abstain`），不得降级为 no_candidate 静默通过。
- P2-ENTRY-2：每类必须同时具备：①独立干净 test 的 mAP@50/准确率 ≥90%（如适用）；②冻结盲金标上的端到端漏报 <10%（上界 <10%）与 precision ≥90%；③正常/负例集误报率 ≤约定上限（如 auto finding FP ≤1%，或审批的严格门）；④abstain 规则明确且不把 unable 当 no risk；⑤完整证据链/哈希/可复现；⑥prospective 人审审计与回滚演练通过。**当前 0 类满足。**
- P2-ENTRY-3：自动确认代码门控必须显式实现（当前 `auto_candidate` 只是路由标签；`auto_confirm_allowed` 从未 True；`confirmed_findings=0` 为设计不变式）。在未获得专项授权前，本 runbook **不建议**打开任何自动确认代码路径；Phase2 的“自动”仅能从“自动候选→人审定 findings”逐步过渡到“allowlist 内自动 finding+事后审计”。
- P2-ENTRY-4：范围限定 1–2 路/站点、1 个 allowlist；值班可 7×24 或审批时段；若为高危 risk type，要求人工事后复核在 SLA 内可阻断/撤回；外部告警通知须单独批准。

**运行语义：** 自动 finding 仅对 allowlist 类型、且在 guard/gateway/置信/规则/状态机全部通过且证据完整时产生；`fallback`/abstain/低质证据/传感器缺失一律自动降级为 `human_review` 或 `abstain`，绝不自动 finding。**其余类型不自动。** 自动 findings **100% 事后人审**（前 N 周或永久高风险类）；人审可撤回并触发回滚。

**出口（→ Phase3）：**
- P2-EXIT-1：至少连续 30 天（或审批窗）自动运行；每类经人审裁决的自动 findings 达到预先注册最小样本（建议 ≥100 个/类或按基线率审批），precision 点估计 ≥95% 且下界不低于批准门；漏报 <10%；无误确认高严重度事件。
- P2-EXIT-2：审计发现的问题闭环率/时限达标；无 P0 事件；abstain/fallback/延迟/丢帧/人审负载连续达标；漂移监控与再校准流程有效；回滚演练（含自动 finding 撤回）通过。
- P2-EXIT-3：扩展审批（多路/多站/时段）与每类独立再评估；新 risk type 必须单独过 Gate，不得搭车。

**停止/回滚：**
- **立即回滚至 Phase1 或 Phase0**：任一自动 finding 确认是假阳性；任一应报事件漏报（含自动覆盖类型外的邻近证据）；人工事后审计推翻率超过约定；`auto_confirm_allowed` 未经授权激活；证据/隐私事故；证据链断裂。**默认降一级，必要时直接 Phase0。**
- **暂停自动 finding（仍可人审/影子）**：滚动 precision <95%（n≥20）或 24h 内 ≥2 个被推翻的自动 finding；abstain >15%（24h）或较 7d 基线翻倍；fallback/timeout >10%（1h）或 >25%（1h 立即停自动）；快路丢帧 >10%（1h）或 p95 延迟 >150ms（15min 持续）；人审 SLA 失守/积压 >20；传感器融合 unavailable（依赖它的规则不得自动）。
- **降低范围**：多路→1 路、扩大 allowlist→收缩、24h→有人值守时段。

**审批/负责人：** 安全负责人（主要风险接受与放行）；ML 负责人（模型/阈值/再评估）；平台值班负责人（开关/值班/回滚执行）；独立评审人（Gate 复核）；DPO/合规（隐私/授权）。**当前无合格类型，Phase2 不启动。**

### 2.4 Phase3 — Wide

- **入口**：所有要纳入的类型各自通过 Phase2 出口与独立 Gate；多路/多站点容量、负载、隔离、回滚、审计、保险/合规、外部告警通知渠道与演练均通过；自动 finding 的 SLA/撤回机制成熟；签署扩大审批。
- **范围**：只覆盖已批准类型；未批准类型仍 human_review；不同站点可分别 allowlist；全量自动不等于全部 7 类自动。
- **出口/持续条件**：持续监控与按季度/半年独立复评；漂移触发重评；失效即回退。
- **停止/回滚阈值**：同 Phase2 且更严（任一自动假确认/漏报立即降回 Phase2/Phase1；跨站点系统性问题直接 Phase0）；重大事故触发暂停全部自动并独立审计。
- **审批/负责人**：安全负责人 + 业务负责人 + 平台负责人 + 合规/DPO + 独立评审；值班执行回滚。**当前无资格讨论 Phase3。**

### 2.5 阈值总表（**建议初值，须审批固定；不是已达成绩，也不是用户承诺**）

| 维度 | 晋级门槛（Phase0→1 / 1→2 / 2→3） | 暂停/降级阈值 | 立即回滚阈值 |
|---|---|---|---|
| 漏报（端到端） | 独立冻结盲测：每类漏报 <10% 且 95% CI 上界 <10%；高严重度 0；**无任一当前达标** | 审计发现未覆盖应报事件或漏报点估计 >10% | 确认漏掉应报事件（尤其高严重度）；自动覆盖类型漏报；静默失败 |
| 精度 / FP | 独立集 precision ≥90%；自动 finding 事后 precision ≥95%（最小样本按审批）；正常样本候选帧率在约定上限 | 滚动 precision <95%（n≥20）；24h ≥2 个被推翻自动 findings；正常抽检候选帧率 >20% 连续 24h | 任一自动 finding 被证实为假；A4 式高置信语义 FP 未解决却放行 |
| Abstain | 预注册定义、分母/上报完整；abstain 率在审批上限内（建议 Phase1 入口 baseline 后固定） | 24h >15% 或较 7d 基线翻倍；abstain 未入人审/未上报 | 用 abstain 掩盖漏报/静默 no_candidate；abstain 队列失管 |
| 时延 / 掉帧 | 预注册并达标；建议快路 p95 ≤150ms、丢帧 ≤10%、慢路 fallback/timeout 有记录 | 1h 丢帧 >10% 或 p95 >150ms 持续 15min；fallback/timeout >10%/h | 丢帧 >25%/h；监测流中断 >60s 无 no_data；回退不可用 |
| 人审 SLA / 负载 | 在岗可承载，积压 ≤20、oldest ≤4h（建议） | 积压 >20 或 oldest >4h；人审推翻率 >20% | 人审失管导致错误 finding 外发/漏审高严重度候选 |
| 数据/证据 | 完整性 ≥99.9%；哈希 100% 通过；无未授权改动 | 完整性 <99%；哈希/存储告警；未提交报告漂移 | 证据丢失/篡改不可复算；越权访问/隐私外泄 |
| 治理 | 书面批准、范围/到期/回滚责任人明确；演练过 | 审批到期未续 → 自动回到上一阶段 | 越权开启自动确认/未获授权变更 |

> 说明：Phase1 的阈值“候选”不等于“finding”，故上表对 Phase1 使用“候选 FP/人审推翻/正常候选帧率”；对 Phase2/3 的自动 finding 使用 precision。所有数值应结合 shadow 基线校准并在预注册协议中固定；不要事后改阈值。

### 2.6 审批、责任与变更控制（RACI 草案）

| 事项 | 批准/最终负责 | 执行/值班 | 必须会签 | 备注 |
|---|---|---|---|---|
| 阶段晋级/范围扩大 | 业务安全负责人（Accountable） | 平台值班负责人 | ML 负责人、独立评审、DPO/合规（涉隐私/授权） | 无签字不晋级；书面决策记录 |
| 回滚/紧急停机 | 值班负责人可**先执行** | On-call 工程师/平台 | 事后 15min 内报安全负责人 + ML 负责人 | 先控制风险，后补审批 |
| 模型/权重/阈值变更 | ML 负责人 | ML/平台 | 安全负责人；独立评估 | 只允许版本化发布；禁止线上热调阈值 |
| 影子→canary 放行 | 安全负责人 | 平台 | ML、值班负责人、DPO | 单路/单类型/自动到期 |
| 数据授权/保留/删除 | 数据所有者 + 合规/DPO | 平台/数据 | 安全负责人 | source 授权 147 pending；未授权不得用 blind_v2 |
| 自动 finding 代码开关 | 安全负责人 + 业务负责人 | 平台/ML | 独立评审、DPO | 当前无任何类型合格且代码未接线 |

**决策记录（Rollout Decision Record）至少含**：stage/mode、risk_type allowlist、stream/site ID、起止时间与自动到期、代码 commit 全 SHA、权重路径+SHA-256、配置快照 hash、标注/测试集版本+是否冻结、审批人/时间、回滚负责人/联系方式、killed-switch 位置、监控看板、预注册指标与停止规则、已知缺口/否决项。模板见附录 A。

---

## 3. 目标架构与证据链（待接线；当前均为原型/默认 off）

### 3.1 目标数据流（实线=已有原型组件；虚线/括注=计划接线，非已上线）

```text
RTSP/视频流 ──► reader（按源 PTS 实时喂帧；有界 fast inbox，满时 drop-oldest / latest-wins）
                 │
                 ├─► 快路（主进程，高优先级/高线程优先级）
                 │     decode → COCO-s@640 检测(当前 proxy yolo11s) → tracker(ByteTrack)
                 │     → 规则/传感器 fusion（可用时）→ guard/gateway/置信门/状态机
                 │     → 帧级路由：auto_candidate(仅影子标签) / human_review / abstain / no_candidate
                 │     → 证据帧+crop+bbox/PTS/耗时 → 追加事件账本（hash）
                 │     ※ 永不等待慢路；快路结果用于实时保底
                 └─► 关键帧触发（每 1.0s / 场景变化 / twin等；按源 PTS）
                       → 容量 1 的 latest-only 槽（新关键帧覆盖未取走的旧帧；旧 job 记 dropped_superseded）
                       → 独立 spawn 慢路 worker（低优先级，best-effort；超时预算）
                            高精度 proposal（tiled full+2x2/3x3、V2 框池、未来多 seed 域微调模型）
                            检测/框 provenance（tile origin、原图坐标、NMS）→ 结果回传
                       → 同帧快路结果与其关联；超时/失败 → fallback=fast_only_same_frame（显式标降级）
                       → 异步二次核验：A4 VLM 语义候选（独立视觉）→ A1-D crop→OCR（gated，当前基本负结果）
                          → A2 active-evidence facts → rule evaluator（默认 off/shadow；不得自证）
                       → guard/gateway/候选并集（default-off）→ 人审/自动候选路由（仅独立 Gate 后）
                       → 事件账本（append-only）+ 证据 manifest（SHA-256）+ 保留/删除策略
```

### 3.2 快路 / 慢路职责与实测边界

- **快路（目标）**：COCO-s@640 + tracker + 规则 + 状态机，保证实时性与“监测存活”；当前 r724 整链（含 ByteTrack/rules/fusion/模拟 slow）实测 9.24–9.35 FPS / 251/270 / drop≈7%；双路原型快路只含检测，10.04–10.05 FPS / 120/120 / drop0。**两套口径不得直接对比。**
- **慢路（目标）**：异步高精度 worker，独立进程、低优先级、绝不阻塞快路；latest-wins（槽容量 1）；超时/失败回退同帧快路；慢路仅做高精度 proposal/核验，不承诺实时。实测覆盖 21/21、100%（正常场景）与 burst/超时降级；证据 119 条。当前仿真/原型不代表真实 VLM/OCR 接入后的 SLA。
- **高精度模型路线候选**：tiled union、V2 框池、多尺度、未来多 seed 域微调；**GT245 融合最佳（V2+tiles3x3）只是 post-hoc 候选池，不得直接固化为生产模型**；慢路结果必须带 provenance 与 `fallback`/timeout 状态。
- **A4 VLM**：只做语义候选/人工分诊路由，`auto_true=0`；外部网关/模型调用有隐私与配额风险；HTTP400/超时只记 abstain/异常，不得当 no_candidate。
- **A2 active-evidence→rule evaluator**：默认 off/shadow；真实 pilot 2/2 facts、`changed=False`；仅合成规则测试 41 + active 17 通过，不是风险成立；facts 不得自证。
- **A1-D crop→OCR**：44 crop 仅 1 可读、0 新事实；仅链路证据；gated/shadow、空 OCR 不当缺失。
- **guard / gateway / union / confidence gate**：保持 fail-closed；低置信/unable/分歧→人审/abstain；`confirmed_findings=0` 在 Phase0/1 是硬不变式；`auto_candidate` 只是影子路由标签；**A4 union 默认 off**；guard 置信门不治正常图高置信语义 FP（normal30 22→22）。

### 3.3 事件状态机（目标，需工程实现并测试；当前仅路由原型）

- 帧级路由：`no_candidate`（记录 guard reason？禁止静默无候选）、`no_candidate_with_abstention`（显式 abstain+原因）、`auto_candidate`（仅影子标签/Phase2 allowlist 方可继续）、`human_review_required`（队列、SLA、可升级）。
- 候选/事件生命周期（建议状态）：`candidate_observed` → `guarded` → `pending_review` → `human_confirmed_finding` / `human_rejected_false_alarm` / `human_unable` / `auto_finding`（仅在 Phase2 授权且门控全过）→ `reopened`（申诉/审计）→ `closed`。任何状态变更 append-only、带 actor/时间/理由/证据版本号；回滚事件写入 `rollback_marker`。
- 撤回/更正：自动 finding 一旦被人审推翻，保留原 finding 与撤回记录（不得物理删除），通知下游并计入指标；若影响外部告警，按事故流程处理。
- 自动 finding 前置条件（Phase2 以后）：allowlist risk type + 全部必需字段有效 + 证据帧/hash 完整 + 非 fallback + 非 abstain + 非 sensor 缺失依赖 + 规则重入通过 + guard 通过 + 置信门通过 + 状态机未冷却/未重复；任一不满足 → human_review 或 abstain。

### 3.4 事件账本、证据帧、哈希与保留（目标 schema）

- **事件账本（append-only）**：`event_id`、`schema_version`、`stream_id/site/zone`、帧号、源 PTS、墙钟、候选/框/类别/置信度/来源（快/慢/模型版本）、慢路 job provenance（trigger、tile、origin、NMS、耗时）、`fallback`/timeout/覆盖丢弃、路由、guard/gateway/置信门结果、`abstain_class`/原因、人审 actor/动作/理由、finding 状态、通知记录、配置/模型/commit 版本、前一条记录 hash、本条 hash。**任何跳号/缺字段都须告警**；审计可重放。
- **证据帧**：关键原帧（必要时前后窗）+ bbox 叠加/裁图（保持原图坐标）+ 元数据 JSON；SHA-256 入清单；不覆盖、不原地编辑；人审标注与候选/模型版本关联。当前原型证据 119 条（双路）只证明字段/链路可行，不是生产存储。
- **哈希/manifest**：每批证据/标注快照生成版本化 manifest + SHA-256；快照 v2.0–v2.3 已有 16/16 哈希校验通过；生产应定期抽检并留存校验报告。
- **保留/删除**：见第 7.3 节建议表；删除须按策略任务执行并留审计；事件/争议/法务保全可暂停删除；**回滚不删除新证据/新标注**。

### 3.5 Feature flags（建议命名，待实现；当前仓库无这些 rollout flags）

| Flag（建议） | 默认 | 作用 | 谁可改 | 失败/关闭语义 |
|---|---|---|---|---|
| `rollout.mode` | `disabled` | 全局：disabled / shadow_only / canary_review / limited_autonomous / wide | 值班负责人（降级）；升级需审批 | 未知值 → 视为 `disabled` fail-closed |
| `shadow.evidence_ledger.enabled` | `false` | 影子记录/账本 | 平台（影子阶段开启） | 写失败 → 不降级为静默；关闭则停止处理并记 no_data |
| `shadow.dual_path_async.enabled` | `false` | 双路调度接线 | 平台+ML | off 时回到单快路；不自动接生产 |
| `shadow.a4_candidate_union.enabled` | `false` | A4 候选并集 | ML | off 即不合并（默认） |
| `shadow.a2_rule_evaluator.enabled` | `false` | A2 facts→rule（shadow） | ML | off 时只走既有链路 |
| `shadow.crop_ocr.enabled` | `false` | A1-D OCR | ML | off 默认；空 OCR 不当缺失 |
| `canary.stream_ids` / `risk_type_allowlist` | 空 | 单路/单类型 allowlist | 安全负责人审批后 | 空 = 不允许任何 canary |
| `canary.external_notify.enabled` | `false` | 外部告警 | 安全负责人专项批准 | false = 仅内部人审队列 |
| `autonomous.auto_confirm.enabled` | **`false` 硬锁** | Phase2 自动 finding | 安全负责人+业务负责人，且代码评审 | 任何异常 → 回落 human_review；未授权 True 即 P0 |
| `autonomy.shadow.auto_confirm_allowed` | **恒 `false`（现状）** | 影子原型不允许确认 | — | 违反即测试/运行事故 |
| `retention.*` | 保守短保留 | 证据/日志/标注 | DPO/数据所有者 | 未配置时按最短保留/不采集敏感原帧 |

- 原则：**默认 off、显式开启、双重校验（配置 + 启动自检 + 运行期 assertion）**；自动到期（建议 canary 授权 14 天、Phase2 30 天复核）；紧急软停 = 关闭 `autonomous.auto_confirm` + `canary.external_notify` + 置 `rollout.mode=shadow_only`；硬停 = `disabled` 并停止消费输入。**当前这些 flag 与自动到期机制尚需工程实现与演练，不能声称已存在/已可用。**

---

## 4. 回滚、证据保全与演练

### 4.1 回滚对象与一键恢复（4 层；本手册建议的统一语义）

| 层 | 对象 | 一键恢复目标 | 负责人（执行/批准） | 当前证据状态 |
|---|---|---|---|---|
| 配置/开关 | `rollout.mode`、allowlist、阈值、通知、feature flags | 回到上一签署版本（或 `disabled`/`shadow_only`）的 active 配置快照；文件原子替换 / reload；自动到期失效 | 平台值班（执行）／安全负责人（知会） | **尚无生产 flag 系统/一键开关；仅原型默认 off；待实现+演练** |
| 模型/权重 | 快路权重、慢路高精度权重、VLM prompt/模型路由、阈值 | 上一 known-good 权重 + 配置 hash；切换前校验 SHA-256 + 金丝雀快速回归；不得静默换模型 | ML 负责人（执行）/ 平台 | 原型权重在 `D:\XHHinfo\tmp\coco_yolo11s.pt`（未 tracked）；旧 commit 可检；**模型层回滚演练未执行** |
| 数据/标注/证据 | 标注快照、blind 冻结版本、证据账本、人审记录、manifest | 读指针回到上一版本快照；**保留并隔离新证据/新标注，不删除**；append rollback marker；哈希核验 | 数据所有者 + 平台 / DPO | 快照 v2.0–v2.3 保留、16/16 SHA-256 OK；**数据层 restore 未演练** |
| 代码 | HEAD/构建产物/依赖 lock/数据库 schema（如有） | 回到上一稳定 tag/commit 构建；不 dirty 主树 `reset --hard`；clean worktree/独立部署；重跑全量回归 | 平台负责人（执行）/ 安全负责人 | **git 层已验证**：旧 commit 有效、worktree 回退 `b5dcab7` + 26 smoke、文件 restore 往返；**全量/服务层未演练** |

### 4.2 一键恢复设计（目标；当前未上线）

- **软停（首选，秒级~分钟级目标 ≤5min）**：切换 `rollout.mode=shadow_only`，同时 `autonomous.auto_confirm.enabled=false`、`canary.external_notify.enabled=false`、清空 allowlist；人审/证据/影子记录可继续，已发 finding 标记“回滚复核中”。影响：停止自动外发与自动 finding，保留审计。
- **硬停（异常严重/数据事故）**：`rollout.mode=disabled`，停止消费/处理输入；记 `no_data` 状态，禁止静默；证据保全后隔离。
- **单一 active 配置指针**：建议 `active` 指向不可变、签名的已批准配置快照；回滚 = 原子切回 `previous`（不经手工逐字段改）；启动时打印/记录 effective mode、allowlist、flag 全量、commit/model hash、到期时间。
- **自动到期**：批准带 `expires_at`；到期自动回落 `shadow_only`，续期须重新签署。
- **提交前核验**：effective mode == shadow_only，all auto flags false，`auto_confirm_allowed` 不存在/为 false，模型 hash 与回滚记录一致，摄像头仍在录但无候选外发，影子账本继续写入；15min 内出回滚记录。
- **说明**：这是**待实现的控制面**，不是现有产品功能；在未实现/未演练前不得进入 Phase1。当前仓库能做的是手动改配置/停进程/回退代码（且本轮只读，不改任何默认）。

### 4.3 代码回滚步骤（基于 r744 已实测的 git 层流程；仅作演练/发布参考）

> **不要**在 dirty 主工作树上 `git reset --hard` / `git clean`；主树有大量未跟踪证据/报告/权重。优先用干净 worktree 或独立发布目录。

1. **冻结当前状态**：记录 `git rev-parse HEAD`、`git status --short` 计数、flag/配置/模型 SHA-256；快照当前账本/证据清单；宣布软停（关闭自动 finding/外发），**保留现场**。
2. **核对目标 commit**：`git cat-file -t <sha>` 必须为 commit；记录完整 SHA（如 `b5dcab76d22e9aa06e54c9a12840e8d43a66a4dc`、`e0f87573131be68868d1b586778129481ebd1eb5`、`43d7a48aaf5f03950e036bedafa136414642661b`）。r744 已验证这三者均有效，历史源码 blob 可检出。
3. **隔离演练/回退环境**：`git -C <repo> worktree add D:\XHHinfo\tmp\<drill>_wt <target>`（r744 曾用 `rollback_audit_r744_wt`；使用后 `git worktree remove`，不要留主树 checkout）；或由发布系统部署目标 commit 的独立构建。
4. **验证目标版本**：目标点的 predesignated gates。**不能只跑 smoke**：r744 在 `b5dcab7` 只跑过 26 条 smoke（26 passed / 1.93s，作为“能起”证据）；真正回滚到某版本后，**按该版本要求重跑全量 pytest 并记录实际计数**（本轮全量只在主树/HEAD clean worktree 跑过）。clean worktree 数据/权重/未跟踪资产不在 git 内，需按发布清单单独挂载并校验 SHA-256。
5. **切流量/切部署**：将服务指向目标构建（保持同一数据/证据存储）；执行 effective 配置/版本回滚校验。
6. **保留现场与证据**：回滚前/后写入 `rollback_marker`（原因、触发指标、操作者、时间、旧/新 commit+model+config hash、受影响的 finding/候选 ID）；**不删除新标注、新证据、新日志**；未提交报告/脚本/权重归档到只读存储；有争议的 3 份 fusion 报告变化先复核不覆盖。
7. **事后**：15min 内通知安全/ML/值班负责人；24h 内根因/影响/恢复验证；3 天内 postmortem（建议）；回滚后的重新晋级须完整重新审批，不得自动恢复。

**r744 已实测细节**：整树回退到 `b5dcab7` → exit 0、`git status --short` 0 行、文件存在、`build_blind_v2_snapshot.py` hash=`486f416055dc…`；26 smoke passed in 1.93s；文件级 restore `b5dcab7:scripts/build_blind_v2_snapshot.py` → hash=`486f416055dc…`，restore-back 成功；`git diff --name-status b5dcab7 7aaa46c -- scripts src tests` A=28 M=1（`build_blind_v2_snapshot.py`），`e0f8757..HEAD` A=17 M=1。**这些只证明 git 历史/源码可恢复，不证明配置/模型/数据/服务回滚或生产 RTO。**

### 4.4 模型/权重回滚

- 每个权重/prompt/外部模型路由做版本化 + SHA-256 + 模型卡（来源、许可、训练数据、已知偏差、适用 risk type、评估结果）；当前 COCO-s（`coco_yolo11s.pt`）只是 **proxy**，不是 EHS 域验收模型；A4 外部模型/prompt 变化视同模型变更。
- 回滚时：停自动→恢复 previous known-good 权重+配置→加载校验→在固定 smoke/回归集上比对（输出 bbox 数/路由/不影响 GPU/CPU 时序）→影子观察→审批恢复；禁止把 `fallback` 当模型回滚（fallback 只是单帧降级，不是权重切换）。
- 当前候选/已拒绝模型（human-only 微调、pseudo 学生、第二轮微调）**不回滚为默认**；如曾被误上线须回退至 COCO-s shadow 并登记事故。

### 4.5 数据/标注/证据回滚与保全

- **永不删除新证据/新标注**：回滚只切“读写视图/基线指针”；新版本数据隔离保存为新快照版本（append-only），记录 `rollback_from`/`reason`；人工确认/拒绝/理由/原始回复日志均保留（A3、bbox 确认、A4 normal 判定的审计链同样保留）。
- **GT 版本**：GT245 是当前唯一容器口径；GT241/GT240 旧稿只存在于报告/归档不混用；blind_v2 未冻结前**绝不能**回滚用于选模/调参/评测；`blind_v1` 冻结失败 42.11%，**不能在回滚时重跑或调参**。
- **证据清单**：四份快照 16/16 SHA-256 校验 OK；生产回滚前后各做一次 manifest 校验；如失败按数据事故处理，不静默重写。
- **标注/模型版本绑定**：每条证据/人审/自动 finding 记录所用 GT/模型/prompt 版本；回滚后既有人工 finding 仍有效（人工判定不因模型回滚失效），自动 finding 需重新评估/复核；被推翻的记录保留并计入指标。

### 4.6 回滚演练计划与当前完成度

**当前已完成（仅 git 层，r744）**：旧 commit 对象/源码 blob 可检出；临时 worktree 回退 `b5dcab7` + 26 smoke；文件级 restore 往返；主树/HEAD clean 全量回归；快照哈希 16/16。**尚未完成**：配置/flag 一键切换、服务/进程级回滚、权重/prompt/模型路由回滚、标注/证据数据层恢复实测、RTO 测量、自动到期/软停硬停演练、生产告警通道演练。

**建议 Gate 前的演练脚本（每次晋级前，目标 RTO 初值待批准）：**
1. **Tabletop（1h）**：安全/ML/平台/值班/DPO 桌面推演 P0 漏报、自动 finding 假阳性、数据泄漏、worker 全超时、证据损坏五场景；确认联系人/权限/开关。
2. **配置回滚（staging/影子）**：`shadow_only → canary_review` 后，由值班在无等待情况下切回 `shadow_only`（目标 ≤5min）；核对 effective mode 全量、外发 0、账本继续；再 hardened 到 `disabled` 核对 `no_data` 明示。
3. **模型回滚**：切换 previous known-good 权重/配置，校验 hash + 固定样本回归；确认无静默换模型；恢复审批。
4. **代码回滚**：按 4.3 在独立 worktree/发布目录回滚到上一 tag，跑**全量**回归并记录实际计数（不能仅 smoke），核对证据/权重不在 git 内需单独挂载；恢复演练标记。
5. **数据/证据恢复**：备份→模拟坏帧/丢 manifest→按保留/恢复流程恢复并 100% 哈希核验；核对新标注/证据无丢失。
6. **降级演练**：注入慢路 timeout、burst latest-wins、sensor unavailable、VLM HTTP400、队列满；确认快路不等待、fallback 显式、无自动 finding、告警升级。
7. **复盘与准入**：每次演练出报告（发现问题、RTO、缺口）；所有 P0/P1 问题关闭后由安全负责人签署；**任何演练失败不得晋级**。首次生产前至少完成 2/3/4/5/6 并留档（建议）。

---

## 5. 监控、值班 SOP 与故障降级

### 5.1 角色与值守前提

- **Safety Duty Officer（人审值班）**：审候选/自动 finding、判 confirmed/FP/unable、按 SLA 处结；须有风险领域能力；不在线时不得有自动外发/自动 finding。
- **On-call Platform/ML Engineer**：系统、模型、队列、开关/回滚执行；一级告警响应；指标看板。
- **Incident Commander（事故指挥）**：P0 时协调、冻结变更、对外沟通；可由安全负责人/值班负责人担任。
- **Safety Owner（安全负责人）**：风险接受、停/放行、对外通知；**ML Owner**：模型/阈值/评估；**DPO/合规**：隐私/授权/保留。
- **值守前提**：Phase1 建议仅有人值守时段；Phase2 若要 7×24 须另行批准并有实际排班/后备；当前**无 24/7 值守承诺**。系统不是消防/危化应急替代，紧急情况按实验室既有应急流程（不要依赖模型告警）。

### 5.2 告警分级与响应

> 以下为建议初值；P0 必须立即升级；P1 暂停自动/扩大；P2 警告并日清。

| 级别 | 示例 | 首次响应 | 处置 |
|---|---|---|---|
| **P0 紧急** | 确认漏掉应报风险/高严重度事件；自动 finding 被证实为假且已外发；自动确认位未经授权为 True；证据/账本丢失或不可验；隐私/越权外泄；自动覆盖监测中断/静默失败；重大安全事件 | 立即（值班 ack ≤5min；24×7 若已批准） | **立即软停/必要时硬停自动 → 回滚到 Phase0/disabled**；IC 接管；15min 内通知安全负责人/ML/DPO；保全现场；按事故流程；P0 关闭 + 审批前不得重新开启 |
| **P1 高** | 自动 precision 跌破阈值/24h ≥2 被推翻；候选 FP 持续超限；人审积压 >20 或 oldest >4h；abstain >15%/24h；fallback/timeout >10%/h；丢帧 >10%/h；p95 >150ms 持续 15min；依赖 sensor 的规则在 sensor unavailable 仍出候选；VLM 网关错误率飙升 | ≤15min | **暂停自动 finding/外发，保留 shadow/人审**；定位根因；值班负责人评估是否降一阶段；24h 内书面记录/恢复条件 |
| **P2 中** | 7d 指标漂移；候选率/abstain 逐级上升；单次 fallback/超时；非关键延迟；存储将满；影子账本小缺口 | ≤2h | 记录工单、当班修复/观察；连续 24h 不改善升级 P1 |
| **P3 信息** | 影子候选统计、模型发布通知、计划演练、版本到期提醒 | 日/班处理 | 日报/交接；不触发告警 |

**告警通道**：P0/P1 值班电话/IM+看板；P2 工单；P3 汇总；Phase0/1 外部告警默认关闭。所有告警带：时间、stream、帧/事件 ID、指标、当前 mode、版本、证据链接、是否自动 finding、建议动作。

### 5.3 人审 SLA 与流程（建议初值，安全负责人批准后生效）

| 队列/事项 | 目标首次响应 | 目标完成 | 升级 |
|---|---|---|---|
| 高严重度自动 finding（Phase2）/紧急人工复核候选 | ack ≤5min | 人审确认/撤回 ≤15min | >15min 通知安全负责人；>30min IC |
| 普通自动 finding 事后审计 | ≤30min | ≤4h（当班） | >4h 升 P1 |
| Phase1 候选（全部需人审） | ≤30min（高风险）/ ≤2h（普通低风险） | 当班处结；最迟 ≤4h | oldest >4h 或队列 >20 → P1 暂停新候选 |
| Abstain/无法判定 | 同班内 | 记录原因、补证据或转人工现场；不得写成“无风险” | 24h abstain >15% 或较基线翻倍 → P1 |
| 误报申诉/复核 | ≤1 工作日 | ≤3 工作日 | 推翻立即记 P0/P1 视影响；更新标签与评估 |

- 每个候选显示：原帧/crop、PTS/时间、risk type、候选来源（快/慢/VLM/规则）、置信/证据字段、guard/gateway 决策/reason、是否 fallback/abstain、模型/版本。**人审不得只看裁图/标签；必须能看原帧上下文**。
- 判定动作：`confirmed_finding`（注明类型/严重度/证据）、`false_alarm`（必选理由类别）、`unable_to_check`（abstain 原因）、`needs_escalation`（现场核实）；任何 `confirmed_finding` 由人工作出（Phase0/1/Phase2 未授权时）；自动 finding 需保留原始路由与证据，人审只能“维持/推翻/无法判定”并留痕。
- **禁止**：为赶 SLA 批量通过；把 abstain/unable 计为无风险；用候选全自动通过代替人审；未复核就清除告警。人审积压优先扩人/降级，不得降低标准。

### 5.4 升级路径

`值班人审/On-call 工程师（L1 发现/止血） → 平台/ML 值班负责人（L2 技术定位/回滚） → 安全负责人 + Incident Commander（L3 风险决策/对外） → DPO/合规/法务（L4 隐私/授权/监管）`。P0：L1 立即执行软停并同时通知 L2/L3，不等升级链走完；安全/危险事件若有现实紧迫性，直接按现场应急流程/急救/消防，不等待模型或 On-call 审批。所有升级记录时间线；关键变更冻结（变更冻结直到 P0 关闭）。

### 5.5 误报反馈与学习闭环

- 人审每个 `false_alarm` 必须打**根因类别**（建议）：`definition_ambiguity`（风险定义/政策边界不明）、`normal_scene`（正常图不该报）、`low_resolution`（分辨率/模糊不足以判）、`occlusion`（遮挡）、`misclassification`（模型误分类）、`evidence_mismatch`（证据与属性不符）、`label_or_context_error`、`provider_error`（HTTP400/截断等）、`duplicate`（重复候选）、`other`（说明）。
- 误报数据进入带版本标签集；**不得**因单个 FP 立即在线调阈值/prompt（必须预注册 + 固定集评测 + 审批）；A4 normal30/clean v2 等正常图为负面证据，不得混为 FPR；R1 门仅候选假设，继续预注册独立测试（normal≥60–100 + 正例≥20–30 的建议见 r744，不得直接改默认）。
- 误报趋势作为晋级/回滚依据：正常样本候选帧率/精确率、人审推翻率、重复候选率；每周汇总根因 TopN；每次数据集变更后重新预注册评估，避免在 blind_v2 未冻结前用其选模/调参。
- **真阳性/漏报反馈**：现场/安全员报告“系统未报但确有其事”→ 记 P0 级潜在漏报，保全原始帧/证据并走审计（不能只补一条数据了事）；确认漏报后回滚并暂停自动，直到根因与回归证据通过。

### 5.6 指标与日报（hourly / daily）

**小时级（Phase1/2 实时看板；Phase0 亦可采集）：**
- 流量/时延：frames_in、frames_processed、drop %、fast FPS、fast p50/p95/max、slow submitted/completed/timeout/failed/superseded、fallback count/rate、slow coverage %、queue depth、CPU/内存/线程。
- 路由：auto_candidate 数、human_review 数、abstain 数、no_candidate 数、候选槽数（按 risk type 分）、guard/gateway 路由分布、errors/parse 失败/HTTP400、`confirmed_findings`（必须为 0 直到获准自动确认）、`auto_confirm_allowed`（应恒 False）、auto+abstention 冲突数。
- 人审：待审/已审/超时数、oldest age、FP/TP/unable 数、推翻率、SLA 达成率。

**日级（值班日报，建议每班次/每日 09:00 前）：**
- 昨日 totals + 7d 趋势：候选帧率、abstain 率、fallback 率、丢帧率、precision/recall（仅当有金标且口径正确才列，不把 dev 当验收）、人审 SLA/积压、误报 Top3 根因、漏报/申诉、仿真/演练、存储/哈希校验、未关闭 P0/P1/P2 工单、当前 mode/allowlist/到期时间。
- **判定门看板**：是否仍满足当前阶段条件；任何跌破阈值标注、是否已触发降级；下一到期/续期事项。
- **红线**：不得把“confirmed_findings=0”写成“无误报”；不得把候选数/事件 smoke 写成准确率；不得把 `passed=true` 写成完整链验收；不得将 dev/post-hoc 数当独立测试。

**日报模板（建议）**：`日期｜值班人｜当前 mode/allowlist/到期｜电影：帧/处理/丢%/FPS/p50/p95｜慢路：完成/提交/覆盖/超时/回退｜候选：帧/槽/类型分布/auto/human/abstain｜人审：待审/已审/超SLA/推翻｜finding：人工确认/自动/撤回/申诉｜异常/演练/工单｜gate/是否建议维持或降级`。

### 5.7 值班交接（每班；书面 + 口头）

- [ ] 当前 `rollout.mode`、allowlist、风险类型范围、到期时间、生效配置 hash；是否有变更未生效/待批准。
- [ ] 上一班未闭环事件/工单（P0/P1 逐条）、已采取措施、下一次检查时间。
- [ ] 关键指标基线（候选率/FP/abstain/fallback/丢帧/延迟/积压）与告警状态；有无异常趋势。
- [ ] 模型/权重/prompt/commit 版本与回滚点；回滚开关/联系人；上次演练时间与缺口。
- [ ] 数据/证据存储/保留任务/哈希校验/未提交产物是否异常；待用户/负责人回复事项（如 blind_v2 授权、source 授权、0097 等，不在本班擅自假定）。
- [ ] 交接记录须签名/时间戳；接班者复述确认；未交接不清即不接班；紧急事件直接升级。

### 5.8 关键故障降级 Playbook

| 故障 | 检测 | 自动/立即动作 | 禁止 | 恢复条件 |
|---|---|---|---|---|
| **慢路 worker 超时/失败** | timeout/failed 计数、p95 上升 | 超时 job 不产生 completed；回退**同帧快路结果**，证据显式 `fallback=fast_only_same_frame`；fallback 帧不得作为自动 finding 依据；降级标记写入账本；连续超阈值（建议 >10%/h）暂停自动/外发 | 把 fallback 当高精度结果；不标降级；阻塞快路 | 慢路稳定、回归通过、误报/漏报监控正常；由值班/ML 确认 |
| **慢路过载 / burst** | 队列满、superseded/dropped 上升 | latest-wins：新关键帧覆盖未取走的旧帧；被覆盖 job 记 `dropped_superseded`；不追补、不伪装实时；覆盖下降在监控/日报揭示；必要时降低关键帧频率/仅 shadow | 无限排队拖死快路；把被丢关键帧算作已审 | 负载回落；覆盖率恢复目标；若持续降级 |
| **快路高负载/丢帧** | drop%、queue depth、fast FPS/p95 | 立即 check 是否超阈值；暂停自动/外发；必要时降低输入 fps 或 `shadow_only`；保持读帧/监测存活，禁静默无数据 | 为赶 FPS 丢证据不记录；丢弃告警不记账 | 稳定恢复 + 审批；高精度不可阻塞快路 |
| **传感器融合 unavailable** | provider/health 字段 | 明确标 `sensor_fusion.unavailable`；降级为 vision-only；**依赖传感器的 risk type 不得自动 finding/不得算“安全”**；候选转人审/abstain；告警 P1；日报记录缺口 | 把缺失当 0/正常；静默走默认；依赖它的规则仍 auto | 传感器恢复并校验；受影响的自动能力经批准后恢复 |
| **VLM/A4 网关错误/HTTP400/限额/超时** | HTTP 状态/parse/usage | 记异常/abstain（不是 no_candidate）；不重试风暴；转人审/保留原候选；触发 P1/P2 看比例 | 把失败当“无法发现=无风险”；硬编码答案；无限重试 | provider 稳定后按预注册复核；不因单次失败改阈值 |
| **A2/A1-D 失败/空 OCR** | evaluator/OCR 状态 | 空 OCR 不当缺失；facts-only/不得自证→不改变 finding；保留原证据；默认 off | 用合成规则测试当真实风险；用 VLM 回答替代 OCR 事实 | 真实 facts 试点/预注册后评估 |
| **摄像头/流中断** | 无帧/心跳 | 明确 `no_data`/失联告警（P0/P1 视覆盖）；不把无数据当无风险；通知值班现场核查 | 静默、假装监测中；自动 confirmed 不受影响？必须停自动 | 流恢复 + 帧完整性核对 + 恢复审批 |
| **证据写入/哈希失败/磁盘满** | 账本写入错误/校验失败/容量 | fail-closed：停止自动 finding/外发；保留可写应急日志；告警 P0/P1；不覆盖旧证据 | 丢弃证据继续跑；重写/删除旧证据 | 存储恢复 + 完整性核验 + 审批 |
| **模型/版本不一致** | 启动自检/SHA 不符/日志版本 | 拒绝启动或立即回落 shadow_only；不加载未批准权重 | 静默加载“差不多”的权重；把 fallback 当模型切换 | 权重/配置一致且审批 |

> 以上降级语义中，latest-wins、timeout→同帧快路 fallback、慢路不阻塞快路、fallback 标记已在双路原型实测；其余（sensor unavailable、VLM HTTP400、自动暂停/告警）是 runbook 目标行为，需在接线前实现并演练。

---

## 6. 六步 roadmap 与 P0/P1/P2 映射（当前没有一步等于“已上线/已验收”）

| 步骤 | 内容 | r744 优先级 | 当前状态 | 完成判据（Exit） | 解锁阶段 |
|---|---|---|---|---|---|
| **R1 热源专项** | 回收 `heat_review_sheet_r743` 的人工热源/active 框（GT10 从计数→对象框）；补 ≥30 正例图 / 30–45 热源框（建议下限）+ 零热源 hard negatives（A3 35 零热源图 + curated normal）；热源专项微调/消融；目标 >5/10 且 FP 可控、报告 mAP50（若有人工框）；否则如实 NO-GO | **P0-1（最高）** | 零样本高置信 0–1/10、切块 2/10、低阈值 TP5/10 FP4 图；无人工热源框；`heat_specialist_pilot_r744` 训练被 DSH 崩溃中断、**0/14 epochs 完成、无最终权重**；1-epoch bench 复评 43/43 饱和框、35/35 零热源图误报、best F1 .001549/.007485、目标 0/7 阈值（数据准备/泄漏检查已完成；task-83 r745 完成报告 19:56） | 人工热源/active 框成册；held-out A3 热源 dev（8 正图/35 零图、GT10）+ 人工框评估：TP/10、零热源图/框 FP、active 命中、mAP50（如有框）；>5/10 且 FP 可控才继续，否则停损并写清未达；热源训练完成前无改善证据 | Phase1/2 的 `flammable_near_heat` 前置（当前 L0） |
| **R2 对象框扩容 + 多 seed 容器微调** | 扩人工 bbox 批次至约 **40–60 图 / 120–200 个确认对象框**（覆盖 4–10 桶与零GT图、补框紧致度/IoU、按图划分独立 holdout）；人工框（可 COCO 预训练初始化）+ **≥3 seed** 微调/消融，对比 COCO-s@640 与 V2/切块；报告 val mAP50/P/R/F1/FP 与 GT245 计数 | **P0-2** | 对象 GT v1 仅 12 图/36 确认框/15 missing，计数级非 IoU；human-only 单 seed val mAP50 .0499、human+pseudo .5441、第二轮最佳 .5719 均远低 COCO-s 基线 .8942；**负结果不采用、不改默认** | 独立按图 holdout 的 bbox mAP50/validity 可复现；多 seed 不超 COCO-s .8942 且 FP 不可控则停损、保留 COCO-s/V2 shadow；**容器定位≠试剂风险**，仍需 per-risk 规则/标签 | Phase2 容器/试剂定位前置（当前仅 post-hoc 候选） |
| **R3 双路异步 + 每帧证据账本** | 冻结快路 COCO-s@640 + 异步高精度慢路（tiled union/V2）为 shadow；接每帧证据账本（快路框/类别/帧号/PTS；慢路 job provenance/tile/原图坐标/NMS；fallback/timeout/覆盖丢弃/耗时）；扩展更多/更长真实视频；回归/负载/优先级隔离/rollback flag；默认 off | **P0-3** | 双路原型 3×120 帧快路 10.04–10.05 FPS/drop0、慢路 21/21 覆盖 100%、p50+8–16ms、burst 丢 25 latest-wins、timeout 21/21 回退、119 证据；r724 整链 9.24–9.35 FPS/drop≈7%（慢模拟、sensor unavailable） | 多视频（不止 3×12s/3×90 帧）可复现；快路处理率/丢帧/FPS、慢路覆盖率/回退正确、证据链可追溯；不宣称生产 SLA/完整真实链≥1FPS 除非接入实际 sensor/OCR/VLM；不测精度 | Phase1 工程入口与 Phase2 可审计前置 |
| **R4 A4 语义 FP 门预注册 + 其他 risk types 数据** | R1 `F_reagent_label_nonempty`（+可选 `C_cap1`）走**独立预注册**测试（含正常+正例、固定集/阈值、先写 stop/continue；建议 normal≥60–100 + 正例≥20–30，覆盖 ppe/无标签 reagent）；其他类型按优先级补真实 EHS 标签：PPE（定义、数据；HB1204 只候选且当前 HOLD）、spill/obstruction、food、packaging、container_bulging（先定义再小样本 pilot 10–30 图/视频） | **P1-1 + P1-2** | R1 22→14 帧/28→19 槽仅 post-hoc；guard 置信门无效；PPE pilot HOLD、非 EHS；spill/food 0 事件 smoke；packaging/bulging 0 实测；A4 normal30 高候选；无 per-risk 人工金标 | 预注册独立测试报告（候选帧/槽、人审负载、正例命中/任何正例损失；不得称 FPR 降低直到盲测）；每类有定义 + 预注册小样本 pilot；无数据写“未测”，不填数字；不得用同一 4 图刷分 | Phase1 canary 的候选语义门 / Phase2 per-risk 数据前置 |
| **R5 blind_v2 授权 + 人工复核 + 双标/仲裁 + 冻结 gold** | 启动 source 授权（**147 pending**）；逐条复核 **104 provisional-only**（补 human type/evidence、冲突处理）；独立样本**双标 + 仲裁 + QC**；生成版本化 frozen labels/manifest **仅在所有条件满足后**；冻结前禁止用于选模/调参/评测 | **P2-1** | 147 行内部快照；104 provisional-only；source 授权 147 pending；is_gold=false/blind_metric_eligible=false；未冻结/未运行；blind_v1 冻结 FAIL 42.11% 不可重跑 | 授权到位、104 条复核完成、双标/仲裁/QC、冻结 manifest；无 gold 前不报盲测；4 天内未完成则只能报 dev 证据与 NO-GO | Phase2 盲测 Gate 直接前置（当前无资格） |
| **R6 独立 test 验收 + 上线/回滚演练** | 独立干净 test：YOLO mAP@50/准确率 ≥90%；端到端风险条件漏报 <10%（每类，盲测）；证据链/可回滚；然后才 Phase2/3 晋级、feature flag 接线、shadow→canary→rollback 演练 | **P2-2**（仅 Go 之后） | 整体 NO-GO；无任何一类达标；无生产部署/flag/回滚对象；仅 git 层可回滚 & 原型 | 独立冻结测试报告 + 每类 Gate + 回滚演练通过 + 审批；当前不可宣称上线/验收；**不把测试绿、候选数、事件数、GT245 计数当验收** | Phase2 → Phase3 仅在全部门满足后，且逐类逐路放行 |

**路线图纪律**：R1/R2/R3 是 P0 关键路径（决定能否在 4 天内得到 Go/NO-GO 决策证据，不是承诺达标）；R4 为 P1；R5/R6 为 P2 前置/验收。**4 天内无法把 7 类都验收**；unknown/无数据必须写“未测”；不碰 blind_v1；blind_v2 未冻结前不用于任何选模/调参/评测。当前任何一步都未完成到可上线程度。

---

## 7. 法规、隐私、许可与数据保留 caveat

> 以下为**合规/隐私/许可检查清单与建议，不是法律意见**；最终由 DPO/法务/安全负责人与来源方确认。**当前没有任何生产部署/上线许可/用户承诺**。

### 7.1 隐私与合规
- 视频/证据帧可能包含**人脸、人体、工牌、人员 PPE 状态、操作行为、实验室布局、试剂标签/化学信息**：可能构成个人信息/敏感个人信息/商业秘密。适用中国《个人信息保护法》《数据安全法》《网络安全法》及校内/单位数据制度；域外法（如涉及）另行评估。
- **告知与合法性基础**：若用于工作场所安全监测，须评估告知/同意/集体协商/劳动制度依据、最小必要、目的限定；不得悄悄扩展到绩效/考勤/惩罚等不相关用途；长期留存原帧/可识别影像风险更高。当前 source 授权 147 行仍 pending，blind_v2 不可作为金标或验收。
- **第三方/跨境**：A4 独立视觉经外部网关/模型（如 Command Code DeepSeek、GLM 等）发送裁图或帧，可能构成第三方处理/跨境传输；须完成数据出境/委托处理协议（DPA）、供应商安全评估、去标识化/裁剪（仅必要区域）、不得上传未授权可识别图像。Phase0 默认本地/脱敏；外部 API 仅经批准用途与预算；不把 API 原始响应/密钥写入日志。
- **访问与审计**：最小权限、角色分离、访问日志不可篡改、证据传输/存储加密、匿名化聚合；共享看板隐藏人脸/敏感标签；泄露即按 P0 事故。
- **安全责任**：系统是辅助工具，不替代现场安全员/应急响应（火、泄漏、伤害按既有应急预案/119）；误报/漏报不得导致危险作业自动化决策；自动 finding 仅限批准范围且保留人工审计与撤回；不宣称“无人值守=无人负责”；高风险风险类型始终保留人工确认/现场复核。
- **风险定义尚未拍板**：`risk_definition_proposal_r744` 的 7 类草案定义/灰区→人审/用户拍板点 `1A..7A` 仍待用户确认；未确认前不得把类别定义、触发边界或“低风险 canary 类型”当作已批准；`commons_035` 的 container_bulging 只是 abstention class，不是鼓胀正例；0097 仅 partial。

### 7.2 许可与模型/数据来源
- YOLO/Ultralytics 权重与代码可能受 **AGPL-3.0 或 Ultralytics Enterprise** 条款约束；商用/内部部署前须法务核查许可证/开源义务（AGPL 传染、模型权重分发）。COCO-s `yolo11s`、`coco_yolo11s.pt` 只是 proxy 权重；来源/许可须登记。
- 数据来源：ChemistEye/v10/v13、ChemEq25、项目真实视频、A3 人工标注、A4 图片、blind_v2 147 行等授权/许可状态需逐项确认；**HB1204（CC BY 4.0，3086 图/24885 框/11 类）与 ISFire-4（CC BY 4.0，157MB/7370 图/11010 框）仅条件候选**，需署名/许可核查/用户批准，且 HB1204 是工地域、非 EHS，当前 pilot HOLD；Roboflow 被挡不可用；legacy spill 35 框缺图不可用。
- 外部数据不得与 blind_v1/v2 混合选模；blind_v1 冻结 FAIL 不可重跑/调参；blind_v2 未冻结前只能内部流程输入。供应商/模型条款（GLM/DeepSeek/网关）与 prompt/响应留存亦需评估；不使用未批准/不可靠来源（如不可靠零样本）作为验收。
- 输出/报告中的 GT、模型、脚本版本和许可信息一并归档；不以“内部研究”为由跳过生产合规。

### 7.3 数据保留建议（待 DPO/数据所有者批准；当前无生产保留配置，所有值为建议初值）

| 数据类别 | 建议保留 | 清理/例外 | 备注 |
|---|---|---|---|
| 影子/普通监控原始帧（非事件） | **默认不长期保存**；确需调试则短期（建议 ≤7 天）并脱敏/限制访问；聚合指标可长期保留 | 事件/申诉/法务保全/lock 时延长；到期自动删除+审计 | 当前原型不写生产帧；A4/双路证据在报告/临时目录，受 repo 许可与访问控制 |
| 事件证据（候选/确认/自动 finding 的原帧、crop、bbox、账本） | 建议至少保留至事件关闭 + 申诉/审计期（如 180 天为初值，按法规/制度定）；高严重度/争议可延长 | 法务保全/监管要求优先；回滚不删除；人工 finding 记录随事件 | 证据含人脸/人员信息→最小化、访问审计、加密 |
| 人类标注/审核/回复（A3/bbox/人审 action/FP reason） | 长期保留（标注资产与审计）；版本化不可变快照 | 不因模型回滚删除；去标识化后用于评测需许可 | 当前 A3 45 行/bbox 确认记录保留 |
| blind 快照/金标 | 冻结前仅受控内部；冻结版本与 manifest 长期保存；未授权不得用 | 授权 147 pending 未解前不得生成 frozen labels/评测 | 不重跑 blind_v1 |
| 模型/权重/配置/发布记录/回滚点 | 保留上一 known-good + 所有曾上线版本至少 1 年（或产品生命周期/合规要求） | 废弃版本归档只读；记录 SHA-256 | clean worktree 缺权重→须单独归档权重 |
| 审计/访问/告警/审批日志 | 建议 1–3 年或制度要求 | 法务保全延长；不得与证据一并删除 | 含 P0/P1 时间线 |
| 第三方 API 原始响应/提示词 | 最小化、去敏；默认不落盘长期；仅保留必要的评分/审计字段 | 供应商条款+DPA；禁止存密钥/个人敏感信息 | 当前原型仅现成报告/临时目录 |

### 7.4 表述红线（对外/对内报告统一）
- 可以说：整体 **NO-GO**；仅 **shadow/原型**；容器 GT245 **post-hoc dev 计数**；热源高置信 **≤2/10**；A4 normal30 **22/30 候选帧**；guard/shadow **43 tests / 48 帧路由 / confirmed 0**；双路原型 **10.04–10.05 FPS / drop0 / 慢路 21/21 / 100% / p50+8–16ms**；r724 **9.24–9.35 FPS / 251/270 / drop≈7%**；回归 **1974/1973 passed**；旧 commit **可回滚（git 层）**。
- 不可以说：已验收/已上线/可生产自动确认/“无人值守安全员已实现”；端到端漏报 <10% 达标；真实 FPR 下降；A4 R1 已验证；融合已稳定优于 V2/full+3×3；热源已解决；7 类已覆盖；把候选/事件/测试绿当安全指标；把旧 GT241/GT240 与 GT245 混用；把 blind_v2 当金标；把用户未给的授权/承诺写成已有。

---

## 附录 A：Rollout Decision Record 模板（每次晋级/放行必须填写）

```yaml
record_id: RDR-YYYYMMDD-NN
stage_requested: shadow_only | canary_review | limited_autonomous | wide
requested_scope:
  streams: []            # 仅填已批准 stream/site/zone ID
  risk_types: []         # allowlist；canary 仅 1 个低风险类型
  start_at: ""           # ISO8601
  expires_at: ""         # 自动到期；到期回落 shadow_only
  on_call_hours: ""
code_commit: "<full 40-char sha>"
model_artifacts: [{name, path, sha256, role}]
config_snapshot: {path, sha256}
label_dataset: {name, version, frozen: false, gold: false, source_auth: "pending|approved"}
preregistration:
  protocol_path: ""
  metrics: []            # 漏报、precision、FP率、abstain、fallback、延迟、样本量
  stop_continue_rules: ""
approvals:
  safety_owner: {name, role, at, signature_id}
  ml_owner: {name, role, at}
  platform_oncall_lead: {name, role, at}
  independent_reviewer: {name, role, at}
  dpo_compliance: {name, role, at}
rollback:
  owner: {role, contact}
  soft_stop_target: "<=5min"
  mode_target: "shadow_only"
  known_good_commit: ""
  known_good_model_sha256: ""
  kill_switch_location: ""
  drill_report: ""
residual_risks: []
blocked_gates: []
auto_confirm_allowed: false   # 未获专项批准前恒 false
```

## 附录 B：证据索引（本手册引用；路径均相对 `reports/fusion/`，除说明）

- 口径/矩阵：`risk_type_capability_matrix_r744.md/.json`；增补：`acceptance_gap_register.md`（滚动，最新 19:45 条目）；旧简报（仅对照）：`round731_status_brief.md`。
- 容器 GT / 评估：`a3_reconciled_eval_gt245_r743.md/.json`；融合：`v2_tiled_fusion_probe_r744.md/.json`、`fusion_robustness_r744.md/.json`、`a3_bbox_proposals_fused_r744.json`；对象 IoU/GT：`a3_object_iou_eval_r744.md`、`a3_object_gt_v1.md`。
- 热源：`a3_openvocab_heat_lowconf_sweep.md`、`heat_lowconf_vlm_verifier_pilot.md`、`heat_review_sheet_r743.md`（均为 dev/参考，非验收）。
- A4 语义门：`a4_normal_candidate_policy_r743.md/.json`、`a4_normal30_independent_probe.md`、`prompt_clean_v2_postmortem.md`。
- 影子路由/护栏：`autonomous_risk_shadow.md`、`guard_abstention_confidence_replay.md`、`a4_second_opinion_gateway_replay.md`、`a4_normal30_gate_replay.md`；风险定义/灰区：`risk_definition_proposal_r744.md/.json`（待用户拍板）。
- 双路/全链：`dual_path_async_prototype.md/.json`、`streaming_coco_s_shadow_r724.md/.json`。
- 回滚/回归：`rollback_regression_audit_r744.md/.json`；现有快照 v2.0–v2.3（`reports/real_ehs_blind_v2_snapshots/…`，16/16 SHA-256 OK）。
- 训练/数据：`container_supervised_pilot.md`、`container_supervised_pilot2.md`、`ppe_data_pilot_r744.md`、`heat_specialist_pilot_r744.md/.json`（task-83 r745 完成报告，19:56）、`data_scout_r743.md`。

## 附录 C：本手册的边界与待办

- 本手册为**计划**：不声称已有生产 SLA、已部署、已进行回滚演练（除 r744 git 层）、已获得审批/用户承诺。
- 待工程实现并测试：统一 rollout flags/一键软停硬停/自动到期、自动 finding 门控（当前未接线）、证据账本/保留任务/脱敏、sensor/VLM/worker 故障降级告警、值班看板与 SLA 计时、回滚演练。
- 待业务/合规：风险严重度与“低风险 canary 类型”批准、SLA/阈值/保留期批准、外部告警/通知批准、source 授权 147 行、DPO/法务签署。
- 待评估：R1 热源框+微调、R2 对象框+多 seed、R3 多视频+证据链接线、R4 预注册独立测试、R5 blind_v2 授权/双标/仲裁/冻结、R6 独立 test mAP≥90/漏报<10%。**当前均未完成，整体 NO-GO。**
