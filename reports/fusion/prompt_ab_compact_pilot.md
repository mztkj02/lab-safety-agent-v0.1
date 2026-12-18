# 压缩版 B1c facts 提示词 pilot 报告（task-39）

生成：2026-12-19 Asia/Shanghai · 分支 `1218noon` · 运行期 HEAD `9633329`
产物：本文 + `reports/fusion/prompt_ab_compact_pilot.json`（机器可读，逐调用明细）+ `reports/fusion/prompt_ab_compact_pilot_work/`（原始响应、HTTP 日志、两轮 run 快照）
脚本：`scripts/prompt_ab_compact_pilot.py`（≤350 行）
对照基线：task-38 的 B1 结果直接读自 `reports/fusion/prompt_ab_pilot.json`

## 0. 一句话结论

在同样 4 张合成图 × glm-4v-flash × temperature 0、**不发 max_tokens（即用服务端默认 1024 补全硬上限）** 的口径下，B1c 压缩提示词**把 B1 的截断问题彻底消除**：两轮各 **parse_ok 4/4、strict_json 4/4、`finish_reason=length` = 0**，此前必截断的 `synth_reagent_management_01` 现在稳定 `stop`、补全仅 277 token（上限余量 ~747）；class_checks 恰好 7/7、正例 2/2 命中、易混淆正常对照 0/2 误报，延迟中位 ~5–7 s（B1 20.3 s）、单轮 total ~10.1k token（B1 13.5k，−25%）。代价是**为可解析牺牲了事实丰富度**：`approx_bbox` 整段删除、reagent 帧的对象被压成「无 ev/无 conf/无 label」的薄清单，且 `ev_missing` 仍有 8 次没守住证据绑定。**B1c 证明的是「压缩后能稳定吐结构化三态」，不是「和 B1 一样有信息量」。**

## 1. 口径与硬约束遵守

| 项 | 实际 |
| --- | --- |
| 调用 | raw `chat/completions` 单发，**复用 task-38 同一 `one_http` 逻辑**；`glm-4v-flash` @ `open.bigmodel.cn/api/paas/v4`，`temperature=0`，`image_format=base64`，`response_format=json_object`，超时 90 s |
| max_tokens | **不发送该参数**——正是要在真实默认 1024 上限内验证，与 task-38 的 B1 臂同条件 |
| 样本 | 仅原 4 张合成图（先 `Get-ChildItem data/synth` 确认存在）：`synth_flammable_near_heat_02`(正例)、`synth_reagent_management_01`(正例)、`synth_confuse_03`/`_02`(易混淆 normal) |
| 参考标签 | `synth_manifest.json` 文生图自标（**非金标**），命中/误报一律 informational |
| 重试 | 每逻辑调用 1 次；失败/429 只计分母不重试（唯一例外 HTTP400 降级 response_format 再发一次，本次未触发）|
| 未做 | 未改默认 config / `src/`、未跑 dev / blind_v1、未提交 git、未做解析失败后二次重试 |

## 2. B1c 提示词原文与压缩点

完整渲染串见 JSON 字段 `b1c_prompt`（1762 字符，比 B1 的 2469 短 29%）。结构：任务定位 + ①`inv` 对象清单（≤12、只列真项 flags、短枚举 label、每对象单一 ≤40 字 `ev` + `conf` 锚点）+ ②`cls` 逐类三态映射 + 硬约束 + 单行输出要求 + 格式示例。

相对 B1 的压缩点：
1. **单行无缩进 JSON，禁 pretty-print**（B1 最大 token 黑洞：模型默认逐键换行缩进）。
2. **inventory 上限 25 → 12**，并给出"最关键对象"优先级。
3. **attrs 由 `{value,basis}` 嵌套字典 → 一个 `flags` 逗号串**，只写"为真"项（liq/heat/comb），缺省即未知；不再为每件写 4 条 null 属性。
4. **label 用短枚举**，缺省即未知。
5. **class_checks 由「数组 × 7 个对象」→ 一个 7 键 dict 映射**（值=`candidate_objects|checked_not_found|unable_to_check`，可加 `:oX,oY` 绑定对象）。
6. 每对象**只允许一条 ≤40 字 `ev`**，禁长解释；禁结论字段/围栏/markdown。
7. **保留关键约束**：`inv 为空 → cls 必须 unable_to_check`，不得 `checked_not_found`、不得暗示 normal；`flags/label 给出就必须有 ev`。

