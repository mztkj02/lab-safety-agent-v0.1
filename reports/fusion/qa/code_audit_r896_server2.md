# 代码审查 r896 · app/server.py 1501–3000（server2）

- 审查员：audit-server-2
- 范围：`app/server.py` 1501–3000（`create_app` 内：静态路由 / twin 路由、`/api/status`、`/api/settings`、`/api/settings/test`、prompt_templates、`/api/ai_overview`、`/api/model_accuracy`、`/api/fusion_sources` 及在线开关/调权/回滚）
- 只读；未改 app/src/ui/tests，未联网调模型，未打印 .env/Key，未 commit，未删数据。
- 逐行 read：1501–1800、1801–2080、2081–2380、2381–2700、2701–3000，共 **1500 行**。全部连续读完。
- 辅助只读到调用点：`app/server.py:1052–1291,1294–1317,1470–1509,3001–3034`；`src/llm.py:1–180,215–244`；`src/prompt_templates.py:1–596`；`src/bbox_fusion.py:700–829,850–965,960–1055`。**未逐行**职责外的 `app/server.py:1–1500 / 3001–5946`、其余 src、tests、前端。
- 办法：静态逐行 + 10 条新发现的临时项目副本最小复现（`D:\XHHinfo\tmp\audit_server2_repro.py`、`audit_server2_weight.py`；全部 Flask test_client 或纯函数，无网络调用）。
- 未查准确率分数；未跑全量 pytest；未与线上旧进程交互。

## 总表

新发现 10 条（P1 1、P2 9），r883 仍存在 3 条（均 P2）；总计 **P0 0 / P1 1 / P2 12**。

| ID | 优先级 | 分类 | 标题 | 位置 | 信心 |
|---|---|---|---|---|---|
| S2-01 | P1 | DESIGN | 新建同名模板静默覆盖旧正文，无警告无恢复入口 | app/server.py:1823-1854 | 确认 |
| S2-02 | P2 | BUG | registry excluded 用户模型仍可启用/调权，运行时却永远跳过 | app/server.py:2816-2917 | 确认 |
| S2-03 | P2 | BUG | registry 运行时不合格模型仍计入「已启用」，计数虚高 | app/server.py:2405-2428,2659-2664 | 确认 |
| S2-04 | P2 | BUG | 子串匹配把另一个模型当成「当前设置」，当前模型未入融合 | app/server.py:2244-2254,2448-2456 | 确认 |
| S2-05 | P2 | BUG | 切到另一目标后多步回滚历史被丢，之前的改动无法回滚 | app/server.py:2155-2182 | 确认 |
| S2-06 | P2 | DESIGN | env+config 双 Key 时仅勾选覆盖也强制重输 Key | app/server.py:1673-1674 | 确认 |
| S2-07 | P2 | BUG | 未持久化的 env 设置模型被计入 enabled，运行时并不加载 | app/server.py:2441-2488,2659-2664 | 确认 |
| S2-08 | P2 | DESIGN | 停用 Kimi 后免责声明仍写死「默认启用」、kimi_in_default_fusion 仍 true | app/server.py:2634-2638,2655 | 确认 |
| S2-09 | P2 | BUG | 换模型保存时 .bak 是中间态（旧+新同时 enabled），手工恢复会双重计权 | app/server.py:2292-2334 | 确认 |
| S2-10 | P2 | BUG | registry 旧 weight 使页面/调权读 weight_for_fusion、运行时读 weight，调权不生效 | app/server.py:1265-1269,2878-2885 | 确认 |
| S2-11 | P2 | SECURITY | settings/test 裸 urlopen：无内网直连、302 跨源带 Key（r883 仍存在） | app/server.py:1765 | 确认 |
| S2-12 | P2 | BUG | /api/twin 非对象 JSON 触发 AttributeError→500（r883 仍存在） | app/server.py:1547-1549 | 确认 |
| S2-13 | P2 | SECURITY | Origin:null 仍放行、prompt_templates/copy 仍允许无 JSON 简单 POST（r883 仍存在） | app/server.py:1522-1526,1870-1872 | 确认 |

---

## 新发现详情

### S2-01 · P1 · DESIGN · 新建同名模板静默覆盖旧正文

