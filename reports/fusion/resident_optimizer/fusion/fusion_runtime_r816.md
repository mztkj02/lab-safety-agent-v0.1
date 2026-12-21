# fusion_runtime_r816 — 本地多路 bbox 融合 runtime + 模型源注册表

**状态**：已实现、pytest 通过、未 commit。r816（DSH 崩溃后重派；r815 未留下文件）。
**范围**：`src/bbox_fusion.py`、`configs/fusion_sources.json`、`scripts/fusion_eval_r816.py`、`tests/test_bbox_fusion_r816.py`、本报告。未改 `ui/index.html`、`app/server.py`、`src/model_gateway.py`、`configs/model_registry.json`。

## 0. 结论

- **无 Kimi、无自训** 的 pilot15 探索最佳：**AP50 = .7951**（TP 61/71，preds 904，FP 843，recall .8592）。
  配方：`deepseek_vlm 1.0 + coco_yolo_ens 0.4 + owlv2 0.7(conf≥.19) + grounding_dino 1.5(conf≥.33)`，WBF `avg` + `count_norm`，`iou_thr=.46`。
- **config 默认落地**：同一配方但 **GDINO 低权重 0.5**（按 lead“GDINO 如加分、低权重”的指示；权重 1.5 仍留在 `exploratory_pilot15.search_best_recipe` 作上界）→ **AP50 = .7918**（TP 61/71，preds 904，FP 843）。GDINO 权重 .3→.7900；.5→.7918；1.5→.7951（差 .0033）。
- `deepseek_vlm + coco_yolo_ens` 二源最佳 **.7440**（WBF avg，1.0/.6，iou .55，count_norm）；r813 的 **.7229 / .7246 / .7411** 全部由本 runtime 精确复现（5/5 anchors、6/6 singles 通过）。
- **重要限定**：`.7918 / .7951` 是在 pilot15 同一 15 图 / 71 框上逐源调 `conf_thr`、权重、`iou_thr` 的 **in-sample 探索值**，不是独立验收；阈值极敏感（见 §5.4）。协调器独立复核给出一致数字，并给出“全局统一门控 ≤4 源”的更保守最佳 **.7579**。
- 测试：`tests/test_bbox_fusion_r816.py` **19 passed**；与 gateway / GUI 的 r816 测试合跑 **73 passed**。

## 1. 交付文件

| 文件 | 作用 |
| --- | --- |
| `src/bbox_fusion.py` | 纯标准库（无 torch / ultralytics / numpy）多路融合 runtime：union-NMS、WBF、AP50、配置/注册表读取、用户模型自动发现、`add_user_model` |
| `configs/fusion_sources.json` | 6 个内置视觉源 + defaults + `user_models: []` + `exploratory_pilot15` 记录；默认启用 VLM/YOLO/OWLv2/GDINO，YOLO-World 关闭，自训 CTG2 excluded |
| `scripts/fusion_eval_r816.py` | pilot15 无 Kimi / 无自训复现 + 搜索 + config 默认复核；输出 `runtime_r816_results.json` |
| `tests/test_bbox_fusion_r816.py` | 19 个测试：WBF/union-NMS/归因/权重/阈值/指标/配置/registry 自动发现/add_user_model/真实 pilot15 锚点/开放词表原始 label 回归 |
| `reports/fusion/resident_optimizer/fusion/runtime_r816_results.json` | 本次 eval 的完整结果（singles、anchors、搜索过程、best recipe、config default） |
| `reports/fusion/resident_optimizer/fusion/fusion_runtime_r816.md` | 本报告 |

## 2. 运行时 API

### 2.1 输入 / 输出形状

```python
import sys
from pathlib import Path
sys.path.insert(0, "src")
import bbox_fusion as bf

predictions = {
    "deepseek_vlm": {
        "sample_001": [
            {"xyxy": [341, 193, 628, 751], "conf": 0.98, "label": "container"},
            {"xyxy": [0, 800, 282, 1229],  "conf": 0.97, "label": "container"},
        ],
    },
    "coco_yolo_ens": {
        "sample_001": [{"xyxy": [343, 204, 620, 748], "conf": 0.91, "label": "container"}],
    },
}
```

