# YOLO + Mirage + RapidOCR 联合图像理解

一张图片进去，输出**带标注的图 + 结构化 JSON + 中文分析报告**。全程本地离线，纯 CPU，不需要显卡。

三个模型各管一段：

| 模型 | 干什么 | 体积 |
|---|---|---|
| **YOLOv8n** | 精确检测框 + 类别（「在哪、是什么」） | 12.8 MB |
| **Mirage** | 场景描述 + 物体属性 + 分割掩码 + 空间关系（「什么样、为什么」） | 22 MB |
| **RapidOCR** | 中英文文字识别（「上面写了什么」） | ~15 MB |

## 为什么是三个而不是一个

单个模型都有硬伤，实测对比：

| | YOLOv8n | Mirage | RapidOCR |
|---|---|---|---|
| 检测精度 | **高** | 低（置信度 0.3~0.6） | — |
| 类别范围 | 固定 80 类 | **开放词表** | — |
| 物体属性 | 不能 | **能** | 不能 |
| 中文文字 | 不能 | **不能** | **能** |
| 空间关系 | 不能 | **能** | 不能 |
| 分割掩码 | 不能 | **能** | 不能 |

同一张中文标牌图，两个模型的差距：

| 内容 | Mirage | RapidOCR |
|---|---|---|
| 禁止吸烟 | 读不出 | 禁止吸烟 ✅ 1.00 |
| 实验室 302 | `TIA302` ❌ | 实验室302 ✅ 1.00 |
| 设备编号 A-107 | `1A-10` ❌ | 设备编号A-107 ✅ 1.00 |

这就是必须接第三个模型的实证理由。

## 快速开始

```powershell
# 1. 建环境
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. 下模型（12.8 MB）
.\download-model.ps1

# 3. 跑一张
.\.venv\Scripts\python.exe pipeline.py 你的图片.jpg
```

Mirage 权重会在首次运行时自动下载（约 22 MB，缓存到 `~/.cache/huggingface`）。国内网络建议先设 `HF_ENDPOINT=https://hf-mirror.com`。

## 用法

```powershell
# 单张
python pipeline.py 图片.jpg

# 批量（模型只加载一次，快 3 倍）
python pipeline.py 图片目录 --batch --out 输出目录

# 不要文字识别（更快）
python pipeline.py 图片.jpg --no-ocr

# 调参
python pipeline.py 图片.jpg --conf 0.4 --threads 12 --ocr-min-score 0.6
```

| 参数 | 说明 | 默认 |
|---|---|---|
| `--conf` | YOLO 置信度阈值，`(0,1]` | 0.25 |
| `--threads` | CPU 线程数 | 8 |
| `--batch` | 目录批量处理 | 关 |
| `--no-ocr` | 跳过中文 OCR | 关 |
| `--ocr-min-score` | OCR 置信度下限 | 0.50 |
| `--yolo` | 换 YOLO 模型路径 | `models/yolov8n.onnx` |

## 输出

每张图一个目录，三个文件：

**`annotated.jpg`** — 四色标注
- 🟩 绿框 = YOLO 检测
- 🟦 青色半透明 = Mirage 分割掩码
- 🟥 红框 = RapidOCR 文字
- 🟨 黄框 = Mirage 文字（低置信度参考）

**`result.json`** — 结构化数据
```json
{
  "image": "...",
  "size": {"width": 810, "height": 1080},
  "params": {"conf": 0.25, "threads": 8, ...},
  "timing": {"yolo_s": 0.06, "mirage_s": 1.60, "ocr_s": 2.31},
  "yolo": [{"name": "person", "name_cn": "人", "score": 0.885, "bbox_xyxy": [...]}],
  "mirage": {"scene": {...}, "objects": [...], "regions": [...], "text": [...], "relations": [...], "events": [...], "reasoning": "..."},
  "ocr": {"engine": "rapidocr-onnxruntime", "blocks": [...], "text": "...", "has_cjk": true},
  "fusion": {"matched": [...], "yolo_only": [...], "mirage_only": [...]}
}
```

**`report.md`** — 六节中文报告，第六节「方法与局限」可以直接用在论文里。

## 融合逻辑

对每个 YOLO 框，遍历所有 Mirage 框算 IoU：

- `IoU ≥ 0.30` → 同一物体，合并（YOLO 给类别和精度，Mirage 给属性）
- 只有 YOLO → `yolo_only`（Mirage 漏了，或类别命名不同）
- 只有 Mirage → `mirage_only`（COCO 80 类之外的东西，如树、草地、窗户）

文字识别不参与 IoU 融合——它和物体检测是不同任务。

## 性能（本机 CPU，24 逻辑核）

| 模式 | 平均 |
|---|---|
| 单图 | ~5 s/张（含三个模型加载） |
| 批量 `--batch` | **3.3 s/张**（实测 20 张 66.8 s） |
| 批量 `--batch --no-ocr` | **~1.2 s/张** |
| YOLO | 0.05–0.3 s |
| Mirage | 1.0–2.9 s |
| RapidOCR | 0.4–2.3 s |

OCR 调参记录（900×620 中文图，3 次中位数）：默认 5.40 s → `threads=8 + max_side=1280` 后 2.31 s。

## 已知局限

1. **Mirage 的 OCR 只支持拉丁字母** — 已用 RapidOCR 补上，但手写体、艺术字、严重倾斜仍会掉。
2. **Mirage 置信度低** — 0.3~0.6 是常态，它的价值在「描述」不在「置信度」。
3. **掩码边缘粗** — 512px 输入、256 cell 网格，掩码是多边形近似。
4. **YOLO 只认 80 类** — COCO 之外的类别需要自己训练。
5. **Mirage 是英文模型** — 描述输出是英文，报告里的中文是映射的。
6. **OCR 会吃空格** — 「EMERGENCYEXIT」而非「EMERGENCY EXIT」，PP-OCR 固有行为。
7. **极小图不可信** — 短边 < 32 px 时报告会打警告。

## 文件结构

```
vision/
├── pipeline.py          主流水线
├── yolo_onnx.py         YOLOv8 ONNX 推理（含 COCO 中英映射）
├── ocr_cn.py            RapidOCR 封装
├── download-model.ps1   模型下载脚本
├── requirements.txt
├── README.md
├── TEST-REPORT.md       52 用例的独立测试报告
├── _verify_fixes.py     19 项缺陷修复验证
├── _bench.py            性能基准
├── _make_cn_test.py     生成中文标牌测试图
├── samples/             测试图
└── out/                 输出（git 忽略）
```

## 测试

- `TEST-REPORT.md`：子智能体独立测试 52 个用例（20 张正常图 + 32 项边界），发现 11 类缺陷
- `_verify_fixes.py`：逐项复验修复效果，19/19 通过
- 边界覆盖：截断图、非图片、目录当输入、1×1 像素、纯色图、灰度、RGBA、4000×3000、中文路径、`--conf` 越界、`--threads` 越界

## 依赖

```
numpy
onnxruntime
pillow
cactus-compute
rapidocr-onnxruntime
```

不需要 torch —— 三个模型全部走 ONNX Runtime。

## 许可

代码 MIT。模型各自遵循原许可：
- YOLOv8n: AGPL-3.0 (Ultralytics)
- Mirage: Apache-2.0 (Cactus Compute)
- RapidOCR: Apache-2.0
