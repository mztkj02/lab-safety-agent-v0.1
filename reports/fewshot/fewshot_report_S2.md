# 经验注入方式对照实验：经验包 vs 少样本示例

- 生成时间：2026-12-04 15:05:04
- 测试集：`dataset/eval_test.jsonl`（43 张，全部未进入经验包/示例集）
- 模型：GLM-5.3-Flash, Qwen3.8-27B
- 方式：A 零样本 / B 经验包（3699 字符）/ C 少样本（1336 字符，7 条）/ D 混合
- 并发 5，温度 0.0，总耗时 81.7s

指标：**acc** 总体正确率；**macro-F1** 六类平均（acc 会被 25/43 的 normal 掩盖）；**fpr** 正常画面被误报成风险的比例；**miss_rate** 真风险被漏成 normal 的比例。

> 噪声尺子：测试集 43 张里 normal 占 25 张，**1 张图误报 = fpr 变动 0.040，1 张图判错 = acc 变动 0.023**。差值小于这个量级的，不能当结论。

## 1. 四种方式指标对比

| 模型 | 方式 | acc | acc(严格) | macro-F1 | fpr | miss_rate | 平均耗时 | 失败 |
|---|---|---|---|---|---|---|---|---|
| GLM-5.3-Flash | A 零样本 | 0.861 | 0.861 | 0.873 | 0.200 | 0.056 | 1.65s | 0 |
| GLM-5.3-Flash | C 少样本 | 0.837 | 0.837 | 0.861 | 0.240 | 0.056 | 1.65s | 0 |
| Qwen3.8-27B | A 零样本 | 0.884 | 0.884 | 0.908 | 0.160 | 0.056 | 2.23s | 0 |
| Qwen3.8-27B | C 少样本 | 0.837 | 0.837 | 0.859 | 0.200 | 0.111 | 2.58s | 0 |

`acc(严格)` 把调用失败也算错，避免「失败一条就少一个分母」把某组抬高。

## 2. 相对零样本的变化（配对 bootstrap 95% CI）

| 模型 | 对比 | Δacc | 95% CI | Δmacro-F1 | Δfpr | Δmiss_rate | 判读 |
|---|---|---|---|---|---|---|---|
| GLM-5.3-Flash | C 少样本 − A | -0.023 | [-0.093, +0.046] | -0.011 | +0.040 | +0.000 | — 略差但未达显著（CI 跨 0） |
| Qwen3.8-27B | C 少样本 − A | -0.046 | [-0.116, +0.000] | -0.049 | +0.040 | +0.056 | — 略差但未达显著（CI 跨 0） |

CI 跨 0 的一律视为「与零样本无差别」。

## 3. 提示词长度与实测 token 成本

| 方式 | 注入块字符数 | 完整提示词字符数 | 实测 prompt_tokens | 其中图像 | completion_tokens | reasoning_tokens |
|---|---|---|---|---|---|---|
| A 零样本 | 0 | 319 | 1415.2 | 737.6 | 83.8 | 15.5 |
| B 经验包 | 3699 | 4020 | 0 | 0 | 0 | 0 |
| C 少样本 | 1336 | 1657 | 2100.8 | 737.6 | 83.1 | 20.7 |
| D 混合 | 5037 | 5358 | 0 | 0 | 0 | 0 |

`prompt_tokens` 是两次模型 × 43 张的实测均值；`图像` 是其中图片占的 token，四个方式一样，属于固定成本，比较注入方式时应扣掉看文本部分。

### 3.1 性价比

| 模型 | 方式 | 注入块字符 | 文本 prompt_tokens | 相对 A 的 Δacc | 每 +0.01 acc 的文本 token 代价 |
|---|---|---|---|---|---|
| GLM-5.3-Flash | A 零样本 | 0 | 677.6 | +0.000 | — |
| GLM-5.3-Flash | C 少样本 | 1336 | 1363.2000000000003 | -0.023 | — |
| Qwen3.8-27B | A 零样本 | 0 | 677.6 | +0.000 | — |
| Qwen3.8-27B | C 少样本 | 1336 | 1363.2000000000003 | -0.046 | — |

## 4. few-shot 示例是怎么挑的

使用集合 **S2**（7 条）。

**策略**：S1 再补一条洒漏边界（地面有液体但已竖警示牌并清理），检验「多给一条边界示例」是否还划算。

| # | 样本 | 真实标签 | 易混淆 | 在实验里的作用 |
|---|---|---|---|---|
| 1 | `sft_dev_017` | normal | 是 | 无人处在工位，属器材存放，不构成未佩戴 |
| 2 | `sft_dev_021` | normal | 否 | 人在工位且护目镜已戴好，属防护到位 |
| 3 | `sft_dev_004` | normal | 是 | 正面标签背对镜头，但侧面 GHS 标识齐全，属规范标识 |
| 4 | `sft_dev_016` | normal | 是 | 热源本身不等于风险，要看周边有没有可燃物 |
| 5 | `sft_dev_008` | normal | 是 | 液体已竖警示牌并有人清理，属已处置 |
| 6 | `sft_dev_015` | ppe_missing | 否 | 普通近视镜不能替代护目镜，且未戴手套 |
| 7 | `sft_dev_036` | reagent_management | 否 | 与示例 3 对照：标签空白、瓶口敞开的才是风险 |

