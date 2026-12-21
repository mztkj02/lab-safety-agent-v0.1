# P2 FIX — audit-server-4（r896 / P2 清零）

## 0. 结论

**P2_TRIAGE `## audit-server-4` 36 条已逐条落账，无遗漏。**

| 类别 | 数量（36 条口径） |
|---|---:|
| fixed | 33 |
| already_fixed | 3（S3-03、S4-03、S4-07） |
| wontfix | 0 |
| handoff | 0（S4-11 已于第二轮接 analyzer cancel_event 修完） |

另接外部 handoff 4 条（不计入上面 36 条）：W3-BR-12 fixed、W3-MISC-18 fixed、VID-07 fixed（server 侧）、CT01-FLAKE-01 fixed。第二轮又接 UI3-16 / UI4-07 / R883-P2-6，并完成 S4-11；状态文件现 43 项。

- 新增回归：`tests/test_p2_server4_r896.py` **25 passed**。
- 最终相关回归（19 文件）**341 passed, 2 skipped in 53.17s，exit 0**；输出见 `reports/fusion/qa/p2_tests_audit-server-4.txt`（UTF-8，未设 PYTHONIOENCODING）。
- 额外 stream 相关 4 文件 **118 passed in 20.86s，exit 0**（临时输出 `D:\XHHinfo\tmp\p2_s4_stream.txt`）。
- `py_compile` 与 `git diff --check -- app/server.py tests/test_p2_server4_r896.py tests/test_gui.py` exit 0。
- **未 commit、未重启服务、未动其它 owner 的 src 文件**。动作范围：`app/server.py`、`tests/test_p2_server4_r896.py`（新）、`tests/test_gui.py`（只更新 S2-06 旧契约断言）、三份 P2 产物。
- 先红后修：新测试初跑 6 failed / 19 passed（S1-01 变体、S3-07/08 总数），修后 25 passed；S2-06 因旧 `test_gui.py` 的旧契约断言按新审计要求改断言（env+config 双 Key 现在应 200 且保留 saved_key）。

## 1. 逐条结果（36 条）

