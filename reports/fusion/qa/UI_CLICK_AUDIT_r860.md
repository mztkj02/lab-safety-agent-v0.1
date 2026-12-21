# UI 全按钮点击审计 r860（真实浏览器 · 1440×900）

- **审计者**：`ui-click-audit-r860`（lead 委派）
- **时间**：2026-12-21 13:01–13:06 CST（live 13:01–13:02；隔离副本 temp 13:04–13:06）
- **工作区 / 基线**：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，HEAD `96b4c6a`（工作区原有 dirty 未动，**未 commit**）
- **被测**：live `http://127.0.0.1:8000`（只做非破坏性点击）；隔离副本 temp `http://127.0.0.1:8123`（所有写操作）
- **浏览器**：Edge headless `159.0.4402.55`（CDP + `Input.dispatchMouseEvent` 真实鼠标点击），1440×900，DPR 1
- **产物**：
  - 逐次证据：`UI_CLICK_AUDIT_r860.json`（约 3.0 MB；293 步；每步含目标定位、点击坐标、变更前后快照、网络/HTTP≥400/console/异常/JS 弹窗/文件选择器/下载/新标签页、分类与原因）
  - 脚本：`ui_click_audit_r860.mjs`；复现辅助：`ui_click_audit_r860_rebuild_temp.ps1`、`ui_click_audit_r860_fix_temp.py`
  - 截图：`ui_click_audit_r860_shots/`（39 张：`live_*` 19 张 + `temp_*` 20 张）

---

## 0. 结论摘要

| 指标 | 结果 |
|---|---:|
| 可见按钮型交互元素（按 **id / 文案** 去重） | **92 类** |
| 已真点 | **92 / 92 类（100%）**；97 / 128 个上下文实例 |
| 通过 / 失败 / 死按钮 | **91 类通过 / 1 类失败 / 0 个死按钮** |
| 点击步骤（live + temp） | **293 步：272 次点击，271 通过，1 失败** |
| live 写数据按钮 | **0 次点击**（16 步写保护跳过 + 5 步写后依赖项未出现；均在 temp 覆盖） |
| temp 写数据按钮 | 19 类 / 26 次点击，非破坏性之外全部执行 |
| JS 异常 / console.error / HTTP≥400 / 5xx | **0 / 2 / 2 / 0**（2 条 console.error 都是 400 的浏览器资源日志，其中 1 条是预期校验、1 条是下方 P1） |
| 活数据完整性 | live 12 项跟踪哈希前后一致；live **0 个非 GET 请求**；事件 4/待复核 4、版本 14/current `v0.9-rules-fast`、试剂 5 条均未变 |
| 表单控件 | 另清点 50 类 `select/input/textarea`；关键交互验证 live 6/6、temp 8/8 通过 |

**最严重问题（P1，1 个）**：纠错反馈生成草案后，卡片上的 **「确认并晋升为 v0.18」按钮必失败** —— `POST /api/promote` 400，alert「未通过开发集统计闸门（accepted≠true），不能晋升」，当前策略不变。见 §2。
**P2（1 个）**：`can_withdraw=true` 的草案（`v0.14–v0.18`）在「策略版本」页没有任何撤回/回滚按钮，只能走 API。见 §2。
**P3（1 个）**：报告下载文件名重复拼接 sample_id。见 §2。

**死按钮清单：空。** 所有 92 类按钮点击后均产生可观测效果（DOM/state/输入变化、网络请求、弹窗、下载、文件选择器或新标签页）；无一例「点了没反应」。

---

## 1. 统计与覆盖

### 1.1 口径

- **按钮型**：`button`、`a[href]`、`input[type=button/submit/reset]`、`[role=button]`、`[role=tab]`、`summary`；只统计 `checkVisibility` 为真、有尺寸、非 `inert`、可见弹窗内或当前面板内的元素。
- **去重（题述规则）**：有 `id` 用 `id`，否则用规范化后的可见文案（无文案时用 aria-label/title）。得到 **92 个按钮类型**。
- **实例（附加口径）**：同一类型在「不同 data-目标 / 不同弹窗 / 不同列表项」下视为不同实例（如 4 条事件的「确认成立」、9 路融合源的「保存权重」、3 个可晋升版本）。共 **128 个实例**。题述的「去重」按类型计，共 92；31 个重复实例未逐一点，见附录 B。
- **表单控件**：`select`、非 hidden/file 的 `input`、`textarea`，按 `id`/label 去重共 50 类；仅清点 + 做了 8 项关键交互（见 §5），不算在 92 个按钮内。
- **真点**：每步先 `scrollIntoView` 到目标中心，再用 CDP `Input.dispatchMouseEvent` 发送 `mouseMoved → mousePressed → mouseReleased`（非 JS `.click()`）；点击前用 `elementFromPoint` 验证未被遮挡，记录实际点击坐标。
- **判定**：
  - 失败：JS 异常 / `console.error` / 网络 HTTP≥400 / 未预期的新错误 banner / 未预期的 alert 错误；`expectError` 步骤只有出现指定校验错误才算通过；`until` 条件超时未满足也算失败。
  - 死按钮：点击后 DOM 文本哈希、输入值、弹窗、页面/面板、`state` 视图与 UI flag **全部无变化**，且无网络请求、无弹窗、无文件选择器、无下载、无新标签页。
  - 通过：其余（刷新按钮允许「只有网络请求、无可见变化」）。
