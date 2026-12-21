# r866 · 全按钮点击审计（r860）P1/P2/P3 修复报告

- 日期：2026-12-21
- 输入：`reports/fusion/qa/UI_CLICK_AUDIT_r860.md` §2 P1/P2/P3（已重读）；在 r864（cleanroom-fixes）冻结后的工作树上接手。
- 结论：**P1 / P2 / P3 全部修复**；未 commit；未动真实 `versions/`、`configs/`、`memory/`、`reports/sessions`（浏览器验证全在隔离临时根）。
- 回归：**175 passed, 2 skipped**（含新增 8 项 r866 测试；2 skipped 是 `test_server_api.py` 既有文件符号链接用例，环境不能创建 symlink，与本轮无关）。
- 真实浏览器（Edge headless + CDP）：反馈 → 草案（v0.14）→ **无晋升按钮** + 闸门提示 + 撤回按钮 → 撤回成功；版本页 v0.15 出现「撤回草案」并撤回成功；下载文件名去重。**HTTP≥400 = 0、console.error = 0、JS 异常 = 0、`POST /api/promote` = 0**。

| 项 | 级别 | 状态 | 关键证据 |
| --- | --- | --- | --- |
| P1 反馈草案「确认并晋升」必 400 | P1 | ✅ 已修 | `can_promote=false` 时 `#promoteInline` 不渲染，显示指定闸门提示；后端闸门未放宽；浏览器实测无晋升请求、无 400 |
| P2 `can_withdraw` 草案无撤回按钮 | P2 | ✅ 已修 | 版本页按 `d.can_withdraw` 渲染「撤回草案」，走既有 `POST /api/rollback` 撤回语义；反馈卡同样给撤回按钮 |
| P3 下载文件名重复 sample_id | P3 | ✅ 已修 | 前端 `reportDownloadBaseName()` 去重（md blob / md fallback / json 三路径）+ 服务端 Markdown 附件名同样去重 |

---

## 1. 改动文件

| 文件 | 改动 |
| --- | --- |
| `ui/index.html` | 反馈卡按 `version_meta` 条件渲染晋升/撤回；版本页加「撤回草案」+ `withdrawDraft()`；已撤回徽标优先；下载名去重 helper |
| `app/server.py` | `/api/feedback`（含幂等分支）返回 `version_meta`；`/api/report/<sample>?format=md` 附件名去重 helper `report_download_base_name()` |
| `tests/test_ui_click_fixes_r866.py` | 新增 8 项测试（API 闸门/撤回、UI 静态接线、JS 纯函数由 Node 执行、服务端附件名） |
| `reports/fusion/qa/ui_click_fixes_r866_verify.mjs` 等 | 真实浏览器验证脚本 / 隔离临时根构建与种子脚本 / 截图 / JSON 证据 / pytest 输出（见 §6） |

后端闸门逻辑（`/api/promote` 的 `gate_accepted is not True → 400`）**未改**。未新增任何绕过闸门的接口或参数。

---

## 2. P1：反馈草案「确认并晋升为 vX」必失败

### 2.1 根因（与 r860 一致）

- 手动反馈生成的草案 `versions/strategy_v0.18.json` 的 `change_log[-1]` 没有 `dev_metrics` → `_version_meta()` 得 `gate_accepted=None`、`can_promote=False`、`can_withdraw=True`。
- 旧 `submitFeedback()` 无条件渲染 `#promoteInline` 并直接 `POST /api/promote` → 必 400；同页版本列表却正确地没有晋升按钮，自相矛盾。

### 2.2 是否能把反馈草案合法地标记 `accepted=true`？

查过 server 全部路由与 `src/self_evolution.py`：