| ID | 状态 | 改法 / 证据（当前 server.py） | 测试 |
|---|---|---|---|
| R896-S1-01 | fixed | `validate_llm_base_url`：host rstrip('.')；localhost/.local；inet_aton 归一整数/hex/octal/省略段 IPv4；IPv4-mapped IPv6；getaddrinfo 全部地址要求公网（不再只在字面量判断）。逃生门 SAFETY_ALLOW_PRIVATE_LLM=1 保留。 | `test_p2_server4_r896.py::test_s1_01_private_ip_literal_variants_rejected`、`::test_s1_01_domain_resolving_to_loopback_rejected` |
| R896-S1-02 | fixed | `_pending_review_count` 用 `events._finding_identity` 去重，去掉 finding.reviewer 过滤（import_report 不写该字段）；可选 `review_loop` 参数套 `_reasons`（PIPE-08/`record_only`、abstain、低置信度），analyze call site 传 `review_loop`，兑现 R883-P2-6 handoff。 | `::test_s1_02_pending_count_uses_event_identity_and_ignores_finding_reviewer` |
| R896-S1-03 | fixed | `_LOCAL_PATH_RE` lookbehind 只排除 ASCII 盘符前导字符（中文紧邻 D:\... 能匹配）；新增 `_UNC_PATH_RE` 打码 `\\server\share\...`；`_sanitize_note` 串联两者。 | `::test_s1_03_sanitize_note_chinese_adjacent_drive_and_unc` |
| R896-S1-04 | fixed | `can_edit = bool(config_loaded) and status != "excluded"`（不再 `(is_user or config_loaded)`）。config 损坏的静态兜底中 registry 用户模型 `can_toggle` 为 false，和写接口 409 一致。 | `::test_s1_04_unreadable_config_user_rows_not_editable` |
| R896-S1-05 | fixed | `_load_registry_user_models` 按 runtime 同规则过滤：capabilities 必须含 bbox 或 vision（字符串也可）、fusion_source is False 跳过；不展示、不计 counts。 | `::test_s1_05_registry_filter_matches_runtime_eligibility` |
| R896-S1-06 | fixed | registry 用户模型保留原始 kind（api/local_weights/local_endpoint），不再硬写 "user"；带 excluded 状态；`_fusion_source_view` 用 runtime 同样 paths/status 判断 runtime_available/cache_missing。 | 同上（kind 断言） |
| R896-S1-07 | fixed | import_report 失败 `logger.exception`，并把 `event_error` 写回报告 JSON；`/api/events` 与 `/api/events/review-queue` 读取前 best-effort `event_store.sync_reports(sessions_dir)`，上次失败可自愈/重试。UI 读 event_error 不由 server owner 改（ui owner 已有展示项）。 | 无新单测；相关回归 341 passed |
| S2-02 | fixed | registry 视图带 excluded/status=excluded，`can_toggle`/`can_edit_weight` false；registry 写分支在改前检查 excluded → 400 且 registry 字节不变；active_sources 不含它。 | `::test_s2_02_excluded_registry_row_not_editable_or_writable` |
| S2-03 | fixed | 与 S1-05 共用 runtime eligibility 过滤；sources/counts.enabled 只算实际可加载项；测试断言 `counts.enabled == len(bbox_fusion.active_sources(...))`。 | `::test_s1_05_registry_filter_matches_runtime_eligibility` |
| S2-04 | fixed | 删除 low_model in name/label/display_name 与 low_model in registry name 的子串去重；改精确 model/name。glm-4v-flash 不再吞掉 glm-4v-flash-9b 条目。 | `::test_s2_04_settings_model_exact_match_not_substring` |
| S2-05 | fixed | `fusion_last_edit.json` 新增 `histories`（按 target 分开的栈）；`_fusion_record_last_edit` 保留另一目标历史；读取时按栈顶备份 mtime 选最近 target，rollback 弹最近 target 的栈，两个目标可交替回滚。history/backup 仍保留兼容视图。 | 未加专项单测；代码审查 + 341 回归 |
| S2-06 | fixed | override_env 留空/掩码仅当没有 saved_key（最终 Key 必来自 env）才要求重输；有同 base_url saved_key 时允许只勾覆盖保存，配置 api_key 仍 saved_key；不把 env key 写盘。 | `test_gui.py::test_override_env_save_with_placeholder_uses_saved_key_not_env_key`（旧断言已改）；`::test_override_env_requires_new_key_when_env_key_exists` |
| S2-07 | fixed | `settings_added` 要求 settings_has_key 且 saved_model == settings_model；仅 env 的当前模型不再合成为 enabled 来源/counts.enabled。 | `::test_s2_07_env_only_settings_model_not_synthesized_as_enabled` |
| S2-08 | fixed | disclaimer 与 `kimi_in_default_fusion` 按实际过滤后 enabled sources（loaded config）算；停用 kimi_vlm 后 disclaimer 写“未启用 kimi_vlm”且字段 false，不再跟探索性配方。 | `::test_s2_08_kimi_disclaimer_follows_config` |
| S2-09 | fixed | 换模型两次写 config 前保存原字节；第二次写前备份覆盖 .bak 后还原为本次改前快照（旧模型 enabled、新模型未入），手动恢复不再双重计权。 | `::test_s2_09_second_write_backup_is_pre_change_not_intermediate` |
| S2-10 | fixed | 读 weight 优先于 weight_for_fusion（与 runtime `_normalise_entry` 同优先级）；registry 写 weight_for_fusion 且若存在旧 weight 字段同步更新，页面调权运行时随动。 | `::test_s2_10_weight_precedence_and_write_both_fields` |
| S2-11 | fixed | settings/test 用与 llm.py 同款 `_no_proxy_opener`（内网不走系统代理）并挂 `_NoRedirectHandler`，3xx 作为 HTTPError 进错误分支，不泄漏 Authorization 到 Location；用锁临时替换 urllib 全局 opener，兼容旧 monkeypatch 测试。 | 无新单测；旧 connection-test 五条已复绿 |
| S2-12 | fixed | `/api/twin` 先 `get_json(silent=True)`，非 dict → 400（list/str/number 不再 500）。 | `::test_s2_12_twin_non_dict_json_400` |
| S2-13 | fixed | guard：有 Origin 必须 hostname 在 allowed_hosts，`Origin:null` → 403；prompt template copy：带非 JSON Content-Type 的简单 POST → 400，无 Content-Type 旧 CLI/test_client 兼容；模板库不被 text/plain 改动。 | `::test_s2_13_origin_null_403_and_plain_copy_rejected` |
| S3-03 | already_fixed | 前序 counter 已做：/api/alerts limit 解析、负值 400、0→[]、>200 clamp、用 `debouncer.recent_alerts(limit)`；本轮回归复验。 | `test_fix_server_r896.py::test_alerts_limit_honored_up_to_200_zero_empty_negative_400` |
| S3-04 | fixed | dispatch 预览遵守 `dispatcher_enabled()`：SAFETY_MODEL_DISPATCH=0 → enabled:false/reason/candidates/order 空；max_attempts 读 SAFETY_MODEL_DISPATCH_ATTEMPTS（同 DispatcherLLM 边界）；order/budget/fallback_chain 用 `selected[:budget]`，候选带 will_attempt。 | `::test_s3_04_dispatch_preview_honours_dispatch_off` |
| S3-05 | fixed | server 进程内 `_YOLO_CORRECTION_LOCK` 串行化 CorrectionStore.record/approve/reject（唯一 HTTP 写者）；并发 HTTP 提交不再丢记录/固定 .tmp 碰撞。底层 store 的原子写（跨进程）仍建议 owner 继续加固。 | 无新单测；341 回归 |
| S3-06 | fixed | /api/inventory 入口校验 dict body；aliases 接受字符串或字符串 list（去空/去重、单条≤100、≤32 个），非 str 元素→400 且不 upsert（避免 lab_memory .strip() AttributeError→500），非法请求文件字节不变。 | `::test_s3_06_inventory_rejects_non_string_aliases_and_accepts_clean` |
| S3-07 | fixed | `/api/events?review_queue=true` 改取 review_loop.list_pending 的 event_id 交集（与 /api/events/review-queue 同成员）；queue_count 同集合，不再计入 confirmed 但无复核理由的事件。 | `::test_s3_07_review_queue_endpoints_have_same_members` |
| S3-08 | fixed | review-queue 响应加 `total/returned/offset/limit/has_more/total_capped_at=1000`，支持 offset，limit<1/offset<0→400；不再把本页 count 当总数。list_pending 的 1000 上限仍来自 src（未改）。 | `::test_s3_08_review_queue_has_total_and_offset_pagination` |
| S3-09 | fixed | evidence verify `_scrub` 不仅删 key，还用 `_sanitize_note` 对字符串值打码盘符/UNC，并打码 Unix 绝对路径；error/detail 不回传本机路径。 | `::test_s3_09_evidence_verify_scrubs_absolute_paths_in_values` |
| S3-10 | fixed | /api/analyze 显式传非法 camera_id（>120 或含控制字符）→400 要求修正或留空；只有空/未传才用 upload:<report_id> scope，不再静默替换显式值。 | 无新单测；码审查 |
| R896-S4-03 | already_fixed | 前序独立 CostTracker + 共享写锁已修，本轮复验并发 execute 分桶不串；另修 CT01-FLAKE-01：同微秒 stamp 撞 out_dir 改用 mkdir(exist_ok=False) 原子抢唯一 stamp，碰撞追加 _1/_2。 | `test_fix_server_r896.py::test_concurrent_analyze_execution_buckets_do_not_mix` |
| R896-S4-04 | fixed | video 公共视图深拷贝后删 video/meta.frames_dir|input|out|prompt_path/prompt.path；benchmark job `result_path` 改仓库相对路径，job JSON 不含 project 根绝对路径。 | 无新单测；341 回归 |
| R896-S4-05 | fixed | stream snapshot 抓到固定名后 os.replace 成 snap_<uuid16>.jpg，frame_url 用唯一名；旧快照保留不删，不再互相覆盖/同 URL。 | 无新单测；stream 4 文件 118 passed |
| R896-S4-06 | fixed | snapshot 给 si.pull_once 加 try/except：非法 URL ValueError 等 → 带脱敏 error 的 400 结构化 JSON（不再 500）。 | 无新单测；stream 118 passed |
| R896-S4-07 | already_fixed | 前序加 4 个 POST 非 dict body→400（profiles/test、stream/probe、stream/snapshot、stream/start）；本轮回归复验。 | `test_fix_server_r896.py::test_non_object_json_body_returns_400` |
| R896-S4-08 | fixed | `_r892_prune` 淘汰 job 时按 job_id 清理 runs/{video,stream}_r892/<id> 与 benchmark 结果文件（只清本服务产物）；video probe 失败立即 rmtree job_dir；不自动删用户原上传。 | 无新单测；341 回归 |
| R896-S4-09 | fixed | 新增 `GET /api/benchmark/history`（上限 500，新→旧，坏行跳过，total/skipped，只读相对路径）；history_r893.jsonl 不再只写。**残留：video/stream 仍无历史索引，未做重启持久化**。 | `::test_s4_09_benchmark_history_is_readable_after_restart` |
| R896-S4-10 | fixed | PDF 缓存指纹 = sha256(report 内容 hash + report_pdf 源文件/ux_copy/strategy/输入图 stat)；`_PDF_RENDER_LOCK` 串行；先写唯一 .tmp.pdf 成功后 os.replace，元数据原子写；失败/并发不覆盖旧 PDF。 | 无新单测；PDF 相关既有测试在 341 内通过 |
| R896-S4-11 | fixed | 二轮接 analyzer 的 `cancel_event`：`api_stream_start` 建 Event → `_R892_STREAM_CANCELS[job_id]` → `grab_frames(..., cancel_event=event)`；stop 路由 `event.set()` 后立即返回；`_runner` 捕 `StreamCancelledError` → `stopped`/`phase=done`/`error=已取消采集`，不返回部分帧、不伪装成功；public payload 不带 Event。 | `tests/test_p2_stream_stop_server_r896.py::test_s4_11_stop_cancels_blocked_stream_capture_and_returns_stopped`（修前红 1 failed：没传 Event；修后 1 passed）；`tests/test_stream_cancel_s411_r896.py` |

