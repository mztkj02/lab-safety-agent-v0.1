# 文档口径清理 r895（r883 D01–D09）

- 执行：`docs-consistency-r895`（子 agent）。时间：2026-12-21 21:15–21:40 Asia/Shanghai；21:51 qwen3-vl:8b 56 张终评广播到达后追加同步（见 §3 第 2 条）。
- 范围：**只改文档 md**——`README.md`、`reports/fusion/SOFTWARE_README_r855.md`、`docs/MODEL_ACCESS_r873.md`、`docs/UX_CONTENT_r875.md`、`docs/OPS_r875.md`、`reports/fusion/GOALS_r879.md`、`reports/fusion/RESIDENT_OPTIMIZER_r802_HANDOFF.md`，并新增本报告。**未改** `app/server.py`、`ui/`、`src/`、`tests/`、`configs/`、`data/`；**未 commit、未删数据、未打印 Key**。
- 输入：`AUDIT_CONSISTENCY_r883.md` §2 D 与 §3；`UI_WAVE2_r892.md`；`PROFILES_WIRING_r893.md`；`METRICS_WEAK_r894.md`；`HANDOFF_r901.md`。
- 行号均为改后本文件的行号。

## 0. 结论

**r883 §2 D 的 D01–D09 共 9 项：开工时 grep + mtime 核对，没有一项已被 r892/r893 修过；本轮 9/9 已改，0 不适用，0 仍待办。**

- 7 份指定文档的 mtime 仍为 17:21–17:38（r802 HANDOFF 15:55），都早于 r892（19:16）/ r893（20:55）；`UI_WAVE2_r892.md:188` 也自述「r883 的 D 类文档…不在本波范围，未改」。所以没有「已修」项。
- 采用并写入的对外口径：**GT v2 .3984**（56 张 / 852 框，TP 446/852，preds 1424，**in-sample 诊断，AI 共识 GT、非 gold、非验收**）；旧 GT .4674 **仅旧尺**（不可与 GT v2 比）；**+3px 旧 .4852 → GT v2 .3032（−9.52pp），不应启用**；**oracle GT v2 6 方法 66.08%**（563/852，并集覆盖上限、不是 AP；旧 GT 8 源并集 74.26% 已标旧尺）；**风险 r785 回溯 union+zoom 2/31=6.45%，Wilson 95% CI 上限 20.7%**（FP 13/40，无独立 gold，非验收）；**吞吐 w24 90 帧 in-stream 1.000 / 含尾 .817 / p95 14.86s / max 27.10s**（w32 1.041 / .875；w8/w16 统一 in_stream .980；r835 3 摄 gated 1.207 次/s）；**整体 62% / NO-GO**。
- 口径依据：`reports/fusion/bbox_methods_r871/gt_repair/gt_v2_r871.md` §0/§1.1/§3（.3984、.3032、66.08、各 GT v2 行）；`reports/fusion/qa/METRICS_WEAK_r894.md`（Wilson 20.72%、吞吐 w24/w32/w8/w16、以及「旧尺数字退役」）；`reports/fusion/qa/HANDOFF_r901.md:15-20`（对外权威数字汇总）；`reports/fusion/resident_optimizer/throughput/throughput_v31_paced_long_r833.md` §0/§2（吞吐）；`throughput_v31_multicam_r835.md` §0（1.207 次/s）；`fusion_kimi_56_r837.md` / `fusion_kimi_r836.md`（旧 GT 与 r837 配方）；`vlm_bench_r865/`（单模型横评）；`qa/MODEL_BENCHMARK_r878.md`（glm TP0/44 框/44.64%）。

## 1. 开工核对：是否已被 r892/r893 修过

