# 模型能力网关 r816 — 注册表 + 健康检查 + 路由 + 本地端点发现

- 时间：2026-12-21 01:54（Asia/Shanghai）；负责人：`model-gateway-r816`；蓝图：`reports/fusion/MODEL_GATEWAY_PLAN_r817.md`
- 状态：**模块 / 注册表 / 探针 / 单测已落地；35 passed；`bbox_fusion.load_sources()` 已能读出 6 个源**（`configs/fusion_sources.json` 于 01:50:38 落盘后，内置 6 条的 enabled / 权重 / AP50 已与其对齐）。尚未接 `app/server.py`、`ui/index.html`（只读未改）；未 commit。
- 写范围（只有这 5 个文件）：`src/model_gateway.py`、`configs/model_registry.json`、`tests/test_model_gateway_r816.py`、`scripts/model_gateway_probe.py`、本报告。未改 `app/server.py`、`ui/index.html`、`src/bbox_fusion.py`、`configs/fusion_sources.json`。
- 用户要求落点：自动调用用户提供的 API + 本地小模型 → 本模块负责**注册 / 能力标注 / 健康 / 路由 / 融合来源**；真正的聊天/视觉调用留给后续 orchestrator/server 接线。网关自身**只发 `GET /models`，不发聊天、不跑权重推理**。

## 1. 交付物

| 文件 | 内容 |
|---|---|
| `configs/model_registry.json` | 内置 6 条：`deepseek_vlm` + `coco_yolo_ens` / `yolo_world` / `grounding_dino` / `owlv2` / `ctg2_yolo11s`；无任何 key 值，`apiKeyEnv` 只存 env 名 |
| `src/model_gateway.py` | 纯标准库：注册表读写、健康检查、本地端点发现、`add_user_model`、`route`、`fusion_sources_from_registry` |
| `scripts/model_gateway_probe.py` | 可运行探针：逐条 health + 真探测 11434/1234/8000/8080 + 路由预览；默认回写 `last_health` |
| `tests/test_model_gateway_r816.py` | 35 个单测（mock HTTP server），全部通过（2.36s） |
| 本报告 | API / 用法 / 本机探测结果 / 局限 / 下一步接线 |

## 2. 注册表 schema 与内置条目

顶层（标准形状，`bbox_fusion._registry_entries` 也兼容）：

```json
{
  "schema_version": 1,
  "updated_at": "2026-12-21T01:53:23+08:00",
  "models": [ { ...entry... } ]
}
```

entry 字段（每条都有）：

| 字段 | 含义 |
|---|---|
| `id` / `display_name` / `family` | 唯一 id；展示名；`deepseek` / `local_yolo` / `openvocab` / `user` |
| `kind` | `api` \| `local_weights` \| `local_endpoint` |
| `baseURL` / `apiKeyEnv` / `model` | OpenAI 兼容 base（含版本段）；**只存 env 变量名**；`model` 为请求时的模型名（api / endpoint 用） |
| `weights_paths` | 本地权重路径列表（仓库相对或本机绝对）；`local_weights` 要求全部存在才算 ok |
| `capabilities` | `vision` / `bbox` / `risk` / `text` 的子集；bbox 能力名就是 `"bbox"` |
| `cost_tier` / `latency_tier` | `free_local` \| `paid_api`；`low` \| `medium` \| `high` |
| `enabled` / `fusion_source` / `weight_for_fusion` | 启用；是否进多路融合；融合权重（内置与 `configs/fusion_sources.json` 对齐：1.0/0.4/0.5/0.7；默认禁用 0.15/0.3；用户默认 .3） |
| `tested` / `tested_accuracy_ref` | 是否实测 + 参考准确率（含 `ref` 证据路径与 note）；未实测为 `{"tested": false, ...}` |
| `last_health` | `{status, at, latency_ms, detail, ...}` 缓存（探针/check_health 回写） |
| `source` / `user_added` / `origin` / `notes` | `builtin`/`user`/`discovered`；用户自加判定 `user_added is True` 或 `source == "user"`；`origin` = `builtin`/`user_api`/`user_endpoint`/`user_weights` |

内置条目（`tested_accuracy_ref.pilot15_container_ap50` 均为**探索性参考、非验收**）：

