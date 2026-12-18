# storage schema / 规则卡 / 正负例独立边界评审（task-15）

- 日期：2026-12-18
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 分支 / HEAD：`1218noon` / `2d8b833`
- 评审范围：`storage_sidecar_design.md`、`src/storage_sidecar.py`、`tests/test_storage_sidecar.py`
- 执行边界：只读评审；未修改 `src/` 或 `tests/`，未运行 `blind_v1`，未调模型或网络。
- 交叉证据：`storage-negative-probe` 的实测报告 `reports/fusion/storage_negative_probe.md`。

## 1. 总结论

**拒绝把当前 `observation_to_fact` 作为可信 storage facts 的公开入口；这是 blocker。**

`load_sidecar` 对完整 sidecar 的来源、类型、图像哈希、尺寸、zone/bbox、确定性 ID 和重复 ID 有较完整校验；三态和标签/storage 分轴设计也正确。但 `observation_to_fact` 的单 observation 与列表两种形式都允许普通 `dict` 绕过上述校验，直接写入 `facts["storage_observations"]`。因此，**不是所有进入 `storage_observations` 的观察都经过 `load_sidecar` 或等价校验**。

规则卡的“全部 AND、unknown 不命中、标签不否决 storage、可见混放不等于配伍禁忌”语义可条件通过；但当前没有 storage rule 实现可验收，且可信生产链、实际图像绑定和未来 dev confidence 门槛尚未闭环。因此：

- 通过：继续修复 pure-function adapter、补 schema/规则负例、准备 shadow。
- 拒绝：当前版本进入 confirmed 推理、additive 验收通过、atomic cutover、shelf 退役。
- 禁止：用 `blind_v1` 修字段、调阈值或选择样例。

## 2. 通过 / 拒绝清单

| 编号 | 边界 | 结论 | 证据与限制 |
|---|---|---|---|
| P1 | `load_sidecar` 的 source/check_type | **通过** | `src/storage_sidecar.py:123-128` 强制 `storage_precheck/storage`；`tests/test_storage_sidecar.py:258-272` 有负例。仅适用于经此入口加载的记录。 |
| P2 | 图像哈希、sidecar ID、尺寸 | **通过（有调用前置条件）** | `src/storage_sidecar.py:174-187` 校验 expected SHA、派生 sidecar ID 和尺寸。函数不读取真实图片，调用者必须诚实提供当前图片的实际 SHA/尺寸。 |
| P3 | `load_sidecar` 的 zone/bbox | **通过，另有 location 缺口** | `:94-108` 要求非空 location、4 个有限数值、`0<=x1<x2<=width`、`0<=y1<y2<=height`；测试 `:107-120` 覆盖越界和倒置。见 R3。 |
| P4 | 确定性 observation ID / 文件内唯一 | **通过（仅 load 路径）** | `:135-137` 重算 ID，`:191-198` 对重复 ID 整文件拒收；测试 `:101-104`、`:159-167` 覆盖确定性和重复。 |
| P5 | tri-state | **通过** | `:29-35` 只保留 JSON bool，缺省/null/`"unknown"` 归 unknown，文本和数字不转 bool；`:138-139`、`:229-234` 均使用它；测试 `:133-156` 覆盖。三态正确不等于来源可信。 |
| P6 | 标签与 storage 分轴 | **条件通过** | 设计 `:12`、`:90`、`:146` 明确独立；adapter `:216-238` 只新增 `storage_observations`，保留 `reagent_checks`，已有 key 拒覆盖；测试 `:170-195`、`:298-302` 覆盖。`per_container_labels` 本身未做 label schema 校验，不能当成已验证标签事实。 |
| P7 | 混放与配伍禁忌分轴 | **规则语义通过，尚无实现验收** | 设计 `:94`、`:144-146` 只声称可见未分类混放/存放不当，未核验身份不得做禁忌推断。必须由未来规则测试证明不会输出泄漏、spill 或 incompatibility。 |
| P8 | additive 不修改输入 facts | **通过结构行为，不代表可信准入** | `:206-238` 深拷贝并只增一个 key；测试 `:170-195` 覆盖。但其输入可信性见 R1。 |
| R1 | 所有进入 `storage_observations` 的记录均经验证 | **拒绝 / BLOCKER** | `observation_to_fact` 在 `:202-238` 未调用 `_normalize_observation`，只校验三态和 subject IDs；单条、列表均旁路 source/check_type/source_image/zone/ID/confidence，列表也不查重复 ID。 |
| R2 | “专用预检产出”的可信生产链 | **拒绝直接视为已证明** | `source="storage_precheck"` 和确定性 ID 都是可自声明/可计算的数据；`load_sidecar` 完全不校验 `produced_by`。schema 能证明结构有效，不能证明真实视觉来源。见 §5。 |
| R3 | confirmed 的区域可定位性 | **拒绝当前完整覆盖** | 设计 `:79` 规定 confirmed 不允许 location 为 unknown，但 `_zone` 只拒绝空串，字符串 `"unknown"` 可接受并可参与确定性 ID。未来规则必须拒绝它 confirmed。 |
| R4 | subject / inventory / identity 连接 | **拒绝过度解释** | `_subject_ids` 只检查字符串数组；不去重、不拒绝空字符串，也不核对真实实例。`identity_verified=false/unknown` 可与非空 hazard_class/inventory_id 并存。不得据此做实例身份或配伍禁忌结论。 |
| R5 | 负例覆盖公开 adapter | **拒绝当前测试充分性** | `tests/test_storage_sidecar.py:258-272` 的孤儿/伪造来源负例只走 `load_sidecar`；`:170-195`、`:215-255` 的 adapter 测试全是接受/保留正例，没有验证不可信记录必须被拒绝。 |
| R6 | 可审计完整率 | **部分通过** | `sidecar_summary` 只统计三态字段，且也接受未验证 Mapping；不能据此证明 source/zone/ID/图像绑定覆盖率。 |