| 项 | 开工时仍能 grep 到的旧值 / 旧声明（未修证据） | r892/r893 已修？ | 本轮 |
| --- | --- | --- | --- |
| D01 | `SOFTWARE_README_r855.md`：「**2618 passed, 1 failed**…唯一失败 test_prelabel_guard_self_test」「§10.3 已知缺口：该测试失败」 | 否 | **已改** |
| D02 | 同文 §9：旧 GT `.4674` 当「当前最好」、oracle「全 6 源 **74.3%**」、§10「56 张上限 74.3%」 | 否 | **已改** |
| D03 | 同文「`auto / local_only / api_only`」「缺 `start_gui.ps1`」「configs 未入库」「无仓库级 LICENSE」「git status 1047 项」 | 否 | **已改** |
| D04 | `README.md:3`「**r855 最新**」；`:12-22`「当前版本（2026-12-18）」当现状、无 GT v2 / Kimi 授权 / r881 主链边界 | 否 | **已改** |
| D05 | `MODEL_ACCESS_r873.md:157,190,192,194,196`：0.5665 写成 56 张、`Kimi 融合 w=.5`、DS .1628 标「0–1000 prompt」、qwen「仅 12 张」、glm「TP 1 / 只命中 1 个框」 | 否 | **已改** |
| D06 | `UX_CONTENT_r875.md:308,330,448-451`：glm 只命中 1 框；Kimi 0.232 req/s、17.8s、28/32、40 路；来源写「MODEL_ACCESS §5 / 同上」；无 +3px .3032 警告；另有 `:232` 旧 1.02 FPS | 否 | **已改** |
| D07 | `GOALS_r879.md:9`：「bbox **独立** 56 张 .4674(in-sample)」、oracle 66–74%、1FPS 1.02 | 否 | **已改** |
| D08 | `RESIDENT_OPTIMIZER_r802_HANDOFF.md:86,101`「Kimi 不进默认融合 / 别在融合里用」（与 :114-116 冲突）；:127 仍建议「外扩+2~3px（.4674→.4838）预注册复验」 | 否 | **已改** |
| D09 | `OPS_r875.md:7`「旧文档（…`docs/模型接入说明.md`）仍然有效」与 README「旧版」定位冲突 | 否 | **已改** |

> r892/r893 修的是 GUI/AI 总览/模型档案等数字（见 `UI_WAVE2_r892.md` §1 P1-8、`PROFILES_WIRING_r893.md`），不是本 D 清单里的 7 份文档；本报告不重复记它们为「已修」。

## 2. 改动明细（D01–D09）