- **位置**：`app/server.py:1823-1854`（主）；`src/prompt_templates.py:383-405`、`ui/index.html:4057-4067`（证据链）。
- **证据原文**：`template_id = data.get("id")`；新建时是 `None`，随后 `saved = prompt_templates.save_user_template(..., template_id=template_id, ...)`。模块在 `template_id is None` 时按名字找旧条目：`if _name_key(entry["name"]) == key: existing = entry; break`，随后 `existing.update({... "text": text ...})`。服务端 `created = bool(saved.pop("created", False))` 只是回传；前端 `const saved = await api('/api/prompt_templates', ...)` 后不读 `saved.created`，直接显示「已保存到「我的模板」」。既有测试 `tests/test_prompt_presets_r868.py:490-496` 也把「同名覆盖：不新增，id 不变」写成期望（created=False）。
- **触发**：「我的模板」已有名为 X 的模板；点「＋ 新建我的模板」，输入同名 X 和新正文保存（前端不发 id）。
- **影响**：旧模板的 task/text/provider/model/notes 整条被覆盖，只剩一条；响应 created=false 而 UI 当成功新建。用户以为新建了第二份，实际丢了原提示词；页面没有覆盖确认、没有撤销，也没有从 .bak 恢复的 UI 入口。模板库未接流水线，所以不是 P0，但仍是用户内容丢失，定 P1。
- **修法**：分开「新建」与「更新」：无 id 且同名 → 409 或返回带 conflict 标记，要求显式 overwrite=true / 原 id；更稳的是新建永远分配新 id、名称可重复或自动加后缀。UI 至少要处理 created=false 并弹确认。只有带 id 才更新。
- **测试建议**：先建 name=X 的 user 模板，再无 id POST 同名 X 且 text 不同；断言默认 409 且旧 text 保留；带 overwrite=true 或原 id 才更新；前端不把 created=false 显示成「已保存」。
- **信心**：确认（服务端逻辑 + 测试已证，UI 未在浏览器动态点）。

### S2-02 · P2 · BUG · excluded registry 用户模型仍可启用/调权，运行时永远跳过

- **位置**：`app/server.py:2816-2917`（仅 config 分支有 excluded 拒绝）；`app/server.py:1215-1291`（registry 视图不带 excluded）；运行时 `src/bbox_fusion.py:951-953`。
- **证据原文**：配置分支 `if _fusion_status(entry, project_root) == "excluded" or entry.get("excluded") is True: return ... 400`；registry 分支从 `# registry 用户自加模型：...` 直接读 `entry` 写 `enabled` / `weight_for_fusion`，全程没有 excluded 检查。`_load_registry_user_models` 的返回字段列表（1271-1289）没有 `excluded`。运行时 `if not s.get("enabled", True) or s.get("excluded"): continue`。
- **触发**：在 `configs/model_registry.json` 放 user_added=true、capabilities 含 vision/bbox、`excluded:true` 的用户条目。GET `/api/fusion_sources` 给 `enabled:true, can_toggle:true, status:"untested"`；POST `/api/fusion_sources/weight` `{name:"mock_ex", weight:0.8}` 返回 200、`changed:["weight"]`，registry 写入 `weight_for_fusion:0.8` 且 `excluded` 仍 true，`active_sources` 仍不含它（临时副本已复现）。
- **影响**：页面承诺「已排除 excluded 不可在线启用/调权」被绕过；用户看到可调、调完成功，融合结果却完全不变。
- **修法**：registry 分支写前同样检查 excluded；视图归一（`_load_registry_user_models` / `_fusion_source_view`）带出 excluded 并为这些源设 `can_toggle=false, can_edit_weight=false, status=excluded`。统一用 `_fusion_status`，不要只走 config 分支。
- **测试建议**：registry user 条目加 excluded=true；GET 断言 status=excluded 且不可编辑；POST toggle/weight 断言 400 且 registry 字节不变；active_sources 不含。
- **信心**：确认。

### S2-03 · P2 · BUG · registry 运行时不合格模型仍计入「已启用」，计数虚高

