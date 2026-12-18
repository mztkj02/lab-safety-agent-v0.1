# B1e（紧凑 + bb + 证据纪律）pilot 报告（task-41）

生成：2026-12-19 04:51 Asia/Shanghai · 分支 `1218noon` · 运行期 HEAD `9633329`
产物：本文 + `reports/fusion/prompt_ab_compact_bb_evidence_pilot.json`（逐调用明细）+ `..._work/`
脚本：`scripts/prompt_ab_compact_bb_evidence_pilot.py`（复制 task-40 B1d，提示词加 3 条证据纪律 + 校验加 ev 长度/裸候选/binding 合法率）
对照基线：task-40 B1d（`reports/fusion/prompt_ab_compact_bb_pilot.json`）

## 0. 一句话结论

在 task-40 B1d（紧凑 + bbox）上追加三条证据纪律后，**两个旧软肋都被修好且无截断**：`ev_missing` 从 12 → **0**（13/13 带 flags/label 的对象全部给了 ≤24 字 ev，最长 20 字），`candidate_objects` 裸候选从「全部裸」→ **bare_candidates=0、绑定合法率 100%**（每个候选都写成 `candidate_objects:oX,...` 且 id 全部命中 inv），bbox 仍 100% 覆盖/100% 合法、parse 4/4（两轮）、`finish_reason=length=0`、completion 峰值 397 → **463/555（仍在 1024 内，余量 ~469）**。**但代价是确定性回归**：强制「候选必须绑对象 + 必须写标签依据」让模型对 confusable 正常对照更主动，`synth_confuse_02`（manifest 标「试剂瓶标签朝外可读」的 normal）两轮都被判 `reagent_management=candidate_objects:o1,o2,o3` —— **正常对照误报从 0/2 升到 1/2**。B1e 证明「证据纪律可以靠提示词达成且不爆 token」，但同时暴露「越要求举证，模型越倾向凑候选」的张力，方向上提示下游需配套拒答/复核而非只看 parse_ok。

## 1. 口径与硬约束（继承 task-39/40）

raw `chat/completions` 单发、**不发 `max_tokens`**（服务端默认 1024 上限）、`glm-4v-flash`、`temperature=0`、`base64`、`json_object`、超时 90 s；仅原 4 张合成图 × 2 轮；参考标签 `synth_manifest` 自标（informational，非金标）。每逻辑调用 1 次尝试，仅 HTTP400 降级 `response_format` 再发（未触发）。未改 config/`src/`、未跑 dev/blind_v1、未提交 git、未打印/落盘 API Key、base64 不落盘、未做解析失败二次重试。

## 2. B1e 相对 B1d 的三条提示词改动（其余全保留）

提示词 1900 → **2063 字符**（+163），仅加：
1. **ev 必填**：`凡本对象给了 flags 或 label 就必须有 ev，≤24字写可见依据，不得省略不得空`（B1d 是「应给」，模型大量省略；B1e 改为硬要求）。
2. **候选必绑**：`candidate_objects:oX,oY … 判为候选却不绑 id 的裸 candidate_objects=违约`（B1d 是「可加」，模型从不用；B1e 强制）。
3. **容器整瓶框**：`容器/试剂瓶尽量框住整个可见容器含顶部标签带，别只框液面`。
保持：单行紧凑、inventory≤12、flags 短枚举、7 类 dict 三态、`inv 空 → unable_to_check`、禁结论字段/围栏。校验新增 `ev_over_len`、`bare_candidate`、`binding_legal_rate`。

## 3. 真实 HTTP / token / 延迟账

定档进程 = **2 轮 × 4 图 = 8 逻辑调用 = 8 HTTP，全 200、0×429、0 降级、0 截断**（≤12 预算；dry 不耗 HTTP；task-41 全程实际 8）。

| 图 | manifest | inv 件数 | bb 覆盖/合法 | ev 覆盖 | 候选绑定 | B1d ct | **B1e ct(r1/r2)** |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `flammable_near_heat_02` | 正例 | 3 | 3/3·3/3 | 3/3 | `flammable:o2`/`:o1,o2` | 277 | **358 / 374** |
| `reagent_management_01` | 正例 | 4/5 | 4/4·5/5 | 全带 | `reagent:o1..o4`/`:o1..o5` | 397 | **463 / 555** |
| `confuse_03` | normal | 2 | 2/2·2/2 | 全带 | 无候选（正确 cn） | 210 | **263 / 271** |
| `confuse_02` | normal | 3 | 3/3·3/3 | 全带 | **`reagent:o1,o2,o3`（误报，两轮一致）** | 277 | **368 / 368** |

汇总：单轮 total 10,721 → **11,272(r1) / 11,388(r2)**（+5–6%）；completion 峰值 397 → **555**；中位延迟 6.5 → 7.5–7.8 s（+~1 s，含一次 13.5 s 离群）。

## 4. B1d vs B1e 关键指标对照

