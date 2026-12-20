# GUI × 自进化 r790 修复复核（r799，2026-12-20 晚）

## 结论（先看）

- **r790 提交版（HEAD `f89bcd1` 的 `app/server.py` + `ui/index.html`）实测有 3 个问题，2 高 1 中，均属实**：
  1. **[高｜已修] v0.13 回滚旁路**：r790 的 `can_rollback` 只看 `status∈(active,superseded,retired) 且 accepted≠False`。v0.13 的 `status=active, gate_accepted=null, approved_by="agent_iteration_20261218（待人工验收）"` → `can_rollback=true`。**修复前活服务** `POST /api/rollback {"version":"v0.13","reviewer":"r799-verify"}` **返回 200**，当前策略被切到 v0.13、规则库被 `rules_v0.13.json` 快照覆盖（临时副本复现同样 200）。**r791 工作区修复后**：`can_rollback=false`，临时副本同请求 **400**。
  2. **[高｜已修] 版本页 details 首次打开不加载**：r790 的 `boot()` 只用 `/api/status` 的版本号列表 `renderVersions()`，`selectTab('versions')` 不拉 `/api/versions`；只有跑完一次 `/api/analyze`（或提交反馈）才 `refreshVersions()`。所以**首屏/刷新后点"策略版本"**：所有非当前版本显示"未评测 + 不可晋升（未过闸门）"，无"已过闸门/闸门拒绝/历史版本"、无审批人、无任何"晋升/回滚"按钮。**r791 修复后**：实测首次加载 `versionDetailsCount=0`、`/api/versions` 未请求；真点击"策略版本"后才发请求并正确渲染 14 张卡片。
  3. **[中｜已修] 既有测试被 r790 改坏**：`tests/test_server_api.py::test_promote_requires_reviewer` 期望 gated 晋升 200，实际 400；r790 没改测试、也没给 `/api/versions`、`/api/rollback` 加回归测试（其"72 passed"不含 `test_server_api.py`）。r791 已修 fixture 并新增 `tests/test_selfevo_api_r791.py`（3 条）。

- **对当前工作区（r790 + 未提交 r791 修复）复测：全部通过**。`93 passed, 2 skipped`；生产状态 24 个文件与探测前逐文件 sha256 一致、state 目录 `git status` 干净；真浏览器 1440×1000 / 390×844 无 console 错误、无横向溢出、0 个死按钮、只发出 GET（20 次，API 响应全 200）。
- 当前仍有 4 个**低优先级**遗留（不影响本轮通过）：v0.13 徽标仍显示"历史版本"、当前版本回滚报错文案不准确、版本卡局部换行、模型设置"服务商预设 OpenAI"与 bigmodel 地址不一致（详见 §7）。
- ⚠️ **验证过程事故已恢复**（见 §8）：修复前对活服务发"应被拒"的 v0.13 回滚请求时它实际返回 200，短暂改动了生产 4 个文件；已按字节还原并通过 sha256 证明干净。r791 之后所有 POST 只在临时副本执行。
- 我未 commit；`r791` 修复（`app/server.py`、`ui/index.html`、`tests/test_server_api.py`、`tests/test_selfevo_api_r791.py`）在验证时仍是**未提交工作区改动**，请 Lead 决定提交。

## 1. 验证环境与范围

| 项 | 值 |
|---|---|
| 代码 | HEAD `f89bcd1`（r792）+ 工作区 r791 修复（22:46:01–22:46:45 落地；验证前 22:43 的首次探测仅 r790 代码） |
| 服务 | `python src/main.py serve --port 8001`（`.venv`），`http://127.0.0.1:8001` |
| 浏览器 | Microsoft Edge headless (`--headless=new`) + CDP：视口 1440×1000、390×844（mobile），真实 `Input.dispatchMouseEvent` 点击；Node v24.22.3 |
| API 安全方式 | 活服务**只发 GET**；所有 POST 用 `create_app(临时副本)` Flask test client；副本复制 `configs/versions/rules/memory/ui`，位于 `tmp/gui_verify_r799/proj_copy*` |
| 证据文件（临时） | `tmp/gui_verify_r799/api_probe_safe.json`、`browser_probe.json`、`api_probe_live_incident.json`（修复前事故原始记录） |
| 脚本（临时） | `tmp/gui_verify_r799/api_probe_safe.py`、`browser_probe.mjs` |
| 没做 | 未在真实项目提交反馈/晋升/回滚；未跑真实模型分析；未改生产数据（恢复后） |