| id | family / kind | capabilities | enabled | 融合权重 | tested AP50 | 证据（`tested_accuracy_ref.ref`） |
|---|---|---|---|---|---|---|
| `deepseek_vlm` | deepseek / api | vision, risk, bbox | true | 1.0 | 0.6923（三路自一致集成） | `reports/fusion/vlm_bbox_pilot15_r798/ensemble_eval_pilot15.md` |
| `coco_yolo_ens` | local_yolo / local_weights | vision, bbox | true | 0.4 | 0.5665（ens_top5 WBF） | `reports/fusion/resident_optimizer/yolo_rescue/ensemble_result_r808.md` |
| `yolo_world` | openvocab / local_weights | vision, bbox | **false** | 0.15 | 0.534（world_l__P_coco__full640） | `reports/fusion/resident_optimizer/vision_zoo/openvocab/rows.json` |
| `grounding_dino` | openvocab / local_weights | vision, bbox | true | 0.5 | 0.5334（gdino-tiny，prompt 扫描最佳） | `reports/fusion/resident_optimizer/openvocab/results/openvocab_rows.json` |
| `owlv2` | openvocab / local_weights | vision, bbox | true | 0.7 | 0.4761（owlv2-base，prompt 扫描最佳） | 同上 |
| `ctg2_yolo11s` | local_yolo / local_weights | vision, bbox | **false** | 0.3 | 0.1531（高召回尾巴，precision 极低） | `reports/fusion/resident_optimizer/special_model/results/ft_ep5_640.json` |

> 启停/权重/AP50 与 `configs/fusion_sources.json` 完全一致（脚本核对 6/6：enabled、weight、AP 均相等）。`yolo_world` 在 r817 融合搜索里未加分、`ctg2_yolo11s` 判为太差，故 config 默认禁用（`enabled=false`）；registry 跟随停用但仍保留登记（含 `preds_path`），手动 `enabled=true` 后可重新进入 route / 多路。`fusion_sources_from_registry()` 只返回已启用的 4 个（deepseek_vlm、coco_yolo_ens、grounding_dino、owlv2）。

要点 / 边界：

- `deepseek_vlm`：`baseURL=https://api.commandcode.ai/provider/v1`，`model=deepseek/deepseek-v4.1-flash`，`apiKeyEnv=COMMANDCODE_API_KEY`。**当前本机未配置这个 env**（项目 `.env` 只有智谱的 `SAFETY_LLM_API_KEY`），所以它现在是 `needs_key`，未发任何请求。要用它：在环境/设置里提供 `COMMANDCODE_API_KEY`，或把 `apiKeyEnv` 改成实际使用的 env **名**（绝不填值）；DSH 的 credential store 不是环境变量，server 接线时需把已配置的 key 以 env 方式传入。
- 权重路径与 `fusion-runtime-r816` 对齐：`coco_yolo_ens` 用 r808 ens_top5 的 5 个绝对路径；`yolo_world` 用 `yolov8l-worldv2.pt`；`grounding_dino` 用 `.../hf/IDEA-Research__grounding-dino-tiny` 目录；`owlv2` 用 `.../hf/google__owlv2-base-patch16-ensemble` 目录；`ctg2_yolo11s` 用 `runs/ctg2_yolo11s_640/weights/best.pt`。
- `configs/fusion_sources.json` 于 01:50:38 由 fusion-runtime-r816 落盘；此前 registry 自包含、`load_sources()` 直接读 registry 的 6 个源；现在同名 builtin 以 config 为准（dedupe by name，registry 只补用户新增源），且内置的 enabled / 权重 / AP50 已与 config 对齐（见 §7）。registry 每条还带 `preds_path`（缓存预测，与 config 一致）。
- 风险/健康：`coco_yolo_ens` 的 2 个权重在 `D:/XHHinfo/tmp/yolo_rescue_weights/`（可能被清理）；5 个路径**全部存在**才 ok，缺则 `missing_weights`。其余权重在仓库内或 datasets 下。
- 准确率口径提醒：`deepseek_vlm` 的 0.6923 是 VLM 三路集成（v3 终版 + v2*.6 + v1*.6），不是单次调用；pilot15 的 GT 是用户确认的 Kimi 预标注框（非人画）；集成权重在同一 pilot 上选。openvocab 数值是同一 pilot 的 prompt/conf 扫描最佳，波动大（如 gdino 0.18–0.53）；`ctg2_yolo11s` 只适合当融合尾巴。**所有数字不是独立验收，不能对外称达标。**

## 3. 模块 API（`src/model_gateway.py`，纯标准库）