- **位置**：`app/server.py:2405-2428, 2659-2664`；`app/server.py:1215-1291`；`src/bbox_fusion.py:790-808,951-953`。
- **证据原文**：`for item in registry_user_raw: ... config_user_raw.append(item)` 没有按 capabilities / fusion_source 筛；`"enabled": sum(1 for item in sources if item["enabled"])` 直接汇总。运行时 `_registry_entries` 要求 `{"bbox", "vision"} & set(caps_l)` 且 `if raw.get("fusion_source") is False: continue`。
- **触发**：registry 用户条目 `enabled:true, capabilities:["vision","bbox"]` 但 `fusion_source:false`（或 capabilities 空）。GET 列表仍显示它 enabled/can_toggle；最小复现 `counts.enabled=5`，`bbox_fusion.active_sources` 实为 4 路（多算 1 路从不加载）。
- **影响**：融合页「已启用 N 路」与真实融合来源不一致；在这条上点开关/调权返回成功但运行时不生效，用户无法解释融合结果为何不变。
- **修法**：服务端共用运行时 eligibility 规则；不合格条目不计入 enabled，或单列 ineligible/skipped 原因并设 can_toggle=false。
- **测试建议**：分别设 fusion_source=false、capabilities=[]、excluded=true，GET 断言不可计入 enabled；断言 `counts.enabled == len(bbox_fusion.active_sources(...))`。
- **信心**：确认。

### S2-04 · P2 · BUG · 子串匹配把另一个模型当成「当前设置」，当前模型未入融合

- **位置**：`app/server.py:2244-2254, 2448-2456`。
- **证据原文**：`if en.lower() == name or (em and em == low_model) or low_model in en.lower() or low_model in el:`；registry 同样 `(iname == name or low_model in iname)`；GET 也 `low_model in str(entry.get("name") or "").lower() or ... label ...` 后 `matched["configured_current"] = True`。
- **触发**：`configs/fusion_sources.json` 的 `user_models` 已有 `user_model:zhipu:glm-4v-flash-9b`（model=`glm-4v-flash-9b`）；模型设置保存 `glm-4v-flash`。POST 返回 200，但 `fusion_user_model={"action":"kept","reason":"existing_user_entry","name":"user_model:zhipu:glm-4v-flash-9b"}`；GET 把 9b 条目标成 configured_current=true，真正的 glm-4v-flash 条目没创建。
- **影响**：当前设置徽标打到另一模型；用户以为已自动纳入，融合实际指向模型名/权重不同的条目。gemini-2.5-flash-lite、gpt-4o-mini 这类前缀相同名称都有同类碰撞。
- **修法**：去重只用规范化后的**精确 model 相等**（或 name 精确相等），删掉 `low_model in ...` 的模糊匹配；如需提示，单列 warning，不能修改 configured_current；也不要跨 provider 匹配。
- **测试建议**：放 `glm-4v-flash-9b` 旧用户条目，保存 `glm-4v-flash`；断言 added、新条目存在、只有它 configured_current，旧条目不动。再测 name 含当前模型名但 model 不同的情况。
- **信心**：确认。

### S2-05 · P2 · BUG · 切到另一目标后多步回滚历史被丢

- **位置**：`app/server.py:2155-2182`（写入历史）；消费 `2975-3017`。
- **证据原文**：`if isinstance(prev, dict) and prev.get("target") == meta.get("target"):` 才沿用旧 history，否则 `hist=[]`，只把本次 backup_copy 追加；回滚只取 `meta.get("history", [])`。
- **触发**：先 toggle config 源 `kimi_vlm`（history A），再对 registry 用户模型调权（target 变成 model_registry，A 栈被覆盖）。首次 rollback 只恢复 registry 操作，`remaining_rollbacks=0, backup_available=false`；第二次 rollback 404。临时副本实测 `configs/backups` 和 `fusion_sources.json.bak` 仍在，接口却称没有可回滚备份。
- **影响**：界面「回滚上次改动」/多步回滚对跨文件操作失效；上一次对另一目标的改动无法从 UI/API 撤，备份还在磁盘上但没入口；用户只能手工恢复，容易选错快照。
- **修法**：history 按 target 分栈（`{"fusion_sources":[...],"model_registry":[...]}`），或每项带 target，由最近时间选择并弹栈；保留另一目标历史不覆盖。
- **测试建议**：交替 toggle config、weight registry，各一次后连续 rollback 两次；断言两个文件都回原名、remaining 计数正确；再验证一个目标 no-op 不丢另一目标历史。
- **信心**：确认。

### S2-06 · P2 · DESIGN · env+config 双 Key 时仅勾选覆盖也强制重输 Key

