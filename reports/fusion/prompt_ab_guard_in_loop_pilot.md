# B1g（guard-in-the-loop 一次证据自纠）pilot 报告（task-49）

生成：2026-12-19 05:41 Asia/Shanghai · 分支 `1218noon` · 运行期 HEAD `9633329`
产物：本文 + `reports/fusion/prompt_ab_guard_in_loop_pilot.json` + `..._work/`
脚本：`scripts/prompt_ab_guard_in_loop_pilot.py`
基线：**不重跑模型基线**——直接读 task-48 B1f 已存 8 帧真实 raw，用**当前增强 `facts_v2_guard`**（会计数 `evidence_property_mismatch` 并清空 unsupported label/flag、留 `claimed_*`/`unsupported_properties`）算 pre（零-HTTP），只对 mismatch>0 的帧发一次最小反馈自纠，再用同一 guard 回放 post。

## 0. 一句话结论

对 4 张合成图 B1f 已存的 8 帧中 **4 帧 mismatch>0** 各发一次 guard 反馈自纠（4 HTTP，全 200、0 截断）：聚合 **`evidence_property_mismatch` 13→9（−31%）、`candidate_weak_evidence` 3→2、需人工帧 5→4、guard 判干净帧 3→4，且 0 帧变差、0 解析/截断失败**——方向为正。**但逐帧看，只有 1/4 真正修好**（reagent_r2 模型听话地给 ev 追加「无标签」这一真实可见依据 → mismatch 4→0、needs_human 转 false），另外 **3/4 帧模型几乎原样重发旧答案**（flammable 两轮仍 `label:absent` 配「瓶内有液体」类 ev；confuse_03 仍 `flag:heat` 配「设备显示为OFF状态」这一不含热依据的词），一次反馈没改变其行为。**结论：guard-in-the-loop 是「无风险但低可靠」的杠杆——它能在模型愿意补真实依据时把帧洗到全净，但对「模型不肯改」的帧无能为力；真正的确定性保护来自 guard 本身已经在归一化里清空 unsupported 属性（下游事实已被净化）+ needs_human 路由，而非这次自纠轮。**

## 1. 口径

raw 单发、**不发 `max_tokens`**（默认 1024）、`glm-4v-flash`/`temp0`/`base64`/`json_object`、超时 90 s；输入 = 原图 base64 + 上一轮 B1f 的紧凑 facts JSON + 逐对象最小反馈；输出要求「只改被点名属性：补真实可见依据（label→标签/字迹/无字/朝外词；liq→液体；heat→火焰/发热/通电；comb→材质）或删除该属性，不得编造、不得改结论，其余对象/cls/:oX 绑定/bb 不变，仍单行 JSON」。pre/post 均用同一当前 guard。guard 仅**只读调用**，未改 src/config，未跑 dev/blind，未提交 git，未打印/落盘 Key。

## 2. 真实 HTTP / 成本账

定档 = **4 逻辑调用 = 4 HTTP，全 200、0×429、0 response_format 降级、0 截断**（≤8 预算；pre 与 4 帧 clean 的跳过均为零-HTTP）。task-49 全程实际 API 命中 = **4**。自纠 4 帧：completion 峰值 **318**（含上一轮 JSON 入 prompt≈2.3k prompt tok，但补全很小）、中位延迟 7.6 s / 最大 9.6 s、`finish_reason` 全 `stop`。

## 3. 同 guard 口径 B1f(pre) vs 自纠后(post)，全 8 帧

| guard 指标 | pre（=B1f） | **post（B1g）** | Δ |
| --- | --- | --- | --- |
| evidence_property_mismatch | 13 | **9** | **−4（−31%）** |
| candidate_weak_evidence（弱候选） | 3 | **2** | −1 |
| needs_human_frames | 5/8 | **4/8** | −1 |
| accepted_clean_frames | 3/8 | **4/8** | +1 |
| truncated / parse_failed | 0 / 0 | **0 / 0** | 持平 |
| region_offlist | 1 | 1 | 持平 |
| invalid_bbox / dangling / 结构违规 | 0 | **0** | 持平 |
| positives_hit | 4/4 | **4/4** | 持平 |
| normal_flagged（正常对照误报） | 2/4 | **2/4** | **未动**（confuse_02 两轮，属 mismatch=0 的干净帧，未被自纠） |

## 4. 逐帧（4 个自纠帧）——改善高度不均