主动取舍（信息量↓）：**删除 `approx_bbox`**、删除 `people/PPE` 独立结构、删除 `in_storage.basis`、对象级不再区分「false vs unknown」。B1c 不再是 B1 facts 的严格超集。

## 3. 真实 HTTP / token / 延迟账

**会话累计实际 HTTP = 12 ≤ 18 预算**（单轮冒烟 4 + 2 轮定档 8；全程 0×429、0 失败、0 次 response_format 降级）。下方 JSON 产物里的 `http` 计数来自最后一次"2 轮定档"进程（8 次尝试，全 200）。

定档两轮逐图（completion token / 输出字符 / 延迟 ms）：

| 图 | manifest 参考 | R1 ct / chars / ms | R2 ct / chars / ms | inv 件数 |
| --- | --- | --- | --- | --- |
| `flammable_near_heat_02` | 正例 | 269 / 596 / 5330 | 272 / 604 / 5834 | 3 |
| `reagent_management_01` | 正例（B1 必截断） | **277 / 656 / 5232** | **277 / 656 / 5118** | 5 |
| `confuse_03` | normal | 221 / 520 / 9400 | 213 / 507 / 4467 | 2 |
| `confuse_02` | normal（B1 险截断 973） | 207 / 510 / 5531 | 206 / 508 / 4334 | 3 |

汇总：completion 峰值 **277 token**（B1 截断帧 1024、次高 973）；单轮 total ≈ 10,116–10,127（prompt 9,148 恒定 + completion 968–979），B1 = 13,524；中位延迟 ≈ 5.1–5.5 s，B1 = 20.26 s（含一次 9.4 s 离群）。两轮结果逐项吻合（同 temp0）。

## 4. 逐图 B1 vs B1c 对比

| 图 | B1（task-38） | B1c | 变化 |
| --- | --- | --- | --- |
| `flammable_near_heat_02` | stop/823 tok，parse ok；`flammable_near_heat=candidate`，7/7 | stop/272 tok，3 件带 ev+conf 的对象，`flammable_near_heat=candidate`，7/7，无对象误报其它类 | token −65%，事实略简（无 bbox），结论一致 |
| `reagent_management_01` | **length 截断/1024 tok/4981 字符 → parse 失败，该类零可评估样本** | **stop/277 tok，`reagent_management=candidate`，7/7** | **从不可解析→稳定可解析**；但对象薄（见 §5） |
| `confuse_03` | stop/624 tok，7/7 全 checked_not_found，无误报 | stop/213 tok，7/7 全 checked_not_found，无误报 | token −66%，同样修掉 A 臂误报 |
| `confuse_02` | stop/973 tok（距上限仅 51，险截断），7/7 全 cn | stop/206 tok，7/7 全 cn，无误报 | 脱离临界区，token −79% |

## 5. schema 合规细账（B1c，两轮一致）

- **达成**：`state_offlist=0`、`region_offlist=0`、`category_offlist=0`、`conf_offanchor=0`、`dangling_object_ids=0`、`conclusion_field_leak=0`、`cls_total=28`（4 帧 × 7 类，**缺类 0 / 多类 0**）、`inv 均 ≤12`、无 `empty_inv_but_cn`。三态覆盖、类别齐全、对象引用完整、无结论字段泄漏——与 B1 同等可靠。
- **唯一成规模违规：`ev_missing=8`**（reagent 帧 5 + confuse_02 帧 3）。语义：这些对象给了 `flags:"liq"` 却没写 `ev` 依据，违反 S「flags/label 给出必须有非空 ev」——**与 task-38 B1 的 `value_without_basis=19` 是同一类"证据绑定"没守住的毛病，压缩没修掉它**。
- **reagent 帧的对象薄化（关键观察）**：模型把 3 个空白试剂瓶扩成 5 个 `glassware/container + flags:liq` 对象，但 **`label` 全缺（该图正题是"标签不可读"却没记 label）、无 `ev`、无 `conf`、`candidate_objects` 未附 `:oX` 绑定**。即 class 级三态正确，但对象级证据链在这张最难图上明显退化。

