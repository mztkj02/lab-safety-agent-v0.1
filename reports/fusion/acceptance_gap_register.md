# 最终验收 Gap Register（2026-12-19 12:45 快照）

> 对照目标：干净独立 test 的 YOLO mAP@50/准确率 ≥90%；端到端风险条件漏报率 <10%；监控流 ≥1 FPS；证据链、可回滚；不用训练集/旧泄漏指标充数。  
> 结论：**整体 NO-GO**。以下为截至 12:45 的证据口径/缺口，**不把子目标或 pilot 当验收**。
> 用户已批准：A1 B+D立即/A gated/C禁止、独立视觉provider用中转站便宜模型、干净prompt v2（仍需确认正例来源标签）；A3由用户人工标（#01–#15已回）；GPT版evolution报告之后让GPT做。

| 验收项 | 当前证据（最新） | 状态 | 缺口 / 不能宣称 | 下一步 |
|---|---|---|---|---|
| **YOLO mAP@50 / 准确率 ≥90%（干净独立 test）** | ChemEq25 25类独立 test mAP@50 **0.9859**（P/R .949/.963；train3179/val893/test445）；**Lead独立复算复现**：445图 mAP@50 **0.98585** / P .9493 / R .9635 / mAP50-95 .68554；nodup396图 .98625；manifest 4517唯一SHA/跨split精确重复0；dHash≤5=49/445、保留396与nodup目录完全一致；旧90类 .9161旧划分不可用。**真实EHS A3人工标注部分评估（#01–#15，n小）**：容器7个数值标签 → `lab_items_yolo` **TP3/FP0/FN28 / P1.0 / R9.68% / F1 .1765**（仅ehs003 3/16；ehs0010/8、ehs0100/3、ehs0140/4）；COCO代理 **TP18/FP0/FN13 / P1.0 / R58.06% / F1 .7347**（ehs0012/8、ehs00313/16、ehs0143/4）；**热源13个数值标签（3正例）lab TP0/FP0/FN3 → R0%**；active heat基线无输出未评测（用户#08 true，#06/#10 false）。 | **25类子目标PASS / 真实域总目标未达** | 25类化学器材≠90类总体；真实EHS上lab_items容器召回仅9.68%、热源0%；COCO代理只是proxy；n=7/13非盲dev单标初标，非全45/A3验收、非bbox IoU；旧90类/训练集/旧泄漏不可用 | 用户继续标#16–#45；在更多已标图补跑并扩大分母；真实EHS标注足够后考虑域微调/开放词表；独立test冻结后再验，禁止用blind_v1调参 |
| **端到端风险条件漏报率 <10%** | blind_v1 冻结 FAIL：19张 TP11/FP5/FN8、**漏报42.11%**、条件召回57.89%、弃权26.32%；旧TP约9/11来自focused直出（推断未重跑）；当前HEAD无新盲测。**A4真实独立视觉**（Command Code DeepSeek V4.1 Flash；同8非盲dev/同B1f提示词）：8/8 HTTP200/parse/0截断，median33.96s/38,628 tokens；**正常4/4仍有候选（4个用户确认正常上的FP）**，正例命中来源标签3/4（GLM B1f1/4；来源标签非金标），13候选→gateway human6/reentry7、confirmed0；union开启→human11/reentry2、独立独有6/6候选全进人审、confirmed0；**A1-D真实OCR** 44个A4候选crop仅1个可读（且VLM本来已判可读），**0新增可读/无新事实**；**A2真实2 crop**：2/2出facts但facts-only/evaluator=None、finding不变；commons016试剂裁剪仍答标签不可辨（未解决正常FP），ehs044纸箱裁剪答无液体/阻塞通道不能判。；**clean v2 FP-only**（4用户确认正常图，DeepSeek V4.1 Flash）：4/4 parse/0截断，但正常候选帧仅由4/4→**2/4**（006/016仍ppe+reagent候选，021/042无候选且ppe/reagent答unable）；按预注册停止不扩正例，**不宣称FP改善**。 | **FAIL / 未证** | 没有达标证据；blind_v1不可重跑/调参；blind_v2 147临时标签非金标、授权pending未冻结；A4/A2/A1-D小pilot只证明链路/边界，未证明真实漏报<10%或FPR下降；提示词API未继续扩量；不能宣称召回提升 | 等blind_v2人工（0027+12P2）与授权；A1 B+D/A gated小步验证；A2需先接可信事实/规则重算+专门评价；clean v2需确认4张正例来源标签/新预算；不碰blind_v1 |
| **监控流 ≥1 FPS** | streaming benchmark_real_yolo_realtime_fixed2：116帧、**9.711 FPS**、p95 29.67ms、drop3.3%、events1（PPE），yolo11n+benchmark GT PPE；慢路径VLM/OCR/化学相 simulated sleeps、传感器融合unavailable；**Lead round684同视频/同权重只读重跑：113/120帧、9.464 FPS、p95 31.10ms、drop5.8%、events1、validation PASS → ≥1FPS复现**；真实云API端到端blind_v1均63.37s/样本；本夜A4独立视觉真dev单次中位34s/图。 | **仅benchmark PASS / 完整真实链未证** | 单案例、GT PPE、模拟慢路径、非ChemEq25 combined、传感器融合不可用；真实云API链路分钟级；不能拿harness FPS当完整系统实时性 | 冻结完整真实链路端到端/延迟预算；A5/本地检测降本；需真实视频事件集（trackID） |
| **证据链（可追溯/可审计）** | guard 16 tests；candidate gateway **27 tests**（语义依据/类别一致性/永不confirmed + round706默认off的a4_candidate_union）；A1 adapter/bridge/trust review；A1-D crop_ocr_reentry **13 tests**（默认shadow、空OCR不当缺失、fail-closed）；A4独立真视觉pilot+第二意见gateway回放/union；A2 active evidence真实pilot（v2 per-risk facts schema）；A7账本23 tests、A5/A8/A4原型；全量 **1559 passed/2 skipped/2 xfailed**；当前HEAD干净worktree实测 **1558 passed/3 skipped/2 xfailed exit0**。 | **原型/局部改善，未接主线** | 无新端到端盲测证据；A1/A2/A4新模块默认off/未接线；A4独立模型正常FP仍4/4；A2 facts-only无finding改变、预算与schema曾修正；A1-D真实OCR几乎无料；合成/dev pilot非验收；kw cues非语义证明 | 用guard+gateway(union default-off)+A5/A8/A4 shadow；按用户批准B+D/A gated做小步，不直接confirmed；clean v2需正例来源确认；人审回流 |
| **可回滚** | 全部改动 `1218noon` 线性提交push；夜间安全审计3221176..5d1d99b 79文件：configs/blind_v1/v2/models/.env/主流程0改；**EOL/manifest修复**：主树1540 pass、干净worktree历史上1 failed修好；**补tracked依赖**（reagent_storage_rules/tests、storage_additive_shadow/报告、7个run_manifest引用脚本）原样入库；**clean worktree HEAD d5ecb3b（含A4 union代码）1558 passed/3 skipped/2 xfailed exit0**；最新A2 v2/A3 lane eval仅scripts/reports，无src/tests改动；主树1559 passed。 | **当前HEAD干净检出PASS；旧基线/生产切换仍待** | 未做线上部署/feature-flag切换/回滚演练；新模块未接线无线上回滚对象；旧3221176需带EOL/依赖修复；更早untracked GUI/数据/报告未入库（不在tracked tests依赖内）；A7仅原型无真实登记库 | 接线前feature flag+shadow→canary→rollback drill；不覆盖已有报告/权重；继续记录干净worktree结果 |
| **数据/授权闸门** | 用户已授权A1/独立provider/clean v2；**A3人工标注#01–#15已回**（#16–#45空白）；#01–#15中数值容器7行/unknown7/空1；unknown含“非常多/很多”用户补充≈屏幕10+估计、#04仅一器材待定、#06“4？”待确认、#15“人無遮擋”仅notes；原始回复留档、单标未双标/未仲裁、非盲dev、非金标。blind_v2 hard25 **25/25**（0027=用户选第二AI/second pass=no）、no-label **10/22**（top10 10/10；12条P2待，task-54），授权pending未冻结；shelf HOLD；189 storage observations仍0；GPT版等GPT恢复。 | **部分开放（A3标注中）；blind_v2/GPT仍待** | A3仅15/45且多个unknown/估计不能进精确分母；blind_v2无授权/未完成；GPT未恢复；shelf不可退役；storage pilot非验收；真实EHS/GPT数据缺口 | 用户继续#16–#45/补#04/#06/#15与估计；blind_v2 0027+12P2/授权；A3补跑后扩分母；GPT恢复再做evolution PDF/PPT（不用别模型冒充） |

