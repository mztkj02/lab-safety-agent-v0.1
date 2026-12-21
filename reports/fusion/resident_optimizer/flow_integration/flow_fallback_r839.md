# r839 · VLM 故障 → 本地多路 bbox 融合 → 规则 → 人审：fallback 接进 orchestrator 集成小跑

- 工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 完成时间：2026-12-21 08:38（Asia/Shanghai）
- 角色：`flow-fallback-r839`
- 写入范围（全部新文件，未 commit，未改 `app/server.py` / `ui/index.html` / `src/*` / `configs/*`）：
  - `reports/fusion/resident_optimizer/flow_integration/flow_fallback_r839.py`（脚本）
  - `reports/fusion/resident_optimizer/flow_integration/flow_fallback_r839.json`（结果）
  - `reports/fusion/resident_optimizer/flow_integration/flow_fallback_r839_ledgers.json`（4 套 ledger 原文）
  - `reports/fusion/resident_optimizer/flow_integration/flow_fallback_r839_bboxes.json`（10 帧完整融合框）
  - `reports/fusion/resident_optimizer/flow_integration/flow_fallback_r839_stdout.txt`（运行 stdout）
  - `tests/test_router_fallback_r839.py`（8 个新测试）
- 未改动：`src/model_gateway.py`、`src/bbox_fusion.py`、`src/mainpath_orchestrator_r788.py`、`src/autonomous_risk_orchestrator.py`、`configs/fusion_sources.json`、`configs/model_registry.json`（运行前后 hash 相同，检查项 `config_and_registry_unchanged_by_run=true`）。

## 0. 结论（先说结果）

**fallback 链路在集成小跑里实测通过**：同一批 10 帧，注入 `VLM unavailable`（健康探测 unreachable → `route.primary=None`）与 `VLM 429`（mock VLM 抛 429，重试 1 次仍 429）后，都真实走过：

```
model_gateway.route(risk, auto)
  -> VLM 不可用 / 429
  -> bbox_fusion.fuse_sources(本地 3 源 WBF) 出框
  -> 确定性规则门 FB-R1（bbox 无风险语义，不自动定性）
  -> 人审候选
  -> MainpathOrchestrator.process_frame -> hash-chain evidence ledger + human_review 队列
```

- **4 个场景 × 10 帧 = 40 条 ledger，全部 verify=true**（内存 `orch.verify()` 与从 JSON 重载 `verify_ledger` 均 ok；篡改第 4 条记录可被 `record_hash_mismatch` 检出）。
- **无静默丢帧**：4 个场景均 `n_frames_in=10, n_ledger_records=10, silent_drop=0`；降级场景 `no_candidate=0 / auto_candidate=0 / human_review=10`。
- **失败可传播**：`VLM 429 + 本地融合也失败` 场景 10/10 帧 `fail_closed=true`，`record.error="fallback_failed:local_fusion_unavailable"`，仍进人审队列且 ledger verify ok。
- **对照正常路径**：同 10 帧 VLM 回放得 `auto 1 / human 7 / no_candidate 2`，与 r834 的逐帧状态口径一致；故障后原来唯一 auto 的 `risk_022` 也转人审，未在人审之外自动定性。
- **本地融合耗时**（perf_counter 只包 `fuse_sources` 调用）：`vlm_429` 场景 min 0.66ms / median 0.94ms / mean 1.80ms / max 8.60ms（`commons_092`，输出 273 框）；`vlm_unavailable` 场景 median 1.03ms / max 8.59ms。10 帧合计约 18ms。**这是融合计算耗时，不是检测器推理耗时，也不是端到端/FPS。**
- **边界**：这是缓存回放 + 注入故障的候选 only 集成小跑；**未接入 mainline 运行路径，不是独立验收**。VLM 真实调用延迟未测（0 次真实网络调用）；bbox 用已落盘 pilot15 本地源预测，不是在线推理；10 帧是独立静帧/独立 track，不代表视频时序。

## 1. 接法（本小跑怎么把 fallback 接到 orchestrator）