| 帧 | pre→post mismatch | weak | needs_human | 模型实际做了什么 |
| --- | --- | --- | --- | --- |
| reagent_management_01 **r2** | **4 → 0** | 1→0 | true→**false** | ✅ 给每件 ev 追加「透明玻璃瓶内装满液体，**无标签**」→ 含标签词、真实、被 guard 认可 |
| flammable_near_heat_02 r1 | 4 → **4** | 1→1 | true→true | ❌ 基本原样重发，ev 仍「…白色液体/黄色液体」，label 仍 absent，无标签词 |
| flammable_near_heat_02 r2 | 4 → **4** | 1→1 | true→true | ❌ 同上（只微调了 bb，措辞没改） |
| confuse_03 r1 | 1 → **1** | 0→0 | true→true | ❌ 仍 `flag:heat` + ev「设备显示为OFF状态」（无火焰/发热/通电词；本该删 heat 或补依据） |

- 改善全部来自 reagent_r2 一帧（−4）；3 帧原地不动；**0 帧变差**（自纠不会引入新违规，因为指令锁死「其它不变」且 guard 兜底）。
- 跳过的 4 帧本就 mismatch=0（reagent_r1 / confuse_02×2 / confuse_03_r2），未发调用。**confuse_02 的 reagent 误报在 pre/post 都保持**——它是 `candidate_objects` 语义判断问题、证据格式自洽，不在「证据措辞自纠」射程内。

## 5. 关键发现

1. **一次 guard 反馈能治「模型愿意补真实依据」的帧，治不了「模型固执重发」的帧**：reagent 帧模型肯写「无标签」（本就是真话），一触即净；flammable/confuse_03 帧模型把内容型 ev 复述回去、既不补词也不删属性，一次反馈无效。→ **自纠是间歇有效的加法，不能当主防线。**
2. **真正的确定性保护是 guard 的「清空 unsupported」**：注意即便 post_mismatch 仍 4 的帧，当前 guard 在归一化 inventory 里**已把这些 unsupported `label`/`flag` 抹掉**（保留 `claimed_*` 供审计）并置 `needs_human_review`。所以「声明却不举证」的属性**进不了下游 facts**，风险已被结构性拦住；自纠的边际价值主要是让模型**把真话补回来**（reagent 帧），而非「否则就泄漏」。
3. **needs_human 路由是自纠的正确用法**：自纠后仍 mismatch 的帧继续 `needs_human=true`（flammable×2、confuse_03），应据此进人工/仲裁队列，而不是指望模型一次改好。
4. **无成本风险**：自纠只多 1 次小补全调用（峰值 318 tok、<1024、无截断），失败即退回原帧（本次 4/4 成功）。
5. **正常对照 FPR 依旧不在射程**：confuse_02 误报 pre/post 均为 2/4 帧，与 task-41/48 结论一致——必须交下游 task-42 选择性升级 / task-43 人机分诊，facts 自纠不解决「该不该报」。

## 6. 局限

- 4 帧自纠、4 图×2 轮 = 极小 pilot，方向性；「1/4 修复」不能外推成自纠成功率。
- guard 只判 ev 是否含可见词，**不判补的依据是否属实**（reagent 帧「无标签」是否真无标签需人眼核，本 pilot 无金标）。
- temp0 下模型对反馈的响应仍不稳定（同图 r1 未改、r2 改了）→ 自纠不宜作为唯一质量闸。
- 未跑 dev/blind、未改 src/config（guard 只读）、未提交 git、每帧仅一次自纠（未测多轮）。

## 7. 建议

1. **保留 guard「清空 unsupported」为硬闸**（已生效，下游不泄漏未证属性），把 B1g 的自纠轮当作**「可选加分项」**：能补真话就洗到全净（reagent 帧），补不动就靠 needs_human 路由——**不要**把「自纠后 mismatch 下降」当验收标准。
2. **自纠后仍 mismatch → 直接进 needs_human/仲裁队列**（接 task-43 human-triage）；别反复喂模型。
3. **反馈措辞可更硬**（下一轮实验）：对「flag:heat 但 ev 只写 OFF」「paper_textile 贴 label」这类，反馈里直接要求「若看不到火焰/发热就把 heat 删掉」「非容器不要写 label」——但注意别诱导模型为过关而编造词，宁缺毋滥优先。
4. **FPR（confuse_02）另线处理**：交给选择性升级/人机分诊，与 facts 措辞/自纠解耦。
5. 仍不建议合入 `configs/strategy_current.json`；本报告只支撑「guard-in-the-loop 方向为正但单轮不可靠、确定性来自 guard 清空+路由」。

## 8. 脱敏与凭据

未打印/落盘 API Key（`backend_masked` 由 `public_llm_settings()` 产出，`api_key` 恒 `********`）。base64 图片不落盘；`work/raw_responses.json` 只存 prior_raw + 自纠后文本 + pre/post guard 结论；`work/http_log.json` 已剔除 content。`facts_v2_guard` 仅只读调用，未改 `src/`。图片与标签均为文生图合成样本，不含真实人员信息。