```python
ROOT, REGISTRY_PATH, LOCAL_ENDPOINT_PROBES   # 默认注册表路径 / 4 个本机端点
load_registry(path=None) -> dict             # 缺文件返回空注册表；坏 JSON 抛 ValueError
save_registry(registry, path=None) -> Path   # 原子写（.tmp + os.replace），不改入参
check_health(entry, timeout=3.0, env=None) -> dict
probe_local_endpoints(timeout=1.0, probes=None, host="127.0.0.1") -> list[dict]
discover_local_endpoints(timeout=1.0, probes=None, host="127.0.0.1") -> list[dict]
add_user_model(model_id, *, kind="api", base_url=None, api_key_env=None, weights_paths=None,
               capabilities=None, model=None, display_name=None, weight_for_fusion=0.3,
               enabled=True, tested=False, tested_accuracy_ref=None, registry=None,
               registry_path=None, save=True, replace=False, ...) -> dict
route(task, require_vision=False, policy="auto", registry=None) -> dict
fusion_sources_from_registry(registry=None) -> list[dict]
tested_accuracy_score(entry) -> float | None
```

### 3.1 `check_health`

- `api`：读 `apiKeyEnv` 指向的环境变量；**无 key → `needs_key`，不发请求**；有 key → `GET {baseURL}/models`，带 `Authorization: Bearer <key>`；401/403 → `needs_key`（key 被拒/未授权）；其它非 2xx / 超时 / 连接失败 → `unreachable`；2xx → `ok`（`endpoint_models` 记前 20 个模型 id）。
- `local_endpoint`：`GET {baseURL}/models`（base 不含版本段时自动补 `/v1/models`）；若配了 `apiKeyEnv` 且 env 有值才带 Authorization，否则匿名；401/403 → `needs_key`；连不上/超时 → `unreachable`。
- `local_weights`：逐个 `Path.exists()`；全部存在 → `ok`；否则 `missing_weights`（`missing_paths` 列出缺失项）；空列表 → `missing_weights`。不发网络。
- 返回：`{status, latency_ms, at, checked_at, http_status, detail, key_env, key_configured, endpoint_models?, missing_paths?}`；**同时就地写回 `entry["last_health"]`**（entry 为 dict 时）。`detail` 只含 HTTP 状态/异常类型，绝不含 URL、请求头、key 值；跨源重定向被拦截（避免 Authorization 被带到别的主机）。
- 无 key 泄漏：测试断言 `json.dumps(result)`、`entry["last_health"]`、落盘 registry 均不含测试 secret（正常路径 `***` 都不出现）。

### 3.2 本地端点发现

- 默认探 `127.0.0.1:11434`(ollama)、`1234`(lm_studio)、`8000`(vllm)、`8080`(llama_cpp) 的 `GET /v1/models`，每个 **1.0s 超时**；端口没开/超时返回 `unreachable`，不抛异常。
- `probe_local_endpoints` 返回逐端口诊断（含 unreachable、latency、url、model_count、entries）。
- `discover_local_endpoints` 返回发现的模型列表；每项：`id`（如 `ollama_qwen2_5vl_3b`）、`name`、`model`、`display_name`、`provider`、`port`、`baseURL`（`http://127.0.0.1:<port>/v1`）、`capabilities`、`vision`、`kind="local_endpoint"`、`family="user"`、`source="discovered"`。
- 命名启发式：含 `vl` / `vlm` 独立词（正则，`qwen2.5vl:3b` 可命中）、`vision`、`llava`、`minicpm-v`、`gemma3`、`qwen-vl`、`internvl`、`pixtral`、`moondream` 等 → `["vision","risk"]`；否则 `["text"]`。**纯名称启发式，不验证真实能力；embedding 模型也会标 text**。
- 发现的模型**不会自动写进 registry**（避免误外发/污染）；由调用方 `add_user_model` 确认注册，默认未实测、权重 .3。

### 3.3 `add_user_model`

