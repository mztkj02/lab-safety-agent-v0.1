# 实验可复现性说明

`scripts/run_experiment.py` 会在每个实验组目录写入 `run_manifest.json`，把发布指标对应的代码、数据、权重、策略和运行环境固定下来。manifest 只记录哈希与元数据，不记录 API Key，也不复制大文件内容。

## 运行示例

先做一次小规模模拟试跑，确认评测链路和 manifest 正常：

```bash
python scripts/run_experiment.py \
  --groups base,multi \
  --labels data/web_labels_test.csv \
  --dev-labels data/web_labels_dev.csv \
  --out reports/repro_smoke \
  --mock --limit 4 --no-git
```

正式评测示例：

```bash
python scripts/run_experiment.py \
  --groups base,multi,evolved \
  --auto-evolve --rounds 2 \
  --labels data/web_labels_test.csv \
  --dev-labels data/web_labels_dev.csv \
  --out reports/final_risk_eval_repro
```

默认会自动检测 Git 仓库；所有 Git 命令都有超时。非 Git 目录、Git 缺失或命令超时只会把 Git 字段标记为不可用，不会中断评测。明确不需要 Git 溯源时加 `--no-git`。`--ensemble` 的每个子运行和最终合并目录都会写 manifest。

## manifest 字段

| 字段 | 含义 |
| --- | --- |
| `git_commit` | 完整 Git commit SHA；不可用时为空字符串 |
| `git_diff_sha256` | 未提交 tracked diff 的 SHA256；干净仓库为空字节的 SHA256 |
| `git.status` | `ok` / `partial` / `unavailable` / `disabled` |
| `git.dirty` | tracked diff 或 `git status` 是否有变化；无法判断时为 `null` |
| `git.status_output` | `git status --porcelain=v1 --untracked-files=normal` 的输出，包含未跟踪路径 |
| `started_at` / `ended_at` | 本组运行开始、结束时间，UTC ISO 8601 |
| `strategy_path` / `strategy_version` / `strategy_sha256` | 实际策略文件、版本和原始字节 SHA256 |
| `config_files` | 策略、`configs/policy*.json`、LLM/试剂/模型配置、规则和检测阈值的逐文件 SHA256 |
| `data_files` | 标注 CSV 与本组实际样本输入文件的逐文件 SHA256 |
| `weights` | YOLO、化学相位、ONNX 等本地权重的逐文件 SHA256 |
| `python_version` / `package_versions` | Python 版本和关键包版本；未安装包为 `null` |
| `backend` | 模型后端公开信息，已排除 `api_key` |

每个文件记录包含 `status`、`size_bytes`、`sha256`。文件缺失时 `status` 为 `missing`、`sha256` 为 `null`；读取失败时 `status` 为 `error` 并附错误信息。溯源失败不会阻断评测，但发布前应检查这些状态。

## 哈希口径

- 文件哈希是对文件原始字节做 SHA256，不做文本换行或 JSON 规范化。
- Git diff 使用 `git diff --binary --full-index --no-ext-diff --no-textconv --no-color HEAD`，因此同时覆盖已暂存和未暂存的 tracked 修改，支持二进制文件，并禁用外部 diff/textconv 进程。
- diff 哈希不包含未跟踪文件内容；未跟踪路径会出现在 `git.status_output`。发布前应提交所有有效代码和配置，或单独归档未跟踪文件。
- 数据哈希覆盖 `--labels` 指向的标注文件，以及本组 `samples` 中的输入文件。使用 `--limit` 时只哈希实际参与本组的样本输入，但标注 CSV 仍哈希完整文件。
- 权重路径支持 `SAFETY_LAB_YOLO_WEIGHTS`、`SAFETY_CHEM_PHASE_WEIGHTS`、`SAFETY_YOLO_ONNX`、`SAFETY_YOLO_WEIGHTS`、`SAFETY_PPE_ZOOM_WEIGHTS`；未设置时记录项目默认权重路径。
- manifest 记录的是哈希而不是文件内容。完整复现仍需归档对应 commit、未提交 diff、权重、数据与配置本体。

## 复现检查清单

1. 确认 `git_commit` 与发布 commit 一致；若当时 `git.dirty=true`，恢复相同 diff 后再运行。
2. 核对 `data_files`、`weights`、`config_files` 中的 SHA256 与待复现实验一致，且没有 `missing` / `error`。
3. 按 `python_version` 和 `package_versions` 准备相同环境，并使用相同模型后端配置。
4. 使用相同命令、相同 `--labels` / `--dev-labels` / `--limit` / `--ensemble` 参数重跑。
5. 对比新目录的 `comparison.json` 与发布指标。模拟模式或 `--limit` 试跑不能作为正式实验结论。

正式发布建议使用新的输出目录，不要用 `--resume` 混用旧报告；否则新 manifest 描述的是当前环境，而部分报告可能来自更早的代码或配置。

## 测试

```bash
python -m pytest tests/test_reproducibility.py -q
```

测试覆盖 manifest 字段、文件哈希、缺失文件/非 Git 降级、`--no-git` 跳过 Git 命令、diff 哈希稳定性，以及运行开始/结束时间。
