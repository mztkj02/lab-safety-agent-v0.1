# 夜间回滚演练报告（round686，未通过全绿）

- 日期：2026-12-19 07:22；目的：验证夜间前基线 `1218noon @ 3221176` 能否在独立 worktree 干净检出并跑全量回归（回答“可回滚”）。
- 方法：`git worktree add --detach D:\XHHinfo\tmp\lab-safety-rollback-3221176 3221176`（不改主工作树/不提交/不切主分支），在临时 worktree 用同一 `.venv\Scripts\python.exe -m pytest -q` 跑全量；完成后 `git worktree remove --force` 已移除临时 worktree（`git worktree list` 仅剩主树与旧 lab-v013-core）。
- **结果：1378 passed / 1 failed / 3 skipped / 2 xfailed，exit 1（28.07s）→ 回滚检出可构建但并非全绿。**

## 唯一失败：`tests/test_experience_dataset.py::test_manifest_matches_files`

- 断言：`dataset/experience.json` 字节数 = `dataset/manifest.json` 的 `bytes` 记录（期望 87677），实际临时 worktree 文件 **86025**（差1652字节=行数）。
- 诊断（`git ls-files --eol`）：
  - index：`dataset/experience.json` **i/lf**；`dataset/manifest.json` i/lf；`.gitattributes` 规定 `dataset/*.json text eol=lf`。
  - 主工作树：w/crlf，实际 **87677** 字节（manifest bytes 记录的是 CRLF 版本）→ 主树完整 pytest 1540 passed（但依赖未提交的 CRLF 工作副本）。
  - 临时 worktree 干净检出：按 `.gitattributes` LF → **86025** 字节 → 与 manifest 的 87677 不一致，断言失败。
- 结论：**不是夜间新代码引起**（基线 3221176 已存在；夜间未改 dataset/.gitattributes）；是既有 **行尾/清单 bytes 不一致**：主工作区脏 CRLF 让测试绿，干净检出/跨平台 LF 会失败。任何“回滚/新环境复现”都必须先解决此可移植性问题。

## 对回滚结论的修正

- 可以说的：夜间改动是线性提交+全部默认 off/未改 configs/盲测/权重，主工作树全量 **1540 passed**；`git revert`/新 worktree 可还原代码。
- **不能说“回滚已演练全绿”**：基线 3221176 干净检出有上述1个manifest字节失败；需先修：
  1. 以 canonical LF 重新生成 `dataset/manifest.json` 的 bytes（86025等）并统一工作树为 LF，再跑主树+干净worktree双绿；或
  2. 让 `test_manifest_matches_files` 比较 EOL-normalized 字节/或说明 manifest bytes 针对哪个平台；这需单独评审/测试；
  3. 修正后重做本演练（worktree 从基线+该修复提交）并要求 0 failed。
- 本次未改任何 dataset/.gitattributes/测试；避免在夜间无评审地改动数据清单/行尾。

## 复核命令

```powershell
git worktree add --detach D:\XHHinfo\tmp\rollback 3221176
cd D:\XHHinfo\tmp\rollback; <venv-python> -m pytest -q
git worktree remove --force D:\XHHinfo\tmp\rollback
git ls-files --eol -- dataset/experience.json dataset/manifest.json
```


## 追加（round687）：EOL/manifest 修复后，干净 worktree 已在当前 HEAD 全绿

- 修复：运行仓内既有 `scripts/normalize_dataset_eol.py`，把 `dataset/experience.json`、`experience_prompt.md` 归一为 canonical LF；更新 `dataset/manifest.json` 的 bytes/sha（experience.json 86025 / sha 6d3675ab7f7dd462；experience_prompt.md 14514 / sha 8b45c7492f522369）；脚本写 manifest 改为二进制 LF，`--check` 幂等返回无变更。提交 `1218noon @ 470780b`（git diff 实质只改 manifest + 脚本；主树完整 pytest **1540 passed/2 skipped/2 xfailed**）。
- 重新用干净 worktree 检出 `470780b` 跑全量（同一 venv；完成后已移除临时 worktree）：**1501 passed / 3 skipped / 2 xfailed，exit 0** → 干净检出不再有 manifest 失败，**当前 HEAD 起可回滚点构建/测试全绿**。
- 与主树1540差39例：主树有**未被git跟踪的既有测试** `tests/test_reagent_storage_rules.py`（及 untracked `src/reagent_storage_rules.py`，夜间前遗留）；干净 worktree 没有这些文件所以少了39个用例，不是失败；若要让干净回滚包含它们需另评估后纳入版本控制（夜间未擅自 add）。3 skipped vs主树2：干净检出多一个平台/数据相关skip，不是失败。
- 结论更新：**旧基线3221176的干净检出仍有1 failed（历史问题）；当前 HEAD 470780b 起干净检出全绿（tracked tests 1501 passed）**。可回滚能力：当前HEAD->干净worktree PASS；回滚到3221176需先带这个EOL/manifest修复或接受1失败；生产级回滚演练仍只到“干净检出+全量测试”层，未做线上部署切换演练。


## 追加（round688）：补齐 tracked pilot 的 untracked 依赖，干净 worktree 测试覆盖与主树一致

- 干净 worktree 检出 `470780b` 后虽然 tracked tests 全过（1501 passed），但比主树少39例：主树有 tracked `scripts/storage_precheck_pilot.py` 直接 import 的 `src/reagent_storage_rules.py`（untracked），以及 `tests/test_reagent_storage_rules.py`（untracked，38 tests，还 import untracked `scripts/storage_additive_shadow.py`）和对应shadow/来源报告都未入git；干净检出会缺文件/收集失败。
- 已原样纳入版本控制（未改内容，测试/哈希核对）：
  - `a69ca1a`: `src/reagent_storage_rules.py`（SHA256 **78d255ff5401e916…**，与 storage_pilot_report.md 记录一致）+ `tests/test_reagent_storage_rules.py`（38 tests passed；secret scan 0）
  - `5849d92`: `scripts/storage_additive_shadow.py`（16KB，secret 0）+ `reports/fusion/storage_additive_shadow.json(508KB)/.md`、`storage_provenance_design.md`（secret 0；508KB JSON为既有shadow输出）
- **再次干净 worktree 检出 HEAD `5849d92` 全量：1539 passed / 3 skipped / 2 xfailed，exit 0**；主树同刻1540 passed /2 skipped；总用例数都1542（干净检出多1个skip，不是失败），**回滚点 tracked 测试覆盖已与主树一致**。临时worktree已移除。
- 仍：旧3221176需带470780b及后续依赖补齐提交才全绿；生产部署切换/线上回滚未演练；主树仍有若干更早的untracked脚本/报告（gui_usability、build_chemeq25等）不在这些tracked tests依赖闭包内，未夜间擅动。
