# 用户可调风险口径 profile（r746）：config + loader/override/validation + tests

- 任务：task-97｜作者：`riskpolicy-r746`（CommandCode）｜日期：2026-12-19（Asia/Shanghai）
- **状态：用户确认口径的 config profile（策略输入）。当前未接入默认 pipeline，不是验收，不代表自动确认或任何安全指标结论。**
- 本轮仅新增 4 个文件；零 API、零 git commit/push；未改默认规则/blind/旧数据/CSV：

| 文件 | 作用 |
|---|---|
| `config/risk_policy_r746.json` | 7 类风险口径的用户可调 profile（元数据 + 规则 params + 来源 + R1 作废记录） |
| `src/risk_policy_profile.py` | 纯标准库 stdlib：load / validate / get_rule / update_rule / set_param / save_policy / effective hash / 可选 CLI |
| `tests/test_risk_policy_profile.py` | pytest：29 个测试函数、73 个参数化 case，全过 |
| `reports/fusion/risk_policy_profile_r746.md` | 本报告 |

权威输入：`reports/fusion/risk_definition_user_confirmed_r746.json` / `.md`（记录时间 2026-12-19 20:16 +08:00，`confirmed_by=user-wechat`，微信原文见 JSON `raw_message`）；背景提案 `reports/fusion/risk_definition_proposal_r744.md`。profile 原样保存了用户微信答复（`raw_answer` / `raw_answer_ref` 及各 rule 的 `user_reply`）。

**一句话**：7 条用户答复 → 7 条 `user_editable=true` 的 rule、41 个有来源标注（`user_confirmed_2026-12-19` vs `default_assumption`）的可调参数；`F_reagent_label_nonempty`（R1）只在 `deprecated_rules` 中记录为 `deprecated_contradicts_user_2A`；默认 `effective_policy_hash = b3a9d448a605129d2bce01e4d7e576893cb5f059e8c70a0daf3e22220009ea3e`；覆盖返回新对象、原对象不变、revision 递增、`user_modified=true`，有效口径变化则 hash 变化；pytest **73 passed**。

---

## 1. Config schema（`risk-policy-profile-v1`，version `r746`）

顶层字段（validator 要求恰好这些，缺字段/多字段/未知 risk_type 都报错）：

| 字段 | 默认值/约束 | 说明 |
|---|---|---|
| `schema` | `"risk-policy-profile-v1"` | 必须精确匹配 |
| `version` | `"r746"` | 必须精确匹配 |
| `status` | `"user_confirmed_policy_not_acceptance"` | 口径已由用户确认，但不是验收 |
| `created_at` / `updated_at` | ISO 时间串 | 仅审计；不进 effective hash |
| `updated_by` | 初始 `"riskpolicy-r746"`；覆盖默认写 `"user-wechat"` | 最近一次写入/覆盖者 |
| `confirmed_at` | `"2026-12-19 20:16 +08:00"` | 用户答复记录时间 |
| `confirmed_by` | `"user-wechat"` | 必须精确匹配 |
| `source_report` / `source_report_md` | 权威答复 JSON/MD 相对路径 | 溯源 |
| `raw_answer_ref` | `reports/fusion/risk_definition_user_confirmed_r746.json#raw_message` | 原始答复定位 |
| `raw_answer` | 用户微信原文 | `1.A，006正常…之后六条也是 / 2.A，算 / 3.B，时间限制15s / 4.B， management / 5.A / 6. A，归 container / 7.A` |
| `all_user_tunable` | 必须 `true` | 用户明确：1 的口径可自调，之后六条也是；所有规则/阈值/例外均可调 |
| `wired_into_default_pipeline` | 必须 `false` | 当前未接默认 pipeline（诚实边界，校验固定为 false） |
| `revision` | 初始 0；每次成功覆盖 +1 | **恒等于各 rule `revision` 之和** |
| `user_modified` | 初始 `false`；覆盖后 `true` | **恒等于“是否有任一 rule user_modified=true”** |
| `notes` | 6 条说明（非空字符串列表） | 边界、来源、revision、hash 覆盖范围、R1 说明 |
| `rules` | 恰好 7 个已知 risk_type | 顺序按用户 1..7；见 §2 |
| `deprecated_rules` | 恰好 `F_reagent_label_nonempty` | 见 §3 |

