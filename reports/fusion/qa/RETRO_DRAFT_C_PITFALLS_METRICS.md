# RETRO_DRAFT_C — 踩坑全集、准确率真相与多路融合研究

> 并行草稿 C（只写本报告，不改代码、不 commit、不删数据）。用途：给 lead 的最终复盘提供「坑 + 数字口径 + 融合研究」这一路素材，与其他草稿互补比较。
> 材料截止：2026-12-22，r896 第二轮收口之后。所有数字都能在 §7 证据索引中回查。
> 脱敏：不写 API Key/token 凭据/cookie/学号/姓名/用户名/内网地址；文中的 token 均是用量计数。
> 一句话读法：**修复让工程可信；融合研究有价值；但准确率没有任何一项按独立口径达标，整体 NO-GO。**

## 0. 先给读者的六句话

1. 这个项目真正的成果是「一套可演练的安全识图工程系统 + 多模型/多路融合研究框架 + 一次彻底的自我审计」，**不是「准确率 85%」**。
2. 目前唯一能对外的主数字是 56 张 GT v2、AI 共识 GT（非人工 gold）、in-sample 的 **AP50 .3984（TP 446/852）**，离 90% 硬线差 50.2pp；风险回溯点估计 6.45% 也因 Wilson 上限 20.7% 和回溯集性质不能算达标。
3. **pilot15 的 84.51% 是 15 张 / 71 框同集 74,637 次搜索的上界**，直搬 56 张只有 .3980；旧 GT 的 .4674 也不能与 GT v2 的 .3984 跨尺比较。
4. Kimi 接入在同集数字上确实有提升（pilot15 .7918→.8451；56 张 GT v2 .3654→.3984），但这些都是 in-sample，而且「换配方重新调参」和「纯加一票」混在一起；正确说法是「有效的离线融合源、有研究价值」，不是「准确率被证明提高」。
5. 工程上，r896 的 430 条审计（P0 5 已修、P1 91 个 ID / 去重 87 已修、P2 334 仅少量顺手修）与 UX 复审（P1 6/6 已修）把最危险的一批问题清掉，全量 **3736 passed / 2 skipped / 2 xfailed**。这是工程可信度的提升，**不等于**准确率达标。
6. 下一步不是继续在 56 / pilot15 / r785 上刷分，而是**新未用池 + 预注册 + 独立人工金标 + 置信区间**的独立验收申请；在那之前所有「准确率」只能叫诊断/探索。

## 1. 独立测试集专章：为什么「看起来 85%」和「真实能力」差了 44 个点

### 1.1 现在手里到底有哪些「集」

| 集合 | 规模 | 标签来源 | 调参用途 | 性质与能做的事 |
|---|---|---|---|---|
| pilot15 | 15 图 / 71 container | 用户确认的 Kimi 预标 | 是：权重、逐源阈值、iou、conf_type 全套搜索，74,637 次评测 | in-sample 探索上界；只能讲「在 pilot 上可到多少」 |
| 56 张 GT v1（旧尺） | 56 图 / 439 container | r786 AI 预标，r818 审计 8 图 251 框：major 4、minor 3、ok 1 | 是：41 个含 Kimi 源组合 + 多 seed 精修约 24.5k 次 | 旧尺，已退役；旧值已系统性高估 |
| 56 张 GT v2（主尺） | 56 图 / 852 container | r871 用 AI 共识修补 4 张 dense 图；非人工 gold，部分票源与被评模型同族 | 是：56 已多轮调参，4 张按审计挑出非随机 | 当前主诊断尺；**in-sample，非验收** |
| clean52 | 52 图 / 284 container | GT v2 去掉 4 张 dense 图（52 张逐字节未变） | 是 | 诊断子集；不是独立集，**.6954 也不能叫准确率** |
| dense4 | 4 图 / 568 container | GT v2 的 293/245/095/164 | 是 | 小目标专项诊断；95.8% 的 GT 框 ≤40px |
| fresh60 / fresh60b | 60 + 60 图 | DS/Kimi 预标，**无 gold**；已被使用 | 是（r853 后已用） | 只能做跨模型一致性；不能算召回/FP |
| risk r785 | 71 图（阳性 31 / 阴性 40） | 42 条 AI 三模型共识 + 29 条用户裁决，`human_double_annotated=false`、`acceptance_ready=false` | 是：prompt / zoom / 阈值都在其上迭代 | 回溯诊断集，**禁止再调参**；无独立 gold |
| risk71 真模型 r895 | 同上 71 图 | 同上；GLM-4V-Flash 真跑 | 否（未调阈值） | 开发探针；仍回溯，不能验收 |
| 线上 feedback | **n=0**（event_reviews 0、human_review_actions 0；events 7 全 simulated） | 无 | — | 线上准确率只能报 null |
| 应用内 benchmark | 默认读 56 张旧 GT v1 | — | — | UI 已标「已过时」并补 GT v2 行；「应用内 AP50」要带尺子名 |

**结论先行：现在没有任何一个「独立、未参与调参、未看过、有人工金标」的 test。** 56 / 52 / pilot15 全是 in-sample；fresh60/60b 无 gold 且已用；r785 是回溯；线上 n=0。所谓「独立测试集专章」本质上是**没有独立测试集**的专章——这一点必须在最终报告第一页写清楚。

### 1.2 逐条数字台账（数字、分母、条件、能说什么）

