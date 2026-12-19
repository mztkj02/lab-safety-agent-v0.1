# PPE/HB1204 数据 + 模型 pilot（task-84；工地域自测；非 EHS 验收）

**一句话**：工地域 PPE 数据自测 pilot：HB1204 下载/校验/划分已完成，模型训练或评估尚未完成（见正文）；**非真实 EHS 验证、非验收、不改默认。**

- 生成时间：2026-12-19T19:37:01+08:00；工作目录：`D:\XHHinfo\tmp\ppe_pilot_r744`；复现：`python scripts/ppe_data_pilot_r744.py all --train-limit 320 --epochs 6`（或分 stage 运行）。
- 边界：**工地域（施工/通用 PPE）公开数据自测**；非真实 EHS/实验室验证、非人工金标、非盲测、非验收、非端到端 PPE 缺失检测；不改默认/配置/模型注册表；无 git commit/push。

## 1. 数据来源与下载

- 数据集：`HB1204/PPE_Detection`（HF 镜像 `https://hf-mirror.com/datasets/HB1204/PPE_Detection`），Roboflow 源：https://universe.roboflow.com/himanshu-bharati/ppe_dectection-dtt4q/dataset/4（v4，workspace `himanshu-bharati`，project `ppe_dectection-dtt4q`）。
- 许可：**CC BY 4.0**。证据：HF card `license: cc-by-4.0`；`data.yaml` `roboflow.license: CC BY 4.0`；`README.dataset.txt` License: CC BY 4.0。`gated=False`，`private=False`；**未登录、未注册、未用 token/key**。
- 版本：HF commit `4d3c001e39d071a5e0f6f9b8c962a8456afcbd58`；`usedStorage≈244.1 MB`；本地实占 **126.0 MB**（3086 图 + 3086 标签 + 元数据）；siblings=6178。
- 方法：git clone --depth 1 with GIT_LFS_SKIP_SMUDGE=1 for labels/metadata; direct GET of LFS images from hf-mirror.com (modest concurrency)；最终失败 **0** 个。
- 过程（如实记录尝试）：
  - huggingface_hub.snapshot_download via hf-mirror.com was probed first: ~7/6178 files in 21 s, too slow (per-file overhead), aborted.
  - Parallel direct GET (24 workers) fetched ~3000 image files quickly, then hf-mirror returned HTTP 429 on small text (resolve-cache) files; aborted that burst.
  - Git clone (single request) retrieved all 3086 labels/metadata; a 10-worker direct GET retrieved the remaining images with retries; 0 final failures.
- 官方 `huggingface.co` 直连 API 不可达；`hf-mirror.com` 可用。镜像小文件端点突发请求会回 HTTP 429，故标签用 git clone 一次取回、图片低并发 GET。
- 原数据自带划分：train 2717 / valid 115 / test 254；三份图/标签均齐全。

## 2. 标签格式、类别与质量抽查

- 标签：YOLO txt，每行 `class_id cx cy w h`（归一化，cx/cy 为框中心）；11 类。总图 **3086** / 标签 **3086** / 框 **24885**；空标签 **0**；格式错误行 **0**；图/标签缺失/错配 **0**。
- 归一化/越界检查（全部 24885 框）：坐标 min=0.0、max=1.0；越界(容差 1e-3) **0** 框；归一化自洽 **True**；最小宽/高/面积（按 576×576 px）：2.5 / 0.1778 / 7.1603 px²；<4px 宽 / <4px 高 / 面积<16px² 框数：3 / 11 / 4。
- 图像完整性：PIL verify 全部通过；尺寸 `{'576x576': 3086}`；模式 `{'RGB': 3086}`（README：auto-orient + resize 576×576 stretch）。
- 完全重复（按字节 md5）：1 组 / 2 图。
- 增强兄弟图：**1275 个源图 stem → 3086 图**；每 stem 图数分布 `{'1': 369, '2': 1, '3': 905}`（README：随机 shear 生成 3 个版本；文件名 `<源图>.<ext>.rf.<hash>.jpg`）。原 Roboflow 划分中跨 split 的 stem 数=**0**。

