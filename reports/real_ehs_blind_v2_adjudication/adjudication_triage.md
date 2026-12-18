# blind_v2 争议仲裁队列（105 条）

## 建议批次

| 批次 | 第一标→第二标 | 条数 | 处理 |
|---|---|---:|---|
| P1 | yes→no | 50 | 最强冲突：先审 |
| P2 | yes→partial | 36 | 是否图内可验证/需背景 |
| P3 | partial→no | 17 | 弱证据是否成立 |
| P4 | no→partial | 1 | 第二标弱阳性 |
| P5 | partial→yes | 1 | 第二标强阳性 |

另：双阳性但 risk_type 不一致 12 条；须先判是否同一风险类型再决定是否分立。

## 仲裁规则（建议）

1. 只看原图和页面上下文，不读取本轮任何模型输出；先判 yes/partial/no，再判 risk_type。
2. 图内直接可见才 yes/partial；依赖通报背景、整改后图、设备名称猜风险的一律 no/不可判断。
3. 每条必须写 evidence_visual 与 location；无证据不得 confirmed。
4. 105 条全部有裁决前，不得冻结；授权仍 pending_permission，freeze_eligible 全为 false。
5. 仲裁完成前，blind_v2 不是盲测结果，不得宣传为通过。
