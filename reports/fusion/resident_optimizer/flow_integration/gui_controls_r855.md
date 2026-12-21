# GUI 控制面收口（r855）：G5 在线开关/权重 + G3 保存视觉模型入融合 runtime + EA-04 文案

> 角色：`gui-controls-r855`（GUI/网关细节完善）。时间：2026-12-21 11:55（Asia/Shanghai）。**未 commit**。
> 写入范围：`app/server.py`、`ui/index.html`、`src/bbox_fusion.py`（仅小改）、`tests/test_gui_controls_r855.py`（新增）、
> 更新受影响的旧断言（`tests/test_gui_model_accuracy_r816.py`、`tests/test_gui_refresh_r838.py`、`tests/test_usermodel_flow_r839.py`）
> 与本报告/截图；**未改 `src/self_evolution.py`**，**未改真实 `configs/fusion_sources.json` 的值**（当前 `user_models` 仍为 `[]`，下次在 GUI 保存设置时才会持久化）。
> 冻结态：`app/server.py` sha256 `23EE23D81D7875DD…`（189945 B，11:41），`ui/index.html` sha256 `B27461B1742DE1E0…`（236749 B，11:41）。

## 0. 一句话结论

**G5、G3、EA-04 全部落地并通过真实浏览器走查**：

- **G5 通**：`/api/fusion_sources` 新增在线开关/权重/回滚接口；UI 每张来源卡有「启用/停用 + 权重输入 + 保存权重」，弹窗有「回滚上次改动」。只写本地 config（写前 `.bak` + 时间戳副本 → 原子写 → JSONL 审计），已排除源拒绝在线修改，config 缺失/损坏保持只读静态兜底。真实浏览器中把 `kimi_vlm` 停用、`owlv2` 权重改 0.75、再连续回滚 3 次回到原始 config，全部成功。
- **G3 通**：`POST /api/settings` 保存视觉模型（实测 `zhipu / glm-4v-flash`）时持久化到 `configs/fusion_sources.json:user_models`（`bbox_fusion.add_user_model`，权重 0.30、`tested=false`、`status=untested`）；`bbox_fusion.load_sources` / `active_sources` 能读到。重复保存去重；registry 已有同 model 不重复写；与内置同源（kimi/deepseek）默认 `enabled=false`，不重复计权；config 缺失时先用静态兜底初始化（不丢 8 路内置源）；换模型时旧 settings 条目自动停用。
- **EA-04 通**：`POST /api/rollback` 对当前生效版本先返回 `400 "…已是当前生效版本，无需回滚。"`（不再说“未生效草案”）；UI 版本徽标按真实闸门状态显示，**v0.13 现为「待人工验收」**（不再叫“历史版本”），`v0.1/v0.2` 为「历史生效 · 未过闸门」，`.ver` 桌面端已 `flex-wrap:wrap`。
- 真实浏览器（Edge headless CDP，临时项目副本）：9 个 tab 全部可见；**console error 0 / exception 0 / 网络 ≥400 为 0 / 失败请求 0**；1440×900 与 390×844 下 **页面 `documentElement.scrollWidth == innerWidth`（1440/390），越界元素 0**；弹窗在 390 下宽 356、左右 17/373，无横向溢出。

## 1. 改动清单