| 指标 | 数字与分母 | 来源/条件 | 能报什么 | 不能报什么 |
|---|---|---|---|---|
| pilot15 含 Kimi 最佳 | **.8451**，TP 63/71，preds 252 | r836；同集 74,637 次搜索，GT 为 Kimi 预标后用户确认 | 「in-sample 探索上界」 | 「准确率 84.51%」「接近达标」 |
| pilot15 无 Kimi | **.7918**（默认）/ **.7951**（搜索上界），TP 61/71，preds 904 | r816；逐源调参；bootstrap 95% CI [.6086,.9578] | in-sample 对照锚点；可说明调参乐观程度 | 独立成绩；.7951 与 .7918 的差别（P=.884）当真实提升 |
| pilot15 LOO 去 Kimi | **.7224**（TP 56，preds 229） | r836；固定最优配方只删 Kimi，不重调 | 「固定配方下 Kimi 单源贡献大」 | 「无 Kimi 只能到 .7224」（无 Kimi 可达 .7918/.7951） |
| pilot15 直搬 56 | **.3980**，TP 244，preds 1501 | r837；配方不调参搬到 56 | 「同集过拟合，换集掉 44.7pp」 | 任何泛化声称 |
| 56 张旧 GT v1 含 Kimi | **.4674**，TP 255/439，preds 1424 | r837；旧 GT + 约 24.5k 次同集搜索 | 只作历史旧尺 | 与 .3984 并列、说「提升了/退步了」 |
| 56 张旧 GT +3px | **.4852** → GT v2 **.3032**（TP 341） | r844 / r871 | 「+3px 是旧松框红利」的教训 | 任何对外收益；不应启用 |
| 56 张 GT v2 含 Kimi 最佳 | **.3984**，TP 446/852，preds 1424 | r871；AI 共识 GT、in-sample | 当前唯一主口径诊断值 | 「准确率 39.84%」「验收」 |
| 56 张 GT v2 无 Kimi 重搜 | **.3654**，TP 487，preds 3156 | r871；同预算 no-Kimi 重搜 | 同行对照；差 +3.30pp | 净 Kimi 因果效应（换配方了） |
| 56 张 GT v2 无 Kimi r817 | **.3390**，TP 490，preds 3531 | r871 | 历史锚点 | 与 .3654 混写 |
| clean52 含 Kimi / 无 Kimi 重搜 | **.6954**（225/284）/ **.6192** | r871；GT v2 去掉 dense4 | 子集诊断 | 独立成绩；.6954 与 .3984 互相替代 |
| dense4 含 Kimi / 无 Kimi 重搜 | **.2712**（221/568）/ **.3077** | r871；95.8% GT ≤40px | 「无 Kimi 在 dense4 反超」的设计事实 | 「加 Kimi 一定更好」 |
| oracle 覆盖 GT v2（6 方法并集） | **66.08%**，563/852；旧尺 74.26%（326/439）；全 10 源 73.9%（630/852） | r871 / r887；任意源 IoU≥.5 即算覆盖，**不排序、不扣 FP** | 「并有覆盖上限，离 90 仍远」 | 「oracle AP」「多投票可到 66%」 |
| Kimi 单模 bbox56 | **.4044**，TP 220/439，preds 845 | r865；旧 GT v1 + 统一 prompt + temp=1 单次；88.75s/req，p95 239.26s | 「横评最强单模，但非验收；不能在线」 | 与 GT v2 的 .3984 并列；与 r837 的 Kimi-only .3157（旧 prompt）混用 |
| DS latest bbox56 | **.1628**（TP 102/439，preds 493）/ **.2360**（TP 132/439，preds 780，显式归一化措辞） | r865；旧 GT v1；两套 prompt 不同 | 「措辞小增益仍远不达标」 | 把 .2360 当「模型升级」 |
| qwen3-vl:8b 56 张 | GT v2 **.0782**（TP 115/852，preds 368）；旧 GT **.1486**（TP 112/439）；dense4 .0042；clean52 .2316 | r895；56/56 全量，parse 98.21%；全 56 请求 2h39m | 「只适合离线低质量兜底，不建议投入」 | 「12 张 .3032 有希望」（小样本子集） |
| qwen3-vl:8b 12 张 | **.3032**，TP 44/109，preds 74 | r865；2 张 dense 主导 | 只作历史过程值 | 与 56 张并列 |
| risk r785，union+zoom | **2/31=6.45%**，Wilson 95% CI [1.79%,20.72%]；gated repr 2/31 | r900；回溯集，无独立 gold | 「点估计过线，但统计不达标」 | 「风险漏报 6.45% 达标」 |
| risk r785 其他 | union 3/31=9.68%；v3.1 4/31=12.9%；v2 12/31=38.7% | r834/r872 | 回溯对照 | 验收 |
| auto 层 | **10/10**，auto FP **0/40**；候选触达 29/31=93.5%；静默漏 2/31 | r834/r900；只有 10 张走 auto | 「auto 子集精度」 | 「系统总体准确率 100%」 |
| 阴性自动 FP 整体 | **13/40=32.5%**（Wilson [20.1,48.0]）；any-tile 15/40=37.5% | r834/r900；多数进人审，不是 auto 告警 | 分层报 FP | 把 auto FP 0/40 当总体 FP |
| per-type（gated r834） | reagent 18/18（P62.1%，FP11）；spill 6/6（P42.9%，FP8）；packaging 3/5（R60%）；heat 3/3（n=3，仅探索） | r834 | 小支持数分层 | heat「达标」；packaging 达标 |
| risk71 真模型（GLM-4V-Flash） | 主跑 **5/31=16.13%**，FP 25/40=62.50%；API 复跑 **7/31=22.58%**，FP 27/40=67.50%；parse 71/71；p50 4.348s，p95 16.491s | r895；r785 回溯；同一模型同 prompt 两次就漂 ±2 条 | 「一次运行的开发探针，A/B 都报」 | 只取较小的 16.13%；跨 prompt 与 r865 的 38.7%/80% 比 |
| calibration（修复前） | 失败/空报告被当 100% 置信 → ECE=0、Brier=0 | r896 W3-EV-03 | 「旧 ECE=0 是 bug 产物」 | 任何「完美校准」 |
| calibration（修复后 smoke） | iter_v13 43 份 ECE .4002/Brier .3462；final 43 label/42 sample/1 failed，ECE .3952/Brier .4227 | FIX_W3_EVAL_r896 | 校准诊断 | 准确率；验收 |
| 应用内 benchmark | 默认旧 GT v1；UI 已标过时并写 GT v2 .3984；r892 8 张 glm AP0 | r886/r892 | 带尺子名的 UI 数字 | 直接叫「准确率」 |

### 1.3 「正确说法 vs 当时错说法」

| 当时流传的说法 | 为什么错 | 现在应说 |
|---|---|---|
| 「含 Kimi 多路融合 84.51%，离 90 就差 5 个点」 | 15 图 / 71 框、同集 74,637 次搜索的上界；直搬 56 只有 .3980；GT 是 Kimi 预标 | 「pilot15 in-sample 探索上界 .8451，不是准确率，不能验收」 |
| 「修完 GT 后从 .4674 掉到 .3984，方法退步了」 | GT 从 439 变 852；旧 GT 漏了 413 个容器且框偏松；是换尺不是退步 | 「旧尺 .4674 退役；新尺 .3984；方向是旧值被高估」 |
| 「oracle 66.08%，说明多投票/融合能到 66%」 | oracle 是全源并集覆盖，不排序不扣 FP；33.9% 的 GT 无任何源覆盖 | 「并集覆盖上限 66.08%，不是 AP，不是模型成绩」 |
| 「加 Kimi 后 56 张从 .3654 抬到 .3984，Kimi 有效 +3.3pp」 | 两者都在 56 上调过参；含 Kimi 用了新搜索，无 Kimi 也用了同预算重搜但配方不同 | 「同集对照 +3.30pp，有研究价值，不能当独立提升」 |
| 「无 Kimi 56 张只有 .3654」 | 无 Kimi 更早锚点是 .4169（旧尺）/ .3390（GT v2）；.3654 是 GT v2 重搜值；还有 .4290 旧尺同预算 | 「按尺子和配方逐行报，不能只报一个最低值」 |
| 「qwen3-vl:8b 12 张 .3032，本地模型有希望」 | 12 张由 2 张 dense 主导；56 全量 GT v2 只有 .0782、dense4 .0042 | 「56/56 终评 .0782，不建议投入；12 张只是小样本历史」 |
| 「风险漏报 6.45%，已经 <10% 达标」 | 2/31，Wilson 上限 20.7%；r785 是回溯集；无独立 gold；n=31 一张 3.2pp | 「点估计过线，CI 上限 20.7%，不能 claim <10%」 |
| 「auto 10/10、auto FP 0/40，系统很准」 | auto 只有 10 张，其余走人审/无候选；整体阴性自动 FP 13/40=32.5%；静默漏 2/31 | 「auto 子集精度，不是总体正确率」 |
| 「risk71 第一次 16.13% 比 API 复跑 22.58% 好」 | 同模型同 prompt 同 workers，仅是 run-to-run 采样抖动 | 「两次都报：5/31 与 7/31；不挑较小值」 |
| 「calibration ECE=0，完美校准」 | 修复前失败/空报告被当 100% 置信；分层目录还读成 0 份 | 「旧 ECE=0 是 bug 产物；修复后 .39/.40 也只是诊断」 |
| 「应用内评测 AP50 46.74%，是项目准确率」 | 默认读旧 GT v1；+3px 旧红利；同集调参 | 「要带尺子名：旧 GT .4674 vs GT v2 .3984，均 in-sample」 |
| 「GLM 风险 38.7% 漏 / 80% FP 是最新成绩」 | 那是 r865 prompt v3.1 的值；r895 用默认 mini-v1 prompt 得 16.13%/62.5%，prompt 不同不可比 | 「同一模型不同 prompt；r895 是回溯探针」 |
| 「Kimi 单模 .4044，准确率四成」 | 旧 GT v1 + 统一 prompt + temp=1；与 GT v2 .3984 不同尺 | 「最强单模，仅诊断；不能在线」 |
| 「1 FPS 达标＝实时」 | in-stream 1.000 但含尾 .817、p95 14.86s、max 27.10s | 「流内平均贴线，含尾不达标，告警可能是 15–27 秒前画面」 |

### 1.4 为什么不能当验收：五点机理

