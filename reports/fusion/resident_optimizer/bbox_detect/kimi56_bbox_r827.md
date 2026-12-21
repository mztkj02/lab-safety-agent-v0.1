# Kimi K3.1 Pro 容器框 · expand56 续跑与评测（r827，2026-12-21 08:06 CST）

> 本轮只做一件事：把被打断的 56 张 Kimi 容器标注续上并评测。**诊断，不是验收；56 已参与过融合调参 → 也不是盲测。**
> GT = `merged_boxes_r786`（56 图 / 439 container，Kimi AI 预标，**未用户确认，非 gold**）。

## 0. 结论（先看）

- 续跑后 Kimi 容器框覆盖 **54/56 张（690 框，覆盖 337/439 = 76.8% 的 GT 框）**；缺 **risk_111、commons_293**（两张最密的图，21+81 = 102 个 GT 框）——Kimi Code 5h 额度在 504 重试后耗尽（429）。
- 在这 54 张（同一批 GT）上：**Kimi-only AP50 0.4010**（TP 201/337，R 0.596，preds 690）≈ v3 的 **0.4043**（TP 157/337，R 0.466，preds 381）。**Kimi 召回高 13pp，但精确率只有 v3 的七成**（P@full 0.291 vs 0.412）。
- **v3 + Kimi（低权重，IoU≥.5 去重追加）**：w=0.3 → **0.4449**（+4.1pp），w=0.5 → **0.4486**（最好，+4.4pp），TP 157→199；w=1.0 → 0.2410（崩）。权重仍是 r813 的候选值，**没有在 56 上搜**。
- 参照 r826 的 56 张调参最优 `best_preds_r826`（同 54 张）：0.5207（TP 230）；+Kimi w=0.3 → **0.5231**（TP 237，仅 +0.24pp），w=0.5 → 0.5187。→ Kimi 对已经很强的多源融合几乎无增量。
- **pilot15 的 Kimi-only 0.6497 / R 0.803 没有在 56 上站住**（这里 0.4010 / R 0.596）：pilot15 偏乐观，再次确认。
- 若把缺的 2 张按“全漏（空预测）”记入 56 张：Kimi 0.3079 / v3 0.3366 / v3+Kimi(w.5) 0.3645 —— 这是**下界**，不是估计。

## 1. 做了什么

1. 读已有半成品 `kimi56_part{1,2,4}.json`：12 张（risk_044, risk_052, risk_057, risk_068, commons_115, commons_308, commons_331, commons_334, extkimi_004/005/009/010），**原样保留**。
2. 新脚本 `kimi56_finish_r827.py`：直连 Kimi Code API `https://api.kimi.com/coding/v1/chat/completions`，`model=k3.1-pro`，固定通用容器 prompt，整图单次调用（≤1344px 原尺寸发送；>1344 的缩到 1344 再按比例映回原图像素）。**只给图 + 固定 prompt，不看 GT、不看已有预测、不逐图提示**；每完成一张原子重写 `kimi56_rest_r827.json`，raw 记录追加到 `kimi56_rest_r827_raw.jsonl`。
3. 跑批：6 workers → 43 张里 37 成功、6 张 HTTP 504（网关 ~300s 超时）；重试 6 张 → 3 成功（commons_177、epa_big_piney_mercury_spill、commons_095）；再重试 3 张 → commons_355 成功，risk_111 与 commons_293 第三次仍 504；之后 Kimi 探针返回 **429 5h 额度用尽**，停止。
4. `eval_kimi56_r827.py`：ap50/贪心 IoU≥.5 匹配沿用 `scripts/eval_vlm_bbox_expand56_r800.py` 逻辑（全点插值 AP）；输出 `kimi56_eval_r827.json`、合并的 `kimi56_all_r827.json`（54 张）。

### 用量/耗时（resumed 42 张成功调用）

| 项 | 数值 |
|---|---:|
| 成功样本 | 42 |
| prompt tokens 合计 | 40,797 |
| completion tokens 合计 | 245,850（其中 reasoning 227,019） |
| 墙钟/张（成功） | 均值 146.2s，最短 3.7s，最长 299.4s |
| HTTP 504 失败（~300.3s 网关超时） | 11 次（涉 6 张；重试后 4 张救回） |
| 仍 504 ×3 后遇 429 | risk_111、commons_293 |

> 观察：Kimi 的 reasoning token 占总 completion 的 92%，是 504 的直接原因；个别图 13k completion tokens。

## 2. 54 张可用集（337 container GT）

| 方案 | AP50 | TP/337 | R | preds | P@full |
|---|---:|---:|---:|---:|---:|
| Kimi-only | 0.4010 | 201 | 0.5964 | 690 | 0.2913 |
| v3-only（DeepSeek 容器专项，同 54 张） | 0.4043 | 157 | 0.4659 | 381 | 0.4121 |
| v3 + Kimi w=0.3 | 0.4449 | 199 | 0.5905 | 869 | 0.2290 |
| v3 + Kimi w=0.5 | **0.4486** | 199 | 0.5905 | 869 | 0.2290 |
| v3 + Kimi w=0.7 | 0.4454 | 199 | 0.5905 | 869 | 0.2290 |
| v3 + Kimi w=1.0 | 0.2410 | 199 | 0.5905 | 869 | 0.2290 |
| r826 best（参照；56 上调参） | 0.5207 | 230 | 0.6825 | 2956 | 0.0778 |
| r826 best + Kimi w=0.3 | 0.5231 | 237 | 0.7033 | 3231 | 0.0734 |
| r826 best + Kimi w=0.5 | 0.5187 | 237 | 0.7033 | 3231 | 0.0734 |