- **等待**：点击后至少 320 ms；有 `until` 的等业务条件（最大 6–150 s 不等）；否则等网络静默（最多 7 s）。随后采集变更后快照。

### 1.2 总览

| 口径 | live | temp | 合并/去重 |
|---|---:|---:|---:|
| 按钮类型（id/文案去重） | 85 | 89 | **92** |
| 已点击类型 | 71 | 89 | **92** |
| 上下文实例 | 117 | 125 | **128** |
| 已点击实例 | 74 | 94 | **97** |
| 步骤 | 142 | 151 | **293** |
| 点击次数 | 121 | 151 | **272** |
| 通过 / 失败 / 死 | 121 / 0 / 0 | 150 / 1 / 0 | **271 / 1 / 0** |
| 写保护跳过 / 目标未出现 | 16 / 5 | 0 / 0 | 16 / 5（均为 live 保护写数据） |
| 写操作点击 | **0** | 26（19 类） | 26 |
| 枚举快照（状态数） | 59 | 62 | 121 |

> live 的 16 步 skipped 是题述要求的写保护（只登记不点）。live 的 5 步 `unavailable` 是「依赖前序写操作才会出现/变化的按钮」（推演 GIF 链接、新建试剂的删除、v0.9 回滚按钮、approveBbox、promoteInline）；它们在 temp 全部真点并通过（promoteInline 为 P1 失败）。

### 1.3 分场景

| 场景 | live 步数 | live 通过 | live 跳过(写保护) | live 未出现 | temp 步数 | temp 通过 | temp 失败 |
|---|---:|---:|---:|---:|---:|---:|---:|
| home（首屏/样例/文件/最近分析/返回/入口） | 35 | 35 | 0 | 0 | 36 | 36 | 0 |
| tabs（9 个 Tab） | 9 | 9 | 0 | 0 | 9 | 9 | 0 |
| dialogs（AI 接入指引 / AI 透明总览 / 准确率与融合 / 网关） | 31 | 31 | 0 | 0 | 31 | 31 | 0 |
| report（报告页、下载、推演、details） | 9 | 7 | 1 | 1 | 9 | 9 | 0 |
| fusion（网关刷新、融合开关/权重/回滚） | 14 | 9 | 5 | 0 | 19 | 19 | 0 |
| inventory（试剂登记） | 4 | 2 | 1 | 1 | 4 | 4 | 0 |
| events（事件复核） | 16 | 12 | 4 | 0 | 16 | 16 | 0 |
| versions（策略版本） | 4 | 2 | 1 | 1 | 4 | 4 | 0 |
| bbox（框选纠错） | 5 | 3 | 1 | 1 | 5 | 5 | 0 |
| feedback（纠错反馈） | 6 | 4 | 1 | 1 | 6 | 5 | **1** |
| analysis（真实运行分析） | 0 | 0 | 0 | 0 | 3 | 3 | 0 |
| settings（模型设置） | 9 | 7 | 2 | 0 | 9 | 9 | 0 |

> `analysis` 仅在 temp 跑（mock 模式）：live 上只验证了「未选素材」客户端校验；真实分析会调外部模型并写报告，未在 live 上点。详见 §4。

---

## 2. 问题清单（分级）

### P1（阻断主要流程）纠错反馈的「确认并晋升为 vX」按钮必失败

- **位置**：`ui/index.html:3532`（草案卡片无条件渲染 `#promoteInline`，文案「确认并晋升为 v0.18」）→ `promote()`（`ui/index.html:3599`）→ `POST /api/promote` → `app/server.py:3318-3328` 闸门校验。
- **证据（temp 实测，step #138；`runs.temp.steps[137]`）**：
  - 目标：`id:promoteInline`，`text="确认并晋升为 v0.18"`，`disabled=false`。
  - 弹窗 1（prompt）：「把 v0.18 设为当前生效策略。\n请输入确认人姓名（会写进 change_log）：」→ 自动填入 `r860-audit`。
  - 请求：`POST /api/promote` → **HTTP 400**。
  - 弹窗 2（alert）：「**v0.18 未通过开发集统计闸门（accepted≠true），不能晋升。请先在同一开发集跑闸门；只是回到历史版本请用回滚。**」
  - 前后 `state.currentVersion` 均为 `v0.9-rules-fast`；没有任何 DOM 结果变化（`noticesAfter={}`）；按钮仍在，可反复点、反复 400。
  - 版本页 `feedback-after-inline-promote` 仍显示 19 个版本；`v0.18` 为 `pending_human_confirmation`、`can_promote=false`。
