# 独立 bbox 扩展 56 张 · 用户确认叠图 r806

> **状态：待用户确认（Kimi 预标 + Lead 叠图）→ 不是 GT、不是验收、不得用于训练/调参。**
> 本目录的图是 **GT 预览叠图**，不是模型预测，也不代表任何模型分数。
> 用户此前“bbox 可以”只覆盖 pilot15（15 张 / 94 框），**不覆盖这 56 张**；本 56 张要重新确认。

- 生成：r806 · 2026-12-20 · 只写 `reports/fusion/resident_optimizer/data_license/`；未改原图/merged JSON/CSV；未 commit。
- 输入：`reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json`（schema `independent-bbox-expand-r786-merged-v1`，`status=AI_preannotation_pending_user_confirmation`，`not_gold=true`，created 2026-12-20T21:55+08:00）
- 范围：holdout r785 的 71 张里，除 pilot15 外的 **56 张**；**443 框 = 439 container + 4 heat_source**；14 张 0 框负例；40 条 uncertain（分属 31 张图）。

## 一、5 张 sheet 总览（先看这张表）

| Sheet | 文件（`confirm_sheets/`） | 覆盖编号 | 张数 | 框数 | C× / H× | 宽格密集图 | 0 框负例 | 许可备注（详见第四节） |
|---:|---|---|---:|---:|---|---|---|---|
| 1 | `confirm56_sheet_1.jpg` | #01–#11 | 11 | 71 | 70 / 1 | risk_057 | — | 9 开放 + 2 No-restrictions待复核（仅内部） |
| 2 | `confirm56_sheet_2.jpg` | #12–#22 | 11 | 115 | 113 / 2 | commons_245 | — | 11 开放（仅内部） |
| 3 | `confirm56_sheet_3.jpg` | #23–#33 | 11 | 85 | 85 / 0 | commons_095 | risk_124、risk_136 | 11 开放（仅内部） |
| 4 | `confirm56_sheet_4.jpg` | #34–#45 | 12 | 42 | 41 / 1 | — | risk_154、risk_163、extkimi_001、extkimi_003、extkimi_004、extkimi_005、extkimi_009 | 7 开放 + 2 EPA推定 + 3 CDC推定（仅内部） |
| 5 | `confirm56_sheet_5.jpg` | #46–#56 | 11 | 130 | 130 / 0 | commons_293 | epaextra_002、epaextra_004、epaextra_007、epaextra_011、extkimi_010 | 3 开放 + 8 EPA推定（仅内部） |
| **合计** | 5 张 JPG | #01–#56 | **56** | **443** | **439 / 4** | 4 张 | 14 张 | 41 开放 + 10 EPA推定 + 3 CDC推定 + 2 待复核 |

图片规格：2400 px 宽 × 2980–3220 px 高（JPG，约 0.6–0.8 MB/张）；每张 11–12 格，3 列 × 4 行；密集的 4 张跨 2 列放大。**手机微信里点开图片、横屏或双指放大看；1080 px 宽下 sample_id 与主编号清晰，密集小框建议放大看。**

## 二、怎么看每一格

- 每格左上：`#NN` + `sample_id`（`#NN` 是 56 张统一序号，回消息可直接用）；右上：`C×n` = container 框数、`H×n` = heat_source 框数、黄色 `unc n` = 该图 uncertain 条数。
- `0框 · 负例` = 预标认为这张没有 container / heat_source（**也请确认**）；`unc n` 只是“预标者自己拿不准”的计数，不额外画框、不占框数。
- **红框 = container**（试剂瓶/烧杯/锥形瓶/储液罐/洗瓶/破碎烧杯等独立容器）；**蓝框 = heat_source**（本生灯/加热板/电热套/酒精灯等，一装置一框）。颜色与 `merged_boxes_r786.json` 的 `label` 一致（container / heat_source）。
- 框上的 `C#` / `H#` = 该类**第 # 个框**（按 JSON 里 boxes 的原顺序，从 1 起；两个类别各自编号）。
- 编号规则：**≤19 框**逐框编号（C1…/H1…）；**≥20 框的密集图**在普通格里只标 `C`（不逐个编号），宽格里够大的框仍标编号。密集图在手机上只适合看“整体覆盖/有没有漏一大片”，不要求逐框数数。
- 宽格（跨两列）的 4 张密集图：**#01 risk_057（40 框）、#12 commons_245（39 框）、#23 commons_095（24 框）、#46 commons_293（81 框）**。普通格里的密集图还有：commons_108（20）、risk_111（21）、labshield_164_head（25）、labshield_055_head（19）、epa_chemicals_above_utensils（14）等。
- 所有框坐标直接用 `merged_boxes_r786.json` 的 `xyxy` 乘缩放比画在原图上，没有动坐标；原图宽 300–3024 px 不等，小图是放大显示的。

