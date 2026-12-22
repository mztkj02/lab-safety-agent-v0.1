# R17 闭环复核 · R16 四条修复结算（2026-12-22 晚）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`
- `git log --oneline -3`：`063c25f r16 full pytest: 4397 passed / 2 skipped` / `5af4bab r16 fixes: …` / `e374de9 r15 full pytest + retrospective R12-R15 rows`
- `git diff 5af4bab..HEAD --stat -- src/model_benchmark_r878.py scripts/model_benchmark_r878.py ui/index.html` 为空 → 三处生产代码就是 `5af4bab` 的 R16 修复；已读 `git show 5af4bab` 这三个文件的 diff。
- 只读：**未改 src/app/ui/tests**，未跑 pytest（全量由 lead 跑，见 `063c25f`）；只新增本报告。探针在 `%TEMP%\r16closure_probe`，UI 探针用临时项目副本 `%TEMP%\r11gui\proj`（`ui/index.html` 已拷为 HEAD，hash `4CEAE740…B44B`，与仓库一致）＋ repo 的 app/src 起 8857 服务，fake total-only 端点 8861。

## 结论

| 条目 | 闭合 | 依据 |
|---|---|---|
| R16-01 | **真** | 真实 CLI 子进程（无价、deepseek、pilot、total-only）现在校准为 `$0.4 – $1.6（约 $1.0）`；`--max-cost-usd 0.5` 拒跑（结果停在 pilot 1 张，修前跑满 2 张）；`_load_cost_tracker()` 两条 import 路都实测可用 |
| R16-02 | **真** | 原 `retentionStatusRace` 与 reverse 两探针重跑：迟到 status 不再改 `prefRetentionAuto`；保存关→旧 true 迟到→仍 false，后续保存服务端仍 false |
| R16-03 | **部分（原 doubleSave 原例已修，残余 1 条：R17-01）** | doubleSave 两次保存叠发不再假警告（`afterBoth` 显示「已保存，下一轮生效」）；但 R16 报告正文点名的 `loadPreferences()` 在保存期间被调用的路径，仍会打同一假警告（save 与 reset 两路均复现） |
| R16-04 | **部分（原 deepseek 单边原例已修，边界 1 条：R17-02）** | deepseek 只给 `--price-out 2.0` → `$0.4–$4.0`，只给 `--price-in 2.0` → `$1.6–$4.0`，与台账另一侧组合正确；但**无台账价的自定义模型**只给一边价时仍静默忽略该价（照旧打印「未知单价 → 只报 token」） |

**新发现：0 个新条目**（不另立新编号）。**未闭合残余 2 条，均属原条同处未覆盖路径**：R17-01（P3，R16-03 同处）、R17-02（P3，R16-04 同处）。因此 R16-01 / R16-02 完全闭合；R16-03 / R16-04 不能算完全闭合。

---

## 一、R16-01 · 真

**改动**：`scripts/model_benchmark_r878.py:36-37` 把 `ROOT/src` 插进 `sys.path`；`src/model_benchmark_r878.py:1138-1148` 新增 `_load_cost_tracker()`（先 `import cost_tracker_r885`，失败再 `from src import cost_tracker_r885`，都失败返回 None），`:577`、`:1154` 两处改用它。

**重跑（真实 CLI，deepseek、`--n 2 --pilot --yes`、fake total-only usage=1,000,000/次）**：

```text
token 合计  : ≈2,000,000 – 2,000,000（其中 total-only 2,000,000；prompt/completion 拆分未知）
预计费用    : $0.4 – $1.6（约 $1.0）  [in $0.2/Mtok, out $0.8/Mtok；另含 total-only 2000000 token（拆分未知，按 in/out 单价区间计）]
```

（`r17_cli_noprice.txt`；修前 `cli_deepseek_noprice.txt` 为 `$0.00072 – $0.00108`）**R16-01 原例消失**。

**护栏**：同上再加 `--max-cost-usd 0.5` → 输出 `✗ pilot 校准后的预估 $1.0 超过 --max-cost-usd $0.5，不跑全量。`，`结果：… | 1 张`（只跑了 pilot；修前是 2 张跑满，`cli_deepseek_noprice_maxcost_y.txt`）→ 取消；