```
对每帧 sample_id:
  registry = 真实 configs/model_registry.json 的 deepcopy，仅覆写 deepseek_vlm.last_health（注入健康/故障）
  route = model_gateway.route("risk", require_vision=True, policy="auto", registry=registry)
      正常: primary=deepseek_vlm, chain=[deepseek_vlm, local_bbox_fusion, rules, human_review]
      不可用: primary=None,          chain=[local_bbox_fusion, rules, human_review]

  正常路径: FakeVLMClient(回放 r785 union+zoom r834 行) -> candidates_from_vlm()
            -> MainpathOrchestrator.process_frame(frame)          # 原样
  故障路径: VLM 不可用 或 429(重试 max 2 attempts)
            -> fuse_local_frame(): bbox_fusion.fuse_sources(WBF, 本地 3 源)
            -> fallback_rule_stage(): FB-R1(有框, 不自动定性) / FB-R2(0 框, 弃权)
            -> candidate(prediction_status="human" 或 "abstain", auto_decision_allowed=False,
                         evidence.fallback={trigger,vlm,route,local_fusion,rule,fallback_reason})
            -> MainpathOrchestrator.process_frame(frame)          # 原样，ledger/队列/verify 不必改
  融合也失败: 用 orchestrator 自己的 _emit(..., error="fallback_failed:<code>") 记 fail-closed 人审
```

- 只用 `mainpath_orchestrator_r788` 既有 `process_frame`（失败传播用其 `_emit` + `_candidate`，未改源码）；`ledger`、`evidence_sha256`、防抖、`human_review_queue_id`、`verify()` 原样复用。
- 每帧的 route / fallback 原因写进 **候选 evidence 的 `fallback` 字段**，随 `record["candidates"][0]["evidence"]` 进 hash-chain ledger，并由 `evidence_sha256` 绑定；`flow_fallback_r839.json` 的 `scenarios.<s>.frames[]` 给出 `ledger_index` / `record_hash` / `candidate_evidence_sha256` 便于对账。
- 正常路径的 `no_candidate` 帧也保留一条 `decision=suppressed` 候选（`status=no`），因此**每帧**都有候选证据；`frame_decision` 仍为 `no_candidate`，路由计数与 r834 一致，不进人审队列。

## 2. 输入与本地 fallback 配方

### 2.1 10 帧（从 pilot15 ∩ r785 union+zoom r834 取交集）

- 风险预测：`reports/fusion/resident_optimizer/risk_recall/zoom_r833/predictions_r785_union_plus_zoom_r833.csv`（r834 retro，71 行；sha256 见 JSON `inputs`）。
- 选取：`extheat_004, extheat_013, extheat_015, extheat_016, extheat_034, risk_022, risk_049, commons_317, commons_323, commons_092`。
- 记录状态构成：**yes 1（risk_022）/ partial 7 / no 2（extheat_016, extheat_034）**；覆盖重框（commons_092）、少框（risk_022）、v3 零框（extheat_034）。
- 每帧 `timestamp_s = index`（合成 1s tick），`track_id = sample_id`（独立静帧独立 track，不满足连续帧防抖，不产生告警候选）；与 r834 回放口径一致，**不是视频连续性证据**。

### 2.2 本地多路融合配方（`bbox_fusion.fuse_sources`，WBF）

| 源 | 配置里 enabled | 本小跑使用 | weight | conf_thr | 说明 |
| --- | --- | --- | --- | --- | --- |
| `owlv2` | true | ✅ | 1.0 | 0.18 | 配置里唯一默认启用的本地 bbox 源 |
| `grounding_dino` | false | ✅（仅内存启用） | 0.5 | 0.33 | 默认 disabled，保留权重/preds；本小跑只在内存 specs 打开 |
| `coco_yolo_ens` | false | ✅（仅内存启用） | 0.4 | 0.0 | 同上 |

- 默认参数取自 `configs/fusion_sources.json`：`method=wbf, iou_thr=0.46, conf_type=max, count_norm=true, max_det=300`。
- **未写配置**：`grounding_dino`/`coco_yolo_ens` 的启用只发生在脚本内存副本里（`load_bbox_specs()` deepcopy 后 `enabled=True`），运行前后 `configs/fusion_sources.json` hash 相同。
- **API 源不进 fallback 配方**：`deepseek_vlm`、`vlm_v3`、`kimi_vlm` 在 `fusion_sources.json` 里是 `kind=api`（缓存 VLM 预测），VLM 故障时不能当本地可用源，已排除；`yolo_world` 未启用（开放词表多类）、`ctg2_yolo11s` excluded，均不用。
- 10 帧原始框数（owlv2 / grounding_dino / coco_yolo_ens）与 WBF 输出框数见 `flow_fallback_r839_bboxes.json`；最少 `risk_022` 2 框（194/300/2 原始），最多 `commons_092` 273 框（300/300/297 原始）。

