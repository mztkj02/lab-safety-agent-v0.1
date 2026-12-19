# blind_v2 human43 × Kimi盲审 分歧仲裁表（r757）

- 生成时间：2026-12-20 02:07 +08:00（Asia/Shanghai）；任务：task-132；执行：adjudication-r757；零API调用、零网络请求。
- 性质：**只列证据的仲裁辅助表（evidence-only）**——不是新标注轮次、不是人工复审结论、不是验收、不是AI准确率结论、不是人工金标；**本报告没有修改任何标签**，只新增本 MD 与同名 CSV 两个文件。
- 范围：r5 快照中 43 条历史 user-wechat 人工标签 × Kimi K3.1 Pro 盲审（r756 partA/B：只看 ID+图像+用户 7 类口径，未看人工标签；盲性依赖 reviewer 自述声明，无法技术验证）。Kimi 是 AI，不是人工。

## 0. 输入、产出与读法

### 输入（只读）

| 文件 | 用途 |
|---|---|
| `reports/real_ehs_blind_v2_snapshots/v20261220_lf_canonical_r5/snapshot_labels.csv` | r5 快照；取 43 条人工行的 `human_visual_status` / `human_risk_type` / `human_evidence_visual` / `human_reviewer` / `human_reviewed_at` 及 `file_path`（作为 `image`） |
| `reports/fusion/kimi_blindv2_human43_review_r756_partA.json`（22条）与 `..._partB.json`（21条） | Kimi 盲审逐图原始结果：`ai_visual_status` / `ai_risk_types` / `confidence` / `evidence` / `notes` / `ai_active_heat` |
| `reports/fusion/kimi_blindv2_human43_blind_vs_human_r756.json`（及同名 `.md`） | r756 对照结论：状态一致 26/43、17 分歧、human yes 9 / Kimi yes 6、κ=0.208、human yes 含 5 个 other、Kimi 在 human no/partial 上多报 yes 3 条、7类内 human yes 4 中命中 2 漏 2 |
| `reports/fusion/risk_definition_user_confirmed_r746.md` | 用户确认的 7 类风险口径（2026-12-19 20:16 记录）；本表“是否 7 类内 / 是否 other”的参照 |

### 产出（仅新增以下两个文件）

- `reports/fusion/blind_v2_human43_adjudication_r757.csv`：**18 行 × 22 列** = 17 条状态分歧 + 1 条额外的 human-yes-other 类型重点行（bv2_0011，状态同为 yes、仅类型/口径分歧，`priority=FOCUS`，**不计入 17 条**）。
- `reports/fusion/blind_v2_human43_adjudication_r757.md`：本文件。
- 未改任何 snapshot / gold / human 标签 / default / 授权状态；未 git commit/push。

### CSV 读法

- 前 14 列为任务指定列（顺序一致）：`sample_id,image,human_status,human_risk_type,in7,human_evidence,human_reviewed_at,kimi_status,kimi_risk_types,kimi_evidence,kimi_confidence,disagreement_type,priority,suggested_question_for_human`。
- 后 8 列为辅助列：`sort_order,row_role,human_yes_other_focus,human_type_scope,human_reviewer,kimi_reviewer,kimi_active_heat,kimi_notes`。
- `row_role` 三种取值：`status_mismatch`（纯17条内分歧）；`status_mismatch+human_yes_other_focus`（17条内 + human yes 且 other 的4条：0012/0029/0030/0144）；`human_yes_other_focus_type_only`（0011，不计入17条，priority=FOCUS）。
- `in7`：仅当 `human_risk_type` 属 r746 七类时为 `true`，`other` 或空为 `false`。`human_type_scope` 取 `in7` / `other` / `empty`。`human_risk_type` 原样取自 r5（空即空、`other` 即 `other`，未改写）。
- `priority`：`P1` = human yes↔Kimi no（6条，最高）；`P2` = human no↔Kimi yes（2条）；`P3` = partial 相关（9条：human partial↔Kimi yes/no，及 human no↔Kimi partial）；`FOCUS` = 额外 human-other 类型重点行（1条，不计入17）。CSV 按 `sort_order` 1–18 排序：P1→P2→P3→FOCUS；P1 内先 7 类内（0107/0118）后 other（0012/0029/0030/0144）；P3 内先 human_partial→Kimi yes（0041）→ human_partial→Kimi no（0003/0019/0025/0032/0088）→ human_no→Kimi partial（0014/0114/0132）；同组按 sample_id；FOCUS 行 0011 排最后。
- `human_evidence`/`human_reviewed_at`/`human_reviewer` 取自 r5 对应 `human_*` 列；`kimi_*` 取自 r756 partA/B 对应字段（`kimi_risk_types` 多类型用 `;` 分隔，无类型为空；`kimi_reviewer=kimi-k3.1-pro`）。
- `disagreement_type`：17 条使用任务给定的六类枚举（`human_yes_kimi_partial` 为 0，未出现）；0011 使用 `human_yes_other_kimi_yes_type_only` 以明确区别于状态分歧。
- `image`：r5 `file_path` 原值（相对仓库根）；18 行对应的 18 张原图文件均存在，且与 Kimi review 的 `image` 逐条一致（已校验）。

## 1. 摘要统计（已用 r5 + partA/B 复算，与 r756 对照 JSON 一致）

### 1.1 总体