## 2. `GET /api/versions` 明细（r791 复测，current=`v0.9-rules-fast`）

14 个版本全部返回 details；下列与浏览器实际渲染逐项一致。

| version | status | gate_accepted | approved_by | can_promote | can_rollback | GUI 徽标 / 按钮 |
|---|---|---|---|---|---|---|
| v0.1 | active | null | — | false | false | 历史版本；不可晋升；无按钮 |
| v0.2 | active | null | — | false | false | 历史版本；不可晋升；无按钮 |
| v0.3 | pending_human_confirmation | null | — | false | false | 未评测；不可晋升；无按钮 |
| v0.4 | pending_human_confirmation | null | — | false | false | 未评测；不可晋升；无按钮 |
| v0.5 | active | true | auto_dev_loop | **true** | **true** | 已过闸门；审批 auto_dev_loop；晋升 + 回滚 |
| v0.6 | rejected_by_dev_gate | false | — | false | false | 闸门拒绝；不可晋升；无按钮 |
| v0.7 | active | true | auto_dev_loop | **true** | **true** | 已过闸门；审批 auto_dev_loop；晋升 + 回滚 |
| v0.8 | active | true | auto_dev_loop | **true** | **true** | 已过闸门；审批 auto_dev_loop；晋升 + 回滚 |
| v0.9-rules-fast | active | null | pending_api_evaluation | false | false | **当前生效**；审批 pending_api_evaluation；无按钮 |
| v0.9 | draft | null | — | false | false | 未评测；不可晋升；无按钮 |
| v0.10 | draft | null | — | false | false | 未评测；不可晋升；无按钮 |
| v0.11 | draft | null | — | false | false | 未评测；不可晋升；无按钮 |
| v0.12 | draft | null | — | false | false | 未评测；不可晋升；无按钮 |
| v0.13 | active | **null** | agent_iteration_20261218（待人工验收） | false | **false**（修复后） | 历史版本；审批"待人工验收"；不可晋升；**无按钮** |

> r790 版实测 v0.13 `can_rollback=true`（见 §8 的 `live_versions`）；修复后为 false。v0.1/v0.2 是闸门之前的旧历史版本，r791 起也不可回滚（只保留"过闸历史版 + 声明的基线 v0.9-rules-fast"，注释见 `app/server.py:993-1001`）。

## 3. API 行为（临时副本，POST 不触生产）

**`/api/promote`（r791 复测）**

| 用例 | 期望 | 实际 |
|---|---|---|
| v0.10 草案 + reviewer | 400 闸门 | **400** `v0.10 未通过开发集统计闸门（accepted≠true），不能晋升…` |
| v0.13 active 但 gate=null + reviewer | 400 闸门 | **400** 同上句式 |
| v0.6 闸门拒绝 + reviewer | 400 | **400** 同上 |
| v0.9 草案 + reviewer | 400 | **400** 同上 |
| v0.10 无 reviewer / v0.5(已过闸门) 无 reviewer | 400 留名 | **400** `晋升必须填写确认人姓名（reviewer / approved_by）` |
| v0.99 不存在 / 非法版本号 | 404 / 400 | **404** / **400** |
| 副本：v0.5 + reviewer | 200 | **200** current=v0.5；active 仅 `[v0.5]`；approved_by=r799-verify；rules == `rules_v0.5.json` 快照 ✓ |

**`/api/rollback`（r791 复测）**

| 用例 | 实际 |
|---|---|
| v0.10 草案 / v0.3 pending_human / v0.6 gate-rejected | **400** `…不能当回滚目标；只能回滚到曾经生效的历史版本。` |
| v0.1 无 reviewer | **400** `回滚必须填写确认人姓名` |
| 当前 v0.9-rules-fast | **400**（目标已是当前，拒绝） |
| v0.13 + reviewer | **400**（r791 修复；r790 时为 **200**，见 §8） |
| v0.99 / 非法版本号 | **404** / **400** |
| 副本：v0.5 → 回滚 `v0.9-rules-fast`（带后缀） | **200**；current=`v0.9-rules-fast`；active 仅 `[v0.9-rules-fast]`；rules == `rules_v0.9-rules-fast.json` 快照 ✓（验证后缀正则 + 快照还原） |
| `tests/test_selfevo_api_r791.py` | v0.8 回滚 200、v0.13 回滚 400、v0.9-rules-fast 基线回滚 200 |

