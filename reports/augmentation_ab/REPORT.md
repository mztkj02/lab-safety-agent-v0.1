# unified_v4_clean_aug236 数据交付

- 数据集：`D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_aug236`
- 构建脚本：`scripts/build_augmented_split.py`
- 基础划分：`D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2`（strict_v2）
- 选中：**236/331 accept-after-quarantine**；原 accept 356，quarantine 25，reject 164（reject 与 quarantine 候选图像/标签均未打开、未复制、未修改）。
- 过滤链：331 accept-after-quarantine → 246 source hash 命中 strict train → 236 按原配额选中；strict 缺失来源 85，配额未用满 10。
- train：8448（strict 8212 + 236）；val：2161；test：933。
- 配额策略：保留原七类配额，某类 eligible 不足时只减少该类，不重分配名额；因此本批最多 236 张。

## 类别配额

| 类别 | 配额 | accept | 选中 | strict train 图 | 新增目标实例 |
| --- | ---: | ---: | ---: | ---: | ---: |
| sand_core_funnel | 46 | 54 | 46 | 30 | 46 |
| narrow_mouth_bottle | 15 | 54 | 15 | 51 | 21 |
| spatula | 60 | 62 | 60 | 67 | 139 |
| pear_shaped_separatory_funnel | 48 | 51 | 48 | 139 | 48 |
| centrifuge_tube | 22 | 43 | 22 | 13 | 63 |
| culture_dish | 27 | 42 | 27 | 45 | 28 |
| dropper | 18 | 25 | 18 | 158 | 40 |

## 变换多样性

| 变换 | 选中 |
| --- | ---: |
| rotation | 45 |
| brightness | 37 |
| contrast | 43 |
| blur | 5 |
| scale | 31 |
| occlusion | 36 |
| perspective | 39 |

## 验证结果

- 状态：**passed**；37/37 项检查通过。
- 输出图片/标签：11542 / 11542；硬链接核验：11306；复制图片 SHA256 核验：236；标签 SHA256 核验：11542。
- val/test 文件集合与 strict 完全一致；val/test 图片全部为硬链接，未解码、未视觉读取、未单独重读字节。
- 新增图 vs val/test：SHA256 泄漏 0；dHash Hamming=0 泄漏 0；来源组重叠 0。
- strict 源文件 size/mtime 未变；未启动训练；未评估 test。

## 主要文件

- `data.yaml`：90 类顺序不变，path 指向新数据集。
- `selected_augmentations.csv`：236 条选择明细（类别、变换、来源、输出路径、SHA256、dHash）。
- `reports/augmentation_ab/selected_augmentations.csv`：同内容提交副本，SHA256 与数据集内文件一致。
- `image_manifest.csv`：11542 张图片及标签的完整 SHA256 清单。
- `SHA256SUMS.txt`：数据、清单、图片和标签的校验和。
- `manifest.json`：数量、配额、来源哈希、存储策略和安全边界。
- `reports/augmentation_ab/validation.json`：逐项验证结果。
- `reports/augmentation_ab/leakage_report.json`：泄漏复核。
- `reports/augmentation_ab/AB_PLAN.md`：A/B 训练与评测方案。

## 注意

strict 图片使用硬链接以节省空间并保证 val/test 字节一致；**不要原位编辑输出图片**，否则会同时改动 strict 基线 inode。标签和 236 张新增图片是独立副本。