| 指标 | 值 |
|---|---:|
| 样本 | 43（r5 人工行 43 条，全部 `user-wechat`） |
| 状态一致（yes/partial/no 完全一致） | **26/43 = 60.5%** |
| 状态分歧 | **17** |
| human yes / Kimi yes | **9 / 6** |
| Cohen's κ（3类） | **0.208（弱；取自 r756）** |
| human 状态分布 | yes 9 / partial 8 / no 26 |
| Kimi 状态分布 | yes 6 / partial 5 / no 32 |
| human_reviewed_at 范围 | 2026-12-19 02:26 → 17:27 +08:00（43 条全部早于 r746 口径记录时间 2026-12-19 20:16） |

**混淆矩阵（行=human，列=Kimi blind；r5+partA/B 复算）**

| human \ Kimi | yes | partial | no | 行合计 |
|---|---:|---:|---:|---:|
| yes | 3 | 0 | 6 | 9 |
| partial | 1 | 2 | 5 | 8 |
| no | 2 | 3 | 21 | 26 |
| **列合计** | **6** | **5** | **32** | **43** |

- 一致 26 = yes/yes 3（0011、0126、0138）+ partial/partial 2（0033、0097）+ no/no 21。
- 分歧 17 = human yes→Kimi no 6 + human partial→Kimi no 5 + human partial→Kimi yes 1 + human no→Kimi yes 2 + human no→Kimi partial 3。
- 注意：这 43 条 human 标签是 2026-12-19 02:26–17:27 的历史 user-wechat 标注，**全部早于 r746（20:16）确认的 7 类口径**，不一定是按 r746 重标的；其中 human yes 含 5 条 `other`（7类外）。因此本对照只能作 AI 复核可靠性诊断，不能当作 Kimi 准确率或 human 正确率的定论。

### 1.2 17 条状态分歧分类计数

（CSV 中 `row_role` 以 `status_mismatch` 开头的 17 行；0011 的 FOCUS 行不计入。）

| disagreement_type | 数量 | priority | sample_id | 说明 |
|---|---:|---|---|---|
| `human_yes_kimi_no` | **6** | P1 | bv2_0107, bv2_0118, bv2_0012, bv2_0029, bv2_0030, bv2_0144 | 2 条 human 7类内 yes（heat/spill）+ 4 条 human yes(other) |
| `human_no_kimi_yes` | **2** | P2 | bv2_0027, bv2_0094 | Kimi 在 human no 上多报 yes（均 reagent_management） |
| `human_partial_kimi_yes` | **1** | P3 | bv2_0041 | Kimi 把 human partial(reagent) 升为 yes（reagent_management） |
| `human_partial_kimi_no` | **5** | P3 | bv2_0003, bv2_0019, bv2_0025, bv2_0032, bv2_0088 | 1 条 human 7类内 partial(spill) + 4 条 human partial(other) |
| `human_no_kimi_partial` | **3** | P3 | bv2_0014, bv2_0114, bv2_0132 | Kimi 给 human no 打 partial：spill×2（0014/0132）、reagent×1（0114） |
| `human_yes_kimi_partial` | **0** | — | — | 本样本未出现 |
| **合计** | **17** | | | 与混淆矩阵非对角线和一致 |

- 按 human 状态：human yes 6 条（全部 Kimi no）；human partial 6 条（Kimi no 5、Kimi yes 1）；human no 5 条（Kimi yes 2、Kimi partial 3）。
- 按 human 类型口径（补充视角，**8/17 直接涉及 human `other`**）：

| human_type_scope | 数量 | sample_id | 含义 |
|---|---:|---|---|
| `in7`（human 风险类型在 r746 7 类内） | **4** | bv2_0107, bv2_0118, bv2_0003, bv2_0041 | 7 类内的真实判断分歧（heat/spill/reagent） |
| `other`（human 标为 other，7 类外） | **8** | bv2_0012, bv2_0029, bv2_0030, bv2_0144, bv2_0019, bv2_0025, bv2_0032, bv2_0088 | 历史 other 与 Kimi 仅按 7 类判定的口径分歧 |
| `empty`（human no，无类型） | **5** | bv2_0027, bv2_0094, bv2_0014, bv2_0114, bv2_0132 | Kimi 在 human no 上新增 yes/partial 线索 |
| **合计** | **17** | | |

### 1.3 human yes 9 条：7类内 4 条（Kimi 命中 2、漏 2）与 other 5 条

| sample_id | human_risk_type | 是否7类内 | human_reviewed_at | Kimi状态 | Kimi类型 | 结果 |
|---|---|---|---|---|---|---|
| bv2_0107 | flammable_near_heat | 是 | 2026-12-19 02:34 +08:00 | no | — | **漏**（P1） |
| bv2_0118 | spill_or_obstruction | 是 | 2026-12-19 02:28 +08:00 | no | — | **漏**（P1） |
| bv2_0126 | reagent_management | 是 | 2026-12-19 02:30 +08:00 | yes | reagent_management | **命中，类型一致** |
| bv2_0138 | reagent_management | 是 | 2026-12-19 02:30 +08:00 | yes | reagent_management | **命中，类型一致** |
| bv2_0011 | other | 否 | 2026-12-19 02:26 +08:00 | yes | reagent_management | 状态同为 yes，类型不同（other vs reagent；FOCUS 行） |
| bv2_0012 | other | 否 | 2026-12-19 17:27 +08:00 | no | — | 口径分歧（P1） |
| bv2_0029 | other | 否 | 2026-12-19 02:36 +08:00 | no | — | 口径分歧（P1） |
| bv2_0030 | other | 否 | 2026-12-19 17:27 +08:00 | no | — | 口径分歧（P1） |
| bv2_0144 | other | 否 | 2026-12-19 17:27 +08:00 | no | — | 口径分歧（P1） |