| 项 | 文件:行（改后） | 改法 / 依据 |
| --- | --- | --- |
| **D01** | `reports/fusion/SOFTWARE_README_r855.md:143-154`（§7）、`:194-196`（§10.3）、`:7`（口径注） | 不再写「当前总数」：改成「**测试总数不写死**；r895 未复跑全量；r892 14 passed / 指定回归 683 passed 2 skipped、r893 287 passed 2 skipped 都是子集」。r855 的 2618/1 failed 标为「r855 时点·历史记录」；补「**r861 已修 self-test**（5 passed、--self-test OK；当时一次全量 2623 passed,2 skipped,2 xfailed 也只作历史）」；§10.3 划掉失败项并标 r861 已修。依据：`small_gaps_r861_pytest_raw.txt`、`SMALL_GAPS_r861.md`。 |
| **D02** | `SOFTWARE_README_r855.md:179-182`（§9 四条硬线）、`:192`（§10.1）、`:7` | 硬线 1 改：**GT v2 .3984** 主口径（TP446/852，preds1424，in-sample、非验收）；旧 GT .4674 只作旧尺；+3px .4852→**GT v2 .3032**（−9.52pp，不应启用）；oracle 旧 GT 8 源 **74.26%**（326/439，旧尺）/ GT v2 6 方法 **66.08%**（563/852，覆盖上限非 AP）。硬线 2 补 **Wilson 上限 20.7%**、FP 13/40、非验收；硬线 3 补 w32 1.041/.875、w8/w16 .980、r835 1.207/s；§10.1 的 74.3% 改写成「旧尺历史 + 现行 66.08」。 |
| **D03** | `SOFTWARE_README_r855.md:96`（§4 api_only）、`:123`（configs 入库）、`:188-199`（§10 整节）、`:43`、`:75`、`:163`（附带：端口/页面数旧声明） | §4 删 `api_only`（`app/server.py:3310-3312` 实际 `policies=["auto","local_only"]`；r884 加 `dispatch` 块也只预览）；`:123` 改「两 config 已入库（`git ls-files` 核对）」；§10 标题标 **r855 时点**并逐项改正：§10.1 改现行 oracle/GT v2、§10.3 标 r861 已修、§10.4 把 start_gui.ps1 / LICENSE / configs 未入库标「现均已 tracked、本项作废」、§10.5 按 r884/r892/r893 更新已接线（并注 RTSP 现场/长时摄像头未测、离线融合仍不在线）、§10.6 删 1047 项旧 git status 数字。附带：`:43` 标 r875 起自动挑端口；`:75`/`:163` 标 r892 起 12 tab。 |
| **D04** | `README.md:3-11`（文档索引）、`:17-27`（当前状态 2026-12-21）、`:28`（旧 12-18 块改名「旧版当前版本…历史记录，已过时」） | 顶部「软件使用说明（r855 最新）」→ **文档索引**（README 状态 + HANDOFF r901；SOFTWARE_README r855 + MODEL_ACCESS/UX_CONTENT/OPS/GOALS；最新 QA r892/r893/r894/r895；口径审计 r883）。新增 **12-21 状态块**：62% / NO-GO、GT v2 .3984、旧尺/.3032、oracle 66.08/74.26、风险 6.45%/Wilson 20.7%、吞吐 w24、单模型、`.env` glm-4v-flash、Kimi 已授权且入离线默认 4 源、在线≠离线（r884/r893 已接 dispatcher/profiles）。旧 12-18 正文与后续历史段**原样保留**，只改标题并保留「历史记录」总注。 |
| **D05** | `docs/MODEL_ACCESS_r873.md:157`、`:185-204`（§5 全表重写） | `:157` 改 **pilot15** 容器 AP50 0.5665（TP 58/71，非 56 张）。§5 顶部加 **r895 口径校订**（.3984/旧尺/.3032/66.08/62% NO-GO），表头 TP/439→TP/GT，并：Kimi 旧融合行改为 **r837 配方**（v3 .45 + yoloWBF .40 + owl .10 + kimi 1.00，WBF avg/iou .38/CN）/ .4674 标旧尺；新增 **GT v2 .3984（TP446/852）** 行与 **+3px .3032** 行；DS latest .1628 的备注改为 r865 统一 prompt（写像素、实际 0–1000），**新增显式 0–1000 归一化 .2360（TP132/preds780）行**；补 **Qwen3.8-Omni .3049 / nemotron .2391 / DS-vision .2202**；qwen3-vl:8b 改为「56/56 已跑完（r895）：GT v2 .0782（TP115/852，preds368；旧 GT .1486），dense4 .0042；12 张子集 .3032 不可混比，不建议投入」；glm 改 **TP 0/439、44 框、解析 44.64%（25/56）** + 风险 38.7%/80%。 |
| **D06** | `docs/UX_CONTENT_r875.md:308`、`:330`、`:448-452`（§8 来源表）、`:232`、`:312`、`:327-329` | `:308` glm→TP 0/439、44 框、解析 44.64%（r878）、风险 38.7%/阴性自动 FP 80%；`:330` Kimi 旧数→**统一 prompt 56/56 严格 JSON、mean 88.75s/请求（≈0.0113 req/s）、墙钟 2609s、1FPS 线性外推 ≥~89 路**（并注明 17.8s/0.232/28-of-32 是 r809 另一套 prompt 旧数）；`:327-329` 旧融合 .4674 标旧尺 + **GT v2 .3984（TP446/852，非验收）** + **+3px .3032 不应启用**；`:232` 旧 1.02 → **w24 in-stream 1.000 / 含尾 .817 / p95 14.86s / max 27.10s（r833）**；`:312` qwen3-vl:8b → 56/56 已跑完（r895：GT v2 .0782 / TP115/852 / 旧 GT .1486，dense4 .0042），不列推荐档；`:448-452` 来源改 `gt_v2_r871.md`、`fusion_kimi_56_r837.md`、`vlm_bench_r865/`、`qa/MODEL_BENCHMARK_r878.md`、`v31_analysis_r814.md`+`e2e_union_r824.md`、`throughput_v31_paced_long_r833.md`+`throughput_v31_multicam_r835.md`，风险补 Wilson 20.7%、吞吐改 w24 口径；`blind_v1` 来源标 README 历史记录（12-18）。 |
| **D07** | `reports/fusion/GOALS_r879.md:9`、`:14`、`:44` | `:9` 删「独立」，按权威口径重写：**GT v2 .3984（TP446/852，in-sample 诊断，非验收）**；旧 GT .4674 旧尺；+3px .3032 不应启用；oracle 74.26% 旧尺 / **66.08%** GT v2 6 方法；风险 2/31=6.45% + Wilson 20.7% 非验收；吞吐 w24 1.000/.817/p95 14.86s + w32/r835；62% NO-GO。`:14` qwen3-vl:8b 12 张在跑 → **56/56 已跑完（r895）：GT v2 .0782（TP115/852，旧 GT .1486），dense4 .0042**；`:44` 的 439 GT 标旧 GT，并指向 GT v2 852。 |
| **D08** | `reports/fusion/RESIDENT_OPTIMIZER_r802_HANDOFF.md:6-8`（顶部读法）、`:85-88`、`:103`、`:118-120`、`:129`、`:133` | 顶部加 r895 读法：§8 是 **r836 前旧时点**，已被 §10（Kimi 授权）与 §12（GT v2）取代，对外数字以 `HANDOFF_r901.md` 为准；§8 标题与旧 Kimi 语句（改后 :88/:103）直接标「旧时点、已被 §10 取代」；§10 标题亦标 08:30 时点，旧 GT .4674 注 **GT v2 .3984（TP446/852）**、风险补 Wilson 20.7% / FP 13/40、旧吞吐 1.02/1.05 标旧 mid 口径并补 r833/r835；**§11 下一步建议①（改后 :129）改为「+3px 已作废、不应启用：GT v2 下 .3984→.3032（−9.52pp，TP446→341；旧 .4852 是坏 GT 松框红利）」**；§12 结论改「对外 = GT v2 .3984；旧 GT .4852 作废」，qwen 行改 56/56 已跑完（r895，GT v2 .0782）。 |
| **D09** | `docs/OPS_r875.md:7` | 改为「模型接入**以 `docs/MODEL_ACCESS_r873.md` 为准**；旧文档（`docs/REPRODUCIBILITY.md`、`docs/模型接入说明.md`）仅作历史参考，若冲突以新文档为准。」 |