### 1.1 每条 rule 的结构

| 字段 | 值/约束 | 说明 |
|---|---|---|
| `risk_type` | 等于其 key | 7 类同 `src/risk_rules.py` 的 `RISK_TYPES` 集合（测试已比对） |
| `user_option` | ppe A / reagent A / heat B / food B / spill A / packaging A / bulging A | 用户答复的选项，校验固定 |
| `source` | `"user_confirmed_2026-12-19"` | rule 级来源：用户确认 |
| `user_editable` | **必须 `true`** | 7/7 条均可调 |
| `user_reply` | 用户原文对应行 | 溯源 |
| `summary` | 中文口径摘要 | 不含自动确认含义 |
| `params` | 见 §2；键集合严格校验 | 真正可调的参数 |
| `param_sources` | 与 `params` 同键；值 ∈ `user_confirmed_2026-12-19` / `default_assumption` | **逐参数来源**：用户确认 vs 保守默认假设 |
| `default_assumption_notes` | 键集合 == 来源为 `default_assumption` 的参数；值非空说明 | 记录哪些默认未获用户逐项拍板、为何保守、可覆盖 |
| `user_modified` | 初始 `false`；覆盖后 `true`；当且仅当 `revision>0` | 是否被用户显式覆盖过 |
| `revision` | 初始 0；该 rule 每次覆盖 +1 | 覆盖次数 |

> 来源语义：`param_sources` / `default_assumption_notes` 记录的是**初始 profile** 的来源；覆盖后用 `user_modified`、`revision`、`updated_by`、`updated_at` 标识“已被用户改过”，不重写来源标注。重复覆盖仍保持 `user_modified=true` 并继续累加 revision。

---

## 2. 用户口径 → 参数映射

符号：**U** = `user_confirmed_2026-12-19`（用户确认）；**D** = `default_assumption`（用户未逐项拍板、沿用 r744 提案的保守默认，可覆盖）。

### 2.1 `ppe_missing` — 1A + 006 正常 + 可调

| param | 默认值 | 来源 | 含义 |
|---|---|---|---|
| `required_ppe` | `["lab_coat","goggles","gloves"]` | U | 台前动手三件套；可改为 `["gloves"]` 等（允许词表 `lab_coat/goggles/gloves/face_shield/respirator`） |
| `applies` | `"hands_on_at_bench"` | U | 台前动手操作；可选 `chemical_or_hazardous_only` / `any_lab_activity` |
| `exemptions` | `["visitor","office","demo"]` | U | 参观/仅办公/教学示教豁免；可选 token `visitor/office/demo/short_visit/data_only`，可增删（空列表=不豁免） |
| `case_006` | `"normal"` | U | 006 式（白大褂+持试管、无护目镜/手套）=正常；可改 `risk` / `human_review` |
| `configurable` | `true` | U | 用户明确口径可自行调节，校验必须 true |

### 2.2 `reagent_management` — 2A + 柜内清晰可见无标签瓶也算

| param | 默认值 | 来源 | 含义 |
|---|---|---|---|
| `close_visible_label_defects` | `["missing","damaged","illegible"]` | U | 近看清晰可见的标签缺失/脱落破损/不可辨算风险（只需其一；词表可增删） |
| `distant_or_cabinet_unclear_label_policy` | `"human_review"` | U | 远距 / 柜内看不清标签 → 人审，不自动判风险；可改 `risk`/`normal` |
| `clearly_visible_unlabeled_bottle_in_cabinet` | `true` | U | 用户补充“柜内清晰可见的无标签瓶：算” |
| `require_nonordinary_or_non_teaching` | `true` | U | 仅限非普通玻璃器皿 / 非教学展示（2A 定义内条件） |

### 2.3 `flammable_near_heat` — 3B，余热 active 窗口 15s