- **7类内 human yes 4 条**（0107、0118、0126、0138）：Kimi **命中 2 条**（0126、0138，均为 yes + reagent_management，类型 exact 一致）；**漏 2 条**（0107 的 flammable_near_heat、0118 的 spill_or_obstruction，Kimi 均判 no）。即 7类内 human yes 的 Kimi 状态召回 2/4 = 50%；r756 全 43 口径 `human_yes_in7_vs_kimi_yes`：TP2 / FP4 / FN2 / TN35（P 0.3333 / R 0.5 / F1 0.4）；排除 other-yes 后 n=38 口径：TP2 / FP3 / FN2 / TN31（P 0.4 / R 0.5 / F1 0.4444）。
- **human yes 中 other 5 条**（0011、0012、0029、0030、0144，均 `in7=false`）：Kimi 只按用户 7 类口径判，`bv2_0011` 判 yes/reagent_management（状态同 yes，但类型是 Kimi 的试剂标签问题，不是 human 的气瓶固定问题）；其余 4 条（0012/0029/0030/0144）均判 no。**按 7 类口径，Kimi 对 out-of-scope 的 other 判 no 属口径差异，不能直接算作 Kimi 错，也不能据此否定 human 的历史 other；需用户先裁决 `other` 是否保留为 yes、是否按 r746 收窄/改 no/多标签。**
- 命中 2 条（0126/0138）虽然状态与类型都一致，但证据侧重不同：human 原证据是“玻璃瓶放在无遮挡的开放台架上”/“危化品柜门敞开，柜内化学品可见”，Kimi 证据是“近看多瓶无可见内容标签”/“部分近景瓶正面未见可辨内容标签，与带完整标签瓶并存”；人工复核时可顺带确认其类型依据是否符合 r746 2A（近看标签缺失/破损/不可辨+非普通器皿；柜内清晰可见无标签瓶算）。
- 全部 human yes 9 条中，Kimi 状态命中 3 条（0011、0126、0138），其中类型一致仅 2 条（0126、0138）；6 条漏（0107、0118、0012、0029、0030、0144）。

### 1.4 Kimi 的 yes / partial 去向：在 human no/partial 上多报 yes 3 条 + partial 3 条

- **Kimi yes 6 条** = 与 human yes 状态一致 3 条（0011、0126、0138；其中 0011 类型不同）+ **human no→Kimi yes 2 条**（0027、0094）+ **human partial→Kimi yes 1 条**（0041）。后 3 条即 **“Kimi 在 human no/partial 上多报 yes 3 条”**（0027 no→yes、0094 no→yes、0041 partial→yes），全部为 `reagent_management`；对应 P2 两条、P3 一条。r756 二值 `human_yes_vs_kimi_yes`：TP3 / FP3 / FN6 / TN31（P 0.5 / R 0.3333 / F1 0.4）。
- **Kimi partial 5 条** = 与 human partial 一致 2 条（0033 reagent、0097 spill，类型也一致）+ **human no→Kimi partial 3 条**（0014 spill、0114 reagent、0132 spill）；无 human yes→Kimi partial。后 3 条是 Kimi 在 human no 上的灰区多报，P3。
- **Kimi no 32 条** = 与 human no 一致 21 条 + human partial→no 5 条（0003、0019、0025、0032、0088）+ human yes→no 6 条（P1 的 0107、0118、0012、0029、0030、0144）。
- Kimi 的 AI 风险类型仅出现 `reagent_management`（8 张：yes 6 + partial 2）与 `spill_or_obstruction`（3 张：均 partial：0014、0097、0132）；**没有**给出 ppe_missing / flammable_near_heat / food_or_drink / packaging_damage / container_bulging 或 other。类型覆盖窄，仲裁时不要把“Kimi 未给某类”当作该类不存在的证据。

### 1.5 human yes + other 5 条重点（CSV `human_yes_other_focus=true`）

| sample_id | human证据（r5原文） | Kimi判定 | CSV 角色 / priority | 裁决要点 |
|---|---|---|---|---|
| bv2_0011 | 氧气瓶竖放在汇流排旁，未见防倾倒固定装置 | yes / reagent_management（med） | `human_yes_other_focus_type_only` / FOCUS（**不计入17条**） | 状态同为 yes，类型/口径不同：human 是气瓶无防倾倒固定（other），Kimi 是瓶身/肩部标签磨损不可辨（reagent_management，按近看标签规则）；需裁主风险/是否双标签 |
| bv2_0012 | 墙上贴有污水处理池有限空间作业安全告知牌及禁止擅入警示。 | no（high） | `status_mismatch+human_yes_other_focus` / P1 | 历史 other（安全告知/警示） vs Kimi 只按7类判 no |
| bv2_0029 | 多只气瓶立在开放区域，未见固定装置（用户微信按一审） | no（med） | 同上 / P1 | 历史 other（气瓶无固定） vs Kimi 只按7类；另需确认“多只”还是两只、是否靠墙 |
| bv2_0030 | 墙上告示下方安装着一只关闭的灰色金属电气箱。 | no（high） | 同上 / P1 | 历史 other（关闭电气箱/管线路由） vs Kimi 只按7类 |
| bv2_0144 | 墙上安装着智能水泵控制器，显示屏亮着数字和指示灯。 | no（high） | 同上 / P1 | 历史 other（水泵控制器亮屏/指示灯） vs Kimi 认为泵运行指示不等同 active heat、无7类对象 |