1. **同集搜索过拟合**。pilot15 的 .8451 来自 74,637 次评测选最大；56 的 .4674 来自约 24.5k 次；risk 的 prompt / zoom / 阈值都在 r785 上定。同一批图上选参再报分，必然乐观。
2. **GT 不是 gold，还可能同源循环**。GT v2 的 HR 基座与共识票来自 Kimi / DeepSeek / MiniMax，与被评的 Kimi-only、v3-only、best 共享模型家族；4 张 dense 图是按审计挑出而非随机；risk 的 42 条 AI 共识 + 29 条用户裁决没有人工双标。
3. **样本量撑不起置信区间**。risk n=31，Wilson 95% 上限 20.7%；oracle 即使全 10 源也还有 26.1% 的 GT 框没有任何源 IoU≥.5。bbox 的 4 张 dense 图占去 568/852 个 GT，是「框不到」不是「排序差」。
4. **口径混用**。旧 GT v1 / GT v2 / pilot15 三把尺，prompt 与采样、n 不同；heat 仅 4 框且不全，不进 AP；per-type heat n=3 仅探索；sample 级不是事件级（没有 track_id，不能叫事件漏报率）。
5. **没有未用池、没有人工复核、许可未清**。fresh60/60b 无 gold 且已用；accuracy estimator 真实 n=0；benchmark56 许可漏 3 张、15 条待回源、`external_release_ready=false`。

**要真正说「达标」，最低需要**：新未用池（模型没见过、调参没用过）→ 预注册指标与阈值 → 独立人工双标 gold（至少独立人审抽样）→ 冻结配方后不再看 test → 报点估计 + CI + 分层（bbox 的 dense 小框、risk 的 per-type / auto 层）→ 风险样本约百例级把 Wilson 上限压到 <10%。这些拿到之前，继续在同一批 56 / 71 上调参只是过拟合，不能叫提升。

## 2. 多路融合 / 模型接入专章：这是研究成果，但不是验收证据

### 2.1 研究资产盘点

- **运行时**：`src/bbox_fusion.py` 的 WBF / union-nms 与 `compute_ap50`（类无关 container，conf 降序贪心匹配 IoU≥.5，all-point AP50，无 conf 截断）；配置 `configs/fusion_sources.json` 记录权重、逐源 conf 阈值、iou、conf_type、count_norm、启用顺序。
- **源池**：8 个候选源、≤4 源约束；后来加入 `kimi_vlm`、`vlm_v3` 并补齐 56 票；foreground 有「我的视觉模型」用户自配源与权重。
- **接入与治理**：`src/model_profiles_r888.py` 多档案 = 一个 API Key + 端点/模型 + `recognition / risk / orchestrator` 三类用途；多个 Key 可增删改、用途可多选；旧 `llm_config.json` 首次迁移；公开视图 / 候选 / 日志 / 备份全链路不泄露 Key。后经 r896 审计发现 PF-01/02/03、MD-01、LLM-03 等绕过与明文落盘问题，已修（见 §3.3）。
- **调度**：`model_dispatcher_r880`、`model_roles`、`dispatcher_llm_r884`；r896 修了 MR-01（roles 未接运行时）、LLM-01/PIPE-03（同 Process 复用串 usage）等。

这些是**真做出来的东西**，应当作为项目的主要贡献讲：它把「用户自己的多个模型」接成一个有用途开关、有降级、有成本护栏、有评测页的体系。问题只在于：**评测口径还不是独立验收**。

### 2.2 融合 / 接入数字逐条核对（含条件）

| # | 比较 | 数字 | 来源 | 条件 | 能报什么 | 不能报什么 |
|---|---|---|---|---|---|---|
| F1 | pilot15 无 Kimi 旧默认 → 含 Kimi 新最佳 | .7918 → **.8451**（+5.33pp）；TP 61→63；preds 904→252（−72.1%） | r836 | 同 15 图/71 框；8 源池 ≤4 源；74,637 次评测；含重新调参，不只是加票 | 「同集新搜索最佳比旧默认高 5.33pp」 | 「Kimi 净增益 5.33pp」——旧默认也是同集调出来的，增益含换配方 |
| F2 | 固定最优配方 LOO 去 Kimi | .8451 → **.7224**（−12.27pp，TP 63→56） | r836 | 不重调，只删源 | 「固定配方下 Kimi 是最大单源贡献」 | 「无 Kimi 只能 .7224」（无 Kimi 可达 .7918/.7951） |
| F3 | pilot15 无 Kimi 搜索上界 | **.7951**（TP 61，preds 904） | r816 / r813 | 同一 15 图；GDINO 权重 1.5；bootstrap CI [.6086,.9578] | in-sample 上界；阈值敏感（OWL .19→.20 掉 .93pp） | 「独立 79.51%」 |
| F4 | 严格全局统一门控 best | **.7579** | r816 | 所有源 conf_thr=0，≤4 源 | 「逐源调参带来的乐观约 3.4pp」的量化 | 最终方案 |
| F5 | 56 张旧 GT v1：无 Kimi 锚点 → 含 Kimi best | .4169 → **.4674**（+5.05pp）；同预算无 Kimi .4290 → .4674（+3.84pp） | r837 | 旧 GT 439；56 已调参；bootstrap 配对差 CI [0.97,8.26]pp（仅 vs .4290） | 同集对照有增量，方向一致 | 独立提升；因果净效应 |
| F6 | 56 张旧 GT v1 Kimi-only | **.3157**（TP 218/439，preds 864） | r837 | 旧 prompt、旧 GT | 单模基线之一 | 与 r865 的 .4044 并列（prompt/采样不同） |
| F7 | 56 张 GT v2：无 Kimi 重搜 → 含 Kimi best | .3654 → **.3984**（+3.30pp） | r871 | GT v2 852；均为同集搜索配方 | 「换 GT v2 后方向仍在，但幅度收窄」 | 「提升 3.3pp 已证明」 |
| F8 | clean52 | 无 Kimi 重搜 **.6192** → 含 Kimi **.6954**（+7.62pp） | r871 | GT v2 去掉 dense4；52 张 GT 未变 | 子集对照方向 | 独立成绩；.6954 是「准确率」 |
| F9 | dense4 | 含 Kimi **.2712**（221/568）< 无 Kimi 重搜 **.3077**（260/568） | r871 | GT v2，4 张 dense，95.8% GT ≤40px | 「dense 上 no-Kimi 反超」的设计事实 | 「Kimi 在任何子集都提升」 |
| F10 | pilot15 配方不调参直搬 56 | **.3980**（TP 244，preds 1501）< 无 Kimi .4169 | r837 | 旧 GT；逐源/像素口径不同 | 「同集配方迁移会掉」的泛化教训 | 「pilot15 可外推」 |
| F11 | 56 张 GT v2 无 Kimi 锚点 | r817 **.3390**；同预算重搜 **.3654** | r871 | 两套不同无 Kimi 配方 | 两行都报 | 只取 .3390 说「无 Kimi 很差」 |
| F12 | 单模型横评（统一 prompt，旧 GT v1） | Kimi **.4044**；Qwen3.8-Omni .3049；nemotron .2391；DS-vision .2202；DS latest .1628（归一化 .2360）；qwen2.5vl .0117；GLM-4V-Flash **.0000** | r865 | 旧 GT、56 张（gemini 12 张）；Kimi temp=1 单次 | 「单模最好也只有 .4044，远低于 90%」 | 与 GT v2 的融合数字并列排序 |
| F13 | oracle 覆盖 | GT v2 6 方法 **.6608**；旧尺 .7426；全 10 源 .739；Kimi+v3 仅 .478 | r871/r887 | 并集覆盖、不排序、不扣 FP；245 36.8%、095 46.8% | 「多投票的上限卡在覆盖，不是排序」 | 「oracle AP」 |
| F14 | 风险横评（r785 回溯） | GLM 38.71%/80%（r865 prompt v3.1）；DS latest 12.9%/22.5%；qwen3b 12.9%/97.5%；r895 GLM 默认 prompt 16.13%/62.5% | r865/r895 | 都说 r785 回溯；prompt 版本不同 | 回溯探索 | 跨 prompt 排行；验收 |

**读法**：F1/F5/F7 是同一故事的三把尺：加 Kimi / 换配方有意义，但幅度随尺子变化（+5.33pp→+5.05pp→+3.30pp），而且「重新调参」「换 GT」「换子集」始终混在一起。最诚实的一句是：**Kimi 是一个有贡献的离线融合源；当前没有证据把它写成「准确率提升」的因果结论。**

