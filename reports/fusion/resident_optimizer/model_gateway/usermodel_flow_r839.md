# 用户新增视觉模型 → 自动加入多路融合 · 端到端验证 r839

- 时间：2026-12-21 08:45（Asia/Shanghai）；负责人：`usermodel-flow-r839`；**未 commit**。
- 写范围（只新增）：`tests/test_usermodel_flow_r839.py`、本报告、`usermodel_flow_r839_pytest.txt`、`usermodel_flow_r839_probe.json`。**未改** `app/server.py`、`ui/index.html`、`src/*`、`configs/*`；全部实验在 `tmp_path` / 临时目录的项目副本里做，真实 config 只读。
- 快照说明：验证期间 `app/server.py`（最新 mtime 08:38:33）与 `ui/index.html`（08:36:55）被 `gui-refresh` 并发修改（行号整体下移约 160 行）。本文 server 行号按 **08:45 读到的版本**；测试在该版本上重跑仍为 `3 passed, 6 xfailed`。`src/model_gateway.py` / `src/bbox_fusion.py` 未变。

## 0. 结论（TL;DR）

**“带 bbox 能力的 registry 用户模型”与“config `user_models` 用户模型”两条路径已端到端跑通**：新增 → `load_sources` 自动出现（权重 0.3、`tested=false`）→ 预测框真实参与 WBF 并改变输出 → `GET /api/fusion_sources` 可见 → 改权重生效；config 路径的停用也生效。

**但“任意视觉模型（settings / 发现 / 仅 vision）→ 自动入融合 → GUI 开关”严格全链不通**，实测 6 个断点，其中 3 个会直接让用户以为已生效、实际未生效或仍生效：

| # | 严重度 | 一句话 | 钉住它的 strict-xfail |
|---|---|---|---|
| G1 | 高 | 仅 `vision` 能力（含真实发现的 Ollama `qwen2.5vl:3b`，caps=`vision,risk`）被 gateway 列为融合源，却被 `bbox_fusion` 拒绝 | `test_gap_vision_only_registry_model_should_enter_bbox_fusion` |
| G2 | 高 | **停用** registry 用户模型后，GUI 显示“已停用”，但其预测键被当“未知源”仍以默认 0.3 进入 WBF | `test_gap_disabled_registry_user_model_must_not_rejoin_wbf` |
| G3 | 中高 | 「模型设置」保存的视觉模型只在 GUI 显示“我的模型 · 可开关”，**不进融合运行时** | `test_gap_settings_saved_visual_model_should_enter_fusion` |
| G4 | 中 | `bbox_fusion.add_user_model` 写进 `user_models` 的模型，API 误标 `source_type=builtin / origin=builtin / can_toggle=false` | `test_gap_config_user_model_is_flagged_as_user_in_api` |
| G5 | 中 | GUI 实际**只读**（`weights_editable:false`），“可开关/权重”只能改文件后刷新，没有在线开关 | 见 §3 G5（UI 文案与 API 字段） |
| G6 | 中低 | registry 模型在 GUI 叫 `user_registry:<id>`、运行时叫 `<id>`；按页面提示去 `user_models` 做同名覆盖时运行时生效，但 GUI 出现**重复行** | `test_gap_registry_model_override_should_not_duplicate_gui_rows` |
| G7 | 低 | `discover_local_endpoints()` 文档说条目“可直接传给 add_user_model”，实际 `add_user_model(**entry)` 报 `TypeError: unexpected keyword 'provider'` | `test_gap_discovered_local_entry_can_be_added_directly` |

> 本次**没有**修代码；`xfail(strict=True)` 的意思是：缺口现在按预期失败，将来谁修好了会变成 XPASS 并让测试失败，提醒去掉 xfail 标记。