- 必填：`model_id`；`kind` 三选一；`api` 需 `base_url` + `api_key_env`；`local_endpoint` 需 `base_url`；`local_weights` 需 `weights_paths`。`api_key_env` 必须是合法环境变量名；**若误传真实 key 会被 ValueError 拒绝，错误信息不回显该值**。
- 默认：`enabled=True`、`weight_for_fusion=0.3`、`tested=False`、`tested_accuracy_ref={"tested": false, "note": "未实测 · 用户自加，仅供参考"}`、`cost_tier` = api→`paid_api` / 本地→`free_local`、`source="user"`、`user_added=True`、`origin=user_api|user_endpoint|user_weights`。
- **`capabilities` 含 `vision` 或 `bbox` → `fusion_source=True`**（自动入多路）；纯 `text`/`risk` → False。缺省 `capabilities` = `["text"]`。
- 同 id 默认报错；`replace=True` 覆盖。`registry=` 传入时就地追加（测试/批量）；`registry_path=` 指定落盘；`save=True` 且传 `registry_path` 时写盘；`registry=None` 时默认写 `configs/model_registry.json`。返回新 entry。

### 3.4 `route` — 只读注册表，不探测、不调用模型

返回：

```python
{
  "task", "policy", "require_vision", "generated_at",
  "primary": "第一个候选 id" | None,
  "candidates": [{rank, id, display_name, family, kind, capabilities, cost_tier,
                  health_status, tested, accuracy, weight_for_fusion, user_added,
                  reasons: [...], reason: "；".join(reasons)}],
  "fallback_chain": ["候选 id", ..., "local_bbox_fusion"?, "rules"?, "human_review"],
  "local_fusion_sources": [{id, weight_for_fusion, tested, accuracy, health_status, ...}],
  "excluded": [{id, reasons: [...], health_status}],
  "terminal_notes": {...}, "notes": [...]
}
```

任务 → 能力（任一命中即算匹配，OR）：

| task | 需要的能力 | 说明 |
|---|---|---|
| `bbox` | `bbox` | VLM bbox API 主路 + 本地 bbox 源 |
| `risk` | `risk` | 本地 bbox 权重不直接做风险判定（走 `local_bbox_fusion` 阶段） |
| `review_second_opinion` | `vision` 或 `risk` | 本地 `local_weights` 只出框，**不进直接候选**（走融合兜底）；本地端点 VLM 可做复核 |
| `text` | `text` | 不接 rules 兜底 |

过滤与排序（越小越先）：

1. 剔除：`enabled=false`、能力不匹配、`require_vision=True` 但无 `vision`、policy 不允许的 kind（`local_only` 排除 api；`api_only` 排除本地）、`last_health.status` ∈ {`needs_key`,`unreachable`,`missing_weights`}（进 `excluded`，带原因）。**health 只读缓存，不重新探测。**
2. 健康：`ok` 先于 `unknown`（unknown 仍可作候选，但理由里写明「调用前请 check_health」）。
3. 策略层级：`auto` → API(0) 先于本地；`bbox` 本地里 `local_weights`(1) 先于 `local_endpoint`(2)；非 bbox 任务 `local_endpoint` 先于 `local_weights`。`local_only` → 仅本地，bbox 时 local_weights 先；`api_only` → 仅 api（层级都是 0）。
4. 已实测（`tested_accuracy_ref.tested`）先于未实测；再按参考 AP50 降序；再按 `weight_for_fusion` 降序；再按注册表顺序（稳定）。
5. `fallback_chain` = 候选 id 顺序 + （`risk`/`review_second_opinion` 且 policy 允许本地且有可用 bbox 源时）`local_bbox_fusion` + （`bbox`/`risk`/`review_second_opinion` 且 policy ∈ auto/local_only 时）`rules` + 恒有 `human_review`。`text` 只有候选 + `human_review`；`api_only` 无本地阶段、无 `rules`。`local_bbox_fusion` 的具体源见 `local_fusion_sources`（只取 enabled、含 bbox、本地 kind、cost 非 paid、`fusion_source` 不为 False、health 非不可用的源，按 health/实测/AP50/权重排序）。
6. **`bbox` 结果始终应经 `src/bbox_fusion.py` 融合**（源 = `fusion_sources_from_registry`）；风险条件始终可转 `human_review`。

当前默认 registry（`deepseek_vlm` 无 key → 被排除）下的预览：

```
bbox/auto            primary=coco_yolo_ens  chain=coco_yolo_ens -> grounding_dino -> owlv2 -> rules -> human_review
bbox/local_only      primary=coco_yolo_ens  chain 同上
risk/auto            primary=None           chain=local_bbox_fusion -> rules -> human_review
                                          local_fusion=coco_yolo_ens+grounding_dino+owlv2
risk/vision+auto     primary=None           chain=local_bbox_fusion -> rules -> human_review
review_second_opinion/auto primary=None     chain=local_bbox_fusion -> rules -> human_review
risk/api_only        primary=None           chain=human_review
# 被排除：deepseek_vlm（needs_key）、yolo_world / ctg2_yolo11s（enabled=false，与 fusion_sources.json 对齐）
```

