# 最终复盘草稿 I：数据、数据集、标签与评测资产完整台账

> 并行草稿 I（retro-draft-i）｜只写本文件，未改代码、未 commit、未删数据。
> 口径截止：2026-12-22 00:xx（Asia/Shanghai）。脱敏：不写 key/cookie/学号/姓名/用户名/内网地址。
> 每个数字都来自下列证据文件的原文，未做推算；原文没有的写「未见」。证据路径相对项目根，行号是引用时的定位。

## 0. 一页结论

1. **本台账逐项列 23 条，去重后约 13 个图池 + 2 个经验/知识库语料。** 其中能同时满足「独立、未参与调参、人工金标」三者的事件级/样本级测试集：**0 个**。有用户确认过的 bbox 只有 pilot15；有用户逐条裁决的风险标签只有 r785 的一部分；有开放许可且划分独立的只有 ChemEq25（且只是 25 类器材检测，不是风险识别）。
2. **bbox 主口径是 GT v2**：56 图 / 856 框（container 852 + heat 4）。标签是 AI 多模型共识，`human_confirmed=false`、`not_gold=true`；最佳融合（含 Kimi）AP50 **.3984**（TP 446/852，preds 1424）。旧 GT v1 的 439 container 对应 .4674 **已作废**，不能和 .3984 拼成「涨跌曲线」，两者不是同一把尺。
3. **风险主口径是 r785 回溯**：71 张 = 31 阳性（yes 4 + partial 27）+ 40 阴性；标签 = 42 条 AI 三模型共识 + 29 条用户逐条裁决，`human_double_annotated=false`、`acceptance_ready=false`。gated zoom 漏报 **2/31 = 6.45%**，Wilson 95% CI [1.79%, 20.72%]，**不能写成「漏报<10% 达标」**。
4. **最重的数据债务**：① 没有独立金标测试集，且已没有未触碰池；② GT v2 仍是 AI 共识、与被评模型共享家族，还是按审计挑出的 4 张 dense 图重标，循环性未解；③ `data/benchmark56` 仍装旧 GT v1、应用内评测按旧尺跑；其 `licenses.json` 多列 LabShield 3、漏 CDC/ATSDR 3，截至 r898 仍未合入；④ fresh60 与 fresh60b 都无 gold、都已被使用，fresh60b 还被用来调了 gate v3；⑤ blind_v1 的 11 个 TP 里 9 个来自 focused 旁路，冻结 FAIL 42.11% 不可继承；blind_v2 147 张仍是人工 0 行、授权 pending、`freeze_eligible=false` 的临时标签。

## 1. 读表规则

- **gold**：人工/用户逐条确认并冻结的金标。**独立**：未参与调参、之前没被看过的 test。两列分开写，不互相替代。
- 标签来源四档：**人工/用户确认**、**用户裁决**、**AI 共识/模型预标**、**未见**。
- 同一批图的派生切分不算新数据：clean52 + dense4 = 56；pilot15 是 r785 子集（15/71）；benchmark56 / benchmark_risk 是打包副本。**不要把 n 相加当「总样本量」。**
- 报分数必须带「尺子名 + n + 分母/TP + in-sample/回溯 + 是否独立」五件套；本表「对应分数与正确口径」列即按此写。

## 2. 总台账

### 2.1 风险 / 分类标签资产（人类判断型）

