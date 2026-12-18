# 模型角色注册表、独立性与调用预算熔断（task-25）

- 日期：2026-12-19
- 分支：`1218noon`，实现基线 `0a92a32`
- 范围：`src/model_roles.py`、`tests/test_model_roles.py`、本报告；**默认 off、未接主流程、不改 strategy/现有运行、不调真实 API**

## 实现

- 角色白名单：`perception.primary`（强多模态主 VLM，默认不接管现有 self.llm）、`review.secondary`（独立第二意见）、`review.focused`（默认 off）；`orchestrator` 明确不是模型角色，统筹仍由代码状态机执行。
- 配置位置：可选 `strategy["agents"]["roles"]`；`load_role_config` / `validate_roles_config` 接受列表或角色映射，**不修改输入 strategy**。无 `agents.roles` 或配置不合法时所有角色 fail-closed disabled，现有默认策略不变。
- 启用角色必须齐备 `role, enabled, provider, base_url, model, model_family, credential_ref, timeout_s, max_calls, max_tokens, budget, independence_group`；`credential_ref` 只是引用名，不保存/不回显明文凭据；出现 `api_key` 等 secret 字段即整角色 disabled，且不把值回显到审计。
- `assess_independence(primary, reviewer)` 按 provider、endpoint host、model_family、credential_ref/independence_group 评估，返回 `{independent, reasons, shared_factors}`；同 provider/同族/同凭证组=非独立，不能当独立证据；异 provider + 异 host + 异族 + 异凭证组才可独立。
- `CallBudget` / `CallDecision` / `CallOutcome`（调用治理，内存账本）：单样本 `max_calls`、总调用预算、总 token 预算、单次 `max_tokens`、`timeout_s`、连续失败熔断/冷却与降级计数；被拒 call 不增加 in-flight；成功/失败/超时均记 usage 与事件；统计和 `audit_fragment()` 可嵌入调用审计；超限 fallback 明确标 deterministic/human review，不抛未捕获异常。
- 导出：`load_role_config`, `validate_roles_config`, `assess_independence`, `RoleRegistry`, `RoleConfig`, `RoleBudget`, `CallBudget`, `CallDecision`, `CallOutcome`, `fallback_target` 等（完整见 `model_roles.__all__`）。

## 测试

- `tests/test_model_roles.py`：**295 passed in 1.68s**。
- 覆盖：默认策略无 roles → 全部 disabled/行为不变；缺角色/未知角色/重复/未知字段/明文 secret 字段 fail-closed；启用角色字段齐全；独立性同源/异源矩阵；`CallBudget` 单样本上限、总调用/token 预算、单次 max_tokens、超时、连续失败熔断/降级、in-flight 跟踪、被拒调用不增 in-flight、畸形参数 raise ValueError、混合运行统计等。
- 说明：初版测试中一条 `sample_max_calls=5` 却断言第 3 次调用被拒的自相矛盾断言已由 lead 改正为真正超限场景；模块行为符合预期。

## 边界与下一步

- **尚未接 pipeline**：没有任何实际模型调用经过 `CallBudget`/roles，不能声称生产已具备 per-role 路由或独立第二意见。
- 只有单模型配置仍是当前实际路径；`review.secondary` 需要独立 provider/model_family/credential_ref 才允许升级类动作，否则只能降级/驳回/人审。
- 下一步：把 `roles` 注册表接入可选 `review.secondary` 执行器（默认 off），与 `second_opinion_review` / `post_arbitration_audit` 连接；在 dev 上 shadow 触发率与预算；真实 API 成本/成功率验证；全量回归后单独提交。

## 后续可接活清单

1. 将 `CallBudget` 适配到第二意见执行器/LLM 客户端，记录每次 HTTP/timeout/token 与熔断事件。
2. 为 `ROLE_FIELDS` 增加配置示例文档（不含明文 key）并接入 GUI/策略校验。
3. 实际接入 `review.secondary`（默认 off），先 shadow，不改默认现状。
4. 与 task-26 第二意见引擎/仲裁审计联调；待人工 blind_v2 标签后才做真实验收。