| 文件 | 改动 |
|---|---|
| `app/server.py` | G5 辅助与路由（`_fusion_apply_edit` L2024、`/api/fusion_sources` 的 PATCH/update/toggle/weight/rollback L2226-2320 附近）；G3 `_sync_settings_user_model`（L1526）+ `api_settings_save` 调用（L1156 起）；EA-04 当前版回滚先判 `meta.current`（L3355）；`_fusion_source_view` 增 `can_toggle/can_edit_weight/editable`；payload 增 `weights_editable/editable_reason/backup_available/last_edit/audit_log`；`FUSION_METHOD_NOTE` 与 disclaimer 改成“可在线调/保存后入 runtime”的真实文案。 |
| `ui/index.html` | `renderFusionItem` 每卡增开关/权重/保存按钮；`fusionToggle / fusionSaveWeight / fusionRollback`（L2169-2260）；`modelRefBody` 点击/输入/回车事件委托（L3023 附近）；弹窗头部「在线可调 · 仅改本地 config」、回滚工具条、结果提示、上次改动、审计/备份说明、脚注；`versionGateLabel`（L3585）；`pickProviderPreset`（L1633，修旧配置 `provider=openai`+bigmodel 地址显示成 OpenAI 的预设错配）；`.ver` 桌面换行；G5 控件 CSS（L423 起，390 自动换行）。 |
| `src/bbox_fusion.py` | `add_user_model` 的 extra 白名单允许持久化 `origin`（L982），使 GUI 能识别“来自模型设置”；不改变权重/状态/去重逻辑。 |
| `tests/test_gui_controls_r855.py` | 新增 16 个测试：G5 开关/权重/组合 PATCH/多步回滚/registry 用户模型/拒绝与只读/无 no-op 写盘；G3 持久化+runtime/重复保存/同源不重复计权/缺 config 初始化/registry 去重/换模型停旧；EA-04 回滚文案+徽标；UI 静态接线与 test_client 走查。 |
| 旧测试同步 | `test_gui_model_accuracy_r816.py`（disclaimer 新文案、同源设置模型默认 `enabled=false`、`enabled` 5→4、UI 文案）；`test_gui_refresh_r838.py`（kimi 同源设置模型计数 5→4）；`test_usermodel_flow_r839.py`（G3 strict xfail 转普通通过，注释更新）。未改 `reports/.../test_evidence_gap_r831.py`（由 `fix-ea03-r855` 把 EA-04 xfail 转 pass）。 |

## 2. G5：在线开关 / 权重 / 回滚

### 2.1 API

| 方法/路径 | 请求体 | 行为 |
|---|---|---|
| `GET /api/fusion_sources` | — | 不变 + 新字段：`weights_editable`（config 可读才 true）、`editable_reason`、`backup_available`、`last_edit{target,action,source,at,backup}`、`audit_log`；每源增 `can_toggle` / `can_edit_weight` / `editable`。 |
| `PATCH /api/fusion_sources`、`POST /api/fusion_sources/update` | `{name, enabled?, weight?, reviewer?}` | 一次可改 enabled/weight；至少给一个。 |
| `POST /api/fusion_sources/toggle` | `{name, enabled}`；不给 enabled 则取反 | 开关。 |
| `POST /api/fusion_sources/weight` | `{name, weight}`（0–10，字符串数字接受） | 调权；四舍五入 4 位。 |
| `POST /api/fusion_sources/rollback` | `{reviewer?}` | 恢复最近一次在线改动的写前快照；**多步回滚栈**，可连续撤销更早改动；无历史 → 404。 |

- 响应：`{ok, changed[], name, source(新视图), before{enabled,weight,where}, after{...}, backup, backup_copy, audit_log, audit_error, fusion(完整新 payload), warning?}`；no-op 时 `changed=[]` 且不写盘、不新增备份/审计（返回 `note`）。
- 写入对象：config 内置/user 条目直接改 `sources[]`/`user_models[]` 的 `enabled`/`weight`；`model_registry` 用户条目改 `enabled`/`weight_for_fusion`（config 优先，与运行时同名覆盖规则一致）。
- 备份：每次写前把当前文件原子复制到 `configs/fusion_sources.json.bak`（或 `model_registry.json.bak`）+ `configs/backups/<prefix>_<YYYYmmdd-HHMMSS-ffffff>.json`（每前缀保留最近 20 份）；回滚栈指针 `configs/backups/last_edit.json`。
- 审计：`configs/fusion_sources_audit.jsonl`，每行 `{at, action, source, before, after, actor, where, backup,...}`；**不含 API Key**。`action`：`fusion_source_enabled` / `fusion_source_weight` / `fusion_source_enabled_weight` / `settings_user_model_added|updated` / `rollback`。
- 校验/拒绝：`weight` 必须有限且 0–10（bool/NaN/非数字 → 400）；`enabled` 必须 bool 或 true/false 字符串；空/超长 name → 400；未知来源 → 404；**已排除（`status=excluded` 或 `excluded=true`，如 ctg2_yolo11s）→ 400，不可在线启用/调权**，不写盘；config 不存在（静态兜底）或损坏 → **409**，不创建/不覆盖；非 JSON 请求体 → 400。
- 内置来源允许在线开关/调权（按 lead 口径：允许但记审计）；UI 对已排除/兜底只读禁用控件并说明。

