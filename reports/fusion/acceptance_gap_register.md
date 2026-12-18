# 最终验收 Gap Register（2026-12-19 07:00 快照）

> 对照目标：干净独立 test 的 YOLO mAP@50/准确率 ≥90%；端到端风险条件漏报率 <10%；监控流 ≥1 FPS；证据链、可回滚；不用训练集/旧泄漏指标充数。  
> 结论：**整体 NO-GO**。以下为证据口径与剩余缺口，**不是新实验**。

| 验收项 | 当前证据（最新） | 状态 | 缺口 / 不能宣称 | 下一步 |
|---|---|---|---|---|
| **YOLO mAP@50 / 准确率 ≥90%（干净独立 test）** | ChemEq25 25类独立 test mAP@50 **0.9859**（P/R .949/.963；train3179/val893/test445）；**round683 Lead 只读复算复现**：445图 mAP@50 **0.98585** / P .9493 / R .9635 / mAP50-95 .68554；nodup396图 .98625（P .9491/R .9621）；旧90类 lab_yolo_final .9161 是旧划分、`release/RUN_COMMANDS.md` 明确不可当当前独立结果；真实EHS域 `lab_items_yolo.pt` 在6张dev实测容器仅2框、热源0/10（A3 10/10补跑结果不变）；`reports/lab_yolo_progress.md` 提到 mAP@50≈0.796（旧进展，不可当独立）。 | **子目标PASS / 总目标未达** | 25类化学器材≠90类总体；无干净独立的真实EHS风险对象检测指标；真实域漏检严重；旧90类指标不可用/防泄漏；不能拿训练集/旧泄漏指标充数 | 用真实EHS标注容器/热源GT（A3模板45张→100-200张）；再决定数据微调/开放词表；独立test冻结后再验，禁止用blind_v1调参 |
| **端到端风险条件漏报率 <10%** | blind_v1 冻结 FAIL：19张 TP11/FP5/FN8、漏报 **42.11%**、条件召回57.89%、弃权26.32%；旧TP里9/11来自 focused 直出，`50eb060`后按构造会掉（推断、未重跑）；当前HEAD无新盲测；dev clear19 曾0漏报但小样本/非盲/已迭代；normal30 FPR 13.33% 非独立。 | **FAIL** | 没有达标证据；blind_v1不可重跑/调参；blind_v2 147条临时标签非金标、授权pending未冻结；当前VLM提示路线真实dev正例命中0-1/4且正常对照候选0/4~4/4，不稳定；不能宣称漏报<10%或召回提升 | 等用户完成 blind_v2 人工（0027+12P2）并授权双标冻结；A1信任口径（B+D+A）评审；真实EHS补采/标注；dev shadow先量化，不碰blind_v1 |
| **监控流 ≥1 FPS** | streaming benchmark_real_yolo_realtime_fixed2：116帧、**9.711 FPS**、p95 29.67ms、drop3.3%、event_count1（PPE），使用 yolo11n + benchmark GT PPE；慢路径VLM/OCR/化学相为 simulated sleeps；传感器融合unavailable/CUDA不可用；combined expert CPU 5.39 / CUDA39.75 FPS（另测）；**Lead round684 同视频/同权重只读重跑：113/120帧处理、9.464 FPS、p95 31.10ms、drop5.8%、events1、validation PASS → ≥1FPS可复现**（原116帧9.711/p9529.67/drop3.3%，CPU实时抖动差2-6%）；真实云API端到端 blind_v1 均63.37s/样本、本夜真dev提示调用中位7.2s/图（不含完整管线）。 | **仅benchmark PASS / 完整真实链未证** | 单案例、GT PPE、模拟慢路径；不是完整真实风险链/不是ChemEq25 combined；真实云API链路分钟级；不能拿harness FPS当完整系统实时性 | 先冻结完整真实链的端到端评测与延迟预算；A5级联/本地检测也许降本；需真实视频事件集（trackID） |
| **证据链（可追溯/可审计）** | guard 事实匹配+清空无依据属性（16 tests）；candidate gateway 语义依据/类别一致/永不confirmed（22 tests）；A1 adapter/trust review；second_opinion 只降/不升；post_arbitration审计；A7账本两栏隔离/过期；A3评估器空标注no_labels；全量1540 passed。 | **原型/局部改善，未接主线** | 无新端到端盲测证据；A1 trust gate未决议；新模块全部默认off/未接线；合成/dev pilot非验收；`ev_missing`/mismatch/bb定位不足；B1f/g semantic FP unresolved；keyword cues非语义证明 | 用guard+gateway+A5/A8/A4只读shadow；用户拍板A1;人审/人审回流；不要直接进confirmed |
| **可回滚** | 全部改动在 `1218noon` 线性提交并 push；夜间审计3221176..HEAD 79文件：configs/blind_v1/v2/models/.env/主流程0改；新模块默认off；A7版本回滚测试；git revert可回滚；round686临时worktree检出3221176：1378 passed/1 failed（EOL/manifest问题）；round687修EOL/manifest（470780b）；round688把tracked storage pilot依赖的untracked `reagent_storage_rules.py`/测试/`storage_additive_shadow.py`等原样入库（a69ca1a/5849d92）；**当前HEAD干净worktree检出5849d92：1539 passed/3 skipped/2 xfailed exit0（主树1540/2skip，总收集都是1542；干净检出多1skip）** | **部分/有基础；当前HEAD干净检出PASS（tracked tests覆盖一致）；生产切换/线上回滚仍待** | 未做运行态完整回滚演练；新模块未接线所以无线上回滚对象；A7仅原型无真实登记库；A3标注/账本等无版本发布包；旧基线3221176干净检出有1 failed（EOL/manifest）已在HEAD 470780b修复、storage依赖已在HEAD 5849d92补齐；仍未做线上部署切换/回滚演练；更早的untracked脚本/报告不在tracked tests依赖闭包内 | 保留提交链与审计；接线前做feature flag+shadow→canary→rollback drill；不覆盖已有报告/权重 |
| **数据/授权闸门** | blind_v2：人工回填 hard25 24/25（0027未判）、top10 10/10、12 P2待；authorization pending_permission、is_gold=false；A3 45张真实dev模板/联系表已备但0人工标签；shelf HOLD；189份 storage observations仍0；真实storage pilot 3真图→3 sidecar/0候选；GPT版PDF/PPT等GPT恢复。 | **BLOCKED（需用户/外部）** | 无金标、无授权、无独立视觉provider资源、无人审预算、无真实容器标注；shelf不可退役；GPT未恢复；storage pilot非验收 | 用户醒后拍板：0027/12P2、授权、A3人工标注、A1 trust、独立provider、人审预算；GPT恢复再做evolution PDF/PPT（不用别模型冒充） |