**import 回退直测**（`python -`，sys.path 只有 scripts/ROOT）：

```text
A: fallback module= src.cost_tracker_r885 bounds= (0.2, 0.8)
B: top-level module= cost_tracker_r885 bounds= (0.2, 0.8)
C: unknown model bounds= None
```

**直接回归面**：`src/model_benchmark_r878.py` 只 import 标准库（无 `src` 顶层同名模块被新路径遮蔽的调用点；`src` 顶层仅 `models` 与根目录目录重名，CLI 未 import）；两种 import 得到的 bounds 一致。未见回归。

## 二、R16-02 · 真

**改动**：`ui/index.html:6632` 在 `loadRetentionStatus()` 发请求时记 `const pseq = prefsLoadSeq`，`:6636` 改为 `if (!state.prefsDirty && pseq === prefsLoadSeq)` 才写 `prefRetentionAuto.checked`；`savePreferences`/`resetPreferences` 开头 `++prefsLoadSeq`。

**重跑 `cdp_prefs_r16.mjs` 的 `retentionStatusRace`**（关→开，旧 status 响应延迟 1800ms）→ `r17_prefs_out.txt`：

```text
rightAfterSave    {"dirty":false,"retentionAuto":true,"prefRetention":true,"msgText":"已保存，下一轮生效"}  server true
afterStaleResponse {"dirty":false,"retentionAuto":true,"prefRetention":true,"msgText":"已保存，下一轮生效"}  server true
```

（修前 `afterStaleResponse.retentionAuto=false`。）**重跑 `cdp_retention_reverse.mjs`**（开→关，旧 true 迟到）→ `r17_retention_reverse_out.txt`：

```text
afterSave       {"dirty":false,"editSeq":1,"retentionAuto":false,"prefRetention":false}  serverAfterSave false
afterStale      {"dirty":false,"editSeq":1,"retentionAuto":false,"prefRetention":false}  serverAfterStale false
afterLaterSave  {"dirty":false,"editSeq":1,"retentionAuto":false,"prefRetention":false}  serverAfterLaterSave false
```

（修前 afterStale 变回 true，afterLaterSave 把 server 写回 true。）**两路都闭合**。

**直接回归**：重跑 R14-CORE-01 `cdp_save_race.mjs` → `r17_save_race_out.txt`：`afterEditDuringSave {"debounce":"7","dirty":true,"savePending":true}`、`afterSaveResponse {"debounce":"7","dirty":true,"pref":2}`、`serverAfter 2` → 保存期间的新编辑仍不被迟到响应覆盖。`r17_prefs_out.txt` 的 `populationRebind`（保存→编辑→保存→编辑→重置→编辑→保存）仍为 dirty 清零＋服务端值一致；所有 CDP 探针 `errors: []`。

## 三、R16-03 · 部分：doubleSave 原例已修，loadPreferences 路径仍误报（R17-01）

**原例重跑**（`cdp_prefs_r16.mjs` 的 `doubleSave`，两个 save 叠发、先发的响应延迟 1500ms）→ `r17_prefs_out.txt`：

```text
afterBoth {"debounce":"8","dirty":false,"editSeq":5,"pref":8,"msgText":"已保存，下一轮生效"}
serverAfterBoth 8
```

修前 `afterBoth.msgText` 是「已保存；保存期间你又有新的修改，尚未保存，请再点一次「保存偏好」。」→ **原 doubleSave 已闭合**。

### 残余 R17-01（P3，属 R16-03 同处）· 保存/重置在途时点「偏好设置」tab，仍打「又有新的修改」假警告

**路径**：`savePreferences()` 开头 `const seq = ++prefsLoadSeq`（`ui/index.html:5512`）；保存期间若 `state.prefsDirty === false`（例如上一次已保存成功后再点一次「保存偏好」──按钮没有按 dirty 禁用，`:6569` 无条件绑定），用户再点「偏好设置」tab → `:3472` 调 `loadPreferences()` → 顶部 `if (state.prefsDirty) return` 不拦（dirty=false）→ `:5463` `++prefsLoadSeq`；保存响应回来后 `seq === prefsLoadSeq` 不成立，走 `:5521` 的 `else if (saveSeq === prefsSaveSeq)`（保存仍是最新一次 save）→ 写假警告。**根因是警告条件用了「是否最新 saveSeq」而不是「是否有新编辑（`prefsEditSeq !== editAtSave`）」**。`resetPreferences()` 的 `:5544` 同构。

