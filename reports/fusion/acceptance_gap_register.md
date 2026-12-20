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


---

## 13:50 增量更新（覆盖 12:45 快照中的旧数；以本段为准）

- **A3 45/45人工标注完成**：#01–#15 + #16–#45；7行≈近似标approx_user_wechat；容器数值37行、热源数值43行；旧13图数字（R9.68%/58.06%/热源0-of3）已被**全量43图**取代：**容器GT=241（TP12+FN229；2个FP在gt0图，不在GT内；旧243已修正）**；`lab_items` TP12/FP2/FN229 P.8571/**R4.98%**/F1.0941；COCO proxy TP86/FP1/FN155 P.9885/**R35.68%**/F1.5244；`lab_items`热源 **TP0/FN10/R0%**（10正例全漏）；active heat未评测（#08/#43 true共4个）。全量CI addendum：lab cluster bootstrap95 [1.42,8.76]%；COCO [21.30,55.15]%；热源two-sided CP95 [0,30.85%]；排除7≈后lab5.77%(6/104)、COCO49.04%(51/104)、热源0%(0/6)。仍单标非盲dev、场景计数粗评、非bbox mAP/非验收；错误分析建议真实EHS对象级bbox+域微调/热源专项/open-vocab，不继续降阈值。
- **A4独立视觉normal30扩大**：30/30执行、28 parse（2 HTTP400失败→abstain不混正常）、0截断；**22/30正常图出候选（28槽：reagent22/ppe4/spill2）**；gateway rule16/human12、confirmed0；tokens122,432、中位39.1s；正常仅用户确认正常dev、非盲非金标，不能算FPR/验收。
- **blind_v2内部快照**：严格协议gold frozen0行合格；已封版本化内部快照 v20261219_provisional_human_override（147行、非金标、源授权147 pending、human43/147、104 provisional-only、7 human detail missing、0097 conflict_pending；is_gold=false/blind_metric_eligible=false）；不生成协议frozen_labels/freeze_manifest。**0097冲突仍待用户一句确认**（hard25=no vs no_label=partial）。
- **swarm新工具/修复**：A4 gateway bug4项已修（字符串false配置/空second/非法risk_candidates/幂等enforce；244 adversarial tests+27 gateway=271 pass；A4回放totals不变、union13候选=human11/reentry2、confirmed0）；guard置信门+abstention回放26 tests/20帧：clean v2候选槽4R/0H→1R/3H、021/042→no_candidate_with_abstention、A4 IND 7R/6H→3R/10H、006 ppe highconf仍reentry、confirmed0不变；A2 rule evaluator41 tests shadow-only；A3微信录入CLI48 tests；clean-v2 postmortem维持stop_no_expansion。
- **回归/回滚**：主树1918 passed/2 skipped/2 xfailed；干净worktree HEAD b5dcab7 1917 passed/3 skipped/2 xfailed exit0；当前仅A4 normal30 script/reports追加（无src/tests变更）。整体**仍NO-GO**。


- **14:25 零样本二路补充**：chemeq25全43容器单lane R2.49%（联合乐观7.47/保守6.64%），YOLO-World预注册prompt容器R0.41%/热源20%；均NO-GO。Post-hoc通用bottle/glassware prompt可把YW容器拉到R26.56%（TP64/FN177，anyhit18/26），联合乐观53.9%/保守38.2%仍<60% Go线；属于dev标签选prompt的post-hoc诊断，不可当验收/收益。下一步真实EHS对象级bbox+域微调。

- **14:35 大模型零样本扩试**：YW v2-m/l lab_terms容器R29.46%/35.27%（热源0/1 of10）；与COCO+lab联合l保守41.08%/乐观58.09%（无框去重）仍<60% Go线→关闭零样本直推；下一步真实EHS对象bbox+域微调。

- **14:40 框级ensemble**：COCO+lab_items+YW(l)跨源NMS后容器TP114/FP13/FN127 P.898/R47.3%/F1.62，anyhit22/26；仍<Go60%及4–10桶50%；为当前最佳容器proposal（无bbox GT验证，非验收）；已发4图带框mini表请用户确认对象框。

- **14:40 热源零样本专项**：YW l 4组热源prompt均TP1/10（仅#06 hot plate）、anyhit1/8、零热源FP0；<5/10 Go线→停止；热源需专项标注/微调。

- **14:45 NMS敏感性**：框级ensemble IoU0.3→0.8 R45.6→50.6%（0.8时P89.1/F1.6455/anyhit22/26/buckets61.5/50.0/49.1，零GT2图2框）；0.8仍<60%Go且post-hoc，主0.5不变，不改默认。