### 2.3 可以报什么、不可以报什么

可以报：
- 「我们搭了 8 源、≤4 源、WBF + 逐源门控的多路融合运行时，以及多模型档案/用途路由/成本护栏」——有代码、有测试、有页面。
- 「在 pilot15 上，无 Kimi 旧默认 .7918，含 Kimi 新最佳 .8451（in-sample 探索上界）；LOO 去 Kimi 掉到 .7224」。
- 「换 56 张旧 GT、再到 GT v2，含 Kimi best 的 in-sample AP50 为 .4674 → .3984；无 Kimi 同预算重搜为 .4290 → .3654；方向一致但幅度收窄」。
- 「GT v2 下**当前这 6 个方法**的并集覆盖只有 66.08%，说明在现有来源之间再加票/融合/重排不足以到 90%；要提分须加更准的源或人工框，且不能保证一定可达；dense4 无 Kimi 反超，说明收益是结构性的而不是普适的」。
- 「单模横评 Kimi .4044 最强，但仍不到硬线的一半，且 88.75s/req 不能在线」。

不可以报：
- 「准确率 84.51% / 85%」「加 Kimi 准确率提升 5.33pp」「已证明 Kimi 有效」「56 张 .3984 是验收成绩」「oracle 66% 可达到」「按这套配方换新图也差不多」。

### 2.4 如何申请独立验收（给 lead 的可操作建议）

1. **先冻结**：把当前配方（源、权重、conf 阈值、iou、conf_type、count_norm、prompt 版本、坐标归一化规则、后处理）写成 manifest + hash，签名后封存；之后只看 test，不再改。先把 pilot15 / 56 当 dev，不再在其上调参。
2. **找未用池**：需要真正没被任何搜索碰过的图。fresh60 / fresh60b 已经用过，不能算；若没有，就公开说明「无法独立验收」，不要把 fresh 冒充满。新图预计要覆盖 dense、小瓶（≤40px）、不同场景、不同设备；数量以能给出有意义的 CI 为准，不能只凑 15 张。
3. **人工金标**：独立标注者（不是调参者、不是模型）双标 + 分歧仲裁；至少抽检核心子集。GT 的 provenance 写清「谁标、依据、置信度、可否发布」。bbox 用 IoU 口径；risk 用 yes/partial/no + 类型标签；保留人工不确定项。
4. **预注册**：指标（AP50 / 漏报 / FP / 每类支持数）、分母（label 总体，失败样本如何算）、阈值、评价层级（sample 还是 event）、CI 方法（Wilson / bootstrap）、排除规则、是否分层报告，全部在开跑前固定并公开。
5. **一次机会 + 全部报**：test 只跑一次。不论结果好坏，都报点估计、分母、n、CI、分层（dense / clean、per-type、auto 层 vs 整体）、运行成本与延迟；失败样本不许丢，A/B 两次结果都报；不允许「挑较小的那个」。
6. **验收门槛**：bbox ≥.90 且 CI 下限过线；risk 漏报 <10% 且 Wilson 上限 <10%（约百例级阳性才能做到）；同时满足才叫达标。若达不到，就如实说 NO-GO 或改目标。
7. **风险侧特别提醒**：r785 已参与 prompt / zoom 设计；fresh60b 无 gold。下一步应先人审 fresh60b 的 40/60 阳性（尤其 packaging 35、DS-only 15），拿独立人审后再谈 FP/召回，而不是再调阈值。

## 3. 踩坑全集（现象 → 根因 → 教训 → 现在怎么防）

> 与原 90 条同源但重写：每条带「教训落在哪里」；r896 审计 ID 可回 `CODE_AUDIT_r896_MASTER.md`。已修 ≠ 已验收；下面「已修」只指有 FIX 报告 + 相关回归。

### 3.1 数据泄漏、GT 与评测口径（最贵的一类）

| # | 现象 | 根因 | 教训 | 现在怎么防 |
|---|---|---|---|---|
| C1 | pilot15 .8451 被当能力；直搬 56 只有 .3980 | 同一批图选权重、阈值、iou 再报分（74,637 次搜索） | 搜参集 ≠ 测试集；每个数字带「谁选过参」 | 对外只写 in-sample 上界；GOALS §0、METRICS B4 |
| C2 | 旧 GT .4674 → GT v2 .3984 被读成「退步」；+3px .4852→.3032 | 旧 GT 漏 413 框、框松；+3px 是松框红利 | GT 一变，全部重算换尺，方向不定 | 旧尺退役、+3px 关闭；GT v2 为唯一主尺 |
| C3 | 写回路径绕过泄漏闸门（W3-EXP-01 P0）：人工纠错 test 图可把其标签写进 experience | check_no_leakage 只在 build() 调，record_correction 新入口没调 | 防泄漏要拦所有入口，并用 canary 证明检查器会抛 | 已修（6 新回归）；入口级 canary |
| C4 | 「经验增益 +4~7pp」：59% 来自 3 张图、统计功效 1.5%、阶梯后只剩 1.2pp 噪声 | 零样本 prompt 47 字符 vs 经验包 4515 字符，混了任务说明与人工经验 | 对照只变一个变量；小 n 显著不等于显著 | 经验阶梯 8 变体作诚实基线 |
| C5 | qwen3-vl:8b 12 张 .3032 → 56 张 GT v2 .0782 | 子集由 2 张 dense 主导；旧 GT 不同尺 | 只报同尺、完整 n；过程数字不对外 | 只记 56/56 .0782；12 张仅历史 |
| C6 | risk 6.45%、auto 10/10、heat 3/3 被说成达标 | 点估计过线但 CI 上限 20.7%；auto 只有 10 张；heat n=3 | 点估计过线 ≠ 过线；先报层再报 n | 一律带 CI 与层；小支持仅探索 |
| C7 | oracle 74.26% / 66.08% 被当「多投票可达」 | 并集覆盖不排序不扣 FP；33.9% GT 无源覆盖 | 覆盖上限不是 AP，也不是模型能力 | 只写「覆盖上限、不是 AP」 |
| C8 | GT 是 AI 共识非 gold；benchmark56 许可漏 3 张、15 条待回源、`external_release_ready=false` | GT 是模型预标/共识/用户裁决混合；许可先落盘后审计 | GT 要 provenance；数据卡写谁标、可否发布 | 数字带「AI 共识、非 gold、非验收」；许可未清不外发 |
| C9 | 线上准确率被当有数据 | accuracy estimator 真实库 n=0，events 7 全 simulated | 别用本地估算冒充验收 | 输出必带「本地估算、非独立验收」；漏报不可估计 |
| C10 | 把多帧当多事件、把 sample 当 event | 无 track_id/事件 ID；EVALUATION_PROTOCOL 固定 `evaluation_level: sample`、`event_level_available: false` | 指标名与评测单元绑定 | 输出字段白名单；无事件级证据不写「事件漏报率」 |
| C11 | fresh60 一致性当准确率；fresh60b union 40/60 当召回 | 无 gold；DS↔Kimi .4434/.4339；+4px 不对称 .4917/.3666 | 一致性只能说明看到了相似东西 | 不把 fresh60 当验收；不把一致性换算成 90% |
| C12 | 应用内 benchmark 还是旧 GT v1（heat 仅 4 框不全） | 基准包先于 GT v2 落盘；读旧尺 | 数据和显示必须同版本 | UI 已标旧值过时并写 GT v2；切 GT v2 sidecar 仍建议 |

### 3.2 评测脚本与统计 bug（「跑出数」不等于「数对」）