| 资产 | n / 规模 | 标签怎么来 | 是否 gold | 是否独立 / 调参污染 | 许可 / 发布 | 对应分数与正确口径 | 证据 |
|---|---|---|---|---|---|---|---|
| **84 样本 web 标注集**（dev 41 / test 43） | 84 图；6 类单标签；normal 48；49 合成 + 35 实拍（Pexels）；易混淆 20（dev 12/test 8） | 人工标注（课程数据集，作者自标）；v1 为可用版本 | 有标注但非外部独立金标 | 设计上 test 留出（分层、种子 20261023）；实际被多轮评测/经验包消融反复使用，**已不能称盲测** | Pexels License + 文生图；无对外发布包 | 43 张 test 上的一个多 Agent 配置：Macro F1 .3276、Micro F1 .3871、条件召回 .3333（6/18）、样本漏报 .6667（12/18）、正常 FPR .2000（5/25）；轻量先验 test acc .395、macro-F1 .218（多数类基线 .581）；**别混用** | `docs/DATASET_CARD.md` L38-61、L221-249；`docs/EVALUATION_PROTOCOL.md` L112-149；`docs/知识库与轻量训练说明.md` L22-34 |
| **risk r785 / risk71**（`real_ehs_independent_holdout_r785`） | 71 图；31 阳性（yes 4 + partial 27）+ 40 阴；类型支撑 32（1 条多标签 `commons_317`）；reagent 18、spill 6、packaging 5、flammable 3；food/container_bulging 0、PPE 豁免 | **42 条 AI 三模型共识（r769）+ 29 条用户逐条裁决**（r773 5、r777 6、r781 8、r783 10） | **否**：`human_double_annotated=false`、`acceptance_ready=false` | **回溯设计集**：参与过 prompt/zoom 设计；holdout 血统，禁止训练/微调/调阈值 | 明确开放 56 + 待核实 15（EPA 10 + CDC/ATSDR 3 + No restrictions 2）；整组许可侧仍 NO | gated zoom 2/31=6.45%；union 3/31=9.68%；v3.1 4/31=12.9%；v2 12/31=38.7%；auto 层 10/10 阳性、auto FP 0/40；any-tile FP 15/40=37.5%、gated 13/40=32.5%；**n=31，1 张=3.2pp** | `reports/fusion/qa/BENCHMARK_RISK_r887.md` L26-48、L83-102；`reports/fusion/qa/METRICS_WEAK_r894.md` R1/R2 |
| **benchmark_risk_r785 包** | 71 图 / 75 文件 / 8,755,991 B（约 8.35 MiB） | 同上；只是 r785 原字节打包 | 否（README 写 not gold / non-acceptance） | 同上；in-app risk71 即此包 | `licenses.json` needs_verification 与 canonical 15 一致；仍缺署名/许可链接 | 只做模型评测与版本回归；不是新数据、不是验收 | `reports/fusion/qa/BENCHMARK_RISK_r887.md` L3-6、L47-48、L61-79；`.../data_license/benchmark_pack_license_audit_r894.md` L6-11 |
| **blind_v1**（`real_ehs_blind_v1`） | 19 图，全正例：reagent 14、flammable 5；每类 3~5 正例 | 来源通报逐图整理的冻结评测标签；**未见双人标注 / 用户逐条确认 / 仲裁记录** | 否（非人工双标金标） | 是：冻结后只跑一次；**已消费、不得重跑/调参** | 来源为高校公开通报，未见开放许可；未发布 | TP11 / FP5 / FN8；漏报 42.11%（8/19）、条件召回 57.89%、Macro F1 .7333（95% CI .451–.900）、Micro F1 .629、弃权 26.32%、告警率 68.42%；均 63.37s/样本、4.16 次模型调用、0 次工具调用 | `reports/risk_parallel/real_ehs_blind_v1/metrics.md` L5-35；`reports/fusion/architecture_radical_options.md` L31-33；`.../data_license/DATA_GT_LEDGER_r887.md` L10 |
| **blind_v2**（`real_ehs_blind_v2_candidates`） | 177 唯一图 → 147 候选（排除 30：非问题 19、整改后 7、人工近重复 4）；初筛 yes 125 / partial 21 / no 1 | 第一自动标 + 第二自动标 + Kimi 第三方 105 条；人工裁决 **0 行** | **否**：`is_gold=false`、`blind_metric_eligible=false` | 否：未冻结、未运行；第二标注锁定前看过第一轮聚合统计，独立性受限 | **147 全部 `pending_permission`**，`freeze_eligible=false` | 临时口径 yes 89 / partial 36 / no 22；三分类完全一致 42/147=28.6%，二分类 79/147=53.7%，分歧 105，硬分歧 25；**不报准确率** | `reports/real_ehs_blind_v2_candidates/REPORT.md` L9-13、L58-70；`.../real_ehs_blind_v2_adjudication/agreement_report.md`；`provisional_labels_summary.json`；`README_人工复核说明.md` L3、L33-37 |
| **normal30** | 30 张正常图 | 用户确认正常（clean_real_normal） | 用户确认 | 非盲 dev；做过探针/调参 | 未见单独许可清单 | 探针 FPR 13.33%（4/30）；**非独立、非验收** | `reports/fusion/acceptance_gap_register.md` 验收线表；`reports/fusion/a4_normal30_independent_probe.md` L204 |
| **real_ehs_curated** | 45 张真实 EHS dev 图 | 真实 EHS 池；A3 用户微信单标场景计数 | 场景计数是用户单标，不是完整 bbox GT | 非盲 dev | 来源为公开通报，许可未敞口 | 只做计数粗评；不作 mAP、不作验收 | `reports/fusion/a3_labeling_schema.md` L4；`reports/fusion/a3_reconciled_eval_r741.md`；`reports/fusion/POST_RELEASE_1218NOON.md` L263 |
| **real_ehs_upc_2025** | 21 张真实 EHS 参考图 | 历史真实 EHS 参考池；细标签未见 | 未见 | 非独立；用于 blind_v2 去重参照 | 未见独立许可清单 | 无独立分数；不作验收 | `reports/real_ehs_blind_v2_candidates/REPORT.md` L67；`docs/real_ehs_blind_v2_protocol.md` L229 |
| **A3 45 图人工场景计数** | 45 图；37 个数值行；容器 GT **240**（26 正图 / 11 零 GT 图）；热源 GT 10；7 行 ≈ 近似 | 用户微信单标（`user_wechat` / `approx_user_wechat`） | 用户确认的**计数标签**，非 bbox 金标 | 非盲 dev；曾被用于判断 A3 路线，非独立 | — | 只算场景计数（TP=min(pred,gt)），不是 IoU/mAP；旧 GT241 作废，不得混用 | `reports/fusion/alternative_architectures_tests_summary.md` L7-15；`reports/fusion/a3_reconciled_eval_r741.md` |
| **外部公开池 471** | 471 图：346 正常 / 84 事故弱标 / 41 非实验室剔除；346 中 247 进先验训练、99 留出 | 关键词/分类初筛 + 抽查；事故类仅弱标、未确认 | 否 | 仅先验训练与 FP 压力测试；**不并入 84 的 dev/test** | Wikimedia Commons：PD / CC BY / CC BY-SA，逐张记录 | 99 留出正常图先验误报 0.000；40 张完整流水线 FPR 0/40；**84 事故类抽查多为非实验室场景，不能当危险正例** | `docs/知识库与轻量训练说明.md` L88-117 |