- **15:00 容器proposal V2**：COCO n/s/m/l+YW l/m框，NMS0.5 TP151/FP19/FN90 P88.82/R62.66/F1.7348，零GT FP0框，buckets65.38/50.0/66.67 → 容器Go三项首次满足；但heat仍0–1/10、bbox validity未验证、post-hoc dev非验收；整体仍NO-GO；已发V2 bbox小表#14/#19/#28/#42。

- **15:10 热源低阈值**：YW l conf0.05 TP5/10 R50%但零热源FP4图5框；0.10 TP3/10 FP1图1框；低阈值信号有(#06/#10/#33/#35/#39/#43)但高召回伴随误报→不能直接改默认，需安全门/人审或专项标注。

- **15:20 热源低候选→VLM裁切复核**：11候选全parse；true0/false6/unclear5；全部零热源FP(5框)被VLM false清掉，但正例#33也false；人审路由召回4/10、零热源FP0；auto_true0；<5/10 Go线→仅shadow/人审分诊，不改默认。

- **15:30 V2 ensemble FPS**：测10图检测only顺序 mean903ms(1.11FPS)/median857/p95934；COCO4 mean544ms(1.84)；单YWl359/s79/n46ms。V2仅检测刚过1FPS无余量，加全链大概率<1FPS→仅离线/异步proposal，不可作流式默认/验收；流式需轻量模型/并行验证。

- **15:40 V2并行小试**：ThreadPool5模型mean1152.5ms/0.868FPS，慢于顺序4线程899.2ms/1.112FPS；并行不救FPS→V2固定离线/异步proposal；全流式未测、不可当≥1FPS验收。

- **15:55 轻量容器ensemble**：COCO-s R48.13/12.7FPS；COCO n+s R52.28/P97.67/零GT0/估8FPS；+YW-s R54.36/P94.24/零GT1图1框/估4.55FPS；<60%Go/4–10桶42.9%；但首次兼顾FPS（检测only）且远好于nano35.68→可作流式影子候选，全链FPS待测。

- **16:10 全链流式影子**：真实项目视频+真实YOLO：nano 8.72FPS/78帧/drop13.3%，COCO-s 9.24FPS/83帧/drop7.8%，均validation全true/benchmark_passed、p50 33/77ms；COCO-s全链≥1FPS且A3容器R48.13>nano35.68→流式候选(仍非验收/不改默认)；仅1段90帧、sensors unavailable；synthetic分支忽略yolo有bug（真YOLO须--video）。

- **16:25 3视频全链影子复验**：food/ppe + spill：nano8.72–9.50FPS处理248/270掉22；COCO-s9.24–9.35FPS处理251/270掉19；均validation全true/passed，ppe各1事件；COCO-s流式容器候选（A3 R48.13 vs nano35.68），仍非验收/未改默认。

- **16:45 COCO-s@960**：A3 R56.02/P97.12/零GT0（+COCO-n640 R59.75；+YW-s R61.83但4–10桶41.1/零GT1）；全链2视频fps5.31/5.82但drop41–46%（processed49/53），validation/passed；流式操作最佳仍@640（9.3FPS/drop~6%/R48.1）；960只离线/异步高精度候选；不改默认/非验收。

- **17:00 V2框AI预审**：24框 true12/false2/unclear10；清晰14框valid85.7%，全体valid50%；unclear41.7%→不能宣称validity≥80%，需用户人工bbox确认（V2表）；AI预审非金标/非验收；整体NO-GO。

- **17:15 切块COCO-s**：2×2 R61.41/P84.57/零GT0；3×3 R66.8/P82.99/零GT1；union full+2x2 R66.8/P83.42/零GT0/buckets57.69/50/74.21→容器Go三子项满足（单模型）；union full+3x3 R76.76/P81.86/零GT1但延迟估650ms检测only；切块高精度但不宜流式默认，操作最佳仍@640；post-hoc dev/非验收。

- **17:35 切块全链影子**：full+2×2 spill/ppe fps2.66/2.78≥1、validation/passed、事件2，但processed25/26/90、drop72/71%→仅离线/低采样/异步高精度候选（R66.8/P83.4/零GT0），不能流式默认；@640仍操作最佳。

- **17:45 蒸馏训练负结果**：V2伪框教师微调COCO-s（26train/11heldout，21epoch早停333s）：学生P29.9/R89.7/F1.448/零GT3/3误出；COCO-s基线P100/R55.2/F1.711/零GT0；V2教师P86/R74.1/F1.796/零GT0→学生不采纳，基线更稳；伪标签小样本训练无收益，不改默认；非验收。

- **17:55 学生阈值诊断**：conf0.6最佳F1.698(P77.1/R63.8/零GT1/3)<COCO-s基线.711(P100/R55.2/零GT0)；0.7 P85.7/R51.7/F1.645/零GT0；post-hoc留出选阈；学生仍拒绝、蒸馏无明确收益。

- **18:10 上采样重审**：unclear10→true1/false1/unclear8；合并24框true13/false3/unclear8；清晰16框valid81.25%，全体24框54.17%→仍不能宣称validity≥80%；需用户bbox确认。

- **18:30 bbox录入工具**：13 tests通过；支持是/不是/重复/不确定/范围/全部/漏N个；unspecified/invalid/conflicts/unparsed→needs_review；漏报计数一致性校验；dry-run默认；全量1931 passed/2skip/2xf；等用户回复直接apply。

- **18:45 COCO-s多尺度并集**：640+960 R59.34/P96.62/零GT0；640+960+1280 R63.07/P94.41/F1.7562/零GT0/buckets46.2/33.9/76.1（4–10桶<50）；延迟~3×估554ms检测→离线高精度候选；仓内无真实EHS对象bbox可复用→等人工框。

- **19:00 normal30门控回放**：22候选帧before→after仍22；rule槽16→15（仅1低conf升级）、human12→13；新增1abstention；confirmed0→置信门不能治normal30高置信语义FP，仅护栏。

- **16:30 V2 bbox首轮回复**：#14 1,2,4保温杯/3袋子；#19待定；#28两罐子；#42四框全对。隐含计数#14=3/#28=2/#42=4分别与旧GT4/3/5差1，待用户确认改GT或漏1；#19待定口径；未改A3 CSV；已记录确认/回复日志。

- **16:45 首轮bbox确认统计**：4图12框确认9/拒绝1/unclear2；清晰10框valid90%，全12框75%；#14保温杯暂按容器+口径/计数待清；不能当validity验收；第二批小表#18/#34/#41/#45已备待发。

- **16:50 热源切块**：YW l full TP1/10；2×2 TP2/10（#06/#43 hotplate）零热源FP0 med1.38s；3×3 TP0 FP1 med3.14s→仍<5/10，热源零样本/prompt/切块路线全停，需人工热源框/专项微调。

- **17:00 lab_items/chemeq25切块热源**：均TP0/10、零热源FP0（30.7s/6.2s）→热源零样本/切块路线全停；只等人工热源/active框+微调。

- **17:20 用户语音最终澄清**：A3计数#14=3,#19=1,#28=2,#42=4,#18=2,#41=4(漏1),#45=5,#34=3 → **新容器GT240**；0097按no-label partial（hard25改partial/spill/evidence二审）；快照v2.1（conflicts0,human no26/partial8/yes9,detail7,is_gold=false）；旧v2.0保留；4个CommandCode同事task66-69跑新GT重算/审计/sheet04/架构简报。

- **17:40 7条human detail补齐**：user微信逐条type/evidence已录 → human_detail_missing0；内部快照v2.2（r3；human no26/partial8/yes9, merged yes96/partial25/no26, conflicts0, detail0, is_gold=false, source auth pending）；#19=2号终局；8图bbox人工小评估：26框confirm23/reject3 → precision88.46%，GT24（含#41漏1）→recall95.83%；特选小样本非Go/非验收。

- **18:00 新GT240 reconciled**：V2 R63.75/P90.00/F1.7463/零GT0/anyhit23（桶66.7/55/66.7）；切块full+2x2 R67.08/P83.42/零GT0/桶57.1/51.7/74.2；full+3x3 R77.50/P82.30/F1.7983/零GT1/桶57.1/53.3/89.3；COCO-s640 R49.17/P99.16/零GT0；多尺度640+960+1280 R64.17/P95.65/零GT0但4-10桶36.7<50；旧GT241数作废。仍post-hoc dev/无bbox GT/非验收；V2/切块容器三门槛过、热源/validity/独立test未过。

- **18:20 4天加强批准+sheet04**：#25 GT2→7；#37/#22一致；#36 pending（1是漏0 vs旧GT7）；GT合计245 pending#36；用户批准6步4天无人值守目标；8/8 super swarm任务70-77运行（对象GT/GT245重算、人工框监督微调、A4 FP策略、双路异步、sheet05、热源表、自主影子pipeline、数据侦察）。

- **18:24 #36漏6终局**：GT7一致；A3 GT=245；12图bbox：40提案→确认36/拒4，precision90.0%；GT51→recall70.59%（漏15计FN；特选难例非验收）。

- **18:50 热源人工表**：8热源正例/GT10/active#08#43；11候选(非GT)发用户，等人工热源框/active；热源专项训练前置。

- **18:55 微调pilot负结果**：val人类框20/4图；COCO-s基线mAP50.8942/P.923/R.60；human-only学生P2.76/R70/mAP50.0499(FP493重度过检)；human+pseudo学生mAP50.5441仍低；不采用不改默认；需更多标注。

- **19:05 object GT v1+GT245**：12图40提案→确认36/拒4，missing15，GT51；precision90.0%/recall70.59%；GT245：V2 P92.94/R64.49/F1.7614；切块full+2x2 F1.7443；full+3x3 R76.73/F1.7983；COCO-s640 R48.16；ms R63.67/P96.89；非独立/无bbox IoU/非验收。

- **19:10 双路异步原型**：3真视频快路10.04FPS/0丢帧（并发p50 57–59ms，+8–16ms）；慢路每1s+场景变化21/21完成、覆盖100%、p50319–335ms；burst丢25 latest-wins；timeout21/21回退；证据119条；原型/非默认/无accuracy/非验收。

- **19:05 数据侦察**：本地90类数据在D:\XHHinfo\datasets\lab-yolo\unified_v*；v13 heat_core仅260框/195图（alcohol_lamp218，无flame）；ChemEq25有3055框被弃可回加（alcohol_lamp+133）；ISFire-4 CC BY4.0 157MB 7370图11010框可下；rabahdev零样本不可靠；Roboflow被挡；Top5行动见data_scout_r743.md。已开task83热源专项训练pilot。

- **19:15 自主影子pipeline**：43 tests passed；回放48帧 auto13/human27/abstain3/none5；候选52；confirmed0/违规0/errors0；2帧auto+abstention待策略；shadow-only/非默认/非验收。

- **19:25 V2×切块融合**：GT245零GT0最佳 V2+tiles3x3(tile_only,iou.4,cut.3) 194/27/51 P87.78/R79.18/F1.8326 Go3PASS; 最高F1 full>tiles3x3>V2(.4,all) 206/42/39 P83.06/R84.08/F1.8357零GT1；R≥70&P≥90&零GT0未达；post-hoc/场景计数/非验收；task85固化+稳健性。

- **19:15 A4 FP门控**：R1 reagent_label非空：normal30候选帧22→14(−8)、槽28→19；Pos-A4帧4/4槽7/7hit3/4与Pos-shadow3/4槽3/3hit1/4不变；R1+C_cap1→14帧14槽；门控建议预注册shadow-only，小样本非验收。
- **19:15 sheet06**：13框(#17≈6/GT10,#05 3,#06 2,#12 2 unknown)；已审发用户。

- **19:30 7风险矩阵**：均无端到端miss<10%证据/无盲金标/无一类可自动；容器融合最优零GT0 R79.18/P87.78/F1.8326 but 769组合dev过拟合风险；热源P0第一；A4 R1候选门22→14帧但需独立预注册；P0热源框+对象框扩样+双路账本，P1 A4 FP/其他风险，P2 blind授权。task88回滚审计已建。

- **19:35 对象IoU评估**：GT36确认框；V2循环上限AP50.9685/P90/R100；非V2最佳ms640+960 F1.712/P91.3/R58.3/AP.575；ms640+960+1280 AP.577；tiled full+2x2 TP24/R66.7/P60/AP.493；COCO-s640 P90.9/R55.6/AP.544（2FP都命中拒绝框）；11/36框12法全漏；missing15无坐标R@51非V2最高47.1%；tiny/非独立/非验收。task89定位missing候选已建/spawn。

- **19:45 微调第二轮negative**：切块教师伪框+human，val20框；A best mAP50.5719/P.2917/R.70/F1.4118/FP34 vs COCO-s基线.8942/P.923/R.60/FP1；仍不采用不改默认；auto忽略lr0→A/B同配置AdamW.002，非lr对比。

- **19:35 融合稳健性/回滚审计**：融合池37图221框 TP194/27/51 P87.78/R79.18/F1.8326/zeroGT0；bootstrap F1 CI[.7506,.8896]；对V2 ΔR显著+/ΔF1不显著；仅下一轮候选池非验收。回滚：工作树1974passed/2skip/2xf；clean1973/3skip/2xf；旧commit可回滚；3份fusion报告有真实内容变动待核。

- **19:40 PPE pilot HOLD**：HB1204 CC BY4.0 3086图/24885框/11类/0坏标签；增强兄弟跨split泄漏已按源stem分组；训练被DSH崩溃中断；部分sub16模型mAP50.0201/P.034→极低；非EHS/非验收/不改默认。heat训练被中断仅数据准备；5替身恢复其余。

- **20:05 恢复批**：热源录入工具57tests；missing定位11候选仅#41/#37各1独立、#36 0、#22 9重复→13/15无独立候选；热源pilot中断无有效检测器（1epoch bench喷框假象TP10但FP12890/2652,F1.0015/.0075；数据/泄漏准备OK）；7类风险定义提案0/7可自动、7条用户拍板。

- **20:10 ISFire预备**：实测minimal 5004图/7511框（非描述7370/11010）；4类火/烟，CC BY4.0；split3094/1262/648；未训练。**runbook**：当前仅Phase0 shadow；canary需补证据/演练；Phase2 0/7类合格。

- **20:20 sheet07**：V2f融合#26(11/GT5≈),#16(17/12),#24(17/12),#03(17/16)=62框(52V2+10tile-only)；8新建全在V2框内→非10新对象；未发用户。**Kimi K3.1 Pro视觉复核**已被用户授权：3任务bbox05/06、热源8图、missing15；AI复核非人工金标。

- **20:30 用户7条口径**：1A+006正常+可调；2A+柜内清晰无标瓶算；3B+15s；4B+试剂柜食品→reagent_management；5A；6A+胀袋→container_bulging；7A；全用户可调。R1 reagent_label_nonempty与2A冲突→deprecated/改v2；task97 policy profile。**Kimi热源复核**：逐图总数=GT10；6真热源未被旧候选；#08 active unclear vs GT true；#43左烘箱/右工位yes左工位unclear；AI非金标。

- **20:45 Kimi bbox复核**：87框/12图/original read；#32/#40/#01/#39/#17 AI匹配旧GT→confirmations ai_reviewed；#05/#06/#12/#26/#16/#24/#03低置信/歧义不改GT。**A4预注册addendum**：R1与2A冲突→DEPRECATED/redesign v2；dry-run历史 NOT_VALIDATED；task91完成。

- **20:50 Kimi热源bbox弱标签**：8图10热源原图bbox（含#08[52,67,203,228] high active unclear;#43三源H1/H2/H3；#35 low）；AI弱标签非人工GT；不改CSV/不训练；可用于热源对象级评测（防A3评测泄漏）。XQC-SWARM经查为3.8KB prompt技能包（1commit/无license/非框架）不建议作底座。

- **20:45 risk policy profile**：config+loader/override/validation+tests 73 passed；7类user_editable；006 normal；2A近看/远距规则；3B active15s(0–300可调)；4B试剂柜食品→reagent_management；6A胀袋→container_bulging；R1 deprecated_rules；hash b3a9d448...；尚未接线/非验收。

- **21:00 Kimi 45图7风险复核**：45/45×7=315判定；yes19项/17图（PPE1/reagent8/heat5/food3/spill0/pkg0/bulging2）；active yes5/unclear6/no34；发现#10/#33/#34通电active与A3 active=false不符、#04/#20热源线索；#21/#44纯阻挡建议新增类别；AI复核非gold/非验收。

- **21:05 Kimi normal30口径复核**：22候选帧→真风险4(006,035,044,046)/误报12/人审6；槽yes4/no17/unclear7；4真风险与原normal_confirmed冲突→不覆盖，待裁决；推荐v2近景标签/远距人审/教学展示排除/PPE三件套/spill AND/禁用纯置信门；AI非gold/非验收。

- **21:25 热源第二轮negative**：内部val mAP50 max.846但A3 conf≥.10全零预测；低阈值.01 TP6/10却FP85/zeroheatFP22图；无工作点；不采用。**policy gate**：src/risk_policy_gate.py+tests 57 passed；7类可调/shadow-only/confirmed0/fail-closed；5A歧义单条件→human；非验收。

- **21:45 AI风险标签v1**：45图结构化（Kimi AI非金标）；yes19/active yes5 unclear6 no34；建议复核active差异#08/#10/#33/#34、#04/#20热源线索、#21/#44纯阻挡、#27/#29变形；不改CSV/gold。

- **21:50 GT243+objGTv2**：17图58提案→接受53/拒4/重复1/missing32/GT85；P92.98%(剔重)/R62.35%；GT243场景：V2 P92.94/R65.02/F1.7651；full+3x3 R77.37/F1.8017；2x2+3x3 R78.60；COCO-s640 R48.56；fused extra R79.84/F1.8362(extra)；门槛集合不变；旧GT245/241作废。**policy gate A4**：normal30 28槽→4 risk/8 human/16 suppressed；与Kimi 22候选帧一致20/22；pos_a4 7槽0 risk/6human→过保守；非验收。

- **22:00 Kimi human12 missing bbox**：13框=8high/4med/1low，3 unclear；#41 M1 unclear软包装；#37 M1/M2 yes high+M3/M4 unclear；#36 4大壶high/yes（5只壶强）；#22 4后排队med/high yes；AI弱标签非人工GT/非bbox验收，不改GT。

- **22:05 Kimi5 missing bbox**：19框 high5/med7/low7；容器yes12/unclear7；#32 M1 high/yes；#40两框low/unclear；#01 4yes/2unclear；#39 4yes/1unclear；#17 3yes/2unclear；两路32missing均有AI估计，但弱标签/多unclear，非人工GT；不改GT。

- **22:15 热活动15s状态机**：src/heat_activity_state.py+tests 17 passed；3B active含刚熄≤15s、>15s inactive、重激活重置、unknown/时间倒退fail-closed；policy窗口15可调30实测；to_gate_fields与policy gate集成(余热→risk/超窗→suppressed/unknown→human)；单轨shadow非验收。

- **22:15 回归审计**：工作树2178passed/2skip/2xf；clean2177/3skip/2xf；新增247tests全过；回滚/旧commit/快照保留；快照SHA在clean checkout 12/16因CRLF/LF不匹配→需canonical v2.4或ERRATA。tests pass≠验收。

- **22:35 Kimi结构化A4字段**：20槽/15帧；risk2/human9/no_risk9；93字段全证据、13null；Lead重放gate 20/20一致，pos_a4 1risk/4human/2no_risk；结构化证据解决映射瓶颈但pos_a4仅1/4自动risk、纯阻挡仍human；非gold/非验收。

- **00:35 对象GT v3 AI弱框**：17图53确认+32 AI估计missing=85；AI high13/med11/low8；yes22/unclear10；10个需复核；35个IoU>0.05重叠对；仅弱监督/非人工GT/非验收；v2/CSV未改。

- **00:45 blind_v2 Kimi A/B**：A 35图 yes4/partial10/no21；B 35图 yes5/partial17/no13；合计yes9/partial27/no34，与provisional一致14/70(20%)→provisional模型标签偏松，不可当gold；AI非人工/非验收/未改snapshot；C 28/34进行中。

- **00:40 blind_v2 canonical快照r5**：147行LF版本语义=r4；SHA6/6主+clean均通过；旧r4 clean 1/4（CRLF问题复现）；旧快照未改；仍non-gold/授权pending/非验收。

- **00:55 blind_v2 104合并**：Kimi yes12/partial43/no49；provisional yes87→Kimi yes11/partial35/no41；一致19/104(18.3%)；临时模型标签极松不可当gold；Kimi yes类型reagent8/food2/heat1/spill1；非人工/非验收/未改snapshot。

- **00:45 orchestrator v2**：src/autonomous_risk_orchestrator.py+tests 43 passed；接policy gate+15s热状态+防抖告警候选+人审队列+哈希链账本；结构化输入/非默认/不自动确认/非验收；相关批233 passed。快照r5提交后clean复验6/6。

- **00:55 normal30结构化字段**：28槽/22帧 risk4/human7/no17（帧risk4/human6/no12）；null16；r747一致28/28；gate重放28/28 0 mismatch；046=illegible非blank仍risk；035戴手套缺白大褂/护目镜；4冲突不覆盖用户标签；48槽结构化证据齐。

- **01:05 orchestrator回放**：48槽/37帧；槽risk6/human16/suppressed26=参考48/48；帧同优先级37/37；保守混合帧落human（any-risk参考dev2/变1，normal4→3）；queue16/alerts0/ledger37 verify True；非验收。**riskbbox**：19/19 findings、45对象（PPE1/reagent24/heat14/food4/bulging2），AI弱标签非人工GT，5 overlay。

- **01:10 blind_v2 AI候选快照r6**：147行×44列；原r5 28列不变；human43原样；Kimi AI104 yes12/partial43/no49；merged_v6 yes21/partial51/no75；冲突85/104；全flags False/源授权147pending/非gold/非验收/不改r5。

- **01:15 容器pilot v3**：train human12 36框/val Kimi5 17框；11 epochs 22.6s低内存；mAP50 .3473/P.1121/R.5882（高召回低精确）；诊断负结果不采用；非独立/非人工GT/非验收。

- **01:20 Kimi partial二轮**：43→yes5/partial9/no29；104最终AI yes17/partial9/no78；非gold/非验收/不改r6。**orchestrator**44 tests。**回归r752**：工作树2222/2skip/2xf、clean2220/3skip/2xf；r6/r5/旧快照SHA全过；回滚/回放通过；tests≠验收。

- **01:25 UPC21 Kimi审计**：yes6/partial2/no13；仅reagent8（6yes+2partial）；out-of-scope杂物8/线缆7/物料桶6/插排5/通道阻挡3等；7类口径未覆盖大量通用EHS隐患；AI非gold；文件名非标签。

- **01:30 AI二轮快照r7**：147×62；r6原44列不变；final AI yes17/partial9/no78；merged_v7 yes26/partial17/no104；flags false/源授权pending/非gold；r6/r5未改。**回归刷新**：工作树2222/2skip/2xf、clean2221/3skip/2xf；回放/回滚/SHA全过；tests≠验收。

- **01:40 commons未审30**：均匀抽30张，yes1(commons_312 PPE缺白大褂)/partial0/no29；out-of-scope线缆1/杂物1；AI非gold/非验收；commons正样本稀少。

- **01:50 UPC21对象bbox**：177容器+6热源=183；high47/med101/low35；yes105/unclear78；热源05/06/10/13；AI弱标签非人工GT/非验收；可扩弱监督池但多unclear。

- **01:55 容器pilot v4**：human12+UPC21 AI弱框100（32图136框）→val Kimi5；mAP50 .2216/P.4806/R.2941；vs v3 .3473/P.1121/R.5882：mAP更低、P↑R↓；诊断负/混合不采用；非验收。

- **02:00 低置信missing框二轮**：10框 keep1/adjust1/remove6/uncertain2；AI提示missing32中6个可能过计→若采纳missing26/框79；#17 M1调整med/yes；不自动改GT/CSV/v3；非人工/非验收。

- **02:10 Kimi盲审vs human43**：状态一致26/43=60.5%，κ=.21；human yes9→Kimi yes3/no6；human yes含5条other不在7类；7类内human yes仅4条Kimi中2（漏heat0107/spill0118）；Kimi在human no/partial多报reagent3条；→Kimi不能替代人工gold，仅AI复核/初筛；不改human/gold。

- **02:15 仲裁表**：17分歧 P1 human_yes↔Kimi_no 6（7类内2+other4）/P2 no↔yes2/P3 partial9；FOCUS0011；Kimi多报reagent3、漏heat/spill各1；仅列证据不改标签；待人工仲裁。

- **02:20 双路soak36s×3**：8 runs快路10.01–10.015FPS/0drop；normal slow61/61覆盖100% p50~297–305ms；burst 180→122+58superseded覆盖67.8%、fast无退化；timeout 61全超时+回退覆盖0、fast保持；原型/非验收/非24h。

- **02:45 告警升级原型**：src/alert_escalation.py+tests 13 passed；去重/30s提醒/120s升级/ack/resolve/mock sender/审计链/时钟fail-closed；mock非真实送达/无真实值班/SLA未验证/未接默认。

- **02:50 证据账本持久化**：src/shadow_evidence_store.py+tests 13 passed；JSONL账本/队列/事件/审计、幂等、tamper、torn tail隔离、rollback备份；人工状态仅记录不自动确认；本地单写者非验收。

- **02:50 全量回归**：2248 passed/2 skip/2 xfail；新alert/store无回归。

- **03:00 shadow e2e回放**：4帧risk3+human1→alert(ALERT-0001)提醒/升级→ack/resolve；store持久化4条/queue1→closed；新实例verify、audit、rollback全部通过；mock/合成重复/非验收。

- **02:45 全量回归**：2252 passed/2 skip/2 xfail；e2e闭环4 tests通过。

- **03:05 r760收口**：clean@beb613c 2251 passed/3skip/2xf；r5/r6/r7 SHA6/6；progress_scorecard_r760（六步~48%，硬验收~20–25%）；NO-GO。

- **03:20 用户r761决定**：pure_obstruction观察不计risk；扩7扩展类杂物除外；normal30四帧按新口径risk；blind_v2走Kimi事实+3模型共识金标流程；用户愿人工确认10框；goal resumed；3裁判+3本地任务运行中。

- **03:20 10框确认图**：A1–A10单张PNG已发用户；2000×3680；PNG无AI建议；映射/裁剪/框位校验通过；等用户回复后新版本记录。

- **03:30 扩展口径r761**：extended_hazards_r761.json+src+109 tests；7扩展风险类+pure_obstruction不计risk+clutter excluded；核心7类无回归；非默认/独立shadow gate。

- **03:35 normal30 r761**：006/035/044/046改risk；valid28 TP4/FP12/human6/TN6；A4候选P4/22=18.18%或4/16=25%、R4/4、auto覆盖14.29%；旧normal历史保留；非验收。

- **03:45 共识金标快照r761**：147行×39；gold_label True145（human43+共识102）/False2（0091,0142人审）；共识 no73/yes15/partial14；is_gold=false/source auth147pending/非验收；r5/r6/r7未改。

- **03:45 全量回归**：2361 passed/2 skip/2 xfail；r761扩展口径等无回归。

- **03:55 clean验证**：2360 passed/3skip/2xf；r5/r6/r7/r761 SHA6/6。

- **04:00 扩展口径套UPC21**：22次扩展风险观察/12图；pure obstruction3观察不计risk；杂物8排除；unmapped0；非验收。

- **04:05 r764用户低置信框裁定**：keep A3(#37)/A6(#01)；remove8；A3容器GT243→235；对象GT v4=55确认+22AI=77；旧243/85/v3保留；非验收。

- **04:20 GT235**：tiled full+3x3 P83.19/R80.00/F1.8156核心最优；V2 157/13/78 P92.35/R66.81；ms P96.89/R66.38；COCO-s640 R50.21；fused extra F1.8465；无独立test/非验收；wakeup_requests_r765已备。

- **04:30 pilot v5**：train37/val18；mAP50 .3513/P.127/R.6111；vs v3微升；非独立非验收不采用。

- **05:35 r766/r767**：Batch B 15留7删→GT228、对象GT v5=70全确认（AI未复核0）；热源9（T9+T10合并，#43 2；active未再确认）；GT228核心F1 .8238/V2 R68.86；H1 partial试剂/H2 no→gold_label147/147（human45+共识102）；内部评测可用/source auth pending；NO-GO。

- **05:55 扩展池r766**：605唯一开放许可未用真实EHS候选（lab339/incident118/risk148；PD/CC/CC0；与已用重叠0）；未标注非独立test；下一步AI筛+holdout。

- **06:05 pilot v6**：train45/val25；mAP50 .306/mAP50-95 .1863/P.077/R.577；不采用非验收。

- **06:20 扩展池Kimi首筛**：199图；core7 yes17/partial6；扩展观察24图；阳性23待共识；非gold。

- **06:30 扩展共识**：23阳性→21金标候选（yes4/partial11/no6；in-scope7、out-of-scope14）+2人审（risk_066,risk_104）；AI共识非人工gold；独立test in-scope种子仅7，不够。

- **07:05 batch2首筛**：393图（+37 topup）；yes17/partial33/no343；累计筛592/605、阳性73；扩展观察24+?；下一步50阳性共识。

- **07:30 batch2共识部分**：gold2（commons_101,167 in-scope）、人审2（095,112）、pending46（rate limit）；累计in-scope gold9；batch2 pending非gold。

- **08:00 r771总账**：扩展gold68（in-scope47=yes19/partial25/no3；out-of-scope21）；人审5；pending0；独立test种子47+5；仍非随机/非验收；NO-GO。

- **08:20 r772**：605/605筛完（阳性74）；holdout冻结53（47 gold+5人审+1pending；禁止训练）；gold68 in-scope47；非验收。

- **08:50 holdout r773**：发现6张dev重叠→移出；干净47=42gold+4人审+1pending；hash/id重叠0；非验收。

- **13:00 r773**：Q1–Q6全no；PPE默认豁免+GUI高危开关（policy25 tests/GUI3 tests）；扩展gold74（in-scope53：yes4/partial20/no29）；holdout r774=47标签完整（yes4/partial18/no25；仅热源3/试剂20）；仍非验收。

- **14:10 A4 r773**：PPE豁免后 normal30参考risk3；TP3/FP13/人审6/TN6；P13.64%（剔人审18.75%），R100%；A4 FP未解略降。

- **15:05 r776**：Kimi Code采到spill/packaging候选10（首筛partial6/no4）；food/bulging仍0；gold0。

- **17:40 r779**：holdout r777=53支持度：试剂20/热源3/spill1/packaging2/food0/bulging0；无独立bbox→mAP仍无；NO-GO。