### 2.2 真实浏览器验证（Edge headless CDP，临时项目副本）

- 初始：`weights_editable=true`，8 路内置 + 1 路来自 `.env` 的“当前设置”合成行（`glm-4v-flash`，`user_model:openai:glm-4v-flash`），`enabled=5`；`#modelRefBody` 内 8 个开关、8 个权重输入、回滚按钮可点。
- 点击 `kimi_vlm`「停用」→ API/DOM/磁盘均 `enabled=false`，`counts.enabled` 5→4，`toggleLabel` 变「启用」。
- 把 `owlv2` 权重填 `0.75` 点「保存权重」→ 磁盘 `0.75`、`counts.enabled=4`；提示“已把「owlv2」权重设为 0.75；已写入 configs/fusion_sources.json（写前已备份，可回滚）”，`last_edit.action=fusion_source_weight`。
- 连点 3 次「回滚上次改动」（确认框自动接受）：第 1 次撤销调权（kimi 仍停用、owlv2 回 1.0，提示“还可继续回滚 2 次”）；第 2 次撤销开关（kimi 恢复启用、owlv2 1.0，还可 1 次）；第 3 次撤销 G3 保存（config 回到原始快照，`backup_available=false`、按钮禁用、`last_edit=null`）。最终 `kimi=true, owlv2=1.0`，与原始 config 一致。
- 浏览器证据：`gui_controls_r855/browser_verify_r855.json`、`desktop_1440_fusion_before.png`、`desktop_1440_fusion_after_edits.png`、`desktop_1440_fusion_controls.png`（可见「停用/启用 + 1.50 + 保存权重」）、`desktop_1440_fusion_after_rollback.png`、`mobile_390_fusion_controls.png`。

## 3. G3：保存视觉模型进融合 runtime

- `POST /api/settings` 成功落盘 `llm_config.json` 后，在 `fusion_lock` 内调用 `_sync_settings_user_model(settings)`；响应新增 `fusion_user_model`（`{action: added|updated|kept|skipped|error, name, enabled, weight, builtin_mapped, stale_disabled[], backup, audit_error}`）。**持久化失败不回滚设置保存**，错误在 `fusion_user_model.error` 显式返回（真实路径无错）。
- 命名：`user_model:<provider>:<model>`（小写），label「我的视觉模型 · <model>」，`origin=settings`、`source_type=user`、`user_added=true`；默认 `weight=0.30`、`tested=false`、`status=untested`、`tested_on_pilot15_ap50=null`；写入 `configs/fusion_sources.json:user_models[]`。
- 去重：同 name / 同 model / label 命中已有用户条目 → 原地更新 settings 来源条目；已有非 settings 用户条目或 registry 同 model 用户条目 → `kept`，不新增；registry 来源仍被 `bbox_fusion.load_sources` 通过 registry 发现，GUI 只显示一行。
- 同源内置：`_builtin_for_settings_model` 命中（kimi→`kimi_vlm`、deepseek→`deepseek_vlm`）时新条目默认 `enabled=false`（`maps_to_builtin` 记录），note 写明“同源、默认停用、避免重复计权”，并把该内置源标 `configured_current=true` 作为当前承载；`counts.enabled` 保持 4（不再 5），`active_sources` 仅含内置一路。
- 换模型：旧 `origin=settings` 条目自动 `enabled=false`（保留可再启用/可回滚），新模型成为 `configured_current`。
- 缺 config：先以 `FUSION_SOURCES_FALLBACK` 落盘（保留 8 路内置）再追加用户条目；不会出现“只有用户模型、内置全消失”。
- 测试实测：保存 `zhipu / glm-4v-flash` → `user_model:zhipu:glm-4v-flash`，`weight=0.3, enabled=true, tested=false, status=untested, origin=settings`；`bbox_fusion.load_sources` 返回同名 1 条且 `origin=config_user_models`、`user_added=true`；`active_sources` 从 4→5 路；`GET /api/fusion_sources` 显示 `configured_current=true`、`counts={total:9,builtin:8,user:1,enabled:5}`、`last_edit.action=settings_user_model_added`；审计写入 `settings_user_model_added` 且不含 Key。
- 真实浏览器：智谱预设自动填 `glm-4v-flash`（provider 由 `pickProviderPreset` 从 base_url 推断为 `zhipu`，旧配置 `openai`+bigmodel 不再显示 OpenAI）；填测试 Key、勾选覆盖环境变量、点「保存设置」→ 提示“设置已保存，当前分析将使用此页配置（已覆盖环境变量）”；`/api/fusion_sources` 出现该用户行且 `viewHasGlm=true`。证据：`desktop_1440_settings_saved.png`、`browser_verify_r855.json` 的 `g3`。
- 说明：真实工作区 `.env` 当前视觉模型来自环境变量，`GET` 会以 `origin=settings` 合成行展示（未落盘）；**在 GUI 点一次「保存设置」**（可留空 Key，沿用 env/base_url 校验）后即持久化并由 runtime 读到。未在服务启动/GET 时自动写真实 config。

