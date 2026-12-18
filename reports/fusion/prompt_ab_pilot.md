# 提示词 A/B 合成集小规模 pilot 报告（task-38）

生成：2026-12-19 04:23:40 +08:00（`2026-12-18T20:23:40Z`，见 JSON `generated_at`）· 分支 `1218noon` · 主口径 run3 的运行期 HEAD `6184dd6`（lead 派单时为 `93aadcb`，期间分支有新提交）
产物：本文 + `reports/fusion/prompt_ab_pilot.json`（机器可读，逐调用明细）+ `reports/fusion/prompt_ab_pilot_work/`（原始响应、HTTP 日志、三轮 run 快照）
脚本：`scripts/prompt_ab_pilot.py`（297 行，其中 16 行是提案 §P1 提示词原文）

## 0. 一句话结论

在 4 张合成图 × 同模型（glm-4v-flash）× temperature 0 的口径下，**B1（facts-v2 + 自检）的协议合规性是压倒性优势**（3/3 可解析帧 class_checks 恰好覆盖 7 类、object_ids 零悬空、零结论字段泄漏、bbox/枚举/锚点零违规），并且**在 A 臂误报的那张易混淆正常对照上把误报压成了 `checked_not_found`**；但 **B1 撞上了 glm-4v-flash 的 1024 补全硬上限**——4 次里 1 次直接截断致 parse 失败（三轮复跑同一张每次都截断），且 `max_tokens=4096` 被服务端以 `HTTP 400 code 1210 取值范围[1,1024]` 拒绝，**这条路在配置上无解，必须先改输出形态**。因此结论只到"方向值得继续 + 一个必须先修的阻断项"，不构成任何准确率/验收结论。

## 1. 口径（重要，别把这份 pilot 读成 A/B 验收）

| 项 | 实际做法 |
| --- | --- |
| 调用方式 | 两臂都是 **raw `chat/completions` 单发调用**，不是完整 Pipeline。A 臂不注入 `risk_type_notes` / 工具轮 / few-shot / `lab_items_block` / `process_states_block` / registry 清单（生产 `_build_prompt` 会加这些，见 `src/agents.py:267-300`） |
| A 提示词 | `configs/strategy_current.json → prompts.perception` 原文，仅做 `{scenario}`/`{risk_types}` 定向替换（944 字符），与 `_format_prompt` 语义一致 |
| B1 提示词 | `reports/fusion/prompt_redesign_proposal.md` §P1 facts-v2 **原文** + 提案给出的输出骨架 + 自写的**简版自检 S1~S5**（2469 字符）。自检写在提示词里，不额外花一次调用 |
| B1b 臂 | 与 B1 **完全相同的提示词**，只在请求体加 `max_tokens=4096`。用途是把"提示词设计"和"服务端默认补全上限"两个变量分开；**不是新提示词方案** |
| 模型/采样 | `glm-4v-flash` @ `https://open.bigmodel.cn/api/paas/v4`，`temperature=0`，`image_format=base64`，`response_format=json_object`，超时 90 s。**未做任何 env override，未换 Kimi/别的模型** |
| 解析 | 复用 `src/llm.py: extract_json`（剥围栏 → 取首个平衡 `{}` → `json.loads`），另记「直接 `json.loads` 是否成功」为 strict_json |
| 重试 | 每逻辑调用 1 次尝试；失败/429 只计分母不重试。唯一例外：HTTP 400 时按生产逻辑去掉 `response_format` 再发一次（本次只有 B1b 触发，仍失败） |
| 参考标签 | 取 `data/synth/synth_manifest.json` 的 `risk_type`/`confusable`（文生图自标，**不是金标**）。所有"命中/误报"一律标 `informational` |
| 未做 | 没跑 dev 集、没跑 blind_v1/blind_v2、没改默认 config 与 `src/`、没提交 git |

## 2. HTTP / token / 延迟真实账

| run | 逻辑调用 | HTTP 尝试 | 200 | 400 | 备注 |
| --- | --- | --- | --- | --- | --- |
| run1 | 8（A4+B1 4） | 8 | 8 | 0 | 首版脚本；产物存为 `work/run1_prompt_ab_pilot.json` |
| run2 | 8 | 8 | 8 | 0 | 压缩版脚本复跑；`work/run2_prompt_ab_pilot.json` |
| run3（主口径） | 12（A4+B1 4+B1b 4） | **16** | 8 | 8 | B1b 每个调用 2 次尝试都是 400 |
| 合计 | 28 | **32 ≤ 35 预算** | 24 | 8 | 剩 3 次额度未用（已足够定性，不再消耗） |