## 3. 故障注入方法（无真实 VLM/网络调用）

| 场景 | 注入 | 触发路径 | 预期 |
| --- | --- | --- | --- |
| `normal` | `deepseek_vlm.last_health.status="ok"`（注入） | `route.primary=deepseek_vlm`；FakeVLM 返回 r785 union+zoom 行 | 与 r834 同口径，作为对照 |
| `vlm_unavailable` | `last_health.status="unreachable", http_status=503` | `route.primary=None`，`fallback_chain=[local_bbox_fusion, rules, human_review]`；**未发起 VLM 调用**（attempts=0） | 本地融合 → 规则 → 人审 |
| `vlm_429` | health ok；FakeVLMClient 抛 HTTP 429，重试共 2 次均 429 | `route.primary` 仍是 `deepseek_vlm`；调用边界捕获 `VLMUnavailable(code=vlm_429,http_status=429)` | 429 入证据 → fallback |
| `fallback_failure` | 429 后，本地融合阶段注入 `FallbackStageError("local_fusion_unavailable")` | `orch._emit(..., error="fallback_failed:local_fusion_unavailable")` | fail-closed 人审，error 入账 |

- `vlm_unavailable` 用 `route` 结果判断，不调 VLM；`vlm_429` 先经 `route` 拿到 primary，再在调用边界抛错（health 只检查 `/models`，真实 429 也只能在调用时发现）。
- 真实注册表 `deepseek_vlm` 的 last_health 是 `needs_key`；本小跑为构造对照注入 `ok`，**不代表真实 API 已验证**。
- 所有 429/unavailable/融合失败都是注入的；`flow_fallback_r839.json` 中 `inputs.vlm_calls`、`inputs.bbox_inference` 记录了边界。

## 4. 实测结果（同 10 帧）

### 4.1 场景对照

| 场景 | auto | human | abstain | no_candidate | ledger 条数 | silent_drop | fail_closed | 人审队列 | ledger verify |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `normal`（VLM 回放） | 1 | 7 | 0 | 2 | 10 | 0 | 0 | 7 | ✅ |
| `vlm_unavailable` | 0 | **10** | 0 | **0** | 10 | 0 | 0 | 10 | ✅ |
| `vlm_429` | 0 | **10** | 0 | **0** | 10 | 0 | 0 | 10 | ✅ |
| `fallback_failure` | 0 | **10** | 0 | **0** | 10 | 0 | **10** | 10 | ✅ |

- 正常路径 10 帧计数与 r834 的 71 帧全量（auto 10 / human 34 / no 27）按所选样本状态一致；r834 全量另有 2/31 静默漏（不属本次范围）。
- 降级场景合计 30 帧：`no_candidate=0`、`auto_candidate=0`、`human_review=30`，即 **VLM 故障时没有一帧被静默判无风险，也没有一帧被自动定性**。

### 4.2 逐帧

| sample | r834 记录 | normal | unavailable | 429 | 融合失败 | 429 n_boxes | 429 fusion ms |
| --- | --- | --- | --- | --- | --- | ---: | ---: |
| extheat_004 | partial | human | human | human | human fail-closed | 53 | 1.260 |
| extheat_013 | partial | human | human | human | human fail-closed | 25 | 0.893 |
| extheat_015 | partial | human | human | human | human fail-closed | 82 | 1.517 |
| extheat_016 | no | no_candidate | human | human | human fail-closed | 23 | 0.883 |
| extheat_034 | no | no_candidate | human | human | human fail-closed | 16 | 0.700 |
| risk_022 | yes | **auto** | human | human | human fail-closed | 2 | 0.664 |
| risk_049 | partial | human | human | human | human fail-closed | 24 | 0.877 |
| commons_317 | partial | human | human | human | human fail-closed | 64 | 1.582 |
| commons_323 | partial | human | human | human | human fail-closed | 28 | 0.982 |
| commons_092 | partial | human | human | human | human fail-closed | 273 | 8.603 |

- `normal` 的 2 个 `no_candidate` 帧仍各有一条 `decision=suppressed` 候选证据，`reasons=["upstream_no_candidate"]`，不进人审。
- `vlm_429` 每帧 `vlm_attempts=2`、`vlm_http_status=429`、`vlm_error="vlm_429"`；ledger 证据里两次 attempt 都是 `http_429`。

### 4.3 延迟（本地融合，ms）

