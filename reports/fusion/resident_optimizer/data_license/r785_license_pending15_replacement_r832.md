# r785 待清理许可 15 张 · 逐样本清单与替换建议（r832）

> 生成：2026-12-21T07:24:46+08:00（+08:00）· `data-license` 常驻 r832。补 r831 的粗分类；不改 r831 文件，不改 r785/r786/r788/r806 主线产物，不 commit。
> 结论沿用 r788：整组 71 张对外验收/公开再分发 **NO**；下列 15 张仅内部，对外前须逐项确认或替换。本文属许可/provenance 整理，不是法律意见。

## 1. 15 张逐样本清单（按 r806 叠图 #NN 排序，便于对照 5 张 sheet）

| r806 # (Sheet) | sample_id | 待清理由 | manifest 记录许可 | r785 风险角色 | r806 预标框 | fresh60 替换候选 |
|---:|---|---|---|---|---:|---|
| #10 (S1) | `commons_099` | Commons No restrictions，待复核 | `No restrictions`（无 URL） | 阴性 no | 5 | 候选 fresh_047（备 fresh_044） |
| #11 (S1) | `commons_100` | Commons No restrictions，待复核 | `No restrictions`（无 URL） | 阴性 no | 4 | 候选 fresh_043（备 fresh_045） |
| #41 (S4) | `extkimi_001` | EPA 联邦 PD 推定，无逐项明示 | EPA provisional（逐项待核） | partial · spill_or_obstruction | 0 | 无 → 新采集 |
| #42 (S4) | `extkimi_003` | CDC/ATSDR 联邦 PD 推定，无逐项明示 | `Public domain (CDC/ATSDR)` | 阴性 no | 0 | 无 → 新采集 |
| #43 (S4) | `extkimi_004` | CDC/ATSDR 联邦 PD 推定，无逐项明示 | `Public domain (CDC/ATSDR)` | 阴性 no | 0 | 无 → 新采集 |
| #44 (S4) | `extkimi_005` | CDC/ATSDR 联邦 PD 推定，无逐项明示 | `Public domain (CDC/ATSDR)` | 阴性 no | 0 | 无 → 新采集 |
| #45 (S4) | `extkimi_009` | EPA 联邦 PD 推定，无逐项明示 | EPA provisional（逐项待核） | yes · packaging_damage | 0 | 无 → 新采集 |
| #47 (S5) | `epa_chemicals_above_utensils` | EPA 联邦 PD 推定，无逐项明示 | EPA “unless otherwise specified” | 阴性 no | 14 | 候选 fresh_023（备 fresh_040） |
| #48 (S5) | `epa_mercury_jars_above_sink` | EPA 联邦 PD 推定，无逐项明示 | EPA “unless otherwise specified” | 阴性 no | 8 | 候选 fresh_040（备 fresh_005） |
| #50 (S5) | `epa_big_piney_mercury_spill` | EPA 联邦 PD 推定，无逐项明示 | EPA “unless otherwise specified” | partial · spill_or_obstruction | 7 | 无 → 新采集 |
| #52 (S5) | `epaextra_002` | EPA 联邦 PD 推定，无逐项明示 | EPA PD 推定 provisional | partial · packaging_damage | 0 | 无 → 新采集 |
| #53 (S5) | `epaextra_004` | EPA 联邦 PD 推定，无逐项明示 | EPA PD 推定 provisional | partial · spill_or_obstruction | 0 | 无 → 新采集 |
| #54 (S5) | `epaextra_007` | EPA 联邦 PD 推定，无逐项明示 | EPA PD 推定 provisional | partial · spill_or_obstruction | 0 | 无 → 新采集 |
| #55 (S5) | `epaextra_011` | EPA 联邦 PD 推定，无逐项明示 | EPA PD 推定 provisional | partial · spill_or_obstruction | 0 | 无 → 新采集 |
| #56 (S5) | `extkimi_010` | EPA 联邦 PD 推定，无逐项明示 | EPA provisional（逐项待核） | partial · packaging_damage | 0 | 无 → 新采集 |

