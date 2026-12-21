# 逐行代码审计 · r896 · server.py 第 1–1500 行（audit-server-1）

- 审计对象：`app/server.py` 第 **1–1500** 行（模块头 / 错误文案 / 内置静态数据 / 工具函数 / 融合来源展示 helper / 样本 ID 与 URL 校验 / 网关 helper / `create_app` 开头）。
- 方式：按行号分段**顺序通读**（1–300、301–700、701–1100、1101–1500）；可疑处只读跨文件核对调用方/运行时/测试，并在 `D:\XHHinfo\tmp` 写最小探针复现（未联网、未调模型、未改 app/src/ui/tests、未 commit、未删数据）。
- 用户 21:57 已改向：**不追准确率指标**，本报告只写 bug / 反人性设计 / 该有但没有 / 安全。本文不评价 56 张、pilot15 等任何数字。
- 旧审计：已读 `AUDIT_CODE_r883.md` / `AUDIT_SECURITY_r883.md` 的目录及相关条目；r883 已提过且现在仍在的标「r883 仍存在」，已修的未重复。

## 0. 结论摘要

| 级别 | 数量 |
|---|---:|
| P0 | 0 |
| P1 | 0 |
| P2 | 7 |

本段多为 helper / 自带数据 / 只读快照，**未发现 P0/P1**；7 条均为 P2（2 条 r883 仍存在 + 5 条新发现）。最值得先看：

1. **R896-S1-05 / 06**：`_load_registry_user_models` 的读取口径和 `bbox_fusion` 运行时不一致——纯文本/`fusion_source:false` 的模型会被 GUI 当「我的模型 / 融合来源」列出，API 类型的 `kind` 还被硬改成 `"user"`，导致 `runtime_available` 与运行时相反（已用最小探针复现）。
2. **R896-S1-03**：`_sanitize_note` 的盘符正则只认“前面不是字母数字下划线”的路径，“见D:\...”这类中文紧邻写法与 UNC 路径完全不打码，注释承诺的“不暴露本机绝对路径”被绕过（已用正则复现）。
3. **R896-S1-01**（r883 P2-15 仍存在）：`validate_llm_base_url` 仍只做字面量判断，`localhost.`、十进制 IP、DNS 解析/重定向都能绕过私网限制。
4. **R896-S1-04**：`fusion_sources.json` 不可读时整页横幅说“只读”，但用户模型行的 `can_toggle` 仍为 True，界面照常显示开关/权重按钮，点了必然 409。

### 总表

| ID | 级别 | 分类 | 标题 | 位置 | 状态 | 信心 |
|---|---|---|---|---|---|---:|
| R896-S1-01 | P2 | SECURITY | `validate_llm_base_url` 仅字面量判断，私网/回环可绕过 | app/server.py:1302-1317 | r883 仍存在（P2-15） | 确认（代码未变；旧审计已实测绕过） |
| R896-S1-02 | P2 | BUG | `_pending_review_count` 与 EventStore 复核队列口径仍不一致 | app/server.py:978-1001 | r883 仍存在（P2-8） | 确认 |
| R896-S1-03 | P2 | SECURITY | `_sanitize_note` 漏打码中文紧邻的盘符路径与 UNC 路径 | app/server.py:888-895 | 新 | 确认（正则探针） |
| R896-S1-04 | P2 | DESIGN | config 不可读时用户模型仍可编辑（`can_toggle=True`），点击必然 409 | app/server.py:1169-1170,1194-1196 | 新 | 确认 |
| R896-S1-05 | P2 | BUG | 「我的模型」未按 runtime 规则过滤 capabilities / `fusion_source`，纯文本模型被当成融合源 | app/server.py:1215-1291 | 新 | 确认（探针） |
| R896-S1-06 | P2 | BUG | registry 用户模型的 `kind` 被改成 `"user"`、status 另算，可用性与 runtime 相反 | app/server.py:1270-1284 | 新 | 确认（探针） |
| R896-S1-07 | P2 | BUG | 事件入库失败只在内存响应里，报告写盘后再塞 `event_error`；仅启动时 sync，重启前不自愈 | app/server.py:1497-1498（联动 3808-3836） | r883 仍存在（P2-14） | 确认 |

---

## 1. 详情