### 范围外但同文顺手收紧的声明

- `SOFTWARE_README_r855.md:133`、`:182`（r883 E02）：把「复核闭环（r841）经审计 PASS」改为「复核写入链经 PASS，但**属有界复核**：不驱动告警、不自动入队/不重跑，不是全链闭环（r881）」。
- `README.md:19-26`（r883 E01 的总览侧）：12-21 状态块写明「**在线 ≠ 离线实验**：r884/r893 已接 dispatcher 与模型档案，但 bbox 多路融合、v3.1 union+zoom 仍是离线评测，不代表 /api/analyze 在线效果」。其它文档未逐份重做 E 类审计。

## 3. 未解决点 / 仍待办

1. **未复跑全量 pytest**：按任务要求只改文档，本轮没有跑测试；因此所有测试数均为**历史记录**（r855 2618/1 failed、r861 2623 passed；r892/r893 的是子集），**没有把任何总数写为当前**。收尾轮若要写「当前全量」需实跑后回填。
2. **qwen3-vl:8b 56 张已完成（r895，21:48）**：42→56/56；GT v2 主口径 **AP50 .0782**（TP 115/852，preds 368，recall 13.50%、precision 31.25%，32/56 有 TP；clean52 .2316、dense4 .0042）；旧 GT 439 对照 .1486（TP112）；parse json54+regex1+empty1（commons_245），fail 0。完成广播到达后已把 `MODEL_ACCESS:199`、`UX_CONTENT:312/449`、`GOALS:14`、r802 HANDOFF`:132/135`、README 12-21 单模型行的「42/56 续跑中」改为最终数，并同步本报告。依据 `reports/fusion/vlm_bench_r865/local_big/REPORT.md` §10、`eval_qwen3vl8b_56_gtv2_r895.json`。当前无「进行中」的 qwen 项。
3. **范围**：`r883` 的 A/B/C/E 类（GUI、配置、声明缺口）不在本轮 D 清单；A/B/C 已由 r892/r893 处理，本轮只在 D 文档里同步了与之相关的边界措辞（见上）。E 类未逐项重审。
4. 文档中仍保留的旧数字均已标「旧 GT / 旧尺 / r855 时点 / 历史记录 / 已过时」；未删除历史段。**没有**改任何代码、测试、配置；没有 commit；没有删数据；未打印 Key。
5. **追加（01:40 retro-process 微调广播）**：按 Kimi 终审收紧 `SOFTWARE_README_r855.md:154,182,193` 的 EA 状态——r900 自跑 19 passed / 3 xfailed，之后 **EA-10 已修**（verify 只读、`recover_tail=False`）、**EA-08/09 未收口**；修复后同口径复跑未见落盘（全量另 2 个旧 xfailed 是别的项，不能混为一谈）。oracle 措辞保持「当前已有来源之间加票/融合/重排不足」，未写「永远到不了 90%」。依据：`RETRO_PROCESS_r896.md` §63 微调、`RETRO_DRAFT_M_ROADMAP.md`、`src/shadow_evidence_store.py`（23:54 改动，`verify_ledger(recover_tail=False)`）。

