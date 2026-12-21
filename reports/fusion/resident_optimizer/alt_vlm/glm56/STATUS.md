# STATUS · glm-bbox-56-r819（GLM-4V-flash 56 张容器 bbox 评估票）

- 本轮：GLM-4V-flash 对 merged_boxes_r786 的 56 张独立集逐图输出 container-only tight bbox；AP50 按 r817 同口径（439 container，AI GT 未用户确认，非 gold）。
- 结果：**GLM-only AP50 0.0000 / TP 1 / preds 140**（v3 0.3366 / TP 180 / 567）；56/56 HTTP+解析成功，47/56 有框，9 图零框，142 原始框→2 个全零框丢弃。
- 失败性质：等距网格/模板假框（commons_293、labshield_164_head）、单瓶只框局部（risk_044 IoU .21）、空图误报（risk_136）；140 框中 77.9% best IoU<0.1，≥0.5 仅 1 个。3 变体×8 图探针 0 TP（最高 IoU .425）。
- 融合：v3 anchor + GLM only-new 最好 .3366（+0 TP，preds 567→707，精度降）；v3+YOLO.7 + GLM 最好 .3673 仅当 th=.99（+0 TP）；WBF v3+GLM .3346；GLM anchor .1940；GLM 高权重掉点（.1965 / .2239）。
- 结论：**不能当 56 票、不能入 bbox 融合**；仅可用于不要求像素定位的语义审计（如 eval_panel）。评估票/not acceptance。
- 产物：run_glm56_r819.py / eval_glm56_r819.py / probe_prompt_variants_r819.py / make_overlays_r819.py；glm56_preds_r819.json / glm56_eval_r819.json / glm56_per_sample_r819.csv / raw/ / sent/ / overlays/；报告 `glm56_bbox_r819.md`。
- 边界：只写 `reports/fusion/resident_optimizer/alt_vlm/glm56/`，未 commit；未改本目录外文件。
