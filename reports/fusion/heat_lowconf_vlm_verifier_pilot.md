# 热源低置信候选 → 独立VLM裁切复核 pilot（Command Code；非盲dev）

- 候选：YW l H4热源prompt conf0.05/跨类NMS0.5 on 43 A3热源数值图 → 11候选框（5正例图覆盖/4零热源图5框误报）。
- VLM：`deepseek/deepseek-v4.1-flash`，只看扩边30%裁切图，不告诉它检测器类别；输出heat_source_visible true/false/unclear+evidence/conf。
- 仅post-hoc dev pilot，非默认/非验收/无blind；使用dev GT仅用于评价。

## 结果
```json
{
  "candidates": 11,
  "vlm_ok": 11,
  "parse_ok": 11,
  "verdict_counts": {
    "true": 0,
    "false": 6,
    "unclear": 5,
    "parse_fail": 0
  },
  "raw_candidate": {
    "pos_images_hit": 5,
    "pos_images_total": 8,
    "zero_heat_fp_images": 4
  },
  "auto_true_only": {
    "pos_images_hit": 0,
    "pos_images_total": 8,
    "zero_heat_fp_images": 0
  },
  "auto_true_or_unclear_human": {
    "pos_images_hit": 4,
    "pos_images_total": 8,
    "zero_heat_fp_images": 0
  },
  "tokens": {
    "prompt": 4435,
    "completion": 3349,
    "total": 7784
  },
  "latency_ms_median": 5605
}
```

## 候选逐条
| id | # | GT热源 | 零热源图 | 候选类 | 候选conf | VLM verdict | VLM conf | 可见证据 |
|---|---:|---:|---|---|---:|---|---:|---|
| c06_b1 | #06 | 1 |  | hot plate | 0.3555 | unclear | 0.85 | 锅底有黑色扁平炉具，但无火焰、发光或蒸汽 |
| c10_b1 | #10 | 1 |  | heating mantle | 0.0528 | unclear | 0.72 | 白色箱体带玻璃门，内部模糊，未见明火或加热装置 |
| c14_b1 | #14 | 0 | Y | alcohol lamp | 0.134 | false | 0.72 | 仅见黑色圆柱装置置于透明杯上，无火焰或加热元件 |
| c14_b2 | #14 | 0 | Y | alcohol lamp | 0.0537 | false | 0.85 | 仅见带提手的白色容器，无加热装置 |
| c26_b1 | #26 | 0 | Y | hot plate | 0.0952 | false | 0.95 | 画面中仅见一把蒲扇放在桌面上，无任何加热装置 |
| c28_b1 | #28 | 0 | Y | hot plate | 0.0919 | false | 0.85 | 仅见白色泡沫箱、金属小盒及插头线缆，无明火或加热装置 |
| c33_b1 | #33 | 1 |  | alcohol lamp | 0.1333 | false | 0.82 | 仅见仪器载物台、立柱与屏幕，无明火或加热装置 |
| c39_b1 | #39 | 1 |  | hot plate | 0.1682 | unclear | 0.5 | 白色圆柱装置带黑电线，无明火或红光 |
| c39_b2 | #39 | 1 |  | alcohol lamp | 0.0814 | unclear | 0.55 | 画面中央仅见红色罩状物，无明火或发热元件可见 |
| c43_b1 | #43 | 3 |  | alcohol lamp | 0.0907 | unclear | 0.6 | 画面模糊，仅见支架、蓝色部件与深色器皿，未见火焰或加热装置 |
| c45_b1 | #45 | 0 | Y | bunsen burner | 0.0618 | false | 0.95 | 仅见金属台面、白色瓶、镊子和药匙，无加热装置 |

- 边界：VLM可能被框/裁切/清晰度影响；候选生成阈值来自同一dev扫描→post-hoc、不保证独立；候选级/帧级粗评非风险验收；即便有效也仅可作shadow/人审候选，不直接改默认。