### 2.2 bbox 标注资产（56 张主战场与 pilot）

| 资产 | n / 规模 | 标签怎么来 | 是否 gold | 是否独立 / 调参污染 | 许可 / 发布 | 对应分数与正确口径 | 证据 |
|---|---|---|---|---|---|---|---|
| **pilot15 bbox GT**（r785 bbox pilot） | 15 图 / 94 框（container 71 + heat 23） | Kimi 预标 + Lead 叠图 + **用户确认**（原话「bbox可以」） | **用户确认过该子集**，但已用于挑融合权重 → 只能探索 | **in-sample**：同集约 74,637 次搜索（r836） | 许可见 r832（r785 子集）；未见单独清单 | 含 Kimi 最佳 **.8451**（TP 63/71，preds 252）；无 Kimi .7918 / 搜索上界 .7951；LOO 去 Kimi .7224；配方直搬 56 仅 .3980。**只算 container AP，heat 不进 AP** | `.../data_license/DATA_GT_LEDGER_r887.md` L18-19；`reports/fusion/qa/METRICS_WEAK_r894.md` B4；`reports/fusion/qa/RETRO_DRAFT_C_PITFALLS_METRICS.md` L40-43 |
| **r786 旧 GT v1**（56 张） | 56 图 / **443 框 = container 439 + heat 4**；uncertain 40 条 | **Kimi AI 预标**（`AI_preannotation_pending_user_confirmation`） | **否**：`not_gold=true`、`human_confirmed=false` | in-sample；被约 24.5k 次搜索调过参 | 41 confirmed-open + 15 pending | 旧尺最佳 .4674（TP 255 / 439）；+3px .4852；Kimi-only .3157；v3 .3366；**旧值已作废，不可作对外主口径** | `.../data_license/DATA_GT_LEDGER_r887.md` L7、L20；`reports/fusion/qa/BENCHMARK56_PACK_r878.md` L27-35、L93-97；`gt_v2_r871.md` §1.1 |
| **GT v2**（r871，权威 56 主口径） | **56 图 / 856 框 = container 852 + heat 4**；4 张 dense 重标：commons_293 81→163、commons_245 39→280、commons_095 24→109、risk_164 11→16；52 张逐字节未变 | **AI 多模型共识**：HR 高分辨率基座 + 非 HR 流 ≥2 家族共识补 23 框 + 删 14 个旧框；旧对象保留 141/155；无人工验收 | **否**：`human_confirmed=false`、`not_gold=true` | **in-sample**；4 张按审计挑出；Kimi/DeepSeek/MiniMax 票源与被评模型共享 → 循环性 | 许可不变：41 open + 15 pending；GT v2 不改图 | 含 Kimi 最佳 **.3984**（TP 446/852，preds 1424）；无 Kimi 重搜 .3654、r817 .3390；Kimi-only .2732；v3-only .2167；+3px **.3032**；oracle 并集覆盖 563/852=**66.08%**（不是 AP 上限）；dense4 .2712 | `reports/fusion/bbox_methods_r871/gt_repair/gt_v2_r871.md` L6-14、L18-33、L63-87、L117-152；`DATA_GT_LEDGER_r887.md` L21-30 |
| **clean52** | 52 图 / 284 container GT | GT v2 去掉 4 张 dense 图；52 张 GT 未变 | 否（继承 AI GT） | **in-sample**；不是独立集 | 同上 | 含 Kimi **.6954**（TP 225/284）；noKimi 重搜 .6192；Kimi .5173；v3 .4794；**不是「修 GT 后提升」** | `gt_v2_r871.md` L10、L23；`METRICS_WEAK_r894.md` B5 |
| **dense4** | 4 图 / **568 container GT**（旧 GT 155）；95.8% 框 ≤40px | GT v2 的 4 张 dense（293/245/095/164），AI 共识重标 | 否 | in-sample；按审计挑出 | 同上 | 含 Kimi **.2712**（TP 221/568）；noKimi 重搜 **.3077**（TP 260）反超；yolo-world .3071；gdino .2950；qwen3-vl:8b .0042；旧 GT .0596 | `gt_v2_r871.md` L39-48；`METRICS_WEAK_r894.md` B6 |
| **benchmark56 打包**（`data/benchmark56`） | 56 图 / 60 文件 / 6,080,103 B；`benchmark.json` 仍装 r786 旧尺 443 框 | 复制 r786 旧 GT，不是 GT v2 | 否（`not_gold=true`、`human_confirmed=false`） | 同 r786；应用内默认先读此包 → 跑的是旧尺 | `licenses.json` 15 条待核实有误；`external_release_ready=false` | `src/model_benchmark_r878.py` 实测返回 **439 container** → 应用内 AP50 是旧尺；r898 尚未切换 GT v2 | `reports/fusion/qa/BENCHMARK56_PACK_r878.md` L15-35、L85-91；`.../data_license/gt_version_consistency_r898.md` L6-19；`benchmark_pack_license_audit_r894.md` L6-9 |
| **fresh60**（r801，`real_ehs_fresh_test_r801`） | 60 图；DS bbox 600 框、Kimi bbox 647 框；container 52 / heat 8 | **无 gold**；DS/Kimi 模型预标/预测 | **否** | **已被用**（07:32–10:28 预测、看结果、调 gate、改外扩参数）→ 只能叫已用探索池 | CC BY-SA 30 / CC BY 22 / CC0 5 / PD 3 | 仅互证：DS↔Kimi AP50 .4434/.4339；+4px 单向 .4917/.3666；DS union 阳性 29/60、Kimi 15/60；**不是准确率** | `.../data_license/fresh60_usage_ledger_r848.md` L6-30；`METRICS_WEAK_r894.md` B8/R5 |
| **fresh60b**（r853，`real_ehs_fresh_test_r853`） | 60 图；container 52 / heat 8；无 GT 框、无风险标签 | **无 gold**；DS v3.1/v3.2 union 40/60 是模型预测 | **否** | 已被用：12:17 预注册预测、12:25 gate v3 用其改了锚点词与 H2；**不再是 untouched** | CC BY-SA 32 / CC BY 11 / PD 10 / CC0 7；EXIF 已清（60/60 无 EXIF，20 张字节改但像素逐位一致） | union 阳性 40/60（reagent 22、heat 2、spill 14、packaging 35）；gated zoom 新增 0；zoom 同标 spill 1/14、packaging 2/35；**无 gold → 无召回/FP 数** | `.../data_license/fresh60b_usage_ledger_r866.md` L6-30；`fresh60b_r853.md` L10-21；`METRICS_WEAK_r894.md` R4 |

