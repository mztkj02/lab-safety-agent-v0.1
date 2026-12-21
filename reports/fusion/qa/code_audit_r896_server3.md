# 逐行代码审计 · r896 · app/server.py 第 3001–4500 行（audit-server-3）

- 审计员：audit-server-3（独立代码审查）
- 范围：`app/server.py` 第 **3001–4500** 行（fusion/gateway 快照与调度预览、/api/analyze、events、review-queue、evidence verify、alerts、人工复核、YOLO 纠错、feedback、promote/rollback、inventory、versions 等）。
- 方式：用 `read` 工具**按行号顺序**通读 3001–3300、3301–3600、3601–3900、3901–4200、4201–4500（共 **1500 行**，无跳段）；可疑处只读跨文件核对调用方/测试，最小复现只写入 `D:\XHHinfo\tmp`。未改 `app/src/ui/tests`，未联网调模型，未打印 `.env`/key，未 commit，未删生产数据。
- 用户 21:57 改向：不查准确率分数，重点是逐行 bug、反人性设计、该有但没有的功能。
- 旧审计：已参考 `AUDIT_CODE_r883.md` / `AUDIT_SECURITY_r883.md`；仍存在的在“旧审计状态”列标明 r883 编号，已修的不重复。

## 结论摘要

| 级别 | 数量 |
|---|---:|
| P0 | 0 |
| P1 | 2 |
| P2 | 8 |

共 **10 条**（P0=0 / P1=2 / P2=8）。按分类：BUG 7、DESIGN 1、SECURITY 1、MISSING 1。

最重三条：
1. **R896-S3-01（P1）**：回滚到已生效后被 superseded 的反馈来源版本，会被当成未生效草案撤回；接口仍 `ok=true`，UI 提示“已回滚”，当前策略实际没变，历史版本还被标记 withdrawn（已临时目录复现）。
2. **R896-S3-02（P1）**：试剂登记表无锁、直接 `write_text`，并发读改写丢条目；读到半截 JSON 会被当空表，下一次写入清空全表（40 并发只留 30 条）。
3. **R896-S3-04（P2）** 与 **R896-S3-03（P2）**：网关“实际调度候选”预览和真实 `DispatcherLLM` 不一致；告警接口宣称最多 200 条实际只返回 50 条。

## 总表

| ID | 级别 | 分类 | 标题 | 位置 | 旧审计状态 | 信心 |
|---|---|---|---|---|---|---|
| R896-S3-01 | P1 | BUG | 回滚到“曾生效的反馈来源版本”被当成草案撤回：接口报成功、当前版本没变 | app/server.py:4313-4344,4445-4450；src/self_evolution.py:1088-1093,439-457；ui/index.html:5952-5965 | 新发现 | 确认（临时目录复现） |
| R896-S3-02 | P1 | BUG | 试剂登记表并发读改写无锁且写入非原子：40 并发只留 30 条，损坏会被当空表 | app/server.py:4347-4399；src/lab_memory.py:73,82-96,124-165；src/main.py:382 | 新发现 | 确认（最小并发复现） |
| R896-S3-03 | P2 | BUG | /api/alerts?limit=200 实际最多只返回 50 条；limit=0 反而返回 1 条 | app/server.py:3923-3939；src/mainpath_wiring_r884.py:531-555 | 新发现 | 确认（探针） |
| R896-S3-04 | P2 | BUG | 网关“真实调度候选”预览忽略调度停用与尝试预算，fallback_chain 还列出不会被调用的候选 | app/server.py:3323-3392；src/llm.py:1052-1061；src/dispatcher_llm_r884.py:121-125,442-460；src/model_dispatcher_r880.py:799-830,853 | 新发现 | 确认（静态；当前 1 候选且未设 env，属配置变化即触发） |
| R896-S3-05 | P2 | BUG | YOLO 纠错台账并发保存丢记录（30 线程只剩 2 条）——r883 P3-10 仍存在 | app/server.py:3987-3988,4001-4093；src/continuous_learning.py:123-132,134-174 | r883 P3-10 仍存在（本轮复现） | 确认（最小并发复现） |
| R896-S3-06 | P2 | BUG | /api/inventory 的 aliases 含非字符串时抛 AttributeError，被当成 500 服务器错误 | app/server.py:4374-4390；src/lab_memory.py:124-125 | 新发现 | 确认（代码路径） |
| R896-S3-07 | P2 | BUG | 通用/专用“待复核队列”仍是两套成员口径；加一个筛选反而会多出非待办事件（r883 P2-6 仍存在） | app/server.py:3853-3865,3869-3880；src/events.py:375-376；src/human_review_loop.py:208-242；ui/index.html:3264-3267 | r883 P2-6 仍存在 | 确认（代码路径；旧审计有同型样例） |
| R896-S3-08 | P2 | MISSING | 专用复核队列把“本页条数”当总数：超过 200 条永远显示 200，且没有分页/加载更多 | app/server.py:3869-3880；src/human_review_loop.py:208-242；ui/index.html:3284-3285 | 新发现 | 确认（代码路径；未造 201 条） |
| R896-S3-09 | P2 | SECURITY | /api/evidence/verify 的“去路径”清洗只删 key 不清值，错误 detail 可带回本机绝对路径 | app/server.py:3898-3921；src/shadow_evidence_store.py:414-424 | 新发现 | 确认（静态） |
| R896-S3-10 | P2 | DESIGN | 非法 camera_id 被静默换成“本次上传独立 scope”，同一摄像头的连续帧防抖悄悄失效 | app/server.py:3736-3739；src/mainpath_wiring_r884.py:485-493 | 新发现 | 确认（静态代码路径） |

