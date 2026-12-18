# storage 真实预检 pilot 报告（task-29）

- 日期：2026-12-19（运行时间为 UTC 2026-12-18T18:21:25Z–18:22:52Z / Asia/Shanghai 2026-12-19 02:21:25–02:22:52）
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 分支 / HEAD：`1218noon` / `0a92a32`（完整 HEAD `0a92a3275472af4a3e8d2fcfcc2d6c55d30c1080`）
- 任务：`task-29`（storage 真实预检 pilot 与受控 provenance runner）
- 结论标签：**storage_precheck_pilot_only__candidate_shadow_only**
- 不冒充：**非 189 additive 验收、非 provenance_verified、非 release、非 cutover**；shelf 保留且继续 **HOLD**。

## 0. 一句话结论

受控 runner 用既有 `.env` 的 `OpenAICompatibleVisionLLM`（host `open.bigmodel.cn`，模型 `glm-4v-flash`，`base64` 图片格式）对 **3 张真实的、既不在 189 份 dev 报告也不在 `blind_v1` 的 EHS 试剂柜照片**发起专用 storage 预检；正式轮 `sp-20261218T182234Z-2d663adf` **3/3 张均得到有效 sidecar、共 3 条真实 observation**（经现有 `load_sidecar` 校验，并经 `evaluate_storage_shadow` 复核），8 个三态字段共 24 个单元格 **complete_rate = 100%**（24/24 true/false，0 unknown，其中 true 12、false 12）。但该批 **shadow candidates = 0**：模型在 3 条 observation 上均把 `mixed_storage_observed` 判为 `false`，且 `disordered_accumulation_observed` 与 `bagged_containers_mixed` 均为 `false`，不满足 `RR-REAGENT-STORAGE-001` 的 AND 条件。首轮 `sp-20261218T182125Z-d8409488` 的 3 次图片尝试则因 runner 初始 `max_tokens=2048` 超出该模型上限 `[1,1024]`，被 provider 以 HTTP 400（code 1210）拒绝，已原样留在拒收记录中；修正 runner 参数后以新 `run_id` 重跑，未覆盖首轮产物。

**189 份既有 dev 报告的 `storage_observations` 仍为 0；本 pilot 没有向 189 写入任何 sidecar/obs，没有重跑或改动 additive shadow，没有改主流程，没有运行 `blind_v1`，没有提交 git，没有打印或保存 Key。**

## 1. 范围、交付物与不变量

本任务只写了允许范围内的文件：

- [scripts/storage_precheck_pilot.py](../../scripts/storage_precheck_pilot.py)：可复跑 runner（默认最多 3 张图；真实调用既有视觉模型；严格校验 `storage-precheck-output-v1`；机械组装 `storage-sidecar-v1`；调用现有 adapter 校验并跑 shadow 规则）。
- `reports/fusion/storage_pilot/runs/sp-20261218T182125Z-d8409488/`：首轮参数错误被拒 run（10 个文件，含 manifest、3 个 rejection、prompt/schema）。
- `reports/fusion/storage_pilot/runs/sp-20261218T182234Z-2d663adf/`：正式有效 run（22 个文件：manifest、output-schema、3 组 raw response/content/payload、3 个 sidecar、3 个 shadow 结果、4 个 prompt、summary）。
- [reports/fusion/storage_pilot/README.md](storage_pilot/README.md)：产物索引与复跑方法。
- 本报告。

没有修改 `src/`、`tests/`、`configs/`、`data/`、`app/`、`ui/`、`scripts/` 下任何既有文件，没有修改 189 份 dev 报告，没有做 git commit。运行前基线：`tests/test_storage_sidecar.py` + `tests/test_reagent_storage_rules.py` **102 passed**。

## 2. 模型、prompt、schema 与调用参数（脱敏）