### 2.3 检测 / 训练池

| 资产 | n / 规模 | 标签怎么来 | 是否 gold | 是否独立 / 调参污染 | 许可 / 发布 | 对应分数与正确口径 | 证据 |
|---|---|---|---|---|---|---|---|
| **ChemEq25 v3 clean** | 4,517 图（train 3,179 / val 893 / test 445）；6,878 框；25 类化学器材 | 原数据集 bbox 标注；本项目清洗/统一转框 | 数据集标注，非本项目人工 | **是**：独立 test；跨 split SHA 精确重复 0；dHash≤5 近重复 49 张，剔除后 396 张 | **CC BY 4.0**（derived）；可对外但须署名 | test **mAP@50 .9859**、mAP@50-95 .6856、P .949、R .963；**只是 25 类器材，不是风险识别准确率**；真实 EHS 43 图探针（旧 GT241，未重算）容器 R 2.49%、热源 0/10 | `reports/chemeq25_v3/SUMMARY.md` L1-15；`reports/fusion/chemeq25_split_independence_audit.md` L8-16；`reports/fusion/data_scout_r743.md` L41-44 |
| **ChemEq25 nodup test** | 396 图 / 607 框 | 同 v3，dHash≤5 剔除后的 test | 同 | 同（只作评估/sanity，不当训练集） | CC BY 4.0（derived） | mAP@50 **.9863**（P .949 / R .962）；证明不是靠近重复刷分 | `reports/fusion/chemeq25_split_independence_audit.md` L11、L26-30 |
| **lab-yolo 旧训练池** | 清理前 178.04GB（逻辑）；删 161.35GB；D 盘实际空闲 53.5→172.6GB（**实际释放约 119.1GB**，硬链接共享）；保留约 16.8GB；加仓库 722.9MB 共实际约 119.8GB | 弱标 / 数据增强（非 GT） | 否 | 仅辅助预训练；不入 test；旧模型在用户确认 pilot 上 .03–.16 | — | 旧标签弱、不作 GT；保留 raw 9.67GB、v12/v13 clean 各 2.69GB、external/weights/expert 约 16.8GB | `reports/fusion/lab_yolo_cleanup_r786.md` L1-8 |

### 2.4 经验 / 知识库语料