负向用例后副本状态不变（`copy_negative_state_unchanged=true`）；活服务仅 GET 后状态不变。

## 4. 真浏览器验证（Edge headless/CDP，r791 修复后的当前工作区）

- 桌面首屏：`state.live=true`、当前版本 `v0.9-rules-fast`、在线"模型 API"、值班总览"待复核 4 / 告警 0 / 在线"；`docSW=1425, innerW=1440`（滚动条），无溢出元素。
- 第一次点"策略版本"之前：`versionDetailsCount=0`、`/api/versions` **未请求**（仅 `/api/status`、`/api/settings`、`/api/events/review-queue`）。**真点击**后发出 `GET /api/versions`，`detailsCount=14`，14 张卡片渲染为 §2 的徽标/审批人/按钮。
- 真点击遍历全部 9 个 tab：`activePanel` / `pageTitle` / `category` / `aria-selected=true` 全部一一对应（桌面各 tab 均正常切换，无报错）。
- 版本卡实际 DOM（关键项）：
  - `v0.5 / v0.7 / v0.8`：徽标"已过闸门" + "审批：auto_dev_loop" + `晋升为当前策略` + `回滚到此版本`（共 3 个 promote、3 个 rollback 按钮）。
  - `v0.6`：徽标"闸门拒绝"，无按钮。
  - `v0.9-rules-fast`：徽标"当前生效"，审批 pending_api_evaluation，无按钮。
  - `v0.13`：徽标"历史版本"，审批"agent_iteration_20261218（待人工验收）"，"不可晋升（未过闸门）"，**无按钮**。
  - `v0.3/v0.4/v0.9/v0.10/v0.11/v0.12`："未评测"，无按钮。
- 动作按钮**活且不外发**（用页面内 `prompt/alert/fetch` 拦截验证，CDP 侧也记录到 **0 个非 GET 请求**）：
  - 点 `回滚到此版本`（v0.5）→ prompt 文案含"回滚到历史版本 v0.5…请输入确认人姓名"；留空 → alert"未填写确认人，已取消回滚。"，**0 请求**。
  - 填 `r799-verify` 再点 → 拦截到 `POST /api/rollback` body `{"version":"v0.5","reviewer":"r799-verify"}`，alert 显示伪造错误（请求未发到服务端）。
  - 点 `晋升为当前策略`（v0.8）→ 拦截到 `POST /api/promote` body `{"version":"v0.8","reviewer":"r799-verify"}`，prompt 文案含"把 v0.8 设为当前生效策略…"。
- 死控件动态审计（`addEventListener` 埋点 + 委托/表单提交/内联 onclick 追溯）：桌面 **67 buttons，67 wired，visible 19，unwired 0**；手机 **62 buttons，62 wired，visible 10，unwired 0**；disabledVisible 均为 0。r790 静态审计的 80 个 button/input/select/textarea 之外，这里补了真实点击级验证。
- 请求/控制台：20 次请求全为 GET；`/api/*` 12 次响应全 200；`console` 0 条、exception 0、requestFailed 0。
- 手机 390×844：首屏 `docSW=390=innerW`、无溢出；点 `#navToggle` 抽屉打开（`aria-expanded=true`、sidebar visible、shade 显示、焦点在 closeNav）；真点击抽屉内"策略版本"→ 抽屉关闭（`navOpen=false`、sidebar hidden）、标题"策略版本"、14 张卡片、每个按钮宽高 = 113×33 / 100×33，无横向溢出；整页 390×1616。手机按钮审计无 unwired。
- a11y 回归 `tests/test_gui_a11y.py` 通过（随 93 passed 内）；未做屏幕阅读器人工走查。

## 5. 测试结果