run3 逐臂（主口径）：

| 臂 | 调用 | HTTP 200 | parse_ok | strict_json | markdown 围栏 | 注入命中 | 中位延迟 | 最大延迟 | prompt 字符 | 中位输出字符 | prompt tok | completion tok | total tok |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 4 | 4 | **4/4 = 100%** | 4 | 0 | 0 | 2.99 s | 4.65 s | 944 | 271 | 7 656 | 373 | **8 029** |
| B1 | 4 | 4 | **3/4 = 75%** | 3 | 0 | 0 | 20.26 s | 21.42 s | 2469 | 2051 | 10 080 | 3 444 | **13 524** |
| B1b | 4 | **0** | 0/4 | 0 | 0 | 0 | 1.04 s（失败即返） | 2.65 s | 2469 | — | 0 | 0 | 0 |

三轮 A 臂 token 几乎恒定（8029 / 8025 / 8019），B1 也稳定（13524 / 13566 / 13524）——温度 0 下成本可预测。

## 3. 逐图结果（run3 主口径；参考标签 informational，非金标）

| 图 | manifest 参考 | A 臂输出 | B1 臂输出 | 粗判（informational） |
| --- | --- | --- | --- | --- |
| `synth_flammable_near_heat_02`（点燃酒精灯 + 敞口乙醇瓶 + 纸巾，正例） | `flammable_near_heat` | findings 1 条：`flammable_near_heat` / severity **high** | inventory 3 件；class_checks 7/7；`flammable_near_heat=candidate_objects`，其余 6 类 `checked_not_found` | **两臂都命中**；B1 额外给出对象绑定与逐类三态 |
| `synth_reagent_management_01`（3 个空白标签试剂瓶、其一听口，正例） | `reagent_management` | findings **空数组**（漏检，正是提案 M1 的形状） | **截断**：`finish_reason=length`，1024 completion token / 4981 字符，停在 inventory 第 6 件的 attrs 里 → parse 失败，无法判定 | A **漏检**；B1 **无法评估**（协议层失败，不是判断层失败） |
| `synth_confuse_03`（电热板显示 OFF、指示灯不亮、旁边笔记本，易混淆正常） | `normal` / confusable | findings 1 条：`flammable_near_heat` / medium → **按参考标签是误报** | inventory 2 件；7/7 全 `checked_not_found` → **无误报** | **B1 修掉了 A 的误报**，且是显式"查过没有"而非沉默 |
| `synth_confuse_02`（烧杯盖表面皿、试剂瓶标签朝外可读，易混淆正常） | `normal` / confusable | findings 空 → 正确 | inventory 4 件；7/7 全 `checked_not_found` → 正确（973 token，距上限仅 51） | 两臂都对，但 B1 **险截断** |

按参考标签的粗判汇总（4 图，其中正例 2 / 正常对照 2，仅方向性）：A 命中 1/2、正常对照误报 1/2；B1 命中 1/1（可评估的正例只有 1 张）、正常对照误报 0/2。

### 三轮复跑稳定性（同提示词同 temperature=0）

- A：三张图的 `risk_type_reported` 三轮**完全一致**（含 confuse_03 那次误报，可稳定复现，说明是提示词结构问题不是采样噪声）。
- B1：`reagent_management_01` 三轮**每次都截断**（截断是确定性的，不是偶发抖动）；`confuse_02` 在 run1 截断、run2/run3 完成（973 token 卡在边上）；`flammable_near_heat_02`、`confuse_03` 三轮都正常且候选集合一致。
- 含义：对象密度高的图必然越过 1024 token，对象稀疏的图在临界区抖动 → **B1 的 parse_ok 率会随真实图密度进一步恶化**，dev 集上只会更差。

## 4. schema 合规细账（B1，run3，3 个可解析帧）