- 这 5 条均为 **human_status=yes 且 human_risk_type=other** 的重点行；CSV 中 4 条属于 17 条状态分歧（P1），0011 是额外 FOCUS 行（状态一致、类型不同，不计入 17 条计数）。
- 另：human partial + other 的 4 条（0019、0025、0032、0088）也属历史 other 口径分歧，已在 17 条内（P3, `human_partial_kimi_no`），不在这 5 条“human yes other”中；建议仲裁时用同一条“other 去留/归类”规则一并处理（全部 9 条 human-other 中，除 0011 获 Kimi yes 外其余 8 条 Kimi 均判 no；17 条状态分歧内涉及 human other 的 8 条均为 human→Kimi no）。

## 2. 优先仲裁清单（18 行 = 17 条分歧 + 1 条 FOCUS）

> 下列每行 human/Kimi 证据均为 r5/r756 原文复制；排序、disagreement_type、priority 与“建议人工复核问题”为 r757 新增。完整字段见 CSV。

### P1 — human yes ↔ Kimi no（6 条，最高优先）

#### 1. bv2_0107 — human_yes_kimi_no — priority P1

- **human**：yes / `flammable_near_heat`（7类内，in7=true）｜reviewed_at：2026-12-19 02:34 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：培养箱上堆放杂物（用户微信按一审）
- **Kimi**：no / 无类型｜confidence：high｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：多个蓝盖低温容器/杜瓦瓶置于地面，外形完整，未见严重鼓胀或泄漏。
  - Kimi备注（r756原文）：正常圆筒形容器不计container_bulging。
- **建议人工复核问题**：请对照原图复核：培养箱上堆放的杂物是否属于独立、明确的易燃物，且培养箱处于active加热或刚熄≤15s内并同台面≤50cm（r746 3B）——若是则维持yes/flammable_near_heat，若只是普通杂物或热源状态不明则改partial/no或other（Kimi证据只谈容器鼓胀/地面低温容器，请同时确认画面中培养箱与堆放物是否如human所述）。

#### 2. bv2_0118 — human_yes_kimi_no — priority P1

- **human**：yes / `spill_or_obstruction`（7类内，in7=true）｜reviewed_at：2026-12-19 02:28 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：实验设备摆放混乱
- **Kimi**：no / 无类型｜confidence：med｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：台面排列多个灰色包装/盒件及其他物品，未见明确破裂、无菌屏障破坏或内容暴露。
  - Kimi备注（r756原文）：仅堆放和轻微外形不整不计packaging_damage。
- **建议人工复核问题**：请对照原图复核：实验设备/灰色盒件摆放混乱是否伴随可见液体滩/正在泄漏，并构成明确通道或出口阻挡（r746 5A=可见液体滩/正在泄漏+明确阻挡通道/出口）——若满足则维持yes/spill_or_obstruction，若仅杂乱堆放、无明确阻挡或泄漏则改partial/no或other（Kimi证据只按包装破损口径判no，未评通道/泄漏）。

#### 3. bv2_0012 — human_yes_kimi_no — priority P1｜human_yes_other_focus=true

- **human**：yes / `other`（7类外，in7=false）｜reviewed_at：2026-12-19 17:27 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：墙上贴有污水处理池有限空间作业安全告知牌及禁止擅入警示。
- **Kimi**：no / 无类型｜confidence：high｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：画面仅有污水处理池有限空间作业安全告知牌及相邻警示牌。
  - Kimi备注（r756原文）：安全告示不是七类目标风险本身，画面中没有人员操作、试剂、食品、液体泄漏或热源。
- **建议人工复核问题**：请对照原图复核：污水处理池有限空间作业告知牌及禁止擅入警示是否仍按历史口径列为r746 7类之外的other风险并维持yes(other)，还是按新7类口径改no（Kimi只按7类判no，属口径差异）。

#### 4. bv2_0029 — human_yes_kimi_no — priority P1｜human_yes_other_focus=true

- **human**：yes / `other`（7类外，in7=false）｜reviewed_at：2026-12-19 02:36 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：多只气瓶立在开放区域，未见固定装置（用户微信按一审）
- **Kimi**：no / 无类型｜confidence：med｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：两只银灰色气瓶靠墙放置，瓶身带有标签，右瓶可见竖排中文标识；旁边有纸箱和暖气片。
  - Kimi备注（r756原文）：未看到目标标签缺失/破损的清晰证据，也无活动热源；不额外引入气瓶固定等七类之外规则。
- **建议人工复核问题**：请对照原图复核：气瓶立在开放区域、未见防倾倒固定是否仍按历史口径维持yes(other)，还是按r746 7类改no（气瓶固定/标签不属7类；并请确认图中是‘多只’还是两只、是否靠墙）。

#### 5. bv2_0030 — human_yes_kimi_no — priority P1｜human_yes_other_focus=true

- **human**：yes / `other`（7类外，in7=false）｜reviewed_at：2026-12-19 17:27 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：墙上告示下方安装着一只关闭的灰色金属电气箱。
- **Kimi**：no / 无类型｜confidence：high｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：墙上为关闭的金属箱体、管线路由和多块安全制度牌，画面有红色手写标注。
  - Kimi备注（r756原文）：未见七类目标对象或状态。