- 写 `dev_metrics.accepted` 的唯一入口是 `src/self_evolution.py:914 record_gate_decision()`，由 `scripts/run_experiment.py:594` 的离线开发集 A/B（`--auto-evolve`，需 `data/` 开发集标注并实际跑预测）调用。
- `app/server.py` **没有**任何「对指定草案跑开发集闸门 / 标记 accepted」的 HTTP 端点；`/api/promote` 只读 `dev_metrics.accepted`；`/api/feedback` 生成的草案天然没有 `dev_metrics`。
- 结论：**不存在可不绕过闸门就把反馈草案变成 `can_promote=true` 的合法在线路径**。因此采用 r860 建议的第一种做法：UI 按后端真实 `can_promote` 渲染，显示闸门提示 + 撤回入口；不自动放宽、不伪造 `dev_metrics`。若将来该草案确实经离线开发集闸门写入 `accepted=true`（`status=promoted_pending_confirmation`），`can_promote` 会变 true，同一 UI 条件会重新渲染晋升按钮（有对照测试）。

### 2.3 修复

**服务端**（`app/server.py`）：

- `POST /api/feedback` 的成功分支与 `review_id` 幂等分支都追加：
  `"version_meta": _version_meta(draft_version, _current_version())`（`app/server.py:3431`、`:3500`）。
  其中含 `can_promote / can_withdraw / gate_accepted / status / withdrawn / origin / feedback_id / review_id` 等，GUI 以它为准，不自己猜闸门。

**前端**（`ui/index.html` `submitFeedback()`，`:3557-3593`）：

- `const fbMeta = data.version_meta || {}; const canPromote = fbMeta.can_promote === true; const canWithdraw = fbMeta.can_withdraw === true;`
- 仅 `canPromote` 为 true 时才输出 `#promoteInline`；否则**不渲染该按钮**，显示：
  > 该草案需先通过开发集统计闸门（accepted=true）才能晋升；当前仅可撤回/查看。
- `canWithdraw` 为 true 时同时渲染 `#withdrawInline`（「撤回草案」）；点击后走 §3 的 `withdrawDraft()`，成功后卡片操作区替换为「草案 vX 已撤回（确认人：…）；其纠错案例已同时撤回，当前策略不变。」

### 2.4 验证

- 浏览器实测（v0.14 反馈草案）：`#promoteInline` 存在性 = **false**；`#promoteGateHint` 文案与要求逐字一致；`#withdrawInline` = true；`/api/versions` 元数据 `can_promote=false, gate_accepted=null, can_withdraw=true`；整个流程 `POST /api/promote` 请求数 = **0**，HTTP≥400 = 0。
- 对照测试：`dev_metrics.accepted=true` 的草案 `can_promote=true`（`test_gate_accepted_draft_still_exposes_can_promote_true`）。
- 后端仍拒绝无闸门草案：`POST /api/promote` → 400「未通过开发集统计闸门（accepted≠true）」；`test_p1_feedback_draft_meta_blocks_promote_and_never_bypasses_gate` 断言。
- 幂等重放同样返回 `version_meta`，卡片刷新后不会重新冒出晋升按钮。

---

## 3. P2：`can_withdraw=true` 的草案在版本页无法撤回

### 3.1 根因与后端语义确认

- `renderVersions()` 只使用 `d.can_promote` / `d.can_rollback`，从未使用后端 `/api/versions` 已提供的 `can_withdraw`。
- 后端 `POST /api/rollback`（`app/server.py:3546`）对 `can_withdraw` 的反馈/复核自动草案（`origin ∈ review_auto_feedback_r841 / manual_feedback_r841`）走 `rollback_strategy → withdraw_feedback_draft`：草案 `change_log[-1].status=withdrawn`、关联纠错案例 `withdrawn=true`、写复核账本 `record_draft_withdrawal`（`app/server.py:3587-3589`）；**不修改** `configs/strategy_current.json` 与规则库；已撤回后再调幂等返回 200。无确认人（reviewer）→ 400。

### 3.2 修复（`ui/index.html`）

- `renderVersions()`（`:3615-3642`）：
  - `if (d.can_withdraw) actions.push('<button class="ghost" data-withdraw="vX">撤回草案</button>');` 并绑定 `withdrawDraft()`。
  - `can_promote=false` 且未撤回：继续显示 `不可晋升（未过闸门）`（状态可见）；`can_rollback` 仍只给真正历史生效版本。
  - 已撤回：不再显示「不可晋升」提示；`versionGateLabel()` 最前面加 `if (d.withdrawn || d.status === 'withdrawn') return '已撤回';`，徽标优先显示「已撤回」（撤回后的 rejected 草案不会被叫成「闸门拒绝」）。
