# B1f（B1e 证据措辞对齐 + 正常器皿不乱贴 label，团队 guard 实时回放）pilot 报告（task-48）

生成：2026-12-19 05:28 Asia/Shanghai · 分支 `1218noon` · 运行期 HEAD `9633329`
产物：本文 + `reports/fusion/prompt_ab_compact_bb_evidence_f_pilot.json` + `..._work/`
脚本：`scripts/prompt_ab_compact_bb_evidence_f_pilot.py`（复制 task-41 B1e，加 B1f 证据措辞规则 + **每条真实输出喂 `src/facts_v2_guard.guard_facts_response` 实时回放**）
对照：task-41 B1e（自有指标读 `prompt_ab_compact_bb_evidence_pilot.json`；**guard 指标 = 零-HTTP 重放 B1e 已存 8 帧真实输出**，与 B1f 同 guard 同口径）

## 0. 一句话结论

B1f 在 B1e 基础上要求「写 label 时 ev 必须含标签/字迹依据词、liq/heat/comb 各含对应可见词、普通器皿别乱贴 label」，并用团队 guard 实时验收。**方向对、有改善但没修干净**：B1f 把 guard 的 `evidence_property_mismatch` 从 B1e 的 **19 → 13**（8 帧同口径，约 −32%）、`candidate_weak_evidence` **5 → 3**、需人工帧 **7 → 5**、guard 直接判「干净可接受」帧 **1 → 3**；而 parse_ok 仍 4/4×2 轮、`ev_missing 0`、绑定合法率 1.0、bbox 100%/100%、completion 峰值 466–572（仍 <1024、无截断）全部保持。**但两个问题没解决**：① 残留 mismatch 是**同一根因**——模型改吐 `label:"absent"` 后，ev 只写「瓶内装满液体」却不写「标签缺失/无字」这类标签词（甚至给 `paper_textile` 卫生纸卷也贴 `label:absent`），仍不满足 guard 的 `label_absent` 词表；② **confuse_02 正常对照仍被误判 `reagent_management` 候选（两轮都是，normal_flagged 1/2）**，且 guard 这次**判它「干净」**——因为该候选绑定的对象 ev 与 flags 自洽，误报是**语义层（该不该报）而非证据格式层**，措辞/绑定/合法率都拦不住，只能留给下游仲裁/复核。

## 1. 口径与硬约束（继承 task-39/40/41 + 新增 guard）

raw `chat/completions` 单发、**不发 `max_tokens`**（服务端默认 1024）、`glm-4v-flash`、`temp0`、`base64`、`json_object`、超时 90 s；仅原 4 图 × 2 轮；参考标签 `synth_manifest` 自标（informational，非金标）。**新增**：每条 200 响应的 raw 文本实时调用 `guard_facts_response(content, finish_reason, risk_types)`，记录其 `status/needs_human_review/violations`；guard 仅**只读调用、未改 src**；对 B1e 的 8 帧用同一 guard 做零-HTTP 重放作基线。未改 config/`src/`、未跑 dev/blind、未提交 git、未打印/落盘 Key、base64 不落盘、未做二次重试。

## 2. B1f 相对 B1e 的提示词改动（其余全保留）

提示词 2063 → **2329 字符**（+266），仅加三条证据措辞对齐 + 正常器皿约束（与 guard 的 `CUES` 词表对齐）：
1. **label→ev 必含标签词**：写 `illegible/absent/back_or_occluded` 时 ev 须含 `标签/字迹/文字/模糊/空白/无字/缺失/朝外/背向` 之一，禁只写「瓶内有液体」。
2. **flags→ev 各含可见词**：`liq` 须含 `液/水/洒/漏/滴/泡沫/反光`；`heat` 须含 `火焰/明火/发热/发红/热源/高温/通电`；`comb` 须含 `纸/织物/布/木/塑料/可燃/包装`。
3. **普通器皿不乱贴**：量筒/培养皿/烧杯/密封袋/试管等只盛液就只写 `flags:liq` + 液体 ev，**不得凭空贴 label、不得改化学身份**。
保持：candidate 必绑 `:oX`、bb 覆盖整对象含标签带、单行紧凑、7 类三态、`inv 空→unable_to_check`、≤24字 ev。校验侧新增逐帧 guard 信号（自有 `check` 仍算 ev_over_len/binding/bb）。