## 三、逐 sheet 清单（每张图多少框 / 许可 / 备注）

列说明：`低置信` = 该图 confidence<0.70 的框数（AI 自评，不等于错）；`unc` = uncertain 条数；`许可` 是数据来源许可的短名（`*` 见第四节）。

### Sheet 1 — `confirm56_sheet_1.jpg` · #01–#11 · 11 张 / 71 框（C×70 · H×1）

- sample： risk_057、risk_044、risk_052、risk_068、risk_074、risk_066、risk_104、commons_072、commons_093、commons_099、commons_100
- 本页许可：开放 9 张；EPA 联邦 PD 推定 0 张；CDC 联邦 PD 推定 0 张；`No restrictions` 待复核 2 张 → 全部仅内部，不外发。

| # | sample_id | 框数 | C× | H× | unc | 低置信 | 许可 | 备注 |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 01 | risk_057 | 40 | 40 | 0 | 2 | — | CC BY-SA 3.0 | 宽格·密集（只标 C，大框编号） |
| 02 | risk_044 | 1 | 1 | 0 | — | — | CC0 | — |
| 03 | risk_052 | 1 | 1 | 0 | — | — | CC BY 4.0 | — |
| 04 | risk_068 | 4 | 4 | 0 | 1 | — | CC BY-SA 4.0 | — |
| 05 | risk_074 | 5 | 4 | 1 | — | — | CC BY-SA 3.0 | — |
| 06 | risk_066 | 1 | 1 | 0 | — | — | CC BY-SA 4.0 | — |
| 07 | risk_104 | 8 | 8 | 0 | 1 | — | CC BY-SA 4.0 | — |
| 08 | commons_072 | 1 | 1 | 0 | — | — | Public domain | — |
| 09 | commons_093 | 1 | 1 | 0 | — | — | Public domain | — |
| 10 | commons_099 | 5 | 5 | 0 | 1 | — | No restrictions* | — |
| 11 | commons_100 | 4 | 4 | 0 | 1 | — | No restrictions* | — |

### Sheet 2 — `confirm56_sheet_2.jpg` · #12–#22 · 11 张 / 115 框（C×113 · H×2）

- sample： commons_245、commons_108、commons_109、commons_115、commons_308、commons_331、commons_334、commons_335、commons_141、commons_345、commons_321
- 本页许可：开放 11 张；EPA 联邦 PD 推定 0 张；CDC 联邦 PD 推定 0 张；`No restrictions` 待复核 0 张 → 全部仅内部，不外发。

| # | sample_id | 框数 | C× | H× | unc | 低置信 | 许可 | 备注 |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 12 | commons_245 | 39 | 39 | 0 | 3 | — | Public domain | 宽格·密集（只标 C，大框编号） |
| 13 | commons_108 | 20 | 20 | 0 | — | 1 | Public domain | 密集·只标 C |
| 14 | commons_109 | 7 | 7 | 0 | 1 | — | Public domain | — |
| 15 | commons_115 | 7 | 6 | 1 | 1 | 1 | Public domain | — |
| 16 | commons_308 | 2 | 2 | 0 | 1 | — | CC BY-SA 3.0 | — |
| 17 | commons_331 | 3 | 2 | 1 | — | — | CC BY-SA 4.0 | — |
| 18 | commons_334 | 3 | 3 | 0 | 1 | 1 | CC BY-SA 3.0 | — |
| 19 | commons_335 | 5 | 5 | 0 | 1 | — | CC BY 4.0 | — |
| 20 | commons_141 | 8 | 8 | 0 | 2 | 8 | CC BY-SA 4.0 | — |
| 21 | commons_345 | 11 | 11 | 0 | — | — | CC BY-SA 4.0 | — |
| 22 | commons_321 | 10 | 10 | 0 | 1 | 6 | Public domain | — |