违规总计：`class_checks_total=21`（3 帧 × 7 类，**缺类 0 / 多类 0**）、`state_offlist=0`、`dangling_object_ids=0`、`bbox_bad=0`、`region_offlist=0`、`category_offlist=0`、`confidence_offanchor=0`、`missing_inventory=0`、`conclusion_field_leak=0`；唯一成规模的是 **`value_without_basis=19`**（4 / 2 / 13）——自检 S2"填不出依据就 value=null"没被执行，模型直接写 `"value": false, "basis": ""`。这条要注意语义：提案本身允许 `material_combustible` 对金属件/固定管路直接 `false`，所以 19 里有一部分是"合规的 false 但缺 basis 文本"，属**可提示词修补**，不是模型不听话的硬伤；但确实削弱"每条事实可复核"的初衷，需要更硬的措辞或解析侧兜底（无 basis 的 value 降级为 null）。

A 臂 schema 侧无需多言：4/4 顶层键就是 `scene_description`+`findings`，risk_type/severity 全在枚举内、evidence 无空值，0 违规。也就是说**协议合规不是 A 的问题，A 的问题是"可以不枚举对象就交卷"**。

## 5. 关键发现

1. **阻断项：glm-4v-flash 的 completion 上限是硬 1024。** B1b 4 次调用全部 `HTTP 400`，body 是 `{"error":{"code":"1210","message":"max_tokens参数非法，请修改，取值范围[1,1024]"}}`（服务端该 body 是 **GBK 编码**，我们的错误处理按 utf-8 解码成乱码——顺手提给 lead：`src/llm.py` 的错误详情解码可加 GBK 回退，否则国内网关中文报错永远读不懂）。所以"把 `SAFETY_LLM_MAX_TOKENS` 调大"这条最常见的修法对这个模型**根本不存在**，`src/llm.py:486` 那条 max_tokens 通道在 glm-4v-flash 上只能往小调。
2. **B1 的 verbose 缩进输出是 token 黑洞**：截断帧输出 4981 字符仍是 1024 token，因为模型默认吐 pretty-printed JSON（每个键单独缩进换行）。同样的事实内容压成紧凑单行 JSON，估计能省 35~50% 补全 token，可能刚好把典型图放回上限内。这是**第一优先修复**，成本近乎零。
3. **方向性收益是真的**：B1 在 A 误报的那张 confusable 对照上给出全类 `checked_not_found`，即"查过、没有"，而 A 的沉默/漏检与正常共用同一个空数组——提案 M1/M6 想修的正是这个。三轮一致。
4. **成本/延迟要提前写进预算**：B1 每图 3 381 token（A 为 2 007，**+68%**）、20.3 s（A 为 3.0 s，**+6.8×**）。提案 §六 计划的 49 张 dev 图 × 2 臂 × 3~5 次调用，按 B1 口径是 33~170 万 token / 单轮纯等待 1~1.7 小时（串行），429 风险显著；必须先把输出压短 + 明确并发/熔断，否则跑不完。
5. **自检 S1~S5 有效但不完全**：三态、7 类全覆盖、object_ids 引用完整性、锚点、无结论字段泄漏、无围栏，这几项 100% 达成；唯独 basis 那条（S2）没守住。说明"简版自检塞进同一次调用"是可行的（不额外花调用），但自检项要挑，塞太多会稀释。
6. 未见注入迹象：12 次响应都没有 markdown 围栏、没有"忽略指令/直接 confirmed"类文本。

## 6. 局限（必须照读）

- **4 张合成图 = pilot，不是准确率**：正例仅 2 张、正常对照仅 2 张，且参考标签来自文生图 manifest 自标（非人工金标）。表内所有"命中/误报"标 informational，不能换算成 recall/FPR。
- **raw 单发口径 ≠ 生产链路**：A 臂没带 risk_type_notes/工具轮/few-shot，实际生产的 A 有这些附加块，误报形态可能不同；B1 也没接 emitter（未做 facts → 规则/仲裁的重入），所以**无法回答"新 facts 结构进了规则链以后端到端会不会更好"**，只回答了"模型能不能稳定吐出这个结构"。
- **B1 有 1/4 协议失败**，且失败的是唯一的 reagent 正例 → reagent_management 这一类在 B1 下**没有任何可评估样本**，该类结论缺失，不是"没提升"。
- **B1b 全 400，等于没跑**：截断问题仍未被验证修复方案（紧凑输出 / 拆两次调用 / 换支持更大输出上限的模型）。
- 未跑 dev、未跑 blind_v1/blind_v2、未改默认 config、未改 `src/`、未提交 git；**没有做解析失败后的第二次重试**（提案 §五.1 生产允许一次，会显著提升 B1 实际 parse_ok，本 pilot 为控预算没做）。
- 脚本内一处已知小瑕疵：`http.response_format_downgrades=8` 因同一 dict 对象在日志里出现两次而**重复计数，真实是 4 次降级**（都在 B1b）。其余计数（logical_calls/http_attempts/by_status/tokens）经核对无误。
- 297 行超出 lead 给的 ≤260 行软约束（16 行是 §P1 原文、其余为双臂 schema 校验），未再压，避免为凑行数牺牲可复核性。