- 顶层：`source_name -> {sample_id: [box, ...]}`；`sample_id` 为字符串。
- box：`xyxy` 四元像素坐标，`conf` 为原始置信度，`label` 默认 `"container"`；也容忍 `confidence`/`score`、`bbox` 别名。
- 默认只融合 `label == "container"` 的框；`label=None` 则保留全部标签（用于 HEAT 等其它头）。
- **开放词表原始 label**：`yolo_world` 的 preds 原生 label 是 COCO 类名（`cup`/`bottle`/`bowl`/`wine glass`…）。config 已给该源标 `accept_any_label: true`，经 `fuse_sources` 会自动放开该源的标签过滤，输出标签仍归一为 `container`；直接调 `fuse_wbf` / `fuse_union_nms` 时请传 `label=None`，或 `source_params={"yolo_world": {"label": None}}`（`source_params[name]["label"]` 可按源单独指定过滤标签）。否则该源会被 `label="container"` 整源滤掉（协调器发现：严格全局 best 用 runtime 直接算会从 .7579 掉到 .7509）。本仓库的 eval 适配器对 yolo_world 也做了同样的归一化，双保险。
- 非法框（无面积、NaN、坐标不足）被跳过；`conf_thr` 是 `conf < thr` 丢弃。

输出：

```python
fused = bf.fuse_wbf(predictions, weights={"deepseek_vlm": 1.0, "coco_yolo_ens": 0.4},
                    iou_thr=0.46, conf_type="avg", count_norm=True)
# fused[sample_id] -> [box, ...]（按最终 conf 降序，最多 max_det=300）
```

每个输出框都带 source attribution：

```json
{
  "xyxy": [342.6, 198.7, 625.0, 750.1],
  "conf": 0.8723,
  "label": "container",
  "source": "coco_yolo_ens+deepseek_vlm+grounding_dino+owlv2",
  "sources": ["coco_yolo_ens", "deepseek_vlm", "grounding_dino", "owlv2"],
  "n_sources": 4,
  "source_counts": {"coco_yolo_ens": 1, "deepseek_vlm": 1, "grounding_dino": 1, "owlv2": 1},
  "attribution": [
    {"source": "coco_yolo_ens", "count": 1, "raw_conf_max": 0.94, "raw_conf_mean": 0.94, "weight": 0.4},
    {"source": "deepseek_vlm", "count": 1, "raw_conf_max": 0.99, "raw_conf_mean": 0.99, "weight": 1.0},
    {"source": "grounding_dino", "count": 1, "raw_conf_max": 0.61, "raw_conf_mean": 0.61, "weight": 1.5},
    {"source": "owlv2", "count": 1, "raw_conf_max": 0.72, "raw_conf_mean": 0.72, "weight": 0.7}
  ],
  "raw_conf_max": 0.99,
  "raw_conf_mean": 0.815,
  "conf_before_count_norm": 0.8723,
  "count_norm_factor": 1.0
}
```

（上面是字段示意；`attribution` 的数值以实际输入为准。）

### 2.2 函数一览

| 函数 | 说明 |
| --- | --- |
| `fuse_wbf(sources, weights=None, iou_thr=0.5, conf_thr=0.0, conf_type="avg", count_norm=True, max_det=300, source_params=None, label="container", sample_order=None)` | Weighted Boxes Fusion |
| `fuse_union_nms(sources, weights=None, iou_thr=0.55, conf_thr=0.0, max_det=300, source_params=None, label="container", sample_order=None)` | union-NMS |
| `fuse(sources, method="wbf", **kwargs)` | `method="wbf"` 或 `"union_nms"`（其它抛 `ValueError`） |
| `fuse_sources(predictions, specs=None, config_path=None, registry_path=None, method=None, iou_thr=None, conf_thr=None, conf_type=None, count_norm=None, max_det=None, weights=None, ...)` | **按 config 的启用源、权重、逐源阈值自动融合**；新模型/未注册 key 自动加入 |
| `load_config(path=None)` | 读 `configs/fusion_sources.json`（缺文件给默认骨架，不抛） |
| `load_sources(path=None, registry_path=None, include_user=True)` | 有效源列表 = config `sources` + config `user_models` + `model_registry.json` 自动发现（按 name 去重） |
| `available_sources(path=None, registry_path=None)` | `{name: bool}`：权重/路径是否存在；api 源看可选 `api_key_env` |
| `active_sources(...)` | `enabled and not excluded` 的源（可 `require_available=True`） |
| `user_added_sources(...)` | 只返回用户新增源（config `user_models` + 非 builtin 的 registry bbox 源） |
| `add_user_model(name, weights_paths=None, *, weight=0.3, enabled=True, tested=False, ...)` | 写回 `user_models`；同名再调用=原地更新；与内置源重名抛 `ValueError` |
| `compute_ap50(predictions, ground_truth, sample_order=None, match_iou=0.5)` | 全量 all-point AP50 + TP/FP；与 r805/r813 同协议 |
| `iou(a, b)` | 单对 IoU |

### 2.3 权重 / 阈值语义（重要）