| id | 类名 | 总框 | 总图 | 原train框 | 原valid框 | 原test框 | 新train框/图 | 新val框/图 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | Boots | 3356 | 1439 | 2965 | 123 | 268 | 2823 / 1190 | 533 / 249 |
| 1 | Gloves | 3144 | 1540 | 2794 | 104 | 246 | 2609 / 1267 | 535 / 273 |
| 2 | Goggles | 1158 | 1057 | 1041 | 39 | 78 | 948 / 859 | 210 / 198 |
| 3 | Hardhat | 3674 | 2247 | 3204 | 155 | 315 | 3067 / 1829 | 607 / 418 |
| 4 | NO-Gloves | 1202 | 515 | 1056 | 42 | 104 | 875 / 385 | 327 / 130 |
| 5 | NO-Goggles | 931 | 591 | 830 | 34 | 67 | 717 / 457 | 214 / 134 |
| 6 | NO-Hardhat | 1100 | 633 | 983 | 36 | 81 | 854 / 487 | 246 / 146 |
| 7 | NO-Safety Vest | 1786 | 944 | 1581 | 64 | 141 | 1394 / 724 | 392 / 220 |
| 8 | None | 250 | 80 | 237 | 4 | 9 | 190 / 62 | 60 / 18 |
| 9 | Person | 4820 | 2907 | 4219 | 192 | 409 | 3938 / 2331 | 882 / 576 |
| 10 | Safety Vest | 3464 | 2253 | 3039 | 135 | 290 | 2907 / 1826 | 557 / 427 |

### 2.1 抽查 10 张标签（覆盖全部 11 类）

标注联系表：`D:\XHHinfo\tmp\ppe_pilot_r744\artifacts\sample_labels_sheet_r744.png`（PIL 重绘；类名来自 YOLO 标签，框来自归一化坐标；见 §2.2 目视核对结论）。