## 3. BLOCKER：`observation_to_fact` 两种形式均可旁路

### 3.1 已由交叉探针实跑确认

`storage-negative-probe` 对以下核心记录进行了直调：

```python
obs = {
    "source": "vlm",
    "observation_id": "obs_arbitrary",
    "check_type": "label",
    "source_image": "probe.jpg",
    "confidence": 0.99,
    "chemical_reagent_present": True,
    "evidence": "unverified probe observation",
}
```

实测结果：

- `observation_to_fact({}, obs)`：接受并写入 `storage_observations`；
- `observation_to_fact(facts, [obs])`：接受、保留原 facts，并写入同一记录；
- 同一 payload 经 `load_sidecar`：首先以 `observations[0]: source must be 'storage_precheck'` 拒绝；逐步修正后继续分别触发 check_type、zone、deterministic ID 拒绝，全部修正后才接受。

完整输入、输出与逐步对照见 `reports/fusion/storage_negative_probe.md:22-125`。本评审独立核对控制流，结论一致。

### 3.2 全规则布尔均为命中值时仍可绕过

以下输入用于说明“依赖下游 AND 条件”不能关闭准入漏洞。按 `src/storage_sidecar.py:211-238` 的控制流，两种调用都会返回；这里不要求也不主张当前已有 storage rule 实现：

```python
candidate = {
    # 自声明为可信来源；也可改成 vlm/label，adapter 同样接受。
    "source": "storage_precheck",
    "check_type": "storage",
    "observation_id": "obs_arbitrary",       # 非确定性 ID
    "source_image": "other.jpg",            # 与 facts 当前图不一致
    "zone": {"location": "unknown", "bbox_xyxy": [-1, 0, 0, 0]},
    "subject_instance_ids": [],
    "chemical_reagent_present": True,
    "co_storage_observed": True,
    "same_storage_zone": True,
    "mixed_storage_observed": True,
    "segregation_visible": False,
    "disordered_accumulation_observed": True,
    "bagged_containers_mixed": False,
    "zone_visibility_sufficient": True,
    "confidence": 0.99,
    "evidence": "候选模型自由文本，不是已验证 sidecar",
}
facts = {"source_image": "actual.jpg", "reagent_checks": []}

listed = observation_to_fact(facts, [candidate])
single = observation_to_fact(candidate)
stored = listed["storage_observations"][0]
assert stored["observation_id"] == "obs_arbitrary"
assert stored["zone"]["bbox_xyxy"] == [-1, 0, 0, 0]
assert stored["source_image"] == "other.jpg"
assert single["storage_observations"][0]["mixed_storage_observed"] is True
```

这条记录具备规则卡中全部布尔命中值和可信字段字面量，却有任意 ID、非法 bbox、错误源图。若下游只检查规则卡 §5 的字段而不重新做完整 adapter 校验，就会把候选观察升格成 confirmed。即使某个特定负例因其他字段为 unknown 而不 confirmed，也不能替代入口准入。

### 3.3 同一入口的其他边界缺口

1. **列表重复 ID**：`observation_to_fact` 没有 `seen_ids`，两个相同 observation 可进入 facts，绕过 `load_sidecar:191-198` 的整文件拒收。
2. **单条/双参数重载歧义**：`observations is None` 就把第一个参数从 facts 重解释为 observation，并把 facts 置空（`:211-214`）。`observation_to_fact(facts)` 或显式 `observation_to_fact(facts, None)` 会静默丢弃原 facts 轴，而不是保留 facts 或报缺参。
3. **无当前图绑定上下文**：函数没有 expected image SHA、source image 和 image size，自身无法验证 ID、bbox 或图像错挂。
4. **无原子列表准入**：虽然异常时不会返回部分结果，但当前没有对列表执行与完整 sidecar 同等的逐条及跨条校验。

