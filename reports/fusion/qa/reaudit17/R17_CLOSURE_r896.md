# R17 闭环复核 · 修复结算（2026-12-22 晚）

复核对象：`063c25f`（R16 修复后）。`reaudit17_closure.md`（DS 子智能体）。

## 结果：新发现 **0 条**（首次零新增）
R16-01 / R16-02 完全闭合；R16-03 / R16-04 各留 1 条同处未覆盖路径（R17-01 / R17-02，均 P3）— 已修。

| ID | 级别 | 摘要 | 处置 |
|---|---|---|---|
| R17-01 | P3 | 保存/重置在途、`dirty=false` 时点偏好设置 tab → `loadPreferences` 会 `++prefsLoadSeq` → 保存响应用 `seq` 比较失败 → 假警告「保存期间又有新修改」 | 已修：save/reset 的成功判断改用 `prefsEditSeq === editAtSave`（只看有无新编辑），不再拿 `prefsLoadSeq` 当条件（`prefsLoadSeq` 仍用于使在途 GET 失效） |
| R17-02 | P3 | 无台账价的自定义模型只给 `--price-in` 或 `--price-out` 单边时仍静默忽略该价（`_b` 为 None → `_pin`/`_pout` 一侧 None → return pre_est） | 已修：缺的一边按同价估算 + stderr 明确警告（不静默） |

## 验证
- `node --check` script 抽取通过。
- 定向：`pytest -q -k "benchmark or ui or gui or preference or pricing or cost"` → 649 passed。
- 全量：`full_pytest_r17_after_fixes.txt`。