- **`weight`**
  - union-NMS：最终分数 = `raw_conf * weight`；输出 `conf` 是该加权分数，`raw_conf_max` 保留原值。
  - WBF：框坐标 = 源权重加权平均；`conf_type="avg"` = 源权重加权平均 raw conf（等价 r813 的 `weighted`，也是本报告“avg”）；`"max"` = 簇内最大 raw conf；`"mean"` = 不加权平均。
  - WBF 的 `avg`/`max` 对**全体权重同比例缩放不敏感**（ratio 决定结果）；union-NMS 的分数是绝对的。
  - `weight <= 0` 等价关闭该源，并从 count_norm 的 K 中剔除。
- **`conf_thr`**：先按该源阈值过滤 `conf < thr` 的框（默认 0，即不截断）。
- **`iou_thr`**：WBF 中 incoming 框用**其来源的**阈值与当前 fused box 比较（`IoU >= thr` 才并入最佳簇）；union-NMS 中候选框用**其来源的**阈值与已保留框比较（`>= thr` 则被抑制）。
- **`count_norm`**：WBF 簇 conf 乘 `min(n_boxes_in_cluster, K) / K`，K = 参与源数（weight>0）。`n_boxes` 是簇内**框数**（同一源多框也计），与 r813 `fusion_123_r813.py` 的实现一致；标准 ZFTurbo WBF 有按“唯一源数”计的变体，本 runtime 未采用。
- **优先级**：`fuse_wbf/fuse_union_nms` 的 `weights[name]` > `source_params[name]["weight"]` > 1.0；`source_params[name]` 的 `iou_thr/conf_thr` 覆盖全局参数。`fuse_sources` 中显式传入的 `weights` / `iou_thr` / `conf_thr` 覆盖 config 的逐源值；传 `None` 表示沿用 config 的逐源值。
- `max_det`：融合后按最终 conf 截断；默认 300。

## 3. `configs/fusion_sources.json` 内容

顶层：`schema_version, updated_at, description, defaults, sources[6], user_models[], exploratory_pilot15`。

`defaults`（当前默认配方，`fuse_sources` 直接使用）：

```json
{"method": "wbf", "iou_thr": 0.46, "conf_thr": 0.0, "conf_type": "avg",
 "count_norm": true, "max_det": 300, "user_model_weight": 0.3}
```

### 3.1 内置 6 源

| name | 路线 | kind | weight | enabled | conf_thr | tested AP50 (exploratory) | 状态 / 说明 |
| --- | --- | --- | ---: | --- | ---: | ---: | --- |
| `deepseek_vlm` | ③ VLM | api | 1.0 | ✅ | 0 | .6923 (TP53/71, 94 框) | 三路自一致集成（v3+v2*.6+v1*.6，IoU≥.55 去重）；权重锚点；不直接发请求 |
| `coco_yolo_ens` | ① COCO YOLO | local_weights | 0.4 | ✅ | 0 | .5665 (TP58/71, 981 框) | `ens_top5_WBF_max_iou50`：26l/26m/26x+11l/11x 的 core5_640 集成；单模型最好 26l=.5210 |
| `grounding_dino` | ② 开放词表 | local_weights | 0.5 | ✅ | .33 | .5334 (TP60/71, 4415 框) | GDINO-tiny **short** prompt；全量框噪声大，默认只留 conf≥.33；权重 1.5 时上界 .7951 |
| `owlv2` | ② 开放词表 | local_weights | 0.7 | ✅ | .19 | .4761 (TP58/71, 4110 框) | OWLv2-base-patch16-ensemble 默认 prompt；默认只留 conf≥.19；搜索显示加分 |
| `yolo_world` | ② 开放词表 | local_weights | 0.15 | ❌ | .4 | .534 (TP55/71, 1110 框) | `vision_zoo` 最佳：world_l + P_coco 640；原始 label 为 COCO 类名，**`accept_any_label: true`** 自动匹配置信度并归一为 container；r813 的 s 变体仅 .4348；pilot15 加它未加分，默认关闭 |
| `ctg2_yolo11s` | ① 自训 | local_weights | 0.3 | ❌ | 0 | .1531 (TP46/71, 3783 框) | **excluded=true**；CTG2.0 YOLO11s 微调 ft_ep5，太差，按用户拍板默认不进融合，保留记录/权重可复查 |

`weights_paths`（均在 `available_sources()` 中检查存在性；2026-12-21 实测 6/6 均为 true）：