| param | 默认值 | 来源 | 含义 |
|---|---|---|---|
| `active_option` | `"B"` | U | active 含刚熄仍烫（选项 B） |
| `residual_heat_active_window_s` | `15` | U | 熄灭/停止加热/最后可见发热指示后 ≤15s 仍按 active；**范围 0–300s（finite number；0=不启用余热窗口，可设 30 等）** |
| `require_active_heat_source` | `true` | D | 近热源仍需 active 热源（沿用原提案条件） |
| `require_distinct_identifiable_flammable` | `true` | D | 仍需独立且身份/危害类别可核实的易燃物 |
| `require_same_bench` | `true` | D | 需同台面 |
| `same_bench_max_distance_cm` | `50.0` | D | 50cm 接近阈值是 r744 默认值，用户未单独改；**范围 (0, 1000]cm**，可覆盖 |
| `require_no_barrier` | `true` | D | 需无有效防火隔挡 |
| `unknown_liquid_counts_as_flammable` | `false` | D | 未知液体不算可核实易燃物（原提案默认口径） |
| `heat_source_only_counts` | `false` | D | 只有热源/无独立易燃物不算本类（原提案默认口径） |

> 用户 3B 只改了 active 定义与 ≤15s 窗口；近热源条件与 50cm 按提案默认保留并明确标 D，均可被用户 override。超过 15s 不凭余热自动判 active（规则实现属于后续接入，不在本 profile 内）。

### 2.4 `food_or_drink` — 4B + 试剂柜归 reagent_management

| param | 默认值 | 来源 | 含义 |
|---|---|---|---|
| `qualifying_states` | `["opened","consumed","exposed"]` | U | 只算已开封/已食用/已暴露；词表 `opened/consumed/exposed/sealed_unopened/unopened`（默认不含密封未开封；用户要算可把 `sealed_unopened` 加入） |
| `food_in_reagent_cabinet_risk_type` | `"reagent_management"` | U | 食品在试剂柜→归 reagent_management（值必须是 7 类之一，其他值报错） |
| `empty_or_packaging_only_policy` | `"human_review"` | D | 空包装/仅食品包装未明确→默认人审、不自动判风险（用户未单独拍板；可改 `risk`/`normal`） |

### 2.5 `spill_or_obstruction` — 5A

| param | 默认值 | 来源 | 含义 |
|---|---|---|---|
| `visible_liquid_or_leak_counts` | `true` | U | 可见液体滩/正在泄漏/容器外新鲜残留算 |
| `blocks_aisle_or_exit_counts` | `true` | U | 明确阻挡通道/行走路径/出口算 |
| `old_stain_policy` | `"human_review"` | U | 陈旧干渍→只人审 |
| `bio_cabinet_brown_residue_policy` | `"human_review"` | U | 生物安全柜棕色残留→只人审 |
| `reflection_shadow_texture_counts` | `false` | U | 反光/阴影/纹理不算（5A 定义内） |
| `liquid_contained_in_tray_counts` | `false` | U | 接液盘/围堰内未泄漏不算（5A 定义内） |

### 2.6 `packaging_damage` — 6A + 胀袋归 container_bulging

| param | 默认值 | 来源 | 含义 |
|---|---|---|---|
| `rupture_required` | `true` | U | 必须包装破裂 |
| `barrier_breach_or_content_exposed_required` | `true` | U | 且无菌屏障破坏或内容物暴露（二者之一，两层同时成立才触发） |
| `crease_counts` | `false` | U | 压皱不算 |
| `stale_counts` | `false` | U | 陈旧不算 |
| `label_damage_only_counts` | `false` | U | 仅标签损坏不算（仅标签问题归 reagent_management） |
| `exterior_box_only_counts` | `false` | U | 仅外盒破而内包装完好不算 |
| `puffy_bag_risk_type` | `"container_bulging"` | U | 胀袋归 container_bulging（不是 packaging_damage；值必须是 7 类之一） |

### 2.7 `container_bulging` — 7A + commons_035 帧默认人审

| param | 默认值 | 来源 | 含义 |
|---|---|---|---|
| `applies_to` | `"any_container_or_sealed_package"` | U | 任何容器/密封包装；可选 `reagent_or_chemical_containers_only` / `sealed_packages_only` |
| `obvious_bulge_counts` | `true` | U | 明显鼓胀算 |
| `severe_deformation_counts` | `true` | U | 严重变形算 |
| `slight_dent_counts` | `false` | U | 轻微凹陷不算 |
| `natural_wrinkle_counts` | `false` | U | 软包装自然褶皱不算 |
| `commons035_frame_policy` | `"human_review"` | D | commons_035 式 auto 候选 + `container_bulging` abstention 并存是否整帧降人审未由用户明确→默认保守**整帧人审**，不自动确认（可调） |
| `unclear_or_occluded_policy` | `"human_review"` | D | 看不清/遮挡→默认人审（原提案灰区口径，用户未单独改；可调） |