| 项 | 值 |
|---|---|
| 配置来源 | 项目既有 `.env`，由 `src/llm.py: load_llm_settings()` 读取 |
| base_url host | `open.bigmodel.cn`（scheme `https`；未打印 Key，不把 Key 写入任何产物） |
| 请求模型 / 实际返回模型 | `glm-4v-flash` / `glm-4v-flash`（3/3 一致；返回别名，非不可变 revision，`reproducibility_limited=true`） |
| 图片格式 | `base64`（与既有 `OpenAICompatibleVisionLLM.image_format` 一致） |
| key 状态 | `has_api_key=True`；只打印/记录该布尔值；Key 值未进入 stdout、manifest、raw、sidecar、rejection 或报告 |
| 客户端 | `OpenAICompatibleVisionLLM`（直接实例化，不走 `get_llm()` 的 Mock 回退，也不使用 `MockLLM`） |
| 调用方式 | `llm._post(messages)`，messages 仅含专用指令 + 当次图片；不传 CSV/历史标签/旧结论 |
| 请求参数 | `temperature=0.0`；`response_format={"type":"json_object"}`；`max_tokens=1024`；`timeout_seconds=90`；`max_retries=2`；`rate_limit_retries=2`；429/瞬时错误单图最多 5 次尝试；串行，图间 sleep 2.0s |
| prompt 版本 / 模板 SHA-256 | `storage-precheck-pilot-v1` / `312e1ccd03a80bd75f42491576394de5af6c82fae232e9836d13b7e01dcb6111`（正式轮；每图 rendered prompt 的 SHA 另记在各自 item 与 `prompts/item_*.txt`） |
| 原始输出 schema | `storage-precheck-output-v1`；schema canonical SHA-256 `6217f91ae26f97368010fa4829db8fba40009b9d63f53eaa5068c1645603975e`；schema 原文存于正式 run 的 `output-schema.json` |
| sidecar 契约 / adapter | `storage-sidecar-v1`；`src/storage_sidecar.py` SHA-256 `fa66dd363333a0ca1f8f792c20bfbd94b7b75cca96a02e9f81870d2ea512d5b2` |
| shadow 规则 | `RR-REAGENT-STORAGE-001`；`src/reagent_storage_rules.py` SHA-256 `78d255ff5401e916790d13096819e5fafdddc88af20d00a720184f4450611071`；`rule_mode=shadow_only` |
| runner 源码 SHA-256（正式轮） | `452b42d1179b03baf98bb07999c442d124c31c97cd6458983b30e694ee8c2747`（与当前 `scripts/storage_precheck_pilot.py` 文件一致） |

### 2.1 专用 prompt 的约束

prompt 要求模型只依据当次图片直接可见证据输出严格 JSON，并明确：

- 顶层恰好 4 个字段：`schema_version`、`status`（`completed` / `insufficient_evidence` / `refused`）、`observations`、`uncertainty`；
- 每个 observation 恰好 18 个字段：`zone{location,bbox_xyxy}`、`subject_instance_ids`（本 pilot 必须为 `[]`，不提供实例注册表）、8 个 storage 三态决策字段、`per_container_labels`、`evidence`、`uncertainty`、`unknown_reasons`、`confidence`、`identity_verified`、`hazard_class`、`inventory_id`；
- 三态只能是 JSON `true` / `false` / 字符串 `"unknown"`，不接受 `null`、数字或文本布尔；`unknown` 不等于 `false`；
- 任一决策字段为 `"unknown"` 时必须在 `unknown_reasons` 给原因且 observation `uncertainty` 非空；非 `unknown` 字段不得写入 `unknown_reasons`；
- `bbox_xyxy` 必须是图片像素坐标下的 4 个整数，不越界；`zone.location` 必须是可定位区域描述；不推断配伍禁忌/泄漏/危险类别；不输出化学名或库存 ID；
- **不要求也不允许模型自报 `observation_id`、`source`、`check_type`、`source_image`、`run_id`、`model`、`image_sha256` 等 provenance/身份字段**；这些全部由 runner 计算/注入。

runner 侧校验分两层：

1. **raw schema + 交叉校验**（`validate_raw_payload`）：根/observation 字段白名单、枚举、三态类型、bbox 整数与图内范围、`zone.location` 可定位性、`subject_instance_ids=[]`、`per_container_labels` 内部形状、`unknown_reasons` 与 `unknown` 的一致性、unknown 时 `uncertainty` 非空、`confidence∈[0,1]`、`hazard_class`/`inventory_id` 类型；任何错误整图拒收，不修补、不危害性截取；
2. **现有 adapter**（`load_sidecar(path, expected_image_sha, image_size)`）：对已组装的 `storage-sidecar-v1` 重新校验 schema、哈希/尺寸绑定、确定性 `observation_id`、字段白名单、重复 ID 等。

runner 只做机械转换：`source="storage_precheck"`、`check_type="storage"`、`frame_id=null`、`source_image`、`image_sha256`、宽高、`produced_by` 由 runner 写入；`observation_id = "obs_" + sha256(canonical({schema,image_sha256,source,check_type,zone,subject_instance_ids}))[:16]` 由现有 `storage_sidecar.observation_id()` 计算；视觉字段逐项原样复制；raw-only 的 `unknown_reasons` 只用于 raw 校验，不写入 sidecar（不是 sidecar 白名单字段）。没有从 `evidence`、文件名、标签或旧报告推导任何三态。

