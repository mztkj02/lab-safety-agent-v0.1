# 进度记分卡与交接摘要（r760；2026-12-20 02:50 +08:00）

## 结论
- **整体仍 NO-GO，未获独立验收证据；不得 claim complete。**
- 按六步建设粗评约 **48%**（离52%）；按最终硬验收仅约 **20–25%**（离75–80%）。工程/口径/证据链推进快；独立数据/有效模型/人工gold是硬卡点。

## 硬验收线（未达）
| 验收线 | 状态 | 当前证据/差距 |
|---|---|---|
| 干净独立 test mAP@50/准确率≥90% | **未达** | 无独立test/无人工对象GT；post-hoc dev场景计数（GT243）：V2 P92.94/R65.02/F1.7651；full+3x3 P83.19/R77.37/F1.8017；2x2+3x3 R78.60；COCO-s640 R48.56；fused extra R79.84/F1.8362(非核心)；**无mAP≥90**。容器微调3轮负/混合：human-only .0499、pseudo .5719、v3(human12) mAP50 .3473/P.1121/R.5882、v4(+UPC弱框) .2216/P.4806/R.2941。热源pilot2内部val .846但A3 conf≥.10全零预测。 |
| 端到端风险条件漏报<10% | **未达** | 无独立盲测；热源无有效检测器；A4 normal30仅dev post-hoc AI复核（22候选帧→risk4/误报12/人审6）；policy gate读Kimi结构化字段48/48槽一致（2/9/9 dev20 +4/7/17 normal30）但仅AI证据接线；e2e回放合成重复帧非真实视频。 |
| 监控流≥1FPS | **仅原型影子通过** | 双路原型：12s基线+36s循环soak（3视频×3倍）快路10.01–10.05FPS/0丢帧；normal slow61/61覆盖100%（p50~297–305ms）；burst/timeout注入快路不降级、慢路回退；**非默认/非真实多路RTSP/非24h**；慢路本身<1FPS按设计。 |
| 证据链可追溯/可回滚 | **原型较完整** | 2252 tests(clean2251/3skip/2xf)/full pass；orchestrator哈希链ledger；JSONL store verify/tamper/删行重排/尾行隔离/rollback备份；mock alert escalation审计链；r5/r6/r7 SHA 6/6；旧快照未改；旧commit回滚抽查通过。**但全为shadow/本地原型，未上线/非验收；真实通知/值班未验证**。 |
| 自动确认 | **0** | 所有模块confirmed_findings=0/auto_confirm=False；符合“未验收不自动确认”。 |

## 六步进度（粗评）
1. **风险口径 ~90%**：用户7条已落可调policy profile(73 tests)/gate(57)/15s热状态(17)；5A“液体+阻挡”歧义/纯阻挡仍保守human；UPC暴露插排/线缆/杂物/油污等不在7类。
2. **对象级标注 ~42%**：A3容器GT243；对象GT v2 17图53确认/GT85；v3加32 AI missing框=85框（AI弱标签，10低置信二轮后提示6个可能过计→若采纳missing26/框79，未自动改）；另有UPC21对象183（177容器+6热源，AI弱）、风险bbox45对象；真实人工框仍只12图36框+human43盲评标签。
3. **真实域重训/独立test ~18%**：容器3轮负/混合；热源不迁移；无独立test、无有效域检测器、无mAP≥90。
4. **端到端决策 ~55%**：guard/gateway/abstention/autonomy-shadow/orchestrator(44 tests)/policy gate/heat state/alert mock/store/e2e都通；回放48/48槽、37/37帧；但真实检测候选未接，AI复核与human43一致仅60.5%/κ.21→**Kimi不能替代human gold**。
5. **7×24工程 ~65%**：双路soak、故障注入、持久化账本/人审队列、mock告警升级、端到端回放、回滚/审计/SHA均过；缺真实摄像头/多路/24h、真实通知/值班演练、默认接入、RSS泄漏验证。
6. **blind_v2授权/人审/gold/盲测 ~20%**：r5(human43+provisional104, is_gold=false, auth147 pending)；Kimi AI复核104首轮yes12/partial43/no49→二轮最终**yes17/partial9/no78**；r6/r7为AI内部候选；provisional vs final AI冲突84/104；human43 vs Kimi盲审一致26/43(60.5%,κ.21)；来源授权pending、104未人审、无gold、无盲测、无验收。

## 待用户拍板（详见 pending_user_decisions_r754.md）
1) 5A纯阻挡无液体：保持保守human还是新增pure_obstruction/改OR；2) UPC暴露的插排/线缆/杂物/油污等是否扩类；3) normal30四帧006/035/044/046与新口径冲突：改risk/维持normal例外；4) blind_v2来源授权、104人审/双标仲裁、是否接受Kimi作AI内部review（仍非human gold）；5) 对象GT低置信框/6个疑似过计与更多人工框；6) Kimi边界（AI初筛/补标/二审可以，不能替代human gold）。

## 关键产物
- 口径/决策：config/risk_policy_r746.json；src/risk_policy_profile.py、risk_policy_gate.py、heat_activity_state.py、autonomous_risk_shadow.py、autonomous_risk_orchestrator.py、alert_escalation.py、shadow_evidence_store.py。
- 数据：a3_labeling_filled.csv(GT243)、a3_object_gt_v2/v3、kimi两路missing bbox、kimi_upc2025_container_heat_bboxes、kimi风险bbox、Kimi45图7类审计、Kimi human43盲审/仲裁表、kimi盲评104+r7。
- 验证：regression_audit_r752/r760 clean、dualpath_soak_r757、shadow_e2e_loop_r759；full pytest 2252 passed。
- 快照：r5 LF canonical、r6首轮AI候选、r7二轮AI最终候选（均non-gold/auth pending，旧版保留）。