- 新增 `async function withdrawDraft(version)`（`:3697-3713`）：
  - `prompt` 要求确认人（留空取消，不发请求）；`POST /api/rollback {version, reviewer}`；
  - 要求 `data.ok === true` 且 **`data.withdrawn === true`**（不是只看 200），再 `refreshVersions()`；成功 alert「已撤回草案 vX（确认人：…）；其纠错案例已同时撤回，当前策略不变。」，返回 `{ok, reviewer}` 供反馈卡更新；
  - 失败 alert 服务端错误，不改 DOM 状态。
- 反馈卡的 `#withdrawInline` 复用同一个 `withdrawDraft()`。

### 3.3 验证

- 浏览器实测：
  - 反馈卡点「撤回草案」→ prompt（r866-verify）→ alert 成功 → 卡片显示已撤回；`/api/versions` 中 v0.14 `status=withdrawn, withdrawn=true, can_withdraw=false, can_promote=false`；当前策略仍 `v0.9-rules-fast`，`strategy_current.json` / 规则库字节未变。
  - 再提交一次反馈生成 v0.15 → 打开「策略版本」：v0.14 行只有「已撤回」徽标、无按钮；v0.15 行显示「待人工验收 + 不可晋升（未过闸门）+ **撤回草案**」；点 v0.15 的撤回按钮 → prompt → alert → 行变「已撤回」，按钮消失。
  - 全程 2 次撤回均 `withdraw_evidence.ok=true`；`/api/versions` 最终 current 仍 `v0.9-rules-fast`。
- pytest：`test_p2_withdraw_via_rollback_cleans_draft_case_and_keeps_current`（无确认人 400 不撤回；有确认人 200 + withdrawn + 案例全 withdrawn + 配置/规则字节不变）、`test_p2_versions_page_renders_withdraw_button_from_can_withdraw`（静态接线，含 `withdrawDraft` 确实调用 `/api/rollback` 且检查 `data.withdrawn`）。

---

## 4. P3：报告下载文件名重复 sample_id

### 4.1 修复

前端 `ui/index.html`：

```js
function reportDownloadBaseName(sampleId, reportId) {
  const sid = String(sampleId || '').trim();
  const rid = String(reportId || '').trim();
  if (!rid) return sid || 'report';
  if (!sid || rid === sid || rid.endsWith('_' + sid) || rid.endsWith(sid)) return rid;
  return `${rid}_${sid}`;
}
```

- 三条路径统一用 `baseName`：服务端 Markdown blob（`a.download = `${baseName}_report.md``）、前端 fallback Markdown、JSON（`${baseName}_report.json`）。旧 `${reportId ? reportId + '_' : ''}${sampleId}_report` 拼接已全部移除。
- 兼容性：`report_id` 不含 `sample_id` 时仍拼 `${reportId}_${sampleId}`；无 `report_id` 时用 `sampleId`；两者皆空回退 `report`。
- 服务端一致化：`GET /api/report/<sample_id>?format=md` 的 `Content-Disposition` 也改用 `report_download_base_name(report_id, sample_id)`（`app/server.py:3736`、helper `:3797`），避免直接下载接口仍出现旧重复名。

### 4.2 验证

- 真实浏览器：temp 种子报告 `report_id = 20261221_130000_123456_synth_ppe_missing_01`（当前分析生成的形状；旧 live 报告无 `report_id` 字段），点「下载 Markdown 报告」「下载 JSON 结果」，CDP `Browser.downloadWillBegin` 实测落盘：
  - `20261221_130000_123456_synth_ppe_missing_01_report.md`（140 B，种子 md）
  - `20261221_130000_123456_synth_ppe_missing_01_report.json`（5070 B）
  - 均不含 `synth_ppe_missing_01_synth_ppe_missing_01`。
