# 三Agent分工与模型选择

结论：单个强多模态VLM只产facts；risk_rules判定，确定性复核优先，代码统筹，第二模型仅定向补证/质疑，本地小模型只初筛。现行默认链方向正确：仅感知调模型，仲裁确定性，forecast关；策略仍pending_api_evaluation。

|角色|谁做|模型与权限|
|---|---|---|
|判定|主VLM产结构化facts；risk_rules据facts定状态/等级/置信度/证据链|经冻结API评测选强多模态；VLM不直出confirmed，非法confidence/check_type归零；analysis LLM可选，只写建议，不改状态/等级/置信度/证据链|
|复核|先确定性阈值/证据规则/已核实事实/检测器否决；未决再第二模型|第二模型仅补定向结构化事实重入规则，或只下调/驳回，不直升级；同provider/同族算同源再查、非独立证据；支持升级须异族+独立provider/凭据，否则人审|
|统筹|代码状态机+规则路由，不嵌LLM|管阶段/预算/超时/熔断/重试/版本回滚/审计，不判风险。因路由须可回放、可审计、零模型成本，小LLM只增故障与抖动|
|本地|qwen2.5vl:3b仅初筛/描述/人审辅助/离线演示|不得终判或独立复核；无风险不得抑制云端；标local，不进实时主链。实测9.46s/图、约5.26GB，PPE/可见风险null、设备/试剂推断有误|
|forecast|numpy后处理|默认关；仅排序分流，不改findings，不作证据/门控|

复核默认0次；仅uncertain/置信度边界、高风险且遮挡或标签不清、跨帧冲突、无规则覆盖时定向问1类（≤2次）。历史focused探针43图20TP/0FN/10FP→入链7FP、正常误报30.4%，不宜全开。

必修正（未改码；focused-review-audit 只读真实管线探针已独立复现）：①focused直出confirmed（0.85）且绕过规则与仲裁，须停用或改facts重入规则；②默认evidence_rules=[]致R1/R2实关，降级不回写arbitration；证据规则、head-zoom、否决、focused须同走裁决并写审计；③arbitrate_findings双候选“专长加权”不作默认互证，单链只走_finalize_rule_arbitration，裁不了→uncertain。

调度：INGEST→FACTS→RULE_EVAL→DET_REVIEW→[定向复核]→ARBITRATE→PERSIST→[FORECAST]→[HUMAN]。主VLM≤1次/样本；第二模型仅显式触发、白名单、硬预算，超时/429熔断；预算尽→uncertain+人审。可选默认off，先shadow后canary；版本固定，回滚切flag或版本；LLM不得选模型。

失败降级：主VLM失败/超时→无facts，不得输出normal/safe；记analysis_errors、按失败计分母、转人审/重跑。第二模型失败→回落确定性复核并记录，不阻塞不升级。工具缺失→证据不足→uncertain/人审。forecast失败只记risk_forecast_error。模拟只标simulated。

证据链：逐finding记图像SHA256/帧时间、facts值/来源/框或证据、规则id+版本、复核意见、第二意见provider/model族/独立标记/prompt哈希/结果(含失败)、仲裁input/opinion/selected_source/reason、终态与人审、run manifest(commit/strategy/prompt哈希/模型/开关)。无finding绕过仲裁；同源一致不加置信度；结论回溯可见证据。

API配置：统一roles：role、enabled、provider_id、model_family、base_url、model、api_key_ref(仅引用，禁明文/日志)、timeout、max_calls、budget、independence_group；默认只启perception.primary。现状：主模型SAFETY_LLM_*/llm_config.json，复核SAFETY_FOCUSED_DS_*，本地需SAFETY_ALLOW_PRIVATE_LLM=1，forecast用RISK_FORECAST_ENABLED；尚无统一角色/独立性校验。独立性按provider+endpoint+模型族，不只看model名；缺角色/密钥即禁用，不冒充调用。

验收：冻结盲测前预注册（blind_v1 FAIL已消耗，blind_v2未授权冻结）。总体：逐类/高风险召回、normal FPR、macro F1、uncertain率；失败计分母，报bootstrap CI与样本量。角色：facts合规/人工可核/非法自报归零100%；第二模型触发率、增量召回/ΔFPR、支持升级独立provider占比100%、升级拦截100%；统筹0模型调用、预算违规0、audit覆盖100%、同版本回放一致、降级回退100%、主VLM失败误放行0、回滚演练过；本地越权confirmed=0；forecast不改findings，ECE/Brier/增益过线前保持off。953 passed/2 skipped/2 xfailed仅工程回归，非准确率验收。

后续可接活（另认领，避开在跑的focused-review-audit/pipeline-role-audit）：1) focused改facts-only重入规则/仲裁并补回归（依赖审计，默认off）；2) 后处理统一裁决：evidence_rules/head-zoom/否决/focused回写arbitration、R1/R2显式开关与契约测试；3) roles注册表+独立性校验+预算/超时适配器，默认off、单测；4) 异provider第二模型定向触发dev影子A/B，测增量召回/ΔFPR，禁blind_v1调参；5) 验收脚本（触发率、upgrade_blocked、audit覆盖、预算违规、回滚演练），只读。