### R896-S1-01 ｜ P2 ｜ SECURITY ｜ `validate_llm_base_url` 仅字面量判断，私网/回环可绕过（r883 P2-15 仍存在）

- **位置**：`app/server.py:1302-1317`（`validate_llm_base_url`）
- **证据原文**（1304-1316）：
  ```python
  host = (parsed.hostname or "").lower()
  if parsed.scheme not in {"http", "https"} or not host:
      raise ValueError("接口地址必须是完整的 http(s) URL")
  if os.getenv("SAFETY_ALLOW_PRIVATE_LLM") == "1":
      return value
  if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local"):
      raise ValueError("默认禁止 localhost/链路本地接口；...")
  try:
      ip = ipaddress.ip_address(host)
  except ValueError:
      ip = None
  if ip is not None and (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved):
      raise ValueError(...)
  return value
  ```
- **触发条件**：本地服务可访问时，`POST /api/settings/test`（或保存设置）传 `base_url = http://localhost.:8000/v1`、`http://2130706433/...`，或指向解析到 127.0.0.1 的域名；`hostname` 仍是未 `rstrip(".")` 的字符串，`ip_address()` 对域名/十进制整数抛错后直接放行，也没有 `socket.getaddrinfo` 解析检查。
- **影响**：用户填自己的 Key 即可借 `/api/settings/test` 让服务端请求本机/内网地址做探测（原 r883 安全审计已实测 `localhost.` 被接受且解析到 127.0.0.1）。属盲 SSRF，单项风险取决于用户自行填写的地址，故维持 P2。
- **修法**：`host = host.rstrip(".").lower()`；对主机名做 `getaddrinfo`，任一结果落在 loopback/private/link-local/reserved 即拒；拒绝非规范 IPv4 写法（整数/十六进制/八进制）；对经 302 跳转后的最终地址再校验（urllib 默认会跟随跳转）。
- **测试建议**：参数化 `http://localhost.:8000/v1`、`http://2130706433/v1`、`http://0x7f000001/v1`、`http://[::ffff:127.0.0.1]/v1`、解析到 127.0.0.1 的域名，全部应 400；`SAFETY_ALLOW_PRIVATE_LLM=1` 时才放行。
- **信心**：确认（本轮静态确认代码未变；绕过为 r883 安全审计的实测结论）。

### R896-S1-02 ｜ P2 ｜ BUG ｜ `_pending_review_count` 与 EventStore 复核队列口径仍不一致（r883 P2-8 仍存在）

- **位置**：`app/server.py:978-1001`；对照 `src/events.py:140-142, 234-260, 280-296`
- **证据原文**（server.py 995-999）：
  ```python
  if str(finding.get("reviewer") or "").strip():
      continue
  status = str(finding.get("status") or "pending").strip().lower()
  if status in {"rejected", "resolved"}:
      continue
  n += 1
  ```
  events.py 258-260 用 `evt_ + uuid5("...:{report_id}:{identity}")` 生成 `event_id`；identity 是 `finding_id` 或内容签名（`_finding_signature`），同报告内两条同签名 finding 会 `ON CONFLICT` 合成一条事件（events.py:280-296）。`import_report` 的 INSERT 列里没有 reviewer（events.py:265-277）。
- **触发条件**：同一份报告里两条 finding 的 `finding_id` 相同，或没有 `finding_id` 且签名（risk_type/severity/.../bbox/track_id 等，见 events.py:110-137）相同；或 finding 带 `reviewer` 字段（导入时该字段不会写进 events 表，队列仍会显示）。
- **影响**：`summary.pending_review` / 结果卡片的「待复核」数与 `/api/events` 复核队列条数对不上；用户会以为少了一条或多了一条待办。
- **修法**：不要用 Python 另算一份——直接按 `EventStore._finding_identity` 去重后计数，或在 import 后回查 DB 队列数；`reviewer` 要么在 import 时写入事件表，要么不要用它在这里过滤。
- **测试建议**：构造同签名两条 finding 的报告，调用 `/api/analyze`（mock）后 `summary.pending_review == /api/events` 队列 count；再测带 `reviewer` 的 finding 的导入结果。
- **信心**：确认（r883 仍存在；本轮重新核对 events.py 未变）。

### R896-S1-03 ｜ P2 ｜ SECURITY ｜ `_sanitize_note` 漏打码中文紧邻的盘符路径与 UNC 路径（新）