- **位置**：`app/server.py:1673-1674`（前文 1659、1653-1670）。
- **证据原文**：1659 已 `validate_llm_settings(data, saved_key if placeholder else "")` 并带入 saved_key；1673 仍无条件 `if settings.get("override_env") and os.getenv("SAFETY_LLM_API_KEY") and placeholder: raise ValueError("启用页面覆盖环境变量时必须重新输入 API Key，避免把环境变量中的 Key 复制到配置文件")`，没检查 saved_key 是否已存在/同 base_url。
- **触发**：llm_config 已有同 base_url 的可用 Key + 进程也设了 SAFETY_LLM_API_KEY；用户勾「覆盖环境变量」留空 Key 保存。最小复现：先无 env 保存 dummy Key（200），再设 dummy env Key、同 base_url/空 api_key/override_env=true → 400「启用页面覆盖环境变量时必须重新输入 API Key…」（未打印真实 Key）。
- **影响**：用户只是把已保存的页面 Key 设为生效，却要找回并重输只能看掩码的 Key；实际落盘 Key 来自 saved_key，不会复制 env Key，拒绝理由不成立。像「保存坏了」。
- **修法**：只有「最终 Key 将来自 environment 且 placeholder」才要求重输；先确认 `same_as_saved and saved_key`，允许 override_env 切换保留 config saved key。
- **测试建议**：env 设 dummy 值、config 放同 URL 的 dummy saved Key；POST override_env=true 且 api_key 为空；断言 200、config api_key 未变成 env 值、public settings 只显示 ********。
- **信心**：确认。

### S2-07 · P2 · BUG · 未持久化 env 设置模型被计入 enabled，运行时并不加载

- **位置**：`app/server.py:2441-2488, 2659-2664`（合并 2507、2490-2507）。
- **证据原文**：settings_added 为真时 append 一个合成 dict，`"enabled": not bool(builtin_hint)`（当前模型通常 true），在 sources 中；`"enabled": sum(1 for item in sources if item["enabled"])`。合成条目未写入 `configs/fusion_sources.json` 的 user_models。
- **触发**：干净临时项目，无 llm_config、无 config user_models；设 `SAFETY_LLM_API_KEY=dummy-env`、`SAFETY_LLM_MODEL=glm-4v-flash`、`SAFETY_LLM_PROVIDER=zhipu`。GET 返回 `counts={builtin:8,user:1,enabled:5}`、合成行 configured_current=true；`bbox_fusion.active_sources` 实际 4 路。
- **影响**：融合页「已启用 5 路」与真实 4 路不一致；用户会误以为 env 设置模型已在融合中投票。
- **修法**：把「已配置未持久化」标成 pending/not_persisted，不计入 enabled；或让运行时真实加载（二选一）。counts 只统计 persisted/available 的源。
- **测试建议**：env 设 key + 非默认模型但不保存 settings，断言该行不计入 enabled，`counts.enabled == len(active_sources)`；保存 `/api/settings` 后再断言持久化且 +1。
- **信心**：确认。

### S2-08 · P2 · DESIGN · 停用 Kimi 后免责声明仍写死「默认启用」，kimi_in_default_fusion 仍 true

- **位置**：`app/server.py:2634-2638, 2655`（依据 2551-2563）。
- **证据原文**：disclaimer 是静态字符串 `...Kimi Code 已获授权纳入融合（当前 config 默认启用 kimi_vlm）...`，不读 enabled；`"kimi_in_default_fusion": bool(exploratory_view and exploratory_view.get("includes_kimi"))` 来自 exploratory_pilot15 的 recipe_sources / kimi_loo_delta，与当前实际 enabled sources 无关。UI `ui/index.html:2914` 原样展示 disclaimer。
- **触发**：POST toggle `{name:"kimi_vlm", enabled:false}` 后 GET：`kimi_vlm.enabled=false`，但 `kimi_in_default_fusion=true`，disclaimer 仍含「当前 config 默认启用 kimi_vlm」。临时副本已复现。
- **影响**：用户刚停用 Kimi，下一次加载就说默认启用并参与默认融合；与真实配置矛盾。
- **修法**：按实际 view 推导（如 `kimi_enabled = any(v['name']=='kimi_vlm' and v['enabled'] and v['runtime_available'] ...)`），disclaimer 用当前状态拼；无稳定消费者的 kimi_in_default_fusion 就删或按 enabled 算。
- **测试建议**：toggle false 后断言字段 false、免责声明不再说默认启用；toggle true 恢复；无 exploratory_pilot15 时也按 enabled。
- **信心**：确认。

### S2-09 · P2 · BUG · 换模型保存时 .bak 是中间态（旧+新同时 enabled）