| 资产 | n / 规模 | 标签怎么来 | 是否 gold | 是否独立 | 许可 / 发布 | 对应分数与正确口径 | 证据 |
|---|---|---|---|---|---|---|---|
| **experience 数据集**（`dataset/`） | `experience.json` 1；`experience_prompt.md` 1；`sft_dev.jsonl` 41；`eval_test.jsonl` 43（无 assistant）；`corrections.jsonl` 55（覆盖 25 个 sample_id） | dev 41 图 + memory/cases 55 条纠错（reviewer 全为 `auto_dev_loop`）+ rules 8 + inventory 5 + compat 8 类对 / 6 具名对；16 条教训、23 条硬负、5 组正向锚点 | 否：非真人复核（`auto_dev_loop`） | 经验包只从 dev 提炼（有 `check_no_leakage` + 反向 canary 测试）；**但 test43 被多轮实验反复评测** | 项目内部，未见对外许可 | 4 模型 × 8 变体：zero-shot .855 → ontology_only .890（+0.035，1.5 张）→ full .901（相对 ontology +.012，0.5 张）**在噪声内**；最佳变体 .919 是选择偏差；McNemar 全部 p>0.05 | `docs/DATASET_CARD.md` L24-46、L63-78、L117-128；`docs/EXPERIENCE_LADDER_REPORT.md` L18-49、L82-112 |
| **knowledge 知识库**（`knowledge/lab_kb.sqlite/.json`） | labels 84 条、inventory 5、risk_rules 8、risk_types 6 类、class_stats、vision_model | 同 84 标注 + 登记表/规则快照 | 同 84（作者自标） | 快照，非独立 | 内部 | 轻量先验 test acc .395、macro-F1 .218 < 多数类 .581；`usable_as_standalone_detector=false`，只作检索信号 | `docs/知识库与轻量训练说明.md` L36-52、L79-86 |

补充：84 样本的类别分布是 dev normal 23 / ppe 6 / spill 3 / flammable 3 / food 3 / reagent 3，test normal 25 / ppe 5 / spill 4 / flammable 3 / food 3 / reagent 3；单标签，多条风险取最高等级一条（`docs/DATASET_CARD.md` L49-61）。另有 3 段 12 秒 dev 拼接短视频，**不计入 84 个独立样本**（`docs/数据说明.md` L20）。

## 3. 分数与正确口径速查（不能写错的那些）

| 结论 | 数字（分母 / 条件） | 只能这样读 | 不能写成 |
|---|---|---|---|
| 56 张 bbox 主口径 | GT v2：**AP50 .3984**，TP 446/852，preds 1424 | 在 AI 共识 GT v2 上的 in-sample 诊断 | 「准确率 39.84%」「修 GT 后提升」「已达 90% 的 44%」当验收 |
| 旧 GT v1 | .4674（TP 255/439）→ GT v2 **.3984**；+3px .4852→**.3032** | 旧尺被坏 GT 高估，已退役；+3px 不应开启 | 「方法退步」「+3px 红利」「.4674 与 .3984 同尺」 |
| oracle 覆盖 | GT v2 六源并集 **563/852 = 66.08%**；全十源 630/852=73.9% | **并集覆盖上限，不是 AP 上限**；有 33.9% 的 GT 没有任何源命中 | 「oracle AP 66%」「投票还能到 90」 |
| clean52 | .6954（225/284）；noKimi .6192 | 子集诊断，in-sample | 「独立成绩」「只因剔了难图所以更容易」 |
| dense4 | .2712（221/568）；noKimi .3077（260/568）；95.8% 框 ≤40px | 小目标专项诊断；无 Kimi 反超是设计事实 | 「加 Kimi 一定更好」「dense 不代表全部」 |
| pilot15 | .8451（TP 63/71，preds 252）；同集 74,637 次搜索；直搬 56 只有 .3980 | 15 图 / 71 container 的 **in-sample 探索上界** | 「准确率 84.51%」「接近达标」 |
| r785 风险 gated zoom | **2/31 = 6.45%**，Wilson CI [1.79, 20.72]；auto FP 0/40 | 回溯；点估计过线但 CI 上限超线、n=31 | 「漏报<10% 达标」「显著改善」 |
| r785 阴性 FP | any-tile 15/40=37.5%；gated **13/40=32.5%**；auto 层 0/40 | 分开说清是哪一层；多数进人审，不是 auto 告警 | 「整体 FP 32.5% = auto FP」 |
| blind_v1 冻结结果 | 19 图，TP11/FP5/FN8；漏报 **42.11%**；Macro F1 .7333 | 冻结单次 FAIL；不重跑、不调参 | 「已改善」「可继承旧 TP」 |
| ChemEq25 | test 445：mAP50 **.9859**；nodup 396：**.9863** | 25 类化学器材检测子目标；域内强、真实 EHS 迁移弱（旧 GT241 探针 R2.49%，未重算） | 「风险识别 98.59%」「90 类检测达标」 |
| 84 样本 test 的最终多 Agent 评测 | Macro F1 .3276 / Micro .3871；条件召回 .3333；漏报 .6667（12/18）；正常 FPR .2000（5/25）；失败 3/43 | 失败仍入分母，样本级、非事件级；n 很小 CI [.1016,.4691] | 「漏报 25%」「排除失败后 40 张」「事件级漏报」 |
| 经验包 | 任务说明→完整经验 +.012（0.5 张），在 n=43 噪声内；zero→任务说明 +.035 | 当前证据不足以说经验包显著有效 | 「经验包提升 4~7 个百分点」 |

