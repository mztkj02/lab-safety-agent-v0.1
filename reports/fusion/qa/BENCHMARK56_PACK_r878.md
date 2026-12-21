# BENCHMARK56 打包报告 r878

- 日期：2026-12-21
- 目标：把一直在用的 56 张基准图并入项目，做成自包含 `data/benchmark56/`，评测时可离线使用
- 结果：**建成**。60 个文件，6,080,103 B（≈5.80 MiB，其中图片 5,888,935 B ≈5.62 MiB）
- 校验：**15/15 全 PASS**（`data/benchmark56/_verify_r878.json`，`all_pass: true`）
- 未 commit，未改 `.gitignore`，未改代码

---

## 1. 文件清单

| 路径 | 大小 | 说明 |
| --- | --- | --- |
| `data/benchmark56/images/*.jpg` | 5,888,935 B | 56 张，`shutil.copy2` 原字节复制，未重编码 |
| `data/benchmark56/benchmark.json` | 154,359 B | 56 items + 统计 + 来源与用途声明 |
| `data/benchmark56/licenses.json` | 22,671 B | 逐图许可 + 汇总 + 需核实清单 |
| `data/benchmark56/README.md` | 5,797 B | 这是什么/不是什么、结构、许可、用法、限制 |
| `data/benchmark56/_verify_r878.json` | 8,341 B | 打包校验结果（含 60 文件逐项大小） |
| **合计** | **6,080,103 B (5.80 MiB)** | 60 个文件 |

**benchmark.json 结构**（对齐 r786，`items` 56 项）：

| 字段 | 内容 |
| --- | --- |
| `schema` | `benchmark56-v1` |
| `not_gold` / `human_confirmed` | `true` / `false` |
| `n_images` / `total_boxes` | 56 / 443 |
| `counts_by_label` | `{"container": 439, "heat_source": 4}` |
| `counts_by_label_all` | 同上（脚本统计，与 r786 完全一致） |
| `uncertain_total` | 40 |
| `coordinate_space` | xyxy 绝对像素、原点左上、基于原图 width/height |
| `items[]` | `sample_id`, `image`(`data/benchmark56/images/<sid>.jpg`), `width`, `height`, `boxes`(原样), `uncertain`, `notes`, 附加 `part`/`sha256`/`bytes`/`license`/`group` |

`boxes` 结构保持 r786 原样：`box_id / label / xyxy / type / desc / confidence`。

## 2. 校验结果（15/15 PASS）

| # | 检查 | 结果 |
| --- | --- | --- |
| 1 | items 数量 = 56 = r786 `n_images` | PASS |
| 2 | `images/` 下恰好 56 个 jpg、无杂项 | PASS |
| 3 | 56/56 sha256 == r785 源图（逐字节相同） | PASS |
| 4 | 56/56 sha256 == r785 `manifest.json` 记录值 | PASS |
| 5 | 56/56 可被 PIL 打开并完整解码 | PASS |
| 6 | 56/56 实尺寸 == r786 width/height | PASS |
| 7 | `boxes` 与 r786 逐 item 深比较 0 差异（含 uncertain、宽高） | PASS |
| 8 | GT 计数：443/439/4，与 r786 `total_boxes`、`counts_by_label` 完全一致 | PASS |
| 9 | `uncertain` 条目总数 40 == r786 `uncertain_total` | PASS |
| 10 | 56/56 `notes` 非空 | PASS |
| 11 | 56/56 `image` 为 `data/benchmark56/images/` 前缀且文件存在（自包含） | PASS |
| 12 | 56/56 有 license 字段且 `licenses.json` 覆盖全部 | PASS |
| 13 | 未被 git 忽略（见 §3） | PASS |
| 14 | `git status --porcelain` 能看到该目录 | PASS |
| 15 | 体积统计 | PASS |

抽样证据（risk_044）：

```
data/benchmark56/images/risk_044.jpg              FAB75A72138F016D208DFD6C6E2BCD7C48AE36A09853A93B9875D1176961F579
data/real_ehs_independent_holdout_r785/images/risk_044.jpg  FAB75A72138F016D208DFD6C6E2BCD7C48AE36A09853A93B9875D1176961F579
```

## 3. `.gitignore` 检查（未修改）

```
$ git check-ignore -v data/benchmark56/images/risk_044.jpg   -> exit 1（未被忽略）
$ git check-ignore -v data/benchmark56/benchmark.json        -> exit 1（未被忽略）
$ git check-ignore -v data/benchmark56/                      -> exit 1（未被忽略）
```

`.gitignore` 里针对 `data/` 的规则只有 `data/demo/`、`data/lab/`、`data/web_raw/*.jpg`、`data/synth/_original_png/`、`data/inbox/`、`data/raw/`、`data/external/`、`data/*.csv.bak` 等具体路径，没有兜底的 `data/` 规则，**`data/benchmark56/` 不被忽略**，直接 `git add data/benchmark56/` 即可。按任务要求**没有改 `.gitignore`**。

## 4. 许可摘要

56/56 全部落入公共领域或开放许可，**无专有许可**（`licenses.json → all_open: true`）。

| 大类 | 张数 |
| --- | --- |
| 公共领域（含 CC0 2 张） | 26 |
| CC 系（BY-SA 4.0/3.0/3.0 de、BY 4.0/2.0） | 25 |
| No restrictions | 2 |
| Apache-2.0（数据集仓库级口径） | 3 |

逐条原字符串与 `by_sample` 明细在 `licenses.json`。**15 条需正式发布前回源核实**：

- 10 条 EPA 图：`US EPA public domain unless otherwise specified (17 USC 105)`，其中 4 条明确标 provisional、3 条 photo page 无额外限制、3 条 provisional "verify per item"——法源清楚但未逐页核实。
- 3 条 LabShield 图（`labshield_164_head` / `082_head` / `055_head`）：Apache-2.0 来自数据集 README/仓库元数据，**不是逐图声明**。
- 2 条 `commons_099` / `commons_100`：仅标 "No restrictions"，需回源确认。

**字段缺失说明**：r785 `manifest.json` 及 `manifest.csv` 均**没有 artist / page 字段**（列：sample_id, image, source_file, sha256, bytes, license, query, group, gold_status, gold_risk_types, gold_basis, experiment_risk_level, ppe_waived, evidence, labware_label_policy_r781）。因此 `licenses.json` 只记录 manifest 已有字段（license / query / source_file / group / sha256 / bytes），不引入额外 PII，不臆造 artist/page。

## 5. 口径声明（必须随包传播）

- GT = **Kimi 预标 + AI 审计**（r786 `status: AI_preannotation_pending_user_confirmation`），`not_gold: true`。
- **非人确认 / 非 gold / 非验收依据**。任何引用这批数字的报告都要带这句。
- 用途：模型评测、版本回归。**不要当训练集**（holdout 血统，进训练会污染评测）。

## 6. 已知限制

- 4 张源图是 PNG 字节带 `.jpg` 后缀（r786 `limits` 已记录），PIL 可读，按扩展名猜格式的库需注意。
- 小目标密集：443 框短边中位数 **21px**（最小 11px），**339/443（76.5%）短边 < 40px**；低分辨率输入下漏检主要来自分辨率而非模型。
- 40 条 `uncertain` 是**已排除的疑似目标**，不是漏标，别拿去算 Recall。

## 7. 复现方式

打包与校验脚本为一次性脚本，未入库（按任务约束只写 `data/benchmark56/` + 本报告）：
`%TEMP%\build_bench56_r878.py`、`%TEMP%\verify_bench56_r878.py`。校验可随时重跑，结论写回 `data/benchmark56/_verify_r878.json`。