## 3. 图片样本（真实 EHS 试剂柜照片，均在 189 dev 与 blind_v1 之外）

3 张图均取自 `data/real_ehs_curated/`，为真实拍摄的实验室试剂/试剂柜场景。runner 一次读入原始字节，用同一份字节做 SHA-256、Pillow 解码尺寸、base64 请求与事后 hash 稳定性核对；**未 resize、未裁剪、未重编码**。默认选取的 3 张均**不出现在** `reports/risk_parallel/{clean_synthetic_dev_eval_final,normal30_final2,real_ehs_clear_verified_final2}/multi` 的 189 份 dev 报告中，且其 SHA-256 不在 `data/real_ehs_blind_v1` 的 19 张图内（runner 启动时还以内容哈希 + 路径双重拒绝 `blind_v1`；本次检查 `selected_images_in_blind_v1=false`）。

| item | 源文件 | SHA-256 | 尺寸 (W×H) | 字节数 | MIME |
|---|---|---|---:|---:|---|
| item_01 | `data/real_ehs_curated/ehs_013_nefu_20240914_p04_017.jpeg` | `a108895ae20e041bff411f27678ce821f3bec4fd6a95631f220a5e5230cb5d94` | 260×347 | 16978 | `image/jpeg` |
| item_02 | `data/real_ehs_curated/ehs_022_nefu_20250708_p04_015.jpeg` | `567d13e67d47b22b32495b19097fdd8f4f0d5073a0a2f9ba27305d285a688c9e` | 554×347 | 21911 | `image/jpeg` |
| item_03 | `data/real_ehs_curated/ehs_001_nefu_20240914_p03_000.jpeg` | `ad3e2fb62b85d28883a06c71f479005f30646cd91e1d6b9def28474a94672efc` | 260×347 | 14337 | `image/jpeg` |

样本选择依据仅用于覆盖真实试剂柜场景：item_01 为带袋装容器的多层柜架，item_02 为柜内托盘上成排试剂瓶，item_03 为柜内上下层试剂瓶/袋装容器。图片未携带标签、预期风险或历史结论进入本次调用；不得把选择理由当作模型输出或人工真值。

补充：`ehs_013` / `ehs_022` / `ehs_001` 也不在 189 的 `real_ehs` 19 份名单（`ehs_003,004,005,008,014,015,017,018,019,023,028,035,036,037,039,040,041,042,044`）内。故本次 pilot 结果不能外推到 189 验收，也没有污染 189 dev 报告。

## 4. 真实 attempts 与运行账本

### 4.1 尝试计数

| run_id | UTC 时间 | runner 图片尝试 | provider 成功 HTTP 调用 | 有效 sidecar | 有效 observation | 被拒图片项 | 说明 |
|---|---|---:|---:|---:|---:|---:|---|
| `sp-20261218T182125Z-d8409488` | 18:21:25Z–18:21:31Z | 3 | 0 | 0 | 0 | 3 | 首轮参数错误（`max_tokens=2048` 超出 GLM 上限），HTTP 400 / code 1210；0 条 raw/obs |
| `sp-20261218T182234Z-2d663adf` | 18:22:34Z–18:22:52Z | 3 | 3 | 3 | 3 | 0 | 正式轮；3/3 sidecar 通过现有 adapter；3 条 shadow 观察均 `not_confirmed`，0 candidate |
| **累计** | — | **6** | **3** | **3** | **3** | **3** | 有效产物全部来自正式轮；首轮仅留拒收证据 |

口径说明（避免数字歧义）：

- **runner 图片尝试** = 每个选定图片调用一次 `_process_item` 并发出一次受控 provider 调用（底层 `_post` 的重试不另计为图片项）。累计 6 个图片项尝试：首轮 3 项全被拒，正式轮 3 项全成功。
- **provider 成功 HTTP 调用** = `OpenAICompatibleVisionLLM.calls` 的增量，仅成功返回并解析为 JSON 的响应计数：首轮 0，正式轮 3。
- **失败 HTTP 请求数没有逐请求遥测**。首轮每个图片项在 `_post` 中收到 HTTP 400 后会按代码路径去掉 `response_format` 再试一次（`src/llm.py` `_post` 的 `err.code == 400 and response_format` 分支），因此首轮 3 个图片项约产生 **6 次失败 HTTP 请求（推算，不是网关抓包计数）**；连同正式轮 3 次成功调用，两轮合计约 9 次 HTTP 请求。本报告不把 6/9 声称为网络层实测计数。
- 正式轮 3 次调用耗时分别为 4004 ms、5356 ms、4054 ms（单次 `llm._post` 包裹耗时）；服务端返回 `id` 分别为 `202612190222331fce21e086aa41d0`、`20261219022239eda912ede7fb4a09`、`20261219022247843c1148b12148fd`；`usage` 分别为 prompt/completion/total = 1703/232/1935、1837/317/2154、1703/257/1960；返回模型均为 `glm-4v-flash`，无 `system_fingerprint`。原始响应中的 `request_id` 亦保存在 raw response 文件中（未写入 manifest 的 `provider_response_id`，后者取响应 `id`）。