- **位置**：`app/server.py:888-895`（`_LOCAL_PATH_RE` / `_sanitize_note`）
- **证据原文**（888-890）：
  ```python
  _LOCAL_PATH_RE = re.compile(
      r"(?<![\w:/])[A-Za-z]:[\\/][^\s，,；;。)\u4e00-\u9fff\"'<>]+"
  )
  ```
  893-895 注释称“把 notes 里的本机 Windows 绝对路径替换为占位词（不隐藏相对仓库路径）”。
- **触发条件**：notes/protocol 里盘符路径**紧跟在中文或其它 `\w` 字符之后**，如 `"模型见D:\XHHinfo\secret\a.txt"`、`"缓存在D:/XHHinfo/secret/a.json里"`。Python 的 `\w` 含 Unicode 中文，lookbehind 排除 `\w` → 不匹配。另：UNC 路径 `\\fileserver\lab\weights` 完全没有盘符，正则从不匹配。最小探针（`D:\XHHinfo\tmp\probe_sanitize_r896.py`）实测上述字符串**原样返回**。
- **影响**：`/api/fusion_sources` 的 `notes` 等字段会把本机绝对路径/内网共享路径原样回给浏览器并显示在页面上，违背函数注释和 r838 的“不暴露本机绝对路径”承诺。当前 `configs/fusion_sources.json` / `model_registry.json` 里的 notes 没有这类绝对路径（仅 `baseURL` 是正常 https），属**潜在泄漏**，故 P2。
- **修法**：lookbehind 改为只排除 `[A-Za-z0-9_:/\\]`（不把中文当同词一部分），并另加 UNC 规则 `\\\\[^\\/\s]+[\\/][^\s，,；;。)\u4e00-\u9fff\"'<>]+`；两套斜杠都要覆盖。
- **测试建议**：对 `"见D:\\x\\a.txt"`、`"缓存在D:/x/a.json里"`、`"\\\\server\\share\\w.pt"` 断言替换；对相对路径 `weights/a.pt`、URL `https://api.x.com/v1` 断言不动。
- **信心**：确认（正则探针复现）。

### R896-S1-04 ｜ P2 ｜ DESIGN ｜ config 不可读时用户模型仍可编辑（`can_toggle=True`），点击必然 409（新）

- **位置**：`app/server.py:1169-1170`（`can_edit`），`1194-1196`（`can_toggle` / `can_edit_weight`）；联动 `2601-2605`（`editable_reason`）、`2776-2778`（写入口 409）、`ui/index.html:2638-2653`（渲染只认 `can_toggle`）。
- **证据原文**（1169）：
  ```python
  can_edit = (is_user or config_loaded) and status != "excluded"
  ```
  2601-2604 在 `not config_loaded` 时写的是“仅可浏览；恢复 config 后才能在线开关/调权”；2776-2778 的 `_fusion_load_for_write(auto_init=False)` 在 config 缺失/损坏时直接 `return {"ok": False, "error": err}, 409`。UI 的 `renderFusionItem` 用 `const canEdit = s.can_toggle === true || s.can_edit_weight === true;` 决定是否画开关/权重控件，没有再用顶层的 `weights_editable` 兜底（只会另画一条“仅可浏览”横幅）。
- **触发条件**：`configs/fusion_sources.json` 被误删、手改成非法 JSON 或读失败（`config_source=static-fallback`），同时 `configs/model_registry.json` 里有用户模型，或「模型设置」能合成 `user_model:...` 这一行 → `_fusion_source_view(..., config_loaded=False)` 对 `is_user=True` 仍返回 `can_edit=True`。
- **影响**：页面顶部说“只读”，但「我的模型」卡片照常显示「停用 / 保存权重」，用户点了每次都是 409「configs/fusion_sources.json 不存在…无法在线编辑」。自相矛盾且白费操作；也让本应“静态兜底只读”的约定失效。
- **修法**：`can_edit = bool(config_loaded) and status != "excluded"`（用户模型也一样；若要允许改 registry，则 PATCH 需在 config 不可读时也能单独写 registry，而不是 409）。可顺带在 `weights_editable=False` 时让 UI 强制只读。
- **测试建议**：损坏 config + 含 registry 用户模型 → `GET /api/fusion_sources` 的 user rows `can_toggle` 为 False；PATCH 该行返回 409；正常 config 下仍为 True。
- **信心**：确认（纯代码路径，未需运行服务）。