### Sheet 3 — `confirm56_sheet_3.jpg` · #23–#33 · 11 张 / 85 框（C×85 · H×0）

- sample： commons_095、commons_324、commons_353、commons_355、commons_356、commons_357、risk_110、risk_111、risk_124、risk_136、commons_167
- 本页许可：开放 11 张；EPA 联邦 PD 推定 0 张；CDC 联邦 PD 推定 0 张；`No restrictions` 待复核 0 张 → 全部仅内部，不外发。

| # | sample_id | 框数 | C× | H× | unc | 低置信 | 许可 | 备注 |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 23 | commons_095 | 24 | 24 | 0 | 3 | 7 | Public domain | 宽格·密集（只标 C，大框编号） |
| 24 | commons_324 | 5 | 5 | 0 | 1 | 2 | Public domain | — |
| 25 | commons_353 | 8 | 8 | 0 | 1 | 2 | CC BY-SA 4.0 | — |
| 26 | commons_355 | 5 | 5 | 0 | 1 | 1 | CC BY-SA 3.0 | — |
| 27 | commons_356 | 10 | 10 | 0 | 1 | 7 | CC BY 4.0 | — |
| 28 | commons_357 | 5 | 5 | 0 | — | 4 | CC BY-SA 4.0 | — |
| 29 | risk_110 | 3 | 3 | 0 | 1 | — | Public domain | — |
| 30 | risk_111 | 21 | 21 | 0 | 1 | 3 | CC BY-SA 3.0 de | 密集·只标 C |
| 31 | risk_124 | 0 | 0 | 0 | — | — | CC BY 4.0 | 0框负例 |
| 32 | risk_136 | 0 | 0 | 0 | 1 | — | CC0 | 0框负例 |
| 33 | commons_167 | 4 | 4 | 0 | 1 | — | CC BY-SA 4.0 | — |

### Sheet 4 — `confirm56_sheet_4.jpg` · #34–#45 · 12 张 / 42 框（C×41 · H×1）

- sample： commons_170、commons_177、risk_154、risk_163、risk_164、risk_210、labshield_164_head、extkimi_001、extkimi_003、extkimi_004、extkimi_005、extkimi_009
- 本页许可：开放 7 张；EPA 联邦 PD 推定 2 张；CDC 联邦 PD 推定 3 张；`No restrictions` 待复核 0 张 → 全部仅内部，不外发。

| # | sample_id | 框数 | C× | H× | unc | 低置信 | 许可 | 备注 |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 34 | commons_170 | 2 | 2 | 0 | 1 | 1 | CC BY 4.0 | — |
| 35 | commons_177 | 2 | 1 | 1 | 1 | — | CC BY 4.0 | — |
| 36 | risk_154 | 0 | 0 | 0 | 1 | — | CC BY 2.0 | 0框负例 |
| 37 | risk_163 | 0 | 0 | 0 | — | — | Public domain | 0框负例 |
| 38 | risk_164 | 11 | 11 | 0 | 1 | 10 | CC BY 2.0 | — |
| 39 | risk_210 | 2 | 2 | 0 | 1 | 1 | CC BY 4.0 | — |
| 40 | labshield_164_head | 25 | 25 | 0 | 1 | — | Apache-2.0 | 密集·只标 C |
| 41 | extkimi_001 | 0 | 0 | 0 | — | — | EPA PD推定* | 0框负例 |
| 42 | extkimi_003 | 0 | 0 | 0 | — | — | CDC PD推定* | 0框负例 |
| 43 | extkimi_004 | 0 | 0 | 0 | — | — | CDC PD推定* | 0框负例 |
| 44 | extkimi_005 | 0 | 0 | 0 | — | — | CDC PD推定* | 0框负例 |
| 45 | extkimi_009 | 0 | 0 | 0 | — | — | EPA PD推定* | 0框负例 |

