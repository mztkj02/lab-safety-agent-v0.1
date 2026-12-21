# RETRO_MODELS_r896 — 开发助手 / 被评测模型 / 准确率口径复盘

> 只读历史报告与代码；材料截至 2026-12-22 00:15（Asia/Shanghai）。只新增本文件与同名 JSON，未改产品、未 commit。r896 第二轮修复仍在进行，下文“已修”只表示有修复报告与回归，不等于验收。已脱敏：无 API key/cookie/学号/姓名/用户名。

## 0. 结论

- **开发助手**：报告里能逐任务点名归因的有 2 个通道——CommandCode `deepseek/deepseek-v4.1-flash`（r896 全部派工）与 Kimi Code（独立评审/子 Agent，12-18 前后）。但同快照的 DSH 会话日志（RETRO_TOKENS_r896）显示，2026-10-24→12-22 00:14 的相关开发会话实际出现 **8 个 provider / 22 个 provider-model**：stepfun `step-5`、deepseek-account `deepseek-flash` 等也用过；日志只能证 usage，不能逐模型证具体用途，故列名并标“用途待核”。
- 被评测/试过的 VLM/LLM 至少 12 个（另有 3 个只做文本裁判、2 个配额 402 未入列；见 §2）。但 bbox / risk 数字几乎全是 r785、r786 或 GT v2 的 in-sample / 回溯口径；GT 是 AI 预标、模型共识或用户裁决混合，**没有独立、干净、人工 gold 的测试集**。
- 因此所有“准确率/漏报率”只能叫开发探针或回归基线；**没有独立测试集就不该说准确率达标**。整体自评约 62%，仍 **NO-GO**（GOALS_r879 §0）。
- 本复盘只做角色归因与口径清点，不新增模型请求、不重算分数；凡报告里没有真跑数字的模型，一律列“未见真跑”，不按预设或文档臆测成绩。状态按 2026-12-22 00:15 前落盘报告；r896 第二轮仍在改，之后可能变化。DSH 主会话用哪个模型，历史报告未记录，无法确认，不列。

## 1. 开发助手用过的模型

| 模型 / 通道 | provider 与部署 | 用途 | 时段与证据 | 判定 |
|---|---|---|---|---|
| `deepseek/deepseek-v4.1-flash` | CommandCode；云端 `https://api.commandcode.ai/provider/v1`（派工记录只写 provider=commandcode、model=…） | 主开发助手：r896 第一波 22 路 + 第三波补漏 6 路（共 28 路）逐行代码审计，以及 UX、修复、文档、qwen3-vl 续跑等子 Agent | 至少 2026-12-21 21:13–23:30；HANDOFF_r901 L29；LEAD_SESSION_r902_LOG 21:20 / 22:00 / 22:10–23:17；CODE_AUDIT_r896_MASTER L5 | 确认 |
| Kimi Code 通道（具体 model id 未逐条记录） | `https://api.kimi.com/coding/v1` | 开发侧独立代码评审（kimi_code_cross_review、kimi_risk_rules/agents/pipeline、kimi_gui_review 等）与 “independent review and subagent prompts”；有 Kimi 子 Agent 429 后由 lead 接管的记录 | 2026-12-18 前后；KIMI_CODE_ROUTING.md；FUSION_STATUS.md；shelf_audit_implementation.md 头部 | 确认（通道级） |
| `deepseek/deepseek-v4.1-flash-fast` | CommandCode；只出现在价格表 / profiles 候选 | 未见开发助手派工记录；RESIDENT_OPTIMIZER_r802_HANDOFF 说 DSH 子 Agent 模型列表只列 flash，fast 未出现 | — | 待核，不计入 |
| DSH 会话日志里的其余 provider/model（共 22 个组合，见 §1.2） | stepfun、deepseek-account、tongji、zhipu、minimax、gemini 等 | 日志有 assistant usage，说明开发会话用过；没有逐模型的任务归因 | 2026-10-24 → 2026-12-22 00:14 快照 | 使用确认；用途待核 |

### 1.2 DSH 会话日志里出现过的开发用模型（8 provider / 22 provider-model）

按 RETRO_TOKENS_r896（数据快照 2026-12-22 00:14:22–25，881 个开发相关会话）列名，不重复 token 统计。日志只记 provider/model 与 usage，不记每条消息的角色/任务，所以“用过”可确认，“干什么用”多数待核。

