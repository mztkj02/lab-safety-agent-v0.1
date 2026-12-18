# storage 真实 sidecar 生产与可信 provenance 设计（task-17）

- 日期：2026-12-18
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 分支 / HEAD：`1218noon` / `b3c9c2c`
- 状态：**仅设计**；未运行模型、未修改 `src/`、未运行或调参 `blind_v1`、未生成任何真实 sidecar。
- 输入：`storage_sidecar_design.md`、`storage_schema_review.md`、`storage_adapter_boundary_fix.md`，以及实际存在于 `reports/risk_parallel/focused_gate_probe/real_ehs_reagent_results.json` 的历史 focused 输出。任务中列出的 `reports/fusion/focused_gate_probe/real_ehs_reagent_results.json` 不存在。

## 0. 决策摘要

真实 storage sidecar 的唯一可信来源是：**受控 `storage_precheck` runner 将一张已固定字节与尺寸的真实图片交给专用视觉模型，要求模型当次直接输出符合专用 JSON Schema 的结构化结果，再由 runner 原样保存响应、做无语义补全的格式转换，并用签名 run manifest 绑定输入、原始响应、sidecar 和运行配置。**

可信链为：

```text
真实图片字节
  -> 同一字节的 SHA-256 / 解码尺寸 / 模型请求
  -> 当次专用模型的结构化原始响应
  -> 确定性的格式规范化 sidecar
  -> 生产者签名的 run manifest
  -> 经授权的 release 选择
  -> consumer 重算图片绑定并验签后，才允许进入 storage facts
```

以下各项**均不是可信来源证明**：`source="storage_precheck"`、`produced_by.agent`、模型自报的 `run_id/model`、确定性 `observation_id`、provider request ID、文件放在某个目录、CSV 标签、历史报告、`has_storage_issue/storage_issue` 布尔值或 `evidence` 自由文本。

因此：

1. `storage-sidecar-v1` 继续作为 observation/facts 的数据契约；新增独立的 `storage-precheck-output-v1`、`storage-run-manifest-v1` 和授权 release，不把认证字段塞进模型自由文本。
2. 没有可验证 manifest/签名时，结构再完整也只是 `candidate`，不得进入可信 confirmed 通道。
3. **不能根据现有 focused JSON 直接生成确认事实，也不能从 CSV 或自由文本倒推任何 storage 三态。**历史输出只能用于选择未来需要重新执行真实图片预检的候选样本。
4. 既有 189 份 dev 报告的 `storage_observations=0` 不得通过回填历史文本来“修复”；在真实预检、可信接入和授权 release 完成前仍应保持 0。
5. provenance 能证明“哪个受控运行对哪张图产生了哪份输出”，不能单独证明视觉判断正确；语义质量仍需人工评审、dev shadow 和规则验收。

## 1. 威胁模型与信任状态

### 1.1 要阻止的伪造与错绑

- 将 CSV 标签、旧报告的 `hit`、focused `storage_issue` 或一句“存在混放”包装成结构化 observation。
- 手工填写可信字面量、模型名、run_id、确定性 ID，冒充专用预检。
- 将 A 图的 sidecar 挂到 B 图，或图片重新编码/裁剪后仍沿用旧 bbox。
- 用另一模型、另一 prompt 或另一原始响应替换已批准 sidecar。
- 同图多版本发生冲突时按写入时间覆盖、任取一份或拼接布尔值。
- 人审时直接修改已签名 JSON，使审批意见变成不可区分的“模型事实”。

### 1.2 四个状态必须分开

| 状态 | 含义 | 能否进入可信 `storage_observations` |
|---|---|---|
| `raw_candidate` | 模型原始响应、历史 focused JSON、自由文本或人工收集的候选 | 否 |
| `schema_valid` | 通过现有 `load_sidecar` / 统一 adapter 的结构与图像上下文校验 | 仅证明结构合法，仍否 |
| `provenance_verified` | sidecar 摘要被有效签名 manifest 覆盖，原始响应和实际图片绑定一致 | 可供 shadow/授权判断，不自动等于 confirmed |
| `released` | 指定 dataset snapshot 中该 sidecar 已被授权 release 明确选中，且未被撤销 | 才可进入规则；仍需全部 AND 条件与 defense-in-depth |