## 6. 关键发现与风险

1. **截断是真解决了**：把输出形态从"逐键缩进 + 每件四属性嵌套 + 数组式 class_checks"压成"单行 + flags 串 + dict 式三态"，典型图补全 token 从 ~800–1024 降到 ~210–280，离 1024 上限余量 >700；reagent 三轮必截断的问题在 B1c 下两轮都 `stop`。
2. **余量是"删字段"换来的，不是"写得更快"**：B1c 丢掉了 bbox/PPE/in_storage/逐属性 basis。若下游规则或复核依赖对象定位框或 PPE 结构，B1c **不能直接替换 B1**，只能当"轻量协议层"。
3. **证据约束仍是软肋**：`ev_missing` 提示词单改不牢（B1 也没守住），需**解析侧兜底**（无 ev 的对象其 flags/label 降级为 conf≤0.5 或丢弃）而非只靠措辞。
4. **正常对照零误报可复现**：两张 confusable normal 两轮都全 `checked_not_found`（显式"查过没有"而非沉默），延续了 task-38 发现的 B1 相对 A 的方向性优势。

## 7. 局限（必须照读）

- **4 张合成图 = pilot，非准确率**：正例 2 / 正常 2，参考标签是文生图自标非人工金标；表内命中/误报一律 informational，不能换算 recall/FPR。
- **raw 单发 ≠ 生产链路**：未接 emitter（facts→规则/仲裁重入），无法回答"紧凑结构进端到端会不会更好"；只回答"模型能否稳定吐这个结构 + 能否进 1024"。
- 未跑 dev/blind_v1、未改 config/src、未提交 git、未做解析失败二次重试。
- 定档产物 JSON 的 `http` 计数只含最后一次 2 轮进程（8），会话真实累计 12（见 §3）。
- 脚本首版曾把最终 JSON 误写到 `reports/`，已修正为 `reports/fusion/` 并搬迁产物、无重复 API 调用。

## 8. 建议（是否扩大）

1. **可扩，但先定"是否需要 bbox/PPE"**：若下游要定位框 → 不建议用纯 B1c 替换 B1，而是 B1c+ 在候选绑定对象上**回补一个紧凑 `bb:"x1,y1,x2,y2"`**（只给 candidate 关联对象），我们尚有 ~700 token 余量；若下游只需三态 → B1c 形态更省更快，值得推进。
2. **解析侧加证据兜底**：无 `ev` 的 flags/label 降级或丢弃并计数，别指望提示词单独守住 `ev_missing`。
3. **再压一轮非必需**：目标（1024 内 4/4）已达成，下一步价值在"信息量回补 vs 全量截断率"，不在继续压短。
4. **扩 synth 全量前先补 reagent/dev 正例**：本 pilot reagent 虽可解析但事实薄，建议补 ≥2 张该正例并验对象级证据完整度，再跑 `data/synth` 47 张（B1c 现口径约 10k×12 ≈ 12 万 token/全量单轮，2 路并发 ~5–8 分钟，429 风险低于 B1）。
5. 顺带把 task-38 提的 `finish_reason=length` 显式判协议失败（`facts-truncation-guard`）落实——即便 B1c 不再截断，真实密集图仍可能触顶。

## 9. 脱敏与凭据

- 全程未打印、未落盘 API Key：`backend_masked` 由 `public_llm_settings()` 产出（`api_key` 恒为 `********`，只留 model/base_url/image_format/has_api_key），脚本自身不读 `.env`。
- 请求体 base64 图片未写入任何产物；`work/raw_responses.json` 只存模型文本与解析结果；`work/http_log.json` 已剔除 content 字段。
- 图片与标签均为文生图合成样本（`synth_manifest` 自述非真实拍摄），不含真实人员信息。