- `deepseek_vlm`：`[]`（api）；缓存预测 `preds_path = reports/fusion/vlm_bbox_pilot15_r798/ensemble_boxes_pilot15.json`
- `coco_yolo_ens`：5 个绝对路径——`D:/XHHinfo/datasets/lab-yolo/yolo26l.pt`、`D:/XHHinfo/relate-sandbox/weights/yolo26m.pt`、`D:/XHHinfo/datasets/lab-yolo/yolo26x.pt`、`D:/XHHinfo/tmp/yolo_rescue_weights/yolo11l.pt`、`.../yolo11x.pt`（后两个在临时目录，清理后需重下）
- `grounding_dino`：`reports/fusion/resident_optimizer/openvocab/weights/hf/IDEA-Research__grounding-dino-tiny`（目录）
- `owlv2`：`reports/fusion/resident_optimizer/openvocab/weights/hf/google__owlv2-base-patch16-ensemble`（目录）
- `yolo_world`：`reports/fusion/resident_optimizer/openvocab/weights/yolov8l-worldv2.pt`
- `ctg2_yolo11s`：`reports/fusion/resident_optimizer/special_model/runs/ctg2_yolo11s_640/weights/best.pt`

每源另有 `label / family / tier / tested / excluded / local / status / notes / preds_path / iou_thr` 字段；`status` 取值 `ready` / `pending` / `untested` / `excluded`。`exploratory_pilot15` 记录 singles、anchors、base pair、config default、search best recipe 与数字，供 GUI/评审核对。

## 4. 如何加用户模型 / 自动加入多路

### 4.1 一行注册

```python
import bbox_fusion as bf

entry = bf.add_user_model(
    "my_lab_yolo",
    ["models/my_lab_yolo.pt"],       # str 或 list[str]；绝对路径或仓库相对路径
    # 默认 weight=0.3, enabled=True, tested=False
)
# -> {'name': 'my_lab_yolo', 'weight': 0.3, 'enabled': True, 'tested': False,
#     'tested_on_pilot15_ap50': None, 'user_added': True, ...}
```

`add_user_model` 写 `configs/fusion_sources.json` 的 `user_models` 数组（原子写入，保留其它字段/内置源），
不会改 `configs/model_registry.json`。同名重复调用=原地更新（保留 `created_at`）；与内置源同名会抛 `ValueError`。
`weight=0.3 / enabled=True / tested=False` 是默认且“未评测”的保守值；若模型很弱可立即 `weight=0.15` 或 `enabled=False`。

### 4.2 手写 `user_models`

```json
"user_models": [
  {
    "name": "my_lab_yolo",
    "label": "My Lab YOLO",
    "family": "user",
    "kind": "local_weights",
    "weight": 0.3,
    "enabled": true,
    "tested": false,
    "tested_on_pilot15_ap50": null,
    "conf_thr": 0.0,
    "notes": "用户新增；未评测",
    "weights_paths": ["models/my_lab_yolo.pt"],
    "status": "untested",
    "local": true,
    "user_added": true
  }
]
```

### 4.3 从 `configs/model_registry.json` 自动发现（无需改 fusion config）

`load_sources()` 在 config 之后读取 `configs/model_registry.json`（存在才读；支持 `{"models":[...]}`、裸 list、`{id: {...}}` 字典）。条目需同时满足：

1. `enabled` 为 true；
2. `fusion_source` 为 true；
3. `capabilities` 含 `"bbox"`（字符串或数组）。

随后：`user_added` / `source=="user"` 的条目进入 `user_added_sources()`；未标 builtin 的 registry 条目也视为用户源。
`name` 取 `id`，`label` 取 `display_name`，权重取 `weight_for_fusion`（缺省 .3），`weights_paths` 直接沿用。

```json
{
  "id": "my_lab_yolo", "display_name": "My Lab YOLO", "family": "user",
  "kind": "local_weights", "capabilities": ["vision", "bbox"],
  "enabled": true, "fusion_source": true, "weight_for_fusion": 0.3,
  "weights_paths": ["models/my_lab_yolo.pt"],
  "source": "user", "user_added": true
}
```

**去重优先级**：config `sources`（内置） > config `user_models` > registry。因此 registry 里的内置副本（`source:"builtin"`）不会覆盖 config 的权重/启用状态；只有 registry 里新增的 bbox 用户模型会被追加。

### 4.4 如何“自动加入多路”

调用方只需把新模型的预测也放进 `predictions`，然后：

```python
fused = bf.fuse_sources(predictions, sample_order=sample_ids)
```

`fuse_sources` 会：

1. `load_sources()`（config + user_models + registry 自动发现）；
2. 跳过 `enabled=false`、`excluded=true`、以及 `weight<=0` 的源；
3. 对每个启用源使用其 `weight` / `conf_thr` / `iou_thr`；
4. **未在任何配置登记的新 key 也不会被丢**：按 `defaults.user_model_weight`（0.3）自动加入；
5. 输出仍逐框带 `sources / attribution`，可追溯用户模型贡献。