## 1. 验证环境与复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.venv\Scripts\python.exe -m pytest tests\test_usermodel_flow_r839.py -q -rxX
# 3 passed, 6 xfailed in 0.75s
```

- 测试模块：`tests/test_usermodel_flow_r839.py`（9 个测试：3 个通过路径 + 6 个 strict-xfail 缺口）。
- 夹具 `proj`：临时项目根，复制真实 `configs/{fusion_sources,model_registry,strategy_current}.json` 与 `ui/index.html`，建一个 mock 权重文件；清掉 `SAFETY_LLM_*` 环境变量（否则 `.env` 的 `glm-4v-flash` 会作为 settings 来源混入）；**不写真实 configs**。
- 运行日志：`usermodel_flow_r839_pytest.txt`；真实 Ollama 发现探针：`usermodel_flow_r839_probe.json`。
- 真实配置在验证期间未被改动：`fusion_sources.json` / `model_registry.json` 的 mtime 仍为 07:56:03 / 01:53:23；`user_models=[]`，`defaults={method:wbf, iou_thr:.46, conf_type:max, count_norm:true, user_model_weight:.3}`，`deepseek_vlm.weight=1.5`，`exploratory_pilot15.config_default_ap50=.8451`。
- 既有回归：`tests/test_gateway_wiring_r825.py` **9 passed**。`tests/test_bbox_fusion_r816.py` 有 2 个**既有失败**：`test_real_config_weights_and_availability`（`deepseek_vlm` 现为 1.5，测试仍断言 1.0）与 `test_runtime_reproduces_r813_anchors_and_config_default`（实测 .6858，config 已写 .8451）——是真实 config 已切到 r836 Kimi 配方但旧测试未更新，与本文改动无关。本文件的期望值全部从**复制出的 config/registry 现读**，不硬编码权重。

## 2. 已通路径与实测数字

### 2.1 路径 A：registry（`model_gateway.add_user_model` → `model_registry.json` → 自动进融合）

`test_registry_added_visual_model_flows_to_sources_wbf_and_gui`：

1. `add_user_model("mock_vision_r839", kind="local_weights", weights_paths=[...], capabilities=["vision","bbox"], registry_path=tmp_registry)`。
   - 返回 `enabled=true`、`weight_for_fusion=0.3`、`tested=false`、`fusion_source=true`、`user_added=true`、`origin=user_weights`。
2. `fusion_sources_from_registry(load_registry())` 含该源：`weight=.3`、`tested=false`、`supports_bbox=true`、`note="未实测·仅供参考"`。
3. `bbox_fusion.load_sources(config_path=tmp_cfg, registry_path=tmp_reg)` **不改 config 即自动含** `mock_vision_r839`：`weight=.3`、`enabled=true`、`tested=false`、`origin=registry`、`status=untested`；`active_sources` 含它，`available_sources=True`。
4. `GET /api/fusion_sources`（`create_app(tmp_proj).test_client()`）200：
   - `config_source="configs/fusion_sources.json"`、`registry_source="configs/model_registry.json"`、`registry_error=null`；
   - `user_models` 中一行 `name="user_registry:mock_vision_r839"`、`label="Mock 视觉模型 r839"`、`weight=.3`、`default_weight=.3`、`enabled=true`、`tested=false`、`source_type=user`、`origin=model_registry`、`can_toggle=true`、`status=untested`。
5. **真实 WBF**（读出的 `deepseek_vlm` 权重为 1.5；`count_norm` 把“独立框”按参与源数 K 归一）：

| 输入 | 输出框 | conf | 来源 |
|---|---|---|---|
| 仅 `deepseek_vlm`：`[100,100,200,200] conf .9` | 1 个 | **.9**（K=1） | `deepseek_vlm` |
| 再加 `mock_vision_r839`：`[300,300,400,400] conf .6` | **2 个** | 基线框 **.45**（=.9×1/2）；用户框 **.3**（=.6×1/2） | 两个框分别归因；用户框 `attribution.weight=.3`、`count=1`、`count_norm_factor=.5` |

即：用户框真的进入了 `fuse_wbf`，既新增了一个框，也通过 `count_norm` 改变了基线框的置信度；不是“只登记不参与”。

`test_registry_user_model_weight_change_and_disable_are_reflected`：

- 改 `registry.models[].weight_for_fusion` `.3→.8`：`load_sources` 与 GUI 都变 `.8`；两框重叠 `[100,100,200,200]` vs `[102,102,202,202]` 融合后的 x1 由 `(1.5*100+.3*102)/1.8=100.3333` 变为 `(1.5*100+.8*102)/2.3=100.6957`，归因权重 `.8`。**改权重生效**。
- 改 `registry.models[].enabled=false`：GUI 显示 `enabled=false`、`load_sources`/`active_sources` 已不含它——**但 `fuse_sources` 仍把它的预测合进来（G2）**。

### 2.2 路径 B：config `user_models`（`bbox_fusion.add_user_model` → `fusion_sources.json`）

`test_config_added_user_model_wbf_gui_weight_and_disable`：

1. `bf.add_user_model("mock_cfg_visual_r839", weight_file, weight=.3, label="配置路径视觉模型 r839", config_path=tmp_cfg)` → 写 `user_models[]`，`enabled=true / weight=.3 / tested=false / user_added=true`。
2. `load_sources`：`origin=config_user_models`、`.3`、`status=untested`、`available=true`、`active` 含它；`fuse_sources` 数字与路径 A 相同（1 框 `.9` → 2 框 `.45` + `.3`，用户框 `.3` 权重）。
3. GUI：`user_models` 中出现 `name="mock_cfg_visual_r839"`、权重 `.3`、`enabled=true`、`tested=false`（但标记错，见 G4/G5）。
4. 在临时 `user_models[]` 里 `enabled=false`：`fuse_sources` 收到该预测键仍**正确跳过**，输出回到 1 框 `.9`；GUI `enabled=false`。
5. 重新启用并 `weight=.9`：融合 x1 变为 `(1.5*100+.9*102)/2.4=100.75`、归因 `.9`；GUI `.9`。**启用/停用/权重全生效**。

### 2.3 真实 Ollama 发现（只 GET /v1/models，未调用推理）

本机 11434 在线，`discover_local_endpoints(timeout=3)` 返回 4 个模型：

- `ollama_qwen2_5vl_3b`（`qwen2.5vl:3b`）→ `capabilities=["vision","risk"]`、`vision=true`、`kind=local_endpoint`、`baseURL=http://127.0.0.1:11434/v1`；
- 其余 `qwen2.5-coder:7b` / `qwen3:8b` / `qwen3:4b` → `["text"]`。

