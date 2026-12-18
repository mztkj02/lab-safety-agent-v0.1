# 模型设置覆盖与 Kimi Code 预设修复

- 日期：2026-12-18
- 分支：`1218noon`
- 触发：`gui-usability-review` 实测发现环境变量覆盖页面配置，但页面仍提示“设置已保存、下次分析使用新配置”。

## 修复

1. 新增 `override_env` 显式配置来源开关：默认 `false`，保持环境变量优先；只有用户勾选“允许此页配置覆盖环境变量”并保存后，页面配置才接管当前分析。
2. `load_llm_settings` 保留 `override_env` 标志；`public_llm_settings` 返回该标志与实际 `key_source`，避免把 env 覆盖状态隐藏在 UI 之外。
3. 若启用覆盖且已有 env Key，必须重新输入 API Key，避免把环境变量里的 Key 复制到 `configs/llm_config.json`。
4. UI 增加覆盖开关、真实生效提示和 Kimi Code 预设（`https://api.kimi.com/coding/v1`、`k3.1-pro`、`data_uri`）。保存成功消息按实际生效配置区分“env 仍优先”与“此页已接管”。
5. 当前仍是一套共享模型配置，尚无按角色分模型；本修复只解决配置来源与生效可观察性，不宣称 Kimi Code 已通过真实视觉流水线验收。

## 验证

- `tests/test_gui.py`：**17 passed**。
- 全量：**1005 passed / 2 skipped / 2 xfailed / 3 warnings**。
- 覆盖回归：默认 env 优先不变；`override_env=true` 时保存的 base_url/model/api_key 生效且 `key_source=config`；保存响应不回显 Key；已有 env Key 时空 Key 覆盖返回 400。
- `git diff --check` 通过；未修改真实 `.env` 或真实 `configs/llm_config.json`。

## 后续可接活清单

1. 补充真实视觉连接测试（图片+正确 image_format），不要用纯文本“Reply OK”冒充视觉验收。
2. 给 PipelinePool 增加模型配置指纹或提供明确的重载/重启提示，避免旧 pipeline 继续持有旧 LLM 配置。
3. 设计角色模型配置（perception/review/orchestrator=deterministic），默认不启用第二模型，须做 provider 独立性校验。
4. 处理 focused_review 在最终仲裁后直接追加 confirmed 的旁路：改为 facts-only 重入规则或显式第二意见。
