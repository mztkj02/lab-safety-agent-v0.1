# Kimi vs v3 容器框误差分解 · 全 56 张刷新（r846，2026-12-21 10:00 CST）

> r828 只覆盖 54 张（缺 risk_111、commons_293）。队友 r837 用 `kimi56_last5_r837.json` 补齐后，本轮用**官方 primary merge**
> `fusion/results_kimi56_r837/kimi56_boxes_r837.json`（56 张 / 864 框）重算同一套描述统计。**纯描述，不选阈值/权重；56 已调参过 → 诊断非盲测、非验收。**
> GT = `merged_boxes_r786`（56 图 / 439 container，Kimi AI 预标，未用户确认）。

## 0. 结论（先看）

1. **全 56 的 Kimi-only = 0.3157（TP 218/439，R 49.7%，preds 864）**，v3-only TP 180。两源 oracle 覆盖（GT best IoU≥.5）：both 147 + kimi_only 71 + v3_only 33 = **251/439 = 57.2%**；**188 个 GT（42.8%）两源都没框到**。→ 就算 Kimi+v3 融合完美，上限也只有 57.2%（56 张全体）。
2. 补进来的 2 张 dense 图（risk_111 21 GT + commons_293 81 GT = 102 GT）**只有 33 个被任一源覆盖（32.4%）**，把 54 张时的 oracle 64.7% 拉到 57.2%。它们贡献了 `neither` 的 69/188。
3. **52 张清洁子集（去 GT 审计 major4）oracle 上限 213/284 = 75.0%**（both 138 / kimi_only 56 / v3_only 19 / neither 71）——即使两源完美融合，在这套 AI GT 下也到不了 80%。
4. 小框仍是主瓶颈：20–40px 的 167 个 GT 里 Kimi 40 / v3 29 / 任一 56（33.5%）；40–80px 101/82/116；80+px 76/69/78。
5. Kimi 置信度仍不可信：conf≥.85 只有 **48.5%** 命中（145/299），v3 89.4%；Kimi .70–.85 仅 17.9%。过框 864 vs 567，9 图 >2×GT；头号 commons_245 225 框（GT 39）。
6. `neither` 集中：commons_293 57、commons_245 37、commons_095 16、risk_111 12、commons_108 8、commons_141 7、risk_164 7 —— 全是 GT 审计 major/minor 图或其近邻。**继续在 56 上调融合/精修没有多少可拿；要过 80 需先有可信 GT + dense 逐瓶口径 + 小框召回。**

## 1. 全 56 数字（vs r828 的 54 张）

| 指标 | r828（54 张，337 GT） | r846（56 张，439 GT） |
|---|---:|---:|
| Kimi best IoU≥.5（oracle 覆盖） | 201 | **218** |
| v3 best IoU≥.5 | 157 | **180** |
| both | 140 | 147 |
| 仅 Kimi | 61 | 71 |
| 仅 v3 | 17 | 33 |
| **两源都漏** | 119 | **188** |
| oracle 并集上限 | 218/337 = 64.7% | **251/439 = 57.2%** |
| 52 清洁子集 oracle 并集 | — | **213/284 = 75.0%** |

补充：新增 102 GT 中，Kimi 覆盖 17、v3 覆盖 23、both 7、仅 Kimi 10、仅 v3 16、neither 69 → 任一源 33/102 = 32.4%。
（Kimi-only 官方数：r837 `kimi_only_56` AP50 .3157，TP 218，preds 864；本表 best-IoU 覆盖 = 218 与之相符；v3 180 与 r800 一致。）

## 2. 每个 GT 的 best IoU 分布（全 56）

| best IoU | Kimi | v3 |
|---|---:|---:|
| <0.1 | 31 | 80 |
| 0.1–0.3 | 76 | 74 |
| 0.3–0.5 | 114 | 105 |
| 0.5–0.7 | 93 | 90 |
| ≥0.7 | 125 | 90 |
| **≥0.5** | **218 (49.7%)** | **180 (41.0%)** |

- 近失（0.3–0.5）两源都很多（114 / 105）——这些是“看到了但框不准”的空间。
- 互补：仅 Kimi 71 个 GT 中 risk_057 11、commons_293 9、commons_353 5、commons_321 4、commons_355 4、commons_095 4、labshield_055_head 4 …
- 两源都漏 188：commons_293 57、commons_245 37、commons_095 16、risk_111 12、commons_108 8、commons_141 7、risk_164 7、commons_356 5 …