| provider | 日志中出现的模型 |
|---|---|
| stepfun | step-5 |
| commandcode | deepseek/deepseek-v4.1-flash、deepseek/deepseek-v4.1-flash-fast、Qwen/Qwen3.8-Flash、minimax/minimax-m3.1-flash、Qwen/Qwen3.7-Flash |
| deepseek-account | deepseek-flash、deepseek-v4-pro |
| kimicode | k3.1-pro、k3.1-pro-highspeed |
| tongji | DeepSeek-V4.1-Flash、GLM-5.3、Kimi-K3.1-Pro、GLM-5.3-Flash、MiMo-V2.6-Pro、MiMo-V2.6-Flash、MiniMax-M3.1-Flash |
| zhipu | glm-5.4、glm-4.5-flash、glm-5.3-flash |
| minimax | MiniMax-M4 |
| gemini | gemini-3.5-flash-lite |

22 个组合即上表 1+5+2+2+7+3+1+1。时段只能给日志整体范围 2026-10-24 19:22 → 2026-12-22 00:14，报告没有逐模型起止时间。前三为 stepfun step-5、commandcode deepseek/deepseek-v4.1-flash、deepseek-account deepseek-flash（合计 91.49%，token 见 retro-tokens）。注意：kimicode k3.1-pro 既是日志里的开发助手，也是 §2 的被评测 bbox 模型，角色分开算；k3.1-pro-highspeed 是另一个日志模型，不并入 k3.1-pro。

注：`configs/model_prices_r885.json` 的别名、`src/model_zoo.py` 的适配器注册名（grounding_dino、sam2、rf_detr、qwen3_vl、anomalib、supervision、trackers）都**不是**“用过的助手模型”。`configs/model_zoo.json` 里 7 个适配器全部 `enabled=false`；qwen3_vl 只是复用用户现有 LLM 配置（model 写 user-configured）。子 Agent 报告未写 provider 的（如 local-vlm-big-r870）不强行归到 commandcode。

## 2. 评测 / 应用试过的 VLM / LLM

| 模型 | 部署 / 通道 | 参与 | 关键数字（样本量） | 口径与能否验收 |
|---|---|---|---|---|
| Kimi Code `k3.1-pro` | api.kimi.com/coding/v1 | bbox56 统一 prompt；另做 blind_v2 的 Kimi 视觉事实/复核票 | bbox AP50 **.4044**，TP 220/439，preds 845，56/56 strict JSON；mean 88.75s/req；temp=1 单次 | 旧 GT v1、56 张 in-sample；非验收；不能在线 |
| DeepSeek V4.1 Flash `latest` | CommandCode | bbox56；risk71 v3.1 参考（r817）；视频吞吐 | bbox **.1628**（TP102/439，preds493）；同模型显式 0–1000 措辞 **.2360**（TP132/439，preds780）；risk 12.9% 漏 / 22.5% FP | 旧 GT、回溯；非验收 |
| DeepSeek V4.1 Flash `fast` | CommandCode | bbox56 | AP50 **.1712**（TP114/439，preds722）；对 latest +.0084，CI 跨 0 | 同上 |
| DeepSeek 旧 v3（4-pass 多裁） | — | bbox56 旧 prompt | **.3366**（TP180/439，preds567） | 多 pass，不是单次基线；in-sample |
| Qwen3.8-Omni-Flash | CommandCode 视觉网关 | bbox56 | **.3049**（TP179/439，preds562）；norm1000 .3028；18.8–20.5s/图 | 旧 GT、in-sample；非验收 |
| nvidia/nemotron-3.5-super-vl | CommandCode 视觉网关 | bbox56 | **.2391**（TP147/439，preds479） | 同上 |
| deepseek/deepseek-v4-flash-vision-exp | CommandCode 视觉网关 | bbox56 | **.2202**（TP124/601）unified；norm .2822（TP161/735） | 同上 |
| MiniMax m3.1-flash | CommandCode | bbox56（r819 评估票） | **.3226**（TP189/439，preds620）；对 v3 差 −.012，CI 跨 0 | 旧 GT、in-sample；只算候选融合源 |
| glm-4v-flash | 智谱云端 OpenAI 兼容 | bbox56（r878/r819）、risk71（r865/r895）、应用内评测页（r892，8 张） | bbox **.0000**；r878 TP0/439、preds44、解析44.64%；r819 TP1/439、preds140；r892 8张 AP0、TP0/60、preds11。risk r865 38.71%/80%；r895 16.13%/62.50%，API 复跑 22.58%/67.50%；短 prompt 96.77%/2.5% | 全回溯；非验收 |
| qwen2.5vl:3b | Ollama 本地 11434 | bbox56；risk71 | bbox **.0117**（TP13/439，preds301）；risk 12.9%/97.5%；短 prompt 35.48%/62.5% | 不可用，仅探索 |
| qwen3-vl:8b | Ollama 本地 | bbox56 全量 | GT v2 **.0782**（TP115/852，preds368）；旧 GT .1486（TP112/439）；12张 .3032；dense4 .0042；clean52 .2316 | 56/56 跑完；in-sample，不建议投入 |
| gemini-3.5-flash-lite | 本机 gemini 代理 `127.0.0.1:17893/v1beta` | bbox12 + risk6 | bbox12 **.2001**（TP41/109，preds152）容错；严格 .0279；risk 6/6 sanity | 12 张子集不能与 56 并列；非验收 |
| Kimi 融合 r837 / 最佳融合 | 方法，非单一模型 | bbox56 | 旧 GT **.4674**（TP255/439）；同预测 GT v2 **.3984**（TP446/852，preds1424）；+3px .4852→GT v2 .3032 | in-sample 调参上界；非验收 |
| 只做文本裁判（无 bbox/risk 成绩）：Qwen3.8-Flash、DeepSeek-V4.1-Flash、GLM-5.4 | CommandCode / 智谱 | blind_v2 104 条三模型共识（102/104 共识“金标”） | 无 AP、无漏报率 | 用户授权的模型共识，不是人工双标 gold，非验收 |
| MiniMax-M4、StepFun step-5 | — | blind_v2 裁判候选 | HTTP 402 配额，未入列 | 未使用，无结果 |
| 预设/接线但未见真跑：gpt-4o-mini、claude-sonnet-4-5、qwen3-vl-flash、qwen-vl-max | — | 文档、预设、单测 | 无历史真跑数字 | 不能引用为成绩 |

