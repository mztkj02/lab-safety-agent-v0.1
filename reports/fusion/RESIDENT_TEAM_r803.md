# 常驻智能体小队 · 分工与协作章程（r803，2026-12-20 23:40）

> 用户 12-20 23:35 指示：**「再开几个常驻智能体专门做各个小环节的逐步优化，再开一个专门提高各环节间的流畅程度」**。
> 每个常驻智能体是**独立定时会话**（schedule → new_once），每 2–3 小时一轮，慢跑。
> 开工前必读：`reports/fusion/RESIDENT_OPTIMIZER_r802_HANDOFF.md`（硬线/现状/待做/边界） + 本文件。

## 0. 通用纪律（每轮先看）
1. **cd** `D:\XHHinfo\projects\lab-safety-agent-v0.1`；只在这个项目里干活。
2. **只做自己那块**；不覆盖主线文件、不覆盖别的常驻智能体文件、不 commit、不 kill 别人的进程/任务、不重启服务/DSH。
3. **只允许 CommandCode 的 DeepSeek 模型**（key=env `COMMANDCODE_API_KEY`；直连 API 见 HANDOFF 第6节；注意 DSH 重启后新 key 才生效）。不要用 Qwen/MiniMax/Gemini 等。
4. **测试集红线**：pilot15 的 82.44% 是探索性（权重在同 pilot 上选）；56 张（r786 AI 框）是独立确认集，**这一遍只看不调**；用过的集不能再叫盲测。没有独立证据不许写「达标/验收通过」。
5. **不要重复主线**：先看 `reports/fusion/` 最近修改的文件与 `reports/fusion/night_shift_state.json` 的 open_threads；如发现你准备做的事主线正在做，换一件或另起文件名并注明。
6. **新产出放自己目录**：`reports/fusion/resident_optimizer/<area>/`；每个 Area 自己维护 `STATUS.md`（最近一次做了什么/数字/下一步/阻塞）。
7. **小步**：每轮只挑 **1 件**最值得的事，做到可验证的数字或产物，写 3–8 行报告就收工；别写长报告 churn。
8. **失败就如实记**：数字不好看也写；不注水。
9. 改共享代码时：把补丁/新文件放自己目录，在 `STATUS.md` 写清「建议主线合入」；不要直接改 `app/server.py`、`src/`、`ui/`、`configs/`、`versions/`、`rules/` 等主线文件（除非本轮明确就是该 area 的职责且只是加新文件）。
10. 发现阻塞/需要用户裁决：写进自己 `STATUS.md` 的 Blocked 段，并在报告里说明；不要发微信打扰用户。

## 1. 七个常驻岗位（area）
| area | 标题 | 负责的小环节 | 产出目录 |
|---|---|---|---|
| `bbox-detect` | 常驻·容器/热源检测精度 | VLM 标框 ensemble、容器召回/小目标、bbox 评测 | `resident_optimizer/bbox_detect/` |
| `risk-recall` | 常驻·风险漏报 | DS v2 漏报 38.7%→<10%（reagent 10漏）、prompt v3、二次复核 | `resident_optimizer/risk_recall/` |
| `fp-gate` | 常驻·误报与确认门 | 阴性自动误报 45%、auto 候选精确率、确认门/规则/人审分流 | `resident_optimizer/fp_gate/` |
| `throughput` | 常驻·吞吐与流式 | ≥1 FPS 真实测量、VLM 延迟(2–3s)、并行/裁剪/两阶段 | `resident_optimizer/throughput/` |
| `evidence-audit` | 常驻·证据链/复核/回滚/GUI | replay、ledger、rollback、reviewloop、GUI 回归 | `resident_optimizer/evidence_audit/` |
| `data-license` | 常驻·数据/测试集/许可 | fresh test r801、56/71 确认叠图、许可清理、GT 质量 | `resident_optimizer/data_license/` |
| `flow-integration` | 常驻·环节间流畅度 | 端到端一条链：VLM→bbox→规则→人审→告警→证据；接口契约、handoff、状态一致性、失败传播、缺口监测 | `resident_optimizer/flow_integration/` |

## 2. 各 area 的起点与第一轮可做的
### bbox-detect（00:20 起）
- 现状：pilot15 探索性 82.44%（容器 69.23/热源 95.65）；**56 张独立确认** 4 路 23:34 因 CommandCode 429 中断（`reports/fusion/vlm_bbox_expand56_r800/` 只有 roster 与一个 913B 的 `v3_part3b.json`——要先看它是不是半成品）。
- 第一轮：CommandCode 重启后把 56 张 v3 容器标注补跑完（可用 `deepseek/deepseek-v4.1-flash-ultrafast` 直连 API 或 commandcode flash；**增量写、每1–2张落盘**），跑 `scripts/eval_vlm_bbox_expand56_r800.py` 得独立确认 AP50；或分析 pilot15 18 个容器漏框（commons_092 细试管等）提召回办法。
- 关键文件：`reports/fusion/vlm_bbox_pilot15_r798/`、`scripts/eval_vlm_bbox_ensemble_r799.py`、`reports/fusion/vlm_bbox_expand56_r800/`、`scripts/eval_vlm_bbox_expand56_r800.py`。

