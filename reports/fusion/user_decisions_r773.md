# 用户回复 r773（2026-12-20 12:20–12:40，微信）

## 原话
```
1.q1no、q2豁免吧，只要不是高危實驗都可以豁免，這個實驗是否危險讓用戶自己填、q3q4豁免、q5沒問題、q6沒什麼問題。我覺得以後的PP一切是
2.沿用吧，H1不是kimi識別的熱源嗎
3.繼續外部采集
```
补充（12:40）：
```
我覺得以後的ppe缺失不能算一個大問題，在gui裡加上一個是否此時為高危實驗，如果是的話再要求ppe全套
```
工具口径（12:42）：
```
喔對了子智能體現在就用ds吧
commendcode只能用highspeed的ds
```

## 裁定/执行
1. **Q1–Q6（扩展未决6条）全部 no**：
   - Q1 risk_066 → no（标签污损但主名可读，不算风险）
   - Q2 risk_104 → no（PPE豁免）
   - Q3 commons_095 → no（PPE豁免）
   - Q4 commons_112 → no（PPE豁免；该图dev重叠，不进holdout）
   - Q5 risk_164 → no（“没问题”）
   - Q6 risk_210 → no（“没什么问题”）
   - 写为 `gold_basis=user_wechat_human_adjudication_r773`, `gold_status=no`, `risk_types=[]`。
2. **PPE新policy（r773，最终口径）**：
   - **PPE缺失默认豁免、不算大问题/不计风险**。
   - **GUI加“此时为高危实验”开关**（默认关）；**只有用户勾选高危**才要求PPE全套（手套+护目镜+实验服），未全套才计`ppe_missing`；是否高危由用户填写，系统不凭图像自动判高危。
   - 已实现：`config/ppe_exemption_policy_r773.json`、`src/ppe_exemption_policy.py`（含`apply_ppe_exemption_to_findings`）、`ui/index.html`开关+提交`high_risk_experiment`、`app/server.py`在保存报告/事件入库前应用豁免并写`ppe_exempted_findings`/summary。
   - 扩展标签按新policy重算：PPE-only→no、混合剥离ppe；in-scope金标只剩热源/试剂。
3. **热源active沿用旧值**（仅#08/#43=true；其余false）。
   - “H1不是kimi识别的热源吗”：Lead说明—H1=blind_v2_0091（盲评临时锥形瓶/烧杯，partial试剂；无热源）；热源是T1–T10（Kimi识别框，已全部确认、T9+T10合并）。H1类型继续记`reagent_management`，不改热源。
4. **继续外部采集**：重点补食品/泄漏阻挡/包装破损/容器胀气4个零覆盖类型+更多热源；子智能体统一用 **CommandCode高速DeepSeek**（`deepseek/deepseek-v4.1-flash`）。