### R896-S1-05 ｜ P2 ｜ BUG ｜ 「我的模型」未按 runtime 规则过滤 capabilities / `fusion_source`，纯文本模型被当成融合源（新）

- **位置**：`app/server.py:1215-1291`（`_load_registry_user_models`，尤其 1234-1245）；对照 `src/bbox_fusion.py:778-810, 823-830`、`src/model_gateway.py:770, 785`
- **证据原文**（server.py 1239-1245）：
  ```python
  is_user = (
      entry.get("user_added") is True
      or str(entry.get("source") or "").strip().lower() == "user"
      or origin.startswith("user_")
  )
  if not is_user:
      continue
  ```
  — 此外没有任何 `capabilities` / `fusion_source` 判断。而 `bbox_fusion._registry_entries` 在 790-791 行 `if not ({"bbox", "vision"} & set(caps_l)): continue`，801-802 行 `if raw.get("fusion_source") is False: continue`；`model_gateway.add_user_model` 在 770 行把纯文本模型写成 `fusion_source=False`（测试 `tests/test_model_gateway_r816.py:555` 明确断言“纯文本不进多路”）。
- **触发条件**：通过 `model_gateway.add_user_model(..., capabilities=["text"])` 登记一个纯文本聊天模型（或手工在 `model_registry.json` 加 `fusion_source:false` 的用户条目）。registry 里 `user_added=True`，但 capabilities 只有 `text`。
- **影响**：`GET /api/fusion_sources` 的 `user_models` 会多出这个纯文本模型，UI 显示“我的模型 · 可开关 / 本地多路融合”，用户可调权重，并以为它在参与 bbox 融合；运行时 `bbox_fusion.load_sources()` 却直接跳过它。探针复现：临时 registry 里放 `text_only_model`（text、fusion_source false）和 `api_vision_no_env`，server 返回 2 条，`bbox_fusion.load_sources` 只返回后者。计数（我的模型 N 路/已启用 N 路）也被虚增。
- **修法**：与运行时共用一套规则——直接复用 `bbox_fusion._registry_entries`（或 `model_gateway.fusion_sources_from_registry`）做过滤/规范化，至少加 `if raw.get("fusion_source") is False: continue` 和 `if not ({"bbox","vision"} & caps): continue`。
- **测试建议**：临时 registry 写入 text-only / fusion_source:false / vision 三类用户模型 → `/api/fusion_sources.user_models` 只应出现 vision 的那条；与 `bbox_fusion.load_sources` 名单逐项相等。
- **信心**：确认（探针复现）。

### R896-S1-06 ｜ P2 ｜ BUG ｜ registry 用户模型的 `kind` 被改成 `"user"`、status 另算，可用性与 runtime 相反（新）

- **位置**：`app/server.py:1270-1284`（`_load_registry_user_models` 的返回 dict；`"kind": "user"` 在 1276 行）；对照 `src/bbox_fusion.py:812-816, 903-916`
- **证据原文**（1270-1284）：
  ```python
  kind = str(entry.get("kind") or "local_weights")
  ...
  "family": "user", "kind": "user", "source_type": "user",
  ...
  "local": kind != "api",
  "tested": tested,
  ...
  "status": "available" if tested else "untested",
  ```
  原始 `entry["kind"]` 只用来算 `local`，返回给 `_fusion_source_view` 的却是硬编码 `"user"`。于是 `_fusion_source_view` 1137 行的 `kind_norm` 永远是 `"user"`，1139-1150 的 api-key / preds 检查都走了 `weights_ok is None and preds_ok is None → runtime_available = True` 的兜底；而 `bbox_fusion._is_available` 对 `kind=="api"` 会检查 `api_key_env`，对声明了 `preds_path` 的会要求文件存在。另：tested 只读 `tested_accuracy_ref.tested`（1246-1248），bbox_fusion 在 812-816 行还会退到顶层 `tested` 或 ref 里的数值。