| # | 原split | 文件 | 源图stem | 框数 | 覆盖类 | 原始标签行（节选） |
|---:|---|---|---|---:|---|---|
| S1 | train | `image1289_jpg.rf.6ed3e3ed50c39d4c7db34907f5420ab9.jpg` | `image1289_jpg` | 21 | Gloves, Hardhat, NO-Gloves, NO-Goggles, NO-Hardhat, NO-Safety Vest, None, Person | 5 0.7996399176954733 0.5664994855967078 0.03562242798353902 0.025334362139917726<br>4 0.727880658436214 0.31464763374485594 0.05295138888888889 0.0718042695473251<br>4 0.8049125514403292 0.28744855967078187 0.05295138888888889 0.0718042695473251<br>…(+18) |
| S2 | train | `image242_jpg.rf.28c2f49dac2b1d2232fbc9cc3b7808a4.jpg` | `image242_jpg` | 6 | Boots, Gloves, Goggles, Person, Safety Vest | 2 0.6417824074074073 0.01844778806584361 0.29533179012345673 0.03689557613168722<br>0 0.4619405864197531 0.5675347222222222 0.16005015432098763 0.21804269547325106<br>0 0.3011188271604939 0.609619341563786 0.16639660493827158 0.2641782407407407<br>…(+3) |
| S3 | train | `image676_jpg.rf.7965c5677e1b89ed4a98a5d4fff155ce.jpg` | `image676_jpg` | 4 | Boots, Person, Safety Vest | 0 0.49056069958847737 0.9611175411522633 0.05205118312757209 0.07776491769547336<br>9 0.49512602880658435 0.5616833847736626 0.3002057613168725 0.8766332304526748<br>0 0.5522762345679012 0.9558545524691358 0.07469778806584376 0.08829089506172849<br>…(+1) |
| S4 | train | `image56_jpg.rf.65a0ee9f90b3c951f02629de4bdfb059.jpg` | `image56_jpg` | 7 | Boots, Gloves, Hardhat, Person, Safety Vest | 0 0.5381944444444444 0.8793402777777778 0.0859375 0.08940972222222222<br>0 0.4565972222222222 0.8550347222222222 0.05642361111111111 0.10503472222222222<br>1 0.4600694444444444 0.18836805555555555 0.058159722222222224 0.09722222222222222<br>…(+4) |
| S5 | train | `image890_jpg.rf.7ddc93471718f95a17cbd4ea512824ca.jpg` | `image890_jpg` | 8 | Boots, Gloves, Goggles, Hardhat, Person, Safety Vest | 0 0.47855581275720166 0.6448881172839507 0.1960519547325102 0.17323173868312758<br>0 0.5924961419753086 0.6701131687242798 0.16431970164609055 0.176536779835391<br>2 0.5480645576131686 0.149877829218107 0.19556970164609055 0.061715534979423836<br>…(+5) |
| S6 | train | `image626_jpg.rf.b3950ab53d0321dd9f54a7ba9dca19e6.jpg` | `image626_jpg` | 5 | Boots, Hardhat, NO-Safety Vest, Person | 7 0.6501736111111112 0.5121527777777778 0.4670138888888889 0.5407986111111112<br>9 0.6675347222222222 0.5 0.6440972222222222 1<br>0 0.5746527777777778 0.9027777777777778 0.1996527777777778 0.1605902777777778<br>…(+2) |
| S7 | test | `image1368_jpg.rf.524399b6b8d53882c9c2f5da65af6d7a.jpg` | `image1368_jpg` | 33 | Boots, NO-Gloves, NO-Goggles, NO-Hardhat, NO-Safety Vest, Person | 5 0.9513888888888888 0.2951388888888889 0.027777777777777776 0.013020833333333334<br>9 0.7265625 0.34375 0.06076388888888889 0.1701388888888889<br>7 0.3715277777777778 0.4444444444444444 0.1935763888888889 0.2725694444444444<br>…(+30) |
| S8 | train | `image358_jpg.rf.bf8d0459c7be5f02b4c2466185a02753.jpg` | `image358_jpg` | 8 | Boots, Gloves, Goggles, Hardhat, Person, Safety Vest | 1 0.6304205246913581 0.6071437757201646 0.09596836419753095 0.0929912551440329<br>0 0.6214506172839506 0.8223443930041152 0.1976080246913582 0.15399305555555542<br>1 0.5143518518518518 0.6520318930041152 0.08051697530864191 0.08200874485596701<br>…(+5) |
| S9 | train | `image807_jpeg.rf.42383086a67b3f277da43ecf2f16763a.jpg` | `image807_jpeg` | 2 | Hardhat, Safety Vest | 3 0.4774305555555556 0.2916666666666667 0.09722222222222222 0.1284722222222222<br>10 0.5564236111111112 0.5 0.1909722222222222 0.2986111111111111 |
| S10 | test | `image815_jpg.rf.76c79756b8a998e9b3c5a826be76805e.jpg` | `image815_jpg` | 2 | Hardhat, Safety Vest | 3 0.7170138888888888 0.1154513888888889 0.1527777777777778 0.09722222222222222<br>10 0.7213541666666666 0.4696180555555556 0.3246527777777778 0.4375 |

### 2.2 抽查结论

- 10 张样本覆盖全部 11 类（Boots/Gloves/Goggles/Hardhat/NO-Gloves/NO-Goggles/NO-Hardhat/NO-Safety Vest/None/Person/Safety Vest）；框均落在图像内，标签类别与画面可见对象相符（标注联系表目视抽查）。
- 标签为归一化 xywh；全量解析 0 格式错误、0 空标签、0 越界；类别 id 均在 0..10，名称顺序取自 `data.yaml`。
- 需注意：`None` 类（250 框/80 图）语义不明确（有框对象，非背景）；`NO-*` 是显式负类目标框，不是规则。

## 3. 划分（按源图分组 80/20 seed0）与泄漏审计