- **位置**：`app/server.py:2292-2334`（备份函数 2006-2044；记录 2348-2356）。
- **证据原文**：2293-2295 先 `_fusion_backup_file(...)` 得 snapshot，再 `bbox_fusion.add_user_model(...)`；2317-2333 为停用旧 settings 条目读 raw2 并在 `_fusion_write_config(raw2)` 中**再次**调用 `_fusion_backup_file`，固定 `.bak` 被覆成「新条目已启用、旧条目仍启用」的中间态；history 只记录 snapshot[1]（正确时间戳副本）。
- **触发**：先保存 glm-4v-flash（zhipu），再保存 qwen-vl-test（custom），均 override_env=true、Key 非空。实测 current user_models = [glm:false, qwen:true]；`configs/fusion_sources.json.bak` = [glm:true, qwen:true]（临时副本）。
- **影响**：文档称写前备份 `.bak`，但本次操作边界的 .bak 非真实写前态；按 .bak 手工恢复会让旧/新模型同时 enabled，导致两路重复加权，且与 last_edit 的时间戳副本不一致，排障会选错版本。
- **修法**：一次用户操作只做一次写前快照：把「停用旧 settings 条目 + 添加新条目」合并成同一 raw 一次 `_fusion_write_config`；或内部第二次写入复用 raw2、不调用 `_fusion_backup_file` 覆写 .bak（必要时恢复原 .bak）。
- **测试建议**：连续保存两个模型后断言 `.bak == 操作前状态`（旧 enabled 无新条目）；用 last_edit.backup 与 .bak 分别恢复后 active_sources 都等于操作前、不重复。
- **信心**：确认（r855 现有测试只检查 current 与 rollback，不查 .bak）。

### S2-10 · P2 · BUG · registry 旧 weight 使页面/调权读 weight_for_fusion，运行时读 weight

- **位置**：`app/server.py:1265-1269, 2878-2885`；运行时 `src/bbox_fusion.py:726`。
- **证据原文**：server 读 `raw_weight = entry.get("weight_for_fusion")`（缺省 user_weight）、调权只写 `entry["weight_for_fusion"] = new_weight`；运行时 `raw_weight = entry.get("weight", entry.get("weight_for_fusion", default_weight))` 优先 `weight`。
- **触发**：registry 用户条目带旧字段 `"weight": 0.8`（无 weight_for_fusion），capabilities 含 vision/bbox。实测 GET 视图 weight=0.3 而 runtime load_sources weight=0.8；POST /api/fusion_sources/weight to 0.6 返回 200，视图 0.6、runtime 仍 0.8，registry 同时留下 weight=0.8 与 weight_for_fusion=0.6。
- **影响**：调权表面成功、UI 显示新值，但实际融合继续用旧权重；审计/回滚记录的是错误结果。
- **修法**：统一字段优先级：建议 `_normalise_entry` 先读 weight_for_fusion 再读 weight（与服务端一致），旧 weight 迁移/删除；server 归一用同一优先级；补兼容旧 registry 测试。
- **测试建议**：只含 weight=0.8 条目：API/runtim 都 0.8；调权 0.6 后二者都 0.6且最终仅一个权威字段或一致。
- **信心**：确认。

---

## r883 仍存在的旧项（本次复核，不是新发现）

### S2-11 · P2 · SECURITY · /api/settings/test 裸 urllib.urlopen：无内网直连、302 跨源可带 Key

- **旧审计标记**：`AUDIT_CODE_r883.md` **P2-4**；`AUDIT_SECURITY_r883.md` **P2-11**（当前行号已变，问题仍在）。
- **位置**：`app/server.py:1754-1766`（核心 1765）；对照 `src/llm.py:225-233`。
- **证据原文**：`with urllib.request.urlopen(req, timeout=15) as resp:`，请求头设置了 `Authorization: Bearer ...` 或 `x-api-key`；未调用 `_no_proxy_opener(url)`。默认 HTTPRedirectHandler 跨 host 重定向时保留这些头（r883 双端口实测）。
- **触发**：内网网关命中 SAFETY_LLM_DIRECT_HOSTS 时测试连接走系统代理（r883 已证会 403，而真实分析可通）；或该 base_url 返回 302 到另一 host，urllib 自动把 Authorization/x-api-key 转发过去。
- **影响**：「测试连接」与主链路结论相反，诱导用户改错配置；端点/代理重定向到第三方时 API Key 泄漏到新 host。
- **修法**：共用 src/llm.py 的 opener/重定向策略：内网用 `ProxyHandler({})`；自定义 HTTPRedirectHandler 拒绝跨 host/scheme 重定向或剥离 auth 头。
- **测试建议**：本机 A→B 双 HTTP server 302，断言 B 收不到假 Key（或被拒）；mock SAFETY_LLM_DIRECT_HOSTS，断言 opener 为 no-proxy；正常响应仍 200。
- **信心**：确认（静态 + r883 旧实测；本次未发网络请求）。

