# storage 结构化 sidecar / adapter 设计（task-12）

- 日期：2026-12-18
- 分支：`1218noon`；设计基线：`af36f39`（Kimi 子 Agent 429 后由 lead 接管完成）
- 状态：**仅设计，未实现、未采集真实 sidecar、未修改任何 `src/` 或数据集，未重跑/调参 `blind_v1`**
- 目的：给后续 `RR-REAGENT-STORAGE-001`（提案名）additive shadow / atomic-cutover 提供可审计、不可由自由文本伪造的结构化输入。
- 前置文档：`reports/fusion/ehs_023_storage_rule_proposal.md`、`reports/fusion/shelf_fastpath_retirement_review.md`。

## 1. 范围与不变量

- 每个 source image/frame 一份 JSON sidecar；只由**专用视觉 storage 预检**产出，不是人工臆造、不是模型自由文本总结、不是从 CSV 标签倒推。
- 关系观察与标签观察**分轴**：`label_status=present` 不能否决 storage；`missing-only`、`OCR 空`、`ghs_visible=false` 不能证明 storage。
- 三态严格：`true` / `false` / `"unknown"`。**缺字段或 `null` 一律等于 `"unknown"`，绝不当 `true`/`false` 使用**；规则要求 `is True` / `is False` 才命中。
- 禁止：按样本 ID/文件名/哈希特判；用自由文本关键词自动编造布尔；把示例 inventory 的化学名接到未核验实例；把“同柜/瓶子多/溢出风险”写成已确认泄漏或配伍禁忌。
- sidecar 仅提供事实；判定、置信度阈值、严重度由规则与后续 dev 校准决定（本设计不新增未经验证的数值阈值，也不从 blind_v1 调参）。

## 2. 文件与顶层 schema

命名建议：`data/storage_sidecars/<schema_version>/<image_sha256>.json`（以内容哈希命名，canonical JSON 排序键）。规范格式：

```json
{
  "schema_version": "storage-sidecar-v1",
  "sidecar_id": "ssc_<image_sha256[:16]>",
  "source_image": "frame_or_image.jpg",
  "image_sha256": "<64 hex>",
  "image_width": 1200,
  "image_height": 900,
  "produced_by": {"agent": "dedicated_storage_precheck", "model": "<model-id>", "run_id": "<id>", "created_at": "<iso>"},
  "observations": [
    {
      "observation_id": "obs_<16hex>",
      "source": "storage_precheck",
      "check_type": "storage",
      "source_image": "frame_or_image.jpg",
      "frame_id": null,
      "zone": {"location": "下层中部", "bbox_xyxy": [120, 300, 520, 610]},
      "subject_instance_ids": [],
      "chemical_reagent_present": true,
      "co_storage_observed": true,
      "same_storage_zone": true,
      "mixed_storage_observed": true,
      "segregation_visible": false,
      "disordered_accumulation_observed": true,
      "bagged_containers_mixed": true,
      "zone_visibility_sufficient": true,
      "per_container_labels": [{"label_status": "present", "confidence": 0.9}],
      "evidence": "透明袋内白色瓶与周围多个试剂瓶、塑料袋及其他容器混放在同一层；无可见隔板，袋装瓶堆积。",
      "uncertainty": "",
      "confidence": 0.86,
      "identity_verified": false,
      "hazard_class": null,
      "inventory_id": null
    }
  ]
}
```

**说明**：上面的 JSON 是字段格式示例（数值/区域为虚构示意，不是任何真实图片的出站标注，也不能作为 `ehs_023` 证据）。`ehs_023` 的目标证据链需由真实 storage 预检重新产出，不能把示例写到它头上。

### 2.1 顶层校验

| 字段 | 类型/要求 |
|---|---|
| `schema_version` | 固定白名单（当前仅 `storage-sidecar-v1`） |
| `sidecar_id` | 与 `image_sha256` 派生一致；同一哈希不得对应两份不同 sidecar |
| `source_image` / `image_sha256` | 与输入图一致；哈希必须 64 位 hex 且与真实像素字节一致 |
| `image_width` / `image_height` | 正整数，bbox 必须在此范围内 |
| `observations` | 数组，可空；每个 `observation_id` 在图像内唯一 |