## 详情

### R896-S3-01 ｜ P1 ｜ BUG ｜ 回滚到“曾生效的反馈来源版本”被当成草案撤回：接口报成功、当前版本没变

- **旧审计状态**：新发现
- **位置**：app/server.py:4313-4344,4445-4450；src/self_evolution.py:1088-1093,439-457；ui/index.html:5952-5965
- **证据原文**：

```python
# app/server.py:4445-4449  (_version_meta)
meta["can_rollback"] = bool(
    version != current and (
        (accepted is True and status in ("active", "superseded", "retired"))
        or version == "v0.9-rules-fast"
    )
)

# app/server.py:4326-4328  (api_rollback)
from self_evolution import rollback_strategy
target = rollback_strategy(project_root, version, approved_by=reviewer)

# src/self_evolution.py:1088-1093  (rollback_strategy)
if entry.get("origin") in FEEDBACK_ORIGINS and entry.get("status") != "active":
    withdraw_feedback_draft(
        project_root, version, approved_by=approved_by,
        note=f"/api/rollback 撤回反馈草案 {version}",
    )
    return project_root / "configs" / "strategy_current.json"
```

- **触发条件**：某个 origin=manual_feedback_r841 / review_auto_feedback_r841 的版本后来通过 dev 闸门（dev_metrics.accepted=true）并成功晋升，之后被更新版本取代（status=superseded）；此时在 /api/versions 点“回滚”或 POST /api/rollback {version, reviewer}。
- **影响**：server 按 _version_meta 允许回滚，但 rollback_strategy 把任何 origin∈FEEDBACK_ORIGINS 且 status!=active 的版本都当“未生效草案”，走 withdraw_feedback_draft：把该历史版本及关联 case 标成 withdrawn，strategy_current.json 仍指向较新版本。响应 ok=true、rollback=true、withdrawn=true、current 未变；UI 的 rollback() 只检查 ok，弹“已回滚到 vX，配置与规则库已一起回退”。用户以为回退了但实际没回退，并且把曾生效版本的证据标成撤回。
- **修法**：rollback_strategy 用“是否曾通过闸门且曾生效”判历史版本，而不是 status!=active；只在 accepted is not True 或 status∈{pending_human_confirmation,rejected_by_dev_gate,pending,draft} 时走 withdraw_feedback_draft。或在其中命中 _version_meta 的 can_rollback 条件时优先走恢复流程。API 返回前校验非撤回路径的 _current_version()==version，不一致返回 409/500，不能 ok=true；UI 对 data.withdrawn=true 的回滚结果不要显示已回滚。
- **测试建议**：临时项目：current=v0.4，v0.3 的 change_log 为 {origin:manual_feedback_r841,status:superseded,dev_metrics:{accepted:true}}；POST /api/rollback {version:v0.3,reviewer:x} 应把 current 改成 v0.3 且 status 不为 withdrawn，规则快照一并还原。另测：从未生效的反馈草案仍可撤回；当前版本仍 400。
- **复现/核对**：D:\XHHinfo\tmp 的最小项目调用 rollback_strategy：返回 current v0.4、v0.3 的 status=withdrawn、withdrawn=True（未改真实数据）。
- **信心**：确认（临时目录复现）