### 4.2 首轮拒收详情与修正

- 首轮 3 项均为 `status=rejected`、`stage=provider_call`、`reason=provider_http_400`；rejection 文件：
  - `reports/fusion/storage_pilot/runs/sp-20261218T182125Z-d8409488/rejections/item_01_a108895a.json`
  - `.../item_02_567d13e6.json`
  - `.../item_03_ad3e2fb6.json`
- 错误原文（保留在 rejection）：`调用模型失败（不可重试）：HTTP 400: {"error":{"code":"1210","message":"max_tokens参数非法：限制数值范围[1,1024]"}}`。这是 **runner 的请求参数配置错误**（初始默认 `max_tokens=2048`），不是模型不可用、429、Key 错误、超时或输出不合约；首轮没有 HTTP 200 响应，因此没有 raw response/payload/sidecar，也没有伪造空结果。
- 修正仅在 runner：默认 `max_tokens` 调为 `1024`（GLM-4V-Flash 允许范围 `[1,1024]`），并在 prompt 中补一句“默认只给 1 个最清晰区域观察、保持输出简洁以适应输出 token 上限”。随后以新 `run_id` 重跑正式轮，旧 run 目录原样保留；**没有在见到任何成功模型输出后调整三态语义、判据或提示词诱导候选**。
- 正式轮没有 429、401、403、超时、空 content、Markdown/散文包裹、非 JSON、schema 失败、交叉校验失败、adapter 拒收或 ID 重复。

### 4.3 拒收原因汇总（两轮）

| 原因 | 图片项数 | 轮次 | 阶段 | 是否生成 obs |
|---|---:|---|---|---|
| `provider_http_400`（GLM code 1210，`max_tokens` 越界） | 3 | 首轮 | `provider_call` | 否（0） |
| 输出不合约 / 模型拒绝 / insufficient_evidence / completed 但 0 观察 | 0 | 正式轮 | — | 否 |
| adapter 校验失败 / shadow 复核失败 | 0 | 正式轮 | — | 否 |

## 5. 正式轮逐图结果：raw → adapter → sidecar → shadow

正式 run 根目录：`reports/fusion/storage_pilot/runs/sp-20261218T182234Z-2d663adf/`。每项均保存：`raw/item_*.provider-response.json`（provider 原始响应）、`raw/item_*.content.txt`（content 原文，严格 `json.loads` 整段解析，不抢救 Markdown/散文）、`payload/item_*.structured.json`（解析后的 raw payload，canonical）、`sidecars/item_*/<sidecar_sha256>.json`、`shadow/item_*.json`。

### 5.1 绑定摘要与 observation

| item | observation_id | zone.location | bbox_xyxy | sidecar SHA-256 | raw response SHA-256 | raw content SHA-256 | raw payload SHA-256 |
|---|---|---|---|---|---|---|---|
| item_01（ehs_013） | `obs_9cddbb4b02b5bfa3` | 上层 | `[0,0,260,174]` | `a5818328cdcc50df4dcccd9a567aaabf60ebb753cb25e42595fffb4916c70ee1` | `98b0b212987a057d95414ba889bd1f284912b9d3dfe95a4ed0b5dd754c53809e` | `2782d62ac86088df273e200db89191797f71f36a00d13be7cda51918faab363d` | `81a0bb33b50b19825c74af8162220426857428a433f19986c3334be28de9cb25` |
| item_02（ehs_022） | `obs_c21cd596f3f56f55` | 柜内中层托盘 | `[0,150,554,300]` | `717ffe4f92859a962efd2f3939c66d0bf2f08a2a25386cf56919261085c9c35d` | `85dbf199f1bf1d2c071955b20f3df23ac5d99f8007d0ff6a2cefcb013fd35212` | `de7fc088be81cff02f778efa478d4482b824d4575ef568456b00a56dfa4417a1` | `c87c87a15493d52d953d78255aba2605d14297cb4f1f50b9745f4089ea780471` |
| item_03（ehs_001） | `obs_62bc3c9fe8a0e089` | 上层 | `[0,150,260,250]` | `b5e62a648cfde8ba9d6911fdc44bb162e435c8fee909b2ad2e42346dc11c4f17` | `558df900a85785d5252db12e927cca825c638e3b54af4ad375a0efd29fbfd023` | `ce244bcf180116d2799cfd1fcdbf3717403e63d7506070736f7db37023cee657` | `0ec8acae410ceee32c88b5ba092bbca315750fde63b522f24eec952f4918c961` |

