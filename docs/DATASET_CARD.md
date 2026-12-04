# 经验数据集说明卡（Dataset Card）

> 这个数据集要解决的不是「训练一个更好的模型」，而是**「换 Agent 时经验不会丢」**。

## 一、为什么要做这个

原来的自进化闭环把经验写在三个地方：

| 载体 | 问题 |
|---|---|
| `configs/strategy_current.json` 的 `prompt_patch` | 绑定在某一套提示词上，换模型/换框架就失效 |
| `configs/strategy_current.json` 的 `risk_type_notes` | 最多 12 条，超出丢最早的，越用越忘 |
| `memory/cases.json` 的 55 条纠错 | 只有人能读，模型读不到 |

一旦换 Agent（换模型、换厂商、换框架），这三样都得人工重新搬一遍，而且搬不全。

本数据集把它们统一成**模型无关的两种产物**：

1. **结构化经验包**（`experience.json` / `experience_prompt.md`）——推理时直接注入提示词，**不用微调**，任何能读文本的模型立刻继承经验；
2. **JSONL 微调集**（`sft_dev.jsonl` / `corrections.jsonl`）——需要真微调时用，标准 OpenAI chat 格式，任何框架都能读。

两者同源：都由 `src/experience_dataset.py::build()` 生成，不会漂移。

## 二、文件清单

| 文件 | 大小 | 条数 | 用途 |
|---|---|---|---|
| `experience.json` | 78,932 B | 1 | 结构化经验包，程序读它做注入 |
| `experience_prompt.md` | 12,443 B | 1 | 纯文本版，人工/AI 都能直接粘进 system prompt |
| `sft_dev.jsonl` | 404,604 B | 41 | 微调样本（system 内含经验包） |
| `eval_test.jsonl` | 39,391 B | 43 | 留出题，**无答案**，答案在 `gold` 字段 |
| `corrections.jsonl` | 21,551 B | 55 | 人工纠错的机读版 |
| `manifest.json` | — | — | 各文件的 sha256 / 字节数 / 条数，用于校验数据集是否被悄悄改过 |

重建：`python src/main.py dataset --build`
纠错后增量同步：`python src/main.py dataset --sync`（`feedback` 命令和 `/api/feedback` 会自动调用）

## 三、数据来源与规模

| 来源 | 数量 | 说明 |
|---|---|---|
| `data/web_labels_dev.csv` | 41 张 | 开发集，**经验包只从这里提炼** |
| `data/web_labels_test.csv` | 43 张 | 留出集，**绝不进经验包** |
| `memory/cases.json` | 55 条纠错 | 覆盖 25 个不同 sample_id（同一图被多次纠错），全部来自 dev |
| `rules/lab_safety_rules.json` | 8 条规则 | 5 类风险，rule_id：R-PPE-01 / R-CHEM-01 / R-FIRE-01 / R-FOOD-01 / R-ENV-01 / R-001-01 / R-002-01 / R-002-02 |
| `memory/lab_inventory.json` | 5 条登记 | 乙醇、丙酮、高锰酸钾、盐酸、甘油 |
| `configs/reagent_compatibility.json` | 8 组类对 + 6 组具名对 | 禁止混放的物质对 |

### 标签分布

| risk_type | dev | test |
|---|---|---|
| normal | 23 | 25 |
| ppe_missing | 6 | 5 |
| spill_or_obstruction | 3 | 4 |
| flammable_near_heat | 3 | 3 |
| food_or_drink | 3 | 3 |
| reagent_management | 3 | 3 |
| **合计** | **41** | **43** |

标注是**单标签**：一张图一个主要风险类型。多条风险并存时取等级最高的一条（见判定口径第 1 条）。

## 四、经验包里到底有什么

`experience.json` 的顶层结构：

```
meta               构建时间、来源计数、schema 版本
ontology           6 类风险定义 + 5 档等级 + 5 条判定口径 + 输出格式
rules              8 条规则的 scope/description/typical_false_positives
confusion_lessons  16 条从人工纠错提炼的教训  ← 核心
hard_negatives     23 条「看起来像风险但实际正常」的硬负样本
positive_anchors   5 组「什么画面才真的算风险」的正向锚点
inventory          5 条试剂登记（含别名、危害类别、存放位置）
compatibility      禁止混放的物质对及后果
labels_index       dev 标注索引（供追溯）
prompt_block       紧凑提示块，4515 字符  ← 实际注入用这个
prompt_block_full  完整提示块，6106 字符
```

### 正向锚点（positive_anchors）

审计发现第一版经验包有一个方向性缺陷：只有「这些画面别报」的压制清单，没有「这些画面要报」的确认清单，压制:确认 = 35:12。结果是模型被推向多数类 `normal`——Δ(预测 normal 比例) 与 Δacc 的 Pearson r = 0.684，所谓「受益」有相当部分只是多数类漂移。

`build_positive_anchors(labels)` 按 `risk_type` 分组 dev 里的非 normal 样本，每组给出 `{risk_type, label, support, severity, examples(≤5), sample_ids(≤12)}`，渲染成提示块第六节「什么画面才真的算风险」，引导语是「判定时先看这些特征在不在，再决定报不报，不要一上来就往 normal 收缩」。