- JSON 证据中下载均为 `state=completed`。
- pytest：`test_p3_download_base_name_dedupes_sample_id` 用 Node 执行从 HTML 抽出的纯函数（8 组边界：含重复/不含/空值/相同）；`test_p3_download_uses_deduped_base_name_in_all_three_paths` 静态断言；`test_p3_server_attachment_name_also_dedupes_sample_id` 验证 `Content-Disposition` 新旧两种 report_id。

---

## 5. 回归测试

命令（PowerShell 下展开 `test_gui*.py`；等价于任务给定列表 + 新增 r866 + 相关 r841）：

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
$files = @(Get-ChildItem tests -Filter 'test_gui*.py' | % FullName) + @(
  'tests/test_server_api.py','tests/test_selfevo_api_r791.py','tests/test_gateway_wiring_r825.py',
  'tests/test_usermodel_flow_r839.py','tests/test_cleanroom_r864.py',
  'tests/test_reviewloop_fix_r841.py','tests/test_ui_click_fixes_r866.py')
.\.venv\Scripts\python.exe -m pytest -q @files
```

结果：**175 passed, 2 skipped in 23.00s**（输出留档 `reports/fusion/qa/ui_click_fixes_r866_pytest.txt`）。

- 2 skipped：`tests/test_server_api.py::test_report_frame_rejects_file_symlink_outside[media|correction]`（环境不能 `symlink_to`，既有环境跳过）。
- 首次改完后的基线（未加新测试前）同范围：139 passed, 2 skipped；未改任何旧断言。
- 新增 `tests/test_ui_click_fixes_r866.py`：8 passed。

---

## 6. 真实浏览器验证（Edge headless + CDP）

### 6.1 环境与隔离

- 隔离临时根：`D:\XHHinfo\tmp\r866_ui_click_fix\root`（`ui/src/app/configs/config/knowledge/rules/versions/memory/plugins` 副本；`.env` 与 `configs/llm_config.json` 的 key 置空 → **mock 模式，不调外部模型**；memory 为副本）。不读写真实项目数据。
- 服务：项目 `.venv\Scripts\python.exe src\main.py serve --port 8137`，仅 127.0.0.1；验证后已停止（端口已释放）。未碰 8000/8123。
- 浏览器：Edge `Edg/159.0.4402.55`，`--headless=new` + `--remote-debugging-port`（随机空闲端口），视口 1440×900。真实鼠标事件（`Input.dispatchMouseEvent`）点击按钮、真实键盘输入纠错说明；`Page.javascriptDialogOpening` 自动应答 prompt（填 `r866-verify`）与 alert（记录原文）。
- 种子：一条 `report_id` 含 `sample_id` 的 mock 报告（`20261221_130000_123456_synth_ppe_missing_01`）作为 `/api/latest`；当前策略 `v0.9-rules-fast`，初始 14 个版本（无 `can_withdraw` 草案）。

脚本：

- `reports/fusion/qa/ui_click_fixes_r866_build_temp.ps1`：重建隔离临时根（脚本只构建，不起服务，避免后台句柄挂起）。
- `reports/fusion/qa/ui_click_fixes_r866_seed_temp.py`：清 key + 写种子报告。
- `reports/fusion/qa/ui_click_fixes_r866_verify.mjs`：CDP 全流程；输出 `UI_CLICK_FIXES_r866.json` 与 5 张截图。
- 运行：先用 `.venv` Python 在临时根后台起 8137 服务，再 `node.exe reports\fusion\qa\ui_click_fixes_r866_verify.mjs`（本机 node 在 bundled 路径）。

### 6.2 流程与结果（脚本断言全部通过）

1. `/?latest=1` 自动恢复最近报告 → 点「纠错反馈」→ 填说明 → 点「提交纠错并生成策略草案」→ prompt 填 `r866-verify` → 生成 **v0.14**。
   - 卡片 DOM：`promoteInlineExists=false`；`gateHint="该草案需先通过开发集统计闸门（accepted=true）才能晋升；当前仅可撤回/查看。"`；`withdrawExists=true`（「撤回草案」）。
   - `/api/versions`：v0.14 `origin=manual_feedback_r841, status=pending_human_confirmation, gate_accepted=null, can_promote=false, can_withdraw=true`；current 不变。
   - 全程 `POST /api/promote` 请求数 **0**。
2. 点卡片「撤回草案」→ prompt → alert「已撤回草案 v0.14（确认人：r866-verify）；其纠错案例已同时撤回，当前策略不变。」→ 卡片显示「草案 v0.14 已撤回…」。v0.14 meta `withdrawn=true, can_withdraw=false`；current 仍 `v0.9-rules-fast`。
3. 再提交一次反馈 → **v0.15** → 打开「策略版本」：
   - v0.14 行：「已撤回」徽标、无按钮；
   - v0.15 行：「待人工验收」+「不可晋升（未过闸门）」+「撤回草案」按钮；
   - 点 v0.15 的「撤回草案」→ prompt → alert → v0.15 变「已撤回」、按钮消失；`/api/versions` 两者均 `status=withdrawn, can_withdraw=false, can_promote=false`；current 仍 `v0.9-rules-fast`。
4. 点「分析报告」→ 点「下载 Markdown 报告」「下载 JSON 结果」→ CDP 捕获下载建议名并落盘（见 §4.2），两者均 completed 且非空。

汇总（`reports/fusion/qa/UI_CLICK_FIXES_r866.json`）：

| 指标 | 值 |
| --- | --- |
| HTTP ≥400 | **0** |
| console.error / JS exception | **0 / 0** |
| 弹窗（自动应答并记录） | 6 = prompt×4（反馈复核人×2、撤回确认人×2）+ alert×2（两次撤回成功） |
| `POST /api/promote` | **0** |
| 截图 | 5 张 |
| 最终 current / 残留 `[data-withdraw]` | `v0.9-rules-fast` / 0 个 |

> 说明：种子报告是 mock 历史报告 + 当前形状的 report_id；md 原文件为种子最小内容（140 B）。P3 验证目标是**文件名**，不是报告内容。

### 6.3 截图（`reports/fusion/qa/ui_click_fixes_r866_shots/`）

- `01_feedback_card_no_promote_hint_withdraw.png`：反馈卡 v0.14 — 无晋升按钮，显示闸门提示 + 「撤回草案」。
- `02_feedback_card_after_withdraw.png`：卡片撤回成功后的「已撤回」说明。
- `03_versions_page_withdraw_button_for_v2.png`：版本页 — v0.14「已撤回」；v0.15「待人工验收 / 不可晋升（未过闸门）/ 撤回草案」。
- `04_versions_page_after_v2_withdrawn.png`：v0.14、v0.15 均为「已撤回」、无按钮。
- `05_report_downloads_after.png`：下载后的报告页。

---

## 7. 边界 / 未做

- 未重跑 r860 的 96 KB 全按钮审计脚本（范围外）；本轮只针对 P1/P2/P3 做定向真实浏览器回归，其它按钮接线未改（r860 原结论其余项通过）。
- 未实现「在 GUI 里对反馈草案跑开发集闸门」的新功能：当前 server 没有该能力，离线闸门需 `data/` 开发集 + `scripts/run_experiment.py`；本轮按任务要求做 UI 真实呈现 + 撤回，不绕过闸门。
- 未验证 `can_withdraw` 的「复核自动草案（review_auto_feedback_r841）」在本页的实例（临时根里没有这种历史草案）；它和手动草案共用同一 `can_withdraw` 字段与 `withdrawDraft()` 路径，后端撤回语义已有 `test_reviewloop_fix_r841.py::test_g3_api_rollback_withdraws_feedback_draft_instead_of_400` 覆盖。
- 工作树在接手时已含大量他人未提交改动（r864 等）；本轮未 commit、未回滚任何既有改动。

### 复现要点

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
powershell -NoProfile -ExecutionPolicy Bypass -File reports\fusion\qa\ui_click_fixes_r866_build_temp.ps1
# 在一个后台作业里（workdir=临时根）：
#   & 'D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe' 'src\main.py' serve --port 8137
& 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe' reports\fusion\qa\ui_click_fixes_r866_verify.mjs
```

期望末行 JSON：`ok=true, v1=v0.14, v2=v0.15, dialogs=6, httpErrors=0, consoleErrors=0, exceptions=0, screenshots=5`。