注意：用户模型加入会增大 WBF `count_norm` 的 K（分母），即使它没框到同一个簇，也可能压低原有簇分数；未评测模型可能拉低 AP。上线前请用独立集验证；不想要时 `enabled=false` 或 `weight=0` 即可，不会影响其它源。

## 5. 实测（pilot15，无 Kimi、无自训）

**协议**：pilot15 = 15 张图 / 71 个 `container` GT；预测不做置信度截断（除 config 中显式 `conf_thr` 外），全部预测按 conf 降序贪心匹配 IoU≥.5 的未用 GT；all-point 插值 AP50。GT 是用户确认的 Kimi 预标注框（非人画）。**以下全部是在同一 pilot15 上搜索/调参的探索值，不是独立验收。**

命令：`.\.venv\Scripts\python.exe scripts\fusion_eval_r816.py`（约 49 秒，1524 次融合评估），结果见 `runtime_r816_results.json`。

### 5.1 单源复现（6/6 与 r813 / openvocab / vision_zoo 记录一致）

| 源 | 预测文件 | 框数 | AP50 | TP/71 | 期望 | 结果 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `deepseek_vlm` | `ensemble_boxes_pilot15.json` | 94 | **.6923** | 53 | .6923 | ✅ |
| `coco_yolo_ens` | `ens_top5_WBF_max_iou50.json` | 981 | **.5665** | 58 | .5665 | ✅ |
| `grounding_dino` | `gdino_tiny_short_800.json` | 4415 | **.5334** | 60 | .5334 | ✅ |
| `owlv2` | `owlv2_base_default.json` | 4110 | **.4761** | 58 | .4761 | ✅ |
| `yolo_world` | `world_l__P_coco__full640.json` | 1110 | **.5340** | 55 | .534 | ✅ |
| `ctg2_yolo11s`（仅记录） | `ft_ep5_640.json` | 3783（有效 3770） | **.1531** | 46 | .1531 | ✅ |

`ctg2_yolo11s` 有 13 个无面积/非法框被 runtime 合法跳过，AP50/TP 与原记录一致；默认 excluded，不进搜索。

### 5.2 runtime 正确性锚点（5/5 与 r813 完全一致）

| 锚点 | 配方（V=vlm_ens, Y=yolo_ens） | 期望 AP50 | 实测 AP50 | TP | preds | 通过 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| a1 | union_nms，V1.0 + Y0.3，iou .50 | .7229 | .7229 | 61 | 942 | ✅ |
| a2 | WBF **avg** + count_norm，V1.0 + Y0.5，iou .55 | .7411 | .7411 | 61 | 980 | ✅ |
| a3 | WBF **max** + count_norm，V1.0 + Y0.7，iou .60 | .7229 | .7229 | 60 | 995 | ✅ |
| a4 | WBF **max** + count_norm，V1.0 + Y0.7，iou .55 | .7272 | .7272 | 60 | 980 | ✅ |
| a5 | union_nms，V1.0 + Y0.7，iou .55 | .7246 | .7246 | 61 | 977 | ✅ |

关于任务里提到的 **.7247**：r813 的 `results_r813_test/rows_pilot15_r813.json` 中，`.7247` 来自另一个 VLM 变体 `vlm_v3 + yolo_ens`（union_nms，Y 权重 .3 或 .5，iou .5）；
用注册的 `vlm_ens` 在近似设置（Y .7，iou .55）得到 **.7246**（a5）。`vlm_v3` 不是本 config 注册的源（`deepseek_vlm` 采用更强的 `vlm_ens` 三路集成），故不进入搜索。

### 5.3 无 Kimi、无自训搜索

搜索空间：`{deepseek_vlm, coco_yolo_ens, grounding_dino, owlv2, yolo_world}`；`ctg2_yolo11s` 与自训 YOLO11n 均不参与。共 **1524** 次融合评估（base 225 + greedy 726 + coordinate 573）。

1. **Base pair 网格**（225 组：VLM 固定 1.0，YOLO 权重 .2–1.2 × iou .45–.65 × union/WBF(max/avg) × count_norm 开/关）
   - 最佳：**WBF avg + count_norm，VLM 1.0 + YOLO 0.6，iou .55 → AP50 .7440**（TP 61，preds 980）。
   - 同设置 WBF max .7417；r813 锚点 .7411（Y .5）。
2. **Greedy 逐源加入**（从 .7440 出发，新源权重 × conf_thr 网格）
   - + `owlv2`（w .8，conf≥.20）→ **.7543**（TP 61，preds 994）✅
   - + `grounding_dino`（w .8，conf≥.35）→ **.7621**（TP 61，preds 995）✅
   - + `yolo_world`（w .05，conf≥.50）→ .7583（下降）❌ 拒绝