```
python -m pytest tests/test_selfevo_api_r791.py tests/test_server_api.py tests/test_gui.py \
  tests/test_gui_a11y.py tests/test_gui_high_risk_ppe_r773.py tests/test_evolution_gate.py \
  tests/test_review_loop_r788.py tests/test_risk_forecast_integration.py -q
→ 93 passed, 2 skipped in 16.06s
```
- 2 skipped：`tests/test_server_api.py` 里两个需要创建文件符号链接的用例（WinError 1314 权限不足，环境性 skip）。
- r790 状态时：`tests/test_server_api.py` 为 **1 failed, 27 passed, 2 skipped**（失败点即 `test_promote_requires_reviewer`，400≠200）；其余 5 个 GUI/进化套件 **56 passed**。r791 修复后全部转绿并新增 3 条 → 93。

## 6. 截图（`reports/fusion/gui_verify_r799_*.png`）

| 文件 | 尺寸 | 说明 |
|---|---|---|
| `gui_verify_r799_desktop_1440_firstscreen.png` | 1440×1000 | 桌面首屏：值班总览 + 分析工作台，在线 |
| `gui_verify_r799_desktop_1440_versions.png` / `_full.png` | 1440×1000 | 桌面策略版本页（真点击后）：14 卡片、闸门徽标/审批人/按钮 |
| `gui_verify_r799_desktop_1440_settings.png` | 1440×1000 | 模型设置页（顺带截图；见 §7 预设显示问题） |
| `gui_verify_r799_mobile_390_firstscreen.png` | 390×844 | 手机首屏，无横向溢出 |
| `gui_verify_r799_mobile_390_sidebar.png` | 390×844 | 手机抽屉打开（shade + 焦点 closeNav） |
| `gui_verify_r799_mobile_390_versions.png` | 390×844 | 手机策略版本视口首屏 |
| `gui_verify_r799_mobile_390_versions_full.png` | 390×1616 | 手机策略版本整页：14 卡片纵排、按钮可点 |
| `gui_verify_r799_mobile_390_versions_bottom.png` | 390×844 | 手机滚到底部（页脚/免责声明） |

![桌面 1440×1000 策略版本页：闸门徽标、审批人、可回滚/晋升按钮（v0.13 无按钮）](gui_verify_r799_desktop_1440_versions.png)

![手机 390 策略版本整页（390×1616）：14 张卡片无横向溢出](gui_verify_r799_mobile_390_versions_full.png)

![桌面 1440 首屏](gui_verify_r799_desktop_1440_firstscreen.png)

![手机 390 抽屉打开](gui_verify_r799_mobile_390_sidebar.png)

## 7. 剩余低优先级发现 / 建议（不阻断）

1. **v0.13 徽标语义**：gate=null 且审批是"待人工验收"，但 `renderVersions()` 的徽标仍取 status=active → 显示"历史版本"（v0.1/v0.2 也是如此）。现在已无按钮，但建议：`gate_accepted!==true` 且非基线时显示"待验收/未评测"，不要把待验收候选叫历史版本；同时 `不可晋升（未过闸门）` 对纯历史版本读起来像"候选被拒"。
2. **回滚报错文案**：对"当前版本"或已被 gate 的当前版回滚，返回 `…是未生效草案/未过闸门/被拒版本，不能当回滚目标`，与"当前生效"事实不符；建议区分"目标已是当前版本，无需回滚"。
3. **版本卡局部换行**：1440 下 v0.13 卡"不可晋升（未过闸门）"在括号中间换行、审批文字换行；v0.5/0.7/0.8 的两个按钮在窄卡里上下排。可读、可点，仅观感。
4. **模型设置预设不一致（既有问题，非 r790）**：页面"服务商预设"显示 OpenAI，但接口地址是 `https://open.bigmodel.cn/api/paas/v4`、模型 `glm-4v-flash`；`renderSettings()` 直接回填 `provider`，不按 base_url 推断。建议显示"自定义"或按 base_url 同步预设。
5. **r791 修复未提交**：`git status -- app ui tests` 仍是 `M app/server.py`、`M ui/index.html`、`M tests/test_server_api.py`、`?? tests/test_selfevo_api_r791.py`。不提交则 r790 的 2 个高危仍会在 HEAD 复现。另：新测试仅 API 层 3 条，没有覆盖"首次点击 versions 必须拉 details / 按钮渲染"的浏览器回归。
6. 回滚白名单语义（产品决策）：r791 后 v0.1/v0.2 等预闸门历史版本不可回滚，只有 accepted=True 历史版 + `v0.9-rules-fast` 基线可回滚；如课程/演示需要回滚到 v0.1/v0.2，需要再放宽白名单。