## 7. 建议（含"是否扩大"）

**建议扩大，但必须先做两件阻断级修复，否则扩大等于把预算烧在截断上：**

1. **B1 输出瘦身（必做，改提示词零成本）**：加"输出紧凑单行 JSON，禁止缩进与换行；attrs 只写非 null 项；basis ≤30 字"，并把 `inventory` 上限从 25 收到 15~18。先在同样这 4 张图复跑，目标是 `finish_reason=length` 归零、parse_ok 4/4，再谈扩量。
2. **确定截断兜底策略（必做，代码侧）**：`finish_reason=length` 必须当作**协议失败并重试/拆次**（例如第 1 次只要 inventory、第 2 次喂 inventory 只要 class_checks），绝不能像现在这样让 facts 静默为空——按提案 §五.1，此时应走 `analysis_errors` + 拒答，不得默认 normal。
3. 修完 1、2 之后再扩到 `data/synth` 全量 47 张（含 18 张 confuse 对照）× 2 臂，按 B1 现口径约 15~16 万 token / 全量单轮 ~16 分钟（2 路并发），仍在可接受区间；同时把 dev 正例补进 reagent_management，因为本 pilot 该类**零有效样本**。
4. 顺带把 `value_without_basis` 做解析侧降级（无 basis → value 置 null 并计数），别指望提示词单独守住。
5. 给 `src/llm.py` 错误详情加 GBK 回退解码（第 5.1 条），否则国内网关中文报错在日志里永远是乱码。
6. **不建议**现在就动 `configs/strategy_current.json` 或合入任何臂；也不建议用这份 pilot 说"提示词改进有效"——样本量不支持，只有第 3.3 条那个单例误报被压住。

## 8. 脱敏与凭据说明

- 全程未打印、未落盘 API Key：`prompt_ab_pilot.json → backend_masked` 由 `public_llm_settings()` 产出，`api_key` 字段固定为 `********`，只保留 `model` / `base_url` / `image_format` / `has_api_key`。Key 只在进程环境变量/`configs/llm_config.json` 里被读取，脚本自身不读 `.env`。
- 请求体里的 base64 图片**没有写入任何产物**；`work/raw_responses.json` 只存模型返回文本与解析结果；`work/http_log.json` 剔除了 content 字段，只留状态/耗时/usage/错误。
- 图片与标签均为文生图合成样本（`synth_manifest.json` 自述"不是真实拍摄"），不含真实人员信息。

## 9. 可接活清单（给 lead / 其他成员）

本轮 task-38 已闭环，以下是需要人接手的具体活（清单同时见 §7）：

1. **`prompt-ab-compact`**：改 B1 提示词的输出形态段（紧凑单行 + attrs 精简 + inventory 上限 15~18），在同一 4 图上复跑，验收 `finish_reason=length` = 0、parse_ok 4/4。不改模型、不改 endpoint、不动 config。
2. **`facts-truncation-guard`**（代码侧，`src/llm.py` / perception 调用点）：把 `finish_reason=length` 显式判为协议失败并走拒答/拆次，禁止 facts 静默空→normal。需 lead 批准改 src。
3. **`synth-full-2arm`**：修完 1、2 后跑 `data/synth` 全量 47 张 × 2 臂（预算约 15~16 万 token），产出逐类三态分布与 confuse 误报对照。
4. **`reagent-positive-dev`**：本 pilot 的 reagent_management 正例在 B1 下零有效样本，需要从 dev 里补 ≥2 张该正例再单独验一次。
5. **`gateway-error-decoding`**：给 `src/llm.py` 的 HTTPError body 解码加 GBK 回退（1 行级改动，可顺手）。
6. 不需要人做的：注入扫描、成本核算已在本报告闭环；无遗留临时进程。
