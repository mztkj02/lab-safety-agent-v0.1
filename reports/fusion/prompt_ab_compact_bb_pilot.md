# 紧凑 B1d（B1c + 归一化 bbox 回补）pilot 报告（task-40）

生成：2026-12-19 04:40 Asia/Shanghai · 分支 `1218noon` · 运行期 HEAD `9633329`
产物：本文 + `reports/fusion/prompt_ab_compact_bb_pilot.json`（逐调用明细）+ `reports/fusion/prompt_ab_compact_bb_pilot_work/`
脚本：`scripts/prompt_ab_compact_bb_pilot.py`（复制自 task-39 `prompt_ab_compact_pilot.py`，仅提示词加 bb + 校验加 bb 覆盖/合法）
对照基线：task-39 B1c（无 bbox）读自 `reports/fusion/prompt_ab_compact_pilot.json`

## 0. 一句话结论

在 task-39 B1c 压缩形态上，**给每个 inventory 对象回补紧凑归一化 `bb:[x1,y1,x2,y2]` 后，4/4 可解析与零截断完全保持**：两轮各 `parse_ok 4/4`、`strict_json 4/4`、`finish_reason=length=0`，此前峰值仅 277 的帧现在因加框升到 **397 token（仍距 1024 上限余量 ~627）**；**bb 覆盖率 13/13=100%、合法率 13/13=100%**（0≤x1<x2≤1、0≤y1<y2≤1 全过），且框位与九宫格 region 自洽、无退化零框。三态 7/7、正例 2/2、正常对照 0/2 误报均未受影响。**结论：bbox 回补几乎零风险可加**（唯一副作用是密集图 completion +~43%、单轮 total +6%、延迟 +~1.5 s）；但 task-39 遗留的**证据绑定软肋没解决**（`ev_missing` 反从 8 升到 12）——bb 让对象更可定位，却没让对象更有据。

## 1. 口径与硬约束

完全继承 task-39：raw `chat/completions` 单发、**不发 `max_tokens`**（服务端默认 1024 上限）、`glm-4v-flash` @ `open.bigmodel.cn/api/paas/v4`、`temperature=0`、`image_format=base64`、`response_format=json_object`、超时 90 s；仅原 4 张合成图；参考标签 `synth_manifest` 自标（非金标，命中/误报 informational）；未改 config/`src/`、未跑 dev/blind_v1、未提交 git、未打印/落盘 API Key、base64 不落盘；未做解析失败二次重试。每逻辑调用 1 次尝试，仅 HTTP400 降级 `response_format` 再发一次另计（本次未触发）。

## 2. B1d 相对 B1c 的唯一改动

提示词从 1762 → **1900 字符**（+138），仅在 inv 对象定义里加：
> `"bb":[x1,y1,x2,y2] 归一化0~1相对坐标,左上(x1,y1)右下(x2,y2),满足0≤x1<x2≤1且0≤y1<y2≤1,能定位就给、看不清位置就省略该键` + 示例对象带 bb + 输出要求「bb 写成数组数字,坐标 0~1 两位小数即可」。

其余压缩全部保持：单行无缩进 JSON、inventory≤12、flags 只列真项、label 短枚举缺省即未知、每对象 ≤40 字 `ev`、class_checks 7 类 dict 三态映射、`inv 空 → cls 必须 unable_to_check`、禁结论字段/围栏。**脚本侧新增校验**：逐对象 `bb` 是否出现（覆盖率）、是否合法（`_bb_ok`：4 个数字、`0≤x1<x2≤1`、`0≤y1<y2≤1`）。

## 3. 真实 HTTP / token / 延迟账

定档进程 = **2 轮 × 4 图 = 8 逻辑调用 = 8 HTTP，全 200、0×429、0 次 response_format 降级**（≤16 预算，另跑 dry 不耗 HTTP）。task-40 全程实际 API 命中 = 8。

| 图 | manifest 参考 | inv 件数 | bb 覆盖 | bb 合法 | B1c ct | **B1d ct** | B1d 输出字符 | 延迟 ms(r1/r2) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `flammable_near_heat_02` | 正例 | 3 | 3/3 | 3/3 | 272 | **277** | 588/604 | 7345/5xxx |
| `reagent_management_01` | 正例（B1 必截断） | 5 | 5/5 | 5/5 | 277 | **397** | 783/785 | 6907/5xxx |
| `confuse_03` | normal | 2 | 2/2 | 2/2 | 213 | **210** | 477/480 | ~5.5k |
| `confuse_02` | normal（B1 险截断） | 3 | 3/3 | 3/3 | 206 | **277/279** | 585/587 | ~4.5k |

（ct = completion tokens。r1/r2 差异为 temp0 下的微抖动，趋势一致。）汇总：单轮 total ≈ **10,721–10,723**（B1c 10,116，+6%）；completion 峰值 **397**（B1c 277，reagent 帧加 5 个 bb 数组 +120 token）；中位延迟 r1 6.9 s / r2 6.5 s（B1c 5.1 s，+~1.5 s）。

## 4. B1c vs B1d 关键指标对照