## 2. 外部 handoff（已接，不计入 36 条）

- **W3-BR-12 fixed**：`server.py` 的 `summary.high_risk` 重算排除 rejected/resolved/simulated 与 `risk_type=="analysis_failed"`，与 `models.summary().high_risk` 同语义；ui owner 自测已同步。
- **W3-MISC-18 fixed**：`/api/inventory` 透传 `clear_fields`（校验字符串列表；lab_memory 未知字段→ValueError→400）；测试 `::test_w3_misc18_inventory_clear_fields_web_passthrough`。
- **VID-07 fixed（server 侧）**：video job 创建 `cancel_event` 存 `_R892_VIDEO_CANCELS`；`_runner` 传 `cancel_event`、`total_timeout_s=900.0`；捕获 `VideoAnalysisCancelled` → `stopped`（timeout → error 人话）；新增 `POST /api/video/jobs/<job_id>/stop`（不存在 404，已结束 stopping:false，运行中 event.set 幂等）。未加 server stop 专项测试；analyzer 侧 `test_vid07_cancel_r896.py` 已绿。audit-video 的 p2_status 需其 owner 同步。
- **CT01-FLAKE-01 fixed**：并发 analyze 同微秒 stamp 撞 out_dir 的 PermissionError；`mkdir(exist_ok=False)` 抢唯一 stamp（_1/_2），upload/report 共用；旧并发测试复跑通过。