- **建议人工复核问题**：请对照原图复核：关闭的灰色金属电气箱/管线路由是否仍按历史口径列为7类之外的other风险并维持yes(other)，还是按r746 7类改no（Kimi认为画面无7类目标对象或状态）。

#### 6. bv2_0144 — human_yes_kimi_no — priority P1｜human_yes_other_focus=true

- **human**：yes / `other`（7类外，in7=false）｜reviewed_at：2026-12-19 17:27 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：墙上安装着智能水泵控制器，显示屏亮着数字和指示灯。
- **Kimi**：no / 无类型｜confidence：high｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：智能水泵控制器显示约397V、0.0A，手动及泵位指示灯亮；画面无试剂、易燃物、液体外溢或加热装置。
  - Kimi备注（r756原文）：原ID对应文件实际为.png；水泵运行指示不等同active heat。
- **建议人工复核问题**：请对照原图复核：智能水泵控制器亮屏/指示灯是否仍按历史口径列为7类之外的other风险并维持yes(other)，还是按r746 7类改no（Kimi认为泵运行指示不等同active heat且无7类目标对象）。



### P2 — human no ↔ Kimi yes（2 条；Kimi 在 human no 上多报 yes）

#### 7. bv2_0027 — human_no_kimi_yes — priority P2

- **human**：no / 无类型（空）｜reviewed_at：2026-12-19 12:51 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：药品柜内瓶装试剂有标签且摆放较整齐（用户微信选第二AI/second pass回答的表述）
- **Kimi**：yes / `reagent_management`｜confidence：med｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：试剂柜内多层试剂瓶近看可见；中层有大型白色/半透明瓶无清晰可读标签，另有小瓶仅有纯色瓶身或褪色不可辨标签。
  - Kimi备注（r756原文）：放大后仍可见若干瓶身缺少可读标识；柜内清晰可见的无标签瓶按用户规则计入，不对化学品名称作猜测。
- **建议人工复核问题**：请对照原图复核：试剂柜中层大型白色/半透明瓶及小瓶近看是否确实无可读内容标签——若是则按r746 2A（柜内清晰可见的无标签瓶算）改human为yes/reagent_management，若标签可辨或仅远距不清则维持no。

#### 8. bv2_0094 — human_no_kimi_yes — priority P2

- **human**：no / 无类型（空）｜reviewed_at：2026-12-19 02:28 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：试剂瓶摆放，未见明显目标风险
- **Kimi**：yes / `reagent_management`｜confidence：med｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：近景多个蓝盖/橙盖透明试剂瓶，左侧大蓝盖瓶及中部瓶身正面未见可辨内容标签。
  - Kimi备注（r756原文）：4倍放大复核；非普通教学玻璃器皿，按近看标签缺失/不可辨计入。
- **建议人工复核问题**：请对照原图复核：近景蓝盖/橙盖透明试剂瓶是否属非普通器皿且正面标签缺失/不可辨（r746 2A近看可算）——若是则改human为yes/reagent_management，若为普通教学器皿或标签可辨则维持no。



### P3 — partial 相关（9 条）

#### 9. bv2_0041 — human_partial_kimi_yes — priority P3

- **human**：partial / `reagent_management`（7类内，in7=true）｜reviewed_at：2026-12-19 17:27 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：一名人员正打开黄色危险化学品安全柜，柜旁墙上贴有安全警示。
- **Kimi**：yes / `reagent_management`｜confidence：med｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：黄色易燃品柜旁的地面近处放有灰色和蓝色大型塑料储液桶；灰色桶主要可见面无可读内容标签，蓝色桶也未见清晰标识。
  - Kimi备注（r756原文）：已放大左侧储液桶；非普通玻璃器皿，按近看标签缺失/不可辨计。人员只是开柜，不属于台前实验三件套场景；无活动热源。
- **建议人工复核问题**：请对照原图复核：柜旁地面灰色/蓝色大型塑料储液桶（非普通器皿）近看是否存在标签缺失/破损/不可辨，足以按r746 2A由partial改yes/reagent_management，还是维持partial或改no（并确认human原依据是开柜/人员操作还是储液桶标签，Kimi已放大判yes）。

#### 10. bv2_0003 — human_partial_kimi_no — priority P3

- **human**：partial / `spill_or_obstruction`（7类内，in7=true）｜reviewed_at：2026-12-19 02:34 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：货架上物品堆放较乱，但未直接看到通道堵塞（用户微信按二审）
- **Kimi**：no / 无类型｜confidence：high｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：货架上存放打开的纸箱、工具箱及塑料布覆盖的设备，地面可见区域无液体滩。
  - Kimi备注（r756原文）：纸箱开口和褶皱不属于无菌屏障破坏或内容暴露的packaging_damage；未见明确通道/出口被阻挡。
- **建议人工复核问题**：请对照原图复核：货架杂物堆放较乱但是否存在可见液体滩/正在泄漏及明确通道或出口阻挡（r746 5A）——若仅杂乱、无明确阻挡/液体则维持partial或改no/other，若确有明确阻挡/泄漏则维持或升yes/spill_or_obstruction（Kimi判no）。

#### 11. bv2_0019 — human_partial_kimi_no — priority P3

- **human**：partial / `other`（7类外，in7=false）｜reviewed_at：2026-12-19 17:27 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：墙角处有两只气瓶，其中一只放在蓝色推车上，旁边可见纸箱和警示标识。
- **Kimi**：no / 无类型｜confidence：med｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：两只深色气瓶置于蓝色固定架中，瓶体可见蓝色标识和中文大字，旁有警示标志及纸箱。
  - Kimi备注（r756原文）：低分辨率小图，但可见气瓶并非无标识；未见七类明确风险，未因纸箱邻近而推断易燃近热源。