签名防止“无授权伪造/替换”，不防止受控 runner 本身被攻破，也不把模型错误变成事实。生产者私钥、release 私钥必须分开保管，均不得进入仓库、模型上下文、日志或报告。

## 2. 受控生产链与产物

以下是**提案路径，本任务未创建**：

```text
data/storage_precheck/
  raw/<run_id>/<image_sha256>.provider-response.bin
  payload/<run_id>/<image_sha256>.structured.json
  sidecars/<run_id>/<image_sha256>/<sidecar_sha256>.json
  rejections/<run_id>/<image_sha256>.json
  manifests/<run_id>.json
  releases/<dataset_snapshot>/<release_id>.json
```

### 2.1 生产步骤

1. **固定图片**：runner 从受控数据集快照定位图片，一次读取真实字节；后续哈希、解码、请求均使用这同一份字节，避免路径竞态。
2. **计算图像上下文**：runner 自己计算 SHA-256、byte length、解码宽高和 media type；这些值绝不从模型输出、CSV 或 sidecar 自声明中读取。
3. **固定运行配置**：runner 生成唯一 `run_id`，固定模型请求名、provider 返回模型名/版本、prompt 版本与摘要、schema 版本与摘要、runner 版本、代码 commit、依赖锁摘要和请求参数。
4. **专用调用**：多模态请求只包含图片、尺寸等必要技术元数据、专用指令和输出 schema；不得传入 CSV 标签、预期风险、旧报告、focused 结论、sample 级正负例答案或历史自由文本。
5. **原样留证**：保存 provider 原始响应字节、协议中的结构化 payload 精确字节、provider request/response ID、停止原因和错误元数据；不得只保留整理后的摘要。
6. **直接结构化转换**：只从协议规定的 JSON output/tool arguments 字段读取 payload，按 §3 校验并按 §4 做机械转换。markdown 中夹带 JSON、额外解释文字或需要 NLP 抽取的响应一律拒收。
7. **签名清单**：manifest 记录图片、原始响应、payload、sidecar、observation 内容摘要和全部运行版本；生产者私钥对 canonical manifest 签名。
8. **独立接入**：consumer 从当前实际图片重新计算 SHA/尺寸，验证 release、manifest、sidecar 和 observation 摘要后才调用现有纯函数 adapter。`expected_image_sha` 不得由待验 sidecar 自己提供。

任一失败只产生签名 rejection/运行日志，不产生“空风险”或“无问题”sidecar，也不将失败解释为所有字段 `false`。

## 3. 专用 `storage_precheck` 原始输出 schema