| # | 现象 | 根因 | 教训 | 现在怎么防 |
|---|---|---|---|---|
| C13 | 真实 benchmark usage 被写死 None，tokens 恒 0；台账把估算当已测（S4-02） | make_benchmark_llm_call 包装丢 usage；下游把估算写成实测 | 测的是「成功且有 usage」还是全部样本？估算不得冒充实测 | 已修；risk71 并列 A 91,214 真 usage / B 0 包装丢 |
| C14 | 预算门「设置了照跑」（CT-01） | `max_cost_usd_per_execution` 无消费者；plan 也不拦 | 只存不读的配置=假开关 | 已修：check_budget、未知价 fail-closed、402、逐请求 gate；残余：并发 overshoot ≤w−1、旧直连无逐次计量 |
| C15 | calibration 失败/空报告当 100% 置信 → ECE=0、Brier=0（W3-EV-03） | `_sample_confidence` 对空 findings 返回 1.0 | 缺数据不是满分；失败先单列 | 已修：analysis_errors → None + failed_samples 单列 |
| C16 | calibration 只读顶层 → 分层报告 0 份（W3-EV-01）；以「有报告」为总体（W3-EV-02） | `_load_run` glob 顶层；漏报标签被丢 | 分母必须是 label 总体；读报告要递归并按 sample_id；重复 ID 显式失败 | 已修；16 新回归，相关 473 passed |
| C17 | 置信门把候选丢光却可能返 clean；guard 说 human 但 frame 仍 human_required=False；gateway 与 guard candidate 集合不一致也不报（W3-EV-05/06/07） | 多道 gate 各看各的字段，无 cross-check | 候选集合不一致必须 fail-closed | 已修；强制 human + REASON_GATEWAY_MISMATCH |
| C18 | YOLO 加载/推理失败被当「0 个物体」且 ok=True（W3-EV-04）；experience miss_rate 不把失败风险样本算漏报（W3-EXP-03） | 工具错误被吞；口径与「失败算答错」相反 | 工具错误要冒泡成 ok=False；失败在 recall 里是 miss | 已修 |
| C19 | κ 声称「确实一致」但 CI 重叠；Fleiss κ 行校验 `or True`、缺票仍算分母（W3-EV-08/09）；rejected 错别字仍污染 FPR（W3-EV-10） | 只按点差 >.05；校验空操作；先判白名单再判 status | 统计先验输入合法性；说「更一致」要配对 Δκ CI 下限 >0；状态优先于标签格式 | 已修（ValueError；先 rejected 单列） |
| C20 | benchmark 延迟/并发建议只用成功样本；失败越慢平均成功延迟越小 | `latencies` 只取 ok | 计时要有分母；推荐并发要用失败分布 | P1 在清单，未修；引用 r878 推荐并发须带此边界 |
| C21 | 报告正文写死 N_TOTAL=43 / N_NORMAL=25 与结论，`--limit` 后自相矛盾（W3-EXP-02）；消融「full」其实只留 8/16 条（W3-EXP-04） | 手抄常量；compact 截断未校验 | 报告数字从结果算；分组要有 hash/条数校验 | 已修 |
| C22 | 同模型同 prompt、temperature 0，risk71 两次 5/31 vs 7/31、25/40 vs 27/40 | GLM 输出采样仍非确定（或服务端抖动） | 单次跑动不是能力真值；两次都报 | A/B 并列，不择优；要分布需多次重复 |
| C23 | 加审计字段后 record_hash 0/90 与旧存盘不同，被当回归失败 | 字段变→hash 变是预期 | 加字段会改 hash；保留旧报告、新副本另存 | 新副本另存，旧不动 |
| C24 | parse 成功率高被当准确率高（qwen parse 98.21% 仍 AP .0782；GLM bbox parse 44.64%） | 解析是格式能力，不是定位能力 | parse 与 AP 分开写 | 报告分别列 parse 与 AP |
| C25 | 合法空框 `{"boxes":[]}` 判 parse 失败（MB-02）；坐标 900–1000 被误判归一化（MB-01）；extract_json 取第一个示例块（MB-06）；带 error 的 usage 被丢（MB-04） | 布尔/阈值/解析/统计的边界 bug | 评测脚本自己也要被审；示例对象能冒充答案 | 均在 P2，未逐条修（已记录；MB-01/02/06 会直接影响 AP 与 parse_rate） |

### 3.3 代码 / 事实 / 并发 / 安全

| # | 现象 | 根因 | 教训 | 现在怎么防 |
|---|---|---|---|---|
| C26 | 任意本机 JSON 可读（S4-01 P0）：record_id 当路径，绝对路径分支可读项目外 .json | ID 与文件路径没分离；接口默认信任路径 | 读文件 API 必须 allowlist / 根目录 containment | 已修：allow_path=False 默认拒 + session roots containment；7 回归 |
| C27 | crop 复检清空已确认 ppe_missing 0.8（A-01 P0）：crop 最小 JSON 重建 facts | 补证据时 replace 而非 merge | 补证据是 merge，按身份保留旧字段 | 已修：_merge_facts_after_tool；含 A-02..04 共 14 回归 |
| C28 | 中文别名子串：无水硫酸铜→硫酸、丙酮酸→丙酮、乙醇胺→乙醇；反向「水」命中双氧水（W3-LAB-01 P0 / 06） | 无词界/整名匹配 | 中文实体用整名 + 限定词 + 白名单；别名的负例测试 | 已修（CJK 整名 + 白名单）；W3-LAB 06/03/04 二轮已修 |
| C29 | VLM 自报名 + 任意含「瓶」+ 库存名 = confirmed 并伪造 label_text（W3-LAB-02 P0） | 把 VLM 自报当 OCR 标签 | VLM 自报不是 OCR；来源与确认级别分开 | 已修：VLM 分支一律 vlm_unconfirmed |
| C30 | 严重度 max(SEVERITY_RANK) 选反，high 被 medium 盖掉（RULES-01）；「无明火」被当热源（RULES-02） | 排序方向假设错；中文否定没窗口 | 排序显式化 + 单测；规则文本匹配要看否定 | 已修 |
| C31 | 政策 41 个「可调」参数 26 个 gate 从没读；DECISION_POLICIES 允许 risk，消费者把非 human_review 全映 suppressed（A-05/POLICY-01/02） | 配置字段只存不读；枚举语义没在唯一入口兑现 | 新字段 grep 消费者；枚举语义要有唯一入口 | 已修（+56 回归，447 passed） |
| C32 | local_only 三种绕过：多图直连、只看 kind==local 不校验 host、用字符串前缀冒充本机回环地址；远程 http 无警告、Key 与图片明文出网（LLM-03/MD-01/PF-01/02） | 用字符串前缀判「本机」；容器/协议/直连各走各的 | 本机判定要 URL 解析后 host 精确 + scheme 限制 | 已修 |
| C33 | 监控流 API 接受任意 URL/本地路径（SSRF + 任意本地视频抓帧）；URL 里的凭据进 repr/日志（VID-01） | 无 host allowlist、无 session 根；日志未打码 | 监控流要 allowlist、本地 path 要根、日志打码 | 已修（+VID-02/04/06） |
| C34 | PPE 默认豁免（UI1-01）：「高危实验」默认不勾→静默豁免 PPE，结果页从不回显 | 安全开关默认值不保守；豁免不显示 | 安全默认必须保守；豁免要显示 | 已修：默认勾选 + 豁免 warning |
| C35 | 登记表并发写丢更新（S3-02：40 并发只留 30 条）；YOLO 纠正台账 30 线程只剩 2 条（S3-05，P2）；shadow ledger 跨实例无文件锁（W3-SH-13，P2） | 读改写无锁、非原子写、损坏被当空 | 共享 JSON 要锁+原子写或换库；损坏不能安静当空 | S3-02 已修；S3-05/W3-SH-13 在 P2 未修 |
| C36 | 同 Process 复用累积 usage/routing；第二次分析串入第一次的 calls/usage（LLM-01/PIPE-03） | 从实例累计值取报告 | 按 run 归零/拷贝 | 已修 |
| C37 | 慢任务/在飞任务无超时：VLM 挂死占槽、stop 阻塞、drain 无限等；adapter 不校验 schema（ST-01/RT-01..03） | 无 timeout/cancel/槽回收；外部结构没 schema | 所有并发路径要超时+取消+槽位回收 | 已修（84 passed） |
| C38 | 告警防抖三坑：默认 camera 跨上传共用；r893 锁补丁没落主线；缓存/合并帧重复计 streak | 「独立帧」定义不明；副本验证 ≠ 主线合入 | 锁要跨实例；多实例共享 state；父 agent 必须在主线重跑 | r895 修（scope=upload:<id>，6 回归）；r893 补丁未 apply 的教训留在 SWARM |
| C39 | 影子账本 verify 默认 recover_tail=True 先删坏尾再验（SH-03）；rollback 先截 ledger 后读 queue（SH-02）；只回滚 ledger 不回滚 heat/debounce/人审（ORCH-01） | 验链不纯只读；回滚无序；多份状态没一起回 | 验链只读、修复显式 opt-in；读全→备份→原子 replace→失败恢复 | 已修；完整 EA-08/09/10 仍有 xfail（告警未进 hash 链、回滚不撤告警、verify 自动治好坏尾） |
| C40 | rejected 被复核/降级/apply_rules 复活成 uncertain（A-02/SO-01/W3-MISC-03）；回滚到旧版被当草案撤回（S3-01） | 状态机不自单调；界面状态没读回真实版本 | rejected 是单向终态；两阶段提交；UI 读回真实 | 已修 |
| C41 | frame_meta 深度 6 先 str(dict) 导致 forbidden key 漏过滤（SH-01）；扩展危害「任一 false 即无危害」（EV-01）；裸对象 guard 判 ok（EV-04） | 脱敏在深度处退化为 repr；三态逻辑写错 | 脱敏覆盖任意深度；全看到 false 才 suppressed，缺证据人审 | 已修 |
| C42 | adapter 只映射 items+reagent_checks，ppe/flammable/packaging/container 永远 no_rule_candidate（EV-09）；VLM 自报链一路静默降级 | 不支持类型应显式标注而非说「无候选」 | 不支持要显式 `adapter_unsupported_risk_type` | 已修（25 新回归，598 passed） |
| C43 | 规则/证据的大量「细节」P2：OCR 已读到标签但 label_precheck 说 missing 仍 confirmed（RULES-03）；矛盾事实被判 rejected 不是 uncertain（RULES-05）；goggles 任意框豁免、OCR 0.11 分仍确认（W3-LAB-09/10，已修） | 多份规则各写各的；否定/不确定没词界 | 安全结论在矛盾时不能偏向「安全」；一个事实只有一个真相 | 多为 P2 未修；W3-LAB 09/10 二轮已修 |