### S2-12 · P2 · BUG · /api/twin 对非对象 JSON 直接 data.get → AttributeError→500

- **旧审计标记**：`AUDIT_CODE_r883.md` **P3-8**（本报告按 P0–P2 口径记 P2）。
- **位置**：`app/server.py:1547-1549`。
- **证据原文**：`data = request.get_json(silent=True) or {}`；`sample_id = safe_sample_id(data.get("sample_id"))`，没有 `isinstance(data, dict)`。同文件 `/api/settings` 等已有对象校验。
- **触发**：POST `/api/twin`，Content-Type application/json，body `["x"]`。实测 Flask 日志 `AttributeError: 'list' object has no attribute 'get'`，客户端 500 `{"error":"服务器处理失败，请查看…"}`。
- **影响**：错误输入引发未捕获异常、500 日志噪声；非致命。
- **修法**：显式 `if not isinstance(data, dict): return jsonify({"ok": False, "error": "请求体必须是 JSON 对象"}), 400`。
- **测试建议**：json 传 [] / "x" / 123 → 均 400 且不写 Flask 500 日志；{} 仍 400 缺 sample_id。
- **信心**：确认。

### S2-13 · P2 · SECURITY · Origin:null 仍放行、prompt_templates/copy 仍允许无 JSON 简单 POST

- **旧审计标记**：`AUDIT_CODE_r883.md` **P2-5**；`AUDIT_SECURITY_r883.md` **P2-2 / P2-10**。
- **位置**：`app/server.py:1522-1526, 1870-1872`。
- **证据原文**：`origin_host = urlparse(origin).hostname if origin else ""`；`if host not in allowed_hosts or (origin_host and origin_host.lower() not in allowed_hosts):` → Origin 为 `null` 时 urlparse("null").hostname 为 None→""，条件放行。1870-1872 `data = request.get_json(silent=True); if data is None: data = {}`，不强制 application/json，也不拒绝 null origin。
- **触发**：恶意页面 sandboxed iframe（Origin:null）或 file:// 页面用 `<form method=POST enctype=text/plain>` 向 `/api/prompt_templates/<内置id>/copy` 发简单 POST，无需 JSON，服务端读 `{}` 后复制内置模板写入 configs/prompt_templates.json；可反复写入/覆盖同名用户副本与占位条目。所有写接口仍无 token。
- **影响**：本地写接口可被用户浏览的页面跨源触发；提示词库被写/污染（最多 200 条），且模板存储仍是 tracked configs/ 文件（r883 P2-10）。模板未接流水线、不执行代码。
- **修法**：Origin 存在且为 "null" → 403；非 JSON 简单请求拒绝；写接口强制 `request.is_json` 或每会话随机自定义头（要求预检）；把用户模板移到 .gitignore 的独立文件。
- **测试建议**：Origin:null 的 GET /api/status 与 POST copy（text/plain）断言 403；正常同源 JSON POST 仍 200；无 Origin 的简单 copy 断言 415/400 且模板库未变。
- **信心**：确认（静态；r883 安全审计有 live 实测）。

---

## 覆盖边界与未覆盖

- **已逐行**：`app/server.py` 1501–3000，共 1500 行；另读上述辅助引用行号，不宣称它们完整审过。
- **未覆盖**：app/server.py 1–1500、3001–5946；src 其他模块（permissions/agents/runtime 等）；ui/index.html（除引用/核对的片段）；tests 全量；真实模型/网络调用；准确率指标。没有访问或输出真实 .env/Key。
- **复现材料**（临时，不在仓库）：`D:\XHHinfo\tmp\audit_server2_repro.py`、`D:\XHHinfo\tmp\audit_server2_weight.py`。所有测试用临时项目副本，UIA 只读；本报告只改了这两个 report 文件以及 tmp 脚本。
- **旧项处理**：r883 P2-4/P2-11、P3-8、P2-5/P2-2/P2-10 当前仍存在，已标「r883 仍存在」；已修旧项未重复报告。
- **可能的重复**：S2-01 根因在 src/prompt_templates.py（audit-llm 范围）；S2-02/03/10 的 registry helper/运行时在 audit-model 范围；S2-11/13 可能也在安全审计。归口以本分工的 server.py 路由行为为准，lead 汇总时去重即可。