### risk-recall（00:35 起）
- 现状：DS v2 保守漏报 12/31=38.7%（reagent 10、heat1、spill1、packaging1）；阴性自动误报 18/40=45%；`risk_miss_analysis_r801` 被 429 打断（看有没有产物）。
- 第一轮：逐条看 12 个漏（`vlm_mainpath_v2_r788/ds_part*_predictions_v2.json` + `ds_score_r785.json` + gold manifest），归纳漏因（尤其 reagent：是否 prompt 判据过严/未把无标签当partial/证据不足 abstain）；写 prompt v3 草案，**预注册后**在 r785 上盲评复测（`scripts/score_vlm_v2_ds_r792.py` 可改）；目标保守漏报 <10%。
- 关键文件：`reports/fusion/vlm_mainpath_v2_r788/`、`reports/fusion/vlm_mainpath_baseline_r787/analysis_r787.md`、`data/real_ehs_independent_holdout_r785/manifest.json`。

### fp-gate（00:50 起）
- 现状：DS v2 阴性自动误报 18/40（reagent 11、heat 6、spill 7、packaging 2）；auto 候选 12 个里 9 阳性（75%）。
- 第一轮：对 18 个 FP 与 12 个 TP 的 auto 决策做对照，设计**确认门/二次证据校验**（如要求明确违规证据词、per-type 条件、置信阈值、不确定→human），用 r785 重放报「保留 TP/杀掉 FP」；不得牺牲漏报指标。
- 关键文件：`reports/fusion/vlm_mainpath_v2_r788/`、`reports/fusion/e2e_replay_dsv2_r799.*`、`src/mainpath_orchestrator_r788.py`（只读）。

### throughput（01:20 起，每3h）
- 第一轮：实测真实链路延迟（VLM 直接 API 2–3s/张、agent 多轮更慢）；量出当前 FPS；给 ≥1FPS 方案（并行调用、图片压缩/裁剪、级联：小检测器先筛+ VLM 复核、缓存），用 **真实测量** 而不是估算；产出 `throughput_report.md` + 脚本。
- 关键文件：`scripts/`、`reports/fusion/e2e_replay_dsv2_r799.*`、`src/mainpath_orchestrator_r788.py`。

### evidence-audit（01:35 起，每3h）
- 第一轮：重跑 `tests/test_selfevo_api_r791.py` 等 + 用临时副本做多帧 replay：防抖触发告警（同 track 连续 2 帧 auto）、ledger 链、rollback；检查 `gui_verify_r799.md` 遗留低优项（v0.13 徽标「历史版本」等）。只读/临时副本，不许 POST 活服务。
- 关键文件：`src/mainpath_orchestrator_r788.py`、`src/evolution*.py`、`app/server.py`、`reports/fusion/gui_verify_r799.md`。

### data-license（02:05 起，每3h）
- 第一轮：看 `fresh-testset-scout-r801` 有没有产物（被 429 打断，`data/real_ehs_fresh_test_r801/`）；补做新鲜未用过测试集（Wikimedia CC/PD，排除所有已有 sha）；准备 56 张 GT 叠图（用户确认用，`independent_bbox_expand_r786` 已有 overlays/sheets）；许可：r785 里 15 张 PD 推定/无明示的清单与替换建议。
- 关键文件：`data/real_ehs_expansion_r795/heat2/`（下载脚本思路）、`reports/fusion/independent_bbox_expand_r786/`、`data/real_ehs_independent_holdout_r785/manifest.json`。

### flow-integration（00:45 起，每2h）—— 专门「提高各环节间的流畅程度」
- 目标：让 `VLM风险判定 → bbox检测 → 规则/政策 → 复核/人审 → 告警/防抖 → 证据账本/回滚 → GUI展示` 这条链**真正一条道跑通、状态一致、失败可传播、没有手工断点**。
- 第一轮：读各模块与 `e2e_replay_dsv2_r799.md`，画/写当前链路图与断点清单（哪些环节还是离线/手工/stub：bbox 只评测未接入、orchestrator 未接 server、notifier mock、reviewloop 与事件库衔接…）；挑**一个**最小断点修通或给可执行补丁/脚本（放自己目录），做一次端到端真实小跑（比如 5–10 张图：VLM→bbox→decision→ledger→GUI/报告），报耗时、卡点、下一步。维护 `reports/fusion/resident_optimizer/FLOW_STATUS.md`（全队总览：各 area 最近状态）。
- 关键文件：`src/mainpath_orchestrator_r788.py`、`src/human_review_loop.py`、`src/self_evolution.py`、`app/server.py`、`reports/fusion/e2e_replay_dsv2_r799.md`、`reports/fusion/vlm_mainpath_v2_r788/`、`reports/fusion/vlm_bbox_pilot15_r798/`。

## 3. 状态总览与协作
- 每个 area 维护 `reports/fusion/resident_optimizer/<area>/STATUS.md`（10行内：本轮做了什么/数字/下一步/阻塞/需主线合入）。
- `flow-integration` 额外维护 `reports/fusion/resident_optimizer/FLOW_STATUS.md`：汇总 7 个 area 的最近状态与整链断点。
- 变更共享文件前先在自己 STATUS 留建议，不要直接改。
- 主线（lead）在 23:40 重启 DSH 让新 CommandCode key 生效；之后若 provider 仍 429，等 5h 窗口 03:53 重置或改用直连 API（key 有效：ultrafast/flash 可用）。