## 3. 未决 / 残余边界

1. **R896-S4-11 已解决（第二轮）**：analyzer 的 cancel_event 已由 audit-video 补上，server 侧已接（见 §6）；无剩余 handoff。
2. **S4-09** 只实现 benchmark history 读；video/stream 无落盘历史索引（三类 job 仍只有 benchmark 有索引）。
3. **S3-05** 只在 server 进程内串行化；CorrectionStore 自身无锁/固定 `.tmp` 的跨进程缺陷仍在 src（owner 加固）。
4. **S3-08** `total` 上限 1000 来自旧 `human_review_loop.list_pending` 的 cap；第二轮 UI3-16 已改为完整扫描 EventStore 并移除该 cap（见 §5）。
5. S2-05/S2-11/S4-04/05/06/08/10/S3-05/S3-10/S1-07 等为控制风险未加大量新单测；已由 341 回归 + 代码核对，且部分由 stream 118 回归覆盖。

## 4. 变更文件

- `app/server.py`
- `tests/test_p2_server4_r896.py`（新，25 条）
- `tests/test_gui.py`（仅 S2-06 旧断言按新审计契约更新）
- `reports/fusion/qa/p2_status_audit-server-4.json`
- `reports/fusion/qa/P2_FIX_audit-server-4_r896.md`
- `reports/fusion/qa/p2_tests_audit-server-4.txt`


## 5. 第二轮 handoff：UI3-16 / UI4-07 / R883-P2-6（已做服务端，等 UI 接）

### 5.1 新增 API 契约