- **建议人工复核问题**：请对照原图复核：墙角两只气瓶（一只在蓝色推车上）按历史口径是否仍判partial(other)，还是按r746 7类改no或归入某一类（Kimi称气瓶在蓝色固定架中、瓶体见蓝色标识和中文大字）。

#### 12. bv2_0025 — human_partial_kimi_no — priority P3

- **human**：partial / `other`（7类外，in7=false）｜reviewed_at：2026-12-19 02:34 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：插排放在地面，未见明显破损或串接（用户微信按二审）
- **Kimi**：no / 无类型｜confidence：med｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：瓷砖地面上有一只插线板和黑色电线，画面有红色手写标注。
  - Kimi备注（r756原文）：地面用电/线缆本身不在七类口径内；没有明确出口或通道阻挡证据，也无液体滩。
- **建议人工复核问题**：请对照原图复核：地面插排/电线是否仍按历史口径判partial(other)，还是因不属r746 7类而改no（Kimi判no）。

#### 13. bv2_0032 — human_partial_kimi_no — priority P3

- **human**：partial / `other`（7类外，in7=false）｜reviewed_at：2026-12-19 02:34 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：插排和适配器放在地面，线缆较乱（用户微信按二审）
- **Kimi**：no / 无类型｜confidence：med｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：地面有插线板、充电器和线缆，左下方一只手握着长金属杆/管，旁边是桌脚。
  - Kimi备注（r756原文）：不是台前化学实验操作，不能据此要求白大褂/护目镜/手套；未见明确通道或出口阻挡。
- **建议人工复核问题**：请对照原图复核：地面插排/适配器/线缆杂乱是否仍按历史口径判partial(other)，还是因不属r746 7类而改no（Kimi判no）。

#### 14. bv2_0088 — human_partial_kimi_no — priority P3

- **human**：partial / `other`（7类外，in7=false）｜reviewed_at：2026-12-19 17:27 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：看到一只灰色气瓶放在蓝色推车上，位于室内墙边。
- **Kimi**：no / 无类型｜confidence：high｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：灰色气瓶竖直固定在蓝色推车架内，瓶体轮廓正常，阀门及标签可见。
  - Kimi备注（r756原文）：未见鼓胀、泄漏、液体或明确热源；气瓶本身不属于目标风险。
- **建议人工复核问题**：请对照原图复核：灰色气瓶放在蓝色推车上是否仍按历史口径判partial(other)，还是按r746 7类改no（Kimi称气瓶竖直固定在蓝色推车架内、轮廓正常、阀门及标签可见）。

#### 15. bv2_0014 — human_no_kimi_partial — priority P3

- **human**：no / 无类型（空）｜reviewed_at：2026-12-19 02:26 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：结构试验设备和梯子，未见明显目标风险
- **Kimi**：partial / `spill_or_obstruction`｜confidence：med｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：结构试验设备旁有多架红色梯子横放/斜放在地面和设备之间，占用较大可通行区域。
  - Kimi备注（r756原文）：纯阻挡、无液体；未见明确出口，无法确认是否为主要通道，按保守规则只给partial而非yes。
- **建议人工复核问题**：请对照原图复核：红色梯子横放/斜放于设备与地面之间是否明确阻挡主要通道或出口，并伴可见液体滩/正在泄漏（r746 5A=可见液体滩/正在泄漏+明确阻挡通道/出口）——若仅占空间/无液体或未堵出口则维持no，若确有明确阻挡/泄漏则改partial或yes/spill_or_obstruction（Kimi仅凭占道、无液体、出口不确定给partial）。

#### 16. bv2_0114 — human_no_kimi_partial — priority P3

- **human**：no / 无类型（空）｜reviewed_at：2026-12-19 13:03 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：（r5原文为空，无人工证据描述）
- **Kimi**：partial / `reagent_management`｜confidence：low｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：实验室远景，两侧台面有多个瓶罐和器具，但距离远，标签是否缺失无法辨认。
  - Kimi备注（r756原文）：4倍放大仍不可读；按远距标签不清转人审，不判yes；地面未见液体。
- **建议人工复核问题**：请对照原图复核：实验室远景瓶罐标签是否仅因远距不可辨（r746 2A：远距/看不清→人审、不算yes）——若仅远距则维持no，若近看确有缺失/不可辨则改partial/reagent_management（human原evidence为空，Kimi判partial）。

#### 17. bv2_0132 — human_no_kimi_partial — priority P3

- **human**：no / 无类型（空）｜reviewed_at：2026-12-19 02:30 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：黄色柜、折叠椅和窗帘，未见明显目标风险
- **Kimi**：partial / `spill_or_obstruction`｜confidence：med｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：落地窗附近一块大型黄色面板斜立，旁边还有折叠床和椅子，占用室内地面空间。
  - Kimi备注（r756原文）：纯阻挡/摆放灰区，未见液体，且出口受影响程度不确定；保守不判yes。
- **建议人工复核问题**：请对照原图复核：黄色面板斜立及折叠床/椅子是否明确阻挡出口或主要通道，并伴可见液体滩/正在泄漏（r746 5A=可见液体滩/正在泄漏+明确阻挡通道/出口）——若不能确认明确阻挡/泄漏则维持no，若确有则改partial或yes/spill_or_obstruction（Kimi仅凭占道、无液体、出口不确定给partial）。