3. **Coordinate descent**（权重 → iou → conf_type/count_norm → 逐源 conf_thr → 试加 YOLO-World；确定性顺序）
   - pass 0：**.7895**（TP 61，preds 902；YOLO .55、OWL .65@.19、GDINO .8@.34、iou .46）
   - pass 1：**.7951**（TP 61，preds 904；YOLO .4、OWL .7@.19、GDINO 1.5@.33）
   - pass 2：无变化，收敛；YOLO-World 仍未加分。

**搜索最佳（上界）**：

```json
{
  "sources": ["deepseek_vlm", "coco_yolo_ens", "owlv2", "grounding_dino"],
  "weights": {"deepseek_vlm": 1.0, "coco_yolo_ens": 0.4, "owlv2": 0.7, "grounding_dino": 1.5},
  "conf_thrs": {"owlv2": 0.19, "grounding_dino": 0.33},
  "method": "wbf", "iou_thr": 0.46, "conf_type": "avg", "count_norm": true,
  "ap50": 0.7951, "tp": 61, "gt": 71, "preds": 904, "fp": 843,
  "recall": 0.8592, "precision_at_full": 0.0675
}
```

**config 默认（低权重 GDINO .5）**：同一配方 → **AP50 .7918**，TP 61/71，preds 904，FP 843，recall .8592，precision .0675；`scripts/fusion_eval_r816.py` 通过 `fuse_sources` 实测并校验 `expected_ap50=.7918`。

去掉 GDINO（VLM+YOLO+OWLv2，最终权重/阈值下）→ .7797；3 源（VLM+YOLO+OWLv2）在更早细网格的最佳为 **.7844**（YOLO .45、OWL .65@.19、iou .45）；单独 VLM+YOLO 为 .7440。OWLv2 与 GDINO 的加分主要来自“高置信门控后的跨源一致簇”。

**归因观察（config 默认输出，904 框）**：

- 单源簇 745 框（其中绝大多数是 `coco_yolo_ens` 低分框，故 precision 仅 .0675）、二源簇 108、三源簇 24、四源一致簇 27。
- 61 个 TP 中，**27 个来自四源一致簇**，15 个来自 YOLO+VLM+OWLv2，11 个来自 YOLO+VLM，其余为更小的组合；说明 `count_norm` 的“跨源一致才高分”确实在起作用，且高 TP 簇贡献了主要 AP。

### 5.4 阈值 / 权重敏感度（config 默认配方，单变量扫描）

| 变量 | 取值 → AP50 |
| --- | --- |
| `owlv2.conf_thr` | .16→.7747, .18→.7758, **.19→.7918**, .20→.7825, .21→.7736, .22→.7634 |
| `grounding_dino.conf_thr` | .30→.7839, .32→.7907, **.33→.7918**, .34→.7919, .36→.7877, .38→.7810 |
| `iou_thr` | .44→.7629, .45→.7895, **.46→.7918**, .47→.7827, .48→.7792, .50→.7693 |
| `coco_yolo_ens.weight` | .3→.7864, **.4→.7918**, .5→.7900, .6→.7884 |
| `owlv2.weight` | .5→.7764, .6→.7756, **.7→.7918**, .8→.7881 |
| `grounding_dino.weight` | .3→.7900, **.5→.7918**, .8→.7919, 1.0→.7948, 1.5→.7951（搜索上界）, 2.0→.7952 |

**OWLv2 的 conf_thr 从 .19 移到 .20 就掉 0.93 pp，iou .46→.44 掉 2.89 pp。** `.7918` 落在很窄的刀锋上，是 71 个框上精细调参的产物，不应作为泛化估计。

### 5.5 交叉复核与统计（fusion-coordinator-r817 独立复算）

协调器报告：`reports/fusion/resident_optimizer/fusion/fusion_123_r813.md`；数据 `results_r817_nokimi/post_r817.json`。

