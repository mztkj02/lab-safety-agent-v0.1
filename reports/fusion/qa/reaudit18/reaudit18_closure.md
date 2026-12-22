# R18 闭环复核 · R17 两条残余修复（只读）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`
- 验证时 HEAD：`9429772 retrospective: GUI human E2E section + 20:43 token snapshot (19,151,005,158; 992 sessions, 980 subagents)`。写报告时 HEAD 已为 `11b2185 retrospective: final 20:57 token snapshot…`；`git diff 9429772..11b2185 --name-only` 只有两份 retrospective 报告，`ui/index.html` 与 `scripts/model_benchmark_r878.py` 未变（sha256 仍为 `0F6FDEDE…8A195` / `E3F59D21…7AFE0`）。
- 修复 commit：`bd23204 r17 residual fixes: prefs save warning uses edit-epoch only (no false warn on loadPreferences), single-sided CLI price for unknown-price model warns + assumes symmetric`（diff 只动 `ui/index.html` 4 行、`scripts/model_benchmark_r878.py` 7 行、加 reaudit17 报告）。
- 只读：**未改 src/app/ui/tests，未跑全量 pytest**，未扫新领域；只新增本报告。探针输出在 `%TEMP%\r18closure_probe\`；探针脚本复用 `%TEMP%\r16closure_probe\`（新增 1 个 O-1 回归探针）。
- UI 探针环境：临时项目 `%TEMP%\r11gui\proj` 的 `ui/index.html` 已同步为 HEAD（sha256 `0F6FDEDE54F4B5F2DC6A4D720066E9A99C0762F048E341F7EA73625F2008A195`，git blob `cbd712f40d5e498ff424002aea4df7a7add34ec3`），repo 的 app/src + `run_server.py` 起 8857 测试服务；fake total-only 端点 8861。CLI 均真实子进程（`PYTHONUTF8=1`、`SAFETY_LLM_API_KEY` 为 dummy，端点 8861）。

## 结论

| 条目 | 闭合 | 依据 |
|---|---|---|
| R17-01 | **原例闭合：真**（修复本身另引入 1 条直接回归观察 O-1，见第四节） | dirty=false 的在途 save 期间点 settings tab（loadPreferences）→ 修后 `s1_afterBoth.msgText="已保存，下一轮生效"`、`editSeq=0`、server=2；reset 同路 → `"已恢复默认"`、server=2；原假警告均消失 |
| R17-02 | **真** | 无台账价 `my-custom/model-x` 只给 `--price-out 2.0` 或只给 `--price-in 2.0` → 校准后 `$4.0 – $4.0  [in $2.0/Mtok, out $2.0/Mtok]` 且 stderr 各出对应「另一边暂按同价估算」警告；双侧价/无价/maxcost 未回归 |
| 新领域新发现 | **0** | 按要求未扫新领域 |

**新发现计数：新编号条目 0。另有 1 条 R17-01 修复引入的直接回归观察 O-1（P3，HEAD 可复现、bd23204^ 不复现，建议 lead 裁定是否立条）。** 原 R17-01 的「假警告」症状确实消失；但成功分支去掉 `seq === prefsLoadSeq` 后，也不再挡住更早的 save/reset 迟到响应，界面会被旧响应回填，和服务端不一致。详见第四节。

---

## 一、R17-01 原例复验（save / reset 在途 + loadPreferences）

修复后代码（`ui/index.html`）：

- `:5518` `if (prefsEditSeq === editAtSave) {  // R17-01：只看「保存后有没有新编辑」；loadPreferences 不要让假警告`
- `:5541` `if (prefsEditSeq === editAtSave) {  // R17-01`
- 两处 `seq = ++prefsLoadSeq` 仍在（`:5512`/`:5535`），只是成功条件不再读 `seq`。

**重跑 `cdp_r17_loadprefs_during_save.mjs` → `r18_loadprefs_during_save.txt`**（dirty=false 时 savePreferences；100ms 后点 settings tab 触发 loadPreferences；POST 响应延迟 1500ms）：

```text
s1_before    {"debounce":"2","dirty":false,"editSeq":0,"loadSeq":2,"saveSeq":0,"pref":2,"msgText":""}
s1_during    {"debounce":"2","dirty":false,"editSeq":0,"loadSeq":4,"saveSeq":1,"pref":2,"msgText":"保存中…"}
s1_afterBoth {"debounce":"2","dirty":false,"editSeq":0,"loadSeq":4,"saveSeq":1,"pref":2,"msgText":"已保存，下一轮生效"}
s1_server 2
```

（R17 对照：`s1_afterBoth.msgText` 原为「已保存；保存期间你又有新的修改，尚未保存，请再点一次「保存偏好」。」）→ **假警告消失**。
同探针 s2（真的编辑后保存 + 点 tab）：`s2_after {"debounce":"3","dirty":false,"editSeq":1,"pref":3,"msgText":"已保存，下一轮生效"}`，`s2_server=3` → dirty=true 正常对照不受影响。

**重跑 `cdp_r17_reset_during_load.mjs` → `r18_reset_during_load.txt`**（dirty=false 时 reset，响应延迟 1500ms，期间点 tab）：

```text
during {"debounce":"2","dirty":false,"editSeq":0,"loadSeq":4,"saveSeq":1,"pref":2,"msgText":""}
after  {"debounce":"2","dirty":false,"editSeq":0,"loadSeq":4,"saveSeq":1,"pref":2,"msgText":"已恢复默认"}
server 2
```

（R17 对照：原为「已恢复默认；恢复期间你又有新的修改，尚未保存。」）→ **reset 路也闭合**。所有 CDP 探针 `errors: []`。

## 二、R17-01 相关直接回归（UI）

重跑 `%TEMP%\r16closure_probe\` 原有探针（HEAD ui），输出 `r18_*.txt`：

| 探针 | 结果 |
|---|---|
| `cdp_normal_save.mjs` | 编辑 2→3 → save：`dirty=false,pref=3,msg="已保存，下一轮生效"`，`serverAfterSave=3`；再点保存仍成功；再 loadPreferences 仍 3 |
| `cdp_reset_dirty.mjs` | 编辑 4→6 后 reset：`debounce=2,dirty=false,msg="已恢复默认"`，`serverAfterReset=2` |
| `cdp_save_race.mjs`（R14-CORE-01） | `afterEditDuringSave {"debounce":"7","dirty":true,"savePending":true}`；迟到响应后 `afterSaveResponse {"debounce":"7","dirty":true,"pref":2}`；`serverAfter=2` → 在途新编辑仍未被覆盖 |
| `cdp_prefs_r16.mjs` · populationRebind | 编辑→保存→编辑→保存→编辑→重置→编辑→保存：每步 dirty/msg/服务端一致（save2 server=5，reset server=2，save3 server=4），无异常 |
| `cdp_prefs_r16.mjs` · doubleSave | `afterBoth {"debounce":"8","dirty":false,"editSeq":5,"msgText":"已保存，下一轮生效"}`，`serverAfterBoth=8`（原 R16 doubleSave 仍通过） |
| `cdp_prefs_r16.mjs` · retentionStatusRace | `afterStaleResponse {"retentionAuto":true,"prefRetention":true}`，`serverAfterStale=true` → R16-02 守卫未破 |
| `cdp_retention_reverse.mjs` | 旧 true 迟到后 `afterStale.retentionAuto=false`，`afterLaterSave=false`，server 仍 false |
| 全部 UI 探针 | `errors: []` |

正常保存/重置/在途编辑/doubleSave/retention 守卫均通过。

## 三、R17-02 复验 + CLI 回归

真实 CLI：`python scripts/model_benchmark_r878.py --model <m> --base-url http://127.0.0.1:8861/v1 --n 2 --pilot --yes [价格参数]`，fake total-only 每次 `usage.total_tokens=1000000`（pilot 后全量预估 total-only 2,000,000）。输出 `r18_cli_<case>.txt` / `.err.txt`。

修复后代码（`scripts/model_benchmark_r878.py:190-196`）：`_pin`/`_pout` 缺一边时用另一边补齐并 `print(..., file=sys.stderr)`。三种情况：只有 in → 警告「只给了 --price-in（--price-out 未知）→ 另一边暂按同价估算，可能不准。」；只有 out → 「只给了 --price-out（--price-in 未知）→ …」。

| case | 参数 | 校准后全量预计（第二个「预计费用」） | stderr |
|---|---|---|---|
| deepseek 仅 out | `--price-out 2.0` | `$0.4 – $4.0（约 $2.2） [in $0.2/Mtok, out $2.0/Mtok…]` | 空 |
| deepseek 仅 in | `--price-in 2.0` | `$1.6 – $4.0（约 $2.8） [in $2.0/Mtok, out $0.8/Mtok…]` | 空 |
| deepseek 双侧 | `--price-in 0.2 --price-out 0.8` | `$0.4 – $1.6（约 $1.0）` | 空 |
| deepseek 无价 | — | `$0.4 – $1.6（约 $1.0） [in $0.2/Mtok, out $0.8/Mtok…]` | 空 |
| deepseek 无价 + maxcost | `--max-cost-usd 0.5` | 校准后 $1.0 超限 → `✗ pilot 校准后的预估 $1.0 超过 --max-cost-usd $0.5，不跑全量。`，只跑 pilot 1 张 | 该超限提示 |
| **unknown 仅 out** | `--price-out 2.0` | **`$4.0 – $4.0（约 $4.0） [in $2.0/Mtok, out $2.0/Mtok…]`** | **对应「只给了 --price-out」同价警告** |
| **unknown 仅 in** | `--price-in 2.0` | **`$4.0 – $4.0（约 $4.0） [in $2.0/Mtok, out $2.0/Mtok…]`** | **对应「只给了 --price-in」同价警告** |
| unknown 双侧 | `--price-in 0.2 --price-out 0.8` | `$0.4 – $1.6（约 $1.0）` | 空 |
| unknown 无价 | — | `未知单价 → 只报 token；…`（原样） | 空 |
| unknown 仅 out + maxcost | `--price-out 2.0 --max-cost-usd 1.0` | 校准 $4.0 超限 → 停在 pilot 1 张（超限闸门用新估算生效） | 同价警告 + 超限提示 |
| src-path 版 unknown 仅 out | `run_cli_with_src.py … --price-out 2.0` | 同上 `$4.0 – $4.0` | 同上警告 |

- 全部 case `exit=0`；stdout 里「同价估算」警告计数均为 0（只进 stderr，符合「stderr 警告」）。
- 修前 R17-02 原例（unknown out-only 打印「未知单价 → 只报 token」）已消失。

## 四、观察 O-1（直接回归，R17-01 修复引入；不计新领域条目）

**现象**：save 与 reset 交叉在途、且较早请求的响应晚到时，HEAD 会用较早响应 `fillPreferences()`，把界面回填成旧值，而服务端已完成较晚请求 → UI 与服务端不一致（`dirty=false`，还会显示「已保存」/「已恢复默认」的假状态）。

**新探针** `%TEMP%\r18closure_probe\cdp_r18_save_reset_interleave.mjs`（基于 `cdp_r17_*` 的延迟 fetch 方法，一处页面内同一浏览器）：

- A：dirty=false、debounce=8，`savePreferences()` 发出（响应延迟 1500ms）→ 100ms 后 `resetPreferences()`（响应立即）→ reset 成功回填 2 → 再让 save 迟到响应回来。
- B：dirty=false、debounce=5，`resetPreferences()` 发出（响应延迟 1500ms）→ 100ms 后 `savePreferences()`（响应立即）→ save 成功回填 5 → 再让 reset 迟到响应回来。

**HEAD（9429772，ui sha256 0F6F…）：**

```text
A_afterResetFirst {"debounce":"2","dirty":false,"editSeq":0,"loadSeq":4,"saveSeq":2,"pref":2,"msgText":"已恢复默认"}
A_afterStaleSave  {"debounce":"8","dirty":false,"editSeq":0,"loadSeq":4,"saveSeq":2,"pref":8,"msgText":"已保存，下一轮生效"}   A_server=2
B_afterSaveFirst  {"debounce":"5","dirty":false,"editSeq":1,"loadSeq":5,"saveSeq":3,"pref":5,"msgText":"已保存，下一轮生效"}
B_afterStaleReset {"debounce":"2","dirty":false,"editSeq":1,"loadSeq":5,"saveSeq":3,"pref":2,"msgText":"已恢复默认"}   B_server=5
```

**对照 bd23204^（旧 UI，git blob `be371925…`，sha256 与旧 blob 一致）：**

```text
A_afterStaleSave  {"debounce":"2","dirty":false,"editSeq":0,"loadSeq":4,"saveSeq":2,"pref":8,"msgText":"已恢复默认"}   A_server=2
B_afterStaleReset {"debounce":"5","dirty":false,"editSeq":1,"loadSeq":5,"saveSeq":3,"pref":2,"msgText":"已保存，下一轮生效"}   B_server=5
```

→ 修前 DOM 保持较晚请求的正确值，只有内部 `r892.prefs` 被旧响应覆盖（既有小瑕疵）；**修后 DOM 也被旧响应覆盖，界面值错误**，因此是 bd23204 去掉成功分支 `seq === prefsLoadSeq` 守卫引入的回归。

**根因**：成功分支现在只判断 `prefsEditSeq === editAtSave`。save→reset（或 reset→save，或两次 save）之间没有新编辑、`editSeq` 不变，较早请求的迟到响应也能通过成功分支并 `fillPreferences()`；原先的 `seq === prefsLoadSeq` 恰好挡住了这种乱序（它同时也会被 loadPreferences 误伤，这就是 R17-01 的来源）。

**修法方向（未改代码，供 lead 裁定）**：成功条件改为 `prefsEditSeq === editAtSave && saveSeq === prefsSaveSeq`（保留 loadPreferences 不算过期 save 的语义，同时挡掉已被更晚 save/reset 取代的迟到响应）；或等价地给 save/reset 响应加「是否最新 saveSeq」守卫。修复后需重跑 `cdp_r17_loadprefs_during_save.mjs`、`cdp_r17_reset_during_load.mjs` 与本 O-1 探针。

**判定**：这是 R17-01 同一处改动的直接回归（不是新领域、不是 R17 原例复现）；按指令写成「观察」不另编号。是否立条请 lead 裁定；若立条，属 P3（需慢响应 + 交叉操作，不丢服务端数据，但会误导界面状态）。

## 五、探针与证据文件（均在 `%TEMP%\r18closure_probe\`，未入库）

| 文件 | 内容 |
|---|---|
| `r18_loadprefs_during_save.txt` | R17-01 save 在途 + loadPreferences：s1 已修（已保存，下一轮生效），s2 dirty 对照正常 |
| `r18_reset_during_load.txt` | R17-01 reset 在途 + loadPreferences：已恢复默认 |
| `r18_cdp_prefs_r16.txt` | populationRebind / doubleSave / retentionStatusRace 回归 |
| `r18_cdp_save_race.txt` | R14-CORE-01 在途编辑保护 |
| `r18_cdp_retention_reverse.txt` | R16-02 反向守卫 |
| `r18_cdp_normal_save.txt` / `r18_cdp_reset_dirty.txt` | 正常保存 / 重置 |
| `r18_cli_*.txt` / `*.err.txt` | R17-02 与 deepseek/unknown 价格矩阵、maxcost、src-path 版 |
| `cdp_r18_save_reset_interleave.mjs` + `r18_save_reset_interleave_head.txt` | O-1：HEAD 复现（A/B 两向） |
| `r18_save_reset_interleave_prefix_exact.txt` | O-1：bd23204^ 旧 ui 对照（不复现） |

只读确认：`git diff --stat HEAD -- ui src app tests scripts/model_benchmark_r878.py` 为空（HEAD=11b2185，验证时 HEAD=9429772，两者这些文件无差异）。本次只新增本报告；临时 8857/8861 服务在验证后已停。
