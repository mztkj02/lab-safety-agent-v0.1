# benchmark56 — 56 张实验室容器基准（自包含，可离线评测）

这是项目一直在用的那 56 张独立实验室图，从 r785 holdout 里原样复制进来，让仓库自带基准、评测时不必再去翻 `data/real_ehs_independent_holdout_r785/`。

## ⚠️ 这是什么 / 不是什么

- **是**：56 张图的 bbox 标注（443 个框：container 439 + heat_source 4），用于**模型评测与版本回归**。
- **GT 性质**：Kimi 预标 + AI 审计合并（r786 `merged_boxes_r786.json`），`status = AI_preannotation_pending_user_confirmation`。
- **不是**：**不是人确认、不是 gold、不是验收依据**（`not_gold = true`，`human_confirmed = false`）。任何报告引用这里的数字，都必须带上这句话。
- 框里有 40 条 `uncertain` 记录（已排除的疑似目标 + 原因），**不要**把它们当漏标来算 Recall。

## 目录

```
data/benchmark56/
├── benchmark.json      # 56 items：sample_id / image / width / height / boxes / uncertain / notes
├── licenses.json       # 逐图许可 + 汇总（许可全部为公共领域或开放许可）
├── _verify_r878.json   # 打包校验结果（15 项全 PASS）
├── README.md           # 本文件
└── images/             # 56 张 jpg，字节与 r785 源文件完全一致（sha256 已核对）
```

## benchmark.json 结构

```jsonc
{
  "schema": "benchmark56-v1",
  "not_gold": true, "human_confirmed": false,
  "n_images": 56, "total_boxes": 443,
  "counts_by_label": {"container": 439, "heat_source": 4},
  "uncertain_total": 40,
  "coordinate_space": "xyxy 绝对像素，原点左上，基于原图分辨率",
  "items": [
    {
      "sample_id": "risk_044",
      "image": "data/benchmark56/images/risk_044.jpg",   // 相对仓库根
      "width": 500, "height": 667,
      "boxes": [
        {"box_id": "risk_044_c01", "label": "container", "xyxy": [143,115,347,521],
         "type": "glass_reagent_bottle", "desc": "...", "confidence": 0.99}
      ],
      "uncertain": [],                                    // 已排除的疑似目标
      "notes": "No heat source visible.",
      "part": 1, "sha256": "...", "bytes": 12345, "license": "CC0", "group": "risk_topic"
    }
  ]
}
```

- `boxes` 与 r786 **逐字节一致**（脚本比对，0 差异），结构对齐 r786：`box_id / label / xyxy / type / desc / confidence`。
- 每 item 额外带 `sha256` / `bytes` / `license` / `group` / `part`，方便离线核对与按许可/分组切分。
- 图片路径是仓库根相对路径，`cd` 到仓库根直接 `open()` 即可，无外部依赖。

## 许可

`licenses.json` 里有逐图明细与汇总。56 张**全部**属于公共领域或开放许可，没有专有许可（`all_open = true`）：

| 许可（manifest 原字符串） | 张数 |
| --- | --- |
| Public domain | 11 |
| CC BY-SA 4.0 | 10 |
| CC BY 4.0 | 7 |
| CC BY-SA 3.0 | 5 |
| US EPA public domain unless otherwise specified (17 USC 105), **provisional** | 4 |
| Public domain（provisional US EPA source; verify per item） | 3 |
| Public domain (CDC/ATSDR) | 3 |
| US EPA public domain unless otherwise specified (17 USC 105); no separate restriction shown | 3 |
| Apache-2.0（dataset README and repository metadata） | 3 |
| CC0 | 2 |
| No restrictions | 2 |
| CC BY 2.0 | 2 |
| CC BY-SA 3.0 de | 1 |

按大类：公共领域 26（含 CC0 2）、CC 系 25、No restrictions 2、Apache-2.0 3。

**15 条需要在正式对外发布前回源核实**（`licenses.json → needs_verification` 逐条列出）：

- **10 条 EPA 图**：标的是 "public domain unless otherwise specified" / "provisional"——法源清楚（17 USC 105），但**未逐页核实**。
- **3 条 LabShield 图**：Apache-2.0 来自**数据集 README/仓库元数据**，不是逐图声明。
- **2 条 commons_099/100**：只标 "No restrictions"，需回源页面确认。

manifest 本身**没有 artist / page 字段**，所以 `licenses.json` 只记录 manifest 已有字段（license、query、source_file、group），不额外引入 PII。

## 用途限制

- ✅ 模型 bbox 评测（Precision / Recall / F1 / mAP）、版本间回归对比。
- ❌ 不要当训练集（这 56 张是 holdout 血统，进训练就污染了评测）。
- ❌ 不要当验收 / 交付 / gold 依据。

## 来源与生成

| 角色 | 路径 |
| --- | --- |
| GT 源 | `reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json` |
| 图片源 | `data/real_ehs_independent_holdout_r785/images/*.jpg` |
| 许可/溯源源 | `data/real_ehs_independent_holdout_r785/manifest.json` |
| 打包 + 校验 | r878（本目录；报告 `reports/fusion/qa/BENCHMARK56_PACK_r878.md`） |

复制方式为 `shutil.copy2`（保留原字节与 mtime），未做任何重编码；56/56 sha256 与源一致、与 r785 manifest 记录一致。

## 最小用法

```python
import json, os
os.chdir("D:/XHHinfo/projects/lab-safety-agent-v0.1")
bench = json.load(open("data/benchmark56/benchmark.json", encoding="utf-8"))
for it in bench["items"]:
    path = it["image"]                      # 相对仓库根
    gt = [b["xyxy"] for b in it["boxes"] if b["label"] == "container"]
    # -> 喂给检测器，与你自己的框比 IoU
```

## 已知限制

- 4 张源图是 PNG 字节带 `.jpg` 后缀（r786 limits 已记录），PIL 能正常读，但按扩展名猜格式的库要小心。
- 标注密度与质量是"AI 预标 + AI 审计"水平：密集货架、遮挡、低分辨率处的框有已知偏高/偏低风险，`uncertain` 字段记录了这些位置。
- 目标很小：443 个框的短边中位数 **21px**（最小 11px），**339/443（76.5%）短边 < 40px** —— 评这批数据必须用高分辨率输入，否则大量漏检是分辨率问题不是模型问题。