### 3.4 工程流程

| # | 现象 | 根因 | 教训 | 现在怎么防 |
|---|---|---|---|---|
| C44 | 长会话 OOM：294MB / 98,318 行 / 1,709 轮，Desktop renderer oom；之后又崩 | 超长会话无分片 | 先落 HANDOFF 再开新会话；历史保留 | HANDOFF_r901；新会话只读 HANDOFF + 关键报告 |
| C45 | 文档数字长期不同步（D01–D09：旧 GT .4674、oracle 74.3%、旧 passed 数…）；到 r895 才 9/9 改完 | 数字没有唯一来源/口径负责人 | 数字改完同步出处；文档要有口径负责人 | DOCS_CONSISTENCY_r895；README 顶部标历史 |
| C46 | r893 报告说「锁已在副本验证 0/12 丢」，主线仍实例锁，直到 r895 才发现 | 子 agent 报告 ≠ 已合入 | 父 agent 必须在主线 grep + 重跑 | lead 复跑；报告必须给主线证据 |
| C47 | 只跑相关测试（43/115/231/821 passed），没有全量；第二轮一度无新全量绿 | 小改只跑局部 | 里程碑必须全量；共享状态/接线/默认值尤其要全量 | 二轮后 3736 passed / 2 skipped / 2 xfailed，commit 2edce92 |
| C48 | 整仓 pytest 误收集第三方 tests，collection 阶段报错；设 `PYTHONIOENCODING=utf-8` 反而让子进程 gbk 解码失败 | 测试环境也是依赖 | 固定 `.venv\Scripts\python.exe -m pytest tests`；写进 README | CODE_AUDIT §0 写明 |
| C49 | 「全量观察 3704 passed / 4 failed」被当可交付 | 3 条是 CT-01 未修、1 条是 GBK flake | 失败先归因分组；不能只看 passed 数 | 修后重跑，不把大部分绿当交付 |
| C50 | 多名 agent 同时改 server.py / ui/index.html，存在覆盖风险 | 共享文件无 owner | 同一文件同一时间只能一个 owner；写范围表 | 第二轮按 owner 独占文件派活 |
| C51 | 并发 agent 报告重复发现 4 组 P1（PT-01=S2-01 等） | 28 路互相没上下文 | lead 去重再派，不按 91 条机械派活 | 去重后 87/87 独立 P1 |
| C52 | Swarm 接活协议噪音大：500 条中 240 接活 / 221 完成 / 39 其他（92% 播报）；早期 89 条审计合规 26、不合规 12 | 协议只播报不校验 | 完成=报告+测试+可接活清单；lead 读文件不只听「成功」 | team_claim_audit；缺一按未交付 |
| C53 | 子 agent 回执署名成 user（2 条）、无父上下文不写「同上」就先干 | 身份未校验；prompt 不自包含 | 回执 member 必须真实子 agent；prompt 就是交接文档 | 每轮 prompt 带目标/文件/写范围/验收/禁止项 |

### 3.5 UX / 反人性（节选）

| # | 现象 | 根因 | 教训 | 现在怎么防 |
|---|---|---|---|---|
| C54 | 首屏被 5 层提醒占满，1440×900 看不到上传区；专家模式一样（UX-02） | 所有提醒常驻、无折叠 | 未配置只留 1 个主 CTA；已配置默认折叠 | 已修；FIX_UX_P1 |
| C55 | 390/360 顶栏塌陷、每页横向滚动（UX-01） | 640 只藏 .crumb 没藏 page-name；药丸 nowrap 撑宽 | 窄屏「删信息」而非硬挤；测 scrollWidth | 已修；六个 tab 实测通过 |
| C56 | 两套模型/Key 入口打架，推荐按钮落到旧单模型（UX-03） | 旧设置与多模型档案并存 | 只留一条主路径 + 显示当前生效模型与来源 | 已修；关系仍在收敛 |
| C57 | 点分析记录回页首看不到结果（UX-04）；mock 同屏「尝试 0 次 / 调用失败 / 调用 3 次」（UX-05）；最终判定与 guard 原始字段并排矛盾（UX-06） | 只在手机滚动；None 原因未分类；UI 读原始而非有效决定 | 跳转后的可见结果才算打开；mock/未启用/真失败/空输出分说；一个状态一个真相 | 已修（UX-05 的 UI 侧二轮收尾） |
| C58 | 失败还标「分析已完成」；视频「有风险帧数」写成「需要复核」；轮询失败一次丢任务句柄（UI4-01/02/03） | 状态/字段口径错；可重复发起付费任务 | 错误优先；label 与算法字段一一对应；付费动作幂等 | 已修 |
| C59 | 选了被拒文件旧文件仍在（UI3-01）；260ms 抢跑（UI3-03）；坏 bbox 仍提交旧框（UI3-04） | state 没 reset；用 setTimeout 猜加载；校验失败不改 state | 失效即清 state；异步 await；校验失败阻止提交 | 已修 |
| C60 | 花费药丸 6 位小数、评测完还写运行中、名称为空红条离框很远、旧接入指引、权重黄条每个 tab 都弹（UX-07..14） | 信息层级与打磨 | 信息密度也是安全；噪声会淹掉真警告 | **P2 8 条未单独修；UX-07/12 仅部分缓解**（UX_REAUDIT §1、K 稿） |

### 3.6 P2 里最该记住的坑（334 条只少量已修；这些不在原 90 条里）

> **状态截点**：本节「未修」列按 2026-12-22 00:40 前快照写。此后已开 P2 清零波（`P2_TRIAGE_r896.md` + 各 `P2_FIX_audit-*_r896.md`）：例如 bench 线 MB-01/02/04/05/07 已先红后修、MB-09 CLI `--pilot` 回调未接，部分其它线已补修或 handoff。**最新状态一律以 P2 产物为准，不要把本表的「未修」当终态。**