### R896-S3-02 ｜ P1 ｜ BUG ｜ 试剂登记表并发读改写无锁且写入非原子：40 并发只留 30 条，损坏会被当空表

- **旧审计状态**：新发现
- **位置**：app/server.py:4347-4399；src/lab_memory.py:73,82-96,124-165；src/main.py:382
- **证据原文**：

```python
# src/lab_memory.py:73
"""登记表的读写与检索。线程内使用足够，不做并发控制。"""

# src/lab_memory.py:82-88  (load)
def load(self) -> Dict[str, Any]:
    try:
        data = json.loads(self.path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = dict(EMPTY_STORE, updated_at=_now())

# src/lab_memory.py:96  (save；没有 tmp+replace)
self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

# app/server.py:4348-4349  (每个请求都新建一个无共享锁的实例)
def _inventory():
    return LabInventory(project_root / "memory" / "lab_inventory.json")
```

- **触发条件**：Flask app.run 默认 threaded=True（src/main.py:382 未关闭）；多个请求同时 POST /api/inventory，或 POST 与 DELETE 同时发生。每个请求各自 load→改→save，后保存覆盖先保存；若读取撞上 write_text 的截断窗口，JSONDecodeError 被 load 当成空表，下一次 upsert 就覆盖为只剩新条目的表。
- **影响**：人工登记的试剂、危害类别、别名丢失；相容性提醒随之消失，值班看到的登记信息变成错误的安全结论。不是边角 UX：这是可导致整张登记表被清空的数据丢失路径，已用并发探针复现丢更新。
- **修法**：为每个库存文件加进程级 RLock（跨进程再用锁文件），把 load→修改→save 整个 read-modify-write 放在锁内；save 用同目录唯一临时文件 + fsync + os.replace（不是直接 write_text）；load 遇到 JSONDecodeError 要报错并保留坏文件供恢复，不能返回 EMPTY_STORE 后让下一次写入覆盖。
- **测试建议**：用 barrier 起 20–40 个线程同时 upsert 不同试剂，断言最终条数等于线程数；再预置半截 JSON 调 GET/POST，断言返回错误且原文件未被空表覆盖；并发 POST+DELETE 也应可线性化。
- **复现/核对**：D:\XHHinfo\tmp\audit_inventory_race.py：40 线程 LabInventory.upsert 后只读到 30 条，丢 10 条。
- **信心**：确认（最小并发复现）

### R896-S3-03 ｜ P2 ｜ BUG ｜ /api/alerts?limit=200 实际最多只返回 50 条；limit=0 反而返回 1 条

- **旧审计状态**：新发现
- **位置**：app/server.py:3923-3939；src/mainpath_wiring_r884.py:531-555
- **证据原文**：

```python
# app/server.py:3933-3935
snap = mainpath_wiring.AlertDebouncer(base, prefs["alert_debounce_frames"]).snapshot()
alerts = snap.get("alerts") or []
alerts = alerts[-max(1, min(limit, 200)):]

# src/mainpath_wiring_r884.py:550-555
def snapshot(self) -> Dict[str, Any]:
    with self._lock:
        state = self._load()
        alerts = self.recent_alerts(50)
    return {"schema": STATE_SCHEMA, "debounce_frames": self.debounce_frames,
            "cameras": state.get("cameras") or {}, "alerts": alerts}
```

