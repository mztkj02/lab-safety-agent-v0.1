# EA-03 回滚 GUI 断链修复报告 · r855（2026-12-21 11:55）

> 范围：本文件由 fix-ea03-r855 写。EA-03（`/api/versions` 丢失带后缀的生产基线）由本轮修复；
> EA-04（当前版回滚文案）由 gui-controls-r855 在 `app/server.py` / `ui/index.html` 落地后，
> 本轮把它在 r831 的 strict xfail 也转成了实际断言。**本轮未改 `app/server.py`、`ui/index.html`。**
> 未 commit；未请求活服务；所有 promote/rollback 均发生在 `tempfile.TemporaryDirectory()` 临时副本。

## 0. 结论

1. **EA-03 已修复**：`src/self_evolution.py` 的 `VERSION_RE` 现在接受带后缀版本号，
   `list_versions()` 会保留 `v0.9-rules-fast` 并给出确定排序。
2. 复现路径（临时副本）：promote v0.8 后 `/api/versions` 仍列 **14** 个版本（之前 14→13），
   `v0.9-rules-fast` 的 `exists=true, current=false, can_rollback=true`；
   POST `/api/rollback` 到列表里的基线返回 **200**，current 回到 `v0.9-rules-fast`，规则库等于
   `rules_v0.9-rules-fast.json` 快照。
3. **EA-03 不需要改 `app/server.py`**：`/api/versions` 直接消费 `list_versions(project_root)`；
   `/api/rollback` 的版本号校验（现 `server.py:3347`）与 `can_rollback` 的基线特例
   （现 `server.py:3495`）本来就接受带后缀基线。EA-03 验证时（11:28–11:31）`server.py`/`ui/index.html`
   仍是 r852 记录的版本、未变；11:41 之后二者的新 hash 来自 gui-controls-r855 的 EA-04/其他改动。
4. **EA-04 已由 gui-controls-r855 修复并复核**：当前版 `POST /api/rollback` 现返回 400
   “`v0.9-rules-fast 已是当前生效版本，无需回滚。`”（`server.py:3355-3362`），
   不再误报“未生效草案/未过闸门/被拒版本”。r831 对应 strict xfail 已删除并补实际断言。
5. 测试（EA-03 + EA-04 都转 pass 后）：`test_evidence_gap_r831.py` **17 passed**；
   `test_evidence_gap_r852.py` **3 passed, 3 xfailed**；四个指定文件合计 **35 passed, 3 xfailed**；
   加跑相关 8 文件 **80 passed, 3 xfailed**；再跑 server/GUI/evolution 8 文件
   **115 passed, 2 skipped**。剩余 xfail 只有 r852 的 EA-05/06/07。

## 1. 根因（与 r831 审计一致）

- `src/self_evolution.py` 旧正则 `^strategy_v(\d+)\.(\d+)\.json$` 不匹配
  `strategy_v0.9-rules-fast.json`。
- `list_versions()` 只从匹配文件名收集版本；当前版本因 `strategy_current.json` 被额外加入，
  所以 promote 前 `v0.9-rules-fast` 在列表里是“碰巧”。promote v0.8 后 current 变成 v0.8，
  基线既不被正则匹配、也不再是 current → 列表 14→13。
- `/api/versions` 用 `list_versions()` 生成 `versions` 和 `details`；UI（`ui/index.html:3562-3571`）
  按 `state.versions` 逐项渲染，只有 `d.can_rollback` 为真才出“回滚到此版本”按钮。
  因此列表缺项 = GUI 无卡可回，尽管直接 POST `/api/rollback` 仍可用。
- 另一个小隐患：`_version_key()` 对 `v0.9` 与 `v0.9-rules-fast` 返回同一个 `(0, 9)`，
  而输入来自 `set`，同 key 的相对顺序受哈希随机化影响，不稳定。

## 2. 改动

### `src/self_evolution.py`（本轮唯一源码改动）

| 位置 | 改动 |
|---|---|
| L24-27 | `VERSION_RE = re.compile(r"^strategy_v(\d+)\.(\d+)(-[A-Za-z0-9._-]+)?\.json$")`；后缀字符集与 `/api/rollback` 校验一致 |
| L620-636 | `list_versions()` 拼回后缀：`f"v{m.group(1)}.{m.group(2)}{m.group(3) or ''}"`；排序改为 `key=lambda v: (_version_key(v), v)`，同号时 `v0.9` 排在 `v0.9-rules-fast` 前（确定性） |

未改 `_version_key()` 的 `(major, minor)` 返回形状，`next_version()` 未受影响；
`next_version` 仍按 `existing[-1]` 的 `(major, minor)` 加 1（例如基线是最高版时仍得 `v0.10`）。
`can_rollback` / `can_promote` 规则没有改动。

### `reports/fusion/resident_optimizer/evidence_audit/test_evidence_gap_r831.py`

- `test_versions_api_keeps_declared_baseline_rollback_target_after_promote`（EA-03）：
  **删除 strict xfail 装饰器**，改为实际断言：
  - promote 前 `current=v0.9-rules-fast`、14 版本 14 details；
  - promote v0.8 后 current=v0.8、仍 14 版本，版本集合与 promote 前相同；
  - `v0.9` 排在 `v0.9-rules-fast` 之前；
  - 基线 `exists=true, current=false, can_rollback=true`；v0.8 `current=true, can_rollback=false`；
  - 用列表中这个基线 POST `/api/rollback` 得 200，current 回到基线，列表仍 14，真实保护文件 hash 前后一致。