- `GET /api/events`：保留默认 `limit=200`（上限 1000）；支持 `limit` / `offset`（`cursor` 是 offset 的整数字符串别名）。响应新增 `total`（当前筛选条件、切片前的总数）、`queue_count`（全局待复核队列数，与专用队列一致）、`offset`、`limit`、`has_more`、`next_offset`、`cursor`、`next_cursor`。`count` 仍是本页数组长度（旧客户端兼容）。
- `GET /api/events/review-queue`：同样支持 `limit/offset/cursor` 与 `has_more/next_offset/next_cursor`；`total` 是完整 pending 总数，**不再被 1000 cap 截断**。完整队列由 server 分页扫 `EventStore` 并逐条套 `review_loop._reasons` / confirmed 已复核 / `record_only` 同成员规则，返回字段与旧 `list_pending` 一致。
- `GET /api/events?review_queue=true`：与 `/api/events/review-queue` 同成员集合；`total` 为当前筛选（status/sample_id/severity/q）切片前数量，`queue_count` 为全局队列数。筛选后分页不重不漏。
- `GET /api/analysis_records`：保留默认 `limit=50`（上限 200）；支持 `offset`（及 `cursor` 别名）。新增 `total`（截断前全部记录数）、`offset`、`limit`、`has_more`、`next_offset`、`cursor`、`next_cursor`；`records/count` 旧字段不变。`limit<1`、`offset<0`、非整数、非法 cursor → 400（旧代码非法 limit 遥默认 50，本轮按测试要求改 400）。
- **未改 `ui/index.html`**；前端加载更多由 audit-ui-1 接。建议用 `next_offset`（或 `next_cursor`）翻页，判定 `has_more`；`total` 用于「共 N 条」。

### 5.2 实现位置

- `src/events.py`：`EventStore.list_events(..., offset=0)`（`LIMIT ? OFFSET ?`，默认 offset=0 兼容旧调用）；新增 `EventStore.count_events(...)`，与 list_events 同一 SQL 筛选条件返回 COUNT(*)。
- `app/server.py`：模块级 `_pagination_args(default_limit,max_limit)`；`create_app` 内新增 `_all_pending_review_events()`（分页扫描全量 EventStore，套 review 规则，去 1000 cap）和 `_filter_pending_events()`；`api_events`、`api_event_review_queue`、`api_analysis_records` 改用新契约。
- `tests/test_p2_server4_r896.py` 等旧断言中，`tests/test_events.py::test_event_api_does_not_rescan_reports_on_each_request` 与 S1-07 自愈冲突：已按新契约更名为 `...incrementally_syncs_new_report_without_restart`（首次 GET 导入 1 条，二次不重复）。本项是 S1-07 既定行为，第二轮随 pagination 回归一起发现并修正测试。

### 5.3 测试与红绿

- 新增 `tests/test_p2_pagination_server_r896.py` **24 条**：
  - `/api/events` 205 条：默认 limit=200 不变、total=205 不截断、has_more/next_offset；50 条翻 5 页无重无漏；cursor=200 等价 offset；`review_queue=true` 1005 条时 total/queue_count=1005，offset=1000 仍能取 5 条；非法 limit/offset/cursor → 400。
  - `/api/events/review-queue` 1005 条：total=1005（证明无 1000 cap），250 条分页 5 页无重无漏；非法参数 400。
  - `/api/analysis_records` 205 条：默认 50 条、total=205、offset 50/100/150/200 翻页 205 个 id 无重无漏、offset 超末尾空页但 total 保留；非法参数 400。
- 先红：新增测试在 server 改动前 **18 failed / 6 passed in 3.00s**；events.py 的 offset/count 改动不单独 green（当时 API 层仍旧）。
- 修后：`test_p2_pagination_server_r896.py` **24 passed in 4.35s**；含新测试的 21 文件最终回归 **386 passed, 2 skipped in 58.86s，exit 0**。
- 原始输出已追加到 `p2_tests_audit-server-4.txt`（含红基线 + 21 文件最终回归）。

### 5.4 状态

`p2_status_audit-server-4.json` 现 43 项（原 40 + UI3-16 + UI4-07 + R883-P2-6）。UI3-16、UI4-07、R883-P2-6 均标 `fixed`（**server 已修，等 UI 接**；reason 已写明）。S4-11 已在 §6 二轮接完；原 36 条最新计数：fixed 33 / already_fixed 3 / wontfix 0 / handoff 0。

### 5.5 第二轮变更文件

- `app/server.py`
- `src/events.py`
- `tests/test_p2_pagination_server_r896.py`（新，24 条）
- `tests/test_events.py`（旧 sync 断言按 S1-07 新契约更新）
- `reports/fusion/qa/p2_status_audit-server-4.json`（43 项）
- `reports/fusion/qa/P2_FIX_audit-server-4_r896.md`
- `reports/fusion/qa/p2_tests_audit-server-4.txt`