在临时 registry 里按字段显式注册 `qwen2.5vl:3b`（`capabilities` 保持发现结果）后（证据 JSON）：

- `gateway_fusion_sources` = `[deepseek_vlm, coco_yolo_ens, grounding_dino, owlv2, ollama_qwen2_5vl_3b]`（gateway 认为它在融合）；
- `bbox_fusion_user_sources` = `[]`；`load_sources` = 原 8 个内置源，**没有它**（G1）。
- `add_user_model(**discovered_entry)` 直接抛 `TypeError: ... unexpected keyword argument 'provider'`（G7）；必须手动抽 `id/display_name/kind/base_url/model/capabilities` 才行。

### 2.4 当前真实 GUI 读到的状态（只读 GET，未写）

`create_app(ROOT).test_client().get("/api/fusion_sources")`（08:41 快照）：

- `counts={builtin:8, user:1, enabled:5, total:9}`，`weights_editable=false`；
- `user_models` 唯一一行：`user_model:openai:glm-4v-flash`，`origin=settings`、`weight=.3`、`enabled=true`、`tested=false`、`can_toggle=true`、`configured_current=false`（来自 `.env` 的 `SAFETY_LLM_MODEL`，不是 registry/config 登记）；
- 这唯一一路“我的模型”**不在** `bbox_fusion.load_sources()` 里（见 G3）。也就是说，**现在真实页面上看到的“我的模型 · 可开关”其实不参与融合**；只有用户显式写 registry/config 的模型才可能参与（且仍需 `bbox` 能力，见 G1）。

## 3. 断点、根因与最小修法（只建议，未改代码）

> 行号：server 为 08:45 版本；`src` 未变。修法均未实际应用，修完请去掉对应 `xfail`。

### G1（高）仅 `vision` 的用户模型进不了 `bbox_fusion`——真实 `qwen2.5vl:3b` 正踩此坑

- 现象：`add_user_model(capabilities=["vision","risk"])` 后被 gateway 列为融合源（`fusion_source=true`、`fusion_sources_from_registry` 含它），但 `bbox_fusion.load_sources` / `user_added_sources` 没有它，`fuse_sources` 无从使用它的框。
- 根因：`src/model_gateway.py:765` 对 `vision` **或** `bbox` 都置 `fusion_source=true`，`fusion_sources_from_registry`（`:1098`）也按 `{"bbox","vision"}` 收；`src/bbox_fusion.py:703` 的 `_registry_entries` 却硬性 `if "bbox" not in caps_l: continue`；而 `_discovered_entry`（`model_gateway.py:517`）给视觉模型的 caps 只有 `["vision","risk"]`。
- 最小修法（两边口径对齐；推荐改 fusion，因为 `fuse_sources` 只对“提供了预测”的源生效，多收一个仅 vision 源没有副作用）：
  ```python
  # src/bbox_fusion.py:703
  if not ({"bbox", "vision"} & set(caps_l)):
      continue
  ```
  `fusion_sources_from_registry` 已有 `supports_bbox` 字段，可留给调用方判断“它是否真能出框”。若产品上认定“必须 bbox 才能融合”，则反向改 `model_gateway.py:765` 为 `"bbox" in caps` 并同步 `fusion_sources_from_registry` 与 GUI 文案——但那样“新增视觉模型自动入融合”的承诺要改成“需同时勾选标框能力”。