## 3. 真实 HTTP / token / 延迟账

定档进程 = **2 轮 × 4 图 = 8 逻辑调用 = 8 HTTP，全 200、0×429、0 降级、0 截断**（≤12 预算；另跑零-HTTP guard 重放 B1e；task-48 全程实际 API 命中 = 8）。

| 图 | manifest | inv | bb 覆盖/合法 | B1e ct | **B1f ct(r1/r2)** | B1f guard |
| --- | --- | --- | --- | --- | --- | --- |
| `flammable_near_heat_02` | 正例 | 4 | 4/4·4/4 | 374 | **458 / 460** | mismatch 4（含 paper_textile 贴 label:absent） |
| `reagent_management_01` | 正例 | 5/4 | 全 | 555 | **572 / 466** | r1 干净、r2 mismatch 4（label:absent 无标签词） |
| `confuse_03` | normal | 2 | 全 | 271 | **259 / 263** | 干净 |
| `confuse_02` | normal | 2/3 | 全 | 368 | **273 / 366** | 候选 FP 但 guard 判干净 |

汇总：单轮 total 11,388(B1e) → **12,086 / 12,079**（+6%）；completion 峰值 B1e 555 → **572(r1)/466(r2)**；中位延迟 7.8 → 7.9/7.7 s（含一次 10.9 s 离群）。

## 4. B1e vs B1f（同 guard 口径，各 8 帧）

| 指标 | B1e | **B1f** | 变化 |
| --- | --- | --- | --- |
| parse_ok（×2 轮） | 4/4 | **4/4** | 持平 |
| 截断 `length` | 0 | **0** | 持平 |
| completion 峰值 | 555 | **572 / 466** | ≈持平（<1024） |
| ev_missing（自有） | 0 | **0** | 持平 |
| bbox 覆盖 / 合法 | 100% / 100% | **100% / 100%** | 持平 |
| 裸候选 / 绑定合法率 | 0 / 1.0 | **0 / 1.0** | 持平 |
| class_checks 7/7 | 是 | **是** | 持平 |
| **guard evidence_property_mismatch** | 19 | **13**（R1 5 + R2 8） | **−32%** |
| **guard candidate_weak_evidence（弱候选）** | 5 | **3** | **−40%** |
| **guard needs_human_frames** | 7/8 | **5/8** | 改善 |
| **guard accepted_clean_frames** | 1/8 | **3/8** | 改善 |
| guard region_offlist | 0 | **1**（r2 出现 1 次非九宫格） | 轻微回归 |
| 正例命中 / 正常误报 | 2/2 · 1/2 | **2/2 · 1/2** | 持平（FP 未消） |

## 5. 残留 mismatch 解剖（raw 复核）

- **同一根因**：reagent/flammable 帧对象写 `label:"absent"`，ev 却是「透明玻璃瓶内装满液体」「玻璃量筒内有黄色液体」——**只描述内容物、没有一个标签词**，不满足 guard `label_absent` 词表（标签/字迹/空白/无字/缺失/脱落…）。即 B1e 的「illegible + 只写液体」换成 B1f 的「absent + 只写液体」，**没真正补上标签依据**。
- **越界贴 label**：`paper_textile`（卫生纸卷）被贴 `label:absent`——非容器根本无「标签」概念，规则「普通器皿不乱贴」对 paper/织物类未覆盖到。
- **反例（已修好）**：reagent r1、confuse_02 r2 guard 判 `needs_human=False`、mismatch 0——说明**当 ev 真写了标签词时 B1f 能干净过 guard**，只是模型不稳定，两轮同图一次干净一次 mismatch（措辞随机性）。