## 4. EA-04 文案

- `POST /api/rollback`（`app/server.py:3355`）：`exists` 后先判 `meta.current` → `400 {ok:false, error:"<version> 已是当前生效版本，无需回滚。", current:true}`；不再落到“未生效草案/未过闸门/被拒版本”通用分支。v0.13 仍按原规则 400（“不能当回滚目标”），不会被当前版分支误伤；拒绝时 `strategy_current.json` / rules 字节不变。
- `ui/index.html:3585 versionGateLabel`：`gate=true → 已过闸门`、`false → 闸门拒绝`；`pending_human_confirmation → 待人工验收`、`draft → 草案`、`withdrawn → 已撤回`、`rejected_by_dev_gate → 闸门拒绝`；`active/superseded/retired` 且 gate=None 时，`approved_by` 含“待人工验收” → **待人工验收**，否则「历史生效 · 未过闸门」。旧代码 `(active||superseded||retired) ? '历史版本'` 已移除。
- 真实浏览器 `/api/versions` 走查：`v0.13 待人工验收 审批：agent_iteration_20261218（待人工验收） 不可晋升（未过闸门）`（`v013HasPending=true, v013SaysHistory=false`）；`v0.9-rules-fast 当前生效`；v0.1/v0.2「历史生效 · 未过闸门」、v0.6「闸门拒绝」、v0.5/v0.7/v0.8「已过闸门」、v0.9/v0.10-v0.12「草案」。
- 证据：`desktop_1440_versions.png`、`mobile_390_versions.png`、`browser_verify_r855.json` 的 `ea04`。
- 另顺手修 `.ver{…flex-wrap:wrap}`（r799 低优项 3）；`fix-ea03-r855` 已把 `reports/.../test_evidence_gap_r831.py` 的 EA-04 strict xfail 转 pass，本轮复跑 **17 passed**。

## 5. 测试与验证