若 `COMMANDCODE_API_KEY` 配置且 `check_health` 为 ok，则 `api_main` 进入 auto 的 bbox/risk/review 候选第一位（已用内存模拟验证；真实 key 未配置，无法实测调用）。

### 3.5 `fusion_sources_from_registry`

- 返回 `enabled` 且 `fusion_source` 不为 False 且 capabilities 含 `vision`/`bbox` 的源（保持注册表顺序）；每项：`{id, display_name, family, kind, capabilities, supports_bbox, weight, weight_for_fusion, tested, accuracy, tested_accuracy_ref, fusion_source, user_added, source, weights_paths, baseURL, note}`；未实测条目的 `note="未实测·仅供参考"`。
- 当前默认 registry 返回 **4 个已启用内置源**：`deepseek_vlm`(1.0)、`coco_yolo_ens`(0.4)、`grounding_dino`(0.5)、`owlv2`(0.7)；`yolo_world` / `ctg2_yolo11s` 虽登记为 `fusion_source=true` 但 `enabled=false`（与 `configs/fusion_sources.json` 一致），不进多路。`bbox_fusion.load_sources()` 从 config 读出 6 条含启停标记（见 §7）。用户新增的 vision/bbox 模型会自动出现在这里（`bbox` 能力同时满足 `bbox_fusion` 的 `"bbox" in capabilities` 过滤器；`add_user_model` 对 vision-only 也置 `fusion_source=True`，`bbox_fusion` 不会拿它当 bbox 源，`supports_bbox` 为 False）。

## 4. 用法

```python
# 仓库根目录；pytest 已通过 conftest 把 src/ 加入 sys.path
import sys; sys.path.insert(0, "src")
import model_gateway as gw

# 1) 注册表 + 健康检查（api 无 key 不会发请求）
reg = gw.load_registry()
for e in reg["models"]:
    print(e["id"], gw.check_health(e)["status"])
gw.save_registry(reg)                     # 回写 last_health

# 2) 本机端点发现 → 用户确认注册（默认未实测 .3，自动进多路）
for d in gw.discover_local_endpoints():
    print(d["name"], d["capabilities"])
# gw.add_user_model(d["id"], kind="local_endpoint", base_url=d["baseURL"], model=d["name"],
#                   capabilities=d["capabilities"], display_name=d["display_name"])

# 3) 注册用户 API（只传 env 名）
gw.add_user_model("my_vlm", kind="api", base_url="https://api.example.com/v1",
                  api_key_env="MY_VLM_KEY", model="my-vl-model",
                  capabilities=["vision", "risk"], display_name="我的 VLM")

# 4) 路由（不调用模型）
r = gw.route("bbox", policy="auto")
print(r["primary"], r["fallback_chain"])
r = gw.route("risk", require_vision=True, policy="local_only")

# 5) 融合来源
for s in gw.fusion_sources_from_registry():
    print(s["id"], s["weight"], s["tested"], s["supports_bbox"])
```

探针（真探测本机端口 + 列注册表 health；不调用聊天 API）：

```bash
.venv/Scripts/python.exe scripts/model_gateway_probe.py            # 表格 + 路由预览，回写 last_health
.venv/Scripts/python.exe scripts/model_gateway_probe.py --json     # 机器可读
.venv/Scripts/python.exe scripts/model_gateway_probe.py --no-write --no-discover
```

## 5. 本机探测结果（2026-12-21T01:53:23+08:00，`scripts/model_gateway_probe.py`，exit=0，耗时 3.39s）

注册表 health（不调用聊天；api 只判断 key 是否存在）：

| id | kind | status | latency_ms | detail |
|---|---|---|---:|---|
| `deepseek_vlm` | api | **needs_key** | 0.0 | 未配置环境变量 `COMMANDCODE_API_KEY`，未发送请求 |
| `coco_yolo_ens` | local_weights | **ok** | 0.1 | 5/5 个权重路径存在 |
| `yolo_world` | local_weights | **ok** | 0.0 | 1/1 个权重路径存在 |
| `grounding_dino` | local_weights | **ok** | 0.0 | 1/1 个权重路径存在 |
| `owlv2` | local_weights | **ok** | 0.0 | 1/1 个权重路径存在 |
| `ctg2_yolo11s` | local_weights | **ok** | 0.0 | 1/1 个权重路径存在 |