### Sheet 5 — `confirm56_sheet_5.jpg` · #46–#56 · 11 张 / 130 框（C×130 · H×0）

- sample： commons_293、epa_chemicals_above_utensils、epa_mercury_jars_above_sink、labshield_055_head、epa_big_piney_mercury_spill、labshield_082_head、epaextra_002、epaextra_004、epaextra_007、epaextra_011、extkimi_010
- 本页许可：开放 3 张；EPA 联邦 PD 推定 8 张；CDC 联邦 PD 推定 0 张；`No restrictions` 待复核 0 张 → 全部仅内部，不外发。

| # | sample_id | 框数 | C× | H× | unc | 低置信 | 许可 | 备注 |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 46 | commons_293 | 81 | 81 | 0 | 4 | 2 | CC BY-SA 4.0 | 宽格·密集（只标 C，大框编号） |
| 47 | epa_chemicals_above_utensils | 14 | 14 | 0 | — | — | EPA PD推定* | — |
| 48 | epa_mercury_jars_above_sink | 8 | 8 | 0 | 1 | — | EPA PD推定* | — |
| 49 | labshield_055_head | 19 | 19 | 0 | — | — | Apache-2.0 | — |
| 50 | epa_big_piney_mercury_spill | 7 | 7 | 0 | — | — | EPA PD推定* | — |
| 51 | labshield_082_head | 1 | 1 | 0 | — | — | Apache-2.0 | — |
| 52 | epaextra_002 | 0 | 0 | 0 | 1 | — | EPA PD推定* | 0框负例 |
| 53 | epaextra_004 | 0 | 0 | 0 | — | — | EPA PD推定* | 0框负例 |
| 54 | epaextra_007 | 0 | 0 | 0 | — | — | EPA PD推定* | 0框负例 |
| 55 | epaextra_011 | 0 | 0 | 0 | — | — | EPA PD推定* | 0框负例 |
| 56 | extkimi_010 | 0 | 0 | 0 | — | — | EPA PD推定* | 0框负例 |

## 四、许可备注（数据来源 / 使用边界）

许可结论沿用 `reports/fusion/license_audit_r785_r788.json`（r785 全部 71 张逐项来源审计；本 56 张按 `sample_id` 56/56 匹配，未新增联网核查、不是法律意见）。

- **confirmed-open-license：41 张**（CC BY 2.0/4.0、CC BY-SA 3.0/4.0、CC0、Public domain、Apache-2.0；外部再分发前仍须逐项署名/许可证链接/改动标注/ShareAlike/Apache NOTICE/PD 依据复核）。
- **EPA 联邦 PD 推定（仅内部，未取得逐项许可）：10 张** — extkimi_001、extkimi_009、extkimi_010、epa_chemicals_above_utensils、epa_mercury_jars_above_sink、epa_big_piney_mercury_spill、epaextra_002、epaextra_004、epaextra_007、epaextra_011。
- **CDC/ATSDR 联邦 PD 推定（仅内部）：3 张** — extkimi_003、extkimi_004、extkimi_005。
- **Commons `No restrictions`（待复核，仅内部）：2 张** — commons_099、commons_100。
- 逐页：Sheet 1 = 9 开放 + 2 待复核；Sheet 2 = 11 开放；Sheet 3 = 11 开放；Sheet 4 = 7 开放 + 2 EPA推定 + 3 CDC推定；Sheet 5 = 3 开放 + 8 EPA推定。

**使用边界（沿用 r788 决定 + 本次任务要求）：**