## 6. 关键发现

1. **guard 当验收很有价值**：它一眼把「parse_ok 100% 但证据其实是糊的」暴露出来（B1e 自有指标全绿，guard 却 mismatch 19/弱候选 5/需人工 7/8）。**只看 parse_ok 会严重高估质量**——这是本报告最重要的方法论点。
2. **B1f 方向正确但未到位**：措辞对齐把 mismatch 降三成、干净帧翻三倍，证明「对齐 guard 词表」这条路有效；但模型仍系统性「声明 label 却不在 ev 里写标签词」，纯提示词不够，**需 guard 直接驱动**：把 `unsupported_properties` 回喂模型自纠一次，或解析侧把「label 声明但 ev 无标签词」自动降级 label 为空并计入 violations。
3. **正常对照误报是语义层、guard 拦不住**：confuse_02 的 `reagent_management` 候选两轮都在，但 B1f 该帧 guard 判「干净」——证据格式没毛病，**错在「该不该报」的判断**。这与 task-41 的张力一致：越要求举证+绑定，候选越易触发。**必须由下游规则/仲裁/人工分诊消化，不能指望 facts prompt 或 schema guard 解决 FPR。**
4. **成本可控、仍无截断**：+6% token、峰值 <1024、延迟 ≈B1e。但 B1f ev 更长使 completion 又涨（r1 峰值 572），真实密集图仍需 truncation-guard 兜底。

## 7. 局限（必须照读）

- 4 图 × 2 轮 = pilot，非准确率/验收；正常误报 1/2、mismatch 数都是方向信号；manifest 自标非金标。
- **guard 只验「ev 是否含可见词 + 结构合法」，不验依据是否属实、不验候选该不该报**：mismatch 下降 = 措辞更合规，**≠ 事实更真**；confuse_02 案例即「格式全对但语义错」。
- raw 单发 ≠ 生产链路（无 emitter、无二次重试）；未跑 dev/blind_v1、未改 config/src（guard 仅只读调用）、未提交 git。
- 同图两轮 mismatch 不同（r1 干净 / r2 mismatch）说明 temp0 下 glm 措辞仍有抖动，样本太小不宜定量。

## 8. 建议（下一步）

1. **让 guard 进自纠闭环**（优于继续加措辞）：把 `guard` 的 `unsupported_properties`/`weak_evidence` 回喂模型改一次（task-38 §五.1 允许一次重试），目标 mismatch→低、干净帧↑；这比往 prompt 堆词更能治「声明却不举证」。
2. **解析侧降级规则**：`label` 声明但 ev 无标签词 → label 置空并计数；非 container/glassware 类别出现 label → 丢弃。直接消化 B1f 残留 mismatch。
3. **FPR 交下游**：confuse_02 类语义误报应在 facts→规则/仲裁或 human-triage 队列里判，别塞进 facts prompt；与本团队 task-43 人机分诊、task-42 选择性升级正好衔接。
4. **仍建议扩量前先做**：dev/blind 上量 guard 指标（mismatch/weak/needs_human）而非只看 parse_ok，并人工抽查 ev 是否属实、bb 是否名副其实（本 pilot 无 bbox 金标、无 ev 属实性标注）。
5. 不建议现在合入 `configs/strategy_current.json`；本 pilot 只支撑「B1f 降低证据措辞 mismatch，但残留 mismatch 属『声明不举证』、正常对照误报属语义层」两个方向性结论。

## 9. 脱敏与凭据

全程未打印、未落盘 API Key：`backend_masked` 由 `public_llm_settings()` 产出（`api_key` 恒为 `********`）。请求体 base64 图片未写入任何产物；`work/raw_responses.json` 只存模型文本、解析结果与 guard 回放结论（无 Key/无 base64）；`work/http_log.json` 已剔除 content。`guard_facts_response` 仅只读调用，未改 `src/`。图片与标签均为文生图合成样本，不含真实人员信息。
