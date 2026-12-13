# Targeted candidates review — 结果摘要

- 审查对象：data/targeted_candidates 全部 191 张（16 张 contact sheet 逐一目检 + 15 张全分辨率复核）
- approved **130** / rejected **49** / needs_review **12**

## 每类可立即标注数与缺口（目标 10/类）

| 类别 | approved | needs_review | 缺口 |
|---|---:|---:|---:|
| sand_core_funnel | 1 | 0 | 9 |
| smoke | 2 | 1 | 8 |
| centrifuge_tube | 10 | 1 | 0 |
| culture_dish | 15 | 2 | 0 |
| flame | 12 | 0 | 0 |
| gloves | 14 | 2 | 0 |
| goggles | 10 | 2 | 0 |
| lab_coat | 12 | 1 | 0 |
| narrow_mouth_bottle | 12 | 0 | 0 |
| pear_shaped_separatory_funnel | 15 | 0 | 0 |
| person | 14 | 2 | 0 |
| spatula | 13 | 1 | 0 |

## 重点缺口

- **sand_core_funnel：仅 1/10（缺口 9）**——唯一候选 cand_0171 可用（装砂漏斗+砂流），下一轮检索建议：Büchner funnel sand、sand funnel experiment、foundry sand core。
- **smoke：2/10（缺口 8）**——0172 紫烟、0174 干冰雾可用；0173 蒸汽羽流与 0176 版画已拒。检索建议：chemical smoke experiment、fuming flask、ammonium chloride smoke ring。

## 预计人工标注时间

- 首轮标注（130 图，按难度加权+多实例折算）：约 **143 分钟**
- 双人背靠背 20%（26 图）：约 **29 分钟**；仲裁约 **20 分钟**
- 合计约 **191 分钟（≈3.2 小时）**；needs_review 12 张若仲裁后收编，另加 ~15 分钟。

## 同场次/同系列 split 警告（防泄漏）

- cand_0013、cand_0014
- cand_0049、cand_0050、cand_0051
- cand_0061、cand_0062
- cand_0123、cand_0124、cand_0125、cand_0126
- cand_0154、cand_0155、cand_0156、cand_0157、cand_0158、cand_0159
- cand_0163、cand_0164、cand_0165、cand_0166、cand_0167
- cand_0181、cand_0184

## 风险

- 6 张海报/插画在 goggles 类内集中出现，均已拒；若后续检索继续命中 NARA/Wellcome 海报，建议 collector 加 blacklist。
- person 类 11/14 来自两个同场次系列，场景多样性低，实际有效样本约 3-4 组。
- manifest.jsonl 有 1 行（cand_0132）author 字段编码异常导致严格 JSON 解析失败，图片本身可用。
- 0061/0062/0083/0098 含可识别人脸但类别非 person，已记录；发布数据集时按 license 署名即可。

## 下一步标注顺序建议

1. 先标 **smoke（2 张）+ sand_core_funnel（1 张）**，把缺口类的存量立刻入库；同时发起补采。
2. 标 approved 中的 hard/occluded（约 25 张）——这些决定模型在真实场景的召回。
3. 标 easy 产品照批次（可快速过）。
4. needs_review 12 张集中人工仲裁（多为隐私口径与非典型样本）。
5. 全部完成后按上面同场次组切 train/val，再拷贝进新版本训练集（本脚本不写训练集）。