| 场景 | n | min | median | mean | max | sum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `vlm_unavailable` fusion | 10 | 0.683 | 1.028 | 1.816 | 8.588 | 18.161 |
| `vlm_429` fusion | 10 | 0.664 | 0.938 | 1.796 | 8.603 | 17.961 |
| `vlm_429` fallback stage（fusion+rule） | 10 | 0.665 | 0.939 | 1.797 | 8.604 | 17.971 |
| `vlm_429` 整帧 wrapper（wall，含 route/evidence/orchestrator） | 10 | 1.234 | 1.755 | 2.770 | 10.939 | 27.699 |

- 规则门 `FB-R1` 耗时约 0.001–0.01ms；最大项是 `commons_092` 的 273 框 WBF（约 8.6–9.3ms）。多次重跑 max 在 8.6–12.6ms 波动（wall clock 正常噪声），量级不变。
- orchestrator 自身 `latency.estimated_ms` 是既有确定性估计（不含 VLM/detector/IO），每帧 0.36ms；**不是实测端到端**。
- **没有测到的**：真实 VLM 429 往返、重试 backoff、检测器在线推理、图片 IO、GUI/持久化。`normal` 的 VLM 是缓存回放，无真实延迟可比；`wrapper` 时间也不是 FPS。

## 5. 每帧证据与 ledger verify

### 5.1 证据位置

- ledger 原文：`flow_fallback_r839_ledgers.json` → `ledgers.<scenario>[i]`（`index/prev_hash/record/record_hash`，仍是 `EvidenceLedger` 原生格式）。
- 独立复核：

```python
import json
from autonomous_risk_orchestrator import verify_ledger
led = json.load(open("reports/fusion/resident_optimizer/flow_integration/flow_fallback_r839_ledgers.json", encoding="utf-8"))
for name, entries in led["ledgers"].items():
    v = verify_ledger(entries)
    print(name, v["ok"], v["n_records"], v["head_hash"])
```

- 每帧 route/fallback 原因（`vlm_429` 第 1 帧 `extheat_004` 的 ledger#0 实际内容，节选）：

```json
{
  "candidates": [{
    "source": "fallback_local_bbox_rules_r839", "status": "human", "decision": "human_review_required",
    "reasons": ["upstream_human"],
    "evidence": {
      "sample_id": "extheat_004", "source_mode": "fallback_bbox_rules",
      "fallback": {
        "trigger": "vlm_429",
        "vlm": {"http_status": 429, "error": "vlm_429",
                "attempts": [{"attempt": 1, "http_status": 429}, {"attempt": 2, "http_status": 429}]},
        "route": {"task": "risk", "policy": "auto", "primary": "deepseek_vlm",
                  "fallback_chain": ["deepseek_vlm", "local_bbox_fusion", "rules", "human_review"]},
        "local_fusion": {"engine": "src/bbox_fusion.py:fuse_sources", "method": "wbf", "n_sources": 3,
                         "sources": ["owlv2", "grounding_dino", "coco_yolo_ens"],
                         "weights": {"owlv2": 1.0, "grounding_dino": 0.5, "coco_yolo_ens": 0.4},
                         "raw_box_counts": {"owlv2": 300, "grounding_dino": 300, "coco_yolo_ens": 49},
                         "n_boxes": 53, "fusion_ms": 1.26, "bbox_digest": "93f0722a…",
                         "top_boxes": [{"rank": 1, "xyxy": [1.18, 828.73, 279.0, 1229.38], "conf": 0.942,
                                        "sources": ["coco_yolo_ens", "grounding_dino", "owlv2"]}]},
        "rule": {"rule_id": "FB-R1", "decision": "human_review_required", "auto_candidate": false,
                 "risk_types": [], "reason": "本地融合出框但 bbox 只有容器几何、没有风险语义；…转人审"},
        "fallback_reason": "vlm_429: VLM 不可用 -> 本地融合 3 源/53 框 (1.26ms) -> 规则 FB-R1 -> human_review_required"
      }
    },
    "evidence_sha256": "…"
  }],
  "frame_decision": "human_review_required", "human_review_queue_id": "mpq-0001",
  "fail_closed": false, "confirmed": false, "auto_confirm": false
}
```