- **触发条件**：registry 用户模型 `kind:"api"`、`capabilities:["vision"]`、`tested_accuracy_ref.tested:true`、`api_key_env` 指向不存在的环境变量（或声明了不存在的 `preds_path`）。
- **影响**：探针（`D:\XHHinfo\tmp\probe_registry_snake_r896.py`）实测：相同临时 registry，server 视图 `kind=user / local=False / status=available / runtime_available=True`，而 `bbox_fusion.available_sources()` 返回 `{'api_user_snake': False}`。页面据此不打“运行时不可用”标签（`ui/index.html:2627` 只在 `runtime_available === false` 时加），用户会以为该路可以融合；`cache_missing` 警告也不会出现。`kind` 字段本身也与实际不符。
- **修法**：保留原 `kind`（api / local_weights / local_endpoint），按 `_fusion_status` + `_fusion_source_view` 的同一套路径判断 `runtime_available`/`cache_missing`；`tested` 与 bbox_fusion 的兜底一致（先顶层 `tested`，再 ref.tested，再看 ref 数值）。
- **测试建议**：上例的最小单测：断言 `view["kind"]=="api"`、`view["runtime_available"] == bbox_fusion.available_sources(...)[id]`；再补 preds_path 缺失时应为 `cache_missing=True`。
- **信心**：确认（探针复现）。

### R896-S1-07 ｜ P2 ｜ BUG ｜ 事件入库失败只在内存响应里，报告写盘后再塞 `event_error`；仅启动时 sync，重启前不自愈（r883 P2-14 仍存在）

- **位置**：`app/server.py:1497-1498`（`create_app` 里唯一一次 `event_store.sync_reports(sessions_dir)`）；联动 `3808-3813`（先写报告 JSON）、`3833-3836`（写完之后才 try import / 设 `event_error`）。
- **证据原文**：
  - 1497-1498：`event_store = EventStore(...); event_store.sync_reports(sessions_dir)` —— 全文件仅此一处调用（已 grep 确认）。
  - 3808-3813：`report_path.write_text(json.dumps(payload, ...))` 先于 import。
  - 3833-3836：`try: event_store.import_report(...) except Exception as err: payload["event_error"] = f"事件入库失败：{err}"` —— 没有再写回 JSON，也没有 `logger.exception`；`ui/index.html` 里 grep 不到 `event_error`。
- **触发条件**：`/api/analyze` 已写报告后，`import_report` 因 SQLite 锁 / 磁盘抖动 / 库损坏失败。
- **影响**：新报告已在磁盘，但不在事件库/人审队列；本次响应里的 `event_error` UI 不读，用户完全无感。`sync_reports` 只在启动时跑，重启前不会自愈——刚出的风险条目会从复核台“消失”，复核漏掉。属局部数据/队列一致性风险，故 P2。
- **修法**：把 `event_error` 写进报告 JSON + 记 `logger.exception`，UI 展示；`import_report` 失败后安排重试；`/api/events` 读取前做增量 `sync_reports`（或单独维护待入库队列）。
- **测试建议**：monkeypatch `event_store.import_report` 抛异常 → 断言报告 JSON 里可读到 `event_error`、接口响应包含它；恢复后再请求 `/api/events` 能自动补齐该报告（不重启）。
- **信心**：确认（r883 仍存在；本轮 grep 复核）。

---

## 2. 未计入正式 finding 的低置信观察

- `safe_sample_id`（1294-1299）与 `_find_report_json`（5799-5806）用 `[\w.-]+` 且只排除 `.`/`..`。在 Windows 上 `"..."` 能通过，`(sessions_dir / "...")` 会解析到 `sessions` 目录本身；`"NUL"` 会解析到设备（探针 `D:\XHHinfo\tmp\probe_sample_id_r896.py` 实测 `exists=True`）。但上传入口已用 `normalize_sample_stem` 把尾点/非法字符清掉，当前没找到“可用 `...` 命中真实报告”的利用路径，所以只建议加固（拒绝 Windows 保留名/结尾点、限制长度），**不单列 P2**。
- `llm_error_code`（147-176）在状态码为 0 时会把含 `json` 子串的任意报错误判成 `json_parse`（如文案里出现 `llm_config.json`）；纯提示文案误差，无功能破坏，未列。
- `_fusion_status`（1052-1107）对 `raw=="missing_weights"` 等状态不做“文件已恢复”的复查（会一直显示权重缺失直到改 config）；当前 config 不用该状态，属边角，未列。

## 3. 已读行号范围 / 未覆盖