三者共同的 sidecar 绑定：`schema_version="storage-sidecar-v1"`，`sidecar_id="ssc_"+image_sha256[:16]`，`produced_by={"agent":"dedicated_storage_precheck_pilot","model":"glm-4v-flash","run_id":"sp-20261218T182234Z-2d663adf","created_at":"2026-12-18T18:22:34Z"}`；`subject_instance_ids=[]`（3/3）；`per_container_labels` 分别为 item_01 `[]`、item_02 6 条 `label_status=present, confidence=1.0`、item_03 2 条 `label_status=present, confidence=1.0`（标签仅作独立事实保留，不参与 storage 触发、不覆盖任何关系字段）。`identity_verified="unknown"`（3/3），`hazard_class=null`、`inventory_id=null`（3/3）；不建立任何化学身份、配伍禁忌或泄漏结论。

### 5.2 模型原始字段值（三态 8 字段，3/3 取值模式相同）

| 字段 | 值（item_01 / item_02 / item_03） | true 数 | false 数 | unknown 数 |
|---|---|---:|---:|---:|
| `chemical_reagent_present` | true / true / true | 3 | 0 | 0 |
| `co_storage_observed` | true / true / true | 3 | 0 | 0 |
| `same_storage_zone` | true / true / true | 3 | 0 | 0 |
| `mixed_storage_observed` | false / false / false | 0 | 3 | 0 |
| `segregation_visible` | false / false / false | 0 | 3 | 0 |
| `disordered_accumulation_observed` | false / false / false | 0 | 3 | 0 |
| `bagged_containers_mixed` | false / false / false | 0 | 3 | 0 |
| `zone_visibility_sufficient` | true / true / true | 3 | 0 | 0 |

`unknown_reasons={}`（3/3；没有 unknown 决策字段，故无需原因）；`uncertainty=""`（3/3）；顶层 `status="completed"`、`uncertainty=""`（3/3）；`confidence=1`（3/3）。模型未使用任何 `"unknown"` 三态，且对每条 observation 均给出 1.0 置信度；这是模型原始输出，不是校准后的概率。

### 5.3 模型 evidence 原文（逐图，供人审对照）

- **item_01（ehs_013）**：`"上层有多个试剂容器，它们被放置在同一个区域内，没有明显的隔离措施。"`
- **item_02（ehs_022）**：`"多个试剂瓶整齐排列在柜内中层托盘中。"`
- **item_03（ehs_001）**：`"上层有两个试剂瓶，分别位于黄色架子的左右两侧。"`

说明：evidence 仅辅助解释，不替代字段；以上为模型原话。模型对 item_01 的 zone 是上层整片区域 `[0,0,260,174]`，对 item_02 是中层托盘 `[0,150,554,300]`，对 item_03 是上层 `[0,150,260,250]`；人审时应核对 bbox 与 evidence 是否对应真实画面，而不是把 confidence=1 当作正确性证明。

### 5.4 adapter 校验结果

对 3 个 sidecar 分别执行现有 `load_sidecar(path, expected_image_sha, image_size)`：

- item_01：通过，返回 1 条 observation（`obs_9cddbb4b02b5bfa3`）；`image_sha256` 与源图一致（`a108895a…`），尺寸 260×347；canonical observation 内容哈希前缀 `0d9fbbb28e72`。
- item_02：通过，返回 1 条 observation（`obs_c21cd596f3f56f55`）；`image_sha256` 与源图一致（`567d13e6…`），尺寸 554×347；内容哈希前缀 `1a54af8baef2`。
- item_03：通过，返回 1 条 observation（`obs_62bc3c9fe8a0e089`）；`image_sha256` 与源图一致（`ad3e2fb6…`），尺寸 260×347；内容哈希前缀 `8a68f0e25c22`。

三项 `observation_to_fact({}, loaded, image_sha256=..., source_image=..., image_size=...)` 均只新增 `storage_observations` 轴、不覆盖其它 facts；`input_hash_stable_during_run=true`（调用后重读源文件 SHA 与调用前一致）。

## 6. 字段完整率（仅正式轮 3 条有效 observation）

