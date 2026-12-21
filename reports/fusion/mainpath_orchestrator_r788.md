# r788 端到端 mainpath 编排适配与 holdout 回放

## 1. 范围与结论

- 新增 `src/mainpath_orchestrator_r788.py`、`tests/test_mainpath_orchestrator_r788.py`；未改 UI、`app/server.py`、默认 pipeline、既有数据或配置，未 commit。
- 已接通：逐帧 VLM/detector 候选 → 标准化 → 保守优先级 → 按 `(camera_id, track_id)` 防抖 → auto candidate / 人审 / 弃权 → alert candidate → 哈希证据链 → mock 告警审计 → 可验证回滚。
- 复用既有 `EvidenceLedger`、`AlertEscalationManager`、`RecordingNotifier`；`ShadowEvidenceStore.append_run()` 可直接持久化本适配器的 run snapshot，重载校验通过。
- **候选闭环，不是自动确认，不是真实告警送达，不是精度/FPS验收。** 输出恒有 `confirmed_findings=0`、`auto_confirm=False`、`auto_confirm_allowed=False`、`wired_into_default_pipeline=False`。

## 2. 公共接口与决策口径

```python
from mainpath_orchestrator_r788 import MainpathOrchestrator, replay_holdout_r785

orch = MainpathOrchestrator(debounce_frames=2)
frame_result = orch.process_frame(frame)
run = orch.snapshot()
rollback = orch.rollback_to(0)  # inclusive；同时恢复防抖/人审队列/mock alert 状态
holdout_run = replay_holdout_r785()  # 只读 CSV，零 API
```

输入候选至少使用 `risk_type`、`status`/`prediction_status`、`auto_decision_allowed`；可选 `source`、`confidence`、`evidence`。支持既有七类 risk type。`food_or_drink`、`container_bulging` 按 r785 coverage-gap 口径禁止 auto candidate，未知类型也转人审。

帧级优先级（高到低）：

| 优先级 | 路由 | 条件与动作 |
|---|---|---|
| 1 | `human_review_required` | 任一候选 partial/uncertain、证据或类型不满足 auto、输入异常；入人审队列并清空该 track 的 auto 连击 |
| 2 | `no_candidate_with_abstention` | 无更高优先级候选且存在 abstain；入人审队列并清空连击 |
| 3 | `auto_candidate` | 候选明确 yes + auto allowed，类型非 gap，confidence 合法；只是待验证候选 |
| 4 | `no_candidate` | 干净空帧或全部 suppressed |

仅 `auto_candidate` 增加连续帧计数；达到 `debounce_frames` 后 `alert_candidate_after_debounce=True`，仅在上升沿 `alert_triggered_this_frame=True`。后续相同 track/risk 的 alert 由既有 manager 去重。告警状态仍为 `pending_human_confirmation` / manager 的 `pending_ack`，确认与解决只能由人工调用既有 ack/resolve。

## 3. 每步轨迹、证据链、审计和回滚

每帧 `trace` 固定记录八步：

1. `receive`：frame id 与原始候选数；
2. `normalize`：候选标准化数量；
3. `route_candidates`：候选路由分布；
4. `resolve_priority`：帧路由及优先级规则；
5. `debounce`：前/后连击、alert active 与上升沿；
6. `human_review`：是否入队及 queue id；
7. `alert_candidate`：风险类型与触发状态；
8. `evidence_commit`：ledger index。

证据记录包含输入 evidence 的 SHA-256、候选理由、完整 trace、防抖、人审/alert candidate 状态与延迟估计。账本沿用既有定义：

`record_hash = sha256(prev_hash + canonical_json(record))`，genesis 为 64 个 `0`。

alert manager 的独立审计链通过 `source_record_hash` 回指证据账本，形成跨链关联。`rollback_to(i)` 先验证保留前缀，拒绝篡改前缀；成功后截断账本并恢复对应 checkpoint 的防抖、人审队列和 alert manager/audit 状态，不是旧 orchestrator 那种“只截账本、不恢复运行时”的语义。

## 4. 真实 r785 预测表离线回放

数据源：`reports/fusion/vlm_mainpath_baseline_r787/predictions_r785.csv`，71 行真实已保存 VLM 预测；未读图、未调模型、未调 API。该 CSV 只有 sample id、risk types、auto flag 与 prediction status，没有置信度、bbox、逐规则事实或真实视频时间。