- **根因**：手动反馈生成的草案 `versions/strategy_v0.18.json` 的 `change_log[-1]` **没有 `dev_metrics` 字段**（`src/self_evolution.py:769` 写 `status=pending_human_confirmation`）；`_version_meta()` 取 `entry["dev_metrics"].accepted` 得 `None`（`app/server.py:3470`），`can_promote=false`；而 `promoteInline` 按钮和 `promote()` 调用**完全不看 `can_promote`**，直接打后端必被拒。同一份草案在版本页其实只有「不可晋升（未过闸门）」文字、没有晋升按钮——反馈卡片与版本页行为自相矛盾。
- **复现步骤**（隔离副本，勿在 live 做）：
  1. 重建临时根并起 8123（见 §6；`SAFETY_LLM_API_KEY` 空 → mock，不调外部模型）。
  2. 打开 `http://127.0.0.1:8123/` → 点「最近分析」→ 左侧「纠错反馈」。
  3. 「纠错说明」填任意文本（如 `r860 audit`）→ 点「提交纠错并生成策略草案」→ prompt 填复核人（如 `r860-audit`）。
  4. 出现「已生成策略草案 v0.18」卡片，点其中的「确认并晋升为 v0.18」→ prompt 填确认人。
  5. 观察 alert + DevTools Network 的 `POST /api/promote 400`；当前策略仍 `v0.9-rules-fast`。
  - 对照：`GET /api/versions` 中 `v0.18` 的 `can_promote=false, gate_accepted=null, can_withdraw=true`。
- **影响**：自进化闭环的「提交纠错 → 确认并晋升」唯一入口在 GUI 上 100% 失败；用户无 UI workaround（只能改配置/CLI 或等闸门）。不影响数据正确性、不丢数据。
- **建议**：`#promoteInline` 按后端 `can_promote`/`gate_accepted` 渲染：为 false 时改为禁用并展示「需先过开发集闸门」；或让反馈草案自动跑同一开发集闸门后再显示可晋升。并补一个前端回归断言。

### P2（功能缺口 / 误导）`can_withdraw=true` 的草案在版本页无法撤回

- **证据**：temp 审计后 `GET /api/versions`：
  - `v0.14–v0.17`：`origin=review_auto_feedback_r841`，`status=pending_human_confirmation`，`can_promote=false`，`can_rollback=false`，**`can_withdraw=true`**（由 4 次事件复核自动生成）。
  - `v0.18`：`origin=manual_feedback_r841`，同上 `can_withdraw=true`（由纠错反馈生成）。
  - 而页面快照 `versions-after-feedback` 的可点操作只有 6 个：`v0.5 / v0.7 / v0.8` 的「晋升为当前策略」与「回滚到此版本」；`v0.14–v0.18` 只显示状态徽标与「不可晋升（未过闸门）」，**无任何按钮**。
- **根因**：`renderVersions()` 只判断 `d.can_promote` / `d.can_rollback`（`ui/index.html:3567-3571`），从未使用后端已提供的 `can_withdraw`（`app/server.py:3500-3504`）；后端 `/api/rollback` 已支持撤回这类草案（`app/server.py:3363-3372`，`r841` 注释）。
- **复现步骤**：temp 中在「事件复核」对一串事件点「确认成立」或「改类型」，或在「纠错反馈」提交一次草案 → 打开「策略版本」→ 滚到末尾看 `v0.14–v0.18`：只有「待人工验收 / 不可晋升（未过闸门）」，没有撤回/回滚按钮；`GET /api/versions` 却给 `can_withdraw=true`。
- **影响**：复核自动草案与手动草案无法在 GUI 清理，版本列表会持续堆积（本审计 4 次复核 + 1 次反馈 → 5 条待确认草案）；只能直接调 `POST /api/rollback` 或改文件。P2（不阻断已生效版本，但用户可见的「版本管理」不完整）。
- **建议**：`renderVersions()` 对 `d.can_withdraw` 增加「撤回草案」按钮（复用 `/api/rollback` 的撤回语义）；`promoteInline` 同样按 `can_promote` 条件渲染。

### P3（外观/体验）报告下载文件名重复 sample_id

- **证据**：temp 报告页「下载 Markdown 报告」「下载 JSON 结果」（temp step #81/#82）实际落盘：
  - `20261211_103051_synth_ppe_missing_01_synth_ppe_missing_01_report.md`（3181 B）
  - `20261211_103051_synth_ppe_missing_01_synth_ppe_missing_01_report.json`（5063 B）
  - live（步骤 #80/#81）同样：`20261211_110058_348889_synth_ppe_missing_02_synth_ppe_missing_02_report.md`（3399 B）/ `.json`（5344 B）。
- **原因**：`download()` 里 `reportId` 本身已含 `sampleId`，文件名又拼 `${reportId}_${sampleId}_report`（`ui/index.html:3640-3670`；blob 分支 `3660-3665`）。
- **影响**：只影响导出文件可读性，不影响内容/下载成功；P3。建议文件名只用 `reportId + _report.md/json`（或 sampleId 去重）。

### 非问题 / 观察（不计入问题清单）