- 整套 56 张：**external acceptance / 公开再分发 = NO**；只做内部研究的人工确认。
- 用户确认后，也只能作为**独立 bbox GT（用户确认版）**用于内部 bbox 评估；**不等于版权许可，不等于验收通过，不代表模型指标**；未另行授权不得用于训练/调参（AI 预标 + 用户确认可以，但用户确认前绝不可当 GT）。
- 若要把其中 confirmed-open 的 41 张用于对外发布，需另做署名/许可证/ShareAlike/Apache NOTICE/PD 依据的 release 复核（见 r788）。
- 姓名/人员/场所可见的图片：仅内部确认；不得暗示来源机构或当事人背书。
- 本次产物只写 `reports/fusion/resident_optimizer/data_license/`：`confirm_sheets/confirm56_sheet_{1..5}.jpg`、`confirm_sheets/confirm56_sheet_map_r806.json`、`confirm_sheets/make_confirm56_sheets_r806.py`、本 md；未 commit。

## 五、建议重点确认（按优先级）

1. **0 框负例（14 张）** — 请看是否确实没有 container / heat_source；其中 risk_136、risk_154、epaextra_002 带 uncertain。  risk_124、risk_136、risk_154、risk_163、extkimi_001、extkimi_003、extkimi_004、extkimi_005、extkimi_009、epaextra_002、epaextra_004、epaextra_007、epaextra_011、extkimi_010
2. **uncertain>0 的图（31 张 / 40 条）** — 预标者自己标注“拿不准”（图上只标 `unc n`，不画框）。明细见文末附录。
3. **低置信框（conf<0.70，57 框 / 16 张）** — 只是 AI 自评偏低，不等于错；优先看：commons_108（1/20）、commons_115（1/7）、commons_334（1/3）、commons_141（8/8）、commons_321（6/10）、commons_095（7/24）、commons_324（2/5）、commons_353（2/8）、commons_355（1/5）、commons_356（7/10）、commons_357（4/5）、risk_111（3/21）、commons_170（1/2）、risk_164（10/11）、risk_210（1/2）、commons_293（2/81）。
4. **密集图（≥20 框，7 张）** — 看整体覆盖是否合理、有没有整片漏框/把非容器当容器；不要求逐框。risk_057（40）、commons_245（39）、commons_108（20）、commons_095（24）、risk_111（21）、labshield_164_head（25）、commons_293（81）。
5. **带热源（H×1）的 4 张图** — risk_074（#05，Sheet 1）、commons_115（#15，Sheet 2）、commons_331（#17，Sheet 2）、commons_177（#35，Sheet 4）。请沿线确认蓝框是否把热源装置框对（4 张 heat 图合计 4 框）。

## 六、用户怎么回（任一格式都行）

直接回微信即可，**提到“哪张/哪页可以”就算确认那部分；没提到的不默认通过**。示例：

- **全部可以** → 56 张全按“用户确认 bbox GT（r806）”记录（仍注明：Kimi 预标 + 用户确认，不是人手画框）。
- **按页**：`第1、2、3、5张可以；第4张 risk_164 有问题：C7 框多了`（“第N张”= sheet 1–5，不是 # 序号；也可以说 Sheet N）。
- **按图**：`#24 commons_324 可以`；`#12 commons_245 有问题：左下角漏了 2 瓶；C5 框多了`。最好带 `sample_id`（或 #NN）；问题用 `C#/H#` 编号或位置（左上/中间/右下…）描述都可以。
- **按类别**：`有框的都可以；0框负例里 extkimi_004 不对，地上的塑料桶应算 container`。
- **要放大**：`commons_293 看不清，先别的可以` 或 `密集的先跳过` → 保持未确认，可另出局部放大图。
- 只回“可以”的部分，只确认那部分；有问题的样本保持未确认，待修订后再确认。

**收到回复后的归档建议（本次未执行，留给 Lead）：** 记录用户原话+时间；把用户明确“可以”的范围写成 `user_confirmed_bbox_gt_r806` 并在 JSON 里逐 sample 标 `review_status=user_confirmed / flagged / pending`；flagged 的样本按用户描述定位改框后再次确认；**在用户回复前，状态保持 `AI_preannotation_pending_user_confirmation`，不得在报告/评测里称 GT。**

## 七、产物与复现