补充：**oracle 不是模型**。旧 GT 8 源并集覆盖 74.26%（326/439）；GT v2 的 6 方法并集 66.08%（563/852），全 10 源 73.9%（630/852）。它是“并集覆盖上限”，不是 AP、不是准确率（METRICS_WEAK_r894 §1 B3、GOALS_r879 §0）。

**角色不能混用**：`deepseek/deepseek-v4.1-flash` 既是 r896 的开发助手，又是 bbox56 / risk71 的被评测模型；`Kimi Code k3.1-pro` 既是 bbox 被评模型，又给 blind_v2 当复核票；`glm-4v-flash` 既是当前默认视觉模型，又是失败基线。数模型要按“角色 × 时段”数：不能把同一模型的两个角色算成两个模型，也不能拿它在标签共识里的表现冒充评测成绩。

## 3. 准确率与独立测试集问题（专节）

### 3.1 指标 → 数字 → 分母 / 样本 → 为什么不能当独立泛化证据 → 正确说法

| 说法（指标） | 数字 → 分母 / 样本 | 为什么不能当独立泛化证据 | 正确说法 |
|---|---|---|---|
| pilot15 84.51% | .8451；TP63/71，preds252，15 图；同集 74,637 次搜索；直搬 56 只有 .3980；LOO 去 Kimi .7224 | 15 图/71 框，样本极小；同集反复搜索过拟合；GT 是用户确认的 Kimi 预标，不是人工 gold；in-sample | “pilot15 in-sample 探索上界，不是准确率，不能当验收” |
| bbox56 主口径 .3984 | GT v2 852 框；TP446/852；preds1424；Kimi 最佳融合 | 56 张已多轮调参；GT v2 是 AI 共识、非 gold、非人工；离 90% 硬线差 50.2pp | “56 张 GT v2 in-sample AP50 .3984，诊断值；未达标” |
| 旧 GT .4674 / +3px .4852 | 旧 439 框；TP255；.4852→GT v2 .3032 | 旧 GT 有漏标/松框；旧尺与 GT v2 不可比；+3px 是旧尺红利 | “旧尺历史值，退役，不对外当成绩” |
| qwen3-vl:8b 56 张 .0782 / .1486 | GT v2 .0782（TP115/852，preds368）；旧 GT .1486（TP112/439）；12 张 .3032 不可混比；dense4 .0042 | 56/56 已跑完但 in-sample；GT 是 AI 预标；单次采样；thinking 不可关；parse 98.21% | “终评 .0782，不建议投入；12 张 .3032 只是小样本” |
| Kimi 单模 .4044 | TP220/439，preds845，56/56 | 旧 GT、in-sample；temp=1 单次；88.75s/req | “最强单模，但仅诊断，远低于 90%” |
| DS latest .1628 / .2360 | TP102/439，preds493；归一化措辞 TP132/439，preds780 | 两套 prompt 不同、不可混比；旧 GT；in-sample | “归一化措辞有小增益，仍远不达标” |
| oracle 66.08% / 74.26% | GT v2 563/852；旧尺 326/439；全 10 源 630/852=73.9% | 并集覆盖上限，不是 AP；仍有 33.9% 的 GT 没有任何源覆盖 | “oracle 不是准确率，也不是模型成绩” |
| risk r785 union+zoom 6.45% | 2/31，Wilson 95% CI [1.79%, 20.72%]；auto 10/10；候选触达 29/31=93.5%；gated FP 13/40=32.5%；auto FP 0/40 | r785 是回溯集；标签=42 条 AI 三模型共识 + 29 条用户裁决，`human_double_annotated=false`、`acceptance_ready=false`；参与过 prompt/zoom 设计；n=31，1 例=3.2pp | “唯一点估计过线，但 CI 上限 20.7%，不能 claim <10%” |
| risk71 真模型 16.13% / 62.5% vs API 复跑 22.58% / 67.5% | A 5/31、25/40；B 7/31、27/40；n=71、w12，parse 71/71 | 同模型同 prompt 两轮就漂 +2 漏 / +2 FP；r785 回溯无独立 gold；GLM 单模型 | “一次运行的开发探针；不能只报较小的那个数” |
| r865 risk 三模型 | GLM 38.71%/80%；qwen3b 12.9%/97.5%；DS latest 12.9%/22.5%；n=71 | 同为 r785 回溯；prompt v3.1 已在 r785 上迭代 | “回溯横评，不是验收” |
| auto 10/10 | e2e union+zoom 的 auto 层精度 10/10；但只有 10/31 走 auto；另 2/31 静默漏；auto FP 0/40 | 分母只有 10 张 auto；负样本都被挡在人审/无候选，不是总体正确率 | “auto 子集精度，不是总体准确率” |
| calibration ECE .4002/.3462、.3952/.4227 | 修复后 smoke：iter_v13 43 份 ECE .4002/Brier .3462；final_risk_eval label 43、sample 42、failed 1，ECE .3952/Brier .4227 | 修复前 P1：只读顶层目录→0 份；漏报标签被丢；失败/空报告当 100% 置信→ECE=0、Brier=0。修复后也只是校准诊断，不是准确率 | “校准误差，不是准确率/验收；旧 ECE=0 是 bug 产物” |
| 应用内 benchmark | `data/benchmark56` 默认旧 GT v1（439）；UI r892 8 张 glm AP0 | 旧尺高估 4–18pp；UI 已标“已过时”并显示 GT v2 .3984；无独立集 | “要带尺子名；应用内 AP50 不能直接叫准确率” |
| 1FPS | w24 90 帧 in-stream 1.000；含尾 .817；p95 14.86s、max 27.1s | 不是准确率，但也是硬线；平均贴线，尾部无余量 | “仅流内平均达标，含尾不达标” |
| 整体 | 完成度自评约 62%，NO-GO | 没有独立测试集 | “未验收” |