**复现**（新探针 `cdp_r17_loadprefs_during_save.mjs` → `r17_loadprefs_during_save_out.txt`）：dirty=false 时调 `savePreferences()`；100ms 后点 `tab-settings`（触发 `loadPreferences`）；POST 响应先被强制延迟 1500ms：

```text
s1_before    {"debounce":"2","dirty":false,"editSeq":0,"loadSeq":2,"saveSeq":0,"pref":2,"msgText":""}
s1_during    {"debounce":"2","dirty":false,"editSeq":0,"loadSeq":4,"saveSeq":1,"pref":2,"msgText":"保存中…"}
s1_afterBoth {"debounce":"2","dirty":false,"editSeq":0,"loadSeq":4,"saveSeq":1,"pref":2,
              "msgText":"已保存；保存期间你又有新的修改，尚未保存，请再点一次「保存偏好」。"}
s1_server 2
```

`editSeq` 始终 0（没有新编辑）、`dirty=false`、服务端已写 2，却出现「尚未保存」警告。

**对照**（同探针 s2）：先真的编辑（editSeq=1、dirty=true）再保存并点 tab → `loadPreferences` 被 dirty 挡住，`s2_after.msgText="已保存，下一轮生效"`，正常。即残余只在 **保存开始时 dirty=false** 时出现（比 R16-03 原例的窗口窄，但仍是同一处逻辑漏网）。

**reset 同路**（新探针 `cdp_r17_reset_during_load.mjs` → `r17_reset_during_load_out.txt`，初始 debounce=6、dirty=false，延迟 `/api/preferences/reset` 响应，期间点 tab）：

```text
during {"debounce":"2","dirty":false,"editSeq":0,"loadSeq":4,"saveSeq":1,"pref":2,"msgText":""}
after  {"debounce":"2","dirty":false,"editSeq":0,"loadSeq":4,"saveSeq":1,"pref":2,
        "msgText":"已恢复默认；恢复期间你又有新的修改，尚未保存。"}
server 2
```

**建议修法**（不改生产代码）：把两处 `else if (saveSeq === prefsSaveSeq)` 的条件改成「真的发生了新编辑」`else if (prefsEditSeq !== editAtSave)`（或仅在 editSeq 变了时才提示）；`loadPreferences()` 对 `prefsLoadSeq` 的递增不应被当成新编辑。修后应重跑本探针的 s1/s2 与 reset 探针。

## 四、R16-04 · 部分：deepseek 单边价已修，无台账价模型单边价仍静默忽略（R17-02）

**改动**：`scripts/model_benchmark_r878.py:187-192`：给任一边价时用 `_total_only_price_bounds(total_only_tokens, model_name)` 取台账 `(in,out)`，缺的一边用它补。

**重跑（真实 CLI、deepseek、total-only 2,000,000）**：

| 参数 | 校准后全量预估 |
|---|---|
| 无价 | `$0.4 – $1.6（约 $1.0） [in $0.2/Mtok, out $0.8/Mtok…]`（R16-01） |
| 仅 `--price-out 2.0` | `$0.4 – $4.0（约 $2.2） [in $0.2/Mtok, out $2.0/Mtok…]` |
| 仅 `--price-in 2.0` | `$1.6 – $4.0（约 $2.8） [in $2.0/Mtok, out $0.8/Mtok…]` |
| `--price-in 0.2 --price-out 0.8` | `$0.4 – $1.6（约 $1.0）` |

分别见 `r17_cli_only_out.txt`、`r17_cli_only_in.txt`、`r17_cli_both.txt`（修前单边为 `$0.4–$1.6` 的台账双侧）→ **R16-04 原例已修**。另外 `my-custom/model-x` 同时给两边仍 `$0.4–$1.6`（`r17_cli_unknown_both.txt`），原 R15-04 双侧价未回归。

### 残余 R17-02（P3，属 R16-04 未覆盖边界）· 无台账价模型（自定义模型）只给一边价仍被静默忽略