使用 `storage_sidecar.sidecar_summary`（shadow 的 `field_completeness` 与聚合值一致）：

| 字段 | total | complete（true/false） | unknown | confirmed（true） | complete_rate |
|---|---:|---:|---:|---:|---:|
| `chemical_reagent_present` | 3 | 3 | 0 | 3 | 1.000 |
| `co_storage_observed` | 3 | 3 | 0 | 3 | 1.000 |
| `same_storage_zone` | 3 | 3 | 0 | 3 | 1.000 |
| `mixed_storage_observed` | 3 | 3 | 0 | 0 | 1.000 |
| `segregation_visible` | 3 | 3 | 0 | 0 | 1.000 |
| `disordered_accumulation_observed` | 3 | 3 | 0 | 0 | 1.000 |
| `bagged_containers_mixed` | 3 | 3 | 0 | 0 | 1.000 |
| `zone_visibility_sufficient` | 3 | 3 | 0 | 3 | 1.000 |
| **合计** | **24 格** | **24** | **0** | **12**（true 12，false 12） | **1.000（24/24）** |

口径与限制：

- 这是 **3 条 pilot observation 的字段完整率**，不是 189 或真实场景的性能/准确率，也不是规则验收；`complete` 仅表示值为 `true` 或 `false`（不是 `"unknown"`），**不代表值正确**。
- 模型 3/3 没有使用 `"unknown"`，且 `confidence=1.0`；`confidence_calibration="pending_dev_no_threshold_applied"`，shadow 不应用任何新阈值。是否过度自信/是否漏判需人审和后续 dev 校准，不能由本 pilot 下结论。
- `per_container_labels` 不计入上述三态完整率；它是独立标签轴，未用于 storage 触发。
- 189 份既有 dev 报告仍只有 0 条真实 observation，其字段完整率仍**不可评估**（不是 0%，也不是通过）；本次没有修改它们。

## 7. Shadow 检查结果（`RR-REAGENT-STORAGE-001`）

对每个已通过 `load_sidecar` 的 sidecar，runner 执行 `observation_to_fact` 后调用 `evaluate_storage_shadow(facts, image_sha256=..., source_image=..., image_size=...)`，结果分别存于 `shadow/item_*.json`，已独立重算确认与存储结果逐字节一致（dict 相等）：

| item | sidecar_valid | observations | candidates | shadow observation status | failed_conditions | unknown_fields |
|---|---|---:|---:|---|---|---|
| item_01 | true | 1 | 0 | `not_confirmed` | `["mixed_storage_observed", "accumulation_or_bagged"]` | `[]` |
| item_02 | true | 1 | 0 | `not_confirmed` | `["mixed_storage_observed", "accumulation_or_bagged"]` | `[]` |
| item_03 | true | 1 | 0 | `not_confirmed` | `["mixed_storage_observed", "accumulation_or_bagged"]` | `[]` |

逐条条件解释（3 条相同）：

- 已满足：`source == "storage_precheck"`、`check_type == "storage"`、`zone_visibility_sufficient is True`、`chemical_reagent_present is True`、`co_storage_observed is True`、`same_storage_zone is True`、`segregation_visible is False`；zone/ID/bbox 经 adapter 校验有效。
- 未满足：`mixed_storage_observed is True`（模型实际为 `false`）；`accumulation_or_bagged`（`disordered_accumulation_observed is True OR bagged_containers_mixed is True`，模型两字段均为 `false`）。
- 因此 `candidates=[]`、`shadow_confirmed_observations=0`、`not_confirmed_observation_count=3`；`field_completeness` 与 §6 一致。`mode="shadow_only"`、`sidecar_present=true`、`sidecar_valid=true`，`confidence_calibration="pending_dev_no_threshold_applied"`。

**结论**：本次 pilot 打通并验证了“真实图片 → 专用预检原始输出 → runner 确定性 ID/sidecar → 现有 adapter → shadow 规则”的完整链路，得到了 3 条真实 observation，但在该 3 张图上 **没有产生 shadow candidate**。零候选的原因是模型对混放/堆积关系的可见判断为 false，而不是解析、schema、adapter 或规则执行失败。不得把零候选解释为“该图没有 storage 风险”或阴性标签；是否模型对袋装/混放不敏感、prompt 表述、区域框选（item_01/item_03 的 bbox 偏向上半区）或阈值问题，需要人审和后续独立批次验证，本 pilot 未据此调参或改真值。

## 8. 与现有 shelf 的保留声明 / 不冒充 189 验收

