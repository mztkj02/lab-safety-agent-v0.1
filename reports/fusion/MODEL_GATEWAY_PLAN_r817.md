# 模型能力网关 / 自动调用方案（r817，2026-12-21 01:22）

> 用户要求：把「识别与检测、复核、调度、GUI、以及如何自动调用用户提供的 API 与本地小模型（项目内或用户自己本地）」写入目标，并找出最佳方案。
> Goal 已更新（rev69）。本文件是实现蓝图。

## 一句话
建 **一个「模型能力网关（Model Capability Gateway）」= 注册表 + 健康检查 + 路由器 + 多路融合来源**：
自动发现用户配置的 API 与本地模型 → 标注能力/成本/健康 → 按任务选最优并 fallback → bbox 类模型自动进入多路融合 → GUI 全透明展示。

## 1. 统一模型注册表（`configs/model_registry.json`）
每条 = 一个可调用模型（或一个融合源），字段：
- `id`, `display_name`, `family`（deepseek/kimi/local_yolo/openvocab/user）
- `kind`: `api`（OpenAI/Anthropic 兼容）| `local_weights`（项目内置权重）| `local_endpoint`（Ollama/LM Studio/vLLM/llama.cpp）
- 连接：`baseURL` + `apiKeyEnv`（**只存 env 变量名，不存 key；key 只从设置/env读**）；本地权重用 `weights_paths`
- `capabilities`: `["vision","bbox","risk","text"]` 的子集；`cost_tier`: `free_local|paid_api`；`latency_tier`
- `tested_accuracy_ref`: 例如 `{pilot15_container_ap50: .6923, note:"exploratory"}` 或 `{tested:false}`
- `enabled`, `weight_for_fusion`（默认 .3）, `last_health: {status, at}`

**内置本地源（项目文件）**：deepseek_vlm、coco_yolo_ens、yolo_world、grounding_dino、owlv2、ctg2_yolo11s（`configs/fusion_sources.json` 由 fusion-runtime-r815 建；registry 引用之）。
**用户 API**：GUI 设置里添加 provider/model（复用现有模型设置页）；自动注册为 `kind=api`。
**用户本地模型**：
- 本地端点自动发现（无侵入）：探测 `127.0.0.1:11434`（Ollama）、`127.0.0.1:1234`（LM Studio）、`127.0.0.1:8000`（vLLM）、`127.0.0.1:8080`（llama.cpp）的 `GET /v1/models`；列出模型→带 `vision` 能力/命名启发式归为 `vision` 候选。也可在 GUI 手动填 endpoint。
- 项目内/本地权重：扫描 `models/` 及用户配置的权重目录（.pt/.onnx）；登记为 `local_weights`。
- 新模型一律：默认 `enabled=true`（或按能力）、`weight .3`、`tested=false` → **自动进多路融合来源**；在 GUI 标「未实测·仅供参考」，可开关/调权/移除。

## 2. 健康检查
- API：`GET {baseURL}/models`（或 Anthropic `/v1/models`）→ 200 即 ok；可选轻量 1-token 文本 ping（需用户点“测试连接”才发，避免烧钱）。
- 本地端点：同上；本地权重：`path.exists()`。
- 结果缓存到 registry 的 `last_health`；`status`: ok/reachable/needs_key/unreachable/missing_weights/unknown。
- 绝不在回复/日志/文件里打印 key；只报 `已配置（env:XXX）/未配置`。

## 3. 路由器（`src/model_gateway.py::route(task, require_vision, policy)`）
- `task`：`bbox` / `risk` / `review_second_opinion` / `text`
- 候选排序：**能力匹配 → 可用性（health ok）→ 成本（local free 优先/或用户 policy）→ 实测参考**；尊重用户 `policy`：`auto`（默认：VLM API 主路 + 本地多路融合补漏）、`local_only`（不外发，仅本地模型+规则）、`api_only`。
- **fallback 链**：VLM API 不可用/429/超时 → 本地多路融合（YOLO集成/开放词表/专用模型）→ 规则；bbox 结果始终经过多路融合；风险条件始终可转人审。
- 记录 `routing_log`（选用谁/为什么/fallback）供证据链。

## 4. 多路融合（与 fusion-runtime-r815 对接）
- `capabilities` 含 `bbox` 的源（VLM 框 + 本地小模型 + 用户新加）→ `src/bbox_fusion.py`（union-NMS/WBF，权重可调）→ final boxes + source attribution。
- 用户新加 `vision` 模型：先标“未实测”；可一键“评测”（跑 pilot15/56 评测后写回 `tested_accuracy_ref`）。

## 5. 复核（review loop）
- auto 候选 → 人审队列（待确认/驳回/修订）→ 反馈写回（证据、规则候选）→ 证据账本 hash-chain → 可回滚。
- GUI 显示复核队列、动作历史、回滚按钮；所有状态可追溯。

## 6. 调度（orchestrator）
- 统一状态机：`auto_candidate` / `human_review_required` / `no_candidate_with_abstention` / `no_candidate`；防抖：同 track 连续≥2帧 auto → alert；告警升级/超时/失败传播；多帧流式 ≥1FPS（异步池、有界队列）。
- 失败可传播：模型调用失败→降级路由→log evidence（不静默丢帧）。

## 7. GUI（全透明）
- 「模型与能力」页：API/本地 provider 列表 + 添加/测试连接 + 健康状态；**准确率参考表**（仅供参考非验收，标明测试集/探索性）；**本地多路融合来源 & 权重 & 启用**；「我的模型」（用户加的，未实测标黄，自动入多路）；router policy 选择。
- 「复核」「证据链/回滚」「报告入口」在现有页面可达。
- 首屏引导卡（已做）：强烈建议接视觉大模型；不接只靠内置YOLO容易出错。

## 8. 落地顺序（先做可验证的）
1. `configs/model_registry.json` 初版 + `src/model_gateway.py`（load/health/route/list）+ 单测。
2. GUI 模型/能力页接 registry（在 gui-model-accuracy-r815 的基础上）。
3. 本地端点自动发现（Ollama/LM Studio/vLLM）+ 测试连接；用户新模型自动进 fusion sources。
4. 路由 fallback 接入 orchestrator（可用假失败注入测）。
5. 评测回写 tested_accuracy_ref。

## 9. 红线
- key 永不入 repo/日志/报告/记忆；只 env/设置读取。
- 不外发到未配置的地址；不外发原图到用户没配的 provider。
- “参考准确率”≠验收；无独立 GT 不 claim。