因此回放将每行映射到一个合成的 1 秒 tick，且**每个 sample 使用独立 track**。这避免把无关静态图片误当成同一目标的连续视频帧；故本次 holdout 回放应且实际为 0 alert。alert/debounce 路径由合成重复帧测试覆盖。

| 指标 | 结果 |
|---|---:|
| frames / ledger records | 71 / 71 |
| `auto_candidate` | 16 |
| `human_review_required` | 7 |
| `no_candidate_with_abstention` | 8 |
| `no_candidate` | 40 |
| 人审队列（human + abstain） | 15 |
| alert candidates | 0 |
| evidence / alert audit | `ok=True` / `ok=True` |
| evidence head hash | `89ee13766ab0a65e167e221b21e33222de334e26c6fc96384cc0d9c984c34f7b` |
| API calls | 0 |

代表轨迹：

| frame | 路由 | 候选/队列 |
|---|---|---|
| `commons_072` | `no_candidate` | 无候选 |
| `commons_092` | `no_candidate_with_abstention` | unknown/abstain，`mpq-0001` |
| `commons_108` | `auto_candidate` | `reagent_management` auto candidate，未确认 |
| `commons_293` | `human_review_required` | partial，`mpq-0004` |

相同输入连续回放两次，71 个 `record_hash` 与路由计数逐项一致。此结果只证明预测表驱动的确定性编排/审计接线；不能从 16 个 auto candidate 推出 precision/recall，也不能把 1 秒合成 tick 宣称为视频实测。

## 5. 延迟估计与 ≥1 FPS 快慢双路接法

本模块每步附带确定性的编排成本估计。r785 71 帧合计估计 **22.56 ms**，均值 **0.3177 ms/frame**。这是为了比较路由路径的估算值，**不是 wall-clock 测量**；排除 VLM、detector、图像 I/O、持久化与网络，不能据此声称 ≥1 FPS。

实际接入建议（由 Lead/运行时负责，当前未改 server）：

1. **快路（每帧，目标 ≥1 FPS）**：采集/跟踪 → detector/轻量规则候选 → `MainpathOrchestrator.process_frame()` → 防抖 → alert candidate。每帧总预算 1000 ms，应对 detector、I/O、账本持久化分别实测并留余量。
2. **慢路（异步）**：按采样/快路疑点触发 VLM；任务携带 `(frame_id, camera_id, track_id)` 和输入 evidence digest，不阻塞下一帧快路。有界队列与过期任务丢弃防止慢路积压。
3. **合并点**：只把截至当前帧截止时间内已就绪、ID 匹配的 VLM/detector candidates 放进同一 frame 调用本适配器。partial/abstain 按上述优先级压过 auto 并重置防抖。
4. **迟到结果**：作为带原 frame id/digest 的新审计事件重放或追加，绝不原地修改已哈希帧记录。若与快路冲突，转人审；不得补发“已确认”结论。
5. **server 最小加法（留 Lead）**：仅在隔离 replay/worker 中构造 adapter，新增独立只读 replay/snapshot 接线；不要把模块全局单例塞进现有分析请求，也不要默认写 production finding/store。

## 6. 验证

```text
.\.venv\Scripts\python.exe -m pytest tests/test_mainpath_orchestrator_r788.py -q
12 passed in 1.74s

.\.venv\Scripts\python.exe -m pytest tests/test_mainpath_orchestrator_r788.py tests/test_autonomous_risk_orchestrator.py tests/test_alert_escalation.py tests/test_shadow_evidence_store.py -q
82 passed in 0.90s

python src/mainpath_orchestrator_r788.py
n_frames=71, audit_ok=true, route_counts={human:7, abstain:8, auto:16, none:40}
```

覆盖：auto 防抖/alert 去重与跨链 hash、human/abstain 优先级、coverage-gap、畸形输入 fail-closed、输入不变、证据篡改拒绝回滚、完整运行时回滚后确定性重放、store 幂等持久化/重载、真实 71 行回放、禁止网络/模型客户端导入。

## 7. 边界

- r785 是静态图预测表，不是逐帧视频；无真实时序、bbox 或 rule-ready facts，回放不验证检测/规则准确率。
- mock notifier 不发送微信/网络/on-call；提醒、升级与真实值班 SLA 未测。
- 延迟是配置估计，真实 ≥1 FPS 需端到端 profiling；多线程、多实例与跨机持久化不在本适配器保证内。
- 未接 UI/server/default pipeline；未来 v2 CSV 若沿用同四列 schema 可直接复用同一离线入口。