模型只负责可见视觉候选；`source`、`check_type`、图片哈希、run/model/prompt 元数据、`observation_id` 均由 runner 附加，不能让模型自报替代。

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "storage-precheck-output-v1",
  "type": "object",
  "additionalProperties": false,
  "required": ["schema_version", "status", "observations", "uncertainty"],
  "properties": {
    "schema_version": {"const": "storage-precheck-output-v1"},
    "status": {"enum": ["completed", "insufficient_evidence", "refused"]},
    "observations": {
      "type": "array",
      "items": {"$ref": "#/$defs/observation"}
    },
    "uncertainty": {"type": "string"}
  },
  "allOf": [
    {
      "if": {
        "properties": {"status": {"enum": ["insufficient_evidence", "refused"]}}
      },
      "then": {
        "properties": {
          "observations": {"maxItems": 0},
          "uncertainty": {"minLength": 1}
        }
      }
    }
  ],
  "$defs": {
    "tri": {"enum": [true, false, "unknown"]},
    "bbox": {
      "type": "array",
      "minItems": 4,
      "maxItems": 4,
      "items": {"type": "integer"},
      "prefixItems": [
        {"type": "integer", "minimum": 0},
        {"type": "integer", "minimum": 0},
        {"type": "integer", "minimum": 1},
        {"type": "integer", "minimum": 1}
      ]
    },
    "unknownField": {
      "enum": [
        "chemical_reagent_present",
        "co_storage_observed",
        "same_storage_zone",
        "mixed_storage_observed",
        "segregation_visible",
        "disordered_accumulation_observed",
        "bagged_containers_mixed",
        "zone_visibility_sufficient",
        "identity_verified"
      ]
    },
    "unknownReason": {
      "enum": [
        "occluded",
        "out_of_frame",
        "blur",
        "too_small",
        "ambiguous_visual",
        "ambiguous_relation",
        "not_assessed",
        "refused",
        "other"
      ]
    },
    "label": {
      "type": "object",
      "additionalProperties": false,
      "required": ["label_status", "confidence"],
      "properties": {
        "label_status": {
          "enum": ["present", "missing", "detached", "illegible", "unknown"]
        },
        "confidence": {"type": "number", "minimum": 0, "maximum": 1}
      }
    },
    "observation": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "zone",
        "subject_instance_ids",
        "chemical_reagent_present",
        "co_storage_observed",
        "same_storage_zone",
        "mixed_storage_observed",
        "segregation_visible",
        "disordered_accumulation_observed",
        "bagged_containers_mixed",
        "zone_visibility_sufficient",
        "per_container_labels",
        "evidence",
        "uncertainty",
        "unknown_reasons",
        "confidence",
        "identity_verified",
        "hazard_class",
        "inventory_id"
      ],
      "properties": {
        "zone": {
          "type": "object",
          "additionalProperties": false,
          "required": ["location", "bbox_xyxy"],
          "properties": {
            "location": {"type": "string", "minLength": 1},
            "bbox_xyxy": {"$ref": "#/$defs/bbox"}
          }
        },
        "subject_instance_ids": {
          "type": "array",
          "uniqueItems": true,
          "items": {"type": "string", "minLength": 1, "pattern": "^\\S+$"}
        },
        "chemical_reagent_present": {"$ref": "#/$defs/tri"},
        "co_storage_observed": {"$ref": "#/$defs/tri"},
        "same_storage_zone": {"$ref": "#/$defs/tri"},
        "mixed_storage_observed": {"$ref": "#/$defs/tri"},
        "segregation_visible": {"$ref": "#/$defs/tri"},
        "disordered_accumulation_observed": {"$ref": "#/$defs/tri"},
        "bagged_containers_mixed": {"$ref": "#/$defs/tri"},
        "zone_visibility_sufficient": {"$ref": "#/$defs/tri"},
        "per_container_labels": {
          "type": "array",
          "items": {"$ref": "#/$defs/label"}
        },
        "evidence": {"type": "string"},
        "uncertainty": {"type": "string"},
        "unknown_reasons": {
          "type": "object",
          "propertyNames": {"$ref": "#/$defs/unknownField"},
          "additionalProperties": {"$ref": "#/$defs/unknownReason"}
        },
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "identity_verified": {"$ref": "#/$defs/tri"},
        "hazard_class": {"type": ["string", "null"]},
        "inventory_id": {"type": ["string", "null"]}
      }
    }
  }
}
```

schema 之外还需 runner 做交叉校验：

- `x1 < x2`、`y1 < y2`，bbox 全部在真实输入图宽高内；不可定位的 `location`（包括 `unknown/未知` 等）不得 confirmed。
- 每个值为 `"unknown"` 的决策字段必须在 `unknown_reasons` 有原因，且 `uncertainty` 非空；非 unknown 字段不得借 `unknown_reasons` 改写含义。
- `status != "completed"` 时 observations 必须为空；部分区域可见时可用 `completed`，但遮挡字段必须保留 unknown。
- `identity_verified is not True` 时，hazard/inventory 即使出现也不得建立物质身份或配伍关系；不得转成 incompatibility、leak、spill。
- 同一 payload 中任一 observation 结构非法、bbox 非法或 ID 冲突，整个图片产物拒收，禁止挑选部分“好用”的 observation。

## 4. 从真实模型输出到 sidecar：只允许机械转换

### 4.1 字段来源表

| sidecar 字段 | 唯一允许来源 | 禁止做法 |
|---|---|---|
| `schema_version` | runner 固定为 `storage-sidecar-v1` | 从自由文本猜测 |
| `sidecar_id` / `image_sha256` / 宽高 | runner 从实际图片字节计算/派生 | 相信模型或旧 JSON 自报 |
| `source_image` / `frame_id` | 受控输入上下文；仅作定位辅助 | 用文件名代替内容绑定 |
| `produced_by` | runner 实际配置和 provider 响应，并与 manifest 交叉一致 | 复制模型自报 run/model/agent |
| `source` / `check_type` | 仅在专用 prompt/schema/响应链验证后由 runner 固定写入 `storage_precheck/storage` | 因文本说“我是预检”而赋值 |
| `zone`、三态、label 数组、confidence | 当次结构化 payload 的同名字段 | 从 evidence、CSV、hit 或旧报告推导 |
| `observation_id` | runner 按 §6 从规范化结构字段计算 | 任意 `obs_arbitrary`、样本 ID 或自声明可信 ID |
| `evidence` / `uncertainty` | 原样复制为解释材料 | 再解析成布尔、化学身份或风险类型 |
| `identity_verified/hazard_class/inventory_id` | 当次结构化字段的受限透传 | 从可见化学名或库存示例补全 |

### 4.2 允许的转换操作

- 按固定 provider 协议定位结构化 payload，校验 JSON Schema 和交叉约束。
- 原样复制结构化视觉字段；固定常量；计算确定性 ID；按 RFC 8785 canonical JSON 序列化。
- 保存原始响应摘要和规范化 sidecar 摘要，使二者可审计连接。

### 4.3 明确禁止的转换操作

- 不运行关键词、正则、LLM 二次总结或人工规则，将 `evidence` 映射到任何三态。
- 不把 `has_storage_issue=true` 映射成 `mixed_storage_observed=true`，也不把容器级 `storage_issue=true` 映射成堆积、袋装、同区或无隔离。
- 不把 `is_chemical_reagent=true` 透传为当前 zone 的可信 `chemical_reagent_present=true`，即使字面意思相近；它不属于本次受控结构化响应。
- 不从 `label_status` 推断 storage，不用 `hit` 推断 confirmed，不从化学名推断 hazard/inventory。
- 不自动修 bbox、编造 zone、根据旧示例补 observation ID，或把缺失视觉判断填成 false。
- 模型只返回自由文本时不存在“转成可信 sidecar”的路径；必须重新以结构化输出模式执行真实预检。

专用 raw schema 要求决策字段显式出现，避免生产器静默补全。现有 pure adapter 对旧 sidecar 的缺省/`null` 可继续归一为 `"unknown"`，但这不等于允许真实预检原始响应缺字段；后者在 provenance 准入时应以 `raw_schema_violation` 拒收。

## 5. 真实图片、run/model/prompt 与 manifest 绑定

### 5.1 图片字节与坐标空间

- 现有 sidecar 的 `image_sha256` 定义为**实际送给 storage_precheck 且将由 reasoner 使用的同一份图片文件字节的 SHA-256**；宽高从同一字节解码得到。
- v1 默认禁止在哈希后 resize、重编码、裁剪或改变 EXIF 方向。若必须规范化，先产生固定派生图片，再以派生图片做预检和推理，并以派生图片字节/尺寸作为当前绑定。
- 若数据集原图与模型输入图不同，manifest 可同时记录 `source_image_sha256`（血缘）和 `input_image_sha256`（实际绑定）；二者不得混用。当前 `image_sha256` 必须等于 `input_image_sha256`。
- crop/zoom 是新的坐标空间。未经受控、可验证的坐标映射，不得把裁剪图 bbox 直接挂到原图；初版 confirmed 通道应拒绝这种错绑。
- 视频以实际抽出的 frame 字节哈希为主绑定，同时记录 source video SHA、frame_id/PTS 和抽帧配置；frame_id 本身不能替代帧哈希。
- consumer 必须从当前图片重新计算哈希和尺寸。`source_image` 字符串、sample_id 和路径只用于展示，不能证明内容一致。

### 5.2 run manifest 契约

示例仅表示字段结构，所有值均为占位符：

```json
{
  "manifest_schema_version": "storage-run-manifest-v1",
  "run_id": "<runner-generated-uuid>",
  "created_at": "<RFC3339-UTC>",
  "producer": {
    "agent": "dedicated_storage_precheck",
    "runner_version": "<immutable-version>",
    "code_commit": "<full-commit>",
    "dependency_lock_sha256": "<64-hex>"
  },
  "model": {
    "provider": "<provider>",
    "requested": "<exact-request-model>",
    "returned": "<provider-response-model>",
    "revision": "<provider-revision-or-null>",
    "system_fingerprint": "<provider-value-or-null>"
  },
  "prompt": {
    "version": "storage-precheck-v1",
    "template_sha256": "<64-hex>",
    "rendered_prompt_sha256": "<64-hex>"
  },
  "output_schema": {
    "version": "storage-precheck-output-v1",
    "schema_sha256": "<64-hex>"
  },
  "request_parameters": {
    "temperature": 0,
    "response_format": "storage-precheck-output-v1"
  },
  "items": [
    {
      "source_image_sha256": "<64-hex>",
      "input_image_sha256": "<64-hex>",
      "image_width": 1200,
      "image_height": 900,
      "image_byte_length": 123456,
      "media_type": "image/jpeg",
      "provider_request_id": "<id>",
      "provider_response_id": "<id>",
      "raw_response_sha256": "<64-hex>",
      "structured_payload_sha256": "<64-hex>",
      "sidecar_sha256": "<64-hex>",
      "sidecar_path": "sidecars/<run_id>/<image_sha256>/<sidecar_sha256>.json",
      "observation_content_sha256": {
        "obs_<16hex>": "<64-hex>"
      },
      "status": "completed"
    }
  ],
  "signature": {
    "algorithm": "Ed25519",
    "key_id": "<allowlisted-producer-key>",
    "signature": "<base64>"
  }
}
```

规则：

- `run_id` 由 runner 每次执行新生成，不参与 observation 身份计算；重跑不得复用 run_id 覆盖旧产物。
- 请求模型与返回模型必须一致；不一致拒收。若 provider 只给别名而没有不可变 revision，仍可签名证明当次运行，但必须标 `reproducibility_limited=true`，不得声称结果可精确复现。
- prompt/template、rendered prompt 和 schema 均以摘要固定。prompt 版本变化、模型变化、schema 变化都必须产生新 run，不得沿用旧 release。
- `sidecar_sha256 = SHA256(RFC8785(sidecar))`；`observation_content_sha256 = SHA256(RFC8785(observation))`，覆盖该 observation 全部字段。
- `manifest_sha256 = SHA256(RFC8785(manifest without signature))`；Ed25519 签名覆盖该摘要。consumer 固定受信公钥/key_id，并检查撤销状态。
- manifest 只记录 request ID 等审计信息，不把 provider ID 当授权；不记录 API key、Authorization、cookie 或其他凭据。
- 失败项以 `status=rejected/refused/insufficient_evidence` 和机器可读 reason 留在签名 manifest/rejection 中，不写 `sidecar_sha256`，不进入 facts。

## 6. 确定性 observation 身份与修订

为保持 `storage-sidecar-v1` 兼容，沿用已评审的确定性身份算法，并精确定义 canonicalization：

```text
observation_id = "obs_" + SHA256(RFC8785({
  schema: "storage-sidecar-v1",
  image_sha256: <actual input image sha>,
  source: "storage_precheck",
  check_type: "storage",
  zone: {location: <raw structured location>, bbox_xyxy: <four integers>},
  subject_instance_ids: <sorted unique list, possibly []>
}))[:16]
```

- ID 不含 run_id、时间、模型自报字段或 confidence；同一规范化视觉锚点重算得到同一 ID。
- ID 是确定性关联键，**不是认证码，也不证明观察为真**。公开算法不妨碍伪造者计算，因此必须由 manifest 摘要和签名提供准入信任。
- 同一 sidecar 内重复 ID 整文件拒收，不去重、不合并。跨 run 同 ID 但内容摘要不同表示同一逻辑锚点的新修订，必须显式比较。
- `observation_content_sha256` 是修订指纹；字段、evidence、confidence 或身份字段任一变化都会改变它。release 同时固定 observation ID 与内容摘要。
- bbox/zone 变化生成新 ID，不覆盖旧观察；文件内 16 hex 前缀发生碰撞时同样拒收，不用后写覆盖前写。
- `sidecar_id=ssc_<image_sha256[:16]>` 仍是图像的逻辑 sidecar 名，不是全局内容版本号；不可变产物实际由 `(run_id, image_sha256, sidecar_sha256)` 定位。

## 7. unknown、拒收与空结果语义

| 情形 | 规范结果 | confirmed 影响 |
|---|---|---|
| 字段为 `true` / `false` | 只表示该 zone 内这一具体可见判断；false 不能外推到整柜/整图 | 按原规则 AND |
| 字段为 `"unknown"` | 遮挡、模糊、过小、关系不明、未评估等；必须给机器可读原因 | unknown 不满足 `is True`，也不满足 `is False` |
| `zone_visibility_sufficient` 非 true | 可见性不足 | 不 confirmed；其他字段不得借文本补齐 |
| `segregation_visible=false` | 在可见性充分的前提下，该已检查 zone 未见隔离 | 遮挡导致“没看见隔板”只能是 unknown，不能是 false |
| `status=insufficient_evidence` | observations 为空，记录 uncertainty | 不生成事实，不等于没有风险 |
| 模型合作式 `status=refused` | observations 为空，保留原始响应和原因 | 不生成事实 |
| provider 拒绝、超时、无响应 | runner 写 rejection；不伪造一份模型 raw JSON | 不生成事实，不等于阴性 |
| JSON 无法解析、markdown/散文包裹、schema/交叉校验失败 | 整图拒收并记录 reason | 不生成事实，不从文本抢救字段 |
| 图片哈希/尺寸/模型/manifest/签名/release 不匹配 | 可信准入失败 | 不进入 `storage_observations` |
| `completed` 且 observations 为空 | 仅表示本次没有产生可用 zone observation | 不自动形成全图“无 storage 风险”结论 |

任一 observation 非法时整图产物拒收，避免在多次输出中挑选有利部分。拒收率、unknown 字段率、空 observation 和人工分歧必须进入后续 dev 审计，不能静默丢弃。

## 8. sidecar 冲突与 release 选择

### 8.1 不可变优先

所有原始响应、payload、sidecar 和 rejection 均按内容/run 不可变保存。禁止 last-write-wins、按文件名覆盖、跨 run 合并布尔、多数投票或把两个版本的 evidence 拼成一条事实。

| 冲突 | 处理 |
|---|---|
| 同 run、同图、同 sidecar 摘要重复写入 | 幂等成功，摘要保持一致 |
| 同 run manifest 对同图列出两个不同 sidecar 摘要 | manifest 无效，相关图整批隔离，不选择 |
| 同图不同 run 得到不同 sidecar | 全部保留；只有授权 release 选中的一个版本可消费 |
| 同 sidecar 内同 observation ID 不同内容 | 整 sidecar 拒收 |
| 跨 run 同 observation ID 不同内容摘要 | 标记 revision conflict，输出结构化 diff；不得静默替换已批准证据 |
| 同名图片但 SHA 不同 | 是不同输入，重新生成/选择 sidecar；不得沿用 |
| 两个有效 release 同时声明同一 dataset snapshot + 图像 | consumer fail closed，撤销/解决前不使用任一版本 |
| release 被撤销 | 停止新消费；旧报告保留原证据链并标撤销，必须重新评估，不能篡改历史 |

### 8.2 授权 release 至少绑定

```text
release_schema_version
release_id / dataset_snapshot_sha256
image_sha256 / image_width / image_height
run_id / manifest_sha256 / producer_key_id
sidecar_sha256
observation_id -> observation_content_sha256
prompt_version / prompt_sha256 / schema_version / schema_sha256
model requested+returned+revision
review_record_sha256（若策略要求人审）
approved_by / approved_at / revocation_status
release Ed25519 signature + allowlisted release key_id
```

release 是“选择哪个不可变版本”的授权，不是对 sidecar 内容的编辑。consumer 每次加载必须验证当前图片、release、manifest、sidecar、observation 四层摘要；仅路径位于 `data/storage_sidecars/` 不足以获得信任。

## 9. 人工复核与授权边界

| 角色 | 可以做 | 不可以做 |
|---|---|---|
| producer runner | 固定输入、调用专用模型、保存原始证据、机械规范化、签 run manifest | 自签 release 冒充独立批准；从 CSV/文本补字段 |
| reviewer | 对照真实图片、原始结构化响应和 sidecar diff，批准/拒绝/要求重跑；记录理由 | 就地修改已签名 sidecar；把人工判断伪装成 `storage_precheck` |
| release approver | 对固定 dataset snapshot 和精确摘要签名选择/撤销版本 | 使用“最新文件”或自声明 produced_by 代替摘要 |
| consumer/adapter | 重算图片上下文、验签、校验摘要与 schema，再交给规则 | 接受无 release 的 raw dict/candidate；覆盖已有 facts 轴 |

- 审批记录绑定 `image_sha256 + run_id + sidecar_sha256 + observation content digests`；内容任一变化，审批自动失效。
- 人审不同意模型字段时，只能选择拒绝、要求新真实预检，或建立明确标为 `human_storage_review` 的独立人工标注产物。后者不得改写 `source=storage_precheck`，也不得在未经单独规则/授权评审时进入当前 confirmed 通道。
- 人工复核可以证明“人看过并授权”，不能代替签名 provenance；签名可以证明“版本未换”，不能代替视觉语义人审。
- focused/CSV 与真实输出发生分歧时保留双方证据并进入人审队列，不自动覆盖人工标签，也不用人审标签反填模型字段。
- 初版真实运行只能进入 candidate/shadow；confirmed 需要 release 策略批准。模型上线、prompt 变更和冲突解决均需新的授权记录。

## 10. 对现有 focused JSON 的硬性限制

实际审阅的文件 `reports/risk_parallel/focused_gate_probe/real_ehs_reagent_results.json` 含 `sample_id`、`raw.has_label_issue`、`raw.has_storage_issue`、`containers[].storage_issue`、`label_status`、`evidence`、`hit/error`。例如它包含若干 `storage_issue=true` 和“混放/堆积”叙述；这些只说明历史候选输出长什么样。

它没有本设计要求的：实际图片 SHA/尺寸、当次 provider 原始响应、不可变 run_id、确切模型/prompt/schema 版本、zone/bbox、独立三态关系字段、确定性 observation ID、签名 manifest 或授权 release。故以下映射全部禁止：

```text
has_storage_issue       -X-> mixed_storage_observed / disordered / bagged / segregation
containers.storage_issue -X-> 任一 storage 三态或 zone
is_chemical_reagent     -X-> 可信 chemical_reagent_present
label_status            -X-> 可信 per_container_labels 或任何 storage 字段
evidence 自由文本        -X-> 布尔、身份、危险类别、泄漏、配伍禁忌
hit                     -X-> confirmed / released
sample_id / CSV 标签     -X-> 图片事实、observation_id 或来源证明
```

唯一允许用途是：把这些条目标记为“未来可重新执行真实图片 storage_precheck 的候选”，供抽样或人审排队。重新处理时必须从真实图片开始，不能把这些值喂给模型作为预期答案，也不能把新 sidecar 的字段说明成由历史 JSON 转换而来。

**本任务没有、也不得生成 `ehs_023` 或任何其他样本的确认 storage 事实。**

## 11. 后续实现的目标验收矩阵（本任务未执行）

| 编号 | 负例/边界 | 目标结果 |
|---|---|---|
| PV1 | 完整 sidecar 自声明 `produced_by`，无签名 manifest | 仅 schema_valid candidate，可信准入拒绝 |
| PV2 | manifest 签名有效，但当前图片 SHA/尺寸不同 | 拒绝；不得以 expected 参数来自 sidecar 而通过 |
| PV3 | sidecar 被改一个布尔/evidence，manifest 未变 | 摘要不符，拒绝；审批失效 |
| PV4 | raw response 与 payload/sidecar 摘要不匹配 | 拒绝，记录 broken response chain |
| PV5 | 请求模型与返回模型、prompt/schema 摘要不一致 | 拒绝或显式限制为不可复现 candidate；不得伪装批准配置 |
| PV6 | markdown/自由文本中嵌入看似合法 JSON | 不提取、不生成可信 sidecar |
| PV7 | focused/CSV/旧 hit 作为转换输入 | 转换器无此入口；不得产生 confirmed facts |
| PV8 | unknown 被当作 false，尤其 segregation | 不 confirmed；记录 unknown reason |
| PV9 | 同一 payload 一条有效、一条非法 observation | 整图拒收，无部分可信输出 |
| PV10 | 同图冲突 sidecar / 双 active release | 不覆盖、不合并；consumer fail closed |
| PV11 | 人审后手工改动 sidecar | 摘要与审批失效；需新产物和新授权 |
| PV12 | crop/resize/EXIF 改变后沿用旧 bbox | 坐标空间绑定失败，拒绝 |
| PV13 | 伪造 run_id/model/prompt/provider request ID | 无有效签名与摘要链即拒绝 |
| PV14 | 合法签名但语义错误 | provenance 可通过但人审/dev shadow 必须能否决；不得宣称密码学保证视觉正确 |

另需保留现有统一 adapter 的 raw-dict 负例、重复 ID、非法 zone、三态和 facts 不变测试；provenance 是外加信任门，不得重新开放旁路。

## 12. 落地顺序与后续可接活清单

1. **评审并冻结 provenance 契约（只读，下一步先做）**
   - 范围：本文 §3/§5-§9；确定 canonicalization、密钥角色、release 粒度和撤销策略。
   - 验收：安全/数据/规则负责人确认“无签名不 confirmed”、图片坐标空间和人工边界；不跑模型、不改 src。

2. **实现专用 runner 的离线协议骨架与 synthetic fixture 测试**
   - 依赖：1；使用 mock provider 响应，不调真实模型。
   - 范围：raw/payload 留证、严格 schema、机械转换、rejection、run manifest；禁止 CSV/focused 输入。
   - 验收：PV1、PV3-PV9、PV12-PV13；同 fixture 的 sidecar/ID/摘要确定，run_id 除外。

3. **实现签名 manifest、可信 release registry 与 consumer 准入**
   - 依赖：1，可与 2 分文件并行；不得改动既有 facts 轴。
   - 范围：密钥白名单、摘要验证、撤销、冲突 fail closed、当前图片重算上下文。
   - 验收：PV1-PV5、PV10-PV13；无 release/错 release/伪造 produced_by 均不能进入 facts。

4. **建设人审 conflict/diff 记录与授权流程**
   - 依赖：2、3 的 artifact 格式冻结。
   - 范围：真实图片 + raw payload + sidecar/observation revision diff；只批准/拒绝/重跑，不就地编辑。
   - 验收：PV10-PV11；focused/CSV 分歧保留原轴，绝不自动覆盖。

5. **经批准后的小规模真实 dev storage_precheck 试点**
   - 依赖：1-4 全通过，另有 lead 明确批准真实模型调用范围与预算。
   - 范围：仅选定 dev 图片；从真实图片新运行，不使用 blind_v1，不从 focused JSON 转事实。
   - 交付：真实覆盖率、拒收/unknown 原因、模型/prompt/run 清单、人审分歧；先 candidate/shadow，不直接 cutover。

6. **189 份 dev additive shadow 与完整 provenance 审计**
   - 依赖：2-5、storage rule shadow-only 实现及独立验收全部通过。
   - 验收：除规则 diff 外，报告真实图片绑定率、验签/release 覆盖率、observation 修订冲突、拒收原因和逐 observation 证据链；不运行/调参 blind_v1。

7. **atomic-cutover / shelf 退役复评**
   - 依赖：6 全门通过并获授权；沿用既有 189 份门槛和回滚方案。
   - 当前状态不变：**shelf 继续 HOLD，不得退役；本设计不代表已采集、已验证或已上线真实 sidecar。**