- **触发条件**：alerts.jsonl 超过 50 条时，GET /api/alerts?limit=200 仍只拿到最后 50 条；limit=0 被 max(1, ...) 变成 1，返回最新 1 条。
- **影响**：接口接受 1–200 的 limit 却悄悄截到 50：希望看更多历史告警的调用方/脚本会以为已拿到全部。limit=0 违反调用方预期。
- **修法**：snapshot 接受 limit 并调用 recent_alerts(limit)，由上层的 1..200 钳制统一处理；limit=0 返回 [] 或 400，不要静默变成 1。
- **测试建议**：造 60 条 alerts.jsonl：limit=200 返回 60 条；limit=10 返回最后 10 条；limit=0 返回空或 400；负值/非整数不静默。
- **复现/核对**：D:\XHHinfo\tmp\audit_alerts_cap.py：snapshot 返回 50（n=10..59）；最近 200 条的 recent_alerts(200) 实际可得 60。
- **信心**：确认（探针）

### R896-S3-04 ｜ P2 ｜ BUG ｜ 网关“真实调度候选”预览忽略调度停用与尝试预算，fallback_chain 还列出不会被调用的候选

- **旧审计状态**：新发现
- **位置**：app/server.py:3323-3392；src/llm.py:1052-1061；src/dispatcher_llm_r884.py:121-125,442-460；src/model_dispatcher_r880.py:799-830,853
- **证据原文**：

```python
# app/server.py:3330-3335
_disp_policy = normalize_policy(os.getenv("SAFETY_MODEL_DISPATCH_POLICY") or "auto")
_disp_backends, _disp_notes = build_candidate_backends(policy=_disp_policy)
_disp = _R880Dispatcher(_disp_backends, policy=_disp_policy, max_attempts=2)
_plan = _disp.candidates()
_sel = list(_plan.get("selected") or [])
_order = [b.name for b in _sel]

# app/server.py:3372-3379
"budget": _plan.get("budget", 0),
"max_attempts": 2,
...
"fallback_chain": _order + ["human_review"],

# src/llm.py:1052
if callable(dispatcher_enabled) and dispatcher_enabled():
...
# src/dispatcher_llm_r884.py:443-445
if max_attempts is None:
    max_attempts = _int_env(os.environ, "SAFETY_MODEL_DISPATCH_ATTEMPTS", DEFAULT_MAX_ATTEMPTS)
...
# src/model_dispatcher_r880.py:853
ordered = plan["selected"][: plan["budget"]]
```

- **触发条件**：设 SAFETY_MODEL_DISPATCH=0 时 /api/analyze 走旧单模型直连（llm.get_llm），但 /api/gateway_status 仍构造 dispatch 并宣称是“真实调度候选（/api/analyze 实际走这条）”；设 SAFETY_MODEL_DISPATCH_ATTEMPTS=3 时预览仍硬编码 max_attempts=2；当 selected 多于 budget（默认 2）时 order/fallback_chain 仍列全部 selected，而 dispatch_vision 实际只尝试前 budget 个。
- **影响**：排障者据此判断“实际会先调谁、失败还能退到谁”会错；标称的冗余候选实际不会被调用，调度关了也仍显示在用。
- **修法**：只在 dispatcher_enabled() 为真时输出 dispatch；否则给 {enabled:false, reason:'SAFETY_MODEL_DISPATCH=0'}。max_attempts 用与 DispatcherLLM 相同的 env/helper（SAFETY_MODEL_DISPATCH_ATTEMPTS）。order/fallback_chain 用 _sel[:budget]；全部候选放 candidates 并标 will_attempt。统一 notes，不要无条件写“实际走这条”。
- **测试建议**：monkeypatch env：DISPATCH=0 → dispatch 标记 disabled/不显示实际候选；ATTEMPTS=3 → max_attempts=3；构造 4 个候选、budget=2 → fallback_chain 只含前 2 个 backend + human_review，另 2 个在 candidates 且 will_attempt=false。
- **复现/核对**：只读构造：当前仓库 selected_count=1、budget=1、SAFETY_MODEL_DISPATCH_ATTEMPTS 未设置，因此目前未触发；以上是配置改变或候选增多时的确定代码路径。
- **信心**：确认（静态；当前 1 候选且未设 env，属配置变化即触发）