- 待清理由三类：**EPA 联邦 PD 推定 10**（`extkimi_001/009/010`、`epaextra_002/004/007/011`、`epa_chemicals_above_utensils`、`epa_mercury_jars_above_sink`、`epa_big_piney_mercury_spill`）；**CDC/ATSDR 推定 3**（`extkimi_003/004/005`，汞清理视频 15:10/15:30/16:10 帧）；**Commons `No restrictions` 2**（`commons_099`、`commons_100`，Dow/DPLA 实验室人员照）。
- 完整原始 license 字符串、license_url、source_url、attribution、sha256、provenance_basis 见同目录 `r785_license_pending15_r832.csv` / `.json`；状态/框数逐项与 r785 manifest、r788 audit、r786 merged、r806 map 对齐（脚本断言）。
- r806 叠图里这 15 张全部落在待确认 56 张中：`commons_099` #10、`commons_100` #11、`extkimi_001` #41、`extkimi_003` #42、`extkimi_004` #43、`extkimi_005` #44、`extkimi_009` #45、`epa_chemicals_above_utensils` #47、`epa_mercury_jars_above_sink` #48、`epa_big_piney_mercury_spill` #50、`epaextra_002` #52、`epaextra_004` #53、`epaextra_007` #54、`epaextra_011` #55、`extkimi_010` #56。叠图仍是 AI 预标、未确认，不是 GT。

## 2. 替换建议：fresh60 只能顶上 4 张的“宽泛场景”，其余 11 张无同类

fresh60 = `data/real_ehs_fresh_test_r801/` 60 张（r806 落盘）：CC BY-SA 30 / CC BY 22 / CC0 5 / Public domain 3；query_group container 52 / heat_source 8；**未标注、未确认，不是 blind benchmark**。r832 复核 60/60 文件 SHA256、bytes 与 manifest 一致，60 唯一 SHA/标题/页；与 r785 的 71 个 SHA 交集 0。

| 待替换 sample | 原内容（r788 title） | fresh60 候选（显式 CC/PD，仅场景层） |
|---|---|---|
| `commons_099` | Dow 农研实验室化学师工作照 | **fresh_047**（CC BY 2.0，技师放试管）；备 fresh_044（CC BY 2.0） |
| `commons_100` | 同上（另一张） | **fresh_043**（Public domain，美空军技师放试管）；备 fresh_045（CC BY 2.0） |
| `epa_chemicals_above_utensils` | 学校实验室柜中化学品放在餐具上方 | **fresh_023**（CC BY-SA 3.0，实验台上方成排试剂瓶）；备 fresh_040（CC BY-SA 3.0，瓶罐柜） |
| `epa_mercury_jars_above_sink` | 水槽上方柜中的汞罐 | **fresh_040**（CC BY-SA 3.0，满柜瓶罐）；备 fresh_005（CC BY 4.0，带水槽的器皿台） |

- 以上是看过 r806 三张 selected contact sheets（fresh_001–060）后的**同宽泛场景候选**，不是等价替换：例如 fresh_023/040 没有餐具、食物或汞罐，也没有人。
- **不得直接顶替并沿用原标签**：fresh60 还未标框、未做风险标注；候选也许本身是 reagent_management 阳性。必须先按预注册协议独立标框+风险判读+用户确认，另起新版本 manifest；冻结的 r785 不改。
- fresh_040 是两个 EPA 存储场景的共用候选，实际最多只能顶一个；若两处都要换，至少再补采 1 张明确许可的瓶罐柜图。

### 没有 fresh60 可替代的 11 张（需新采集明确许可图或拿到书面确认）

| 角色 | sample | 为什么 fresh60 不行 |
|---|---|---|
| spill 阳性 5 | `extkimi_001`(partial)、`epaextra_004/007/011`(partial)、`epa_big_piney_mercury_spill`(partial) | fresh60 是容器/热源检索池；三张 contact sheets 未见汞珠/汞泄漏/溢洒现场，无法提供 spill 阳性 GT |
| packaging_damage 阳性 3 | `extkimi_009`(yes)、`extkimi_010`(partial)、`epaextra_002`(partial) | 未见破损温度计、碎瓶/破损包装场景 |
| 阴性 3 | `extkimi_003/004/005`（CDC 汞清理视频帧） | 无汞清理/处置场景；只能当普通阴性但会丢场景多样性 |