| 文件 | 内容 |
|---|---|
| `confirm_sheets/confirm56_sheet_1.jpg` | Sheet 1：# 01–#11，11 张 / 71 框；2400×3220 px |
| `confirm_sheets/confirm56_sheet_2.jpg` | Sheet 2：# 12–#22，11 张 / 115 框；2400×3220 px |
| `confirm_sheets/confirm56_sheet_3.jpg` | Sheet 3：# 23–#33，11 张 / 85 框；2400×3220 px |
| `confirm_sheets/confirm56_sheet_4.jpg` | Sheet 4：# 34–#45，12 张 / 42 框；2400×2980 px |
| `confirm_sheets/confirm56_sheet_5.jpg` | Sheet 5：# 46–#56，11 张 / 130 框；2400×3220 px |
| `confirm_sheets/confirm56_sheet_map_r806.json` | 56 张逐项：idx / sheet / row / col / wide / 框数 / C× / H× / unc / 低置信 / 许可类别 / dense 标法 |
| `confirm_sheets/make_confirm56_sheets_r806.py` | 生成脚本（读 merged JSON + license audit + 原图，重跑可复现全部 5 张 JPG、map JSON、本 md） |
| `confirm56_sheets_r806.md` | 本说明 |

复现（在项目根目录）：

```powershell
& 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe' -X utf8 `
  reports/fusion/resident_optimizer/data_license/confirm_sheets/make_confirm56_sheets_r806.py
```

数据一致性自检（脚本内断言）：56 个 sample_id 不重不漏；宽格 4 张 = risk_057 / commons_245 / commons_095 / commons_293；框数合计 443 = 439 container + 4 heat_source；license audit 56/56 匹配。

## 八、局限

- **叠图是 GT 预览，不是预测**：不含任何模型输出/置信度可视化，不能用来算 mAP，也不代表模型好坏。
- 密集图（尤其 commons_293 81 框、risk_057 40 框、commons_245 39 框、commons_095 24 框、labshield_164_head 25 框）在手机上只能看“大概框位/整片漏没漏”；逐框边界请用原图或要局部放大图。
- `uncertain` 是预标者自注（40 条 / 31 张），**不是额外框**；图上只标条数，位置/原因见文末附录和 merged JSON 的 `uncertain[]`。`低置信` 是框的 confidence<0.70，纯 AI 自评，仅供优先看。
- 原图分辨率/比例不一（300×255 到 3024×4032，竖图多留黑边），统一按每格宽高缩放；不是原尺寸拼图。
- 本 md 中的许可为沿用 r788 审计的摘要，不是法律意见；外发前需按 r788 的 release 清单另行处理。

## 附：uncertain 明细（40 条 / 31 张图；AI 自注英文原文）

图上只标 `unc n`，不额外画框；下表 `#` 与 sheet 对应。`approx_xyxy` 为原图像素坐标，详见 merged JSON。