1. **shelf 保留，继续 HOLD**：现有 shelf fast-path 与规则输出未被本次 pilot 触碰；不修改 `src/`、策略、规则、配置、主流程或任何 189 dev 报告。已有 `storage_additive_shadow.md` 的 `shelf 保留=True`（189/189 baseline 保留）状态不变；shelf 继续开启且不得退役。
2. **storage 仍为 candidate / shadow-only**：`RR-REAGENT-STORAGE-001` 仍只做 shadow 检查（即使有候选也仅 `shadow_only: true` 的 would-be finding）；没有接 pipeline，没有写入 `facts["storage_observations"]` 到主流程或任何报告，没有 release，没有 atomic cutover。
3. **不冒充 189 additive 验收**：189 份既有 dev 报告仍是 `no_real_storage_sidecar`、`storage_observations=0`；本次没有重跑 189 additive shadow，也没有把 3 份 pilot sidecar 回填/挂到 189 报告；`storage_additive_shadow.md` 的 `not_evaluated_no_real_sidecar` 状态不变。本 pilot 的 3 条真实 obs 只证明链路与样本级输出，不能声称 189 真实 obs 覆盖率、clean/normal/real 门槛、TP/FN 或 cutover 通过。
4. **不是 provenance_verified / release**：本次 manifest 是 `storage-pilot-run-manifest-v1`（**未签名** pilot 审计清单），不是 `storage-run-manifest-v1` 的签名 manifest；没有 Ed25519 签名、生产者密钥、release registry、dataset snapshot、人审记录或 release 选择。`provenance_status="unsigned_pilot_candidate_only__not_provenance_verified__not_released"`。`produced_by` 是 runner 实际写入的元数据，不能替代签名授权；sidecar 通过 `load_sidecar` 只等于 `schema_valid`，不是 `provenance_verified` 或 `released`。因此这 3 份 sidecar **不得**进入可信 confirmed 通道，只能作为 pilot 候选/审计产物。
5. **189 样本与 blind_v1 均未触碰**：3 张图不在 189 dev 报告与 `blind_v1` 中；未运行或调参 `blind_v1`；runner 以内容哈希拒绝 blind_v1。`trusted 189 storage_observations` 仍为 0。

## 9. 完整性自检与脱敏检查

### 9.1 产物完整性（正式轮）

- 独立复核 **44/44 项通过**：runner 源码 SHA 与 manifest 一致；adapter/规则源码 SHA 一致；output schema SHA、prompt template SHA、rendered prompt SHA 一致；3 项的 `image_sha256`/`raw_response_sha256`/`raw_content_sha256`/`structured_payload_sha256`/`sidecar_sha256`/`shadow_sha256` 与磁盘文件逐一一致；`input_hash_stable_during_run=true`；3 个 sidecar 重新 `load_sidecar` 均通过；3 个 shadow 由 `evaluate_storage_shadow` 重算结果与存储 JSON 完全相等；`observation_content_sha256` 按 canonical observation 重算一致；sidecar_id/schema_version 正确。
- 3 张源图 SHA 与 `data/real_ehs_curated/` 文件一致；`source_image_sha256` 与 `input_image_sha256` 相同（未做变换）。
- 运行结果目录：首轮 10 个文件、正式轮 22 个文件；首轮与正式轮所有文件扫描**真实 API Key 字符串、`Bearer `、`Authorization` 均为 0 命中**；manifest 不含 `api_key` 字段（只有 `has_api_key=true`）；stdout 只打印 host/model/has_key/图片元数据/结果计数，未打印 Key。
- 首轮与正式轮均无 `src/` 写入；git 状态仅出现本次允许的新增文件（`scripts/storage_precheck_pilot.py`、`reports/fusion/storage_pilot/`、本报告），HEAD 仍 `0a92a32`，分支 `1218noon`，**未提交 git**。仓库中其它既有未提交改动与本任务无关，未被本次操作修改。

### 9.2 已知限制（如实声明）

- **未签名 provenance**：manifest 只用于本 pilot 可审计复现；不是可信 release，也没有密钥验签/撤销机制。设计中的 `storage-run-manifest-v1` 签名需后续单独实现与评审。
- **模型别名可复现性有限**：provider 只返回 `glm-4v-flash` 别名，没有不可变 revision/system_fingerprint；同图重跑可能漂移（本次 `confidence_calibration` 仍 pending，未做重复性测试）。
- **未做人工复核**：3 条 observation 的语义正确性未由人审确认；`confidence=1.0` 与 `mixed=false` 等仅是模型原始输出，不是真值。
- **attempt 请求级遥测有限**：manifest 记录成功调用数、耗时与错误文本，但 `_post` 内部重试的逐 HTTP 请求数没有独立埋点；首轮失败 HTTP 数按代码路径推算，不是抓包计数。
- **未对 3 张图重试采样**：每图只成功调用 1 次；`same_storage_zone` 等字段的稳定性未评估。
- **不构成性能/安全结论**：仅 3 张 pilot 样本，零候选不等于无风险；不得用于准确率、误报率、召回率或“storage 已上线”的宣称。