- 主划分算法：group by source image stem (filename before '.rf.'), sorted, random.Random(0).shuffle(stems), first 80% stems -> train, rest -> val; all augmented siblings stay in the same split。seed=**0**，比例=**0.8**。
- 结果：**train 1020 stems / 2473 图；val 255 stems / 613 图**；跨划分重叠 stem=**0**、重叠图=**0**。
- 原划分在新划分中的去向：train 来自 {'train': 2180, 'valid': 94, 'test': 199}；val 来自 {'train': 537, 'valid': 21, 'test': 55}（合并了原 train/valid/test 后重分组，**原 test 不是独立 holdout**，仅分组 val 作评估）。
- **为什么不能按文件随机 80/20**：naive 按文件随机(seed0) → train 2468 / val 618 图；val 中有 **526 张（85.11%）** 的源图 stem 出现在 train；重叠 stem 442 个 → 严重增强泄漏。本 pilot 用**源图 stem 分组**避免。
- 生成的 YOLO 数据集：`D:\XHHinfo\tmp\ppe_pilot_r744\yolo`（images/labels 的 train/val；`data.yaml` 11 类；核对 {"train": {"images": 2473, "labels": 2473, "images_without_labels": []}, "val": {"images": 613, "labels": 613, "images_without_labels": []}}）。

## 4. 训练配置

- 状态：**running**；开始 2026-12-19T19:32:41+08:00；耗时 **None s**（约 0.0 min）。
- 模型/权重：YOLO11n，COCO 预训练 `D:\XHHinfo\projects\lab-safety-agent-v0.1\models\yolo11n.pt`（sha256 `0ebbc80d4a7680d1…`）。
- 数据：`D:\XHHinfo\tmp\ppe_pilot_r744\yolo_sub320`；训练图 **320 / 2473**；val 全量 **613** 图。子集策略：greedy rare-class coverage (>= min(available, 8) images per class), then seed-0 random fill; val is FULL grouped val。
- 超参：epochs=6（≤20），imgsz=640，batch=8，device=cpu，seed=0，deterministic=True，workers=0，val_during_training=False（训练中不跑 val，仅用最后一轮 last.pt 评估以节省 CPU 时间），optimizer=auto（ultralytics 默认），AMP=False。
- 环境：24 逻辑核 / Intel64 Family 6 Model 198 Stepping 2, GenuineIntel；torch 2.15.0+cpu，ultralytics 8.4.226。
- 训练速度：记录 None 个 epoch；每 epoch 用时见 JSON `training.epochs_logged`（均值 None s）。
- 权重：`None`（None B；sha256 `None…`）；只留 tmp，不入库/不注册。

训练子集类别覆盖（选中 vs 全训练集）：

| 类 | 选中图 | 选中框 | 全train图 | 全train框 |
|---|---:|---:|---:|---:|
| Boots | 153 | 399 | 1190 | 2823 |
| Gloves | 158 | 321 | 1267 | 2609 |
| Goggles | 113 | 129 | 859 | 948 |
| Hardhat | 236 | 445 | 1829 | 3067 |
| NO-Gloves | 56 | 135 | 385 | 875 |
| NO-Goggles | 66 | 109 | 457 | 717 |
| NO-Hardhat | 71 | 128 | 487 | 854 |
| NO-Safety Vest | 101 | 196 | 724 | 1394 |
| None | 16 | 46 | 62 | 190 |
| Person | 306 | 591 | 2331 | 3938 |
| Safety Vest | 233 | 425 | 1826 | 2907 |
- 失败/异常：`None`

## 5. 验证结果

- 评估集：`D:\XHHinfo\tmp\ppe_pilot_r744\yolo\images\val`，**613 图 / 4563 框**（分组 val 全量）；权重 `D:\XHHinfo\tmp\ppe_pilot_r744\runs\ppe_yolo11n_sub16\weights\last.pt`。
- **总体**：mAP50=**0.0201**，mAP50-95=**0.0057**；conf=0.25、IoU≥0.5、class-aware greedy matching（micro）：**P=0.0344 / R=0.0114 / F1=0.0171**；macro（有GT类）P=0.1457 / R=0.0116；ultralytics 原生 mp/mr（各类最佳F1点均值）=0.0389/0.1155。
- 时间：原生 val 84.0 s；predict(conf≥0.05) 64.5 s；总 150.1 s。

### 5.1 逐类指标（val）