- **「清除框选」一度在自动化中判 dead，是测试脚本问题而非产品 bug**：bbox 原图为 907×1280，在 1440×900 视口下显示高度约 1070px；给按钮 `scrollIntoView` 后原图部分离屏，prep 的拖动落在屏幕外；改为「拖动前先把原图滚入视口、prep 后重新定位按钮」后通过（live/temp 均 `state.bbox: [254.27,358.11,561.79,845.12] → null`，输入框清空）。保留此说明以免误读为死按钮。
- `testSettings`（无 Key）在 temp 返回 HTTP 400 + `#settingsMsg`「连接失败：请先填写 API Key」；属于预期校验，已按 `expectError` 记为通过。
- 「登记/更新」空名称、「提交纠错」空说明、「运行分析」未选素材，都在前端直接显示校验提示、未发请求。
- 事件「改类型」下拉 `change` 即写库（无二次确认），且需要先填复核人；符合现有设计但容易误触，列为 UX 观察，不判 bug。
- 网关区「已排除 N 个」的文案在 live/temp 有差异（8/9 路模型健康探测结果随环境不同）；非 bug。
- `dlMd` 的 step `reason` 显示「触发网络请求（响应后无可见变化）」，但 `downloads` 完整（`Browser.downloadWillBegin` completed + 落盘 3399B）；不是下载缺失。

---

## 3. 死按钮与报错清单

### 3.1 死按钮

**无。** 全量 92 类 / 272 次点击中，`dead=0`。所有按钮点击后至少命中：DOM/state 变化、GET/POST 请求、弹窗、下载、文件选择器、新标签页之一。

### 3.2 JS 异常 / console / 网络 ≥400

| 类别 | live | temp | 说明 |
|---|---:|---:|---|
| JS 未捕获异常 `Runtime.exceptionThrown` | 0 | 0 | 293 步全程 0 |
| console.error / assert | 0 | 2 | 均是 Chromium 的 `Failed to load resource: ... 400`，对应下面 2 个 HTTP 400；无 JS 业务错误 |
| console.warning | 0 | 0 | — |
| 网络加载失败 `loadingFailed` | 0 | 0 | — |
| HTTP ≥400 | 0 | 2 | ① `POST /api/promote` **400**（step #138，P1 实锤）② `POST /api/settings/test` **400**（step #151，无 Key 预期校验，通过） |
| 5xx | 0 | 0 | 包括 `POST /api/analyze` 200（mock，3.2 s） |
| 未预期的 JS alert 报错 | 0 | 1 | 即 step #138 的 alert（已计入 P1） |
| boot 阶段错误（加载页面） | 0 | 0 | 两轮页面加载均无错误 |

**JS 弹窗（temp，均为真实触发并自动应答）**：`confirm`×6（5 次融合回滚确认 + 1 次删除试剂确认）、`prompt`×4（反馈复核人、晋升 v0.5 确认人、回滚 v0.9 确认人、promoteInline 确认人）、`alert`×3（晋升成功、回滚成功、promoteInline 400 失败）。live 0 个弹窗（无写操作）。

**可复现的报错**：唯一非预期报错 = §2 P1。复现同上。其余 400 是校验路径。

---

## 4. 危险/写数据按钮：隔离副本实测

> 策略：**live 一律不点写按钮**（只登记 skipped）；全部在 temp（项目根临时副本，`SAFETY_LLM_API_KEY` 清空 → mock，不调用外部模型、不写 live）。共 19 类 / 26 次写点击（含 confirm/prompt 流程），结果如下。

| 场景 | temp 中实际点的写操作（step #） | 结果 / 副作用 |
|---|---|---|
| 报告 | 生成风险推演 `#twinBtn`（#83）、打开 GIF 新标签（#84） | 通过；5.9 s 生成 `#twinBox img`+表格+`a[href]`；新标签页事件已捕获并关闭 |
| 融合来源 / 模型网关 | 停用→启用 `deepseek_vlm`（#94/#95）；保存权重 1.55（#96）；停用→启用 `user_model:openai:glm-4v-flash`（#97/#98）；回滚上次改动 ×5（#99–#103） | 全部通过；权重 1.55 生效；5 次回滚后**恢复初始**：deepseek 1.50/启用、user 0.30/启用、`backup_available=false`（controlCheck 通过） |
| 试剂登记 | 登记 `r860测试试剂`（#107）→ 删除该试剂（#108） | 通过；顶部提示「已登记…」「已删除…」；列表 5→6→5 条，未动已有 5 条 |
| 事件复核 | 详情「保存复核结果」确认成立（#118）→ 同一事件改为 resolve 处置（#119，先验证处置记录必填框）；一键「确认成立」（#121）；一键「驳回误报」（#123）；改类型下拉→`food_or_drink`（controlCheck） | 全部 200；待复核队列 4→0；4 条事件最终 `resolved / confirmed / rejected / confirmed`（reviewer=r860-audit）；改类型和确认写回成功；自动产生 `v0.14–v0.17` 草案 |
| 策略版本 | 晋升 `v0.5`（#126，prompt→alert）→ 回滚 `v0.9-rules-fast`（#128） | 通过；current 变 `v0.5` → 回 `v0.9-rules-fast`（controlCheck 通过） |
| 框选纠错 | 图上真实拖拽出 bbox（controlCheck）→ 清除（#131）→ 填 goggles→face / 提交人 `r860-audit` → 记录纠错（#132）→ 确认并应用（#133） | 通过；`corr_1197bff5afe8` 从「待人工确认」→「已确认生效」，`approveBbox` 消失；落盘 `memory/yolo_corrections.json`（temp） |
| 纠错反馈 | 提交纠错草稿（#137，prompt 复核人）→ 点「确认并晋升为 v0.18」（#138） | 提交**通过**：生成 `v0.18` 草案并同步 dataset；**晋升失败 = P1**（400 + alert） |
| 运行分析 | 选样例「个人防护」→ 运行分析（#141） | 通过；mock 模式 3.2 s，`POST /api/analyze` 200，新报告 `ppe_coat_02`；`progress=模拟结果`；不调外部 API |
| 设置 | 保存设置（#150）→ 测试连接（#151，无 Key） | 保存 200：「设置已保存；环境变量仍优先…」；测试连接 400「连接失败：请先填写 API Key」（**预期校验**，通过） |