- `evidence_sha256` = `sha256(canonical_json(evidence))`，测试逐条重算核对；篡改 evidence 会先触发 `record_hash_mismatch`（record_hash 覆盖整条 record）。
- `vlm_unavailable` 帧的 `fallback.trigger="vlm_unavailable"`、`vlm.attempts=[]`、`vlm.http_status=503`（健康探测注入值）、`vlm.error="vlm_unavailable"`；`fallback_failure` 帧在 `evidence.fallback.error` 与 `record.error` 同时有 `fallback_failed:local_fusion_unavailable`。

### 5.2 verify 数字

| ledger | 条数 | 内存 `orch.verify().ok` | 重载 `verify_ledger.ok` | head_hash（前 16） |
| --- | ---: | --- | --- | --- |
| normal | 10 | true | true | `4046ec2f1387d835` |
| vlm_unavailable | 10 | true | true | `aa6d2e92bda36a2e` |
| vlm_429 | 10 | true | true | `12a052d7980a635e` |
| fallback_failure | 10 | true | true | `c359228cd71433e3` |

- `orch.verify()` 同时校验 evidence ledger 与 `AlertEscalationManager` 审计（4 场景 alerts 都为空，`alerts.ok=true`）。
- 篡改检查：把 `vlm_429` ledger 第 4 条（index=3）的 `record.candidates[0].evidence.fallback.trigger` 改为 `tampered_for_check` → `verify_ledger` 返回 `ok=false, first_bad_index=3, errors=[{"index":3,"error":"record_hash_mismatch"}]`；未篡改原件仍 ok。
- 注意：ledger 里的 `fusion_ms` 是实测墙钟，**每次重跑 record_hash 会不同**（不是可复现哈希）；重跑后需以新生成的 ledger 文件为准。

## 6. 失败传播与无静默丢帧

- **无静默丢帧**：`n_frames_in = n_ledger_records = n_frames_out = 10`、`silent_drop=0`、ledger index 0..9 与输入帧一一对应（`echo` 检查项 `all_scenarios_one_ledger_record_per_frame`）。
- **降级不判无风险**：VLM 故障的 30 帧全部 `human_review_required`，没有 `no_candidate`，也没有自动确认（`confirmed/auto_confirm` 全 false）。
- **429 不吞错**：`vlm_429` 的 10 帧证据都带 `vlm.attempts=[429,429]`、`http_status=429`、`error=vlm_429`，不是静默降级成“正常”。
- **融合也失败**：`fallback_failure` 10 帧走 `_emit(error="fallback_failed:local_fusion_unavailable")`：`record.fail_closed=true`、`reasons=["vlm_429","fallback_stage_failed","frame_route:human_review_required"]`、`human_review_queue_id` 分配、ledger verify 仍 ok；即异常不会让帧消失或让流水线抛出未处理异常。
- 未覆盖：`process_frame` 自身对坏输入的 fail-closed 已有 r788 测试；本小跑不重复。

## 7. 测试

- 新增 `tests/test_router_fallback_r839.py`：**8 passed in 0.27s**。
  - 正常路径 r834 计数 + 每帧证据（含 no_candidate 的 suppressed 候选）；
  - VLM unavailable：route 无 primary、链以 `local_bbox_fusion` 起、10/10 人审、3 源融合出框、median 延迟存在、ledger verify；
  - VLM 429：2 次 attempt / 429 证据 / fallback / 无人审丢失；
  - fallback 失败：10 fail_closed + error 入账 + ledger verify；
  - evidence 绑定（`evidence_sha256` 重算）与 no-auto-confirm / not-wired 标记；
  - 篡改检出；交付的 ledger/结果 JSON 重载 verify；
  - 运行不改 config/registry、证据无 Bearer/apiKeyEnv。
- 相关既有测试：`tests/test_mainpath_orchestrator_r788.py` **12 passed**；`tests/test_model_gateway_r816.py` **35 passed**。
- 既有 `tests/test_bbox_fusion_r816.py` 有 **2 个与本次无关的既有失败**（r836 改 `fusion_sources.json` 后权重/AP50 锚点过期：`deepseek_vlm.weight` 现 1.5 而测试期望 1.0；`test_runtime_reproduces_r813_anchors_and_config_default` 期望 0.8451 实得 0.6858）。未改 configs/src，`config_and_registry_unchanged_by_run=true`。

复跑：

```powershell
.\.venv\Scripts\python.exe reports\fusion\resident_optimizer\flow_integration\flow_fallback_r839.py
.\.venv\Scripts\python.exe -m pytest tests\test_router_fallback_r839.py -q
```

