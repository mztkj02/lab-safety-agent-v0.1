# fp-gate r860 · fresh60b 影子：v2 把两个 heat auto 全降级，一个是词表漏「隔热手套」，一个是模型自认「证据不足」→ 门 v3

2026-12-21 12:25 · 只写 `reports/fusion/resident_optimizer/fp_gate/`；未改 risk_recall / 主线，未 commit，未碰活服务。**fresh60b 无 gold，以下全是描述性；整体仍 NO-GO。**

## 1. 上下文
risk_recall r857–r859 把冻结 risk 流水线（v3.1+v3.2→union→gated zoom）应用到新池 **fresh60b = data/real_ehs_fresh_test_r853**（60 张，r853 上无 gold）。冻结表 `fresh60b_r859/predictions_final_fresh60b_r859.csv`：阳性 40/60，status **yes 2 / partial 38 / no 20**。
本轮 r788 replay 该表：**auto 2 / human 38 / none 20，audit ok=true**；两个 auto 都是 `flammable_near_heat`：**freshb_053、freshb_059**。

## 2. 本轮那 1 件：r841 门 v2 在 fresh60b auto 2 上的影子检验
v2（`gate_r841.py`）把**两个都 H1 demote**（无锚点词）。读原文：
- **freshb_059**：v32 evidence「烤箱数显明确显示230°C且门打开，顶部直接放置**厚布质隔热手套**，构成运行中热源旁的独立可燃材料」；check 结尾「结论：flammable_near_heat成立」。→ 原文明确有独立可燃物（手套），v2 的 46 个锚点词没有「手套/隔热手套/布质」→ **词表漏词误降级**（无 gold，不称 TP）。
- **freshb_053**：v31 check「…散落细木签样物，但其是否构成独立可燃材料**不够明确**。结论：明火与电源插座近距离同框，保留flammable_near_heat」；v32 check「…**无法确认**细条物或软管为独立可燃材料，也未识别易燃液体；结论：明火本身成立，列flammable_near_heat，**独立燃料证据不足**」。→ 两条 yes 自己都写独立燃料证据不足 → H1 降级方向对，但更该由「自认证据不足」的文本信号触发。

## 3. 处置：规则确认门 v3（`gate_r860.py`，v1/v2 未动）
- H1 锚点再补 14 个：手套、隔热手套、布质、布手套、围裙、桌布、窗帘、毛毯、毯子、坐垫、木质台面、木质桌面、木桌、木板。
- 新增 **H2_self_reported_insufficient_evidence**：某预测类型的 `per_type_checks` 文本自己含「证据不足 / 不够明确 / 无法确认 / 证据薄弱 / 不足以确认 / 不充分」→ demote→partial 交人审。S1 不变；只对 status=yes 且 auto_allowed 的候选生效，只降级不删类型/证据。

| 集合 | v3 结果 |
|---|---|
| r785 v2 auto 12 | **v3 与 v1/v2 完全相同（changed=[]）**：仍 demote 同一 3 个（extkimi_004/005 S1、extheat_004 H1）→ replay auto 9（TP 9 / FP 0）、human 32、none 30、audit ok |
| r785 v3.1 auto 9 / v3.2 auto 6 / v3.0 auto 11 | v3 全 0 demote（同 v1/v2） |
| fresh60 r801（前一轮） | v3 4 个 auto 全 pass（fresh_052 由 v2 松针/草茎锚点救回，v3 保持） |
| fresh60b r853 **freshb_053** | **v3 demote**：v31 H1 + H2（不够明确）；v32 H2（证据不足/无法确认）——v32 虽命中木质台面锚点，H2 仍触发 |
| fresh60b r853 **freshb_059** | **v3 pass**：v32 锚点命中 手套/隔热手套/布质 |

- fresh60b 过 v3 后 r788 replay（`gated_fresh60b_r860.csv`）：**auto 1（freshb_059）/ human 39 / none 20，audit ok**（freshb_053 从 auto→human，不进 no_candidate，不丢候选触达）。
- 结论：v3 在 r785 零回归，且把 fresh60b 上「模型自认证据不足的 auto」降为人审、把手套这一类漏词补回；仍是**规则补丁越补越具体**——H1 的词表脆弱性已被 fresh60、fresh60b 两次证明，**不应再靠加词当通用门**；建议主线若用，只当人审优先级/影子层，别生产化。

## 4. 边界
- fresh60b 无 gold，不得报 TP/FP/召回；看过 fresh60b 后调了词表 → fresh60b 从本轮起不再是该门的「干净盲测池」（风险召回那边仍可把它当冻结预测池等 GT）。
- r785 全部回溯；v3 文件：`gate_r860.py`、`eval_gate_r860.py`、`gate_v3_eval_r860.json`、`gated_v2_r860.csv`、`gated_fresh60b_r860.csv`、`fresh60b_shadow_r860.py`、`fresh60b_shadow_gate_r860.json`、`_fresh60b_autos_dump_r860.txt`、`_heat_labware_probe_r860.txt`、`_uncertainty_probe_r860.txt`、`_h2_fresh_probe_r860.txt`、`_eval_r860.log`、`_fresh60b_shadow_r860.log`。