## 3. 按 GT 尺寸（max side，原图像素；全 56）

| GT max side | n | Kimi ≥.5 | v3 ≥.5 | 任一 ≥.5 |
|---|---:|---:|---:|---:|
| <20 px | 1 | 1 | 0 | 1 |
| 20–40 px | 167 | 40 (24.0%) | 29 (17.4%) | 56 (33.5%) |
| 40–80 px | 181 | 101 (55.8%) | 82 (45.3%) | 116 (64.1%) |
| 80+ px | 90 | 76 (84.4%) | 69 (76.7%) | 78 (86.7%) |

（r828 的 54 张：20–40px 是 86 个 GT，Kimi 28 / v3 13 / 任一 32；补入的 dense 图让 20–40px 桶翻倍到 167，Kimi 40 / 任一 56。）

## 4. Kimi 置信度校准（全 56；hit = 与同图任一 GT best IoU≥.5，不去重）

| conf 桶 | Kimi n | Kimi hit | Kimi hit rate | v3 n | v3 hit rate |
|---|---:|---:|---:|---:|---:|
| .30–.50 | 46 | 0 | 0.0% | 80 | 1.3% |
| .50–.70 | 184 | 15 | 8.2% | 279 | 14.7% |
| .70–.85 | 335 | 60 | 17.9% | 123 | 52.0% |
| .85–1.01 | 299 | 145 | 48.5% | 85 | 89.4% |

→ Kimi conf 不能作自动确认门/阈值；只当低权重补充票（与 r827 w=1.0 崩到 .241 的结论一致）。
注：864 框按 r837 primary merge 口径 = r827 的 54 张（其中 12 张是更早流程产物）+ last5 补的 2 张（risk_111 23 框 / commons_293 151 框，另一标注流程）；合并著录见 `kimi56_merge_report_r837.json`。

## 5. 过框（每图 pred/GT；全 56）

| 图 | GT | Kimi preds | v3 preds | Kimi/GT |
|---|---:|---:|---:|---:|
| commons_245 | 39 | 225 | 8 | 5.77× |
| commons_293 | 81 | 151 | 159 | 1.86× |
| commons_095 | 24 | 64 | 41 | 2.67× |
| risk_057 | 40 | 73 | 65 | 1.82× |
| commons_177 | 1 | 17 | 6 | 17× |
| commons_353 | 8 | 19 | 11 | 2.38× |
| epa_mercury_jars_above_sink | 8 | 19 | 9 | 2.38× |
| epa_chemicals_above_utensils | 14 | 23 | 13 | 1.64× |
| risk_136 | 0 | 6 | 11 | — |
| extkimi_004 | 0 | 6 | 3 | — |

- 总框数 Kimi 864 vs v3 567；Kimi 框数 >2×GT 的图 9 张。
- 注意 commons_293（Kimi 151 框仍只覆盖少量 GT）；risk_111（23 框）新增覆盖 12? 见 neither 12/21。

## 6. 对下一步的含义

- 全 56 下 Kimi+v3 的 oracle 上限 57.2%，实际 r837 best（含 yoloWBF/owl/kimi）只有 .4674；52 clean 上限 75.0%，r837 best 52 clean .6954。→ **融合侧已接近这套 GT 的天花板；别再在 56 上调权**。
- 若要继续提分：优先解决 GT 可信度（用户确认；dense 图逐瓶口径），其次是 20–40px 小框（任一源仅 33.5%）。
- 队友已测且无稳定收益的方向（避免重做）：tile56（r838，+1.45pp 全在 dense4，clean 无益）、SAM 精修（r838，无益）、crop-refine（r845，−7.6pp）、expand +3px（r844，无通用 k，默认关闭）。

## 7. 产物

- `kimi56_decomp_r846.py` → `kimi56_decomp_r846.json`（含 confidence_calibration、size_buckets、top_overbox、clean52）。
- 输入：`fusion/results_kimi56_r837/kimi56_boxes_r837.json`、`vlm_bbox_expand56_r800/v3_part*.json`、`independent_bbox_expand_r786/merged_boxes_r786.json`。
- 上游报告：`kimi56_bbox_r827.md`（54 张续跑）、`kimi56_decomp_r828.md`（54 张分解）、r837 fusion（队友）。