## 8. 接进 mainline 还需哪些改动

1. **调用点（P0）**：`MainpathOrchestrator.process_frame` 只接 candidates，没有 VLM 调用/fallback 钩子；`model_gateway.route` 也只读 `last_health` 不调用模型。需要在 `app/server.py` 的分析请求入口或流式循环新增 fallback adapter（把本脚本的 `route → VLM invoke(重试/超时) → fallback_for_frame → process_frame` 搬进 `src/` 并真正调用）。本次未改 `app/server.py`（gui-refresh 在改）。
2. **VLM 调用器与 429/超时策略（P0）**：需要真实 runner 执行 `fallback_chain`：429/超时重试(退避)、触发 fallback 后更新 `last_health`/冷却，避免下一次仍把故障 VLM 当 primary；server 的 gateway 健康缓存 TTL 45s，故障后要能即时失效。
3. **本地 fallback 配方落配置（P0）**：`configs/fusion_sources.json` 当前默认启用的本地 bbox 源只有 `owlv2`（`deepseek_vlm/vlm_v3/kimi_vlm` 是 API 缓存）。需要显式 `fallback` 本地配方（owlv2+grounding_dino+coco_yolo_ens 或注册本地 endpoint，如 Ollama qwen2.5vl）并确认权重/preds 可读；否则 VLM 故障时无多路可融或只能单源。还要决定本地推理是实时跑权重还是允许缓存 preds（生产不能依赖离线缓存文件）。
4. **bbox→risk 规则适配（P1）**：`src/evidence_rules.py`、`src/risk_rules.py` 吃文本证据/结构化 facts，不吃纯 bbox；本小跑用确定性 rule gate（FB-R1/FB-R2）把 fallback 全部转人审，不自动定性。若想降低人审量，需要 bbox+事实→风险类型的规则适配器（否则保持 fail-safe 全人审）。
5. **frame 一级 fallback 字段 / 告警 UI（P1）**：目前 route/fallback 原因在 `record.candidates[0].evidence.fallback`；若要在告警/复核界面展示“因 VLM 429 降级 + 融合框”，需在 mainpath record 加一级 `fallback` 摘要（或在 server 导出时读取 evidence），并接 r827/r838 的告警生命周期/EventStore 复核（本小跑只到 `human_review_queue_id`，未接 GUI 复核）。
6. **独立验收（P0）**：本小跑是 r785 缓存回放 + 注入故障 + 独立静帧 track，**不是独立验收、不是视频连续性**；合入后需用真实 VLM（含真实 429/超时）、连续帧和独立数据重测，并补端到端延迟（VLM 往返 + 检测器 + 融合 + IO），不能引用本报告毫秒数当 FPS。
7. **与用户模型融合的已知断点联动（P1）**：`usermodel-flow-r839` 发现 G1（仅 vision 的本地模型被 `bbox_fusion` 拒绝，如 Ollama qwen2.5vl:3b）、G2（registry 停用用户模型仍以未知源 0.3 入 WBF）、G3（设置页保存的模型不入融合）；fallback 若要把用户本地模型纳入本地多源，需先修这些断点；详见 `../model_gateway/usermodel_flow_r839.md`。

## 9. 产物 / 证据文件

| 文件 | 说明 | sha256 前 16 |
| --- | --- | --- |
| `flow_fallback_r839.py` | 集成小跑脚本（可 `--no-write` 干跑） | `f6619f1a5813943e` |
| `flow_fallback_r839.json` | 结果：输入/配方/route 预览/4 场景逐帧摘要/14 个检查/篡改检查/主线缺口 | `56eb004aba5233e5` |
| `flow_fallback_r839_ledgers.json` | 4 套 ledger 原文 + heads；可独立 verify | `558a2610864b81f9` |
| `flow_fallback_r839_bboxes.json` | `vlm_429` 同配方 10 帧完整融合框、原始框数、digest、top5 | `29031c09568658ea` |
| `flow_fallback_r839_stdout.txt` | 运行 stdout 摘要 | — |
| `tests/test_router_fallback_r839.py` | 8 个新测试（通过） | `ed15d4b32fc7cf5c` |

`flow_fallback_r839.json` 的 `checks` 共 14 项全部 `ok=true`（含正常路径计数、unavailable 链、每帧一条 ledger、每帧候选证据、verify、篡改、降级零 no_candidate、零 auto、全人审、融合出框、429 重试、失败传播、配置未改）。
