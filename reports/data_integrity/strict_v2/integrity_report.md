# YOLO 数据完整性报告

- 源数据：`D:\XHHinfo\datasets\lab-yolo\unified_v4_clean`
- 输出数据：`D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2`
- 生成时间：2026-12-11T08:29:17.052844+00:00
- 结论：**通过，可重训**；零训练类 1 个：vacuum_pump。

## 前后对比

| split | balanced 图片 | clean 图片 | 删除 |
| --- | ---: | ---: | ---: |
| train | 11061 | 8212 | 2849 |
| val | 2618 | 2161 | 457 |
| test | 933 | 933 | 0 |
| 合计 | 14612 | 11306 | 3306 |

## 泄漏检查

| 检查 | source（规范原图） | clean |
| --- | ---: | ---: |
| train/val SHA256 完全同字节 | 0 | 0 |
| train/val dHash 近重复（Hamming ≤ 2） | 524 | 0 |
| train/test SHA256 完全同字节 | 0 | 0 |
| train/test dHash 近重复（Hamming ≤ 2） | 198 | 0 |
| val/test SHA256 完全同字节 | 0 | 0 |
| val/test dHash 近重复（Hamming ≤ 2） | 55 | 0 |

- 规范原图数：14612；过采样副本 0；借图训练副本 0。
- 同一来源/同一原图跨 split 组：0 → 0。
- 同来源 CLIP 视觉/时间相邻跨 split 组：443 → 0（时间 gap≤3s；CLIP 组均值 cos≥0.88、末帧≥0.85；CTG 同视频帧 ID 同组）。
- 跨来源不可信 dHash≤2 碰撞：29 对；不计作可信泄漏，已单列并抽样确认不是同图。
- 完全同字节但标签不同的组：0；保留代表图标签，未合并互补框。
- 被忽略的非图片文件：{}（不复制到 clean）。
- 迁移图片：0；未把任何 val/test 图片移入 train。

## 删除原因

- `near_dhash`: 144
- `temporal_adjacent`: 2950
- `transitive_duplicate_group`: 212

## 零训练类

- `vacuum_pump`：clean train=0，val instances=2，test instances=0；仅保留在 val/test。

## 算法与边界

- SHA256 精确去重；64-bit dHash（9×8 灰度）Hamming≤2 仅在同来源内可信；时间/视觉组使用 CLIP 复核。
- 独立复核：547 项通过；16 页抽样视觉复核通过，未发现语义误并。
- 组内优先级：test > val > train；目标 split 内保留所有 SHA256 不重复的图片，只删跨 split 成员。
- 所有 `bal_*` 过采样副本与 `borrow_*` 借图副本在分组前删除；不做再平衡、不造增强图。
- 输出前重新读取所有输出图片与标签，复核 SHA256、dHash、类别顺序、组不跨 split 及源文件 size/mtime 未变。

## 剩余风险

- dHash only catches perceptual near-duplicates within the configured Hamming threshold; heavy crops, edits, or different views of one scene can evade it.
- Source/original grouping is inferred from unified filenames because per-image provenance metadata is absent; renamed files rely on SHA256/dHash instead.
- Temporal/visual grouping uses filename timestamps plus CLIP similarity; it can still over-merge or split difficult scenes and should be visually audited.
- When dhash_same_source_only is enabled, cross-source dHash collisions are reported as untrusted and are not treated as leakage by themselves.
- Exact-duplicate groups with conflicting labels keep one representative annotation set; complementary boxes in discarded labels are not merged.
- Output images are hardlinks to the read-only source when possible; do not edit output images in place. Labels are independent copies.
- 1 class(es) have zero clean train support and cannot be learned until real train-source data is added.
- No model training or metric evaluation was performed; this report establishes dataset integrity only.