## 4. 数据债务 / 风险（按严重度）

**D1｜没有独立、未调参、人工金标的测试集（最重）**。56 / 52 / pilot15 全是 in-sample；fresh60、fresh60b 无 gold 且已被使用；r785 是回溯设计集；blind_v1 已冻结 FAIL 且已消费；blind_v2 未冻结、非金标；线上反馈 n=0（`accuracy_estimator_r890_real_n0.json`：event_reviews 0、human_review_actions 0、events 7 全 simulated）。结论：现在任何「准确率 / 达标」都只能叫诊断或探索，整体 NO-GO。`METRICS_WEAK_r894.md` §0、§3；`DATA_GT_LEDGER_r887.md` L12、L41。

**D2｜GT v2 是 AI 共识，不是修好，更不是 gold**。① 无一条人工验收，`human_confirmed=false`；② 4 张 dense 是用 r818 审计（8 图/251 框：major 4、minor 3、ok 1）挑出来的，不是随机；③ HR 基座是 Kimi 高分辨率流程，单源占比高（293 151 中 46 无他族支持；245 275 中 206；095 106 中 80），245/095 只能算「HR 单流程重标 + 少量共识」；④ 票源含 Kimi/DeepSeek/MiniMax，与被评的 Kimi-only、v3-only、最佳融合同族 → 重评不是独立评测；⑤ 诊断性：4 张 155→568 container，全 56 从 439→852；新框 427 = HR 545 + 共识 23 − 旧对象映射 141；删除 14 个旧框、保留 141/155 旧对象；⑥ 还有 40 条 uncertain。`gt_v2_r871.md` §2、§5；`DATA_GT_LEDGER_r887.md` L25-36。

**D3｜旧 GT 439 已废弃，但应用内还在跑旧尺**。r818 审计把 56 张判成 major 4（293/245/095/164，155 框=35.0% of 443）、minor 3、ok 1；旧 GT 漏 413 个 dense 容器且框偏松/错位，旧 .4674 与 +3px .4852 是松框红利。r871 后旧值只可作历史；但 `data/benchmark56/benchmark.json` 仍是 443 框（439 container + 4 heat），`src/model_benchmark_r878.py` 实测仍先读它、返回 439 container；r892 的 UI 只在文案层标「已过时」并写 GT v2 .3984，**没有切 sidecar/hash**。`gt_v2_r871.md` §0/§4；`gt_version_consistency_r898.md` L6-24。

**D4｜许可：仍不能对外发布，且 benchmark56 许可清单是错的**。`data/benchmark56/licenses.json` 的 `needs_verification` 列了 LabShield 3、**漏了 CDC/ATSDR 3**（extkimi_003/004/005），canonical 15 = EPA 10 + CDC 3 + No restrictions 2；r894 给出的修正表 `benchmark56_licenses_fix_r894.json` 截至 r898 22:35 **仍未合入**。两个包都缺署名/许可链接（71 行补充表里 11 行缺 attribution、13 行缺 license_url；只有 60/71 attribution、60/71 license_url），缺 ShareAlike（23/71 含 SA）、Apache NOTICE、PD 依据复核。`all_open` 不能读成可发布，正确标记是 `external_release_ready=false`、pending 15。另有：56 的 pending 15 张包含 epaextra_002 等核心图；fresh60b 32 张 ShareAlike 与 60/60 artist 署名须保留；blind_v2 147 张全部 `pending_permission`；blind_v1 未见开放许可。`benchmark_pack_license_audit_r894.md` L6-31；`BENCHMARK56_PACK_r878.md` L85-91；`fresh60b_usage_ledger_r866.md` L40；`fresh60b_r853.md` L14、L31。

**D5｜fresh60b 无 gold、已被用、还被用来调 gate**。fresh60b 采集时写 `UNTOUCHED`，但 12:17 已预注册预测、12:25 就用它改 gate v3 的锚点词并加 H2 规则（`fresh60_usage_ledger` 同款问题在 fresh60 也发生：r841 gate v2 改词表、r844 改 expand_px）；所以它不能当盲测，union 40/60 不是召回。当前**没有真正未触碰的 60 张验收集**，要另采或取得独立人工 GT。`fresh60b_usage_ledger_r866.md` L6-7、L28-40；`METRICS_WEAK_r894.md` R4。