### R896-S3-05 ｜ P2 ｜ BUG ｜ YOLO 纠错台账并发保存丢记录（30 线程只剩 2 条）——r883 P3-10 仍存在

- **旧审计状态**：r883 P3-10 仍存在（本轮复现）
- **位置**：app/server.py:3987-3988,4001-4093；src/continuous_learning.py:123-132,134-174
- **证据原文**：

```python
# src/continuous_learning.py:130-132  (CorrectionStore.save，固定 .tmp 名)
tmp = self.path.with_suffix(self.path.suffix + ".tmp")
tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
tmp.replace(self.path)

# src/continuous_learning.py:151-153  (record，无锁 load→append→save)
records = self.load()
records.append(record)
self.save(records)

# app/server.py:3987-3988  (每次请求都 new 一个实例，没有共享锁)
def _correction_store() -> CorrectionStore:
    return CorrectionStore(project_root / "memory" / "yolo_corrections.json")
```

- **触发条件**：两个人/两个标签页同时 POST /api/yolo/corrections（新建）或同时 approve/reject 两条不同纠错；多个请求各自 load 同一旧数组再整文件 save，后写覆盖先写；固定 .tmp 名在并发下还会互相替换/FileNotFoundError。
- **影响**：复核人的批准/驳回或新建的纠错框无声丢失，后续 approved 硬覆盖训练集缺条目；是可追溯的人工证据丢失。
- **修法**：按文件路径共享一把 RLock，把 load→修改→save 放在锁内；临时文件用 pid/thread/uuid 唯一名再 os.replace。server 可复用 store 但不等于锁，因为仍可能有多个实例；锁要模块级/按路径。
- **测试建议**：20 线程并发 record → 20 条；20 线程分别 approve 不同 correction_id → 全部落盘且没有 JSON 损坏；不应出现固定 .tmp 竞争错误。
- **复现/核对**：D:\XHHinfo\tmp 内 30 线程 CorrectionStore.record：最终只能 load 出 2 条。
- **信心**：确认（最小并发复现）

### R896-S3-06 ｜ P2 ｜ BUG ｜ /api/inventory 的 aliases 含非字符串时抛 AttributeError，被当成 500 服务器错误

- **旧审计状态**：新发现
- **位置**：app/server.py:4374-4390；src/lab_memory.py:124-125
- **证据原文**：

```python
# app/server.py:4374-4390
aliases = data.get("aliases") or []
if isinstance(aliases, str):
    aliases = [a for a in aliases.replace("，", ",").split(",") if a.strip()]
...
item = _inventory().upsert(
    name,
    aliases=aliases,
    ...
)
except ValueError as err:
    return jsonify({"ok": False, "error": str(err)}), 400

# src/lab_memory.py:125
alias_list = [a.strip() for a in (aliases or []) if a and a.strip()]
```

- **触发条件**：POST /api/inventory，JSON 为 {"name":"丙酮","aliases":[123]} 或 ["ok", {"x":1}]：前一次判断只处理了 str，list 原样传入；lab_memory 对其元素调用 .strip()，AttributeError 不在 server 的 ValueError 捕获内 → 500。
- **影响**：一个坏输入被报成服务器故障，前端只拿到通用错误；不修改数据但掩盖了参数错误。
- **修法**：在 server 入口把 aliases 统一规范：str 按逗号拆，list 只接受字符串（不是字符串 → 400），并限制数量/长度；lab_memory 作为底层也做同样校验（不要把任意对象留给 .strip()）。
- **测试建议**：aliases=[123]、aliases=[{"x":1}]、aliases=[["a"]] 都应 400 且登记表字节不变；aliases="乙醇, 酒精" 或 ["乙醇"] 仍 200。
- **复现/核对**：静态路径；lab_memory.py:125 的 a.strip() 对 int 必抛 AttributeError。
- **信心**：确认（代码路径）