`examples` 经过 `_is_visual_evidence()` 过滤：`_ANNOTATION_META_MARKERS` 里的词（「本意是生成」「实际画面中」「人工按」「标注为」「属于标注」「这类低可见度样本」「合成」「生成「」）说明这段文字在讲**造数据的过程**而不是**画面特征**。这类 evidence 换到真实拍摄的照片上立刻失效，留在经验包里只会污染提示词。

**实测效果：见第七节。锚点对准确率的贡献在噪声内，不同模型方向还不一致。**

### 教训（confusion_lessons）的三种类型

| kind | 条数 | 含义 | 怎么用 |
|---|---|---|---|
| `false_positive` | 5 | 报了 X，人工判定为正常 | **最有价值**，直接告诉模型哪些画面别报 |
| `misclassification` | 6 | 报错了类型（如 reagent_management → ppe_missing） | 讲清区分点 |
| `confirmed` | 5 | 人工复核确认原判正确 | 防止模型过度保守降级 |

每条教训的字段：

```json
{
  "lesson_id": "L-flammable_near_heat-to-normal",
  "kind": "false_positive",
  "support": 13,
  "headline": "误报模式：这 13 例画面看起来像「热源附近易燃物」，人工判定为正常",
  "advice": "下列画面特征出现时不要报 flammable_near_heat……",
  "avoid_when": ["锥形瓶与试管架，台面清洁", "酒精灯正在加热烧杯，但周边没有任何可燃物"],
  "report_when": "酒精灯、电热板、加热套、马弗炉、明火操作区及其周边约 0.5 m 范围",
  "evidence": [...],
  "sample_ids": [...]
}
```

**`avoid_when` 是这张卡里最重要的设计。** 第一版教训只写「看到类似画面不要报 X」，对任何模型都没有增量信息——什么叫「类似」？模型无从判断。改成带具体画面特征后，模型才真的能用。

## 五、防泄漏：为什么这件事必须较真

「换了模型，带经验包涨了多少分」这个结论，只有在 test 集完全干净时才有意义。

`build()` 末尾强制调用 `check_no_leakage(experience, test_ids)`：

- 经验包里出现任何 test 的 `sample_id` → 抛 `RuntimeError`，构建失败；
- `hard_negatives`、`confusion_lessons`、`labels_index` 全部逐个检查。

`tests/test_experience_dataset.py` 里还有一条**反向验证**（`test_leakage_check_actually_raises`）：故意塞一个 canary id 进去，检查器必须抛错。没有这条，`check_no_leakage` 可能是个永远通过的空函数。

另外还检查 test 的标注依据（`evidence`）不会整段出现在提示块里——那等于把答案抄进提示词。

## 六、JSONL 格式

### `sft_dev.jsonl`（微调样本）

标准 OpenAI chat 格式，三消息：

```json
{
  "id": "sft_dev_001",
  "task": "risk_assessment",
  "split": "dev",
  "image": "data/web_raw/xxx.jpg",
  "gold": {"risk_type": "normal", "severity": "normal", "evidence": "...", "location": "..."},
  "messages": [
    {"role": "system", "content": "你是高校实验室安全场景判定 Agent……\n\n【实验室安全经验包】\n……"},
    {"role": "user", "content": "图片：data/web_raw/xxx.jpg\n请判断……"},
    {"role": "assistant", "content": "{\"risk_type\": \"normal\", ...}"}
  ],
  "source": "web_photo",
  "confusable": false
}
```

**system 里刻意带经验包**：微调时模型学的是「读懂经验包 + 看图判定」，这样换模型后把同一个经验包塞进上下文就能用，不必再微调。

### `eval_test.jsonl`（留出题）

同样的结构，但：
- `messages` 只有 `system` + `user`，**没有 assistant**；
- `system` 是零样本提示（`_SYSTEM_ZERO_SHOT`），不含经验包；
- 答案只在 `gold` 字段。

### `corrections.jsonl`（纠错机读版）

```json
{
  "id": "correction_001",
  "task": "correction",
  "case_id": "...",
  "sample_id": "...",
  "system_prediction": "flammable_near_heat",
  "human_correction": "normal",
  "note": "人工纠错说明",
  "reviewer": "auto_dev_loop",
  "created_at": "...",
  "strategy_version": "v0.8",
  "kind": "false_positive"
}
```

## 七、怎么验证「换模型也能继承经验」

`src/experience_eval.py` 做 A/B 对照：同一批 test 图，跑两个条件。

```
zero_shot   只有任务说明
with_exp    任务说明 + 经验包（3699 字符）
```

指标：

| 指标 | 回答什么问题 |
|---|---|
| `accuracy` | 总体对不对 |
| `macro_f1` | 六类里最差的那类有没有被牺牲（acc 会被 normal 的 58% 掩盖） |
| `fpr` | 正常画面被误报成风险的比例——现场最烦的正是这个 |
| `miss_rate` | 真风险被漏成 normal 的比例 |

跑法：