**决策口径枚举**（用于 `*_policy` 参数等）：`risk` = 算风险（候选）、`normal` = 不算风险、`human_review` = 不自动判、转人审。用户答复中的“正常/人审/算”分别映射到 `normal`/`human_review`/`risk`（例：`case_006="normal"`、`commons035_frame_policy="human_review"`）。

---

## 3. R1 `F_reagent_label_nonempty`：作废记录，不执行

`config/risk_policy_r746.json → deprecated_rules`：

```json
"F_reagent_label_nonempty": {
  "status": "deprecated_contradicts_user_2A",
  "reason": "R1 要求绑定对象 label 非空（illegible/readable/absent）才保留 reagent_management，却把 absent/illegible 视为不可保留，与用户 2A（近看清晰可见的标签缺失/破损/不可辨应算风险；仅远距/柜内看不清→human_review）直接冲突。R1 作废，不得再执行或当默认硬门；如需 v2 须按 2A 重写并另行预注册验证。",
  "superseded_by": "rules.reagent_management.params (close_visible_label_defects + distant_or_cabinet_unclear_label_policy + clearly_visible_unlabeled_bottle_in_cabinet)",
  "source": "user_confirmed_2026-12-19"
}
```

- R1 **不在** `rules` 里；`get_rule/set_param/update_rule("F_reagent_label_nonempty")` 一律抛 `UnknownRiskTypeError`（它是已作废 gate，不是第 8 类风险）。
- 本模块不执行任何 gate；仅记录作废状态。`effective_policy_hash` 覆盖 R1 的 `status` 与 `superseded_by`，因此若有人把它改回 active，hash 会变且 `validate_policy` 直接报错。
- 下游（默认 rules / A4 gate）**尚未**接入或改写 R1；按 2A 重写 v2 reagent gate 是后续工作，且仍需独立验证/预注册。

---

## 4. 模块 API 与覆盖语义

模块：`src/risk_policy_profile.py`（stdlib only；可 `import risk_policy_profile`，需 `src` 在 `sys.path`；pytest 的 `tests/conftest.py` 已加）。CLI 使用 `python -m src.risk_policy_profile`（仓库根目录）。

| API | 行为 |
|---|---|
| `load_policy(path=None)` | 读默认 `config/risk_policy_r746.json`（或指定 path）；解析 JSON（拒绝 NaN/Infinity）并 `validate_policy`；返回普通 dict；非法 JSON/字段抛 `PolicyValidationError`；缺失文件抛 `FileNotFoundError` |
| `validate_policy(policy)` | 合法返回 `True`；非法抛 `PolicyValidationError`，消息带字段路径（如 `policy.rules.flammable_near_heat.params.residual_heat_active_window_s: must be <= 300, got 301`） |
| `get_rule(policy, risk_type)` | 先校验整份 policy，再返回该 rule 的**深拷贝**；未知 risk_type 抛 `UnknownRiskTypeError`（`PolicyValidationError`/`ValueError` 子类） |
| `update_rule(policy, risk_type, overrides=None, *, updated_by="user-wechat", now=None, **kwargs)` | 覆盖一个或多个 param；`overrides` 可为 dict 或关键字；返回**新的**已校验 policy；**原 policy 永不修改**；未知 param/非法值/空覆盖→`PolicyValidationError`，原对象不变 |
| `set_param(policy, risk_type, param, value, *, updated_by="user-wechat", now=None)` | 等价于单参数 `update_rule`；返回新 policy |
| `save_policy(policy, path)` | 先 `validate_policy`，再写 UTF-8 JSON（`ensure_ascii=False`、2 空格缩进、末尾换行、`allow_nan=False`）；返回 Path |
| `to_effective_rules(policy)` | `{risk_type: params 深拷贝}`，仅有效口径、无审计元数据 |
| `effective_policy(policy)` | 有效口径投影：`schema`、`version`、`all_user_tunable`、`rules`（仅 params）、`deprecated_rules`（仅 `status`/`superseded_by`） |
| `effective_policy_hash(policy)` | 对 `effective_policy` 的 canonical JSON 做 sha256：`sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False`，UTF-8 编码；返回 64 位小写 hex |

### 4.1 覆盖后的 audit 字段（成功时）