本机端点（每个 1.0s 超时，`GET /v1/models`）：

| provider | 地址 | status | latency_ms | 结果 |
|---|---|---|---:|---|
| ollama | 127.0.0.1:11434 | **ok** | 16.4 | 4 个模型 |
| lm_studio | 127.0.0.1:1234 | unreachable | 1001.8 | 请求失败（TimeoutError） |
| vllm | 127.0.0.1:8000 | unreachable | 1005.8 | 请求失败（TimeoutError） |
| llama_cpp | 127.0.0.1:8080 | unreachable | 1006.6 | 请求失败（TimeoutError） |

发现模型（4 个，全部来自 Ollama）：

| name | capabilities（启发式） | 建议 id |
|---|---|---|
| `qwen2.5vl:3b` | **vision, risk** | `ollama_qwen2_5vl_3b` |
| `qwen2.5-coder:7b` | text | `ollama_qwen2_5_coder_7b` |
| `qwen3:8b` | text | `ollama_qwen3_8b` |
| `qwen3:4b` | text | `ollama_qwen3_4b` |

> 说明：本次探测只 GET `/v1/models`；**没有**向 Ollama 发聊天/视觉请求，模型是否真的支持视觉仅按名称判断（`qwen2.5vl` 命名启发式为 vision+risk，**未实测**）。LM Studio / vLLM / llama.cpp 三个端口未开（1s 超时），无异常。实测 `last_health` 已回写 `configs/model_registry.json`（`updated_at=2026-12-21T01:53:23+08:00`）；重复运行会刷新。`needs_key` / 停用的条目在探测时仍会做 weight 存在性/环境变量检查（`ok` 仅表示本地权重就绪，不代表其 enabled）。

## 6. 单测

```bash
.venv/Scripts/python.exe -m pytest tests/test_model_gateway_r816.py -q
# 35 passed in 2.36s
```

覆盖（全在 `127.0.0.1` 临时 mock HTTP server 上，无外网、无聊天调用）：

- 注册表：缺文件空表、坏 JSON、list / id-map 容错、原子保存与回读、不入参 mutation、内置 6 条字段契约（含与 `fusion_sources.json` 对齐的 enabled/权重）、`preds_path` 存在、无明文 key/Authorization。
- `check_health`：api 带 key ok（校验 `Authorization: Bearer …`、`last_health` 回写、结果/缓存无 secret）；无 key → needs_key 且**零请求**；401 → needs_key；500 → unreachable；closed port → unreachable；local_endpoint ok（匿名、`/v1/models`、endpoint_models）；local_weights ok / missing_weights（`missing_paths`）/空列表。
- 发现：`probe_local_endpoints` ok + unreachable；vision 启发式（qwen2.5-vl、qwen2.5vl、llava、minicpm-v、gemma3、llama3.2-vision → vision+risk；coder/qwen3/nomic/civil-model → text，验证无 `vl` 子串误报）；closed port 返回空且不抛；默认探测清单与 1s 超时。
- `add_user_model`：api vision → 默认值 + `fusion_source=True` + 落盘无 secret + `fusion_sources` 含未实测 .3；local_weights bbox 自动入多路；local_endpoint text 不入；缺省 text；重复/`replace`；传入 registry 就地追加；非法 kind/base_url/env 名/能力/权重/明文 key 误传（错误信息不回显）。
- `route`：auto bbox 顺序（api → local_weights 按 AP50 → 未实测 local_endpoint）、理由/`reason` 拼接、fallback_chain、excluded 原因、只读不探测（monkeypatch `check_health`/`_get_models` 抛错仍通过、registry 前后相等）；auto risk（已实测 API 先于未实测 API → 本地端点 → `local_bbox_fusion` → rules → human）；`review_second_opinion` 排除 local_weights 直接候选、保留本地端点 VLM；require_vision；local_only 无 api；api_only 无本地/无 rules；text 无 rules；unknown 排在 ok 后、权重 tie-break；全不健康时终端兜底；未知 task/policy 抛 ValueError；真实 registry 无 key 的 risk/review 兜底链。
- `fusion_sources_from_registry`：过滤 disabled / text / fusion_source=False / 缺字段旧 bbox 兼容；字段与未实测 note；真实 registry 返回 4 个已启用内置（[1.0, .4, .5, .7]），停用的 yolo_world / ctg2 仍登记但不进多路。
- 探针脚本：`--json --no-discover --registry <tmp>` 运行、health 回写、路由预览、`--no-write` 不写。