### G2（高）停用 registry 用户模型不生效：预测键被当“未知源”重新加入

- 复现：`registry.enabled=false` 后 GUI/`load_sources`/`active_sources` 都显示已停用/不含它，但 `fuse_sources(preds,...)` 输出仍是 2 个框（用户框以 `.3` 权重、`count_norm` 照扣），与启用时完全一样。
- 根因链：`src/bbox_fusion.py:705` 在 `_registry_entries` 就把 `enabled=false` 的条目丢掉 → `load_sources` 里没有它 → `fuse_sources`（`:982-997`）查 `by_name` 为 `None`，按 `:990` 的“未知预测键仍按 `user_model_weight=.3` 加入”逻辑重新纳入。config 路径没这个问题，是因为 `load_sources` 保留禁用条目，`fuse_sources` 查得到 spec 后 `:986` 跳过。
- 最小修法：`_registry_entries` **不要按 enabled 过滤**（删 `:705`），让禁用条目留在 `load_sources`（`active_sources` 仍会剔除），`fuse_sources` 就能看到 `enabled=false` 并跳过。若还要覆盖 `fusion_source=false` 的条目，可在 `fuse_sources` 里另建“已知但不可用源名”集合用于剔除预测键。回归：本文件 G2 xfail。

### G3（中高）“模型设置”保存的视觉模型只展示、不融合

- 复现：临时项目 `POST /api/settings {provider:ollama, base_url:http://127.0.0.1:11434/v1, model:qwen2.5vl:3b, api_key:...}`（`SAFETY_ALLOW_PRIVATE_LLM=1`）→ `/api/fusion_sources` 出现 `user_model:ollama:qwen2.5vl:3b`（`origin=settings / source_type=user / can_toggle=true / configured_current=true`）；`bbox_fusion.load_sources` 里没有任何 `qwen2.5vl` 源。真实环境现在也是同一状态（`glm-4v-flash`）。
- 根因：`api_settings_save`（`server.py:1089`）只写 `configs/llm_config.json`；`_fusion_sources_payload`（`:1308-1360`）是**运行时临时合成** settings 行；`bbox_fusion` 只读 `fusion_sources.json` + `model_registry.json`，不读 `llm_config.json`；settings 行还带 `can_toggle=true`，但并没有对应的持久化条目可改。
- 最小修法：设置保存成功后，若 `public["model"]` 判定为视觉模型，调用 `model_gateway.add_user_model(id=f"user_model:{provider}:{model}", kind="api"/"local_endpoint", base_url=..., model=..., capabilities=["vision","bbox",...], weight_for_fusion=.3, tested=False, replace=True, registry_path=...)` 持久化；映射到内置同源（`_builtin_for_settings_model` 现命中 kimi/deepseek）时把 `fusion_source` 置 `false` 或默认 `enabled=false`，避免重复计权。若暂不做，至少应把这类行的 `can_toggle`/文案改为“仅登记，未进融合”。

### G4（中）config `user_models` 在 API 里被当成内置来源

- 复现：只执行 `bf.add_user_model("mock_cfg_visual_r839", ...)` 后 `GET /api/fusion_sources`：该行在 `user_models` 数组里，但 `source_type="builtin"`、`origin="builtin"`、`can_toggle=false`、`default_weight=null`。UI 的 `renderFusionItem` 因此显示“内置来源”、没有“我的模型 · 可开关”标签（`ui/index.html:1834` 只在 `source_type==='user'` 时加）。
- 根因：`server.py:608` 的 `is_user` 只看 `source_type=="user"` 或 `kind=="user"`；而 `bbox_fusion.add_user_model` 写的条目 `kind` 保持传入值（默认 `local_weights`）、`user_added=true`、没有 `source_type`。
- 最小修法：`is_user = item.get("source_type") == "user" or item.get("kind") == "user" or item.get("user_added") is True`；`origin` 默认可给 `"user_config"`。一行修好；回归：本文件 G4 xfail。

### G5（中）GUI 并非“可开关”，只是只读展示

- 事实：`payload["weights_editable"] is False`（`server.py:1479`）；页面写“只读 · 探索性 · 非验收”（`ui/index.html:2064`）、“本页只读，未提供在线编辑”（`:2076`），但同一页又打“我的模型 · 可开关”标签（`:1834`）并写“可启用/停用”；没有任何 `PATCH/POST` 融合来源的端点。本次“可开关/权重生效”都是**直接改临时 JSON 后再调 API**验证的，不是通过页面控件。
- 最小修法（二选一）：① 加 `PATCH /api/fusion_sources/user_models/<name>`（校验 `enabled: bool`、`weight: 0..1`；config 行改 `user_models[]`，registry 行改 `model_registry.json` 对应条目）+ UI 开关/权重输入；② 在 gui-refresh 的文案里把“可开关”改成“改配置文件后生效”，列明 registry 与 config 各自的文件/字段。②零风险但用户仍要手动编辑；①才是真正“GUI 可开关”。

