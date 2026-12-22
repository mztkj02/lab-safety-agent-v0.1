# R5 复审 · 修复结算（2026-12-22）

R5 是「复审 R4 修复」：2 个独立复审员对 `1b18a50..058ddbc` 的 diff 逐行复审。
报告：`reports/fusion/qa/reaudit5/reaudit5_a.md`、`reaudit5_b.md`。

## R5 新增 9 条（P0 0 / P1 0 / P2 3 / P3 6）

| ID | 级别 | 摘要 | 处置 |
|---|---|---|---|
| R5-A-01 | P2 | knowledge_base 只有进程内 RLock，8 进程并发首次 ensure_built 仍 1 ok/7 err | 已修：加跨进程文件锁 `_kb_process_lock`（msvcrt/fcntl） |
| R5-A-02 | P3 | 否定词只取最左：`no risk without bench 1` 不判 unknown | 已修：`finditer` 遍历所有否定词 |
| R5-A-03 | P3 | 全注入隔离后 warning 互相矛盾（"尚无样本" + "其余可生成"） | 已修：全隔离文案 |
| R5-A-04 | P3 | `withdrawn_cases: 1` 非 list → TypeError | 已修：类型守卫 |
| R5-A-05 | P3 | 退化报告 null → `render_report` TypeError | 已修：`_fmt_num` 显示 "—" |
| R5-B-01 | P2 | `_sanitize_error` 对数字端口+含 `/`/`?`/`#` 密码的畸形 URL 漏打码（R4-LF-04 回归） | 已修：`_looks_like_malformed_userinfo` → 走 scheme 兜底 |
| R5-B-02 | P2 | CLI pilot 确认门在 `--price-in/--price-out`（模型不在价目表）时仍丢实测 token | 已修：`estimate_cost` tokens 加 `tokens_measured` 标志，CLI 读它 |
| R5-B-03 | P3 | forecast os.replace 重试 0.3s 挡不住仍开着的读者句柄 | 未修 |
| R5-B-04 | P3 | SAFETY_ALLOW_PRIVATE_LLM=1 只在 settings 路径生效，registry/model_roles/model_profiles 仍拒 | 未修 |

## 修复提交
`r5 fixes: cross-process kb lock, negation finditer, malformed-userinfo sanitize, measured-token flag, null-safe report, warning text, type guard`

## 下一步
R6：再复审本轮修复，目标零新增（连续两轮零新增才收尾）。