### 3.4 修复验收线

最小必要方向是复用 `_normalize_observation`，并增加 `image_sha256 / source_image / image_size` 上下文，而不是零散补几个 `if`。完整关闭 blocker 还必须：

- 单条与列表走完全相同的逐条校验；列表额外做 observation ID 唯一性检查；任一失败整批拒绝。
- 明确绑定当前 `facts.source_image` 与当前图片实际 SHA/尺寸，不能只信任 observation 内的字符串。
- 消除 `None` 的单条重载歧义；缺少 observations 时显式报错或采用无歧义 API。
- 保留现有深拷贝、只增 storage 轴、不改 `reagent_checks`、不覆盖已有 `storage_observations` 的行为。
- 若短期不改签名，则公开 raw-dict 入口必须停用；只接受由受控加载器产生、不可由普通 dict 冒充的已验证对象。
- 下游规则仍做 defense-in-depth：来源、类型、当前图、确定性 ID、有效可定位 zone 和全部 AND 条件均在 confirmed 前复核。

## 4. 规则卡与字段边界评审

### 4.1 可批准的规则语义

- `source/check_type`、可见性、试剂存在、共同存放、同区、混放、无隔离、堆积或袋装混放的全部 AND 是必要的；任一 must 字段 unknown 不得 confirmed。
- `label_status=present` 不否决 storage；missing/detached/OCR 空不证明 storage。两个轴可以各自产生 evidence，不能相互补字段。
- `co_storage_observed` 或“同柜”本身不等于 `mixed_storage_observed`；瓶子数量多本身不等于 `disordered_accumulation_observed`。
- storage confirmed 只陈述可见混放/存放不当。**不声称物质已核验、不相容、发生反应、泄漏或 spill。**
- 多 observation 的证据链必须保留各自 observation ID、zone 和命中字段，不能聚合成无定位的一句话。

### 4.2 上线前仍需补齐

- 当前只有 adapter，没有 `_reagent_storage_rule` 可供本评审验证；不得把规则卡正例当成规则测试已通过。
- confidence 阈值仍未由 dev 校准，不能凭空设值，也不能用 blind 调参。
- `"unknown"` location 不得 confirmed；bbox 合法但 location 不可定位时最多 candidate/uncertain。
- `identity_verified is not True` 时，hazard_class/inventory_id 即使被填入也不得触发配伍禁忌；非空实例字符串不等于真实实例连接。
- `per_container_labels` 目前只保证是 list，元素、label_status、confidence 未验证；它只能留在 storage observation 的辅助轴，不得直接注入可信 `reagent_checks`。

## 5. schema 不能单独证明可信来源

设计第 1 节要求“不可由自由文本伪造”，但当前 JSON 校验只能证明记录符合结构，不能证明它确实来自专用视觉预检：

- `load_sidecar` 没有校验 `produced_by.agent/model/run_id/created_at`，错误 agent 或缺失 produced_by 也可通过。
- 任何人都能填写 `source="storage_precheck"`，也能按公开算法计算确定性 observation ID。
- `load_sidecar` 接收的是 expected SHA，而不是自行读取并哈希当前图片；实际像素/文件绑定属于调用者必须满足的外部前置条件。
- 同一 image SHA 对应不同 sidecar 内容时，单文件加载无法发现跨文件冲突；sidecar_id 也不是 sidecar 内容哈希。

因此，confirmed 的可信来源必须由受控生产/接入链保证：专用预检产出、运行清单与输入图 SHA 绑定、受控目录或等价认证机制、冲突版本隔离。是否采用签名由部署威胁模型决定，但不能把字段字面量当作认证。candidate VLM/自由文本可以保存在独立 candidate 区供人审，不能直接进入可信 storage 轴。

## 6. 补充人工正负例（目标验收，不代表当前已通过）

以下用例补充设计 §6；所有 confirmed 用例还必须有真实当前图 SHA/尺寸、匹配 source_image、合法且可定位 zone、确定性且唯一 ID，以及经 dev 批准的 confidence 门槛。