### R896-S3-07 ｜ P2 ｜ BUG ｜ 通用/专用“待复核队列”仍是两套成员口径；加一个筛选反而会多出非待办事件（r883 P2-6 仍存在）

- **旧审计状态**：r883 P2-6 仍存在
- **位置**：app/server.py:3853-3865,3869-3880；src/events.py:375-376；src/human_review_loop.py:208-242；ui/index.html:3264-3267
- **证据原文**：

```python
# app/server.py:3853-3864
review_queue_only = request.args.get("review_queue", "false").lower() == "true"
...
events = event_store.list_events(..., review_queue=review_queue_only, limit=limit)

# app/server.py:3879
events = review_loop.list_pending(limit=limit)

# src/events.py:375-376  (SQL 的 review_queue 条件)
if review_queue:
    clauses.append("reviewer = '' AND status NOT IN ('rejected', 'resolved')")

# src/human_review_loop.py:220-224  (专用接口还要求 _reasons 非空)
if event["status"] == "confirmed" and (event["reviewed_at"] or event["reviewer"]):
    continue
reasons, confidence, confidence_problem = self._reasons(event)
if not reasons:
    continue

# ui/index.html:3264-3267  (有没有筛选会切换接口)
const queueEndpoint = queueOnly && !params.size;
if (queueOnly && !queueEndpoint) params.set('review_queue', 'true');
const endpoint = queueEndpoint ? '/api/events/review-queue' : '/api/events';
```

- **触发条件**：在“只看待复核”不填筛选时，UI 调 /api/events/review-queue（list_pending 要求 _reasons）；一旦填入事件状态或搜索词，就改调 /api/events?review_queue=true，SQL 只排除 rejected/resolved 和已有 reviewer。例：一条 status=confirmed、reviewer 为空、无 needs_human_review/低置信等 reason 的规则 finding：无筛选看不到，加一个匹配它的筛选后反而出现；两接口的队列数字也可不同。
- **影响**：筛选本应缩小结果却可能多出并不需要人工处理的事件；“待复核”在不同入口显示不同集合，值班无法判断该处理谁。
- **修法**：统一成员口径：让 review_queue 过滤复用 list_pending 的 _reasons 判断（把逻辑下沉到共享函数/SQL），或删掉通用接口的 review_queue 分支并给专用接口增加 status/q 等过滤；queue_count 也调用同一函数。
- **测试建议**：seed 一条 confirmed 且无 reason、无 reviewer 的事件：GET /api/events/review-queue 与 GET /api/events?review_queue=true&status=confirmed 必须一致；UI stub fetch 验证“加筛选不会多出条目”。
- **复现/核对**：同类口径差在旧审计 P2-6 已列；本轮确认代码未改。server1 报的 P2-8 是 _pending_review_count 另一份算法，本条是 GET 接口/筛选行为，不重复。
- **信心**：确认（代码路径；旧审计有同型样例）

### R896-S3-08 ｜ P2 ｜ MISSING ｜ 专用复核队列把“本页条数”当总数：超过 200 条永远显示 200，且没有分页/加载更多

- **旧审计状态**：新发现
- **位置**：app/server.py:3869-3880；src/human_review_loop.py:208-242；ui/index.html:3284-3285
- **证据原文**：

```python
# app/server.py:3879-3880
events = review_loop.list_pending(limit=limit)
return jsonify({"ok": True, "events": events, "count": len(events)})

# src/human_review_loop.py:210,240-241
limit = max(1, min(int(limit), 1000))
...
if len(pending) >= limit:
    break

# ui/index.html:3284-3285
state.queueCount = Number.isFinite(Number(data.queue_count)) ? Number(data.queue_count)
  : queueEndpoint || queueOnly ? Number(data.count ?? state.events.length) : state.queueCount;
```