| 指标 | B1d（task-40） | **B1e** | 变化 |
| --- | --- | --- | --- |
| parse_ok（两轮） | 4/4 · 4/4 | **4/4 · 4/4** | 持平 |
| strict_json | 4/4 | **4/4** | 持平 |
| 截断 `length` | 0 | **0** | 持平 |
| completion 峰值 | 397 | **463 / 555** | +~40–65%（仍 <1024） |
| bbox 覆盖 / 合法 | 100% / 100% | **100% / 100%** | 持平 |
| **ev_missing** | 12 | **0**（ev_coverage 1.0，均≤24字） | **修复** |
| **裸 candidate** | 3/3 全裸 | **0**（binding_legal_rate 1.0，id 全命中） | **修复** |
| class_checks 7/7 全帧 | 是 | **是** | 持平 |
| 正例命中 | 2/2 | **2/2** | 持平 |
| **正常对照误报** | **0/2** | **1/2** | **回归**（confuse_02 稳定误报） |
| 单轮 total token | 10,721 | 11,272–11,388 | +6% |
| 中位延迟 | 6.5 s | 7.5–7.8 s | +1 s |

## 5. 合规与质量细账（两轮一致）

- **协议层全绿**：`ev_over_len=0`、`bare_candidate=0`、`dangling_object_ids=0`、`state_offlist=0`、`region/category_offlist=0`、`conf_offanchor=0`、`conclusion_field_leak=0`、`cls_total=28`（4×7 缺/多类 0）、`inv≤12`、无 `empty_inv_but_cn`、无围栏、无注入；bb_illegal=0、bb_missing=0。
- **reagent 正例质量大跃升（raw 抽查）**：B1c/B1d 该帧对象是裸 `flags:"liq"` 无 label/ev/conf；B1e 变成 5 件 `container, bb=[0.1,0.4,0.25,0.75] 等整瓶框, flags:"liq", label:"illegible", ev:"透明玻璃瓶内有液体", conf:0.9`，且 `reagent_management → candidate_objects:o1..o5`。**终于记下了「标签不可读」这一该类核心事实并绑到对象**。
- **误报的成因（confuse_02，两轮同）**：模型把 量筒/密封袋/培养皿 记成 `label:"illegible"/"absent"` + ev，于是触发 `reagent_management=candidate_objects:o1,o2,o3`。即「逼它写标签依据」→ 它更积极地把带液容器判为「标签问题」。这是证据纪律的副作用，**不是 bug，是张力**。

## 6. 关键发现

1. **证据纪律可纯靠提示词达成、且不爆 token**：ev 必填 + 候选必绑让 `ev_missing`/裸候选归零，峰值仍 555<1024。说明 B1c/B1d 的「措辞不够」是真的，加强约束有效（task-39 §6.5 推测被证实，且这次没靠解析侧兜底就守住）。
2. **但「越要求举证越凑候选」是真实风险**：正常对照误报 0/2→1/2。若下游把 candidate_objects 直接当报警，B1e 会推高 FPR；若只当「待复核线索」则收益（对象级证据完整）大于成本。**这是 facts→仲裁链路必须配「候选≠结论 + 拒答/复核」的实证依据。**
3. **成本可控**：+6% token、+1 s 延迟、峰值余量 ~469，远未到必须拆次调用。但对象更多/更密的真实图，ev+bb 双必填会让 completion 继续上行，`facts-truncation-guard` 仍建议落实。

## 7. 局限（必须照读）

- **4 图 × 2 轮 = pilot，非准确率**：正例 2 / 正常 2，误报「1/2」是单帧信号（且 manifest 自标、confuse_02 图像本身含带液容器，是否真属误报存在标签口径争议），**不能换算 FPR/recall**，需 dev/blind 大样本另测。
- bb 只验「合法 + 覆盖 + 与 region 自洽」，**无 bbox 金标 → 非定位精度**；ev 只验「存在 + ≤24 字」，**未验依据是否属实**（模型可能写合理但错误的 ev）。
- raw 单发 ≠ 生产链路（无 emitter、无二次重试）；未跑 dev/blind_v1、未改 config/src、未提交 git。

## 8. 建议（下一步）

1. **B1e 形态可作为「带定位 + 带证据 + 可解析」首选 facts 提示词**推进（三项目标全绿，代价仅 1 例方向性误报）。
2. **误报必须先验再扩**：在 dev/blind 上测 B1e 相对 B1d 的 FPR 变化；若确证升高，考虑对「normal 类强制 checked_not_found 优先」或「candidate 必须 ev 命中该类的判据关键词」再加约束，或接受它、靠下游复核消化。
3. **解析侧仍留兜底**：`ev` 属实性、bbox IoU 都不能从 parse_ok 推断；扩量前人工抽查 2–3 张 ev/bb 是否名副其实。
4. **落实 `facts-truncation-guard`**：B1e 让单图 completion 更高，真实密集图更易触顶。
5. 不建议现在合入 `configs/strategy_current.json`；本 pilot 不支撑「准确率/误报率」结论，只支撑「证据纪律可达成 + 有凑候选副作用」这一方向性发现。

## 9. 脱敏与凭据

全程未打印、未落盘 API Key：`backend_masked` 由 `public_llm_settings()` 产出（`api_key` 恒为 `********`）。请求体 base64 图片未写入任何产物；`work/raw_responses.json` 只存模型文本与解析结果；`work/http_log.json` 已剔除 content 字段。图片与标签均为文生图合成样本，不含真实人员信息。
