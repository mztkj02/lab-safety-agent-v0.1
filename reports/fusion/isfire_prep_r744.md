# ISFire-4 数据预备与泄漏审计（r744 / r745）

**状态：仅数据预备（download / 校验 / 标签审计 / 泄漏筛查 / class 与 split 方案）。未训练、未改默认/blind、未做验收声称。**

- 生成时间（UTC）：2026-12-19T12:13:41Z
- 数据源：ISFire-4，Zenodo record [https://zenodo.org/records/23597694](https://zenodo.org/records/23597694)，DOI `10.5281/zenodo.23597694`
- 许可（来自 Zenodo record metadata）：**cc-by-4.0**（CC BY 4.0）；zip 内**没有** LICENSE 文件（仅 `data.yaml` + jpg + txt；见下）。
- 下载 URL（实际使用）：`https://zenodo.org/api/records/23597694/files/Dataset_v1.zip/content`
- 原始文件：`D:\XHHinfo\tmp\isfire_r744\Dataset_v1.zip`；本地已存在 `Dataset_v1.zip`（未重新下载、未新增下载）。

## 1. 下载/完整性校验（实测）

| 项目 | 实测 |
|---|---|
| 字节数 | 157,414,591 B（meta 157,414,591；一致=True） |
| SHA-256 | `f4dc0e5c205b391bcd1b7ebfbf74b40ab7a9dbf51241e2983d129b1dfd5d7c7d`（与 meta 一致=True） |
| MD5 | `b4ea853827eed3ea97acc50978b0f8e2`（与 Zenodo 文件 checksum 一致=True） |
| HTTP 记录（download_meta） | {'206': 96}；子块 151；worker 16；耗时 259.17 s |
| `zipfile.testzip()` | None（无坏成员） |
| zip 条目 | 10016 total = 10009 文件 + 7 目录；文件按扩展名 {'.yaml': 1, '.jpg': 5004, '.txt': 5004}；未压缩合计 160,547,476 B |
| 解压目录 | `D:\XHHinfo\tmp\isfire_r744\extracted`，磁盘文件 10,009；缺 []；多 []；与 archive 清单一致=True |
| zip 顶层目录 | {'Dataset_minimal - Copy (2)': 10016} |

**重要实测差异（必须以实测为准）**：Zenodo record 的*文字描述*称 7,370 images / 11,010 annotated instances，但本记录实际提供的 *minimal* 压缩包只有 **5,004 张图 / 7,511 个框**；zip 清单、解压文件、全量图片解码计数、全量标签行计数四方一致。故本报告全部统计以 **5,004 图 / 7,511 框** 为准，不引用描述中的 7,370/11,010 作为本地数据量；如需完整版需另取 Hugging Face `shahriar-5/ISFire-4`（本次未下载、未验证）。

## 2. 实测数据结构与类分布

- 类名（`data.yaml`，nc=4）：`{'0': 'black smoke', '1': 'blue fire', '2': 'white-gray smoke', '3': 'yellow-orange fire'}`
- 图像：**5,004** 张，全部 `{'640x640': 5004}`（逐张解码确认）；标签：**7,511** 框。
- 划分（原始 split）：train 3,094 图 / 4,802 框；valid 1,262 图 / 1,734 框；test 648 图 / 975 框。

| class id | class name | train 框 | valid 框 | test 框 | 合计框 | 占全部框 | 含该类图（train / valid / test / 合计） |
|---|---|---:|---:|---:|---:|---:|---|
| 0 | black smoke | 550 | 257 | 179 | **986** | 13.1% | 323 / 182 / 93 / **598** |
| 1 | blue fire | 1,491 | 414 | 270 | **2,175** | 29.0% | 914 / 284 / 162 / **1,360** |
| 2 | white-gray smoke | 947 | 535 | 265 | **1,747** | 23.3% | 887 / 513 / 256 / **1,656** |
| 3 | yellow-orange fire | 1,814 | 528 | 261 | **2,603** | 34.7% | 1,266 / 375 / 188 / **1,829** |
| — | **合计** | 4,802 | 1,734 | 975 | **7,511** | 100% | 3,094 / 1,262 / 648 / **5,004** |

- 每图框数：min 0 / median 1.0 / mean 1.501 / max 12；有框图 5,003 / 5,004，空标签图 1。
- 每图类数分布（1=仅一类，2=两类并存）：`{'0': 1, '1': 4575, '2': 416, '3': 12}`。
- 按语义合并：含火焰（class 1 或 3）图 **2,937** 张 / 框 4,778；含烟（class 0 或 2）图 **2,216** 张 / 框 2,733；fire+smoke 同图 150；仅 fire 2,787；仅 smoke 2,066。

**标签格式校验（全量 5,004 个 .txt / 7,511 行，不只抽样）**：

- 图片/标签配对：missing labels 0；orphan labels 0；文件名按 `split/name` 唯一（注意三个 split 都复用 `00_1..00_N.jpg` 基名，跨 split 同名不是重复证据）。
- 行结构：5-token 行 7,511 / 7,511；非 5-token 0；非法 class 0；非数值/非有限 0；w/h≤0 0；文件内重复框 0。
- 坐标范围（全量）：x∈[0.028906, 0.981250]，y∈[0.025000, 0.976562]，w∈[0.007812, 1.000000]，h∈[0.023438, 1.000000]。
- 转为角点：x1∈[0.000000, 0.962500]，y1∈[0.000000, 0.953125]，x2∈[0.055469, 1.000000]，y2∈[0.044531, 1.000000]。
- **归一化判定：YOLO normalized `[0,1]`（class xc yc w h）**，全部值落在 [0,1]；决定性的像素格式反证：若为像素坐标，最大值应接近 640/1280，而实测最大值 < 1。越界框：严格 [0,1] 外 0 个；容差 1e-6 下 0 个（无需像素→归一化换算）。
- 框面积（归一化 w*h）：min 0.000195 / median 0.075625 / max 1.000000。

抽样框（每类 2 个，含原标签行、归一化 xyxy 与 640px 换算）：

| class | split/image | 原始标签行 | xyxy_norm | xyxy_px(640) |
|---|---|---|---|---|
| 0 black smoke | train/00_1001.jpg | `0 0.52109375 0.3890625 0.6453125 0.68125` | [0.1984, 0.0484, 0.8438, 0.7297] | [127.0, 31.0, 540.0, 467.0] |
| 0 black smoke | train/00_1003.jpg | `0 0.50234375 0.6046875 0.815625 0.7828125` | [0.0945, 0.2133, 0.9102, 0.9961] | [60.5, 136.5, 582.5, 637.5] |
| 1 blue fire | train/00_1610.jpg | `1 0.4625 0.63828125 0.0390625 0.0578125` | [0.4430, 0.6094, 0.4820, 0.6672] | [283.5, 390.0, 308.5, 427.0] |
| 1 blue fire | train/00_1614.jpg | `1 0.5015625 0.64296875 0.0921875 0.08125` | [0.4555, 0.6023, 0.5477, 0.6836] | [291.5, 385.5, 350.5, 437.5] |
| 2 white-gray smoke | train/00_1000.jpg | `2 0.53984375 0.45859375 0.834375 0.8171875` | [0.1227, 0.0500, 0.9570, 0.8672] | [78.5, 32.0, 612.5, 555.0] |
| 2 white-gray smoke | train/00_1002.jpg | `2 0.53515625 0.51328125 0.771875 0.8125` | [0.1492, 0.1070, 0.9211, 0.9195] | [95.5, 68.5, 589.5, 588.5] |
| 3 yellow-orange fire | train/00_1.jpg | `3 0.46484375 0.515625 0.19375 0.13125` | [0.3680, 0.4500, 0.5617, 0.5813] | [235.5, 288.0, 359.5, 372.0] |
| 3 yellow-orange fire | train/00_10.jpg | `3 0.3375 0.40859375 0.1421875 0.1046875` | [0.2664, 0.3562, 0.4086, 0.4609] | [170.5, 228.0, 261.5, 295.0] |

**YOLO 目录结构问题（实测，训练前必须适配）**：`data.yaml` 写的是 `train: ../train/images / val: ../valid/images / test: ../test/images`，但实际每个 split 只有一个 `images and labels/` 目录，jpg 与同名 txt 混放；yaml 声明的 `train/images` 等路径不存在。因此现解压布局**不能直接**交给 Ultralytics 训练；需先按 split 建 `images/<split>/` 与 `labels/<split>/` 两个目录（复制/硬链），并生成 `train: images/train` 这类相对路径的新 yaml。本报告只给出可直接落盘的 manifest（JSON），未复制/移动任何图像，也未改原 yaml。

## 3. 去重与泄漏筛查

方法：全量重算 5,004 张图的 SHA-256 与 64-bit dHash/aHash（与本地参考缓存 `local_ref_cache.json` 的 SHA-256 对齐；后者由 `_localhash.py` 对 curated 45 / A3 43 与 unified_v13_clean_weak2 全部 11,440 图计算，含 heat_core 195 图 / 260 框）。全量哈希自检：重算 5,004 张，错误 0；与 `isfire_quick_hashes.json` 不一致记录 0；耗时 3.08 s。

### 3.1 ISFire 内部重复 / 近重（重点风险）

- **字节级精确重复（SHA-256）**：唯一 5,001 / 5,004；重复组 3 组（多出 3 张）；其中**跨原始 split 精确重复组 0**（3 组都在 train 内，文件字节不同但画面相同的不算精确重复，见下）。
- 精确重复组：
  - train/00_50.jpg, train/00_51.jpg
  - train/00_52.jpg, train/00_53.jpg
  - train/00_54.jpg, train/00_55.jpg

**感知哈希只作候选生成，不能当重复证据**：暗背景/火焰/烟雾图在 64-bit 粗哈希上大量碰撞，单看 hash 会把无关图配成对。实测（全部 12.5M 对）：dHash≤8 有 20,908 对（跨原始 split 10,659），aHash≤6 有 36,395 对（跨原始 split 17,624）；目检发现这些包含大量假阳性（例如消防壁炉图 vs 量筒/试剂瓶，dHash 可到 1–3 却完全无关）。因此本报告对 hash 候选对（dHash≤12 或 aHash≤8，共 61,260 对）再计算 **32×32 灰度 NCC（Pearson 相关）**，并对高 NCC 跨 split 对比较原始 RGB 像素 MAE。

| 阈值 | 全部候选对 NCC≥t | 跨原始 split 对 | 跨 split 组件数（图数） | valid 图有跨 split 近重 | test 图有跨 split 近重 |
|---|---:|---:|---:|---:|---:|
| 0.99 | 4,580 | 2,129 | 160（748） | 188 / 1,262 | 144 / 648 |
| 0.97 | 8,279 | 3,944 | 172（1,016） | 252 / 1,262 | 170 / 648 |
| 0.95 | 11,014 | 5,391 | 198（1,295） | 303 / 1,262 | 201 / 648 |
| 0.9 | 19,842 | 9,779 | 243（1,659） | 384 / 1,262 | 258 / 648 |

**结论：ISFire 原始 split 不是内容独立划分**（精确 SHA 查不出，但 NCC/像素级证据确凿）。NCC≥0.99 时跨原始 split 有 2,129 对、160 个跨 split 组件（748 图）。top 跨 split 对（均目检/MAE 确认同一画面或近似帧）：

| A | B | NCC | dHash | aHash | 像素 MAE(0–255) | A 标签 | B 标签 |
|---|---|---:|---:|---:|---:|---|---|
| train/00_1925.jpg | valid/00_641.jpg | 1.0000 | 0 | 0 | 0.0 | `2 0.45859375 0.7625 0.325 0.325` | `2 0.459375 0.7609375 0.325 0.325` |
| train/00_1312.jpg | test/00_384.jpg | 1.0000 | 0 | 0 | 0.0 | `2 0.50390625 0.50390625 0.85 0.8546875` | `2 0.50390625 0.50625 0.85 0.8546875` |
| train/00_3008.jpg | valid/00_1220.jpg | 1.0000 | 0 | 0 | 0.007 | `1 0.55078125 0.81953125 0.1546875 0.3171875; 1 0.7109375 0` | `1 0.54921875 0.81015625 0.153125 0.28125; 1 0.69296875 0.5` |
| train/00_2942.jpg | valid/00_1212.jpg | 1.0000 | 0 | 0 | 0.006 | `1 0.57265625 0.60078125 0.065625 0.0859375; 1 0.5390625 0.` | `1 0.5390625 0.7765625 0.1234375 0.446875` |
| train/00_2898.jpg | valid/00_1207.jpg | 1.0000 | 0 | 0 | 0.003 | `1 0.5015625 0.41796875 0.075 0.4296875; 1 0.534375 0.70234` | `1 0.5015625 0.41796875 0.075 0.4296875; 1 0.534375 0.70234` |
| train/00_2899.jpg | test/00_621.jpg | 1.0000 | 0 | 0 | 0.009 | `1 0.53046875 0.65625 0.115625 0.20625` | `1 0.53046875 0.65625 0.115625 0.20625` |
| train/00_2955.jpg | valid/00_1213.jpg | 1.0000 | 0 | 0 | 0.006 | `1 0.525 0.69453125 0.125 0.175; 1 0.5671875 0.8765625 0.07` | `1 0.525 0.69453125 0.125 0.175; 1 0.5671875 0.8765625 0.07` |
| train/00_2915.jpg | test/00_622.jpg | 1.0000 | 0 | 0 | 0.008 | `1 0.53515625 0.74140625 0.125 0.221875; 1 0.5734375 0.9289` | `1 0.53515625 0.74140625 0.125 0.221875; 1 0.5734375 0.9289` |
| train/00_2791.jpg | valid/00_1190.jpg | 1.0000 | 0 | 0 | 0.01 | `1 0.534375 0.79921875 0.13125 0.4015625; 1 0.60625 0.14687` | `1 0.534375 0.79921875 0.13125 0.4015625; 1 0.60625 0.14687` |
| train/00_2796.jpg | valid/00_1191.jpg | 1.0000 | 1 | 0 | 0.009 | `1 0.5359375 0.684375 0.13125 0.621875; 1 0.8765625 0.22031` | `1 0.5359375 0.684375 0.13125 0.621875; 1 0.8765625 0.22031` |

- 跨原始 split 近重重组件（完整成员表在 JSON）：NCC≥0.99 共 160 个（`duplicates_internal.ncc_internal.cross_split_groups_ncc_ge_0.99`），NCC≥0.97 共 172 个（`..._0.97`）；组内图必须整体留在一侧，否则近重泄漏依旧。
- **naive seed0 80/20 同样被污染**：NCC≥0.99 跨 seed0 train/val 组件 135 个 / 709 图、跨对 1,329；NCC≥0.97 组件 155 个 / 1,033 图。故 random seed0 不能当 clean split。
- 这说明 ISFire 内存在大量同场景连续帧/重编码拷贝（例如同一厨房白烟、壁炉火、蓝色火焰多帧），**同一近重对在 train/valid 的标注还不总一致**（train/00_691 2 框 vs valid/00_100 1 框）。用作 flame 训练数据需按组件去重/分组；用作评测时原始 valid/test 会显著偏乐观。

### 3.2 与 A3 / heat_core / unified_v13 的交叉泄漏（ISFire 5,004 图 × 参考集）

| 参考集 | 参考图数 | 精确 SHA-256 相同 | 文件名 stem 相同 | hash 候选对（dH≤8 或 aH≤6） | NCC 最大 | NCC≥0.95 对 | NCC≥0.90 对 |
|---|---:|---:|---:|---:|---:|---:|---:|
| A3 real_ehs_curated 43 图 | 43 | **0** | 0 | 7 | 0.66224 | 0 | 0 |
| curated_45（含 A3 43） | 45 | **0** | 0 | 7 | 0.66224 | 0 | 0 |
| unified heat_core 195 图/260 框 | 195 | **0** | 0 | 324 | 0.86416 | 0 | 0 |
| unified_v13_clean_weak2 全部 11,440 图 | 11,440 | **0** | 0 | 10364 | 0.92586 | 0 | 4 |

**结论（基于当前本地参考集）**：
- 与 A3 43、curated 45、heat_core 195 及 unified_v13 全部 11,440 图的**精确 SHA-256 交叠均为 0**；未发现任何 ISFire 图像与本地 A3/heat_core 相同。因此 ISFire 用于训练**不会直接混入 A3 43 / heat_core 的评测图像**（在 SHA 层面）。
- **A3 43**：hash 候选 7 对（dHash 最小 6、aHash 最小 6，均为粗哈希碰撞），NCC 最大仅 **0.66224**，无一 ≥0.90。目检 top 候选：test/00_369（暗桌蜡烛）vs ehs_034（实验室照片海报）、train/00_536（壁炉火）vs ehs_007（试剂瓶架）——内容完全不同。**A3 43 无泄漏证据；这 43 图可继续作为留出热源评测。**
- **heat_core 195 图 / 260 框**：精确 SHA 0；仅有 324 个 aHash≤6 粗候选（dHash 最小 9，dHash≤8 为 0 对），NCC 最大 **0.86416**，无一 ≥0.90；目检 top 对 test/00_312（室内白烟）vs 实验室蜡烛/瓶台面为不同画面。**未发现 heat_core 评测图被 ISFire 覆盖；可继续作为留出 heat eval。**
- **unified_v13 全部 11,440 图（宽口径）**：精确 SHA 0、stem 0；hash 候选 10,364 对，NCC 最大 **0.92586**；无 ≥0.95；≥0.90 仅 4 对（0.90–0.926，top 目检为橙焰特写 vs 蓝焰烧瓶等不同画面，dHash 20–35，判为构图/亮度巧合）。未发现 ISFire 与 v13 的重复或近重；但 v13 全量的 aHash 候选很多（粗哈希碰撞），进一步说明只看 aHash 会误报。
- 方法限制：跨参考集的候选仅由 dHash≤8 或 aHash≤6 生成，再用 32×32 NCC 排除；不是全量 embedding/视觉审计；只与本地 curated 45（A3 43）与 unified_v13_clean_weak2 11,440 图（含 heat_core 195/260）比较；未与 unified_v3 全量、其他公开火焰数据、盲测集或用户私有数据比对；未做 CLIP/embedding。名称比较仅辅助（两套命名体系不同，且 ISFire 三 split 复用了 00_*.jpg 基名）。
- **与内部泄漏区分**：ISFire 与 A3/heat_core 交叠为 0；但 ISFire 自身原始 split 内存在大量跨 split 近重复（见 3.1）。因此“ISFire 可用于训练/补充”时，需注意不能拿 ISFire 自身 val/test 当独立泛化证据，也不能拿它替代 A3 43 热源框评测。

## 4. Class 映射方案（保留原 4 类 + 推荐合并）

| 方案 | 规则 | 用途/说明 |
|---|---|---|
| 原生 4 类（保留） | `{'0': 'black smoke', '1': 'blue fire', '2': 'white-gray smoke', '3': 'yellow-orange fire'}` | ISFire-native 训练/评测，保留语义粒度（黑烟/白灰烟、蓝火/黄橙火）。 |
| 语义 2 类合并 | `0,2 → smoke`；`1,3 → flame`（或 `fire`） | 与实验室 `smoke` 类对齐；火焰可作独立 `flame` 类。 |
| 推荐用于 lab 补充 | `flame` 独立新类（不并入 `alcohol_lamp`/`hot_plate`）；`smoke` 独立类或仅作 hard negatives/辅助任务 | 与 `data_scout_r743.md` 建议一致（新 `flame` 可作为扩展类，例如 90+flame 方案）；不与 heat_core 的 8 个热源类混标。 |
| 若强行复用现有 heat 体系 | 仅 `fire(1,3) → heat_source` 作为粗粒度“明火子集”代理；`smoke → smoke`；**绝不把 smoke 映射成 heat_source** | 语义不精确：heat_core 是 alcohol_lamp/bunsen/heating_mantle/hot_plate/muffle_furnace/oven/water_bath/vacuum_oven（热表面/器皿），ISFire 是室内明火/烟；直接并入会污染单类 `heat_source` 评测，需分轨汇报，不推荐默认合并。 |

不选择：把 `blue fire`+`yellow-orange fire` 直接改名为 `alcohol_lamp` / `hot_plate` / `heat_source` 并宣称提升热源检测——类别语义与域均不匹配。

## 5. 划分与可直接落盘的 manifest

- **原始 split（保留原样，仅作兼容/训练用）**：train 3,094 / valid 1,262 / test 648（61.8% / 25.2% / 12.9%）。**但原始 valid/test 含大量与 train 近重的图（见 3.1），不是独立 held-out**；train 可用于学习但需知悉重复冗余；原始 test 不能当 A3 代理评测。完整原始清单见 `split_manifest.original_splits`。
- **候选 B（naive seed0 80/20，仅满足“seed0 80/20 manifest”需求）**：对 5,004 个唯一键 `split/name` 排序后 `random.Random(0).shuffle`，前 4,003 进 train、余 1,001 进 val。**不推荐作为 clean val**：NCC≥0.99 跨 train/val 组件 135 个 / 709 图；NCC≥0.97 组件 155 个 / 1,033 图。清单见 `split_manifest.seed0_80_20`。
- **推荐 B′（若必须 ISFire 内部评估）：group-aware seed0 80/20**：按 NCC≥0.97 候选近重连通分量整体分组（组键排序后 `random.Random(0).shuffle` 贪心 80/20 填充），train 4,003 / val 1,001。按构造无 NCC≥0.97 的候选近重组被拆开（JSON 复查：NCC≥0.99/0.97 跨 part 组件均为 0；NCC≥0.95 仍有 44 个跨组件，来自 0.95–0.97 边）；见 `split_manifest.seed0_group_80_20_ncc097_clean`；仍只覆盖候选 hash 规则+0.97 阈值内近重，不是绝对干净；不能替代 A3 43/heat_core。
- 三种清单均已写入 JSON：`original_splits`（按 split 的文件名，共 5,004 项）、`seed0_80_20`（naive train/val `split/name`，5,004 项）、`seed0_group_80_20_ncc097_clean`（group-aware train/val）；可脚本化 staging 到 `images/train|val|test` 与 `labels/...` 后生成新 yaml。
- 逐级泄漏复查：精确 SHA 跨原始 split 组 0；naive seed0 精确 SHA 跨 train/val 组 0；原始 split NCC≥0.99/0.97 跨 split 组件分别 160 / 172。

## 6. 建议（供 Lead 后续排期；不是验收结论）

- **不要把原始 split 当作内容独立评测**：精确 SHA 跨 split 为 0，但 NCC≥0.99 的跨 split 对 2,129（160 个跨 split 近重组件 / 748 图）；valid 有 188/1,262 图、test 有 144/648 图与另一 split 近重。目检 train/00_1925 vs valid/00_641（厨房白烟，像素 MAE=0.000）、train/00_1312 vs test/00_384（厨房烟，MAE=0.00）、train/00_691 vs valid/00_100（壁炉火，MAE≈0.31）等确认是同一画面重编码/拷贝（SHA 不同，dHash=aHash=0）——这些是**真实跨 split 近重泄漏**，会把 ISFire 内部 val/test 指标抬高。
- **split 建议**：原始 train 3,094 图只用于学习；原始 valid/test 不作泛化证据。若必须在 ISFire 内部留 held-out，用 JSON `split_manifest.seed0_group_80_20_ncc097_clean`（NCC≥0.97 候选近重组整体不拆；train 4,003/val 1,001），不要用 naive 原始/seed0 划分（naive seed0 80/20 仍有 135 个跨 train/val 近重组件、709 图）。A3 43/heat_core 仍是最重要的 lab 评测，且与 ISFire 无泄漏证据。
- 先做 YOLO 布局适配：按 split 建 images/<split> 与 labels/<split> 并重写 data.yaml（原 yaml 的 ../train/images 等路径在解压布局下不存在，不能直接训练）。本任务未执行复制/移动。
- class 方案：优先保留原生 4 类做 ISFire-native 评测；用于实验室补充时推荐 `flame` 独立新类（1+3 合并；可沿用 data_scout 的 90+flame 思路）+ `smoke`（0+2）独立类或辅助/负例；**不并入 alcohol_lamp/hot_plate**，不把 smoke 当 heat_source。若下游强依赖单类 heat_source，只能把 fire 当粗粒度“明火子集”映射并单独汇报，不能与热表面/器皿热源混为一谈。
- ISFire 能补的是火焰/烟雾（实测 2,937 张含火图 / 4,778 框；2,216 张含烟图 / 2,733 框），**不能替代**热源专项：heat_core 的 8 个热源类（alcohol_lamp 218、hot_plate 14、heating_mantle 12、muffle_furnace 10、bunsen 2、oven 2、vacuum_oven 1、water_bath 1；195 图/260 框）仍需 heat_core + ChemEq 回加（如 alcohol_lamp +133 框，未在本脚本重测）与 A3 43 热源框评测。
- 域差距：ISFire 是室内火灾/烟雾场景（640×640 网络图），不是实验室台面、酒精灯、加热板、通风橱；建议仅作 flame/smoke 补充/辅助任务或二阶段模块，不单独作为热源能力依据；训练后仍需在 A3 43（8 热源正例图/GT10 + 35 零热源图）做 heat_source 框级评测，不能以 ISFire val/test 指标替代。
- 训练预算有限时可先按 data_scout 建议 cap ~800–1,000 张火焰图（按类别分层抽样；实测含火图 2,937 张、含烟图 2,216 张；可按图像级抽样避免超采样烟类；同场景近似帧多，抽样时可按近重组/场景去重）；先做小规模 ablation（是否加 flame 类、是否加 smoke 类），对比 baseline 在 A3 43 上的 TP/FP/FN 与零热源图 FP，再决定扩大。
- 与 A3/heat_core 的泄漏结论：精确 SHA 交叠 0、文件名 stem 0；A3 43 的 hash 候选 7 对经 NCC 全部排除（max NCC 0.66224），heat_core 195 的 324 个 aHash 候选也全部排除（max NCC 0.86416，无 ≥0.90）；v13 全量精确 0、max NCC 0.92586、无 ≥0.95、4 对 0.90–0.926 的 top 目检为不同画面。**未发现 ISFire 与 A3 43/heat_core 的重复或近重**；但训练/调参仍须把 A3 43 全量（含 35 零热源图）与 ISFire 隔离，首轮只能标 dev/可行性，最终需独立盲测。
- 任何后续训练结果只报候选：不宣称验收、不改默认/blind、不把本报告的 5,004/7,511 当作 Zenodo 描述的 7,370/11,010；若需完整版另取 HF 并重新审计。

## 7. 局限与未做事项

- 仅数据预备：没有训练、没有推理、没有任何精度/召回验收结论；没有运行 YOLO 读取本数据集。
- 实测数据量 5,004 图 / 7,511 框少于 Zenodo 文字描述的 7,370 图 / 11,010 实例；这是该 record 实际 zip 的内容，未定位差异原因（可能为 minimal 版），也未下载 HF 完整版。
- 泄漏比对参考集仅限本地：curated 45（A3 43）+ unified_v13_clean_weak2 11,440 图（含 heat_core 195 图/260 框）。未比较 unified_v3 全量、其他火焰数据、外部盲测、用户私有图；未做语义 embedding 检索；跨数据集人工目检只覆盖 top 候选，不是全量审图。
- 近重筛查方法限制：候选生成规则为 dHash≤12 或 aHash≤8（64-bit 粗哈希，同类暗背景/火焰场景碰撞很多）；再用 32×32 灰度 NCC 与 top 对的像素 MAE 判定。大裁剪/旋转/调色重编码可能漏检；NCC 也可能把相似构图误报为近重。NCC≥0.97/0.99 是筛查阈值，不是官方定义；全量近重清单与人工复核仍需后续做。跨 split 近重已用高阈值证据+目检/MAE 证实（同一画面），故原始 val/test 不可当独立测试。
- 原始三 split 复用相同 `00_*.jpg` 文件名：不能按文件名判断重复；本报告用 SHA-256（字节级）+ dHash/aHash（候选）+ 32×32 NCC + top 对 RGB MAE（近重复）多级判定。另：同一近重对在 train/valid 的标签并不总一致（例：train/00_691 2 框 vs valid/00_100 1 框），说明数据内部还存在标注/拷贝噪声，需后续审计。
- 未系统审核图片内容/标注质量（框是否贴合火焰/烟雾、漏框、错类、非室内域）；类名/语义来自 data.yaml 与 Zenodo 描述；目检仅抽样（ISFire 近重/重复约 12 对、跨参考集 top 若干）。
- 未验证 A3/heat_core 本地参考缓存本身是否含重复或与 v13 其他图重复；该缓存为先前 `_localhash.py` 产物，仅作为对照。
- 未检查许可在再分发/论文使用上的具体义务（CC BY 4.0 需署名；引用 Zenodo record 与 PLoS ONE 论文），未另征求法律意见；zip 内无 LICENSE 文件。
- 本报告没有创建可直接训练的磁盘目录；manifest 仅是 JSON 文件名清单，需要后续显式 staging 才能运行训练。group-aware seed0 80/20 候选划分只保证 NCC≥0.97 候选近重组不跨 train/val，不是对其他相似性/泄漏的保证。

## 8. 文件与复现

- `D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\fusion\isfire_prep_r744.json`
- `D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\fusion\isfire_prep_r744.md`
- `D:\XHHinfo\projects\lab-safety-agent-v0.1\scripts\isfire_prep_r744.py`
- 复现命令：`python scripts/isfire_prep_r744.py`（只读 tmp 数据 + 本地参考缓存，重算全量 SHA/dHash/aHash，输出本 JSON/MD；不训练、不改数据）。