- `test_r799_low_item_2_current_version_rollback_wording`（EA-04）：
  **删除 strict xfail 装饰器**，改为实际断言：
  - 400 且 `ok=false, current=true`；
  - 错误同时含“已是当前”与“无需回滚”，且不含“未生效草案”“未过闸门”；
  - 被拒不改变 current / `strategy_current.json` / `lab_safety_rules.json`；真实保护文件 hash 前后一致。
- 文件头 docstring 加了 r855 说明。
- 注：这两个测试文件实际位于 `reports/fusion/resident_optimizer/evidence_audit/`，
  `tests/` 下没有同名文件；未新建副本。

### 新增探针/原始值

- `ea03_probe_r855.py`：在临时副本上跑 GET→promote→GET→rollback→GET，打印 JSON；可重跑。
- `ea03_probe_r855.json`：本次原始输出（见 §3）。

## 3. 实测证据（`ea03_probe_r855.json` / 临时副本，EA-03 修复后）

| 时点 | current | 版本数 | v0.9-rules-fast 状态 |
|---|---|---|---|
| promote 前 | `v0.9-rules-fast` | 14 | `exists=true, current=true, can_rollback=false, gate_accepted=null, status=active` |
| POST promote v0.8 → 200 后 | `v0.8` | **14**（修前为 13） | `exists=true, current=false, can_rollback=true, gate_accepted=null, status=active` |
| POST rollback 到列表中的基线 → **200** 后 | `v0.9-rules-fast` | 14 | 规则库 `== rules_v0.9-rules-fast.json` 快照（`rules_restored_equal_snapshot=true`） |

版本顺序（promote 后）：`v0.1, v0.2, v0.3, v0.4, v0.5, v0.6, v0.7, v0.8, v0.9, v0.9-rules-fast, v0.10, v0.11, v0.12, v0.13`。

源文件 sha256：`src/self_evolution.py` 修前（r852 记录）
`454edc45dfc7ac24209c2c4226e1717989622a2bad592b1c8bd677263154ddae`
→ 修后 `6abc4b53e7a6a3e505848423e103a0bda1e2455bb5cf49572b4a0b8971fe0dfb`。
EA-04 落地后（11:46 记录）：`app/server.py` `23ee23d81d7875dd71201c858d3ee1d17cf97a8b03a3051618915bc8107cdc3b`、
`ui/index.html` `b27461b1742de1e02e7ef33c0e5379e55da76989a638905e73e58b8a9d6349b0`
（这两项是 gui-controls-r855 的改动，不是本修复改的）。

## 4. 测试结果（`.venv\Scripts\python.exe -m pytest -q`，EA-04 落盘后及 11:54 冻结后两轮）

| 文件 | 结果 |
|---|---|
| `reports/.../evidence_audit/test_evidence_gap_r831.py` | **17 passed**（EA-03、EA-04 均为普通断言） |
| `reports/.../evidence_audit/test_evidence_gap_r852.py` | **3 passed, 3 xfailed**（xfailed=EA-05/06/07） |
| `tests/test_selfevo_api_r791.py` | **3 passed** |
| `tests/test_reviewloop_fix_r841.py` | **12 passed** |
| 上述 4 文件合计（冻结后 11:54 复跑） | **35 passed, 3 xfailed**（2.14s；冻结前 11:45 一轮 5.41s 同结果） |
| 上 4 文件 + `test_safety_agent.py` + `test_evolution_gate.py` + `test_evolution_miss.py` + `test_evolution_round2.py` | **80 passed, 3 xfailed**（5.94s） |
| `test_server_api.py` + `test_gui*.py`(6 个) + `test_iter_forecast_evolution.py` | **115 passed, 2 skipped**（15.88s，仅 3 条既存 `np.trapz` DeprecationWarning） |

关键变化：r831 由 `15 passed, 2 xfailed`（r852 时）→ `16 passed, 1 xfailed`（EA-03 修复后）
→ **17 passed**（EA-04 落盘后）；r852 仍 `3 passed, 3 xfailed`。

## 5. 未做 / 边界

- **EA-04 的 UI 徽标/布局与真浏览器走查**由 gui-controls-r855 负责；他们在 11:54 左右确认
  `server.py`/`ui/index.html` 已冻结（sha256 与 §3 一致：`23ee23d8…cdc3b` / `b27461b1…349b0`），
  并独立复跑 r831 = 17 passed。本轮只改测试标记与断言，不碰 `app/server.py`、`ui/index.html`。
- **EA-03 未做真浏览器点击**：做了 Flask `test_client` + 对 `ui/index.html:3562-3571` 取数逻辑的静态核对；
  列表恢复后 UI 会生成基线卡片并因 `can_rollback=true` 显示回滚按钮。
- EA-05/06/07（r852：双链截尾、伪造 audit 豁免、rollback 非原子）不在本轮范围，仍 strict xfail。
- 所有 API 操作都在一次性临时副本；真实 `configs/strategy_current.json`、`versions/**`、`rules/**`
  未被本轮测试修改。工作区另有并行车道的未提交/未跟踪文件（如 `configs/fusion_sources.json`），不属于本报告。
- 未 commit。

## 6. 产物

- 修改：`src/self_evolution.py`、`reports/fusion/resident_optimizer/evidence_audit/test_evidence_gap_r831.py`
- 新增：`reports/fusion/resident_optimizer/evidence_audit/ea03_probe_r855.py`、`ea03_probe_r855.json`、本报告