### 2.2 Observation 字段契约

| 字段 | 类型 | 语义 / 证据要求 |
|---|---|---|
| `observation_id` | str，唯一 | 稳定且可复现的观察 ID（见 §3） |
| `source` | 枚举 | 仅 `"storage_precheck"` 可信；`vlm`/`structured_fact` 等只能 candidate/uncertain |
| `check_type` | str | 固定 `"storage"`，与 label 轴分开 |
| `source_image` / `frame_id` | str/null | 必须与实际图像帧绑定；frame_id 仅视频抽帧时填 |
| `zone.location` | str | 真实可见区域描述（如“下层中部”），confirmed 不允许为空/unknown |
| `zone.bbox_xyxy` | 4 正数数组 | x1< x2, y1< y2, 在图像内；缺失/越界则该 observation 无效，不得 confirmed |
| `subject_instance_ids` | str[] | 仅填实际存在的实例 id；若模型不能提供真实连接，保持 `[]` 并以 zone/组级 bbox 作为对象锚点（不得伪造 `inst_*`） |
| `chemical_reagent_present` | tri-bool | 该区域有明确化学试剂容器；普通杂物/食品/水杯/空玻璃器械=false/unknown |
| `co_storage_observed` | tri-bool | 直接可见两个及以上容器（或组）共同存放；不是根据“图里有几个瓶子”推断 |
| `same_storage_zone` | tri-bool | 同层/同托盘/明确同柜格；仅同一张图不算 |
| `mixed_storage_observed` | tri-bool | 直接可见试剂与其它容器/物品未按类分开放（专门关系判断） |
| `segregation_visible` | tri-bool | 是否有可见隔板/托盘/独立柜格隔离；`"unknown"` 不能当 false |
| `disordered_accumulation_observed` | tri-bool | 直接看见密集堆叠/挤压/堆积；只是数量多不算 |
| `bagged_containers_mixed` | tri-bool | 直接看见袋装试剂/容器与其它容器混放；只见塑料袋不算 |
| `zone_visibility_sufficient` | tri-bool | 支撑该区域的可见证据充分（不要求整柜全部面已检查） |
| `per_container_labels` | array | 仅记录独立标签事实：`label_status` 等，**不参与 storage 触发**、也不覆盖 |
| `evidence` | str | 视觉证据原文说明；只辅助解释，不能替代字段 |
| `uncertainty` | str | 必要字段 unknown 时说明缺什么 |
| `confidence` | number 0..1 | 用于审计；具体阈值后续 dev 校准，不在本设计硬编码 |
| `identity_verified` / `hazard_class` / `inventory_id` | optional | 仅未来配伍禁忌路径；未核验身份不得进入配伍/禁忌推断 |

## 3. observation_id 确定性生成与校验

```text
obs_id = "obs_" + sha256(canonical_json({
  schema: "storage-sidecar-v1",
  image_sha256: <image sha>,
  source: "storage_precheck",
  check_type: "storage",
  zone: {location, bbox_xyxy},
  subject_instance_ids: sorted list (可为 []),
}))[:16]
```

- 同一图、同一 bbox、同一 source 重跑得到相同 ID（幂等、可审计）；zoom/裁剪/改 bbox 生成新 observation，不覆盖旧事实。
- 生成后必须在 sidecar 内 `observation_id` 唯一；重复即 invalid sidecar，整个文件拒收并记录错误（不悄悄去重合并）。
- 禁止使用 `item_id="1"`、`inst_*` 或文件名作为 observation_id；这些是最终 reasoning instance，需由真实 bbox/instance 连接，而不是假定。
- sidecar 的 `image_sha256` 必须等于传给 reasoner 的 `facts.source_image` 对应图的哈希（adapter 校验）。

## 4. adapter 边界（后续实现建议：`src/storage_sidecar.py`，本轮不写）

纯函数、无模型调用、无网络：

