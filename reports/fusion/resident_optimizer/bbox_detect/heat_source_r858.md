# 热源框 r858：r857 两个 FP 候选的人工目检 + prompt v3 试探（pilot15 探索 / 56 诊断）

> 接 `heat_source_r857.md`。**全部为探索/诊断，不是验收。** 56 的 heat GT 只有 4 框（r786 Kimi container 预标里顺带的，AI，未用户确认）。
> 本轮 2 件小事：(1) 用人眼（harness read_image）看 r857 在 56 上的 2 个"FP" 预测是不是真热源；(2) 写 prompt v3（拆分 hot plate 与上方的 mantle/bath、更紧的装置边界、三脚架组件）在 pilot15 与 56 上各跑一遍。

## 0. 结论（先看）

- **目检：r786 的 56 heat GT 确实不全**。`commons_308` 左下台上有一个清晰的 Bunsen burner（r857 v2 box [70,480,190,580] 正好压在那）；`commons_321` 台面右侧白色方盒设备（面板标 1010，外观像 stirrer/hot-plate 底座；是否"热源"需人判）。→ r857 的 "FP" 至少 1 个、可能 2 个是真热源；**56 的 heat AP/FP 不可直接用**。
- **prompt v3（pilot15，探索性）**：AP50 **.7866**（TP 19/23，25 框，R .826，P@full .76）vs v2 **.7783**（18/23，21 框）→ 只 +0.83pp、FP 从 3 变 6：算平手。v3 把 extheat_013 的 3 个装置拆对（3/3），但把 extheat_015（两块热板，IoU .386/.333）、risk_022（三脚架，.346）弄丢。仍远低于历史的 95.65%（agent 多轮 v2+v1 融合，非同一协议）。
- **prompt v3（expand56，诊断）**：AP50 **1.0000**，**TP 4/4**，5 框（4 GT + commons_308 burner）。但这 **不是干净结果**：v3 是在看过 pilot15 与 56 的 v2 失败之后写的 → in-sample；且 4 个 IoU 仅 **.578 / .633 / .611 / .613**（踩着 .5 门槛过），换一次采样就可能掉；4 个 GT 也毫无统计力。**不能叫"热源达标/100%"**。
- 热源仍不可用于验收：GT 要重标（≥ commons_308 的 burner 该有框；commons_321 待定），当前单遍 prompt 在 pilot15 只到 ~.79，历史 .9565 是 agent 多轮标注的融合数。

## 1. 目检记录（read_image，原图）

| 图 | r857 v2 预测 | 目检看到什么 | 判读 |
|---|---|---|---|
| commons_308 (500×667) | bunsen_burner [70,480,190,580] 0.72 | 左下台上、支架旁有一个 Bunsen burner（金属管+底座），清晰可见 | **真热源、GT 漏标**（r786 该图只有 3 个 container） |
| commons_321 (实为 PNG，500×303) | hot_plate [333,230,400,285] 0.72 | 通风柜台面右侧白色方盒设备、黑色面板标 1010（像磁力搅拌/加热板底座）；无可见火焰 | 疑似 hot plate/stirrer；是否算 heat_source 需人定 |

- commons_321 的源文件 extension=`.jpg` 但 bytes 是 PNG（read_image 拒读）；本轮转换为 `view_commons_321_r858.png` 仅用于目检。**这是数据格式 defect，不影响既有模型（PIL 能读），但任何用扩展名判格式的流程会踩。**
- 结论：56 的 heat GT 不是"4 个真的热源都没有漏"——至少 commons_308 漏了。heat 的 AP、FP 计数都依赖这份不完整 GT。

## 2. prompt v3 改动与结果

v3 相对 v2 的新增约束：
- hot plate/stirrer 只框底座到加热面，**不要把上面的 flask/玻璃浴/mantle 一起框**；
- mantle/bath 坐在 hot plate 上 → **拆成两个框**（下：hot plate 底座；上：mantle/bath 碗体）；
- 三脚架+石棉网+burner 作为一个框，底到三脚架脚；
- 火焰尖 / 罐边 / 装置边要更紧；典型装置高度 5–45% 图高。

| 运行 | AP50 | TP/GT | preds | recall | P@full | 备注 |
|---|---:|---:|---:|---:|---:|---|
| pilot15 v2（上轮） | .7783 | 18/23 | 21 | .783 | .857 | — |
| pilot15 v3 | .7866 | 19/23 | 25 | .826 | .760 | 只 +0.83pp；新丢 extheat_015×2、risk_022；补回 extheat_013（3/3） |
| expand56 v2（上轮） | .5000 | 2/4 | 6 | .500 | .333 | — |
| expand56 v3 | 1.0000 | 4/4 | 5 | 1.000 | .800 | **in-sample（v3 看过 56 的 v2 结果才写）**；IoU 只 .578–.633 |

v3 在 56 上的 5 个预测：risk_074 [100,250,200,320] hot_plate 0.72（GT IoU .578）；commons_115 [240,300,350,360] heating_mantle 0.78（.633）；commons_331 [320,55,370,270] bunsen 0.95（.611）；commons_177 [240,48,280,108] alcohol_lamp 0.95（.613）；commons_308 [70,480,150,550] bunsen 0.72（无 GT，疑似漏标）。

## 3. 用量

| run | calls | prompt tokens | completion tokens | dt mean / max | wall |
|---|---:|---:|---:|---:|---:|
| pilot15 v3 | 15 | 12,695 | 1,054 | 2.81s / 4.7s | 6.7s |
| expand56 v3 | 56 | 41,470 | 532 | 1.7s / 3.0s | 13.2s |

全部成功（15/15、56/56 可解析），无 429/5xx。

## 4. 下一步（热源线）

1. **GT 先重标**：56 的 heat GT 只有 4 框且至少漏 commons_308；commons_321 待判。heat 的 AP 没有可信参照之前，不写入任何验收/主表。
2. 单遍 prompt 在 pilot15 的上限似乎 ~.79（v2/v3 都在那），想接近历史 95.65% 需要复现 agent 多轮（v1/v2 两遍）协议，或做「热源候选→复检」两阶段。
3. 不进融合、不改默认（本轮只读+写 bbox_detect）。

## 5. 产物

- `heat_source_r857.md`（上一轮，v1/v2 数字）、`heat_source_r858.md`（本文件）。
- `heat_vlm_r857.py` 新增 `--variant v3` → `heat_pilot15_preds_r857_v3.json`、`heat_56_preds_r857_v3.json` 及 raw jsonl。
- `heat_eval_r857.py` 更新：`heat_eval_r857.json` 现含 v1/v2/v3 五组 overall + 逐 GT best IoU。
- `view_commons_321_r858.png`（目检用，源图实为 PNG 的转换副本）。