## 已通过/可对外说的子目标（仅这些）

- ChemEq25 25类检测器独立test mAP@50 **0.9859**（独立复算+划分/dHash证据；仅检测器子目标，高IoU定位弱0.6856）。
- Streaming benchmark harness fixed2 **9.711 FPS**/p95 29.67ms（独立重跑9.464 FPS/31.10ms，≥1FPS可复现；单案例、GT PPE、慢路径模拟，非完整链）。
- 工程回归：**1559 passed / 2 skipped / 2 xfailed**（主树；干净worktree1558/3skip/2xf exit0；仅工程回归，不是安全指标）。
- 用户确认normal30标签下B1f正常候选4/4=4个候选级FP（这是负面发现，不是通过）。
- A3真实人工部分指标：容器lab_items R9.68%、COCO代理R58.06%、热源lab R0%（n=7/13、单标非盲dev初标，部分/非验收）。
- 真实视觉 Canary Gate A 2/2 PASS（合成链路）；storage pilot 3真图→3 sidecar/0候选非验收；shelf HOLD。

## 不可对外说

整体验收通过；90类检测达标；真实漏报<10%；当前策略已批准；真实FPR下降；A1已能confirmed；B1f/B1h提升召回；换独立模型解决FP/召回；A4 union/ A2/A1-D 已验证收益；视频事件验收；shelf/storage替换达标；GPT版材料已完成。

## 最早可推进（按优先级，用户已授权部分）

1. **A3**：用户继续#16–#45；每批用 `scripts/a3_labeled_lane_eval.py` 补跑本地lane并更新真实分母；对“非常多/很多≈10+估计”先保持unknown，若要精确召回需确切数或另约下限口径。
2. **A1 B+D/A gated**：D原型+真实OCR负结果已记（44 crop仅1可读且已知）；继续D需标签专用高倍zoom/高清源，否则停在原型；B=uncertain→A5/A8人审零规则改动可shadow；A需独立provider gated；C禁止。
3. **A2/A4小步**：A4真实独立模型正常FP仍4/4，只证明独立分歧/union把人审队列补齐；A2 facts-only、v2 schema/usage已修但无finding改变；下一步若要收益需接可信facts规则重算+预注册小dev，不扩量不切默认。
4. **clean v2 prompt**：需用户确认4张dev正例来源标签（非金标）+新预算，否则保持停放。
5. **blind_v2/GPT**：0027+12P2/授权冻结后再做blind_v2；GPT恢复后再做evolution PDF/PPT（素材已有，别模型不冒充）。