## 10. 产物索引与复跑

正式 run 根目录：`reports/fusion/storage_pilot/runs/sp-20261218T182234Z-2d663adf/`

- `manifest.json`：`storage-pilot-run-manifest-v1`，含 run_id、时间、模型/参数、prompt/schema/adapter/runner 哈希、每项图片 SHA/尺寸/字节、raw/content/payload/sidecar/shadow/rejection 路径与 SHA、adapter 校验结果、shadow 摘要、汇总统计、scope guards。
- `summary.json`：正式轮汇总（manifest 摘要 + summary）；`output-schema.json`：专用 raw schema。
- `prompts/prompt_template.txt` 与 `prompts/item_*.txt`：静态模板与每图 rendered prompt（含宽高）。
- `raw/item_*.provider-response.json`、`raw/item_*.content.txt`；`payload/item_*.structured.json`。
- `sidecars/item_*/<sidecar_sha256>.json`、`shadow/item_*.json`。
- `reports/fusion/storage_pilot/runs/sp-20261218T182125Z-d8409488/`：首轮参数错误 run 的 manifest、rejections 与 prompts/schema（无 raw/sidecar）。

复跑（在项目根目录；默认 3 张图、会新建 `run_id` 而不覆盖旧产物；`--dry-run` 只做图片/配置检查、不发请求、不写文件）：

```powershell
.venv\Scripts\python.exe scripts\storage_precheck_pilot.py --dry-run
.venv\Scripts\python.exe scripts\storage_precheck_pilot.py --max-retries 2 --rate-limit-retries 2 --sleep-between 2.0
```

runner 强制最多 3 张图、按内容哈希与路径双重排除 `blind_v1`、拒绝重复图片字节、拒绝写入已存在的 run 目录；默认图固定为 §3 的 3 张真实 EHS 试剂柜照片；可用 `--image` 显式指定最多 3 张（仍会被 `blind_v1` 守卫拒绝）。

## 11. 后续可接活清单

1. **人审这 3 份 pilot 产物**：对照真实图片核对 3 个 observation 的 zone/bbox、`mixed_storage_observed=false`、`disordered/bagged=false` 与 `confidence=1.0` 是否合理；只记录评审意见/分歧，**不要就地修改带哈希的 sidecar**；如需 revise 另开新 run 或独立 human review 记录。
2. **另获批准的小批量独立验证（可选）**：在明确授权、新的 `run_id` 下测试更清晰的袋装混放/堆积样本或不同专用 prompt/模型，继续如实记录 attempts/拒收/候选；当前批次零候选说明需要检验模型对混放关系的敏感性与框选范围，但不能为过规则改字段或改真值，也不得触碰 `blind_v1` 或 189 验收口径。
3. **实现签名 `storage-run-manifest-v1` + release registry**：密钥角色分离、canonical manifest 签名/验签、release 选择/撤销、consumer 重算图片绑定；在完成前，pilot sidecar 只能 candidate/shadow，不得进入可信 confirmed 通道。
4. **189 additive 与 atomic-cutover 复评（仍 HOLD，需单独批准）**：先有真实 sidecar 的 provenance/授权与 189 覆盖，再重跑 189 additive diff 和 shelf 退役全门；当前 189 `storage_observations=0`、`no_real_storage_sidecar`、`not_evaluated_no_real_sidecar`，shelf 继续 HOLD。
5. **runner 观测性增强（可选）**：在 `_post` 外层或自有受控 HTTP 适配层记录每次请求的状态码/重试次数/耗时，使“真实 attempt 数”可直接由埋点计数而非代码路径推算；不得在日志中保存 Authorization/Key。

**最终状态**：pilot 链路可复跑、3 条真实 sidecar observation 已落盘并全部通过现有 adapter 与 shadow 复核；字段完整率 100%（24/24，3 条 obs，0 unknown）；shadow 候选 0（3 条均 not_confirmed，因 `mixed_storage_observed=false` 且两个 accumulation 字段均 false）；首轮 3 次图片尝试因 runner `max_tokens` 配置被 HTTP 400 拒收并已如实留证后修正；189 验收、provenance release、cutover 与 shelf 退役均未发生，shelf 仍 HOLD。