| 编号 | 输入要点 | 目标预期 |
|---|---|---|
| P5 双入口等价 | 同一完整有效 observation 分别走单条和列表，并显式提供图像上下文 | 两者规范化结果等价；原 facts 不变；只新增 storage 轴。 |
| P6 标签双轴 | storage 全部命中，同时 label=present；另一例 label=missing | storage 均按自身条件判断；标签证据独立保留，不互相覆盖或补字段。 |
| P7 混放但身份未知 | 可见混放全部命中，`identity_verified=unknown`，hazard_class/inventory_id 被填值 | 最多只确认可见 storage 管理问题；配伍禁忌/反应/泄漏输出为 0。 |
| P8 多区域证据链 | 两个有效区域，一个命中，一个因 unknown 不命中 | 仅命中区域 confirmed；chain 精确保留命中 ID/zone，不把另一区域票决成阳性或阴性。 |
| N9 单条 raw candidate | `source=vlm`、任意 ID、无 zone，直接调用单条 adapter | adapter 拒绝，不写入 `storage_observations`；当前实测为接受，属回归目标。 |
| N10 列表混入 candidate | 一条有效记录加一条 source/check_type/zone/ID 非法记录 | 整批拒绝，无部分可信输出，原 facts 不变。 |
| N11 自声明可信且全布尔命中 | 使用 §3.2 的任意 ID、非法 bbox、错误 source_image | adapter 拒绝；即使绕过 adapter，规则也不得 confirmed。 |
| N12 列表重复 ID | 两条完全相同的有效 observation 直接走列表 adapter | 整批拒绝，不去重、不双计证据。 |
| N13 显式 None | `observation_to_fact(facts, None)` | 明确报缺参或按书面契约处理；不得把 facts 当 observation、清空原轴。 |
| N14 不可定位区域 | location=`"unknown"`，bbox 数值合法，其余字段全命中 | 不 confirmed storage；不得因 bbox 合法而忽视区域语义缺失。 |
| N15 produced_by 不符 | produced_by 缺失或 agent 非专用预检，其他字段均合法 | 不进入可信 confirmed 通道；记录 provenance 错误。 |
| N16 图像外部错绑 | sidecar 自洽，但 expected SHA/尺寸或 facts 当前图不是实际输入图 | 受控接入层拒绝；不能仅凭 sidecar 内部一致接受。 |
| N17 伪实例连接 | subject_instance_ids 含空白、重复或不存在的 `inst_*` | 不建立实例/库存连接；需实例身份时拒绝或转人审。 |
| N18 配伍禁忌诱导文本 | evidence 写“酸碱禁忌/已经泄漏/溢出”，identity 未核验或无液体字段 | 文本不补布尔、不改 risk_type，不确认 incompatibility/spill/leak。 |
| N19 同柜但整齐隔离 | co_storage=true、same_zone=true、mixed=false/unknown 或 segregation=true/unknown | storage 不 confirmed；同柜不等于混放，unknown 不等于无隔离。 |
| N20 只有数量/袋装文本 | 瓶多或只见塑料袋，mixed/same_zone/disordered 缺直接证据 | storage 不 confirmed；自由文本不填关系字段。 |
| N21 标签伪结构 | per_container_labels 含非 object、非法 label_status/confidence | 不当作已验证标签事实；不注入 reagent_checks，不影响 storage 三态。 |
| N22 冲突 sidecar 版本 | 同一图片 SHA、同一 sidecar_id，两份内容不同 | 不静默任选或合并；按版本/运行清单隔离并人审。 |

## 7. 后续可接活清单

1. **统一 adapter 信任边界（BLOCKER，优先）**
   - 依赖：本评审。
   - 范围：`src/storage_sidecar.py` 与对应 pure-function tests；不改规则阈值、不跑 blind。
   - 验收：§3.4 全部满足；N9-N14 通过；单条/列表有效对照等价；原 facts 不变。

2. **可信 provenance 与真实图像绑定设计/实现**
   - 依赖：本评审；可与任务 1 协调拆分文件范围。
   - 验收：明确 produced_by/run manifest 契约、实际图片 SHA/尺寸计算责任、冲突 sidecar 处理；N15-N17、N22 通过。字段自声明不得被描述为认证。

3. **storage rule 的 shadow-only 实现**
   - 依赖：任务 1；confidence 未校准前只用明确的合成测试配置，不进入真实 confirmed。
   - 验收：完整 AND 和 defense-in-depth；P6-P8、N11、N18-N21；无标签覆盖、无配伍禁忌/spill 越界。

4. **schema/规则人工负例回归补齐**
   - 依赖：任务 1-3 对应接口冻结。
   - 验收：现有 `load_sidecar` 负例矩阵复制到所有公开 facts 入口；补 duplicate ID、None、location unknown、produced_by、身份/实例矛盾和证据文本诱导。

5. **dev additive shadow 与完整率审计**
   - 依赖：任务 1-4 全部通过并获 lead 批准。
   - 范围：仅 dev；不运行/调参 blind_v1。
   - 验收：除三态完整率外，报告可信来源、真实图像绑定、zone/ID 有效率、拒收原因和逐 observation diff；完成后才复评 cutover/shelf 退役。

**最终门禁：R1 未关闭前，不得宣称 storage sidecar 能防止候选观察或自由文本进入确定性 storage facts；shelf 继续 HOLD，不得退役。**