- **parity**：协调器用 r813 同协议 + 读本 config + 调用本 runtime `fuse_sources`（绝对路径 config）独立复算：config 默认 **.7918 (TP61/preds904)**、GDINO 1.5 **.7951**、去掉 GDINO **.7797** — 逐位一致。
- **LOO（config 默认）**：去掉 vlm_ens → **.6119** (Δ .1799)；去 yolo → **.7285** (Δ .0633)；去 owlv2 → **.7348** (Δ .0570)；去 gdino → **.7797** (Δ .0121)。四源都是正贡献，GDINO 最小 → config 默认压到 .5 合理。
- **bootstrap（B=1000，按图）**：config 默认均值 .8019，95% CI [.6086, .9578]；vs 单源 vlm_ens .6923：Δ +.0946，95% CI [.0281, .1585]，P=.995（显著）；vs **严格全局统一最佳 .7579**：Δ +.0111，95% CI [-.0678, .0748]，P=.647（**不显著**）；**.7951 vs .7918**：Δ +.0036，95% CI [-.0009, .0134]，P=.884（**噪声内** → config 默认用 GDINO .5 合理）。
- **严格全局统一门控**（所有源 conf_thr=0）≤4 源最佳仅 **.7579**（`vlm_ens 1.0 + world_l 1.3 + gdino 0.3 + vlm_v3 1.0`，WBF max/CN/iou .50；等权 `vlm_ens+vlm_v3+gdino` .7568 等价，world LOO 仅 +.0011），显著低于逐源门控的 .7918/.7951；这量化了“逐源阈值 + 权重 + iou 都调过”的乐观偏差。协调器并发现 yolo_world 原始 label 会整源被过滤（.7509 vs .7579），本 runtime 已加 `accept_any_label` 处理（§2.1）。
- **56（AI 预标 GT，诊断，未经本 runtime 复算）**：无 Kimi 协调器搜得 **.4057**（TP261/3612；v3 .9 + yolo_union50 1.3，WBF max/CN/iou .50）；expand56 定稿 clean 3 源 **.4142** / 4 源 **.4169**（GDINO 先 conf≥.1 且相对面积≥.12% 过滤、只作共识票）；把 pilot15 的 config 默认搬到 56 只有 **.3906**，.7782 三源→56 **.3918**；3 源 oracle 上限仅 67.65% → 80 不可达；**OWLv2 无 56 preds** 是缺口。这再次说明 pilot15 的 .7918/.7951 不能外推成 56 的预期。
- **自训 / GLM（协调器）**：CTG2.0 epoch15 .2517@640 / .3078@960、作者 .1434–.1729、自训 YOLO11n .2199、GLM-4V-flash 56=.0000/TP1 → 均排除（与 config 一致）。

**建议口径**：对外报告“无 Kimi、无自训最佳 AP50”时写 **.7951（in-sample 上界，GDINO w1.5）/ .7918（config 默认低权重 GDINO）**，同时标注 15 图 / 71 框、逐源调参、bootstrap 相对 .7579 不显著、未在 56 独立验证；若要求更保守泛化，用协调器的 .7579（全局统一门控）或直接 VLM+YOLO .7440。

## 6. 限制与风险

1. **in-sample / 过拟合**：pilot15 只有 15 图 / 71 框；权重、逐源 conf_thr、iou、conf_type 都在同一批框上搜。`.7951` 是搜索上界，`.7918` 是默认配置的 in-sample 值，都不是 held-out 验收值。逐源阈值极敏感（§5.4），换数据集/换 prompt 很可能回落。协调器按图 bootstrap：config 默认 95% CI [.6086, .9578]，相对严格全局统一最佳 .7579 的 +.0111 不显著（P=.647）；`.7951` 相对 `.7918` 也在噪声内（P=.884）。
2. **GT 来源**：pilot15 GT 是用户确认的 Kimi 预标注框，不是人从零画的；56 诊断集是 AI 预标。无人工金标验收。
3. **未在 56 上跑本脚本**：本报告只覆盖 pilot15；56 的跨家族/WBF 实验由协调器进行（其 GT/协议不同，数字不可直接与 pilot15 比较）。协调器给出的参考：pilot15 config 默认搬到 56 只有 **.3906**；其独立无 Kimi best **.4057**，expand56 4 源 **.4169**，3 源 oracle 上限 67.65%；OWLv2 没有 56 preds，是当前缺口。
4. **runtime 不做推理**：`src/bbox_fusion.py` 只消费已解码的 bbox；`available_sources()` 只检查权重/目录/缓存预测路径存在、以及可选的 `api_key_env` 环境变量，不验证模型可加载、API key 有效或服务在线。`deepseek_vlm` 默认不设 `api_key_env`（api 可用性=True 仅表示配置层可参与；实际调用由主链路负责）。
5. **WBF count_norm 约定**：采用 r813 的“簇内框数”而非“唯一源数”；同源重复框会被计为多票。若换成唯一源口径，数字会变（未实现该变体）。
6. **用户模型默认未评测**：`.3` 权重只是保守起点；会增大 count_norm 的 K，可能稀释已有簇分数；太多弱源会拉低 AP。请用独立集验证，必要时 `enabled=false` / `weight=0`。`add_user_model` 不写 registry，registry 由 `model_gateway` 管理；两处同名时 config `user_models` 优先。
7. **路径稳定性**：`coco_yolo_ens` 的 11l/11x 权重在 `D:/XHHinfo/tmp/yolo_rescue_weights`（临时目录）；清 tmp 后 `available_sources()["coco_yolo_ens"]` 会变 false（其余 3 个权重仍在时仍 true；全新环境需重下）。外部权重是绝对路径，迁移机器需改 config。
8. **config 与 registry 的已知差异**：写报告时 `configs/model_registry.json` 的 6 条内置记录已与 config 对齐（yolo_world .534 / weight .15 / enabled false；ctg2 .1531 / enabled false）。`load_sources()` 始终以 config 内置为准，registry 只补缺；若 registry 后续再改权重，不会影响 runtime 的 config 权重。`yolo_world` 的 .534 来自 `vision_zoo` 的 world_l+P_coco（r813 表中用的 s 变体 .4348；openvocab yw_l_640=.4544 是另一组 prompt），config 已按任务口径取 .534。
9. **方法**：本 runtime 只实现 WBF 与 union-NMS（任务要求）；r813 的 `greedy_union` 未实现（`fuse_sources` 的 method 只接受 wbf / union_nms，其它抛 `ValueError`）。`wbf_tail` 等实验性配方未纳入。
10. **开放词表 label 陷阱（已修）**：`yolo_world` 原始 preds 的 label 是 COCO 原类名，不是 `container`。config 给该源加了 `accept_any_label: true`，`fuse_sources` 会自动放开该源过滤并把输出归一为 `container`；直接调 `fuse_wbf/fuse_union_nms` 则需 `label=None` 或 `source_params={"yolo_world": {"label": None}}`。默认 config 关闭 yolo_world，所以 `.7918/.7951` 不受影响；测试 `test_per_source_label_override_and_accept_any_label` 与 `test_runtime_reproduces_r813_anchors_and_config_default` 末尾的回归已覆盖（启用后 raw world 框 30 个能通过 conf≥.4 并全部标为 container）。