| P2 ID | 坑（现象） | 为什么危险 / 教训 | 状态 |
|---|---|---|---|
| MB-01 | 像素框最大分量在 900–1000 被误判为 0–1000 归一化，整图框被重新缩放 | 会直接改 AP/TP 与排序；坐标协议必须优先 | 未修 |
| MB-02 | 合法空框被当 parse 失败 → parse_rate 被拉低 | 会误导用户去修解析、误判模型不稳 | 未修 |
| MB-03 | 跨源 302 转发 Authorization: Bearer | API Key 可被带到第三方 / 日志；r883 P2-11 仍在 src 副本 | 未修 |
| MB-05 | pilot 图在全量里重跑一次，顶层 token 只算全量 | 用户多付一次调用，预算/成绩口径错 | 未修 |
| MB-07 | 同一次评测两个 cost_estimate 口径不一致（差 2.67 倍） | 用户不知道信哪个；钱的问题要单一来源 | 未修 |
| MB-08 | 并发/滞后建议只用成功请求 latency | 失败越慢越乐观；按它扩容仍会排队 | 未修 |
| MB-09 | pilot 校准后的全量预估在花完全量钱之后才生成，没有中途确认 | 违背「测前告知会花钱」；56/71 张昂贵评测反人性 | 未修 |
| CT-02 | 有未知单价调用时 exceeded 永远 False | 未知价模型天然绕过预算门 | 未修（CT-01 修后更显眼） |
| CT-03 | JSONL 一行 token 非整数，`summary("all")` 整体崩、成本面板 500 | 一条坏行打挂整个花费面板 | 未修 |
| S3-05 | YOLO 纠错台账 30 线程并发只剩 2 条 | 人工批准/驳回无声丢失，可追溯人工证据丢失 | 未修 |
| S3-09 | `/api/evidence/verify` 错误 detail 带回本机绝对路径 | 承诺「不回传路径/密钥」但漏值 | 未修 |
| VID-08 | PDF 默认只列 8 条发现、6 条建议，截断无提示 | 交付物被读者当完整清单，第 9 条起被隐藏 | 未修 |
| VID-10 | native_fps=0 时把帧序号当秒，0.17 秒素材标成 4 秒 | 时间线/事件时长虚假 | 未修 |
| VID-16 | PDF 接受报告里任意绝对路径图片并嵌入 | 改报告即可读本机任意图片带出 | 未修 |
| VID-18 | 帧目录默认共用并 cleanup，同名/并发互删互覆盖 | 串帧、报告路径失效、数据丢失 | 未修 |
| W3-BR-03 | CorrectionRecord 缺 correction_id 时多条共享空 ID，approve('') 静默改第一条 | 批量按空 ID 提交会静默改错 | 未修 |
| W3-BR-05 | CaseMemory.retrieve(limit=0) 返回全部匹配 | `matched[-0:]` 语义反转；预算为 0 会把案例塞满 prompt | 未修 |
| W3-BR-09/10 | independence_note 换字段即「独立」；稀疏元数据也 independent=True | 冒名独立第二意见，高估验证强度 | 未修 |
| W3-BR-12 | summary().high_risk 把 rejected/simulated 的高 severity 也计入 | 与 UI 口径矛盾、虚高 high_risk | 未修 |
| W3-BR-14/15 | 大整数 OverflowError / 非 UTF-8 sidecar 逃出 SidecarError 契约 | 「任何错误整文件拒绝」的承诺失效，调用方漏 catch | 未修 |
| W3-SH-07 | 0 报告时 Brier/ECE 变 NaN，CLI 仍 exit 0 写非标准 JSON | 评测命令表面成功、产出不可严格解析 | 未修 |
| W3-SH-08 | 保存的 thresholds 上线预测完全没用，恒用 0.9/0.85 | 评估 F1 与实际决策规则不一致 | 未修 |
| W3-SH-10 | labels 缺失的报告当「全正常」负样本 | 训练学到错误标签、评估虚增 FP/拉低召回 | 未修 |
| W3-SH-13 | shadow ledger `_lock` 只是实例级 RLock，跨实例/进程无文件锁 | 并发追加产生分叉链、verify 失败 | 未修 |
| W3-SH-17 | 模型阈值在训练集按 F1 选，无验证集，之后又在测试集报告 | 指标系统性乐观，不是新数据性能 | 未修 |
| W3-MISC-05 | 「通风橱1，无异常」被「无」字命中 → unknown | 过保守误杀区域信息，传感器融合无法按区匹配 | 未修 |
| W3-MISC-10 | apply_rules 非幂等：重复追加不确定性并重复计数 | 同一 finding 处理两次结果变差 | 未修 |
| W3-MISC-15 | EMPTY_STORE 浅拷贝共享 items；删表后 upsert 污染全局并传染新登记表 | 一处删除连累所有登记表 | 未修 |
| W3-MISC-20 | prompt_block(limit=12)：第 13 条起登记了也没进提示词 | 用户登记了却「不可见」 | 未修 |
| EV-02 | 候选里 null 占位会压掉 context 已给事实 | 同一份证据因 null 占位结论不同 | 未修 |
| EV-05 | confidence 裸 float()，NaN/Inf/bootstrap 池 | NaN 进入排序/round，guard 仍 ok | 未修 |
| EV-11 | active_evidence token 预算重复计 prompt（prompt 估算 + 整笔 total） | 提前 token_budget_exceeded、浪费预算/漏后续请求 | 未修 |
| EV-14 | 语义依据门把必要条件当充分条件（ppe 只要 category=person…） | 最高档 rule_reentry 过于容易拿到 | 未修 |
| PREFS-05 | 排队等并发名额仍占全球许可 | 别的项目被「全局上限」假超时 | 未修 |
| PREFS-06 | preferences 读改写无锁，并发保存丢字段 | 用户设置静默丢失 | 未修 |
| PREFS-08 | 事件 resolve 后还能 confirm/reject，旧处置记录清不掉 | 终态被回退，详情页矛盾 | 未修 |
| PREFS-10 | IncidentService 与 RiskLedger 零生产调用，只在 tests | 测试绿造成「已有能力」假象；功能不可达 | 未修 |
| PREFS-11 | RiskLedger check_same_thread=True，put 无锁无事务 | 换线程就崩、并发 put 版本冲突 | 未修 |
| RULES-03 | OCR 已读到标签，label_precheck 说 missing 仍 confirmed | OCR 反证被覆盖丢弃 | 未修 |
| RULES-05 | 自相矛盾的事实被判 rejected（排除）而非 uncertain | 矛盾时偏向「安全」，把风险清零 | 未修 |
| RULES-10 | ppe_checks 与 ppe_precheck.people 同一人评两遍，位置编号错 | 重复 finding，位置误导 | 未修 |
| POLICY-03 | 用户确认的 7 类风险口径 profile 没有产品入口、不进默认 pipeline | 改了主分析完全不变 | 未修 |
| POLICY-04 | save_policy/CLI --out 直接 write_text 非原子覆盖 | 崩溃留下半截 JSON | 未修 |
| S3-03 | /api/alerts?limit=200 实际最多 50；limit=0 返回 1 条 | 调用方以为拿到全部 | 未修 |
| W3-SH-12 | 帧级 auto_candidate 分支不校验 gate_frame==rule_reentry_required | 声称 fail-closed 实际 fail-open | 未修 |
| UI3-15 | 分析无超时/取消；UI2-09 无「清除已保存 API Key」入口 | 用户无法停止付费分析/清除凭据 | 未修 |

> 小结：**P2 不是「全是打磨」。** MB-01/02、MB-03、S3-05、W3-SH-13、W3-BR-09、W3-SH-10/17、RULES-05、PREFS-08/10/11、CT-02 等会直接让数字虚高、凭据外泄或人工证据丢失。最终报告必须写「P2 334 尚未逐条清」，不要用「P0/P1 全修」让人误以为系统没有明显坑了。