| 函数（建议） | 输入 → 输出 | 约束 |
|---|---|---|
| `load_sidecar(path, expected_image_sha, image_size)` | → validated observations 或 raise SidecarError | 拒绝 schema 未知/哈希不符/bbox 越界/ID 重复/非数组 observations |
| `normalize_tri_state(value)` | → True/False/"unknown" | 只接受 JSON bool/`"unknown"`/缺省/None；不把 `"false"` 字符串或自由文本当 bool（可显式 raise） |
| `observation_to_fact(obs)` | → 与 pipeline facts 兼容的 dict | **只增** `facts["storage_observations"] = [...]`；不改 `reagent_checks`、不覆盖任何现有 key、不修改输入 facts |
| `sidecar_summary(observations)` | → 每个字段的 complete/unknown/confirmed 统计 | 给 additive shadow 输出字段完整率 |

接入点（提案，未来实现才做）：`evaluate_risk(facts)` 在 `_reagent_rule` 后调用新 `_reagent_storage_rule(facts)`，读 `facts.get("storage_observations")`；默认 `shadow/off`，未给 `storage_observations` 时零输出、旧结果逐字节不变。不要复用 `reagent_checks` 的 label check_type 字段承载 storage。

## 5. 规则触发：`RR-REAGENT-STORAGE-001`（提案名）

**全部 AND 才 confirmed**：

```text
source == "storage_precheck"
AND check_type == "storage"
AND zone_visibility_sufficient is True
AND chemical_reagent_present is True
AND co_storage_observed is True
AND same_storage_zone is True
AND mixed_storage_observed is True
AND segregation_visible is False
AND (disordered_accumulation_observed is True OR bagged_containers_mixed is True)
AND observation_id 有效、zone.bbox_xyxy 有效、source_image 与当前图一致、confidence 达到未来 dev 校准阈值
```

- 满足全部 → `risk_type=reagent_management, status=confirmed, rule_id=RR-REAGENT-STORAGE-001`；severity 暂定 medium（按未来的评审可改）；**只声称“可见未分类混放/存放不当”**，不声称已确认配伍禁忌或泄漏。
- 仅 `storage_issue=true` 的自由文本结论、仅 `evidence` 中有“混放”字样、仅 `chemical_reagent_present`、仅数量多 → 不得 confirmed（最多 uncertain/人审）。`must` 字段为 unknown → 不 confirmed。
- 标签证据与 storage 独立：`label_status=present` 不否决；`missing-only` 不证明 storage；两者都为真可各自保留 finding（评估按 risk_type 去重）。`per_container_labels` 不进入 storage 触发条件。

### 5.1 样本级聚合

- 同一图像多个 observation：任一有效 observation 命中 → 该样本有 confirmed `reagent_management` storage 结论；**不能用多数投票或要求全部容器一致**。
- 每条 confirmed finding 的 evidence/chain 引用对应 `observation_id`；同图多区域可合并为一个 risk_type 的合并 finding 时，证据链必须保留每个 observation ID 及各自 zone 与命中条件，不合并成一句无位置的结论。
- 若 scene 有需要人工复核的标签/存放冲突，按既有不确定规则处理，不自动覆盖人工标签。

## 6. 人工正负例（adapter/规则评审用）

注：均为合成示例，不含真实 sample id；`…` 表示按 §2 补全，不应写死 `ehs_023`。

