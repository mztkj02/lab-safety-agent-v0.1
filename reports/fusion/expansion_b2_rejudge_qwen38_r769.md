# 扩展池 batch2 · 第三模型复判（Qwen3.8-Flash 重试）r769

- 任务：task-190 ｜ 裁判：**Qwen3.8-Flash** ｜ 角色：`expansion_b2_third_model_rejudge`
- 时间：2026-12-20 07:08 +08:00 ｜ 机器可读：[expansion_b2_rejudge_qwen38_r769.json](<expansion_b2_rejudge_qwen38_r769.json>)
- 协议（用户 r761）：两裁判（DeepSeek + GLM）一致 → 把 pair 结论交第三裁判；第三一致 ⇒ gold，否则人审；三判全不同 ⇒ 人审。
- 输入：`D:\XHHinfo\tmp\expansion_b2_rejudge_r769\qwen_input.json`（12 条）
- 口径：`reports/fusion/risk_definition_user_confirmed_r746.md`（7 类，用户确认，均可调）
- 边界：**只读** facts_text 与 r746；未看首筛审计、其他 judge 报告、金标签。`labels_not_viewed=true`，`not_gold_yet=true`。
- 限流：本轮**无 429**，12/12 全部完成（前一轮重试原因即限流冷却）。

## 结果一览

| sample_id | rejudge status | rejudge risk_types | pair | 一致 | 置信 | 关键依据 |
|---|---|---|---|---|---|---|
| commons_093 | yes | ppe_missing | yes / ppe_missing | ✅ | high | 裸手调节通电台式设备、脸贴近装置 → 超 006 静态豁免，手套+护目镜双缺 |
| commons_100 | yes | ppe_missing | yes / ppe_missing | ✅ | high | 裸手操作细长玻管近面部；普通眼镜不计入护目镜 |
| commons_109 | yes | ppe_missing | yes / ppe_missing | ✅ | high | 裸手调大型分离装置活塞，未保护眼睛贴近玻璃器皿 |
| commons_356 | yes | ppe_missing | yes / ppe_missing | ✅ | high | 有衣有镜但裸手在层析柱/敞口瓶旁 → 缺手套即三件套不齐 |
| commons_357 | **partial** | reagent_management | partial / reagent_management | ✅ | medium | 「此角度看不到标签」+字迹不可辨 = 看不清，2A 只算近看确证 → 人审 |
| commons_045 | yes | ppe_missing | yes / ppe_missing | ✅ | medium | 低温容器动手 + 可见前臂裸露 = 有效衣袖覆盖缺失已确证（护目镜不可核不影响） |
| commons_047 | yes | ppe_missing | yes / ppe_missing | ✅ | medium | 同上：抬盖+处理玻璃器皿托盘，前臂裸露 |
| risk_110 | yes | ppe_missing | yes / ppe_missing | ✅ | high | 裸手在玻璃器皿间倒液，主动液体转移；仅普通眼镜 |
| risk_111 | yes | ppe_missing | yes / ppe_missing | ✅ | high | 两人裸手操作玻璃器皿、均无护目镜；同帧多人合并为一类 |
| commons_170 | yes | ppe_missing | yes / ppe_missing | ✅ | high | 柜内主动移液，可见眼部裸露、无护目镜/安全眼镜 |
| risk_154 | **partial** | ppe_missing | partial / ppe_missing | ✅ | medium | 衣+手套齐备；镜检时眼部被目镜遮挡 + 事实自身 hedged → 不足以确证 |
| risk_164 | **yes** | ppe_missing | partial / ppe_missing | ❌ | medium | 见下方分歧说明 |

## 统计

- 复判 visual_status：**yes 10 ｜ partial 2 ｜ no 0**
- 复判 risk_types：**ppe_missing 11 ｜ reagent_management 1**；其余五类（flammable_near_heat / food_or_drink / spill_or_obstruction / packaging_damage / container_bulging）本批 0 命中
- 与 pair 一致：**11 / 12**（严格口径：status 相同 **且** risk_types 集合相同）
- 置信：high 7 ｜ medium 5 ｜ low 0
- out_of_scope：**0**
- topup（lead 补录）条目：risk_154、risk_164

## 唯一分歧：risk_164

- pair = `partial / ppe_missing`；本判 = `yes / ppe_missing` → **分歧只在 status，risk_types 完全一致**。
- 理由：facts_text 直陈「白大褂 + 蓝手套在试管架上方使用移液器、未见护目镜、动手操作」。按 1A 三件套，主动液体处理缺护目镜即成立，且与 commons_170 为同一视觉模式（该模式 pair 自己在 high confidence 下判了 yes）。pair 降级 partial 的实际理由是**证据出处**（lead 补录联系表、低分辨率），属取证质量问题，不是视觉事实不清，故不作为 status 降级依据。
- 待 lead 定夺：若团队存在「topup 低分辨率一律 partial」的统一硬规则，本条可回退 partial；该规则**未见于 r746 用户确认口径**。
- 按 r761：本条转**人审**。

## 按 r761 的路由预览（非最终，仍需人审/lead 汇总）

- 三判一致 yes → gold 候选（9）：commons_093、commons_100、commons_109、commons_356、commons_045、commons_047、risk_110、risk_111、commons_170
- 一致但 status=partial → 仍人审（2）：commons_357、risk_154
- 第三模型分歧 → 人审（1）：risk_164
- 三判全不同 → 人审（0）

## 未追加其他风险类的判读说明（避免过度标注）

- 045 / 047 的低温、玻璃器皿风险在 r746 七类中无独立项，统一归 ppe_missing。
- commons_109 分离装置内压/破裂隐患同上，不单立。
- risk_111「拥挤台面」未描述滩液/泄漏或明确阻挡通道出口，按 5A 不追加 spill_or_obstruction。
- commons_356 敞口烧瓶/试管未描述为已洒漏，不追加 5A；亦无标签缺失描述，不追加 2A。
- 本批全部 `active_heat_observation=no`，无 3B flammable_near_heat 触发条件。

## 写入与合规

- 仅写入本目录两个文件（.json / .md），未 commit；JSON 按约每 4 条分 3 次增量写入（1_of_3 → 2_of_3 → 3_of_3_final），未出现中断。
- `user_authorized=true`，`labels_not_viewed=true`，`not_gold_yet=true`。