### 3.7 swarm 见闻简

- **做成的**：28 路并行审计约 73,800 行（src/server/ui 无未审文件），当晚出 430 条、5 个 P0、10 个左右 P0/P1 跨文件真 bug（任意 JSON 读、crop 清空、测试泄漏、别名子串、VLM 自证试剂）；多线并行（UX 61 张截图、qwen 续跑、risk71、debounce、cacheguard、docs D01–09）互不覆盖，每条有报告 ID 与 pytest 原文；父 agent 复跑过 debounce 6 passed、cacheguard 6 passed。
- **踩的坑**：接活 500 条里 92% 是播报噪音；早期 89 条合规 26 / 不合规 12；只接活不完成、无「可接活清单」；4 组重复发现（PT-01=S2-01 等）；回执署名 user 2 条；「相关测试全绿」当全量绿；r893 锁只在副本验证、主线没 apply；文件冲突靠 owner 独占；inactive 不等于失败（可 send_message 续用，别急着重派）；子 agent 无父上下文 → prompt 必须自包含。
- **最少够用的纪律**：完整 prompt（目标/文件/写范围/禁止项）→ 独占 owner → 先接活 → 新测试先红 → 报告 + pytest 原文 → [完成] + 可接活 → lead 去重 + 主线验证 + 全量。做不到最后一步，前面做得再多也不算完成。

## 4. 进步与数字：修复了什么，没修复什么

| 项目 | 起点（问题曝光时） | 现在（截点） | 说明 |
|---|---:|---:|---|
| r896 P0 | 5 | **5/5 已修** | 任意 JSON 读取、crop 清空已确认风险、experience 泄漏、别名子串、VLM 自证试剂 |
| r896 P1 | 91 个 ID（含 4 组重复） | **91/91 个 ID；去重 87/87** | 原 39 个未开工（二轮前）→ 二轮收口；修复均带回归 |
| r896 P2 | 334 | **少量顺手修，绝大多数未清** | 见 §3.6；不能拿「P0/P1 全修」当系统无坑 |
| UX 复审 | 14（P1 6 / P2 8） | **P1 6/6 已修；P2 8 未单独修（UX-07/12 仅部分缓解）** | UX_REAUDIT、K 稿；P2 是打磨类但影响信任 |
| 全量回归 | 第一轮后 3585 passed / 2 skipped / 2 xfailed | **3736 passed / 2 skipped / 2 xfailed in 125.78s** | `full_pytest_r896_round2.txt`；不设 `PYTHONIOENCODING` |
| commit | 9ad232a 后大量 dirty | **2edce92**（二轮收口，105 files，+11538/−543） | 分支 1221night；未 push |
| bbox | — | **GT v2 in-sample .3984**；旧 .4674；oracle 66.08% | 离 90% 差 50.2pp，未达标 |
| risk | — | r785 回溯 **6.45%**（CI 上限 20.7%）；FP 13/40 | 未达标 |
| 吞吐 | — | in-stream 1.000（w24 90 帧）；含尾 .817；p95 14.86s、max 27.10s | 平均贴线、尾部无余量 |
| 证据链 | EA-08/09/10 xfail | 仍未逐条确认 | 告警未进 hash 链、回滚不撤告警、verify 自动治好坏尾 |
| 验收状态 | 62%，NO-GO | **仍 62%，NO-GO** | 没有独立测试集；修复≠验收 |

**一句话：工程可信度的提升是真的，测试数从 3585 → 3736、P0/P1 从 430 条审计里清零是真的；但准确率没有动，硬线一项也没有按独立口径过，整体仍是 NO-GO。** 这两句必须同时写，缺一边就会误导。

> 注：部分复盘写到「第二轮仍未 commit、HEAD 3a7df0d」是 00:36 前的截点；随后二轮收口已落 `2edce92`（现场 `git log --oneline -1` 可复核）。本稿按已落盘的收口状态写。

## 5. 希望其他草稿补的数量（供 lead 交叉检查）

- **数量 1：430 条审计的完整分类统计**。本稿给了 P0 5 / P1 91（去重 87）/ P2 334；P2 按 category（BUG/DESIGN/MISSING/SECURITY）与按模块的完整分布尚未逐条核，建议草稿 A 的编年史或草稿 B 的系统章补「每路条数清点表」（CODE_AUDIT §6 有 28 路每路条数，可直接汇总）。
- **数量 2：r896 的两轮修复映射**。本稿只点重点；P1 二轮 39 个如何分 13 批、每批 passed 数、「第二轮仍无新全量」到 3736 的转折，需要别路按 FIX_* 报告逐条写，避免「91/91」被读成 91 个独立问题。
- **数量 3：risk 的 per-type 与 CI 全表**（r834/r865/r895 三个口径），以及 r785 的 31 阳性 / 40 阴性构成；本稿只给要点，建议草稿 B 或 D 做全表。
- **数量 4：模型/时间线归因（22 provider-model、12+ 被评 VLM）、token 统计**。本稿未展开；RETRO_MODELS / RETRO_TOKENS 已有，建议 D 章引用。
- **数量 5：时间线（r786 → r896）与每阶段「当时对外数字」的漂移**。本稿只列口径表；建议 A 章用编年史补「何时说过 .8451 / .4674 / .3984、何时改口」。
- **数量 6：P2 的待办优先级排序**。本稿列了 40+ 条，建议 B/D 按「会虚高数字 / 安全 / 丢数据 / 打磨」四档重新排一次。

## 6. 一句话收束

**这不是一个「准确率 85%」的项目，而是一个在有限时间内把「多模型接入 + 多路融合 + 端到端安全分析 + 自我审计」做成可运行系统、最后诚实承认「没有独立测试集所以不能 claim 达标」的项目。** 融合与接入研究值得肯定；坑值得逐条留下；95% 以上的关键结论都要带「in-sample / 非 gold / 非验收 / CI」四个限定词。修复给了工程可信度，没有给准确率；下一步是独立验收，而不是继续刷同一批图。

## 7. 证据索引

- 口径与弱项：`reports/fusion/qa/METRICS_WEAK_r894.md`（B1–B10、M1–M4、R1–R7、T1–T5）；`reports/fusion/GOALS_r879.md` §0；`reports/fusion/HANDOFF_r901.md`。
- GT / 融合：`reports/fusion/bbox_methods_r871/gt_repair/gt_v2_r871.md`；`reports/fusion/resident_optimizer/fusion/fusion_kimi_r836.md`、`fusion_kimi_56_r837.md`、`fusion_runtime_r816.md`、`fusion_123_r813.md`。
- 单模 / 本地：`reports/fusion/vlm_bench_r865/` 各 REPORT；`local_big/REPORT.md` §10；`reports/fusion/qa/MODEL_BENCHMARK_r878.md`。
- 风险：`reports/fusion/qa/risk71_real_r895.md`；`reports/fusion/qa/BENCHMARK_RISK_r887.md`；r834 e2e_union_zoom；`resident_optimizer/risk_recall/HANDOFF_RISK_RECALL_r872.md`；`UNCERTAINTY_r900.md`。
- 代码审计 / 修复：`reports/fusion/qa/CODE_AUDIT_r896_MASTER.md`（430 条、P1 91/87、二轮、3736 passed、commit 2edce92）；`code_audit_r896_*.md`；`FIX_*_r896.md`；`full_pytest_r896_round2.txt`。
- 模型/复盘：`reports/fusion/qa/RETRO_MODELS_r896.md`；`RETRO_PROCESS_r896.md` §4；`UX_REAUDIT_r894.md`；`MULTIMODEL_r888.md`；`ACCURACY_ESTIMATOR_r890.md`；`FEEDBACK_TUNING_r891.md`。
- Swarm：`team_claim_audit.md`；`swarm_round651_summary.md`；`reports/fusion/qa/LEAD_SESSION_r902_LOG.md`。

> 本报告只读历史报告与产物，未改产品代码、未 commit、未删数据；未写任何 API Key、cookie、学号、姓名、用户名或内网地址。