| 编号 | 输入要点 | 预期 |
|---|---|---|
| P1 同区袋装混放 | chemical=true, co_storage=true, same_zone=true, mixed=true, segregation=false, bagged=true, visibility=true, 有效 bbox/ID/confidence | storage confirmed；chain 含 zone/obs_id/原始关系字段 |
| P2 密集混放堆积 | 同上但 bagged=false, disordered=true | storage confirmed（OR 条件命中） |
| P3 标签 present + P1 | `per_container_labels[].label_status="present"` | storage 仍 confirmed；pak标签规则按自身输出，互不否决 |
| P4 双正例 | 标签 missing 规则确认 + P1 storage 确认 | 两类 evidence 分别保留；样本评估按 risk_type 去重；additive 阶段允许两者并存 |
| N1 整齐同柜 | co_storage=true, same_zone=true, mixed=false/unknown, segregation=true 或无混放证据 | 不 confirmed storage（同柜≠混放） |
| N2 只标签缺失 | 只有 label_status=missing/detached 等 label 轴字段，无有效 storage observation | storage 0 输出；标签规则原样 |
| N3 遮挡未知 | mixed=unknown 或 segregation_visible unknown/缺失 | 不 confirmed storage（unknown 不是 false） |
| N4 非试剂区/普通杂物/空玻璃 | chemical_reagent_present=false/unknown，或只有纸盒、电子设备、水杯、塑料袋 | 不 confirmed storage |
| N5 只有塑料袋/数量多 | bagged=true 但 mixed/未同区无直接证据，或仅瓶多无堆积 | 不 confirmed storage |
| N6 孤立/无效记录 | 缺 observation_id、bbox 越界、source 非 storage_precheck、image_sha 不符 | observation 无效，不 confirmed；记录错误 |
| N7 示例 inventory 不连接 | 只有 inventory 示例化学名/同柜兼容提醒，没有真实可见实例连接 | 不 confirmed；不得把示例库存当图像证据 |
| N8 “溢出风险” | 自由文本提到“溢出风险”但无液体事实 | 不转 spill_or_obstruction、不 confirmed storage |

adapter 必须把缺失字段保留成 `"unknown"` 并在 summary 统计；不得自动补 true/false；不得有 `if sample_id == "ehs_023"` 之类特判或 SHA/路径白名单。

## 7. 验收与落地顺序（本轮不执行）

1. **schema/规则卡评审**：先评审本文 §2/§5/§6；确认字段、证据链、严重度；未批准不写规则。
2. **adapter/schema 单测**：只测纯函数（有效/无效 sidecar、tri-state、ID 确定性、ID 冲突、bbox 越界、image_sha 不符、unknown 不转 bool、不改原 facts）。
3. **additive shadow**：现有 shelf 与标签规则不变，只输出 storage would-be finding；统计字段完整率、observation 覆盖率、误报人工例。仅通过 additive 不等于迁移成功；允许 ehs_023 同时 label+storage confirmed。
4. **atomic-cutover shadow**：同一次内存比较 storage-on + shelf-off；冻结输入哈希/sidecar 版本/规则版本；按 `shelf_fastpath_retirement_review.md` 的 189 份门槛：
   - clean 140/140 confirmed 集合 changed=0（新增 FP=0）；normal 30/30 changed=0（新增 FP=0）；
   - real EHS 19/19 输出 `(risk_type,status)` changed=0、TP=19/FN=0、reagent TP=4/FN=0、real FP 不高于 7；
   - 仅允许 `ehs_023` 的机理 diff：confirmed 的支撑 rule 从 `RR-REAGENT-LABEL-001` 换成 `RR-REAGENT-STORAGE-001`，证据链从标签/孤立预检变为结构化 storage（zone/observation_id/关系字段/推导）；仅样本仍 TP 或 additive 双命中都不算通过。
5. **原子 cutover + 回滚**：全部门通过、冻结产物获批准后才做单一用途 cutover commit；失败按退役评审 §6 `git revert --no-commit <cutover-sha>` 恢复 shelf，storage 退回 shadow/off；禁止先删 shelf 后补 storage，禁止用 blind_v1 调参。
6. 当前只完成到“设计”；下一步“实现 storage schema/adapter 单测”需另行评审批准，不得把本设计文档表述成已通过 shadow。

## 8. 后续可接活清单（均未在本任务执行）

1. **sidecar schema/规则卡评审（只读）**：评审 §2/§6，补人工正负例；不改代码。
2. **实现 storage sidecar pure-function adapter + 单测**：依赖 §1；默认 shadow/off，不改旧输出。
3. **189 份 dev 的 additive shadow**：依赖 2；输出字段完整率、逐样本/逐 observation diff；不碰 blind_v1。
4. **atomic-cutover shadow 与退役复评**：依赖 additive 通过；再执行全部门槛。
5. **focused/CSV 分歧人审**：`ehs_003`、`ehs_036`、`ehs_035` 等不得由 probe 输出自动覆盖人工标签。

**当前结论：storage sidecar 仅设计完成，未实现、未验收；shelf 仍 HOLD / 不得退役。**