```bash
python src/experience_eval.py --models all                 # 全部 7 个模型
python src/experience_eval.py --models GLM-5.3-Flash,Qwen3.8-27B
python src/experience_eval.py --models all --limit 12      # 按类别分层抽样冒烟
```

报告写到 `reports/experience_eval/eval_<时间戳>.md` 和 `.json`。

### 已验证可用的视觉模型

| 模型 | 视觉 | 备注 |
|---|---|---|
| DeepSeek-V4.1-Flash | ✅ | 需 `reasoning_effort=none`，否则 content 被推理 token 挤成 null |
| GLM-5.3-Flash | ✅ | 直接输出，无 reasoning |
| Qwen3.8-27B | ✅ | 需 `max_tokens≥2048` |
| Qwen3.8-Flash-Next | ✅ | |
| MiniMax-M3.1-Flash | ✅ | |
| MiMo-V2.6-Pro | ✅ | |
| Kimi-K3.1-Pro | ✅ | 需 `max_tokens≥2048` |
| GLM-5.3 | ❌ | 非多模态，返回 `is not a multimodal model` |

## 八、已知局限

1. **数据量小**：dev 41 张、test 43 张。macro-F1 的置信区间很宽，单次评测的 ±3 个百分点差异不足以说明问题。
2. **类别极不平衡**：normal 占 55%，其余 5 类各 3~6 张。任何一类错一张，F1 就掉 0.1 以上。
3. **单标签**：一图一风险，无法表达「同时存在 PPE 缺失和洒漏」。
4. **纠错全部来自 dev**：55 条纠错覆盖 25 个 sample_id，与 dev 标注 55/55 一致，说明纠错没有引入新图。
5. **reviewer 全是 `auto_dev_loop`**：没有真人复核记录，`confirmed` 类教训的权威性弱于真人标注。
6. **没有「不确定」样本**：`uncertain` 等级在标注里从未出现，模型学不到「该说不确定」的边界。
7. **经验包相对任务说明的增量在噪声内**：详见 `docs/EXPERIENCE_LADDER_REPORT.md`。四模型 8 变体经验阶梯实验显示，`ontology_only`（只给六类风险定义）→ `full`（完整经验包）的均值增益只有 +0.012（0.5 张图），而零样本 → `ontology_only` 的增益是 +0.035（1.5 张图）。**真正起作用的是「告诉模型六类风险是什么」，不是「继承人工纠错经验」。** 在 n=43 下，McNemar 达到 p<0.05 需要至少 6 对单向翻转，即最小可检出 Δacc = 0.14；实测效应量全部低于这个门槛，检出功效仅 0.015。要用统计手段证明经验包有效，需要 1000 张以上标注数据。

### 标注版本冲突（重要）

`data/` 下并存四份标注：

| 文件 | 行数 | 状态 |
|---|---|---|
| `web_labels_dev.csv` | 41 | ✅ **数据集用这份** |
| `web_labels_test.csv` | 43 | ✅ **数据集用这份** |
| `web_labels_dev_v2.csv` | 41 | ❌ 不可用 |
| `web_labels_test_v2.csv` | 43 | ❌ 不可用 |

v2 与 v1 在 dev 上差 5 个、test 上差 4 个，**全部是 `normal → ppe_missing`**。v2 不可用的理由：

1. **9 行自相矛盾**：`risk_type=ppe_missing` 但 `severity=normal`（v1 里 0 行）。按 v1 的映射，ppe_missing 应对应 `medium`。
2. **evidence 与标签直接冲突**：这些行的证据文本写的是「防护到位」「防护服齐全」「戴手套操作」——**正常画面**的描述。
3. **依赖的文件不存在**：v2 声称依据 `D:\XHHinfo\tmp\ppe_zoom\verdicts.json`，本机没有。
4. **与既有复核记录冲突**：`reports/experiments/ppe_zoom/_reports_zoom/4031319_report.json` 的结论是 `"复核判定为误报：The left individual is wearing safety goggles."` / `status: rejected`，而 v2 把这张改判成了 ppe_missing。

`dataset/eval_test.jsonl` 的 gold 与 v1 匹配 43/43、与 v2 匹配 39/43。**继续用 v1。** 若要启用 v2，必须先补齐人工确认记录并修正 severity。

## 九、维护

```bash
# 改了标注/规则/登记表后重建
python src/main.py dataset --build

# 只同步新纠错（feedback 流程已自动调用）
python src/main.py dataset --sync

# 看概况
python src/main.py dataset

# 校验数据集没被悄悄改过
python -m pytest tests/test_experience_dataset.py -q

# 校验统计函数本身没算错（不依赖 API）
python -m pytest tests/test_statistics.py -q
```

改了任何源文件后 `manifest.json` 里的 sha256 会对不上，`test_manifest_matches_files` 会失败——这是刻意的，提醒你重建。

> **pytest 注意事项**：本仓库的 `tests/conftest.py` 有一个 autouse 夹具会创建 `tmp_path`，在部分受限环境下会报 `PermissionError: [WinError 5]`。若遇到，把测试文件复制到不含 `conftest.py` 的目录再跑 `-p no:cacheprovider`。