## 已通过且可以对外说的子目标（仅这些）

- ChemEq25 25类检测器独立test mAP@50 **0.9859**（仅检测器子目标，非整体安全验收；高IoU定位弱0.6856）。
- Streaming benchmark harness fixed2 **9.711 FPS**/p95 29.67ms（单案例、GT PPE、慢路径模拟，非完整链）。
- 本夜工程回归：**1540 passed / 2 skipped / 2 xfailed**（skip=Windows symlink权限；仅工程回归，不是安全指标）。
- 真实视觉 Canary Gate A 2/2 PASS（2张合成、链路健康，不是准确率）。
- storage pilot：3张真实EHS图→3条有效sidecar/3 obs，shadow候选0，未签名manifest，非验收；189仍0、shelf HOLD。

## 不可对外说

整体验收通过；90类检测达标；真实漏报<10%；当前策略已批准；真实FPR下降；A1已能confirmed；B1f/B1h提升召回；视频事件验收；shelf/storage替换达标；GPT版材料已完成。

## 最早可推进的三件事（需用户/条件）

1. 用户拍板 A1 信任口径（报告 `a1_trust_gate_policy_review.md`：推荐 B+D 立即/小步 + A gated；C禁止）并给独立视觉 provider/人审预算。
2. 用户/标注者填 blind_v2 剩余项与 A3 标注（模板+3联系表已备）；之后才能有真实分母，才可跑 dev/冻结盲测。
3. GPT恢复后完成 evolution_gpt PDF/PPT；否则保持 pending，不冒充。