| 类 | val GT框 | val图(含该类GT) | AP50 | AP50-95 | P@conf.25 | R@conf.25 | F1@conf.25 | 最佳F1(阈值) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Boots | 533 | 249 | 0.0024 | 0.0007 | — | 0.0000 | 0.0000 | 0.0037 (0.1) |
| Gloves | 535 | 273 | 0.0000 | 0.0000 | — | 0.0000 | 0.0000 | 0.0000 (0.05) |
| Goggles | 210 | 198 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 (0.05) |
| Hardhat | 607 | 418 | 0.0208 | 0.0069 | 0.6250 | 0.0082 | 0.0163 | 0.0668 (0.05) |
| NO-Gloves | 327 | 130 | 0.0001 | 0.0000 | 0.0025 | 0.0031 | 0.0028 | 0.0039 (0.4) |
| NO-Goggles | 214 | 134 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0012 (0.1) |
| NO-Hardhat | 246 | 146 | 0.0001 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 (0.05) |
| NO-Safety Vest | 392 | 220 | 0.0066 | 0.0025 | — | 0.0000 | 0.0000 | 0.0051 (0.05) |
| None | 60 | 18 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 (0.05) |
| Person | 882 | 576 | 0.1320 | 0.0359 | 0.4000 | 0.0023 | 0.0045 | 0.0738 (0.05) |
| Safety Vest | 557 | 427 | 0.0594 | 0.0168 | 0.1384 | 0.0790 | 0.1006 | 0.1167 (0.1) |

### 5.2 置信度扫描（P/R/F1，IoU≥0.5，micro）

| conf | pred框 | TP | FP | FN | P | R | F1 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.05 | 20388 | 212 | 20176 | 4351 | 0.0104 | 0.0465 | 0.0170 |
| 0.10 | 7304 | 126 | 7178 | 4437 | 0.0173 | 0.0276 | 0.0212 |
| 0.15 | 3711 | 88 | 3623 | 4475 | 0.0237 | 0.0193 | 0.0213 |
| 0.20 | 2258 | 65 | 2193 | 4498 | 0.0288 | 0.0142 | 0.0191 |
| 0.25 | 1510 | 52 | 1458 | 4511 | 0.0344 | 0.0114 | 0.0171 |
| 0.30 | 1070 | 44 | 1026 | 4519 | 0.0411 | 0.0096 | 0.0156 |
| 0.40 | 552 | 34 | 518 | 4529 | 0.0616 | 0.0075 | 0.0133 |
| 0.50 | 279 | 16 | 263 | 4547 | 0.0573 | 0.0035 | 0.0066 |
| 0.60 | 133 | 8 | 125 | 4555 | 0.0602 | 0.0018 | 0.0034 |
| 0.70 | 54 | 3 | 51 | 4560 | 0.0556 | 0.0007 | 0.0013 |
| 0.80 | 19 | 3 | 16 | 4560 | 0.1579 | 0.0007 | 0.0013 |
| 0.90 | 2 | 1 | 1 | 4562 | 0.5000 | 0.0002 | 0.0004 |

### 5.3 结果解读

- AP 是阈值无关的排序质量；P/R/F1 是 conf=0.25 单点操作结果（micro 汇总框；macro 对类等权，受稀有类影响大）。
- 这是同源工地域 val 的自测，未与 COCO/其他基线做公平对照，也没有 EHS 复核；数字只用于证明流程可行/发现类别薄弱点，不可外推为 EHS 性能或验收结论。
- NO-Hardhat/NO-Safety Vest 等与施工场景强相关；实验室需要不同 taxonomy（手套/护目镜/实验服等），『未戴』需规则/可见性判断，不能只看 NO-* 类框。

## 6. 局限（不可宣称）