**D6｜blind_v1 的召回来源与标签权威性都不干净**。冻结结果 11 个 TP 里约 9 个只由 `focused_review` 旁路直出 confirmed（派生统计，未重跑）；该旁路已改 uncertain，若按当前 HEAD 重跑，推断 TP 会从 11 掉到 2、弃权升到约 73.7% → **旧召回不可继承**。8 个 FN 的归因：VLM 感知遗漏 4、规则身份门误杀 2、错类 1、GT-fact 冲突 1；5 个 reagent FN 属「细节看不清」类；0 次工具调用，crop 是死代码。19 条标签来自来源通报整理，**未见人工双标/用户逐条确认/仲裁记录**。已冻结、不得重跑或调参，只能当失败画像。`architecture_radical_options.md` L31-67；`risk_parallel/real_ehs_blind_v1_labels.csv`；`metrics.md`。

**D7｜blind_v2 的「盲」已破、临时数字多版并存**。147 候选初筛 125/21/1；第二轮后临时 89/36/22；另一版合并口径 96/25/26，其中 104 条仅 provisional；文档里还出现「human no26/partial8/yes9」。这些都不是金标：人工复核 0 行已填；三分类一致率仅 28.6%、105 条分歧、25 条硬分歧；第二标注锁定前看过第一轮聚合统计（`pre_annotation_audit.json`）→ 独立性受限；授权 147 全 pending、`freeze_eligible=false`；从未在该集上运行模型。**不得引任何一个版本当盲测结果。** `agreement_report.md`；`provisional_labels_summary.json`；`README_人工复核说明.md` L3、L33-37；`alternative_architectures_tests_summary.md` L66；`risk_definition_proposal_r744.md` L19。

**D8｜经验包：来源全是 dev、审稿人是自动回路、增益在噪声内**。55 条纠错覆盖 25 个 sample_id，全部来自 dev；`reviewer` 全是 `auto_dev_loop`，没有真人复核记录；`confirmed` 类教训权威性更弱。v1 被 4 模型×8 变体反复用：zero .855→ontology .890→full .901，经验增益 +.012（0.5 张，2 正 2 平），McNemar 全部 p>0.05；不同模型方向相反（正向锚点在 3 个模型掉 2 张、第 4 个涨 2 张）；最佳变体 .919 是 8×4=32 次比较的选择偏差。旧基线「涨 4~7 个百分点」主要来自「终于告诉模型 6 类风险是什么」，不是继承经验。`DATASET_CARD.md` L221-229；`EXPERIENCE_LADDER_REPORT.md` L51-112。

**D9｜84 样本：合成占 58%、单标签、test 已被反复使用、两套标签冲突**。84 张里 49 合成 / 35 实拍；normal 占约 55%，测试集单类仅 3~5 张，任一错一张 F1 掉 0.1 以上；一图一风险，无法表达并存风险；没有 bbox；没有 uncertain 样本。`web_labels_*_v2.csv` 与 v1 差 dev 5 / test 4 行，全部 normal→ppe_missing，其中 9 行 `risk_type=ppe_missing` 但 `severity=normal`，evidence 写「防护到位」，且依赖的文件不存在、与既有复核记录冲突 → **v2 不可用**，`eval_test.jsonl` 与 v1 匹配 43/43、与 v2 只 39/43。test 43 虽为留出，但被经验包消融、多轮评测反复使用，不能当「未触碰独立集」。`DATASET_CARD.md` L221-249；`docs/数据说明.md` L11-20。

**D10｜旧评测口径的坑已修，但别引旧数字**。旧 `miss_rate` 分母混入正常图且排除失败样本（旧说 25%）；`EVALUATION_PROTOCOL.md` 修订后失败仍占分母：N=43、成功 40、失败 3（6.98%）、风险样本 18、正常 25；样本漏报 12/18=66.7%、条件召回 6/18=33.3%、正常 FPR 5/25=20.0%（成功正常 5/24=20.83%）；Macro F1 .3276、Micro F1 .3871。旧口径的 Macro F1 .3476 / Micro .4138 / 漏报 25% 作废。所有指标都是 sample-level（无 track ID，`event_level_available=false`），**不得叫事件级漏报率**。`EVALUATION_PROTOCOL.md` §1-§7。

**D11｜数据资产的重复计数风险**。容易误当「新数据集」的：benchmark56 = r786 打包；benchmark_risk_r785 = r785 打包；clean52 与 dense4 是 GT v2 的互补子集（52+4=56）；pilot15 是 r785 的 15 张 bbox 子集（94 框）；A3 45 图是 real_ehs_curated 的标注视图；外部 471 中 84 事故弱标不是 84 样本。对外报数时必须报「图池 n」，不能把包/切分相加。

