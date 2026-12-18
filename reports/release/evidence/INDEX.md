# 证据链索引

本索引只引用既有证据，不复制或改写原始验收报告。机器可读路径、大小与 SHA256 见 `manifest.json`。

## 1. 源代码与环境

| 证据 | 证明什么 |
|---|---|
| `../release_manifest.json` | Release 打包时的 HEAD、dirty 状态、tracked diff hash、环境与文件哈希 |
| `../requirements-resolved.txt` | 当前 `.venv` 的已解析依赖快照 |
| `../environment.json` | Python、平台、关键包版本与 CUDA 状态 |
| `../../../README.md` | 项目既有运行说明与功能边界 |
| `../../../docs/REPRODUCIBILITY.md` | run manifest 与哈希口径 |

## 2. 权重与配置

| 证据 | 证明什么 |
|---|---|
| `../MODEL_WEIGHTS_SHA256.txt` | 4 个本地权重的 SHA256 |
| `../../../models/lab_items_yolo.expert_router_chemeq25.json` | ChemEq25 opt-in combined 配置 |
| `../../../models/lab_items_yolo.expert_router.json` | 默认 expert 路由 |
| `../../../configs/strategy_current.json` | 当前策略版本与 `approved=false` |

## 3. 检测器与运行时消费

| 证据 | 证明什么 |
|---|---|
| `../../chemeq25_v3/SUMMARY.md` | ChemEq25 独立 test mAP/P/R 与数据划分 |
| `../../chemeq25_v3/manifest.json` | ChemEq25 训练/评测 provenance |
| `../../chemeq25_v3/WEAK_CLASS_PLAN.md` | 仅 2 类 mAP50<0.95；补数门控条件 |
| `../../chemeq25_router_audit/REPORT.md` | router 名字表、taxonomy 桥与并集口径审计 |
| `../../chemeq25_router_audit/TAXONOMY_ACCEPTANCE.md` | 25/25 names 与 raw labels 映射、767 passed/2 xfailed |
| `../../chemeq25_risk_consumption/REPORT.md` | nessler/容量瓶/wash_bottle 安全消费口径、776 passed/2 xfailed |
| `../../chemeq25_risk_consumption/pytest_full.txt` | 最新全量回归原始日志 |
| `../../data_integrity/FINAL_REPORT.md` | 90 类 clean split 泄漏审计与剩余风险 |
| `../../combined_expert_perf_retest/REPORT.md` | 75 张 × 3 轮 CPU/CUDA 性能与回退复测 |
| `../../combined_expert_perf_retest/benchmark_cpu_combined.json` | CPU combined 性能原始结果 |
| `../../combined_expert_perf_retest/benchmark_cuda_combined.json` | CUDA combined 性能原始结果 |
| `../../combined_expert_perf_retest/fallback_cpu_missing_config.json` | CPU 缺配置回退证据 |
| `../../combined_expert_perf_retest/fallback_cpu_bad_branch_weight.json` | CPU 坏分支权重回退证据 |
| `../../combined_expert_perf_retest/fallback_cuda_missing_config.json` | CUDA 缺配置回退证据 |
| `../../combined_expert_perf_retest/fallback_cuda_bad_branch_weight.json` | CUDA 坏分支权重回退证据 |

## 4. Streaming 与事件校验

| 证据 | 证明什么 |
|---|---|
| `../../streaming/benchmark_real_yolo_realtime_fixed2/README.md` | 116 帧、9.711 FPS、p95 29.67 ms、drop 3.3%、event_count=1、PASS |
| `../../streaming/benchmark_real_yolo_realtime_fixed2/summary.json` | benchmark gates、事件明细与限制 |
| `../../streaming/benchmark_real_yolo_realtime_fixed2/video_ppe_persist.json` | 单案例原始结果 |
| `../../acceptance/ppe_realtime_final/manifest.json` | acceptance runner 的 passed manifest 与 sensor unavailable |
| `../../acceptance/ppe_realtime_final/events.json` | acceptance runner 事件输出 |
| `../../acceptance/ppe_realtime_final/evidence.jsonl` | acceptance runner 逐帧证据 |
| `../../acceptance/rollback_pointer.json` | 上一次/当前 acceptance 指针 |
| `../../acceptance/last_pass.json` | 最近一次 acceptance 通过指针 |

## 5. 真实 EHS / normal / blind_v1

| 证据 | 证明什么 |
|---|---|
| `../../risk_parallel/real_ehs_label_review_summary.md` | 45 张复核：29 图内可验证、11 背景依赖、5 不可判断；27 争议（8 high） |
| `../../risk_parallel/real_ehs_label_review.csv` | 45 张逐图复核原值 |
| `../../risk_parallel/real_ehs_label_disputes.csv` | 27 条争议清单 |
| `../../risk_parallel/real_ehs_clear_verified_final2/metrics.json` | 19 张清晰集 19 TP/7 FP/0 FN；仅小样本探针 |
| `../../risk_parallel/normal30_final2/metrics.json` | 30 张 normal，4 张误报，FPR 13.33% |
| `../../risk_parallel/real_ehs_blind_v1/metrics.json` | blind_v1 FAIL：19 张、8 FN、漏报 42.11% |
| `../../risk_parallel/real_ehs_blind_v1/metrics.md` | blind_v1 指标与逐类结果 |
| `../../risk_parallel/real_ehs_blind_v1/comparison.md` | blind_v1 对比与成本 |
| `../../risk_parallel/real_ehs_blind_v1/comparison.json` | blind_v1 机器可读对比 |
| `../../risk_parallel/real_ehs_blind_v1/multi/run_manifest.json` | blind_v1 commit/diff/权重/数据 provenance |

## 6. GUI 与协作证据

| 证据 | 证明什么 |
|---|---|
| `../images/gui_current_overview.png` | 当前 GUI 实际页面 |
| `../images/gui_current_inventory.png` | 当前试剂登记页 |
| `../images/gui_current_export.png` | 当前报告导出页 |
| `../images/legacy/` | 历史模拟模式界面，仅作功能展示 |
| `../../team_chat/task_board.md` | 一周任务板、T21 边界与阻塞项 |
| `../../team_chat/acceptance_status.md` | 详细验收裁决与证据链 |
| `snapshots/acceptance_status.20261218.md` | 打包时验收报告快照，避免后续更新改变 Release 哈希 |
| `snapshots/task_board.20261218.md` | 打包时任务板快照，避免后续更新改变 Release 哈希 |
| `../../../plugins/dsh-team-chat/` | Release 自包含插件源码；Host/Client、patch、icon、docs、locale、广播测试 |

## 7. 证据使用规则

1. 文件哈希按原始字节计算，不做文本换行或 JSON 规范化。
2. `dirty=true` 表示 Release 不是冻结构建；diff hash 不包含未跟踪文件内容。
3. 聊天室消息只证明协作过程，不替代验收原始证据。
4. 截图只证明界面状态，不证明模型准确率或整体验收通过。
5. blind_v1 已消费，禁止调参或重跑；后续只能用于 blind_v2 设计。

## 8. 证据差异记录（已解决）

- `reports/team_chat/acceptance_status.md` 的 ChemEq25 SUMMARY 行曾记录旧哈希 `891b8744...`；lead-b 已修正为实物 SHA256 `e33fe79777b0c637a6b2f6ba39db6f3ae2f17aed8421a0e93512e41005bdecd1`。
- Release 中的 `snapshots/acceptance_status.20261218.md` 已刷新为修正版，SHA256 `87517125389bf41e44e17f2131a2a7e8024a67e972bbc35b8dc32461bf5d1a99`。
