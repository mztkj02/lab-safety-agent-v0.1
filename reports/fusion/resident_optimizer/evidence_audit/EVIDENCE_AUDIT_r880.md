# 常驻 evidence-audit · r880（2026-12-21 17:00）

> 本轮补上 r855 没做的一步：在**真实 headless Edge** 里对**临时副本 Flask 服务**做 GUI 回归，验证 EA-03/EA-04 与 `gui_verify_r799.md` 遗留低优项。
> 真实 8001 活服务全程未访问；浏览器 3 个 POST 只到 `127.0.0.1` 上的 temp-copy app。真实项目 `src/app/ui/configs/versions/rules` 在运行前后 hash 全同（`real_project_unchanged=true`）。
> 原始结果：`gui_verify_r880.json`（49327 B，sha256 `a197403c01b2b8e78946d838a21729ef82cca950c5f258065ed929dc52026b37`）、浏览器原始 JSON `gui_probe_r880_raw.json`（33518 B，sha256 `34c8eebc…29a`）、8 张截图 `gui_verify_r880_*.png`。

![桌面 1440×1000：真点击晋升 v0.8 后，v0.9-rules-fast 基线卡仍在列表且可回滚](gui_verify_r880_desktop_1440_after_promote_v08.png)

## 0. 结论（先看）

1. **EA-03 真实浏览器 PASS**：在最新工作区（HEAD `9ad232a`，server 13:34 / ui 13:40）真点“晋升为当前策略”v0.8 → `POST /api/promote` **200**、current 变 v0.8、卡片仍 **14** 张；原本会消失的 `v0.9-rules-fast` 卡片存在且出现“回滚到此版本”。
2. **EA-04 真实浏览器 PASS**：再真点基线卡“回滚到此版本” → `POST /api/rollback` **200**、current 回 `v0.9-rules-fast`；再次对当前版调用页面 `rollback()` → `POST /api/rollback` **400**，alert 文案为“**v0.9-rules-fast 已是当前生效版本，无需回滚。**”，不含“未生效草案/未过闸门/被拒”。
3. **r799 低优项 1/2/3/4 已在当前 UI 解决**：v0.13 徽标显示“待人工验收”（v0.1/v0.2 为“历史生效 · 未过闸门”，不再叫“历史版本”）；当前版回滚文案正确；`.ver` 已 `flex-wrap:wrap`，截图中“不可晋升（未过闸门）”不再在括号中间断行；模型设置页预设显示 **智谱 GLM**（`providerSelect=zhipu`，base_url=`https://open.bigmodel.cn/api/paas/v4`，model=`glm-4v-flash`），不再是 OpenAI。
4. **r799 第 5 项**（r791 未提交）已过时：r791 早已在 HEAD `48f2075`，本轮基线 HEAD 已到 `9ad232a`。**第 6 项回滚白名单**仍是既有产品政策（v0.1/v0.2 不可回滚），本轮未改变。
5. **桌面/手机无 console/页面错误**：console 0 条、Network failed 0、页面内错误 0；requests 12/responses 12/3 POST（promote 200、rollback 200、rollback 400）。390×844 手机 docSW=innerW=390、14 卡、按钮 100×33，无横向溢出。
6. **边界**：所有 POST 都发往临时副本 server；temp 结束后 current 回 `v0.9-rules-fast`、14 个版本、规则库 == `rules_v0.9-rules-fast.json` 快照。未 commit、未请求活服务；真实项目 hash 前后 `unchanged=True`。
7. **仍未修**：EA-05/06/07（r852）与 r870 的 EA-06/07 补丁提案仍未被主线合入；本轮不涉及，仍 strict xfail，见 `EVIDENCE_AUDIT_r852.md` / `EVIDENCE_AUDIT_r870.md`。

## 1. 环境与方法

| 项 | 值 |
|---|---|
| 代码 | HEAD `9ad232a`（r865–r869 已 commit）；`app/server.py` 13:34:18 sha `ccca5d53ba37dc1a…`；`ui/index.html` 13:40:28 sha `acac502d404aa3f6…` |
| 浏览器 | Microsoft Edge `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`，`--headless=new` + CDP（Node v24，`Runtime/Page/Network/Input.dispatchMouseEvent`） |
| 服务 | `create_app(tempfile copy)` + werkzeug `make_server("127.0.0.1", 随机端口)`，仅复制 `ui/configs/versions/rules/memory`；本轮实际端口 53877，`base=http://127.0.0.1:53877/` |
| 活服务 | **未访问 8001**；本进程未读/写真实 events.sqlite3；浏览器 POST 全部由 temp app 处理 |
| 副本 | 初始 current `v0.9-rules-fast`、14 个 strategy 文件；浏览器操作后仍当前基线、14 版本、规则 == 基线快照 |
| 真实项目保护 | 比较 `configs/strategy_current.json`、`rules/lab_safety_rules.json`、`src/shadow_evidence_store.py`、`app/server.py`、`ui/index.html` 运行前后 sha256：`unchanged=True` |
| 复现入口 | `gui_verify_r880.py`（Python 建副本/服务/启动 browser）、`gui_probe_r880.mjs`（Edge/CDP 交互） |
| 定向测试 | 本轮另跑 `pytest test_evidence_gap_r831.py test_evidence_gap_r852.py -q` → **20 passed, 3 xfailed in 2.12s**（`pytest_gap_r880.txt`，xfailed=EA-05/06/07） |