**没有在 live 上点过的写/外部调用**：`twinBtn`、5 个融合开关/权重/回滚、试剂登记与删除、事件复核 4 类写、版本晋升/回滚、框选提交/批准、反馈提交、`runAnalysis`（真实）、`saveSettings`/`testSettings`。live 上仅验证了 `runBtn` 未选素材的客户端校验（不写数据、不发请求）。

---

## 5. 表单控件与关键交互（附加）

- 清点：**50 类** `select/input/textarea`（含弹窗内），按 `id`/label 去重；覆盖设置、事件筛选、复核表单、bbox 坐标/帧、反馈、融合权重等。
- 关键交互验证（`controlChecks`，不按「按钮点击」计）：
  - live 6/6：融合多步回滚恢复初始值、事件详情选 `resolve` 显示处置记录必填框、取消「只看待复核队列」显示历史记录、策略晋升/回滚后回到 v0.9-rules-fast、bbox 真实拖拽生成 bbox、设置服务商预设切 Kimi 更新 base_url/model（不保存）。
  - temp 8/8：上述 6 项 + 「改类型」下拉写回（`food_or_drink`）+ 运行分析生成新报告并渲染。
- 另外通过 UI 完成的非按钮流程：**文件选择器**（点 `dropzone` / `replaceFile` 触发 `Page.fileChooserOpened` 各 1 次，已捕获并拦截，未真选文件）；**下载**（MD/JSON 各 1 个，落盘完整）；**新标签页**（GIF 链接 1 次，`Target.targetCreated` 捕获后关闭）；**拖拽框选**（真实 pointer 事件）。

---

## 6. 数据安全、隔离副本与复现

### 6.1 live 数据保护（硬证据）

- `runs.live.nonGetRequests = []`（**0 个非 GET 请求**）；`writesClicked=0`；`bootErrors=[]`。
- 跟踪哈希（SHA-256 前 16 位）前后 **12/12 一致**：`configs/fusion_sources.json`、`configs/model_registry.json`、`configs/llm_config.json`、`configs/strategy_current.json`、`configs/fusion_sources_audit.jsonl`（不存在）、`memory/lab_inventory.json`、`memory/yolo_corrections.json`（不存在）、`memory/cases.json`、`reports/events.sqlite3`、`reports/review_queue.jsonl`、`reports/latest.json`（不存在）、`reports/sessions/`（目录摘要）。
- 审计后实时复核 live：`/api/events` = 4 条 / 待复核 4；`/api/versions` = 14 个 / current `v0.9-rules-fast`；`/api/inventory` = 5 条。
- 本审计只向仓库写 `reports/fusion/qa/` 下产物；未改源码、配置、活数据；**未 commit**。
- 说明（审计窗口外的并发改动）：本轮 live 审计在 13:02:53 结束且窗口内 12 项哈希全部一致；约 13:04–13:09 复查发现 `configs/fusion_sources.json`、`configs/model_registry.json`、`reports/events.sqlite3` 的哈希/mtime 又被**其他进程**改动（不是本审计：本审计 0 个非 GET、无待完成请求、temp 与 live 路径隔离）。复查当前状态仍为：融合 9 路（deepseek 1.5/启用、user_model 0.3/启用、无待回滚）、事件 4 条/待复核 4、版本 14/current `v0.9-rules-fast`。本审计窗口内「前后一致」的结论不受影响；若需要「此刻」的活数据基线，请以 13:10 后的状态为准。

### 6.2 temp 隔离副本