- **触发条件**：待复核事件超过 200 条；UI 默认 GET /api/events/review-queue（无 limit → 200）。list_pending 截断后接口 count=len(events)=200；UI 在 queueEndpoint 路径把这个 count 直接当 queueCount，页面显示“待复核队列 200 条”，其余事件无 offset/cursor/加载更多入口。
- **影响**：待办总数被低报，超出 200 的那些事件在默认 UI 里永远看不到，也没有“还有更多”的提示。
- **修法**：分开返回 returned 与 total：在 list_pending 里统计截断前匹配的待复核总数（或单独 count_pending SQL 查询），响应返回 total；UI 用 total 显示“待复核队列 N 条，已显示前 200”，并补 limit/offset 或 cursor 的分页接口与加载更多。
- **测试建议**：造 201 条带 needs_human_review 的事件，GET 默认应 events 长度 200、total 201；带 offset/limit 能取到第 201 条；UI 文案显示 201 而不是 200。
- **复现/核对**：静态路径；与 UI4-07（分析记录 50 条）同型但发生在复核队列接口。
- **信心**：确认（代码路径；未造 201 条）

### R896-S3-09 ｜ P2 ｜ SECURITY ｜ /api/evidence/verify 的“去路径”清洗只删 key 不清值，错误 detail 可带回本机绝对路径

- **旧审计状态**：新发现
- **位置**：app/server.py:3898-3921；src/shadow_evidence_store.py:414-424
- **证据原文**：

```python
# app/server.py:3908-3915
def _scrub(obj):
    if isinstance(obj, dict):
        return {k: _scrub(v) for k, v in obj.items() if k not in ("event_db", "path", "quarantine_file")}
    if isinstance(obj, list):
        return [_scrub(v) for v in obj]
    return obj

# src/shadow_evidence_store.py:418-419
if not db_path or not Path(db_path).exists():
    bad(None, "event_db_missing", detail=str(db_path))
```

- **触发条件**：ledger 中已有至少一个 review/feedback mirror（做过任意复核、改类，或已有反馈草案），此时 reports/events.sqlite3 被移走/删除/暂时打不开；GET /api/evidence/verify → review_bindings.errors[].detail 是 'D:\\...\\reports\\events.sqlite3'。_scrub 只过滤键名为 event_db/path/quarantine_file 的字段，detail 字符串原样返回。
- **影响**：接口 docstring 承诺“不回传本机绝对路径/密钥”，实际在它最该被使用的 DB 故障诊断场景泄露安装路径到浏览器、截图或日志。
- **修法**：不要往 detail 写 db_path（只回 event_db_missing 错误码）；在 _scrub 中对字符串值做盘符/UNC 路径与密钥脱敏，或按白名单输出字段。
- **测试建议**：临时 ledger 放一条带 mirror 的记录，event_db 指向不存在的文件；GET /api/evidence/verify 的 JSON 序列化结果断言不含盘符路径、不含 'Users/' 或绝对路径；正常时结构与检查结果不变。
- **复现/核对**：当前真实 ledger 只有 2 条 run 记录、无 mirror，所以现网响应暂不触发；以上是有 mirror 后的确定路径。
- **信心**：确认（静态）

### R896-S3-10 ｜ P2 ｜ DESIGN ｜ 非法 camera_id 被静默换成“本次上传独立 scope”，同一摄像头的连续帧防抖悄悄失效

- **旧审计状态**：新发现
- **位置**：app/server.py:3736-3739；src/mainpath_wiring_r884.py:485-493
- **证据原文**：

```python
# app/server.py:3736-3739
camera_id = request.form.get("camera_id", "").strip()
if (not camera_id or len(camera_id) > 120
        or any(ord(ch) < 32 for ch in camera_id)):
    camera_id = mainpath_wiring.upload_debounce_camera(payload["report_id"])

# src/mainpath_wiring_r884.py:490-493
scope = UPLOAD_SCOPE_PREFIX + rid
if len(scope) > 120:
    scope = UPLOAD_SCOPE_PREFIX + hashlib.sha1(rid.encode("utf-8")).hexdigest()[:32]
return scope
```

