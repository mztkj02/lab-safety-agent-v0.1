# 夜间 tracked Python 本地 import / 干净检出依赖审计（round689）

- 日期：2026-12-19 07:40；目的：在发现 storage pilot 引用 untracked `reagent_storage_rules.py` 的遗漏并补齐后，系统扫描是否还有 tracked 代码引用 untracked 本地模块（干净检出会缺文件）。
- 方法：`git ls-files '*.py'` 取 tracked；AST 解析 `src/*.py`、`scripts/*.py`、`tests/*.py` 的 `import` / `from ... import`，对本地模块名（同 stem）检查是否有 tracked 副本；只读。

## 结果

- tracked `.py`：**390**；本地 `src/scripts/tests` `.py`：305；其中 **untracked 7 个**：
  - `scripts/build_chemeq25_clean.py`
  - `scripts/collect_targeted_data.py`
  - `scripts/eval_ds_single_call.py`
  - `scripts/eval_focused_ds_review.py`
  - `scripts/fetch_chemeq25_labels.py`
  - `scripts/probe_real_ehs_reagent.py`
  - `scripts/validate_chemeq25.py`
- 可解析 tracked 文件 **356**；**本地 import 只解析到 untracked 模块的情况 = 0**。
- 结论：本轮补齐（`a69ca1a` reagent_storage_rules+test；`5849d92` storage_additive_shadow+reports；`470780b` EOL/manifest）后，**tracked Python 的本地 import 闭包已闭合，干净 worktree 测试（1539 passed/3 skipped/2 xfailed，exit0）与主树一致**；7个剩余untracked脚本均为独立数据准备/A3/评测工具，不被 tracked code import，不阻断回滚测试；如需从零复现数据构建/评测，可后续单独评审入库（夜间未擅自 add）。
- 边界：此审计是静态 import 层；不覆盖运行时读取的 untracked 数据/模型文件、GUI日志/旧报告、环境权限（Windows symlink）；不改变整体 NO-GO/验收结论。