完整示例块原文（这就是 C 组注入的全部内容）：

```text
【历史人工标注示例】
下面每条示例只有文字描述、不含图片；示例画面**不是**当前待判图片，只用来校准判定边界。

示例 1｜易被误判为 ppe_missing，人工判定为 normal
  画面与依据：多副护目镜整齐摆放在台面，无人在工位操作，属器材存放（容易被误判为未佩戴护目镜）
  要点：无人处在工位，属器材存放，不构成未佩戴
  判定：{"risk_type": "normal", "severity": "normal", "location": "全画面"}

示例 2｜易被误判为 ppe_missing，人工判定为 normal
  画面与依据：显微镜前操作，佩戴护目镜
  要点：人在工位且护目镜已戴好，属防护到位
  判定：{"risk_type": "normal", "severity": "normal", "location": "全画面"}

示例 3｜易被误判为 reagent_management，人工判定为 normal
  画面与依据：【易混淆】试剂瓶标签朝内背对镜头，但瓶身侧面贴有两个 GHS 危险象形标识，属于规范标识
  要点：正面标签背对镜头，但侧面 GHS 标识齐全，属规范标识
  判定：{"risk_type": "normal", "severity": "normal", "location": "全画面"}

示例 4｜易被误判为 flammable_near_heat，人工判定为 normal
  画面与依据：酒精灯正在加热烧杯，但周边没有任何可燃物，属规范操作（容易被误判为热源旁易燃物）
  要点：热源本身不等于风险，要看周边有没有可燃物
  判定：{"risk_type": "normal", "severity": "normal", "location": "全画面"}

示例 5｜易被误判为 spill_or_obstruction，人工判定为 normal
  画面与依据：【易混淆】地面有一小滩液体，但已竖立小心地滑警示牌并由戴手套人员用吸附材料清理
  要点：液体已竖警示牌并有人清理，属已处置
  判定：{"risk_type": "normal", "severity": "normal", "location": "全画面"}

示例 6｜人工复核确认属于 ppe_missing
  画面与依据：实验员穿白大褂举锥形瓶观察紫色液体，戴的是普通黑框近视镜而非护目镜，且未戴手套，不满足眼部与手部防护要求
  要点：普通近视镜不能替代护目镜，且未戴手套
  判定：{"risk_type": "ppe_missing", "severity": "medium", "location": "全画面"}

示例 7｜人工复核确认属于 reagent_management
  画面与依据：台面三个试剂瓶标签全空白，其中一个敞口未盖盖
  要点：与示例 3 对照：标签空白、瓶口敞开的才是风险
  判定：{"risk_type": "reagent_management", "severity": "medium", "location": "全画面"}

【示例结束】
```

## 5. 逐图判定结果（方便复查）

完整逐条记录（含预测 evidence、usage、耗时）见 `fewshot_raw.json`。下表只列**在四种方式之间判读不一致**的图。

### GLM-5.3-Flash（3 张不一致）

| 样本 | 真实 | A 零样本 | C 少样本 |
|---|---|---|---|
| `eval_test_zs_002` | normal | normal ✓ | ppe_missing ✗ |
| `eval_test_zs_009` | normal | reagent_management ✗ | normal ✓ |
| `eval_test_zs_011` | normal | normal ✓ | spill_or_obstruction ✗ |

### Qwen3.8-27B（2 张不一致）

| 样本 | 真实 | A 零样本 | C 少样本 |
|---|---|---|---|
| `eval_test_zs_011` | normal | normal ✓ | ppe_missing ✗ |
| `eval_test_zs_028` | flammable_near_heat | flammable_near_heat ✓ | normal ✗ |

## 6. 误报与漏报清单

### GLM-5.3-Flash

| 方式 | 误报（normal→风险） | 漏报（风险→normal） |
|---|---|---|
| A 零样本 | `eval_test_zs_005`, `eval_test_zs_006`, `eval_test_zs_009`, `eval_test_zs_020`, `eval_test_zs_026` | `eval_test_zs_023` |
| C 少样本 | `eval_test_zs_002`, `eval_test_zs_005`, `eval_test_zs_006`, `eval_test_zs_011`, `eval_test_zs_020`, `eval_test_zs_026` | `eval_test_zs_023` |

### Qwen3.8-27B

| 方式 | 误报（normal→风险） | 漏报（风险→normal） |
|---|---|---|
| A 零样本 | `eval_test_zs_002`, `eval_test_zs_005`, `eval_test_zs_020`, `eval_test_zs_026` | `eval_test_zs_023` |
| C 少样本 | `eval_test_zs_002`, `eval_test_zs_005`, `eval_test_zs_011`, `eval_test_zs_020`, `eval_test_zs_026` | `eval_test_zs_023`, `eval_test_zs_028` |

## 7. 失败调用

无。

## 8. 与基线报告的一致性（A/B 重跑 vs 既有报告）

| 模型 | 方式 | 基线 acc | 本次 acc | 一致张数 | 说明 |
|---|---|---|---|---|---|
| GLM-5.3-Flash | A 零样本 | 0.837 | 0.861 | 42/43 | 1 张判读漂移 |
| Qwen3.8-27B | A 零样本 | 0.907 | 0.884 | 42/43 | 1 张判读漂移 |

---

原始数据：`reports/fewshot/fewshot_raw.json`（含每张图的 pred / evidence / usage / 耗时）。