## 4. 复核方法与可复查命令

- 文档 mtime（开工）：`README.md` 17:21:26；`SOFTWARE_README_r855.md` 17:21:34；`MODEL_ACCESS_r873.md` 17:21:40；`UX_CONTENT_r875.md` 17:24:51；`OPS_r875.md` 17:38:44；`GOALS_r879.md` 17:26:16；`RESIDENT_OPTIMIZER_r802_HANDOFF.md` 15:55:38 —— 均早于 r892（19:16）与 r893（20:55）。
- 逐项 `grep`：旧 `2618/74.3/api_only/1047/未入库`、`w=.5/同仓库 0–1000/仅 12 张/TP 1`、`0.232/17.8/40 路/1.02`、`独立 56 张 .4674`、`别在融合里用/+2~3px`、`仍然有效` 在开工时都还在，改后只剩带「历史/旧尺/旧时点」标注的引用（或已删除）。
- `git ls-files --error-unmatch start_gui.ps1 LICENSE configs/fusion_sources.json configs/model_registry.json` → 4 个路径均 tracked（用于 D03 的「是否已入库」核对）。
- 只读核对 `app/server.py:3310-3312`：`route_preview.policies == ["auto", "local_only"]`（没有 `api_only`）；r884 的 `dispatch` 块见 `:3364-3389`。
- 引用数字时复核的原件：`gt_v2_r871.md:9-14,28-33,123`；`METRICS_WEAK_r894.md:29,34,36,37,48-49,62`；`HANDOFF_r901.md:15-20`；`throughput_v31_paced_long_r833.md`、`throughput_v31_multicam_r835.md`；`vlm_bench_r865/ds/REPORT.md:6`、`vlm_bench_r865/local_big/REPORT.md:13-20`；`qa/MODEL_BENCHMARK_r878.md`（glm）；`fusion_kimi_r836.md` §1.1（0.5665 = pilot15，TP 58/71）。
