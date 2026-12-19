# 新来源独立test候选holdout r773（干净；禁止训练；非验收就绪）

- **47张**：in-scope共识金标42（yes16/partial23/no3）+人审4+新阳性待共识1（risk_210）。
- 由r772（53张）纠正：移除6张与开发期重叠（A4 normal30: commons_005/011/045/047；commons30审计: commons_112/312）→那6张不是独立候选，仅作dev。
- **严禁训练/微调/调参**；只作独立test候选holdout。
- 标签42=用户授权模型共识（AI，非人工双标）；4人审+1待共识未决；**非验收就绪**。
- 检查：与已用训练池hash重叠0；与A4 normal30/commons30审计id重叠0；来源=605开放许可扩展池（Wikimedia PD/CC）；公开前核对署名。