- 该 rule：`user_modified=true`、`revision += 1`
- 顶层：`user_modified=true`、`revision += 1`（保持 `revision == Σ rule.revision`）、`updated_by`（默认 `user-wechat`）、`updated_at`（实际 UTC 时间，或测试/调用方显式传 `now`）
- `created_at`、`confirmed_at`、`raw_answer*`、`source_report*`、`summary/user_reply/param_sources/default_assumption_notes` **不变**（来源是初始 policy 的溯源；改动由 revision/user_modified 标记）
- 重复覆盖同一参数：rule/top revision 继续 +1、`user_modified` 保持 true
- 覆盖为相同值：仍标记 `user_modified=true`、revision +1，但**有效口径未变 → hash 不变**（hash 是 effective，不是操作次数）
- 任一非法覆盖：抛异常，原 policy 逐字节等价不变（所有修改都发生在 deepcopy 上，新 policy 校验失败才丢弃）

### 4.2 校验范围/错误规则

- **未知 risk_type**：`rules` 中多出未知 key → `validate_policy` 报 `unknown risk type(s)`；`get_rule/set_param/update_rule` 传入未知类型 → `UnknownRiskTypeError`；映射参数 `food_in_reagent_cabinet_risk_type` / `puffy_bag_risk_type` 只接受 7 类之一，未知值报错。
- **未知/缺失参数**：`params` 键集合必须与 schema 完全一致（多/少/rule 内未知 → 报错）；额外顶层字段、缺失必需字段、额外 rule 字段也报错。
- **类型严格**：bool 不接受 int（`1`/`0`）；列表必须是 JSON list、元素须在允许 token 内且不重复；空列表允许（显式关闭该条件/豁免）；枚举不接受未知字符串。
- **数值范围**：`residual_heat_active_window_s` ∈ [0, 300] 的有限数（int/float 可，bool/NaN/Inf/字符串拒绝）；`same_bench_max_distance_cm` ∈ (0, 1000] 的有限数；`revision` 非负 int。
- **来源与 audit 一致**：`param_sources` 值只能是两个来源常量且键全覆盖；`default_assumption_notes` 键恰好等于 D 参数集合、值非空；`user_modified == (revision>0)`；顶层 `revision == Σ rule.revision`、`user_modified == any(rule.user_modified)`；固定 `all_user_tunable=true`、`configurable=true`（ppe）。
- **R1**：`deprecated_rules` 恰好含 R1；`status=="deprecated_contradicts_user_2A"`、`source=="user_confirmed_2026-12-19"`、`reason/superseded_by` 非空；额外的作废 gate 会被拒绝（本版只登记 R1）。
- `load_policy` 额外拒绝：非法 JSON、顶层非 object、NaN/Infinity（`parse_constant` 拦截）。

### 4.3 Hash 的确定性与覆盖范围

- 默认 profile hash：**`b3a9d448a605129d2bce01e4d7e576893cb5f059e8c70a0daf3e22220009ea3e`**（测试中作为 snapshot 断言）
- 覆盖范围：`schema`、`version`、`all_user_tunable`、7 类 `rules.*.params`（全部值）、`deprecated_rules.*.status`/`superseded_by`
- 不覆盖：时间戳、`updated_by`、`revision`、`user_modified`、`summary/user_reply`、notes、`param_sources` 等审计/说明元数据；因此相同有效规则 → 同 hash（JSON 对象键插入顺序无关，已测试），有效参数被覆盖 → hash 改变（已测试 5 个覆盖含 30s / 006→risk / PPE only gloves / commons035→risk / 旧渍→risk）

---

## 5. Override 示例（可直接运行）

默认路径下执行（PowerShell；`.\.venv\Scripts\python.exe` 为项目 venv）：

```powershell
Set-Location 'D:\XHHinfo\projects\lab-safety-agent-v0.1'
$env:PYTHONPATH = 'src'   # 或直接走 pytest / python -m src.risk_policy_profile
```