- 工地域数据（Roboflow 工地/通用 PPE 场景）≠ 实验室 EHS 场景：背景、人员/着装、拍摄距离/视角分布不同，领域差距未测。
- HB1204 11 类：Boots, Gloves, Goggles, Hardhat, NO-Gloves, NO-Goggles, NO-Hardhat, NO-Safety Vest, None, Person, Safety Vest；不含 lab_coat、face_shield、respirator 等实验室常见 PPE；'None' 类语义不明确（250 框/80 图）；'NO-Safety Vest' 针对工地背心而非实验室。
- Roboflow 导出：576×576 拉伸 resize + 每源图随机 shears 生成 3 个增强版本；本 pilot 按源图 stem 分组划分防增强兄弟图泄漏；按文件随机 80/20 会严重泄漏（实测 526/618 val 图与 train 同源，见 §3）。
- 许可 CC BY 4.0（须署名/注明改动；商用条件与合规请自行确认，本 pilot 不做法律意见）；来源 Roboflow Universe himanshu-bharati/ppe_dectection-dtt4q v4，经 HuggingFace HB1204/PPE_Detection 镜像。
- 训练为 CPU 小预算 MVP：只用部分训练图与有限 epochs，未做超参搜索/多 seed/交叉验证；val 来自同一数据源同分布，不是外部 holdout。
- mAP/P/R 只描述目标框检测，不是 PPE 缺失事件召回/FPR；未定义 EHS 合规规则，未做阈值部署校准。
- 原 Roboflow train/valid/test 被合并后重新分组，原 test 不是独立 holdout；仅分组随机 val 作评估。原划分自带 valid 仅 115 图 / test 254 图且与 train 同源增强分布，不宜单独当验收。
- NO-Gloves/NO-Goggles 等显式负类框可能只覆盖明显违规/特定视角；『没检出 NO-* 框』不能推断合规，『没检出正类框』也不自动等于缺失（可能遮挡/画面外/漏标）。
- 未做多人标注一致性/标注错误率抽检；只验证了坐标/格式/图片完整性与 10 张目视抽查。

## 7. 后续如何用于真实 EHS（需要人/规则/数据）

1. 本报告只能证明：工地域公开 PPE 数据的下载、标签自洽性与一个小模型自测流程可行；不能证明实验室 EHS 场景 PPE 漏检性能。
2. 真实 EHS 需要 EHS 人工标注的 PPE 框（按实验室场景：手套/护目镜/实验服/面屏/呼吸防护等）并明确『缺失 PPE』规则与可见性/遮挡/画面外边界；HB1204 的 NO-* 仅为显式负类框，不等价于 EHS 规则。
3. 需 EHS 提供：①目标 PPE 类别表与映射（HB1204 11 类 → 实验室 EHS 类型；缺 lab_coat/face_shield/respirator）；②≥40–60 张 EHS 场景人工确认框/类别及缺失标记（双人/仲裁），独立 holdout 不参与选型；③可解释漏检规则（正类缺失 + 可见性 + 画面外/遮挡排除）；④预注册指标（missing-PPE recall、正常场景 FP 率）与阈值。
4. EHS 数据/规则到位前，本权重只可作 shadow/研究候选，不进入默认模型链、不用于自动告警/自动确认、不替代人工。
5. 可复用本 pilot 的数据审计方法（源图分组防增强泄漏、bbox 归一化/越界检查、显式 NO-* 类审计、阈值扫描口径）与训练评测脚本；权重留 tmp，不入库。

## 8. 结论与建议

- **建议**：HOLD as research/MVP evidence only: worker-domain pilot supports data integrity and a runnable baseline; NOT for default, NOT acceptance, NOT an end-to-end PPE-missing claim. Next: EHS-labelled PPE boxes/rules + independent holdout + shadow-only evaluation.
- 若 Lead/用户需要 EHS 级结论：先提供 EHS 人工 PPE 框/规则/独立 holdout；本 pilot 不足以也不应替代该步骤。

## 9. 产物清单

- 脚本：`D:\XHHinfo\projects\lab-safety-agent-v0.1\scripts\ppe_data_pilot_r744.py`
- 报告 JSON：`D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\fusion\ppe_data_pilot_r744.json`
- 报告 MD：`D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\fusion\ppe_data_pilot_r744.md`
- 工作目录：`D:\XHHinfo\tmp\ppe_pilot_r744`（raw 数据、repo_git、yolo、artifacts、runs、logs、状态 JSON；均 tmp，不入库）
- 标注抽查联系表：`D:\XHHinfo\tmp\ppe_pilot_r744\artifacts\sample_labels_sheet_r744.png`

_复现：`python scripts/ppe_data_pilot_r744.py all --train-limit 320 --epochs 6`（或分 stage）。数字来自本次运行状态 JSON；脚本只读公共数据，无登录/无 token。_