| 范围 | 结果 |
|---|---|
| 指定回归：`tests/test_gui*.py`（含新 `test_gui_controls_r855.py` 16 个）+ `test_gateway_wiring_r825.py` + `test_usermodel_flow_r839.py` + `test_bbox_fusion_r816.py` + `test_server_api.py` + `test_selfevo_api_r791.py` + `test_gui_refresh_r838.py` | **161 passed, 2 skipped**（23.3s / 复跑 21.0s） |
| `reports/fusion/resident_optimizer/evidence_audit/test_evidence_gap_r831.py`（EA-03/EA-04） | **17 passed** |
| 全 `pytest -q tests` | **2618 passed, 2 skipped, 2 xfailed, 1 failed**；唯一失败 `tests/test_prelabel_guard.py::test_prelabel_guard_self_test`（`validate_prelabel_manifest.self_test()` 返回 2 条 train_detector gate 断言，属预标注 manifest/data 的既有/他人在改项，本角色未触碰相关文件，与本轮改动无关） |
| 真实浏览器（Edge headless CDP，临时项目副本，`tmp/_r855_server.py` + `tmp/_r855_browser.mjs`） | 9/9 tab 可见；**consoleErrors=[] exceptions=[] netErrors=[] failedRequests=[]**；`documentElement.scrollWidth`：desktop main 1425/1440、versions 1440、fusion 1440；mobile main/fusion/versions 均 390/390；**badCount=0** 全部场景；390 弹窗 `left=17,right=373,width=356`、`bodyScrollWidth=356` |
| JS 语法 | 抽 `ui/index.html` 内联脚本 `node --check` → **OK** |

说明：全量 `pytest -q`（无路径）会收集 `reports/.../ul_lga_pkg/tests` 并在 collection 阶段因第三方测试包报错，这是仓库既有现象；用 `pytest -q tests` 才是项目测试目录。`test_prelabel_guard` 失败也属既有数据问题，建议 lead 在最终汇总时如实注明或另派修复。

## 6. 边界与残留

1. **在线编辑只保护本地 config**：无登录/权限体系（本地单用户工具），`reviewer/actor` 只是审计署名（默认 `local-gui`，可伪造）；接口受 `guard_local_host` Host/Origin 校验，审计不含 Key；`/api/fusion_sources` 的 GET 仍 no-store。
2. **回滚栈是“配置写前快照”级**：不做跨文件事务（一次 G5 只改一个文件；rollback 每次恢复一个文件）；G3 保存也压栈，所以连点回滚可能撤销 G3 的持久化（此时 `llm_config` 仍保留，GUI 会以 settings 合成行显示，再保存即恢复）。栈上限 30；时间戳副本每前缀保留 20 份。
3. **excluded 源**不可在线启用/调权（按要求拒绝）；`ctg2_yolo11s` 仍在 config 里只读展示。内置源允许在线调整但全部记审计，无“关键源白名单”。
4. **G3 的“视觉”判定**沿用原逻辑：只要设置了非空模型（有 Key 或模型非 `gpt-4o-mini`）即登记为 untested user model，不探测是否真支持图片；真实推理是否跑通仍不保证（文案已写明“仅登记与加权，不保证推理已跑通”）。
5. **真实 config 未预先写入 glm**：`configs/fusion_sources.json` 的 `user_models` 仍为 `[]`（`git diff` 无值变化），需在 GUI 再点一次「保存设置」或 POST `/api/settings` 才持久化；这是按“保存时持久化”实现，未做启动时迁移。
6. 未改 `src/self_evolution.py`；未 commit。

## 7. 交付物索引（均在 `reports/fusion/resident_optimizer/flow_integration/gui_controls_r855/`）

- `browser_verify_r855.json`：真实浏览器 JSON 结果（tabs / G3 / G5 / EA-04 / overflow / errors）。
- 截图：`desktop_1440_main.png`、`desktop_1440_versions.png`、`desktop_1440_settings_saved.png`、`desktop_1440_fusion_before.png`、`desktop_1440_fusion_after_edits.png`、`desktop_1440_fusion_controls.png`、`desktop_1440_fusion_after_rollback.png`、`mobile_390_main.png`、`mobile_390_fusion.png`、`mobile_390_fusion_controls.png`、`mobile_390_versions.png`。
- 复跑脚本（临时，不改产品代码）：`tmp/_r855_probe.py`、`tmp/_r855_server.py`、`tmp/_r855_browser.mjs`、`tmp/_ui_check_r855.js`（Node 用 bundled `C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe`；项目 venv `.venv\Scripts\python.exe`）。
- 新测试：`tests/test_gui_controls_r855.py`（16 passed）。