**方法说明**：Python 用 `Tempfile.TemporaryDirectory` 建 `proj`，复制必要目录后 `create_app(copy_root)`，werkzeug 在随机回环端口后台线程起服务；Node 起 headless Edge，`Page.navigate` 到 base，用 `Input.dispatchMouseEvent` 做真实鼠标点击。为了让验证能“点按钮真发请求”，只在页面注入 `window.prompt`/`window.alert` 的**对话框替身**（返回固定确认人 `ea-browser-r880`、收集 alert 文案），**没有拦截 fetch**；因此页面内的 `POST /api/promote`、`POST /api/rollback` 真的打到了 temp app（Network 已记录 3 个 POST 与状态码）。

## 2. 桌面 1440×1000：真点击链路

### 2.1 首次加载与版本列表

- `state.live=true`、current=`v0.9-rules-fast`、`state.versions=14`、`versionDetailsCount=0`（首屏不预拉 details，符合 r791 修复后的懒加载）。
- `docSW=1425, innerW=1440`，页面无横向溢出；首屏截图 `gui_verify_r880_desktop_1440_firstscreen.png`。
- 真点“策略版本”后，`/api/versions` 请求发出并返回 14 个 details；14 张卡渲染。

**卡徽标（真实 DOM innerText）**：

| 版本 | 徽标 |
|---|---|
| v0.1 / v0.2 | 历史生效 · 未过闸门 |
| v0.3 / v0.4 | 待人工验收 |
| v0.5 / v0.7 / v0.8 | 已过闸门（审批 auto_dev_loop，按钮 晋升+回滚） |
| v0.6 | 闸门拒绝 |
| v0.9-rules-fast | **当前生效**（审批 pending_api_evaluation） |
| v0.9 / v0.10 / v0.11 / v0.12 | 草案 |
| v0.13 | **待人工验收**（审批“agent_iteration_20261218（待人工验收）”） |

初始可见：promote 按钮 3 个、rollback 按钮 3 个；v0.13 无按钮。截图 `gui_verify_r880_desktop_1440_versions_before.png` / `_full.png`。

### 2.2 真点击晋升 v0.8（EA-03 关键）

- 点击 `[data-promote="v0.8"]`（真实鼠标事件）。
- prompt 文案收到：“把 v0.8 设为当前生效策略。请输入确认人姓名…”；alert 收到：“已切换到策略 v0.8（确认人：ea-browser-r880），下次分析将使用该版本。”
- Network：`POST /api/promote` body `{"version":"v0.8","reviewer":"ea-browser-r880"}` → **200**；随后 `GET /api/versions` 200。
- DOM：`state.currentVersion=v0.8`，卡片数 **14**（修前 EA-03 为 13）；`v0.9-rules-fast` 卡显示“历史生效 · 未过闸门”“审批：pending_api_evaluation”“不可晋升（未过闸门）”“**回滚到此版本**”（100×33，可点）。
- 截图：`gui_verify_r880_desktop_1440_after_promote_v08.png`（见报告首图）。

### 2.3 真点击回滚基线（EA-03 闭环）

- 点击 `[data-rollback="v0.9-rules-fast"]`。
- prompt 文案：“回滚到历史版本 v0.9-rules-fast（配置+规则库快照一起回退）。请输入确认人姓名：”；alert：“已回滚到 v0.9-rules-fast（确认人：ea-browser-r880），配置与规则库已一起回退。”
- Network：`POST /api/rollback` body 同上基线 → **200**；`GET /api/versions` 200。
- DOM：current 回 `v0.9-rules-fast`，14 卡，基线卡为 `.ver.cur` 当前生效；无重复卡/无残留按钮。
- 截图：`gui_verify_r880_desktop_1440_after_rollback_baseline.png`。

### 2.4 当前版回滚文案（EA-04）

- 在页面环境调用 `rollback('v0.9-rules-fast')`（仍走同一 UI 函数、真实 fetch）。
- Network：`POST /api/rollback` → **400**；alert：“**v0.9-rules-fast 已是当前生效版本，无需回滚。**”
- 断言：文案同时含“已是当前”“无需回滚”，不含“未生效草案”“未过闸门”“被拒版本”；current 未变。

### 2.5 设置页 preset（r799 低优 4）

