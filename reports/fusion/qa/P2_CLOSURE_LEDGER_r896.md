# P2_CLOSURE_LEDGER_r896 — 原 334 条 P2 的最终处置

生成：lead，2026-12-22 03:5x（Asia/Shanghai）。依据 `p2_status_*.json`，id 统一去掉 R896- 前缀后按 fixed > already_fixed > wontfix > handoff 取最终状态。

**合计：334 条：fixed 305 / already_fixed 21 / wontfix 8 / handoff 0 / missing 0。**

说明：fixed=本轮或后续 handoff 实际改代码并通过红→绿/相关测试；already_fixed=前轮已修、本轮复核；wontfix=经核为既定设计契约、不是 bug（未强改）。没有未处置 handoff。

## wontfix 8 条（经核为既定设计/非缺陷）

- `BF-01` — 不改。深入核对发现 fuse_wbf docstring 明确写「n_boxes counts every member box (same convention as r813)」，现有 anchor 测试锁定 AP50=0.7411±1e-4。试改 distinct-source 后 AP50=.7433、该既有测试失败；换口径等于改已冻结 r813 评分契约，需 accuracy owner 重新冻结，不能在本轮「不追准确率」静默改断言。已回退代码，改成显式 legacy 约定测试。
- `TR-03` — 不改。现有契约就是把全局 min_confidence 当 tracker 前硬下限（tests/test_tracking.py::test_unconfigured_classes_and_low_confidence_are_filtered_before_tracker 明确断言 .4 行不进 tracker）；试把 prefilter 降到启用规则最小阈值会改坏该既有断言。规则级只能提高门槛，不是降低 override。已回退代码，新增 legacy 守卫测试，建议日后文档明确「effective threshold=max(global, rule)」。
- `R896-MD-08` — wontfix（有意 fail-fast，不改行为）。Dispatcher.max_attempts 的既有文档/契约就是候选数预算而非单后端重试次数（src/model_dispatcher_r880.py:861-870）；llm.py 内置重试在 _tune_client 被关闭是为了不原地等 timeout，单候选直接 human_review 是安全默认。已改 _tune_client 误导性注释（:332），明确“不做同后端重试/退避”；未加退避，避免改变 429/超时语义与既有测试。
- `R896-POLICY-05` — 非缺陷/按文档设计：reports/fusion/risk_policy_profile_r746.md:60 明确写“param_sources / default_assumption_notes 记录的是初始 profile 的来源；覆盖后用 user_modified、revision、updated_by、updated_at 标识已被用户改过，不重写来源标注”；validate_policy 还要求 notes 键集合与 default_assumption 精确一致。因此改代码会破坏既定的“来源=初始来源”契约与现有 schema/测试。审计原文已标“疑点”；若产品希望展示覆盖后来源，应另立 per-param override history 设计（跨合同变更），本轮不动。
- `W3-EV-23` — 6 个非 Qwen adapter 是明文骨架而非伪装可用：配置全部 enabled=false，probe() 返回 unavailable('...adapter skeleton: inference not implemented')，tests/test_model_zoo.py:244 专门断言该行为。真正接入 GroundingDINO/SAM2/RF-DETR/Anomalib/Supervision/Trackers 需要各自重依赖、权重与 API 适配，本机无 torch/ultralytics，本轮禁联网/装依赖；保留为 opt-in stub 并在 probe/manifest 明示，不把‘统一多模型’当已可用能力。
- `W3-LAB-16` — 该回退是 legacy 兼容契约，不是意外：tests/test_risk_registry.py:69-71 固定 {} 与 {'risk_types':['normal']} 都返回全部 VISUAL_RISK_TYPES；旧 strategy 用 ['normal'] 表示默认，若改 fail-closed 会让这类旧配置静默关闭所有视觉风险，风险大于收益。要支持显式「全关」应另加独立开关并同步 agents/UI/评测，需产品评审，不在本次 6 文件内硬改。
- `W3-LAB-17` — 映射是有意设计：模块 docstring 明确『跟踪事件不新增风险类别，而是映射回原有视觉风险』；tracking.py 有同一张表 _RISK_TYPE_BY_EVENT，tests/test_risk_registry.py:39-50 固定两表相等且 TRACKING_RISK_TYPES 是视觉风险子集。要显示真实事件类型需新增 registry 风险类型并同步 tracking/evaluate/mainpath/UI/评测口径，超出本轮 6 文件（属产品层 handoff），不能在 risk_registry 单方面改动。
- `W3-MISC-13` — 经核 evidence_geometry 仅被 tests 与 scripts/geometry_enrichment_dev_dry_run.py 调用，是离线测量工具；无生产调用者属有意边界，不是内部可修缺陷。上线需 pipeline owner 另接（见 p2_status_audit-w3-misc.json）。


## 机器可读
- `P2_CLOSURE_LEDGER_r896.json`（334 条逐条含原 triage owner/title/final/所有 status records）
- 每 owner 原始：`p2_status_<owner>.json`、`P2_FIX_<owner>_r896.md`、`p2_tests_<owner>.txt`；总派工 `P2_TRIAGE_r896.md/.json`。