- **触发条件**：监控端调用 /api/analyze 时带 cannon_id 长度 >120（例如完整 URL/前缀+名称），或包含控制字符。每次上传的 report_id 都不同，scope 于是变成每个报告唯一的 upload:<report_id>；同一摄像头连续帧不再共享 streak，永远达不到默认 2 帧，告警候选不触发。接口仍返回 200，mainpath.debounce_scope 悄悄变了名。
- **影响**：调用方以为在给同一摄像头累积连续帧，实际被静默隔离；超过 120 字符的长摄像头 ID 很常见，导致防抖/告警功能形同失效，而且没有警告。
- **修法**：显式 camera_id 非法时返回 400（像 observed_at 一样）；或对显式 camera_id 做稳定哈希/截断到 <=120 的共享 scope，只有空值才用 upload scope。响应/日志明确是否被规范化，不能静默改变语义。
- **测试建议**：同一个 camera_id='cam-'+'x'*130、两个不同 report_id、内容 hash 不同的 auto 上传：要么都 400，要么两次 mainpath.debounce_scope 相同并连续计帧；含控制字符应 400；空 camera_id 仍每次独立。
- **复现/核对**：静态路径；现有 UI 不发 camera_id，只有直接调 API 的监控端可能碰到。
- **信心**：确认（静态代码路径）

## 已读范围 / 未覆盖

- **已读**：`app/server.py` 3001–3300、3301–3600、3601–3900、3901–4200、4201–4500，全部连续读完（1500 行）。
- **辅助只读**：`src/mainpath_wiring_r884.py:85-160,250-675,679-1052`；`src/human_review_loop.py:30-89,145-242,500-822`；`src/events.py:60-109,345-436`；`src/self_evolution.py:138-262,420-509,895-979,1040-1160`；`src/lab_memory.py:60-194`；`src/continuous_learning.py:1-224`；`src/shadow_evidence_store.py:55-99,301-450`；`src/model_dispatcher_r880.py:335-484,747-954,1076-1220`；`src/dispatcher_llm_r884.py:116-375,420-494`；`src/model_gateway.py:1035-1089`；`src/risk_coverage_policy.py:1-82；src/ppe_exemption_policy.py:60-114`；`src/llm.py:1035-1063`；`ui/index.html:3245-3299,5760-5827,5940-5999`。
- **未覆盖**：
  - app/server.py 其余行段（1–3000、4501–5946）由其他审计员负责，本轮未复读
  - src/ui/tests 未全量逐行；只读了与结论直接相关的片段
  - 未跑全量 pytest；未启动或请求线上服务；未实测 UI 点击
  - 当前真实 ledger 没有 review/feedback mirror，S3-09 的路径泄漏只做静态确认

## 复现与核对记录

- `D:\XHHinfo\tmp\audit_inventory_race.py`：40 个线程对同一临时文件 `LabInventory.upsert` → 最终 JSON 只有 30 条（丢 10 条）。
- `D:\XHHinfo\tmp\audit_alerts_cap.py`：60 条 alerts → `AlertDebouncer.snapshot()` 只给 50 条（n=10..59），而 `recent_alerts(200)` 可取 60 条。
- 临时目录调用 `self_evolution.rollback_strategy`：current=v0.4，v0.3 为 manual_feedback_r841 / superseded / accepted=true → current 仍 v0.4，v0.3 被标 withdrawn。
- 30 线程 `CorrectionStore.record` → 重新 load 只剩 2 条。
- R896-S3-04 只读构造：当前仓库 selected_count=1、budget=1、`SAFETY_MODEL_DISPATCH_ATTEMPTS` 未设置，所以当前未触发；结论针对配置改变时的确定代码路径。
- 本轮未改 `app/src/ui/tests`，未联网调用模型，未打印 `.env`/Key，未 commit，未删生产数据。

## 与其他审计的边界

- server1 的 R896-S1-02 报的是 `_pending_review_count`（Python 另算待复核数）与 EventStore 去重口径不一致；本条 R896-S3-07 是 GET 接口/UI 筛选行为的两套成员集合，不重复。
- server1 的 R896-S1-07 报事件入库失败 `event_error` 不落盘；本轮不重复。
- 本文的 S3-05 是 r883 P3-10 仍存在；S3-07 是 r883 P2-6 仍存在。

> 本轮不改代码、不 commit；结论基于只读审查与临时复现。