- 真点 `#tab-settings`，等待设置加载。
- `#setProvider` 实际选中 **`zhipu` / “智谱 GLM”**；baseUrl `https://open.bigmodel.cn/api/paas/v4`；model `glm-4v-flash`；`overrideEnv=false`。
- 说明 `pickProviderPreset(provider, base_url)` 已按 base_url 推断；不再出现“服务商预设 OpenAI + bigmodel 地址”的不一致。
- 截图：`gui_verify_r880_desktop_1440_settings.png`。

## 3. r799 遗留低优项逐项复核

| r799 §7 项 | 当前 r880 结论 | 证据 |
|---|---|---|
| 1 v0.13 徽标语义 | **已修** | v0.13 显示“待人工验收”，not“历史版本”；v0.1/v0.2 显示“历史生效 · 未过闸门” |
| 2 当前版回滚报错文案 | **已修** | 真实 400 alert：“v0.9-rules-fast 已是当前生效版本，无需回滚。” |
| 3 版本卡局部换行 | **已改善/可读** | CSS `.ver{…flex-wrap:wrap}`；截图 v0.13 文本完整换行，“不可晋升（未过闸门）”不在括号中间断开；v0.5/0.7/0.8 按钮同排 |
| 4 模型设置预设不一致 | **已修** | DOM select=zhipu/智谱 GLM，base_url=bigmodel，model=glm-4v-flash（不是 OpenAI） |
| 5 r791 修复未提交 | **已过时** | 当前 HEAD 9ad232a；r791 已在更早 commit 48f2075；`test_selfevo_api_r791.py` 已存在 |
| 6 回滚白名单语义 | **政策未变（非缺陷）** | v0.1/v0.2 仍不可回滚；仅过闸历史版+声明基线可回滚；本轮未动 |

> 结论：r799 的 4 个低优问题在最新 UI 上或已修或已成为可读的既有设计；不需要再开修复项。仍有 EA-05/06/07 证据链缺口的 strict xfail 与 r870 补丁未合入，与 GUI 无关。

## 4. 手机 390×844 与网络/控制台

- 刷新后 `state.live=true`、current `v0.9-rules-fast`；`docSW=390=innerW=bodySW`，无横向溢出。
- 真点 `#navToggle`：`aria-expanded=true`、`navOpen=true`、shade 显示、焦点落 `closeNav`。
- 抽屉内真点“策略版本”：`versionDetails=14`、`#versions .ver=14`、`docSW=390`；可见回滚按钮 `v0.5` 尺寸 **100×33**（与桌面一致）。截图 `gui_verify_r880_mobile_390_firstscreen.png` / `_versions.png`。
- 全流程 console 0 条、exception 0、Network failed 0；12 requests/12 responses，3 个 POST：promote 200、rollback 200、rollback 400。

## 5. 产物与边界

| 文件 | 说明 |
|---|---|
| `gui_verify_r880.py` | 建 temp 副本、起随机端口 Flask、驱动 Edge；真实项目 hash 前后比较；退出时关闭服务 |
| `gui_probe_r880.mjs` | CDP 真实点击、DOM 采样、截图、Network/Console 记录；JSON 写 `gui_probe_r880_raw.json` |
| `gui_verify_r880.json` | 汇总：server、浏览器 checks、real_project unchanged、temp final、截图 |
| `gui_probe_r880_raw.json` | 浏览器原始 JSON（全 checks/requests/responses/console/截图元数据） |
| `gui_verify_r880_*.png` | 8 张：桌面首屏/versions before/after promote/after rollback/settings，手机首屏/versions；共约 0.9 MB |
| `gui_verify_r880_stdout.txt` | Python+server 日志与原始终端输出 |
| `pytest_gap_r880.txt` | 当前代码定向测试：r831+r852 → 20 passed, 3 xfailed（2.12s；xfailed=EA-05/06/07） |

**边界**：① 验证对象是 **temp 副本**，不是生产 8001；POST 仅到 temp 回环端口，不能据此称“生产已在线验证”。② Edge headless 走真实输入管线，但不是 OS 级人工目视；只测 1440×1000 与 390×844。③ 未做屏幕阅读器人工走查；a11y 逻辑仍由既有测试覆盖（本轮未跑全套）。④ 本轮只定向重跑 r831+r852（20 passed, 3 xfailed）；未跑全仓测试。⑤ 未 commit。

## 6. 下一步

1. **主线（可选）**：合入 r870 的 EA-06/EA-07 补丁（`proposed_ea06_ea07_r870.diff`），再把 r852 对应 xfail 转正式断言；EA-05 需外部锚点/threat model。
2. **GUI 侧**：r799 低优项已闭环；后续如需演示证据，可用本套 `gui_verify_r880.py` 复跑，不要跑活服务。
3. 若主线再改 `server.py`/`ui/index.html`，本浏览器探针可作为实时回归；只读 temp 副本，不会碰生产状态。