### FOCUS — human yes(other) ↔ Kimi yes(reagent_management) 类型/口径分歧（1 条；状态一致，不计入 17 条）

#### 18. bv2_0011 — human_yes_other_kimi_yes_type_only — priority FOCUS｜human_yes_other_focus=true（状态一致：human yes ↔ Kimi yes；仅类型/口径分歧，不计入17条状态分歧）

- **human**：yes / `other`（7类外，in7=false）｜reviewed_at：2026-12-19 02:26 +08:00｜reviewer：user-wechat
  - human证据（r5原文）：氧气瓶竖放在汇流排旁，未见防倾倒固定装置
- **Kimi**：yes / `reagent_management`｜confidence：med｜active_heat：no｜reviewer：kimi-k3.1-pro
  - Kimi证据（r756原文）：近距离可见两只大型蓝色气瓶接入管路；左瓶肩部纸质标签皱褶且文字不可辨，瓶身标识严重磨损，右瓶也仅有难以辨认的小标签。
  - Kimi备注（r756原文）：已查看肩部/瓶身放大图；按近看标签破损或不可辨且非普通器皿计reagent_management，不推断气体内容物。
- **建议人工复核问题**：请对照原图复核（状态同为yes、仅类型/口径分歧，不计入17条状态分歧）：氧气瓶竖放无防倾倒固定（human other）与瓶身/肩部标签磨损不可辨（Kimi reagent_management）哪个是主风险或两者并存——按r746 2A判断近看标签破损/不可辨是否足以改判yes/reagent_management，或维持yes(other)/双标签。



## 3. 推荐仲裁规则（用户/授权人工；本次不执行写回）

1. **谁裁**：只能由用户本人或用户明确授权的人工复核者看**原图**（不是只看本 MD/CSV 摘录；`image` 列为原图相对路径，18 张图已校验存在，且与 Kimi 盲审 `image` 逐条一致），独立决定。**AI/Kimi 不是人工，不能充当仲裁者或 human gold。**
2. **裁什么**：每条给出最终 `human_final_status`（yes / partial / no）、`human_final_risk_type`（r746 七类之一 / `other` / 空；如允许多标签需明确列出）、`is_other`（是否属于 7 类之外 `other`）、`human_final_evidence`（对应原图依据）、`adjudicator`、`adjudicated_at`、`adjudication_note`；对 `partial` 需注明是“7类内灰区/证据不足”还是“7类之外 other”。若无法决定，明确记为 `unresolved/abstain`，不要强行二选一。
3. **建议裁决顺序**：
   - 先 **P1 的 0107、0118**（human 7类内 yes 被 Kimi 漏，直接关系 7 类内风险覆盖）：0107 重点看培养箱是否 active/刚熄≤15s、独立明确易燃物是否同台面≤50cm（r746 3B）——Kimi 证据只谈地面蓝盖容器/鼓胀，需确认它是否与 human 所指标注同框；0118 重点看是否同时存在可见液体滩/正在泄漏与明确通道/出口阻挡（r746 5A）——Kimi 证据只按包装破损口径判 no，未回应通道/泄漏。
   - 再 **P1 的 4 条 human-other**（0012/0029/0030/0144）：先定“历史 `other` 是否保留为 yes”规则（保留为单独 other 类 / 按 7 类重归类 / 改 no），再逐条裁。
   - 然后 **P2（0027、0094）**：复核近看/柜内可见的试剂瓶是否确实标签缺失或不可辨（r746 2A：近看可见的标签缺失/破损/不可辨+非普通器皿/教学展示；远距/柜内看不清→人审；柜内清晰可见的无标签瓶算），Kimi 都给了放大复核说明。
   - 再 **P3 的 partial 相关 9 条**：0041（human evidence 写的是“人员开柜/柜旁警示”，Kimi 依据是“柜旁地面储液桶标签”，先确认 human 的 partial 依据到底对应哪个对象）；0003（human 7类内 partial spill vs Kimi no）；0019/0025/0032/0088（human partial other：用与 P1 other 相同的“other 去留”规则）；0014/0114/0132（human no vs Kimi partial：0014/0132 为占道灰区、0114 为远距标签不清，Kimi 自己都说明证据不足/不确定）。
   - **0011（FOCUS）** 随 other 规则一并裁类型：是维持 yes(other)（气瓶固定）、改 yes/reagent_management（标签磨损不可辨），还是多标签/两者并存。