- **#01 risk_057（Sheet 1，unc 2）**：Partly occluded small bottle at left edge of right upper shelf; boundary and independence unclear.；Possible additional small bottle in crowded middle-shelf front row; overlaps larger vessels.
- **#04 risk_068（Sheet 1，unc 1）**：Occluded amber vessel behind the foreground containers; only part of body is visible.
- **#07 risk_104（Sheet 1，unc 1）**：Additional narrow transparent glassware near the rack is difficult to separate at 300x255 resolution.
- **#10 commons_099（Sheet 1，unc 1）**：Partly occluded metal vessel beside the person may be separate from the front central vessel.
- **#11 commons_100（Sheet 1，unc 1）**：Small cup-like vessels in the rack may be containers, but low contrast and apparatus integration make boundaries unclear.
- **#12 commons_245（Sheet 2，unc 3）**：Several dense rows of very small bottles on the left-rear wall cannot be reliably separated at this resolution.；Dense central shelves contain many additional tiny bottles with overlapping outlines.；Many additional small bottles on right-rear shelves need higher-resolution or overlay-assisted separation.
- **#14 commons_109（Sheet 2，unc 1）**：Additional lower-left glassware overlaps stands and the person's coat; exact vessel boundaries unclear.
- **#15 commons_115（Sheet 2，unc 1）**：Historic photograph makes exact heater type and operating state unclear; possible active heating inferred only from apparatus and hand on control.
- **#16 commons_308（Sheet 2，unc 1）**：Long graduated tube with stopcock appears to be a burette; left out of positive container boxes pending class interpretation.
- **#18 commons_334（Sheet 2，unc 1）**：Vertical graduated tube resembles a burette; excluded from positive container boxes pending class interpretation.
- **#19 commons_335（Sheet 2，unc 1）**：Small blue object behind flexible duct may be a cup or bottle, but is heavily occluded.
- **#20 commons_141（Sheet 2，unc 2）**：Tiny rear-bench object may be another bottle but resolution is insufficient.；Foreground yellow objects may be bottles or non-vessel desk accessories; not positively boxed.
- **#22 commons_321（Sheet 2，unc 1）**：Several tiny overlapping glass objects in the left-central hood cluster cannot be separated reliably at source resolution.
- **#23 commons_095（Sheet 3，unc 3）**：Rear cabinet holds many tiny bottle-like objects; resolution and contrast insufficient for individual boxes.；Crowded right-bench glassware overlaps apparatus and tubing; unclear which items are standalone vessels.；Narrow glass object may be a condenser/instrument component rather than a standalone container.
- **#24 commons_324（Sheet 3，unc 1）**：Tiny white object at lower left may be a cap or cup rather than a standalone vessel.
- **#25 commons_353（Sheet 3，unc 1）**：Glass-like objects deep inside wall cabinet are too occluded and low-resolution for individual boxes.
- **#26 commons_355（Sheet 3，unc 1）**：Tiny vial-like objects behind instruments may be consumables in a rack; not positively boxed.
- **#27 commons_356（Sheet 3，unc 1）**：Tilted glass part attached to red hose may be a funnel or adapter rather than a standalone container.
- **#29 risk_110（Sheet 3，unc 1）**：Glass contours behind the receiving beaker overlap the cylinder and hand; may be part of the same vessel or another container.
- **#30 risk_111（Sheet 3，unc 1）**：Large foreground glass apparatus is cropped and may be a funnel/condenser assembly rather than a standalone vessel; excluded.
- **#32 risk_136（Sheet 3，unc 1）**：Tiny rack on central bench may contain test tubes, but individual vessels cannot be reliably separated at this resolution.
- **#33 commons_167（Sheet 3，unc 1）**：Small transparent objects near right hand may be vials or dishes; occlusion prevents reliable separation.
- **#34 commons_170（Sheet 4，unc 1）**：Narrow glass objects at rear left may be test tubes in a rack; too small and occluded to box individually.
- **#35 commons_177（Sheet 4，unc 1）**：Blue rack contains multiple small capped tubes; individual tube boundaries are not reliable at this resolution.
- **#36 risk_154（Sheet 4，unc 1）**：Small transparent object in raised gloved hand may be a vial or microscope-slide/liquid-handling consumable; identity unclear.
- **#38 risk_164（Sheet 4，unc 1）**：Small rack appears to contain several tiny vials; individual outlines are too blurred for reliable boxes.
- **#39 risk_210（Sheet 4，unc 1）**：Narrow glass objects at rear left may be test tubes in a rack; too small and occluded to box individually.
- **#40 labshield_164_head（Sheet 4，unc 1）**：Possible small white vial partly hidden behind the front red-capped bottle.
- **#46 commons_293（Sheet 5，unc 4）**：Dense row of small occluded bottles behind cabinet glass; individual boundaries uncertain and not boxed separately.；Dense small-bottle row behind reflective glass; needs higher-resolution review.；Bottom-left shelf contains partly occluded bottles and non-container items; exact vessel boundaries uncertain.；Bottom-right row contains several bottles with glare and occlusion; only clearest lower row objects boxed.
- **#48 epa_mercury_jars_above_sink（Sheet 5，unc 1）**：Possible small narrow bottle behind the Glass Plus spray; heavy occlusion prevents a confident vessel outline.
- **#52 epaextra_002（Sheet 5，unc 1）**：Distant storage shelves may contain small bottles, but resolution, orientation and occlusion prevent reliable individual vessel boxes.

---

状态：`AI_preannotation_pending_user_confirmation` · 待用户确认 · r806 · 2026-12-20