## 7. 与 `bbox_fusion` 的集成验证（只读，未改其文件）

时间线：`src/bbox_fusion.py` 于 01:42 落盘；`configs/fusion_sources.json` 于 01:50:38 落盘。**config 落盘前** `load_sources()` 直接读 `configs/model_registry.json`，实测读出 6 个源（origin=registry，权重 0.35/0.3/0.12/0.08/0.08/0.07，全部 enabled）——证明 registry 自包含可独立工作。**config 落盘后**（当前状态）同名 builtin 以 config 为准（origin=config，dedupe by name），实测：

```
n_sources: 6   # 全部 origin config；
deepseek_vlm   | origin config | weight 1.0  | enabled True  | ap 0.6923
coco_yolo_ens  | origin config | weight 0.4  | enabled True  | ap 0.5665
grounding_dino | origin config | weight 0.5  | enabled True  | ap 0.5334
owlv2          | origin config | weight 0.7  | enabled True  | ap 0.4761
yolo_world     | origin config | weight 0.15 | enabled False | ap 0.534
ctg2_yolo11s   | origin config | weight 0.3  | enabled False | ap 0.1531
user_models: []
```

- 一致性核对脚本（registry ↔ config）：6/6 的 `enabled`、`weight_for_fusion`、`pilot15_container_ap50` 全部相等（`0.6923 / 0.5665 / 0.534 / 0.5334 / 0.4761 / 0.1531`）。registry 已按 config 同步 `enabled`（yolo_world、ctg2_yolo11s 停用）与权重；`fusion_sources_from_registry()` 因此只返回 4 个已启用源。
- 已核对 `bbox_fusion.py` L655-722：它要求 `enabled`、`fusion_source` 为真、`"bbox" in capabilities`，用 `name <- id`、`label <- display_name`、`weight_for_fusion`、`tested_accuracy_ref.pilot15_container_ap50`、`source`/`user_added` 判用户源——与 registry 完全兼容。6 个内置 id 与 config 的 `name` 完全相同，不会产生重复源；`fusion_sources.json` 里 `user_models` 目前为空。
- 用户通过 `add_user_model` 新加的 bbox 源只写 registry；`bbox_fusion.load_sources()` 会把它作为 registry-only 源自动加入多路（要求 `enabled=true`、`fusion_source=true`、`"bbox" in capabilities`、`weights_paths` 可用）。`fusion_sources_from_registry()` 与 `bbox_fusion.load_sources()` 的内置集合在启用项上一致（4 个）。

## 8. 局限与下一步（接 server / UI）

1. **尚未接 server/UI**（不在本次写范围）。建议接线：
   - `GET /api/models`：返回 registry（去掉任何 key 字段，只留 `apiKeyEnv`、`key_configured`）+ `fusion_sources_from_registry()` + 最近发现结果；`POST /api/models/health` 或 `/api/models/<id>/test` → `check_health` 后 `save_registry`；`POST /api/models/discover` → `discover_local_endpoints`；`POST /api/models` → `add_user_model`（用户确认后）；`PATCH /api/models/<id>`（enabled/weight）；`POST /api/models/route-preview` → `route`。
   - 设置页「模型与能力」：内置表 + 参考准确率（标探索性、非验收）；用户模型标「未实测·仅供参考」、可开关/调权/移除；policy 选择；本机发现列表 + 「添加」按钮（默认 .3、未实测）。
   - orchestrator：按 `route()` 的 `fallback_chain` 逐级尝试，失败/429/超时写 evidence 再下一级；bbox 结果始终过 `bbox_fusion`；风险/复核最终转人审。**本次未实现实际调用与自动 fallback 执行**，只给顺序与理由。