## 7. 复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1

# 19 个 fusion 测试
.\.venv\Scripts\python.exe -m pytest tests\test_bbox_fusion_r816.py -q
# 19 passed in 0.21s

# 与 gateway / GUI 的 r816 测试合跑（跨文件集成冒烟）
.\.venv\Scripts\python.exe -m pytest tests\test_bbox_fusion_r816.py tests\test_model_gateway_r816.py tests\test_gui_model_accuracy_r816.py -q
# 73 passed in 3.03s

# 复现/搜索 pilot15（约 49s，1524 次 eval）
.\.venv\Scripts\python.exe scripts\fusion_eval_r816.py
# [single] ... 6/6 ok
# [anchor] ... 5/5 ok
# [config] enabled=['deepseek_vlm','coco_yolo_ens','grounding_dino','owlv2'] AP50=0.7918 ... ok=True
# [BEST] AP50=0.7951 TP=61/71 preds=904 FP=843 recall=0.8592 precision=0.0675
# [verify] singles_ok=True anchors_ok=True config_default_ok=True total_ok=True

# 只做验证（不搜索，~1s）
.\.venv\Scripts\python.exe scripts\fusion_eval_r816.py --skip-search --out tmp\fusion_eval_skip.json
```

`runtime_r816_results.json` 关键字段：`singles[6]`、`anchors[5]`、`verification{all_ok:true}`、`config_default{ap50:.7918,tp:61,preds:904,...}`、`search.base_grid{top...}`、`search.greedy_stages[3]`、`search.coordinate_descent.passes[3]`、`search.best{...}`、`search.best_recipe{...}`、`search.total_evals:1524`。

## 8. 附：用户模型最小示例（已由测试覆盖）

```python
# 1) 注册（默认 weight=.3, enabled=true, tested=false；写 user_models[]）
bf.add_user_model("my_lab_yolo", ["models/my_lab_yolo.pt"])

# 2) 推理后把它的预测按 canonical shape 放进 predictions
predictions["my_lab_yolo"] = {"sample_001": [{"xyxy": [0, 0, 10, 10], "conf": 0.8, "label": "container"}]}

# 3) 直接融合；新源自动参与，无需改融合代码
fused = bf.fuse_sources(predictions, sample_order=["sample_001"])
box = fused["sample_001"][0]
assert "my_lab_yolo" in box["sources"]                 # 逐框归因
assert next(a for a in box["attribution"] if a["source"] == "my_lab_yolo")["weight"] == 0.3

# 4) 不想要了：enabled=false 或 weight=0（都不参与融合与 count_norm 的 K）
```

对应测试：`test_add_user_model_defaults_writes_and_auto_joins`、`test_registry_auto_discovers_user_bbox_models`、`test_registry_dict_and_list_shapes`、`test_add_user_model_missing_weights_stays_unavailable`、`test_fuse_sources_respects_disabled_excluded_and_overrides`；开放词表 label 由 `test_per_source_label_override_and_accept_any_label` 覆盖。
