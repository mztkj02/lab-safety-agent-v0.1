# R16 闭环复核 · 修复结算（2026-12-22 晚）

复核对象：`54c48e6`（R15 修复后）。`reaudit16_closure.md`（DS 子智能体）。

## R15 四条闭合：全部真
R15-01（prefs edit-epoch）、R15-02（post-negation 移除）、R15-03（按取舍）、R15-04（CLI 双价）均闭合。
R14-EVAL-01 原例残留（`关闭人工复核，不应该保留人工复核`）继续按 R15 记录的未闭合残余。

## R16 新发现 4 条 — 已修

| ID | 级别 | 摘要 | 处置 |
|---|---|---|---|
| R16-01 | P2 | 真实 CLI 的 sys.path 没有 `src` → `import cost_tracker_r885` 失败被吞 → total-only 区间 None → deepseek 报每图经验价 $0.00072–0.00108（应 $0.4–1.6），`--max-cost-usd 0.5` 放行 | 已修：CLI 加 `ROOT/src` 到 sys.path；`_load_cost_tracker()` 同时试 `import cost_tracker_r885` 与 `from src import cost_tracker_r885`；两处 import 均改用 |
| R16-02 | P2 | R15 保存后 dirty 清零 → 保存前发出的 `/api/retention/status` 迟到响应把 `prefRetentionAuto` 写回旧值（下次保存又把自动清理打开） | 已修：`loadRetentionStatus` 记 `prefsLoadSeq` 快照，只有 `pseq === prefsLoadSeq && !state.prefsDirty` 才改 checkbox（保存时会 ++prefsLoadSeq） |
| R16-03 | P3 | 两个保存请求叠发、旧响应后到 → 已保存仍提示「保存期间又有新修改」（假警告） | 已修：新增 `prefsSaveSeq`，只有最新保存请求才设置警告文案 |
| R16-04 | P3 | total-only CLI 只给 `--price-in` 或 `--price-out` 单边时被忽略（fallback key 不存在） | 已修：缺的一边取 `_total_only_price_bounds` 台账价，再按 CLI 单边价重建 |

## 验证
- `node --check` 抽取 script 通过。
- 定向：`pytest -q -k "benchmark or feedback or experience or ui or gui or preference or pilot or cost"` → 750 passed。
- 全量：`full_pytest_r16_after_fixes.txt`。