### G6（中低）registry 用户模型在 GUI / 运行时名字不一致 + 同名覆盖导致重复行

- 事实：registry 新增的 `mock_vision_r839` 在运行时源名是 `mock_vision_r839`，在 GUI 是 `user_registry:mock_vision_r839`（`server.py:726`）；页面脚注又让用户去 `fusion_sources.json:user_models` 改开关/权重（`ui/index.html:2076`）。
- 按脚注做同名覆盖 `bf.add_user_model("mock_vision_r839", weight=.7, ...)`：
  - 运行时**生效**：`load_sources` 去重后只留 config 的 `mock_vision_r839`，权重 `.7`（config 优先于 registry）；
  - GUI **重复**：`user_models` 出现 `mock_vision_r839`（错标 builtin）与 `user_registry:mock_vision_r839` 两行，`counts.user` 虚增；原因 `server.py:1293-1306` 按 name 去重，两组 name 不相同且 `model` 为空，匹配不上。
- 最小修法：registry 的 GUI 行直接用 `id` 作为 `name`（或去重时把 `user_registry:` 前缀还原后再比 name），并识别 `user_added`；页面脚注按 `origin` 说明：registry 条目改 `model_registry.json → enabled/weight_for_fusion`，config 条目改 `fusion_sources.json → user_models`。回归：本文件 G6 xfail。

### G7（低）发现条目不能按文档直接传给 `add_user_model`

- 事实：`discover_local_endpoints` docstring（`model_gateway.py:584`）说条目“可直接传给 add_user_model”；实测 `add_user_model(**discovered)` 因 `provider`（以及 `port/vision/source/endpoint/name` 之外的多余 kwarg）抛 `TypeError`。用户从“本地发现”到“加进融合”必须手写字段映射。
- 最小修法：`model_gateway.add_user_model` 增加 `**extra` 并像 `bbox_fusion.add_user_model` 那样过滤/忽略展示字段（或提供 `add_user_model(entry)` 兼容入口）；至少修正文档。回归：本文件 G7 xfail。

## 4. 不改代码时的可用做法（给 lead / 用户）

1. **推荐用 config 路径**（`bbox_fusion.add_user_model(name, weights, weight=.3, config_path=...)`，或手改 `configs/fusion_sources.json:user_models[]`）：`enabled` / `weight` 改完即对 `fuse_sources` 完全生效；但 GUI 标签错标（G4），且没有在线开关（G5）。`capabilities` 不受限，`user_models` 不要求 bbox。
2. **registry 路径**：`model_gateway.add_user_model(..., capabilities=["vision","bbox"])` 且确保 `fusion_sources_from_registry`/GUI 可见；**必须带 `bbox`**（G1），**改权重有效、`enabled=false` 当前无效**（G2，需同时不喂该源预测或等修复）。如果走发现入口，先手动抽字段（G7）。
3. **只走“模型设置”不够**：它只会在 GUI 占一行，不入融合（G3）；必须再登记 registry/config。
4. 在 G1/G2/G3/G5 修复前，不建议对外宣称“任意视觉模型保存即自动参与多路融合、GUI 可开关”。准确说法：**带 bbox 能力的用户模型（registry 或 config）已跑通“登记→WBF→GUI→改权重”；config 路径另支持停用。**

## 5. 证据文件

| 文件 | 内容 |
|---|---|
| `tests/test_usermodel_flow_r839.py` | 9 个测试；3 个通过路径，6 个 strict-xfail 缺口；全部用临时项目副本 |
| `reports/fusion/resident_optimizer/model_gateway/usermodel_flow_r839_pytest.txt` | 最近一次 `pytest -q -rxX` 输出：`3 passed, 6 xfailed in 0.75s` |
| `reports/fusion/resident_optimizer/model_gateway/usermodel_flow_r839_probe.json` | 真实 Ollama 发现结果、`add_user_model(**discovered)` 报错、`qwen2.5vl:3b` 注册后 gateway 列表 vs `bbox_fusion` 列表、真实 config mtime |
| `reports/fusion/resident_optimizer/model_gateway/usermodel_flow_r839.md` | 本报告 |