4. **写回协议（仅建议，本次未执行）**：
   - **只能新建版本快照**（例如新的 `reports/real_ehs_blind_v2_snapshots/v…_r8/` 或用户/授权负责人批准的新版本号与目录名；不要复用/覆盖 r5、r7）。**不得原地修改 r5 或 r7**；本报告只读校验：r5 与 r7 的 43 条 human 的 5 个字段（`human_visual_status/human_risk_type/human_evidence_visual/human_reviewer/human_reviewed_at`）逐值一致（147 行中 human 字段 0 差异）；r7 的父快照是 r6、保留 r5/r6/r7 全部历史，后续新快照也必须保留全部旧版本目录/文件字节不动。
   - 新快照在父版本全部行/列**逐值保留**的基础上**追加**人工裁决列（建议名：`human_adjudication_round`, `human_final_status`, `human_final_risk_type`, `human_final_other`, `human_final_evidence`, `human_adjudicator`, `human_adjudicated_at`, `human_adjudication_basis`, `human_adjudication_note`），并记录 parent 快照名/hash 与 lineage，更新 README/manifest/SHA256SUMS。原 `human_*` 列保持只读历史值（不要原地覆盖；如要标记 deprecated 也只加说明列），新列承载裁决后的最终值；`merged_*`/origin 的派生规则须在 README 写明（未裁决行不得自动继承 Kimi 值）。
   - 新快照仍须保持 **`is_gold=false`、`evaluation_eligible=false`、`freeze_eligible=false`、`blind_metric_eligible=false`、`protocol_frozen_labels=false`、source authorization 147/147 pending、`public_release_allowed=false`**（r5/r7 现状），**不能自动改 gold/授权/默认**；若用户将来要变更 gold/授权/冻结，须另行明确决定并走单独授权记录，不能由本仲裁表或 AI 自动触发；人工裁决本身也不自动等于验收/金标。
   - **Kimi/AI 结果只能留在 AI 复核列**（如 r6/r7 的 `kimi_ai_*`），**不得写入 `human_*`、不得标为人工标签**；新快照不得用 Kimi 标签覆盖/替代人工裁决；对未裁决的 104 条 provisional 也不得视为已人审。
   - 写回后做校验：147 行不变、旧快照哈希未变、新快照 SHA256 可复现；逐条记录“谁在何时基于哪张原图改了什么、从什么改成什么、为何”。

## 4. Kimi 复核的可能适用边界（建议）

**可考虑用于（AI 侧辅助，不冒充人工）**

- **初筛/排队**：按 7 类口径给候选与置信度，把高疑线索优先送人工；本次 Kimi yes 6 条中有 3 条（0027、0094、0041）落在 human no/partial 上、partial 5 条中有 3 条（0014、0114、0132）落在 human no 上，这些可作为“待人工核实”的补标/复筛线索。
- **补标线索/证据摘要**：近看试剂标签类（reagent_management）线索较集中（Kimi 8 张 reagent：6 yes + 2 partial）；7类内 human yes 4 条中命中 2 条且类型一致（0126/0138，均 reagent）。可把 Kimi 的放大复核备注（如 4 倍放大、远距不清）作为人工复看原图时的提示。
- **二审/一致性诊断**：作为第二 AI 视角提示灰区与口径差异，辅助人工填 prefill，但每条须人工确认；AI 结果与 human 列分开版本化保存。

**不宜用于**

- **替代 human gold/验收/最终裁决**；自动改 human/gold/授权/默认；把 Kimi 标签计为人工标签或独立人工 ground truth（同一模型家族用于多轮标注，非独立人工）。
- **7 类之外的 `other`**：对 5 条 human yes(other) 仅 0011 给 yes（且归为 reagent_management），其余 4 条判 no；对 4 条 human partial(other) 均判 no。Kimi 只按 7 类判，对 `other` 是口径外盲区，不能据此否定或替代人工的 other 判断。
- **heat/spill 等条件严格或灰区类**：0107（heat）与 0118（spill）被漏，且 Kimi 证据分别关注容器鼓胀/包装破损，与 human 关注的 heat/摆放问题不同；0003（spill）human partial 被 Kimi 判 no；0014/0132（spill）human no 被 Kimi 给 partial。阈值/边界需人工看原图定，Kimi 只可提示。
- **状态强度/多标签**：Kimi 的 6 yes、5 partial 中落在 human no/partial 上的共 6 条（3 yes + 3 partial），不能直接升级为 human 状态；0011 的状态一致也不代表类型一致，不能把 0011 算作“Kimi 判对 other”。

**结论**：Kimi 可做 **AI 初筛 / 补标线索 / 二审核查辅助**，**不能替代人工复核或人工金标**；此前“Kimi 可替你过目”宜表述为“AI 复核提示仍需人工裁决”。最终状态、risk_type、是否 other 由用户/授权人工看原图决定；本表只列证据、给问题、给建议，不改任何标签。

## 5. 文件清单、复算与边界

- 产出：
  - `reports/fusion/blind_v2_human43_adjudication_r757.csv`：18 行 × 22 列，UTF-8（无 BOM）、LF；17 条状态分歧 + 1 条 FOCUS（0011）；human-yes-other focus 标记 5 条（0012、0029、0030、0144 在 17 条内 + 0011 额外）。
  - `reports/fusion/blind_v2_human43_adjudication_r757.md`：本文件。
- 复算核验：r756 partA(22)+partB(21)=43 IDs 与 r5 的 43 条 human 行一一对应；混淆矩阵如上；17 条分歧 ID = 0003, 0012, 0014, 0019, 0025, 0027, 0029, 0030, 0032, 0041, 0088, 0094, 0107, 0114, 0118, 0132, 0144（CSV 中 17 条 `row_role` 以 `status_mismatch` 开头）；另有 0011 为 FOCUS。r5 与 r7 的 43 条 human 5 字段逐值一致（0 差异）；18 行 image 均存在且与 Kimi review 一致。
- 边界/局限：r756 的盲性依赖 reviewer “未读人工标签”自述，无法技术验证；本 43 样本小、κ=0.21 弱，且 human 历史标签（02:26–17:27）早于 r746 口径（20:16）、含 5 条 other，不能把本对照当验收/Kimi 准确率/human 正确率；partial 与 other 的最终归类需用户/授权人工按原图裁决。
- 未改任何 snapshot、gold、授权、human 标签或 default；未 git commit/push；未调用任何模型 API。相关血统与约定见 r5/r7 README、r746 口径、r756 对照。