- **已通读**：`app/server.py` **1–1500**（连续、无跳读）：
  - 1–300：imports、错误码/人话表、`llm_error_code`/`error_payload`、`AI_OVERVIEW_STATIC` 开头
  - 301–700：`MODEL_ACCURACY_STATIC`（参考表/rows）
  - 701–1100：参考表余部、`FUSION_SOURCES_FALLBACK`、`_sanitize_note`、`_fusion_*_health`、`_local_weights_info`、`_pending_review_count`、`normalize_sample_stem`、`_analysis_report_from_payload`、`_fusion_status`
  - 1101–1500：`_fusion_source_view`、`_builtin_for_settings_model`、`_load_registry_user_models`、`safe_sample_id`、`validate_llm_base_url`、`resolve_labels_path`、报告图片来源/视频帧来源解析、网关 helper、`create_app` 开头（至 1500）
- **未覆盖（他人负责）**：`app/server.py` **1501–5946**（路由与主流程，由 server2/3/4 审），以及 `src/`、`ui/index.html`、`tests/` 的逐行审查。
- **只为核对调用/影响而读的跨文件片段**：`src/events.py:136-170, 234-303`；`src/bbox_fusion.py:700-949`；`src/model_gateway.py:745-814`；`src/models.py` 的 `AnalysisReport` 定义；`ui/index.html:2619-2653, 2898-2940`；`tests/test_wiring_mainpath_r884.py:760-800`、`test_model_gateway_r816.py` 相关断言行；`configs/fusion_sources.json`、`configs/model_registry.json` 只读检查。
- **最小探针（只读，位于 tmp）**：`D:\XHHinfo\tmp\probe_sanitize_r896.py`、`probe_sample_id_r896.py`、`probe_registry_r896.py`、`probe_registry_snake_r896.py`（后者在 tmp 建临时项目目录，未动项目文件）。
- **未做**：没有启动服务或联网调模型；没有修改 `app/`、`src/`、`ui/`、`tests/`；没有 commit、删除数据或打印 `.env`/密钥。

---

## 4. 审计后复核（r896 P2 修复轮，供终稿去重）

提交本报告后，lead 广播 `p2-audit-server-4` 提到顺手修了 R883-P2-6 等。我据广播只读复核了**当前工作区**（未运行服务/全量测试，改动不是我做的），确认下面 7 条都已在后续 P2 轮被修（原审计结论按当时快照保留，终稿请按“已修”记，避免重复派活）：

| ID | 审计时 | 复核时状态 | 当前证据 |
|---|---|---|---|
| R896-S1-01 | P2 | fixed | `validate_llm_base_url` 已 `rstrip(".")`、支持 IPv4-mapped/multicast/unspecified/非 global 判断、对 `getaddrinfo` 每个解析地址检查、补 `inet_aton` 整数写法；`tests/test_p2_server4_r896.py:59,64` (`test_s1_01_*`) |
| R896-S1-02 | P2 | fixed | `_pending_review_count(findings, review_loop=None)` 用 `_finding_identity` 去重、不再按 finding.reviewer 过滤、传 `review_loop._reasons`；测试同文件 `:75` |
| R896-S1-03 | P2 | fixed | `_LOCAL_PATH_RE` lookbehind 只排除 ASCII `[A-Za-z0-9_:/\\]`，新增 `_UNC_PATH_RE`；测试 `:90` |
| R896-S1-04 | P2 | fixed | `can_edit = bool(config_loaded) and status != "excluded"`；测试 `:99` |
| R896-S1-05 | P2 | fixed | `_load_registry_user_models` 增加 capabilities（bbox/vision）与 `fusion_source is False` 过滤；测试 `:109` |
| R896-S1-06 | P2 | fixed | 返回 dict 改回 `"kind": kind`（保留原始 api/local_weights/local_endpoint）；注释与测试 `:123` |
| R896-S1-07 | P2 | fixed | `import_report` 失败后 `event_error` 写回报告 JSON + `logger.exception`；`/api/events` 读取前 `event_store.sync_reports(sessions_dir)`（另见 4197/4232 行两处）；未见同名回归测试，属代码复核 |

- 结论：**截至复核，7/7 已修**（6 条有 `test_p2_server4_r896.py` 的 s1 命名回归测试，S1-07 为代码复核未找到直接断言）。
- 复核方式：grep 当前 `app/server.py` 对应函数 + 读 `tests/test_p2_server4_r896.py` 测试名；未重跑 pytest。