| 指标 | B1c（task-39，无 bb） | **B1d（加 bb）** | 变化 |
| --- | --- | --- | --- |
| parse_ok | 4/4（两轮） | **4/4（两轮）** | 持平 |
| strict_json | 4/4 | **4/4** | 持平 |
| 截断 `finish_reason=length` | 0 | **0** | 持平 |
| completion 峰值 | 277 | **397** | +120（仍在 1024 内，余量 627） |
| class_checks 7/7 全帧 | 是 | **是** | 持平 |
| 正例命中 / 对照误报 | 2/2 · 0/2 | **2/2 · 0/2** | 持平 |
| bbox 覆盖 / 合法 | —（已删） | **13/13 · 100%/100%** | 新增，全达标 |
| 单轮 total token | 10,116 | 10,721 | +6% |
| 中位延迟 | 5.1 s | 6.5–6.9 s | +~1.5 s |
| `ev_missing`（证据绑定软肋） | 8 | **12** | **未修，反升** |

## 5. schema 合规细账（B1d，两轮一致）

- **达成**：`bb_illegal=0`、`bb_missing=0`（13 对象全带合法框）、`state_offlist=0`、`region_offlist=0`、`category_offlist=0`、`conf_offanchor=0`、`dangling_object_ids=0`、`conclusion_field_leak=0`、`cls_total=28`（4×7，缺类/多类 0）、`inv≤12`、无 `empty_inv_but_cn`、无围栏、无注入。
- **bb 质量（抽查 raw）**：框位与 region 自洽且非退化——reagent `o1 bottom_left[0.05,0.6,0.15,0.8]`、`o3 bottom_right[0.7,0.5,0.85,0.7]`、`o4 bottom_right[0.9,0.6,0.95,0.8]`；flammable `o2 center[0.45,0.6,0.55,0.85]`；坐标两位小数、x2>x1、y2>y1 全过。模型确实「定位」而非乱填。
- **仍未修：`ev_missing=12`**。模型对 `flags:"liq"`/`"heat"` 的对象普遍不写 `ev`、`conf`、`label`（reagent 5 件全裸 `flags:liq` 无任何依据/置信、即便该图正题是「标签不可读」也没记 `label`）。bb 只解决「在哪」，没解决「凭什么」。这是 B1/B1c 一脉相承的证据绑定软肋，**需解析侧兜底**（无 `ev` 的 flags 降级 conf≤0.5 或丢弃并计数），提示词单改守不住。

## 6. 关键发现

1. **bbox 回补是「近乎免费」的功能恢复**：把 task-39 主动删掉的定位框加回来，代价只是密集图 +120 completion token、+6% total、+1.5 s，且 **100% 合法、100% 覆盖、无截断**——即「紧凑可解析」与「带定位」在这个模型/上限下**并不互斥**，B1c 报告 §8.1 担心的「下游要 bbox 就没法用 B1c」被实测否定。
2. **安全余量仍大**：最密图（5 对象带框）397 token，离 1024 还有 627；按此斜率，约 12 对象带框仍在安全区（但真实密集图对象更多，须结合 `facts-truncation-guard` 兜底，不能假设永不过顶）。
3. **软肋定位更清楚**：加 bb 不恶化协议合规，但把「对象薄」暴露得更明显——模型会画框却不写证据。下一步价值在「回补证据纪律」而非继续压形态。

## 7. 局限（必须照读）

- **4 张合成图 = pilot，非准确率**：正例 2 / 正常 2，参考标签文生图自标非人工金标；命中/误报 informational，不能换算 recall/FPR/定位 IoU。
- **bb 只验「模型愿不愿意吐合法框」，没验「框准不准」**：本 pilot 无金标 bbox，100% 合法是格式合规，**不等于定位精度**（真实 IoU 需人工/标注帧另测）。抽查 region-框自洽是积极信号，非精度证据。
- raw 单发 ≠ 生产链路：未接 emitter、未做二次重试、未跑 dev/blind_v1、未改 config/src、未提交 git。
- 脚本首版一处 `bb_present` 冗余表达式已清理为简单计数；产物 JSON 的 `http` 计数即本定档进程（8 次尝试）。

## 8. 建议（是否扩大 / 下一步）

1. **B1d 形态可作为「带定位的紧凑 facts」候选推进**：parse_ok/截断/bb 合法三项目标全绿，值得扩到 synth 全量 47（同口径约 10.7k×12 ≈ 12.8 万 token/单轮，2 路并发 ~5–8 分钟，429 风险低于 B1/B1c 同量级）。
2. **加 bb 后先补一件事**：本 pilot 无 bbox 金标，扩量前建议挑 2–3 张人工看一眼框是否对得上对象（防「合法但偏」）。
3. **回补证据纪律**（优先于再压形态）：解析侧对无 `ev` 的 flags/label 降级或丢弃并计数；`ev_missing` 从 8→12 说明提示词措辞不够，别指望再加约束能守住。
4. **落实 `facts-truncation-guard`**：真实密集图对象 >12 时带框 completion 仍可能逼近 1024，`finish_reason=length` 必须显式判协议失败/拒答，不得让 facts 静默空→normal（需 lead 批改 src）。
5. 不建议现在动 `configs/strategy_current.json` 或合入任何臂；也不建议用本 pilot 说「bbox 精度达标」——没有金标，只证明了「合法且覆盖 100%」。

## 9. 脱敏与凭据

全程未打印、未落盘 API Key：`backend_masked` 由 `public_llm_settings()` 产出（`api_key` 恒为 `********`）。请求体 base64 图片未写入任何产物；`work/raw_responses.json` 只存模型文本与解析结果；`work/http_log.json` 已剔除 content 字段。图片与标签均为文生图合成样本，不含真实人员信息。
