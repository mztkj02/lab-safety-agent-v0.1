# r861 预注册 — prompt v4 / 整图 2× 放大 / 同 prompt 多次投票（56 张 bbox 诊断）

- 时间：2026-12-21（Asia/Shanghai），**在任何 v4 预测/分数产生之前冻结**。
- 任务：`bbox-prompt-v4-r861`，56 张 container bbox 提准最后一轮；只写 `reports/fusion/resident_optimizer/bbox_detect/promptv4_r861/` 与 `promptv4_r861.md`。不 commit、不改默认、不碰主线。
- 性质：56 的 GT 是 `reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json` 的 439 个 container **AI 预标（Kimi，非 gold、非人画）**；56 已被多轮调参用过 → 本轮全部数字只叫 **in-sample 诊断/探索性**，不是盲测、不是验收。

## 1. 冻结内容

| 项 | 值 |
|---|---|
| 模型 / 端点 | `deepseek/deepseek-v4.1-flash` @ `https://api.commandcode.ai/provider/v1/chat/completions`（CommandCode 直连） |
| 解码 | `reasoning_effort="off"`；`temperature=0`（主变体）；`max_tokens=4096`（若截断/解析失败重试时 6144） |
| Prompt | `prompt_v4.md` 代码块逐字；模板 sha256 = `5c5333fd002a946b223af0ce7e4cd952088d210c803fd1b426eed5e02ade372c`（2811 chars，448 words）。写 v4 措辞前**没有跑过 v4**；未用 GT 分数/命中情况改词；只参考了 v3 输出 schema 与 lead 的四点要求。 |
| 输出 schema | `{"boxes":[{"label":"container","xyxy":[x1,y1,x2,y2],"confidence":0.9}]}`（只此一个 schema；无 desc/type 以控输出长度） |
| 评测 | 与 r800/r844 完全同口径：class-agnostic container，conf 降序贪心匹配（IoU≥0.5），all-point 插值 AP50；GT=439 框；预测框 clip 到原图 `[0,W]×[0,H]`；不设 conf 阈值。`eval_lib.py` 复现基线 `.4674` / 外扩+3px `.4852`（已验证）。 |
| 坐标 | 返回坐标在**送图**像素空间；按 `orig_w/sent_w`, `orig_h/sent_h` 线性映射后 round 到原图像素 |

## 2. 变体（先 pilot12，再全 56）

| tag | 变体 | resize | temp | 目的 |
|---|---|---|---|---|
| `v4_orig` | v4 prompt 单次 | 整图 thumbnail，长边 ≤1024（与旧管线同） | 0 | 只换 prompt：v4 vs v3 |
| `v4_up2x` | v4 prompt 单次 + 整图放大 | 长边 = `max(1024, min(2048, 2×L))`，LANCZOS，JPEG q90（小图约 2×；>1024 的封顶 2048；最小 1024） | 0 | prompt v4 + 放大 |
| `v4_t03_1`, `v4_t03_2` | 同 v4 prompt 温度 0.3 另采 2 次 | 在单次最优的 resize 模式上（pilot 后定） | 0.3 | 与 temp0 那次共同做 WBF 投票 |
| WBF | 3 票 WBF（temp0 + t03_1 + t03_2） | 同上 | — | 投票是否优于单次 |

- **Pilot12**（`--only`，先于全量；选样只按图像尺寸/既有 GT 密度分层，不看 v4 结果）：`risk_044, risk_068, commons_072, commons_245, commons_099, commons_108, commons_335, risk_111, commons_293, extkimi_010, epaextra_011, labshield_164_head`。
- pilot 看：解析/截断/429 成功率、每图框数/时延、pilot12 AP vs v3 同 12 张 AP。若 pilot 明确崩坏（如解析失败率高、AP 远低于 v3）→ 只跑完必要的全量数字并如实报，不做投票；若正常 → 全 56 跑 `v4_orig` 与 `v4_up2x`。
- 投票：仅当全量里至少一个单次变体 ≥ v3 单次（AP .3366 / TP180）且不差于基线时，在**该 resize 模式**上补 `v4_t03_1`, `v4_t03_2` 两遍（2×56=112 calls）；否则不投，或只做小样本可行性说明。
- 额外诊断（不用于选 prompt）：对 v4 预测扫外扩 e=0..5px（与基线 +3 的 `.4852` 对照）；与基线/ v3 的 oracle 覆盖（并集上限）仅作机制参考。
- WBF 主参数：IoU 聚类阈值 0.55、score 加权坐标平均、fused conf = mean(score) × min(n_models, cluster_size)/n_models（标准 WBF）；另报 iou∈{.45,.5,.55,.6} 敏感性（同一批 56，仅诊断）。
- 成本：预计 `v4_orig` 56 + `v4_up2x` 56 + 投票 112 = 224 calls；pilot 的 24 calls 计入全量（同一 tag 续跑，不重跑）。
- 判读：任何 v4 变体 AP 超 `.4852` 才叫「超外扩基线」；同时报 TP 与是否只是 dense4 的集中效应（附 52 clean 对照）。