**D12｜隐私与数据清理债务**。fresh60b 曾有 2 张 EXIF 含个人邮箱+手机号、1 张描述含人名（r860 发现），r863 已段级无损剥 EXIF（20/60 字节改、像素逐位一致，60/60 无 EXIF）；但 60/60 `artist` 是 CC BY/BY-SA 的许可署名义务，**不能删**，公开再分发还要处理 artist/描述中的人名。公开分支仍有 3 张带 GPS EXIF 的旧图（security 草稿另列）。178GB 清理有用户授权、仅逻辑删旧训练池，留有 raw/v12/v13；`src/tests/app/ui/config` 零引用，结果实际释放 ~119.1GB；删掉的弱标数据**不可回灌当 GT**。`fresh60b_usage_ledger_r866.md` L14-16；`PRIVACY_AUDIT_r860.md`；`lab_yolo_cleanup_r786.md`。

**D13｜小样本与口径混用一直在制造「活数字」**。r785 阳性只有 31（1 张=3.2pp；Wilson CI 上限 20.72%）、每类 support 3~18（flammable 3 <5 仅探索）；dense4 里 95.8% ≤40px、20–40px 召回只有 37.9%（174/459）、<20px 27.0%；qwen3-vl:8b 在 12 张 .3032 → 34/56 .2289 → 56/56 GT v2 .0782（dense4 .0042），**只报同尺完整 n**；r865 单模型横评是旧 GT v1 + 统一 prompt，不能与 GT v2 并排；Kimi .4044（旧 GT/统一 prompt）与 .3157（旧 prompt）不是同一条。`METRICS_WEAK_r894.md` §0、§3、M1/M3/M4、B7；`RETRO_PROCESS_r896.md` L116。

**D14｜GT v2 的许可与标签没升级，别被「修 GT」叙事带偏**。GT v2 只改 4 张 dense 图的框，**不改图片、不改许可**：仍是 41 confirmed-open + 15 pending；旧 r806 五张确认叠图对应旧 r786 的 439 框，**不能拿来当 GT v2 的确认**；要用户确认须基于 v2 的四张重标 overlay（`gtv2_overlay_*.jpg`）。`DATA_GT_LEDGER_r887.md` L34-36。

**D15｜没有真人反馈闭环数据**。accuracy estimator 真实库 n=0（events 7 全 simulated、event_reviews 0、human_review_actions 0）→ 线上准确率只能报 null；opt-in 默认关。这意味着**所有「真实使用数据」类叙事目前都没有数据支撑**。`METRICS_WEAK_r894.md` R7；`accuracy_estimator_r890_real_n0.json`。

## 5. 对外只能这样写

**能写**：「在 56 张、AI 共识修补的 GT v2（852 个 container）上，含 Kimi 最佳融合的 AP50 为 .3984（TP 446/852），是 in-sample 诊断，不是 gold、不是验收；oracle 并集覆盖 66.08%，不是 AP。风险侧在 r785 回溯集上 gated zoom 漏报 2/31=6.45%，Wilson 95% CI 上限 20.72%，不能 claim<10%。ChemEq25 25 类器材独立 test mAP@50 .9859，不代表风险识别。」**不能写**：「准确率 84.51%」「漏报<10% 达标」「GT 已修复/已验收」「84 张独立测试」「blind_v2 盲测结果」「全部开放可发布」。

## 6. 本次阅读的证据文件

`docs/DATASET_CARD.md`；`docs/EVALUATION_PROTOCOL.md`；`docs/EXPERIENCE_LADDER_REPORT.md`；`docs/real_ehs_blind_v2_protocol.md`；`docs/知识库与轻量训练说明.md`；`docs/数据说明.md`；`reports/fusion/bbox_methods_r871/gt_repair/gt_v2_r871.md`；`reports/fusion/qa/METRICS_WEAK_r894.md`；`reports/fusion/qa/RETRO_MODELS_r896.md`；`reports/fusion/qa/risk71_real_r895.md`；`reports/fusion/qa/BENCHMARK_RISK_r887.md`；`reports/fusion/qa/BENCHMARK56_PACK_r878.md`；`reports/fusion/resident_optimizer/data_license/DATA_GT_LEDGER_r887.md`；`.../data_license/benchmark_pack_license_audit_r894.md`；`.../data_license/gt_version_consistency_r898.md`；`.../data_license/fresh60_usage_ledger_r848.md`；`.../data_license/fresh60b_usage_ledger_r866.md`；`.../data_license/fresh60b_r853.md`；`.../data_license/r785_license_cleanup_r831.md`；`reports/fusion/real_ehs_blind_v2_candidates/REPORT.md`；`reports/real_ehs_blind_v2_adjudication/{agreement_report.md,provisional_labels_summary.json,README_人工复核说明.md}`；`reports/risk_parallel/real_ehs_blind_v1/metrics.md` 与 `real_ehs_blind_v1_labels.csv`；`reports/fusion/architecture_radical_options.md`；`reports/fusion/lab_yolo_cleanup_r786.md`；`reports/fusion/vlm_bench_r865/*/REPORT.md`；`reports/fusion/chemeq25_split_independence_audit.md`；`reports/fusion/data_scout_r743.md`；`reports/chemeq25_v3/SUMMARY.md`。