- 位置：`D:\XHHinfo\tmp\r860_ui_click_audit\root`（一次性，可删）；端口 **8123**（不碰 8000/8123 之外）。
- 构造：复制 `ui/src/app/configs/config/knowledge/rules/versions/plugins/memory/candidates/dataset/legacy/vision/docs`、`reports` 根文件 + `sessions/uploads/twin`、`data`；`models`、`weights` 用目录联接（只读引用）；`.env` 清空 `SAFETY_LLM_API_KEY`（mock 模式）；`configs/llm_config.json` 的 model 设为 `glm-4v-flash`（对齐 live 的 user_model 融合源）；把 6 个历史报告的 `input_path` 改写为相对 `reports/uploads/...`（否则复制后 `/api/report/.../media` 404 —— 这是副本路径问题的处理，不是产品 bug）。
- temp 审计后状态（仅留在临时副本）：versions 19（原 14 + `v0.14–v0.18` 5 条待人工确认草案）；events 4 条 / 待复核 0（均已复核）；yolo corrections 1 条 approved；inventory 5 条；current 仍 `v0.9-rules-fast`。临时副本与浏览器 profile/下载均在 `D:\XHHinfo\tmp\r860_ui_click_audit\`。
- 说明：temp 两次构建的「最近分析」分别取到 `synth_ppe_missing_02` / `synth_ppe_missing_01`（因为复制并改写 JSON 后 mtime 不同；`/api/latest` 按文件 mtime 取）；两者都是真实历史报告，流程完全一致。live 的 latest 是 `synth_ppe_missing_02`。

### 6.3 复现

```powershell
# 0) 准备：live 8000 已在跑；node 用 bundled node
$node = 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe'
cd D:\XHHinfo\projects\lab-safety-agent-v0.1

# 1) 重建一次性 temp 副本并起 8123（会先停 8123 监听，不碰 8000）
powershell.exe -NoProfile -ExecutionPolicy Bypass -File reports\fusion\qa\ui_click_audit_r860_rebuild_temp.ps1