2. **API key 来源**：本模块只读环境变量；当前 `.env` 只有 `SAFETY_LLM_API_KEY`（智谱），`COMMANDCODE_API_KEY` 未配置 → 实测 `deepseek_vlm` 为 `needs_key`。server 接线时需把设置页/DSH 凭据里的 key 通过环境变量或 `check_health(..., env={...})` 注入；绝不要把 key 写进 registry/日志/响应。若用户用不同 env 名，改 `apiKeyEnv` 的名字即可。
3. `check_health` 只证明 `GET /models` 可达/鉴权通过，**不等于模型可用、有视觉能力或质量达标**；限流、模型下线、余额不足等只有真正调用时才知道。`last_health` 是缓存（探针/测试时写），`route` 不会实时刷新；调用前或失败后应再 `check_health`。
4. 准确率全部是探索性 pilot15 参考：小样本（15 图 / 71 框）、GT 为 Kimi 预标注并经用户确认、openvocab 为 prompt 扫描最佳、VLM 为自一致集成；**不是独立验收，不能作为对外达标声明**。用户新加模型默认 `tested=false`，要一键评测并回写 `tested_accuracy_ref`（未实现，下一步可跑 pilot15/56）。
5. `coco_yolo_ens` 两个权重位于 `D:/XHHinfo/tmp/yolo_rescue_weights`，tmp 清理后 `missing_weights` 是预期（此时可从 `bbox_fusion` 的 config 兜底或把权重复制到稳定目录并改 registry 路径）。其余绝对路径（datasets/relate-sandbox）也依赖本机目录存在。`check_health` 的 `ok` 只看路径存在，不等于权重可加载/推理可用。
6. 本地端点发现为**名称启发式**：不验证视觉能力；embedding/rerank 模型也会被列为 `text`；`qwen2.5vl:3b` 只是按名标 `vision+risk`，未实测。发现结果不会自动注册；用户需确认添加（默认 .3 权重、未实测、自动进多路）。
7. 路由的 `local_bbox_fusion` 是合成阶段：`risk` / `review_second_opinion` 且无可用 API 时 `primary=None`，`fallback_chain` 提示先跑本地 bbox 融合再由 rules/人审判定；本地 bbox 权重不会被伪装成风险判定模型。消费方需识别该 token（或直接看 `local_fusion_sources`）。
8. 仅 OpenAI 风格 `GET {baseURL}/models`；非 OpenAI 路径的 API 需调整 `baseURL` 形状；Anthropic `/v1/models` 等未单独适配。
9. 本模块未实现：实际聊天/视觉调用、自动评测回写、路由日志持久化（`routing_log` 仅返回结构，未落盘）、GUI 展示、多轮 fallback 执行。这些是下一步接 server/UI/orchestrator 的工作。
10. **权重/启停双写风险**：内置源的权威配置是 `configs/fusion_sources.json`（bbox_fusion 以它为准），registry 只是同步镜像（当前 6/6 对齐，`yolo_world`、`ctg2_yolo11s` 两边都停用）。若 fusion-runtime 后续调权/启停而不同步 registry，`route()` / `fusion_sources_from_registry()` 的权重/候选会与 bbox_fusion 不一致；接线时应以 config 覆盖 registry 内置项，或重跑 `scripts/model_gateway_probe.py` 时的同步检查（建议 server 启动时合并：config builtin 优先 + registry 用户源补充）。
11. 发现/路由/健康均为「即时快照」：发现结果不缓存（每次探 4 端口，约 1s/未开端口）；`last_health` 是探针写回的缓存，没有 TTL 自动过期。

## 9. 复现 / 证据

```bash
cd D:/XHHinfo/projects/lab-safety-agent-v0.1
.venv/Scripts/python.exe -m pytest tests/test_model_gateway_r816.py -q      # 35 passed in 2.36s
.venv/Scripts/python.exe scripts/model_gateway_probe.py                    # exit 0, 3.39s（含 3 个 1s 超时）
.venv/Scripts/python.exe -m py_compile src/model_gateway.py scripts/model_gateway_probe.py
git status --short -- src/model_gateway.py configs/model_registry.json tests/test_model_gateway_r816.py \
  scripts/model_gateway_probe.py reports/fusion/resident_optimizer/model_gateway
```

- 测试结果：`35 passed in 2.36s`（2026-12-21 01:53 左右，`.venv` Python 3.12.14 / pytest 9.2.0）。
- 探针：exit 0，3.39s；health 6 条（1 needs_key + 5 ok）；本机端口 1 ok（Ollama 4 模型）+ 3 unreachable（1s 超时）。
- 集成：`bbox_fusion.load_sources()` 读出 6 个源（config 落盘后 origin=config；registry 与 config 的 enabled/权重/AP 6/6 对齐，见 §7）。
- 未 commit；`git status` 中本任务新增仅上述文件。