```python
import risk_policy_profile as rpp

policy = rpp.load_policy()          # 默认基线，不修改任何文件

# 示例 1：PPE 改为“只需手套”（三件套→[gloves]；豁免与 006 口径保持不变）
p1 = rpp.set_param(policy, "ppe_missing", "required_ppe", ["gloves"],
                   now="2026-12-19T20:30:00Z")
assert p1["rules"]["ppe_missing"]["params"]["required_ppe"] == ["gloves"]
assert p1["rules"]["ppe_missing"]["params"]["case_006"] == "normal"
assert p1["rules"]["ppe_missing"]["user_modified"] is True and p1["revision"] == 1
assert rpp.effective_policy_hash(p1) == "b5c94d59489a0a57c87d7bb615c9c99742a9591ecaf35ee249ffbec9b1620c3f"

# 示例 2：余热 active 窗口 15s → 30s（原 policy 仍为 15s / revision 0）
p2 = rpp.set_param(policy, "flammable_near_heat", "residual_heat_active_window_s", 30,
                   now="2026-12-19T20:30:00Z")
assert p2["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 30
assert policy["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 15
assert rpp.effective_policy_hash(p2) == "e674ffa7dca25999ee3e7713c4c3fdb136f5d0640637692719b8cafc18dd0831"

# 示例 3：006 式从 normal 改为 risk（另可改 "human_review"）
p3 = rpp.set_param(policy, "ppe_missing", "case_006", "risk",
                   now="2026-12-19T20:30:00Z")
assert p3["rules"]["ppe_missing"]["params"]["case_006"] == "risk"
assert rpp.effective_policy_hash(p3) == "340dc3f7e90e60862404dd9ffc27c32b444cc5aa6d373bed49860e06ade7f5bc"

# 示例 4：一次覆盖多个参数（窗口 30s + 同台面距离默认 50→100cm），并保存为新 profile
p4 = rpp.update_rule(policy, "flammable_near_heat",
                     residual_heat_active_window_s=30,
                     same_bench_max_distance_cm=100.0,
                     now="2026-12-19T20:30:00Z")
assert rpp.validate_policy(p4) is True
assert rpp.effective_policy_hash(p4) == "0426d00563dd61b301e5d3ea3e8e84dabed45d0bf5e2463b0622a1750f5254f2"
rpp.save_policy(p4, "tmp/risk_profile_r746_window30_100cm.json")
reloaded = rpp.load_policy("tmp/risk_profile_r746_window30_100cm.json")   # 持久化后仍可加载+校验
```

- 所有示例的 hash 值不含时间戳，故与 `now` 无关、可复现；`save_policy`/`load_policy` 往返相等（测试 `test_override_window_to_30_persists_validates_and_increments_revision` 已断言）。
- 其他可调示例：`set_param(policy, "container_bulging", "commons035_frame_policy", "risk")`、`set_param(policy, "food_or_drink", "empty_or_packaging_only_policy", "risk")`、`set_param(policy, "spill_or_obstruction", "old_stain_policy", "risk")`、把 `sealed_unopened` 加入 `qualifying_states`、把 `puffy_bag_risk_type` 改成其他 7 类之一等。

### 5.1 可选 CLI

```powershell
# 查看默认 policy（不写文件）
.\.venv\Scripts\python.exe -m src.risk_policy_profile --show
# 默认有效口径 hash
.\.venv\Scripts\python.exe -m src.risk_policy_profile --hash
# 组合覆盖并另存为新 profile（不 --out 就只打印到 stdout，默认 config 不动）
.\.venv\Scripts\python.exe -m src.risk_policy_profile `
  --set 'flammable_near_heat.residual_heat_active_window_s=30' `
  --set 'ppe_missing.required_ppe=["gloves"]' `
  --set 'ppe_missing.case_006=risk' `
  --out tmp/risk_profile_r746_my.json
# 对另存的 profile 再 --show/--hash/继续 --set
.\.venv\Scripts\python.exe -m src.risk_policy_profile --policy tmp/risk_profile_r746_my.json --hash
```

- `--set RISK_TYPE.PARAM=VALUE` 可重复；VALUE 先按 JSON 解析（`30`→int、`true`→bool、`["gloves"]`→list、`"risk"`→str），解析失败按裸字符串（`risk`、`human_review`）；`--out` 先校验后另存；非法值退出码 2、stderr 报错、不写文件。
- CLI **不会**原地写回 `config/risk_policy_r746.json`；只有显式 `--out` 才落盘，默认基线保持用户确认原值。`--updated-by` 可改覆盖者（默认 `user-wechat`）。
- `python -m src.risk_policy_profile --hash` 与 `effective_policy_hash(load_policy())` 一致（测试用子进程验证）。