# 2) 全量 = live（非破坏）+ temp（含写）依次跑，写最终 JSON/截图
& $node reports\fusion\qa\ui_click_audit_r860.mjs --mode all
#   也可分跑：--mode live / --mode temp；或把已有 _live_r860.json/_temp_r860.json 合并：
#   --mode merge --live-file ... --temp-file ...
```

- 单步证据在 `UI_CLICK_AUDIT_r860.json` → `runs.live.steps[]` / `runs.temp.steps[]`（1-based `seq` 与日志一致）；覆盖/未点实例在 `merged`。
- 截图：`ui_click_audit_r860_shots/live_*.png`（19）与 `temp_*.png`（20），其中 `temp_16_feedback_draft.png`、`live_12_versions.png` 等可作人工复核入口；完整数值以 JSON 为准。

### 6.4 未覆盖 / 限制

- 仅 **1440×900 桌面**；未测窄屏/移动端（`closeNav`、`shade` 只在 `<1000px` 出现，故未进 92 类）。
- **31 个同类型重复实例未逐一点**（其余事件的一次键、其余 4 条已有试剂的删除、其余版本的晋升/回滚、其余 3 路「启用」/3 路「停用」/7 个「保存权重」）；它们是同一 handler 的重复列表项，类型已覆盖。明细见附录 B；`merged.unclicked` 可机读。
- 文件选择器只验证「点了会弹出」（`Page.fileChooserOpened`），未在原生选择器里选真实文件；OS 拖拽上传未测。
- 未测真实外部模型：`testSettings` 只验证无 Key 校验；未用真实 Key 调模型；真实分析（非 mock）未跑（防外部调用/计费）；`twin` 仅在 mock 报告上验证。
- 未测试表单控件的所有组合（如事件状态筛选、搜索、bbox 数值输入、视频抽帧、覆盖环境变量 checkbox 等）；仅做了上述 8 项关键交互。
- 未做并发/多用户、刷新恢复、失败重试、权限/安全测试；live 由其他 agent 共用，若审计瞬间有外部写入无法归因（本轮哈希完全一致、0 非 GET）。

---

## 附录 A：92 个按钮类型（按 id/文案去重）

> 「实例数」= 同一类型的不同 data 目标/弹窗/列表项数量；「已点实例」= 至少被真点过一次；结论按类型（任一实例失败即 FAIL）。逐实例以 `merged.occurrences` 为准。

| # | 按钮类型（id / 文案） | tag | 实例数 | 已点实例 | 结论 |
|---:|---|---|---:|---:|---|
| 1 | `advancedBtn` | button | 1 | 1 | 通过 |
| 2 | `aiGuideGoSettings` | button | 1 | 1 | 通过 |
| 3 | `aiGuideModelRef` | button | 1 | 1 | 通过 |
| 4 | `aiGuideOverview` | button | 1 | 1 | 通过 |
| 5 | `aiOverviewGateway` | button | 1 | 1 | 通过 |
| 6 | `aiOverviewGuide` | button | 1 | 1 | 通过 |
| 7 | `aiOverviewModelRef` | button | 1 | 1 | 通过 |
| 8 | `aiOverviewRefresh` | button | 1 | 1 | 通过 |
| 9 | `approveBbox` | button | 1 | 1 | 通过 |
| 10 | `clearBbox` | button | 1 | 1 | 通过 |
| 11 | `defaults` | button | 1 | 1 | 通过 |
| 12 | `dlJson` | button | 1 | 1 | 通过 |
| 13 | `dlMd` | button | 1 | 1 | 通过 |
| 14 | `dropzone` | div | 1 | 1 | 通过 |
| 15 | `dutyReviewBtn` | button | 1 | 1 | 通过 |
| 16 | `fbBtn` | button | 1 | 1 | 通过 |
| 17 | `gatewayRefresh` | button | 1 | 1 | 通过 |
| 18 | `help` | button | 1 | 1 | 通过 |
| 19 | `invAdd` | button | 1 | 1 | 通过 |
| 20 | `latestBtn` | button | 1 | 1 | 通过 |
| 21 | `modelRefGoSettings` | button | 1 | 1 | 通过 |
| 22 | `modelRefRefresh` | button | 1 | 1 | 通过 |
| 23 | `modePill` | button | 1 | 1 | 通过 |
| 24 | `navToggle` | button | 1 | 1 | 通过 |
| 25 | `openAiGuide` | button | 1 | 1 | 通过 |
| 26 | `openAiOverview` | button | 1 | 1 | 通过 |
| 27 | `openEventBbox` | button | 1 | 1 | 通过 |
| 28 | `openEventReport` | button | 1 | 1 | 通过 |
| 29 | `promoteInline` | button | 1 | 1 | **FAIL** |
| 30 | `refreshEvents` | button | 1 | 1 | 通过 |
| 31 | `removeFile` | button | 1 | 1 | 通过 |
| 32 | `replaceFile` | button | 1 | 1 | 通过 |
| 33 | `returnBtn` | button | 1 | 1 | 通过 |
| 34 | `runBtn` | button | 1 | 1 | 通过 |
| 35 | `saveSettings` | button | 1 | 1 | 通过 |
| 36 | `settingsOpenAiOverview` | button | 1 | 1 | 通过 |
| 37 | `settingsOpenGateway` | button | 1 | 1 | 通过 |
| 38 | `settingsOpenModelRef` | button | 1 | 1 | 通过 |
| 39 | `submitBbox` | button | 1 | 1 | 通过 |
| 40 | `submitEventReview` | button | 1 | 1 | 通过 |
| 41 | `swapSamples` | button | 1 | 1 | 通过 |
| 42 | `tab-bbox` | button | 1 | 1 | 通过 |
| 43 | `tab-events` | button | 1 | 1 | 通过 |
| 44 | `tab-feedback` | button | 1 | 1 | 通过 |
| 45 | `tab-inventory` | button | 1 | 1 | 通过 |
| 46 | `tab-report` | button | 1 | 1 | 通过 |
| 47 | `tab-result` | button | 1 | 1 | 通过 |
| 48 | `tab-settings` | button | 1 | 1 | 通过 |
| 49 | `tab-trace` | button | 1 | 1 | 通过 |
| 50 | `tab-versions` | button | 1 | 1 | 通过 |
| 51 | `testSettings` | button | 1 | 1 | 通过 |
| 52 | `twinBtn` | button | 1 | 1 | 通过 |
| 53 | “保存权重” | button | 8 | 1 | 通过 |
| 54 | “驳回误报” | button | 4 | 1 | 通过 |
| 55 | “查看 / 更换视觉模型” | button | 1 | 1 | 通过 |
| 56 | “查看报告” | button | 1 | 1 | 通过 |
| 57 | “查看分析过程” | button | 1 | 1 | 通过 |
| 58 | “查看接入指引” | button | 1 | 1 | 通过 |
| 59 | “查看详情” | button | 4 | 2 | 通过 |
| 60 | “打开推演动画（GIF）” | a | 1 | 1 | 通过 |
| 61 | “个人防护” | button | 1 | 1 | 通过 |
| 62 | “关闭 AI 透明总览” | button | 1 | 1 | 通过 |
| 63 | “关闭帮助” | button | 1 | 1 | 通过 |
| 64 | “关闭接入指引” | button | 1 | 1 | 通过 |
| 65 | “关闭设置” | button | 1 | 1 | 通过 |
| 66 | “关闭识别准确率与融合来源” | button | 1 | 1 | 通过 |
| 67 | “规则与案例依据” | summary | 1 | 1 | 通过 |
| 68 | “回滚到此版本” | button | 4 | 1 | 通过 |
| 69 | “回滚上次改动” | button | 1 | 1 | 通过 |
| 70 | “技术详情（供排查）” | summary | 1 | 1 | 通过 |
| 71 | “晋升为当前策略” | button | 3 | 1 | 通过 |
| 72 | “配置模型” | button | 1 | 1 | 通过 |
| 73 | “启用” | button | 5 | 2 | 通过 |
| 74 | “确认成立” | button | 4 | 1 | 通过 |
| 75 | “热源操作” | button | 1 | 1 | 通过 |
| 76 | “删除” | button | 6 | 1 | 通过 |
| 77 | “稍后再说” | button | 1 | 1 | 通过 |
| 78 | “实验区饮食” | button | 1 | 1 | 通过 |
| 79 | “试剂管理” | button | 1 | 1 | 通过 |
| 80 | “停用” | button | 5 | 2 | 通过 |
| 81 | “通道障碍” | button | 1 | 1 | 通过 |
| 82 | “完成” | button | 1 | 1 | 通过 |
| 83 | “液体洒漏” | button | 1 | 1 | 通过 |
| 84 | “已排除 2 个：yolo_world、ctg2_yolo11s” | summary | 1 | 1 | 通过 |
| 85 | “已排除 3 个：deepseek_vlm、yolo_world、ctg2_yolo11s” | summary | 1 | 1 | 通过 |
| 86 | “已排除 4 个：yolo_world、grounding_dino、owlv2、ctg2_yolo11s” | summary | 1 | 1 | 通过 |
| 87 | “已排除 5 个：coco_yolo_ens、yolo_world、grounding_dino、owlv2、ctg2_yolo11s” | summary | 1 | 1 | 通过 |
| 88 | “已排除 5 个：deepseek_vlm、yolo_world、grounding_dino、owlv2、ctg2_yolo11s” | summary | 1 | 1 | 通过 |
| 89 | “已排除 6 个：deepseek_vlm、coco_yolo_ens、yolo_world、grounding_dino、owlv2、ctg2_yolo11s” | summary | 1 | 1 | 通过 |
| 90 | “预填 CommandCode DeepSeek V4.1 Flash” | button | 1 | 1 | 通过 |
| 91 | “预填 Kimi K3.1 Pro” | button | 1 | 1 | 通过 |
| 92 | “知道了” | button | 3 | 3 | 通过 |


---

## 附录 B：31 个未逐一点击的重复实例（全部为已覆盖类型的重复列表项）

按类型分组（`merged.unclicked` 的派生；完整 occKey 见 JSON）：

- **text:确认成立** × 3：`text:确认成立|data-review-action=confirm&data-review-for=evt_7dd94fb321e950158798426a`、`text:确认成立|data-review-action=confirm&data-review-for=evt_636aa000417c589da7e66912` 等
- **text:驳回误报** × 3：`text:驳回误报|data-review-action=reject&data-review-for=evt_7dd94fb321e950158798426a`、`text:驳回误报|data-review-action=reject&data-review-for=evt_aff5180c6e095b0e92e81ada` 等
- **text:查看详情** × 2：`text:查看详情|data-event-open=evt_636aa000417c589da7e66912`、`text:查看详情|data-event-open=evt_7032f743ee14572b86ca4d9f`
- **text:删除** × 5：`text:删除|data-inv-del=乙醇`、`text:删除|data-inv-del=丙酮` 等
- **text:回滚到此版本** × 3：`text:回滚到此版本|data-rollback=v0.5`、`text:回滚到此版本|data-rollback=v0.7` 等
- **text:晋升为当前策略** × 2：`text:晋升为当前策略|data-promote=v0.7`、`text:晋升为当前策略|data-promote=v0.8`
- **text:启用** × 3：`text:启用|data-fusion-toggle=coco_yolo_ens|dialog=modelRef`、`text:启用|data-fusion-toggle=grounding_dino|dialog=modelRef` 等
- **text:保存权重** × 7：`text:保存权重|data-fusion-weight-save=coco_yolo_ens|dialog=modelRef`、`text:保存权重|data-fusion-weight-save=grounding_dino|dialog=modelRef` 等
- **text:停用** × 3：`text:停用|data-fusion-toggle=owlv2|dialog=modelRef`、`text:停用|data-fusion-toggle=vlm_v3|dialog=modelRef` 等


> 合计 31 个：确认成立×3、驳回误报×3、查看详情×2、删除×5、回滚到此版本×3、晋升为当前策略×2、启用×3、保存权重×7、停用×3。全部为服务端同一接口 / 同一前端 handler 的重复实例；对应类型均已至少点过一次，且除 P1 的 `promoteInline` 外全部通过。

---

## 附录 C：`UI_CLICK_AUDIT_r860.json` 字段速查

- `meta`：审计名、时间、viewport、Edge、mode、live/temp URL。
- `runs.live` / `runs.temp`：`startedAt/endedAt`、`engine`、`states[]`（每个枚举快照的按钮/控件清单）、`steps[]`（逐次点击证据）、`types[]`、`occurrences[]`、`controls[]`、`controlChecks[]`、`bootErrors[]`、`shots[]`。
- `runs.live.dataHash`：12 项跟踪哈希 `before/after/changed`；`runs.live.nonGetRequests`；`runs.live.liveWrites`。
- `merged`：跨两轮合并去重后的 `types/occurrences/controls`、`totals`、`deadSteps`、`failedSteps`、`unclicked`。
- 每步 `steps[i]` 关键字段：`seq, mode, scenario, name, write, clicked, outcome(passed/failed/dead/skipped/unavailable/blocked), reason, target{occKey,id/tag/text/data,disabled,dialog,...}, clickAt{x,y,covered,top,rect}, before/after{state,flags,dialogs,errors}, domChanged, change{text,input,dialogs,panel,flags,state}, network[], httpErrors[], consoleErrors[], consoleWarnings[], exceptions[], dialogs[], fileChoosers[], downloads[], downloadedFiles[], newTargets[], netFailed[], noticesAfter{}, newErrors[], newWarnings[], durationMs, untilMet, promptText`。
- `deadSteps=[]`；`failedSteps` 仅 1 条（temp #138，`id:promoteInline`，HTTP 400 `/api/promote` + alert）。