新采集建议：只用明确 CC0 / CC BY / CC BY-SA / 页面有具体 PD 依据 / 明确 Apache 的图；逐张保存 title、page、artist、license、license_url、sha256；针对 `mercury spill`、`elemental mercury beads`、`broken thermometer`、`broken laboratory glassware/beaker/bottle`、`spill cleanup kit` 补采并排除所有已有 sha。或向 EPA/CDC 逐项取得书面复用确认；No-restrictions 两张向上传者/DPLA 复核依据。

## 3. 若只拿“明确开放” 56 张做对外候选：必须公开的覆盖缺口

r788 把 56 张列为 confirmed-open-license（仍需逐项署名/许可证链接/改动标注/ShareAlike/Apache NOTICE/12 张泛 PD 的逐页依据复核），15 张 pending。仅做算术看剔除 15 张的后果（**不是建议悄悄删**）：

| 指标 | 全 71 | 明确开放 56 | 待清理 15 | 剔除后保留比例 |
|---|---:|---:|---:|---:|
| 图数 | 71 | 56 | 15 | — |
| 阳性 yes+partial | 31 | 23 | 8 | 23/31 = 74.2% |
| 阴性 no | 40 | 33 | 7 | 33/40 = 82.5% |
| 试剂管理 `reagent_management` | 18 | 18 | 0 | 18/18 = 100.0% |
| 易燃物近热源 `flammable_near_heat` | 3 | 3 | 0 | 3/3 = 100.0% |
| 溢洒/阻塞 `spill_or_obstruction` | 6 | 1 | 5 | 1/6 = 16.7% |
| 包装破损 `packaging_damage` | 5 | 2 | 3 | 2/5 = 40.0% |

- 分母是 yes+partial 多标签计数（`commons_317` 同时是 flammable_near_heat + reagent_management，故类型合计 32 > 阳性 31）。
- **关键缺口**：剔除 15 张后，spill 阳性只剩 **1/6**（唯一 `labshield_164_head`，Apache-2.0），packaging 阳性只剩 **2/5**（`labshield_082_head`、`labshield_055_head`，均 Apache-2.0），且全部集中在同一 LabShield 来源。Risk recall 的分母从 31 变 23，而待清的 15 张里含 8 个阳性（其中 7 个 partial）；**不能把 56 张子集上的数字与 71 张原数字混比，也不能据删后结果宣称漏报 <10%/达标**。spill/packaging 的对外评测在补齐前基本没有覆盖。
- bbox 确认叠图：56 张/443 框 = container 439 + heat_source 4；其中 pending 15 张贡献 38 个 container 框（`commons_099` 5、`commons_100` 4、`epa_chemicals_above_utensils` 14、`epa_mercury_jars_above_sink` 8、`epa_big_piney_mercury_spill` 7；其余 10 张 0 框，heat 0）。若只看明确开放 41 张 → 405 框（container 401 + heat_source 4），4 张 0 框负例；这只说明可用子集，不等于新 GT 或验收。
- 15 张里 10 张 0 框：`extkimi_001/003/004/005/009/010`、`epaextra_002/004/007/011`；其余有框数量见上表。

## 4. 本轮复核与下一步

- fresh60：r806 文件完整（60 jpg），manifest `n=60`，SHA/bytes 全对，与 r785 无交集；仍 **unlabelled / NOT gold / NOT blind**。
- confirm56：5 张 JPG 存在且映射 56 唯一 sample，逐图框数/类别/uncertain 与 r786 merged 全一致（443=439+4；14 张 0 框；40 uncertain 条）——与 r806 报告一致，仍待用户确认。
- 许可：r788 audit 71 行分类 56/10/3/2 复核一致，15 个 pending id 与 r785 manifest 的 license/sha 全一致，且全部在 confirm56 map 中。
- 下一步（data-license）：a) 等用户对 56 张叠图的确认，不把它写成 GT；b) 若主线要对外清洁集，先补采 spill/packaging/cleanup 的明确许可图（约 11 张缺口，其中 8 张阳性），或拿到 EPA/CDC 书面确认；c) 对 fresh60 的 4 个场景候选重新标框+风险判读。
- 复现：`python reports/fusion/resident_optimizer/data_license/license_replacement_r832.py`（只读输入，写本目录 3 个 r832 文件）。未改共享代码/主线文件；未 commit。