---

## 6. 测试与结果

运行（仓库根目录）：

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_risk_policy_profile.py -q
```

**结果：`73 passed in 0.41s`（29 个测试函数；参数化后 73 个 case；零 API/零网络；使用项目 venv Python 3.12.14 + pytest 9.2.0）。**

覆盖清单（task-97 要求的 ≥12 条全部满足，且更多）：

| 要求 | 对应测试（节选） |
|---|---|
| load 默认值符合用户答复 | `test_load_defaults_metadata`、`test_ppe_defaults_and_006_is_normal`、`test_reagent_defaults...`、`test_flammable_defaults...`、`test_food_defaults...`、`test_packaging_defaults...`、`test_spill_defaults...`、`test_bulging_defaults...` |
| 006 正常 | `test_ppe_defaults_and_006_is_normal` |
| 试剂近看缺失/破损/不可辨算 + 远距/柜内看不清→human_review | `test_reagent_defaults_close_visible_counts_and_unclear_goes_human_review` |
| 柜内清晰可见无标签瓶 = 算 | 同上（`clearly_visible_unlabeled_bottle_in_cabinet is True`） |
| active 窗口默认 15s | `test_flammable_defaults_active_b_window_15s_and_default_assumptions` |
| 覆盖 window→30 持久化/校验 | `test_override_window_to_30_persists_validates_and_increments_revision` |
| 合法范围 (0/0.5/15/30/300) 与非法值（-1/301/NaN/Inf/str/bool/None）拒绝且原对象不变 | `test_residual_heat_active_window_valid_bounds`（7 个参数化）、`test_residual_heat_active_window_invalid_rejected_without_mutation`（12 个参数化） |
| 其他非法参数（枚举/类型/重复 token/未知映射风险类型/范围） | `test_invalid_param_values_rejected_without_mutation`（28 个参数化）、`test_unknown_param_unknown_risk_type_and_empty_override_rejected` |
| deepcopy / 不修改原对象 | `test_get_rule_returns_deep_copy`、`test_update_copies_inputs_and_returned_policy_and_never_mutates_original`、`test_effective_rules_are_deep_copy...` |
| 7 条 rule 都 `user_editable=true` | `test_all_seven_rules_user_editable_and_match_core_risk_types` |
| R1 deprecated `deprecated_contradicts_user_2A` 且不可执行 | `test_r1_is_deprecated_contradicts_user_2a_and_not_executable`、`test_unknown_param...`（F_reagent_label_nonempty 作 risk_type 报错）、validator 破坏用例 |
| 食品/胀袋归属映射 | `test_food_defaults_only_opened_consumed_exposed_and_cabinet_routes_to_reagent`、`test_packaging_defaults_and_puffy_bag_routes_to_container_bulging` |
| 空包装 / commons035 默认 human_review | 上述 food / bulging 测试；`test_unresolved_gray_defaults_are_tunable`（可覆盖为 risk） |
| hash 确定性 + 覆盖后变化 | `test_effective_policy_hash_is_deterministic_snapshot_and_changes_on_override`（snapshot、两次 load、JSON 往返、键序无关、5 个覆盖变化、同值覆盖不变） |
| JSON 可序列化 | `test_effective_rules_are_deep_copy_and_policy_is_json_serializable`、`test_load_policy_rejects_malformed_nonfinite_unknown_and_non_object` |
| revision 递增 / user_modified / updated_by / updated_at | `test_override_window_to_30...`、`test_update_rule_accepts_mapping_and_kwargs_and_revisions_are_consistent`、`test_override_same_value...` |
| 用户示例 override（PPE only gloves / 006→risk） | `test_override_ppe_to_gloves_only_and_tune_exemptions`、`test_override_006_normal_to_risk` |
| validator 拒绝损坏 profile（含未知 risk_type、非法 range、R1 状态等 30 例） | `test_validate_policy_rejects_corrupted_profiles_with_field_path` |
| CLI（--show/--hash/--set/--out/错误退出码/子进程入口） | `test_cli_show_hash_set_out`、`test_cli_invalid_override_reports_error_and_writes_nothing`、`test_module_cli_invocation_returns_hash` |

> 首次运行有 1 个测试用例自身错误（把“覆盖为相同值”误列入“hash 必变”）；已改为真正改变有效值的覆盖（旧渍→risk），重跑 **73 passed**。模块/配置未因该测试修改。

---

## 7. 边界（必须连带阅读）

1. **未接默认 pipeline**：本 profile 是配置/策略输入；`wired_into_default_pipeline=false`。没有改 `src/risk_rules.py`、`src/pipeline.py`、`src/evidence_rules.py`、默认 configs、blind 数据、旧标签或 CSV；规则引擎/门控/A4 评审尚未读取本 profile。不能让“profile 里写了 15s / human_review”被误读为线上已生效。
2. **不是验收，不是自动确认**：没有运行任何模型/API，没有新的正例/负例标注，没有独立测试集指标；不能据此宣称准确率/召回/FPR 改善或自动确认；`confirmed_findings=0` 等设计不变式未变。policy 参数的“risk/normal/human_review”是用户口径**配置**，不是对某张图的判定结果。
3. **R1 作废仅登记，不等于下游已改**：`F_reagent_label_nonempty` 只在 `deprecated_rules` 记作 `deprecated_contradicts_user_2A`；本模块不执行它，但默认 A4 gate / 预注册脚本中的 R1 代码不在此轮修改范围；需要下游按 2A 重写 v2（近看 label 缺失/破损/不可辨保留候选；柜内清晰无标签瓶也算；远距/柜内模糊→human_review）并重新预注册验证，不能把本 profile 当作 v2 已验证。
4. **15s 余热 active 仍需规则/状态机实现**：本 profile 只存 `residual_heat_active_window_s=15`（可调）；“熄灭/停止加热/最后可见发热指示后 ≤15s 仍 active、超过仅凭余热不自动判”的时间状态机/事件衰减尚无接入代码。近热源条件、50cm、无隔挡、未知液体/仅热源不算等按 r744 默认保留并标 `default_assumption`，不是用户逐项新确认。
5. **其他未定灰区**：空包装/仅食品包装 `empty_or_packaging_only_policy=human_review`、commons_035 式整帧 `commons035_frame_policy=human_review`、看不清/遮挡 `human_review` 均为保守默认并标注 D；用户可 override 为 `risk`/`normal`。它们不是自动风险结论。
6. **无 git commit/push**；本任务只写上述 4 个文件（对这 4 个目标路径执行 `git status --short` 仅显示 4 个 `??` 新文件）。工作区中其他已跟踪/未跟踪的改动来自并行任务或既有状态，不属于本任务写入范围。

### 下一步（不属本轮已完成项）

1. 将 `load_policy()/get_rule()/to_effective_rules()` 接入 rules / A4 gate 的配置入口（保留旧默认回退路径；先 dry-run/shadow，先在报告声明，不自动确认）。
2. 按用户 2A 把 R1 替换为 v2 reagent gate（近看 label 缺失/破损/不可辨可算；远距/柜内看不清→human_review；柜内清晰无标签瓶算），补独立预注册测试；不要恢复 `F_reagent_label_nonempty`。
3. 为 `flammable_near_heat` 实现 active 余热 ≤ 可调窗口的状态/事件衰减；参数从 profile 读取；50cm/无隔挡等默认假设待用户确认或 override。
4. 如要让 profile 从“用户确认口径”升级为“可验收行为”：仍需按 r744 §4 补齐 per-risk 人工正例/难负例、独立 holdout、预注册与指标门槛；在此之前任何输出只能称候选/人审分诊，不能称验收。
5. 若要扩展可调 token（如新 PPE 项/新豁免/新食品状态），需同步 `PARAM_VALIDATORS` 允许词表、config 示例与测试；当前未知 token 会被 validator 拒绝（防拼写错误/静默失效）。

---

## 8. 复现/审阅入口

- 默认配置：`config/risk_policy_r746.json`（13,158 bytes；UTF-8 JSON）
- 模块：`src/risk_policy_profile.py`（29,119 bytes）
- 测试：`tests/test_risk_policy_profile.py`（36,106 bytes）
- 默认 `effective_policy_hash`：`b3a9d448a605129d2bce01e4d7e576893cb5f059e8c70a0daf3e22220009ea3e`
- 测试命令与结果：`.\.venv\Scripts\python.exe -m pytest tests/test_risk_policy_profile.py -q` → `73 passed in 0.41s`
