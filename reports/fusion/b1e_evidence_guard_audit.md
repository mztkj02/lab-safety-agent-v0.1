# B1e 证据真实性审计 + 增强版 facts_v2_guard（round663）

- 日期：2026-12-19；基线 `1218noon @ 6b06816`
- 范围：增强 `src/facts_v2_guard.py`（新增证据-属性匹配校验）、补 3 tests；对 B1e 真 8 条响应回放、把 B1e round2 的 bb 叠回原图目检。**纯离线、无新 API、无 bbox 金标、单评审目视（informational）**。

## 1. 为什么升级 guard

B1e 的 `ev_missing` 从 12 降到 0，但回放发现很多 `ev` **只是存在、并不支撑声明的属性**：
- reagent 5 个对象 `label:illegible`，`ev` 却只写“透明玻璃瓶内有液体/黄色液体”，完全没提标签/字迹；
- normal 对照 confuse_02 的 3 个对象 `label:illegible/absent`，ev 也只写“量筒/密封袋/培养皿内有液体”；
- 热板 `flags:heat` 的 ev 写“设备显示‘OFF’状态，表面有灰尘和污渍”（OFF 不是热源证据）；
- flammable 的 o3 纸卷 `label:illegible` 却 ev 只有“卫生纸卷”。

旧 guard 只查 `evidence_missing`（空 ev），会把这种候选当 `needs_human_review=False` 放行。

## 2. 增强

- `_unsupported_properties(obj)` 对每个 `flags` / `label` 要求 ev 含可见依据关键词：
  - `label:illegible` → 标签/字迹/字样/文字/模糊/看不清/空白…；`label:absent` → 标签/标贴/无字/空白/缺失/脱落…；`label:back_or_occluded` → 背/反/遮挡/朝外/侧
  - `flag:heat` → 火焰/明火/燃烧/烧/发热/发红/加热/热源/高温/ON/开启/通电
  - `flag:comb` → 纸/纸巾/毛巾/织物/布/木/塑料/可燃/包装/橡胶…
  - `flag:liq` → 液/水/洒/漏/滴/潮/润/泡沫/反光
- 不匹配 → 对象 `unsupported_properties=[...]` + `violations.evidence_property_mismatch`；引用该对象的 candidate 标记 `weak_evidence=True`，`needs_human_review=True`。
- 边界：**关键词启发式不是语义证明**；同义词/否定/幻觉仍可能误判或漏判，所以它只降级不确认。
- `pytest tests/test_facts_v2_guard.py -q`：**16 passed**（新增 3：有 ev 但无 label 依据→weak；有标签字迹+液体依据→ok；heat 写 OFF / comb 写玻璃液体的 mismatch）。

## 3. B1e 真 8 条回放（两轮×4图）

| 指标 | 结果 |
|---|---|
| status=ok / parse_ok | **8/8** |
| needs_human_review | **7/8 True**；只有 `flammable_near_heat_02_r1` 为 False（该条 ev 全部匹配：敞口瓶液面/标签空白、火焰燃烧、纸卷） |
| `evidence_property_mismatch` | 7/8 出现；reagent 两轮 lable:illegible 均不匹配；confuse_02 两轮 3 个 label 均不匹配；confuse_03 `flag:heat` 因 ev 写 OFF 不匹配 |
| 引用弱证据的 candidate | 5/8 轮次（reagent 两轮、confuse_02 两轮、flammable_r2）；candidate 本身仍保留 `candidate_objects`，但 `weak_evidence=True` |
| risk_candidates | flammable 两轮、reagent 两轮、confuse_02 两轮共 6/8；confuse_03 无候选但 human=True（heat-ev mismatch） |

→ guard 现在能抓出 B1e **“有 ev 但文不对题”**；B1e 的候选不能当已证实事实，更不能当结论，只能进人审/复核。

## 4. B1e bb 叠图目视（round2；无定位金标）

叠图：`reports/fusion/prompt_ab_compact_bb_evidence_pilot_work/overlays/*_r2_overlay.png`；逐框：`reports/fusion/prompt_ab_compact_bb_evidence_spotcheck.json`。

- **reagent_management_01**：o1–o4 大致落在瓶身，但多为局部/中段，顶部标签带仍未完整覆盖；**o5 框在中间瓶的瓶颈，ev 却写“透明玻璃烧杯内有少量液体”**（对象描述/框语义错位）；三个标签 illegible 的 ev 只描述液体，不支撑标签声明。
- **flammable_near_heat_02**：o1 红框只覆盖左侧大瓶中部一段；**o2（声称“玻璃烧杯内有液体和燃烧的火焰”）的绿框实际落在加热管右侧的空台面（x≈0.65–0.75）**，未框住火焰/烧杯；o3 蓝框盖到纸巾卷中下部；且 o2/o3 的 label:illegible 无标签依据。
- **confuse_02**：o1 红框只盖到左侧大烧杯下半段/支架；o2 绿框基本盖住塑料袋+试剂瓶；o3 蓝框盖到培养皿边缘；三者 label illegible/absent 的 ev 只写液体，全部被 guard 标 mismatch。**正常对照被标 reagent 候选**。
- `confuse_03`：没有风险候选，但 heat flag 的 ev 明说 OFF，被 guard 标 mismatch→human=True。

**结论**：B1e 做到“有 ev + 绑定 + 合法 bb + 可解析”，但 **ev 真实性、bb 定位精度、正常对照 FPR 都不过关**。从“格式合规”到“可当证据”还有两步：解析侧证据匹配（本轮已加）+ 人工/多评审抽检与 dev FPR 验证。

## 5. 对 A1 接线的约束 / 下一步

1. **A1 / facts bridge 只接受 guard 过滤后的强证据**：`weak_evidence / binding_missing / unsupported_properties / evidence_missing / needs_human_review` 任一为真时不得直接送规则确认；只能产 candidate + 人审/二次取证。
2. **先不要扩 synth 全量或 dev**：先做 B1f（提示词要求 ev 必须描述标签/火焰/材质本身，不允许只写液体/器皿；容器 bb 需要更大覆盖并给整框）；或在 guard 层把标签声明与 ev 不匹配直接降 unable_to_check（当前只 weak）。
3. **A3 容器检出基线**是 bb 可靠性替代：用检测器/人工框先给候选区域，再让 VLM 做标签/内容事实；比让 VLM 自报框更稳。
4. 不要把 4 图合成 pilot 的命中/误报写成准确率；blind_v1 不碰。

## 6. 当前提交与边界

- 本报告对应改动：`src/facts_v2_guard.py`（+证据支撑校验）、`tests/test_facts_v2_guard.py`（16 tests）、`scripts/verify_b1e_bb_overlays.py` + `prompt_ab_compact_bb_evidence_spotcheck.json` + overlays + 本报告。
- 未改 pipeline/默认配置；A4/A5/A8 原型已提交 `6b06816`；全量回归见 POST_RELEASE。