### 3.2 r896 审计里会让数字虚高的 bug（状态只按报告）

- **W3-EV-01/02/03（calibration）**：只读顶层目录→所有按会话分层的报告读成 0 份；以“有报告的样本”为总体→漏报标签被静默丢掉、标签外报告当负样本；失败/空分析报告被当 100% 置信→失败风险样本可拿 ECE=0、Brier=0。CODE_AUDIT_r896_MASTER§2 写 23:25 时“未开工”；00:10 的 FIX_W3_EVAL_r896§二报已修（16 新回归、相关 473 passed），但仍只是修复报告、不是验收，且当时全量有 7 红属别批在改。§3.1 的 .4002/.3462/.3952/.4227 是修复后只读 smoke，不是准确率。
- **W3-EXP-03**：experience eval 的 `miss_rate` 不把“失败的风险样本”算漏报，与“失败算答错”相反→低报漏报；总表记已修。
- **S4-02**：真实 benchmark 的 usage 被适配器写死为 None→tokens 恒 0，台账把估算当实测（r895 API 复跑 tokens=0，估算 124,250）；总表记已修。
- **P2 轮（01:57 报告）**：audit-bench 报 17/17 处置（fixed 16 / already_fixed 1，新回归 16 passed，相关 313 passed、2 skipped）；MB-01 尺度双轴条件、MB-02 空框 parse、MB-04 error usage、MB-05 pilot 缓存复用、MB-07 实测 token 与台账同价等已先红后修。仍是修复报告，未验收；MB-09 库 API 已修但 scripts 的 `--pilot` 未接 before_full 回调。其他 P2 线仍在进行；00:15 截点曾写“P2 未清”，以本条为准。
- **应用内旧尺**：B10 说明 benchmark 包先落盘旧 GT v1，读旧尺会把最佳值从 .3984 抬到 .4674、+3px 抬到 .4852→.3032。UI 虽已标注，数字仍是旧尺。
- **第二轮修复**：CT-01 预算门在 00:10 另有 FIX_CT01 报告（9 新回归，13 文件 297 passed, 2 skipped），未经 lead 复验；W3-EV 同晚在修。**不要把这些“已修”写成“已验收”。**