说明：`v3 + Kimi` 追加规则同 r813：Kimi 框前景 conf 乘 w；与已保留框 IoU≥.5 则丢。v3 预测来自 `reports/fusion/vlm_bbox_expand56_r800/v3_part*.json`（56 张都有）。

## 3. 子集 / 稳健性

| 子集 | n | GT 框 | Kimi-only | v3-only | v3+Kimi w0.5 |
|---|---:|---:|---:|---:|---:|
| 全部可用 | 54 | 337 | 0.4010 | 0.4043 | 0.4486 |
| 去 GT 审计 major4（commons_245/095/164，commons_293 本缺） | 51 | 263 | **0.5551**（TP190，R .722） | 0.4969（TP149） | **0.5653**（TP186） |
| 再去 minor3（risk_057/commons_356，risk_111 本缺） | 49 | 213 | 0.5672 | 0.5250 | 0.5953 |
| 原半成品 12 张（早先的标注） | 12 | 59 | 0.6096 | 0.5177 | 0.5675 |
| 本轮 API 续跑 42 张 | 42 | 278 | 0.3642 | 0.3732 | 0.4162 |

- 去 major4 后 Kimi 反超 v3 约 +5.8pp：**Kimi 的价值主要在 GT 更可信的中等/较干净图**；dense 图里大量框与 GT 对不上，拉低 AP。
- 原 12 张（0.6096）vs 续跑 42 张（0.3642）差距很大，但**图不同**（12 张含 commons_245、risk_057 等），不是同图对照，不能归因于标注方式。仅记录。
- 缺的两张（risk_111/commons_293）都在 major4/minor3 之列，且以 Kimi 在 dense 图上的表现推断对 Kimi 不利；**不能把 54 张结果外推到 56**。所以上面下界：Kimi 0.3079 / v3 0.3366 / v3+Kimi .5 0.3645。

## 4. 逐图现象（w=0.3 相对 v3 的 TP 变化）

- 增：risk_057 +7（25→32）、commons_321 +4（5→9）、commons_355 +4（0→4）、commons_095 +4（4→8）、commons_099 +2、commons_109 +2、commons_345 +2、commons_356 +2、commons_167 +2、epa_chemicals +2、labshield_164_head +2、labshield_055_head +2；其余小幅。TP 净增 42（157→199）。
- 但**并非逐图单调**：Kimi 追加框若与 v3 框 IoU≥.5 会被丢，所以 commons_353 union 只有 1 TP（Kimi-only 6）、commons_167 union 2（Kimi 3）、commons_356 union 4（Kimi 5）、commons_334 union 1（Kimi 2）。去重后 Kimi 只能补 v3 的空隙。
- 单看 Kimi 强项：labshield_055_head 19/23（v3 15/23）、commons_321 8/15（v3 5/17）、commons_353 6/19（v3 1/11）、commons_095 6/64（v3 4/41）。
- Kimi 过框/低精确率：**commons_245 225 框对 39 GT → 2 TP**（v3 8 框 2 TP）；commons_095 64 框 → 6 TP；commons_177 17 框对 1 GT → 1 TP；risk_136 6 框对 0 GT；epaextra_002 6 框对 0 GT；extkimi_004 6 框对 0 GT；commons_356 14 框 → 5 TP；commons_099 7 框 → 4 TP。
- Kimi 漏/错定位：risk_104 0/6（v3 4/7）、commons_141 0/13（v3 1/3）、commons_100 1/8（v3 1/1）、commons_324 1/6。

## 5. 顺带：r827 的 2 次 zoom 探针（pilot15，探索性）

- 在 commons_092 的两支试管小框上做 3× 放大裁切 + latest DS（`zoom_probe_r827.py/.json`，2 次调用各 1.6s/2.5s）。
- 左筐裁切只给了 3 个宽框（把相邻试管两两并了），右筐裁切给了 8 支管（GT 该处 5 支）→ **单框放大裁切既会并箱也会过报，未形成可用方法**；本轮不采用，未在 56 上跑。

## 6. 限制与下一步

- **限制**：GT 是 AI 预标且未确认；56 已被 r826 等多轮融合调参用过 → 只能叫「扩展56 诊断」；54/56 覆盖；w 只有 r813 的先验候选，未在 56 搜索；单次整图调用，无多票。
- **下一步（按性价比）**：
  1. Kimi 5h 额度恢复后直接重跑 `kimi56_finish_r827.py --only risk_111,commons_293 --workers 2 --max-tokens 64000`，补齐 56；
  2. 对 dense 图（commons_245 类）做**输出约束**（例如“每张最多 N 框 / 只框清晰可辨的”）或分块 + 去重，压 Kimi 的过框；这是它 AP 上不去的主因；
  3. 在全新独立确认集（fresh60，若已产出）预注册 w=0.3/0.5 复验，不在 56 继续挑权重；
  4. r826 best + Kimi 几乎无增益（.5207→.5231），**不建议把 Kimi 接默认融合**，除非新集显示增益。

## 7. 产物（全在本目录）

| 文件 | 内容 |
|---|---|
| `kimi56_finish_r827.py` | 续跑/补标脚本（增量原子写、链式原始响应） |
| `kimi56_rest_r827.json` | 54 张合并容器框（原 12 + 新 42；`complete_56=false`, `missing`） |
| `kimi56_rest_r827_raw.jsonl` | 全部原始响应/用量/错误（53 条，含 504/重试） |
| `kimi56_finish_r827*.log` | 三次跑批日志 |
| `eval_kimi56_r827.py` · `kimi56_eval_r827.json` | 评测脚本与全量指标（含 per_sample、subsets） |
| `kimi56_all_r827.json` | 54 张纯标注合并文件（给后续融调用） |
| `zoom_probe_r827.py/.json` | 2 次 zoom 探针（未采用） |
| `kimi_terse_probe_r827.json` | 空数组：额度已在探针前 429 |
