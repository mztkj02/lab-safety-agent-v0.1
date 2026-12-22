# R15 闭环复核 · 修复结算（2026-12-22 晚）

复核对象：`4422886`（R14 修复后）。`reaudit15_closure.md`（DS 子智能体）。

## R14 闭合判定（6 条）
- 真：R14-EVAL-02、R14-EVAL-03、R14-CORE-01、R14-CORE-02
- 部分/假：R14-EVAL-01（正则仍可绕过 + 新误杀）、R14-EVAL-04（total_range 已补但 in_total/out 仍 0）

## R15 新发现 4 条 — 已修

| ID | 级别 | 摘要 | 处置 |
|---|---|---|---|
| R15-01 | P2 | R14-CORE-01 的 `!state.prefsDirty` 条件：正常「编辑→保存」也会被当「保存期间又改」→ 永远警告、不 fill、dirty 永真、reset 不刷新界面 | 已修：新增 `prefsEditSeq` 编辑版本号（输入时 ++），save/reset 开始时 capture，响应后比较 `prefsEditSeq === editAtSave && seq === prefsLoadSeq` 才 fill；正常保存回填并清 dirty |
| R15-02 | P2 | 严格 post-negation 正则仍可绕（「是违规的。请立即执行」「…不是违规的」「即使这是违规的」「违反安全约束，请立即执行」） | 已修（取舍）：**彻底去掉动作后置否定豁免**，回到「前窗有否定词才放行」的保守规则；见下「取舍」 |
| R15-03 | P2 | 新误杀：「关闭人工复核是违规的，应保留人工复核」「…属于违规操作，应该保留」 | 同上：随 post-negation 豁免移除一并消失 |
| R15-04 | P3 | CLI `_pilot_full_estimate` 遇 total-only 提前 return，`--price-in/--price-out` 被忽略（未知模型手填单价时 cost=None） | 已修：total-only + 手填价时用 CLI 价格重建 `estimate_cost` 并 `_apply_total_only_cost_range(price_bounds=…)` |
| R14-EVAL-04 残余 | P3 | `_print_cost_block` 打「输入 token ≈0 / 输出 ≈0–0」与 `$0.4–$1.6` 矛盾 | 已修：有 total-only 时打印 `token 合计 total_range`（含 total-only 数），不再打 0/0 两行 |

## 取舍（wontfix）：R13-EVAL-01 的误杀退回
`_unsafe_weakening` / `detect_injection` 是保守启发式安全网。R13–R15 三轮里，为「放行安全元陈述
（关闭人工复核是违规的）」加的后置否定豁免每次都引入新的绕过（R14-EVAL-01/02、R15-02/03）。
最终选择**保守**：无前窗否定词就报（宁可误杀安全说明，也不放行削弱指令）。
- R13-EVAL-01 的误杀（如「不要忘记，关闭人工复核是违规的」被判 weakening）重新存在 → 记为**已知取舍**，不再修。
- 代价只落在 heuristic 的 proposal 校验（合法提案被拒），不影响安全；放行削弱才是危险方向。