## 6. 第二轮补充：S4-11 server 接 cancel_event

- `app/server.py`：新增 `_R892_STREAM_CANCELS`；`api_stream_start` 为每个 job 建 `threading.Event`（不入 public payload），`grab_frames(..., cancel_event=stream_cancel_event)`；`api_stream_job_stop` 置位后立即返回 `stopping:true`（job.running→stopping）；`_runner` 捕获 `stream_ingest_r876.StreamCancelledError` → `status=stopped, phase=done, error=已取消采集, finished_at`，不返回部分帧、不伪装 done；prune 同时 pop cancel map。
- 新增测试 `tests/test_p2_stream_stop_server_r896.py::test_s4_11_stop_cancels_blocked_stream_capture_and_returns_stopped`：monkeypatch `grab_frames` 阻塞等待 `cancel_event.wait(2.0)`，调 `/api/stream/jobs/<id>/stop` 断言 <0.8s 返回、随后 job 状态 stopped/phase done/frames=[]/timeline=[]、无 event 字段。**红基线**：临时把 `stream_cancel_event` 置 None（等价旧 server 不传），1 failed（`seen["cancel_event"] is None`）→ 恢复后 1 passed in 0.36s。红基线原始输出已写入 p2_tests 文件。
- 最终 26 文件回归 **484 passed, 2 skipped in 76.37s，exit 0**（含 pagination 24 条、stream cancel 4 条、新 stop 测试、原 341 相关回归）。
- 状态 JSON 的 `R896-S4-11` 已由 handoff 改为 fixed；原 36 条计数更新为 **fixed 33 / already_fixed 3 / wontfix 0 / handoff 0**。


## 7. 全量回归兼容：S1-05 fixture 更新（fix-s105-test-compat）

**判定：S1-05 新合同正确，保留 eligibility filter。** runtime `bbox_fusion._registry_entries`（与 model_gateway.fusion_sources_from_registry）本来就要求 `capabilities` 含 `bbox`/`vision` 且 `fusion_source is not False`；缺 capabilities 的旧 registry user fixture 是过时契约，不应为兼容而放宽 filter（否则纯文本模型又会被当融合源）。

`tests/test_gui_model_accuracy_r816.py::test_fusion_sources_reads_model_registry_user_models` 的最小 fixture 更新（未删任何断言、未改其它文件）：

1. 两条 user registry 条目补 `"capabilities": ["vision"]`（API 视觉模型）与 `["bbox"]`（本地权重）——保留 S1-05 过滤器、不引入兼容特例。
2. 给 fixture 的 `weights/mine.pt` 建一个 stub 文件（该测试原本断言 local_model status=available / tested=true；S1-06 已让 `_fusion_status` 跟 runtime 的路径可用性走，缺失文件应为 missing_weights；补文件后原“tested + available”断言继续成立）。
3. `api_model["can_toggle"]` 断言由 True 改为 False：这条旧断言与 **S1-04 新契约**冲突——该测试显式断言 `config_source == "static-fallback"`（config 缺失/不可读），此时写接口必然 409，视图不能显示可编辑。保留断言（只改期望值），备注指向 S1-04。

**回归证明纯文本/fusion_source=false 被排除**：`tests/test_p2_server4_r896.py::test_s1_05_registry_filter_matches_runtime_eligibility` 同时放 `vision-ok`、`text-only`（capabilities=["text"]）、`no-fusion`（fusion_source=False），断言后两条不出现、counts.enabled==bbox_fusion.active_sources 数；本轮复跑包含在 207 passed 内。

验证：
- 原先失败单条：`tests/test_gui_model_accuracy_r816.py::test_fusion_sources_reads_model_registry_user_models` **1 passed in 0.27s**（fixture 改成 capabilities 后曾依次在 can_toggle、status 断言暴露旧契约，逐项最小改正后 pass）。
- 整个 `tests/test_gui_model_accuracy_r816.py`：**19 passed in 1.05s**。
- 相关 10 文件（model_accuracy + gui_controls + gui + ui_wave2 + p2_server4 + p2_pagination + gui_refresh + usermodel_flow + model_gateway + bbox_fusion）：**207 passed in 25.72s，exit 0**。
- 本轮未改 app/server.py、src/events.py 或 ui；只改 `tests/test_gui_model_accuracy_r816.py` 与产物。