```text
python scripts/model_benchmark_r878.py --model my-custom/model-x \
  --base-url http://127.0.0.1:8861/v1 --n 2 --pilot --yes --price-out 2.0
```

校准后仍为（`r17_cli_unknown_only_out.txt`）：

```text
token 合计  : ≈2,000,000 – 2,000,000（其中 total-only 2,000,000；prompt/completion 拆分未知）
预计费用    : 未知单价 → 只报 token；价格表里没有这个模型 → 请用 --price-in/--price-out（USD/百万 token）自填，或只看 token
```

代码上：`_total_only_price_bounds` 对无台账模型返回 None → `_pin` 或 `_pout` 仍为 None → `if _pin is not None and _pout is not None` 为假 → `:193 return pre_est`，没有任何警告。这正是 R16-04 文字里的「只给一边时仍静默忽略该价」的同一表现，只是模型没有台账价可补；R16 报告的修法建议里「只剩一边时显式警告/拒绝，不要静默 return pre_est」没有做到。**不是 5af4bab 新引入的回归，是同一处未覆盖边界**。

## 五、回归面清单（只查这 4 处改动直接相关）

- R14-CORE-01（保存期间新编辑不丢）：重跑 `cdp_save_race.mjs` → 仍 `dirty:true, pref:2, server 2`（`r17_save_race_out.txt`）。
- R15-01（dirty 正常清零/再编辑）：`cdp_prefs_r16.mjs` 的 `populationRebind` 重跑仍通过（`r17_prefs_out.txt`）；`r892Save` 叠发原例已通过（见 R16-03 节）。
- R15-04（双侧价）：deepseek 与 unknown model 双侧都仍正确（上表与 `r17_cli_unknown_both.txt`）。
- R16-02 守卫未破坏正常回填：`r17_prefs_out.txt` 的 `populationRebind` 初值/重置/保存后 checkbox 与服务端一致；所有 CDP 探针 `errors: []`。
- 未跑全量 pytest（按要求）；未扫其它领域。

## 六、探针与输出（均在 `%TEMP%\r16closure_probe\`，未入库）

| 文件 | 用途 / 关键结论 |
|---|---|
| `cdp_prefs_r16.mjs` → `r17_prefs_out.txt` | 重跑 R16 原 UI 探针：populationRebind 仍好；doubleSave 通过；retentionStatusRace 通过 |
| `cdp_retention_reverse.mjs` → `r17_retention_reverse_out.txt` | R16-02 反向：afterStale 仍 false，后一次保存 server 仍 false |
| `cdp_save_race.mjs` → `r17_save_race_out.txt` | R14-CORE-01 在途编辑保护仍成立 |
| `r17_cli_noprice.txt` | 真实 CLI 无价 deepseek：0.4–1.6（R16-01 原例已修） |
| `r17_cli_maxcost.txt` | 同上 `--max-cost-usd 0.5`：校准后 $1.0 超限拒跑，停在 pilot 1 张 |
| `r17_cli_only_out.txt` / `r17_cli_only_in.txt` / `r17_cli_both.txt` | R16-04：deepseek 单边 out=2.0→0.4–4.0；in=2.0→1.6–4.0；双侧 0.4–1.6 |
| `r17_cli_unknown_only_out.txt` | R17-02：`my-custom/model-x` 仅 `--price-out 2.0` → 仍打印「未知单价 → 只报 token」 |
| `r17_cli_unknown_both.txt` | 回归：未知模型双侧 0.2/0.8 → 0.4–1.6 |
| `cdp_r17_loadprefs_during_save.mjs` → `r17_loadprefs_during_save_out.txt` | **新探针**：dirty=false 保存中切 settings tab → `editSeq` 不变仍出现「又有新的修改，尚未保存」假警告；dirty=true 对照正常 |
| `cdp_r17_reset_during_load.mjs` → `r17_reset_during_load_out.txt` | **新探针**：reset 在途切 tab 同样假警告「已恢复默认；恢复期间你又有新的修改，尚未保存。」 |

临时服务（8857 测试服务 + 8861 fake total-only 端点）跑完已停；仓库只新增本报告。