## 8. ⚠️ 验证过程事故与恢复（透明记录）

- 22:43 首次探测（此时工作区仍是 r790 代码），我把 `POST /api/rollback {"version":"v0.13","reviewer":"r799-verify"}` 当作"预期 400"的负向用例发给活服务 8001——**它返回 200**（即发现 1），把生产当前策略切到 v0.13；紧接着的"当前 v0.9-rules-fast"回滚用例因 current 已变成 v0.13 也返回 200，又把 current 切回 v0.9-rules-fast。结果：`approved_by/approved_at/decision_note` 被改写、规则快照被覆盖；共 4 个文件变化：

| 文件 | 探测前 sha256[:16] | 事故后 sha256[:16] |
|---|---|---|
| `configs/strategy_current.json` | `f48d52be76c54a1e` | `b1670efd88fe6c9a` |
| `versions/strategy_v0.13.json` | `cc288ad2883e405f` | `c2ea777138bd0d9e` |
| `versions/strategy_v0.9-rules-fast.json` | `f40a908e9e1549d7` | `b1670efd88fe6c9a` |
| `versions/rules_v0.9-rules-fast.json` | `f559a0e072555132` | `0527839dfa6e15b1` |

- **恢复做法**：`configs/strategy_current.json` 从 22:42 `pytest-1007` 临时目录里保留的字节级副本还原（29912B、`f48d52be…`；内容与 HEAD 的 JSON 等价，仅 CRLF 换行差异）；三个 `versions/` 文件从 `git show HEAD:<path>` 的字节还原（其探测前 hash 与 HEAD 相等）。**未 commit、未动 git index**。
- **恢复校验**：对 `configs/strategy_current.json` + `rules/lab_safety_rules.json` + `versions/*.json` + `memory/**` 共 **24 个文件**重算 sha256 → 与探测前 `snapshot_before` **完全一致（diff=[]）**；`git status -- configs versions rules memory` 干净；当前 `version=v0.9-rules-fast`；v0.13 的 `approved_by` 已还原为 `agent_iteration_20261218（待人工验收）`；v0.9-rules-fast 的 `approved_by` 还原为 `pending_api_evaluation`（`api_probe_safe.json` 的 `restored_state_equals_pre_incident_snapshot=true`）。
- 22:46 Lead 落地 r791 修复后我重启了 8001 服务（加载新代码），**之后所有 POST 只打临时副本**；浏览器全程只发 GET。事故原始数据留在 `tmp/gui_verify_r799/api_probe_live_incident.json` 供追溯。

## 9. 局限

- 未在真实项目上执行"成功"的晋升/回滚/反馈/分析：正向路径只在 `tmp` 副本（`configs/versions/rules/memory/ui`）验证；负向拒绝的 r790 行为是活服务观测（因此有 §8 事故），r791 修复后全在副本验证。
- r790 提交版的"首屏版本页错误渲染"没有单独截图：由 r790 代码（`boot()` 无 `refreshVersions`、`selectTab` 无 versions 分支、仅 `runAnalysis`/`submitFeedback` 调用）+ 修复后实测"点击前 details=0、`/api/versions` 未请求"共同证明；r790-only 的 API 旁路有 `api_probe_live_incident.json` 原始记录。
- Edge headless CDP 的鼠标事件走浏览器真实输入管线（`Input.dispatchMouseEvent`），但不是 OS 级指针/人工目视走查；未在 Chrome/Firefox/Safari 复测；只测了 1440×1000 与 390×844 两个视口。
- 未覆盖：事件复核/撤销、试剂新增删除、框选纠错、反馈提交、报告下载、真实模型 API 调用、PDF/打印；这些接口本轮只看了 GET 首屏加载与按钮接线。
- 服务启动会正常写 `reports/events.sqlite3`（运行时产物；未列入 24 个状态文件，`git status` 未显示变更）。