### 3.3 正确写法与硬线现状

- 报数字必须带五件套：**尺子名（旧 GT v1 / GT v2 / pilot15）、样本量、分母/TP、“in-sample 还是 retrospective”、是否独立、能不能验收**。没有独立测试集，一律写“开发探针/回归”，不写“准确率达标”。
- 原硬线（GOALS_r879 §0）：干净独立 test 检测 mAP@50 / 准确率 ≥90%；端到端风险漏报 <10%；监控流 ≥1FPS；证据链可追溯、可回滚；禁训练集/旧泄漏/伪标签冒充 GT。现状：bbox 最好 in-sample .3984（旧尺 .4674）；r785 回溯 6.45% 统计不过、无独立 gold；吞吐流内 1.000 但含尾 .817；证据链未收口。**四项都没有按独立口径达标，整体仍 NO-GO。**
- 一句话给用户：**“加 Kimi 后 84.51%”只是 15 张 pilot 的同集探索，不是准确率；真实可对外的是“56 张 GT v2 in-sample AP50 .3984（AI 共识 GT，非 gold，非验收），离 90% 硬线还差 50.2pp”。**
- 要真正说“达标”，最低需要：新未用池、预注册指标与阈值、独立人工双标 gold（或至少独立人审抽样）、冻结配方后不再看 test；风险样本要大到 Wilson 上限 <10%（约百例级），bbox 要有足够的 dense / 小框样本。拿到这些之前，继续在同一批 56 / 71 上调参只是过拟合，不能叫提升。本复盘未重跑任何模型请求或测试，除注明 FIX 报告外均按落盘文本。

状态补记（00:39 后更新）：00:10 的 6 项收尾均有落盘修复报告；随后第二轮全量 pytest（`full_pytest_r896_round2.txt`，125.78s）为 **3736 passed, 2 skipped, 2 xfailed**，commit `2edce92`（2026-12-22 00:39:18，分支 1221night，提交说明“91/91 IDs, 87/87 unique”）已落盘。但 PIPE-01 仍只有 UI 侧可选 camera_id（默认 per-upload scope），真 RTSP / 完整摄像头会话未验；**没有新增独立测试集，模型准确率口径与 NO-GO 结论不变**。本文件主体仍按 00:15 的模型与口径证据。

主要依据：HANDOFF_r901、GOALS_r879 §0、MODEL_ACCESS_r873 §5、LEAD_SESSION_r902_LOG、CODE_AUDIT_r896_MASTER §0–§2、FIX_W3_EVAL_r896 §二/§四、METRICS_WEAK_r894 §1（B1–B10/M1–M4/R1/R2/R6/T1/T2）、vlm_bench_r865 各 REPORT（kimi/ds/qwen_local/glm4v/gemini_lite/local_big §10/cc_vision TABLE_r872）、qa/risk71_real_r895 §0/§7/§8、e2e_union_zoom_r834、alt_vlm/glm56 与 minimax56、blind_v2_model_consensus_gold_r761、RETRO_TOKENS_r896 §2（开发会话模型名单）、RETRO_PROCESS_r896 §6（00:36 状态补记）。
