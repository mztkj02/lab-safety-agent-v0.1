# A3 容器box级proposal ensemble V2（不含lab_items；当前最佳容器proposal）

- 日期：2026-12-19 14:50；来源：**COCO yolo11n/s/m/l proxy（bottle/cup/wine glass）+ YOLO-World v2 l/m（lab_terms+broad_bottle prompts）**，**排除lab_items**（它在零GT图产生2个FP）。conf0.25/imgsz640/CPU，跨源贪心NMS IoU0.5；本地零API/training/blind/默认。
- 37容器GT图（GT241，7≈）：**TP151/FP19/FN90 → P88.82% / R62.66% / F1.7348**，anyhit23/26，零GT FP=0图0框；桶：0=—、1–3 17/26=65.38%、4–10 28/56=50.0%、>10 106/159=66.67%。
- **Go线核对（仅容器Go三项）**：R≥60 ✅、4–10桶≥50 ✅、零GT FP≤1 ✅；但**heat命中≥5/10未测/热源仍0–1/10**、**sampled box validity≥80%未验证**（无bbox GT）→ **部分Go，整体未Go；post-hoc dev、非独立holdout、非验收、非mAP**。
- 对比：无lab_items的COCO(n+s+m+l)+YW(l/m) 同池；纯COCO n+s+m+l R58.51%（P95.92%，零GT0，桶50/41.1/66.0）。
- 文件：`a3_bbox_proposals_v2.json`（43图raw boxes/proposals/来源）；`a3_coco_large_proxy_probe.json`（COCO s/m/l单lane与全池NMS扫描）；`a3_coco_large_proxy_subset_ablation.json`（源消融）；`a3_bbox_extended_teacher_sweep.json`（早一版扩池扫描）。
- 边界：重复框/框质量需用户bbox确认；无对象GT→无bbox IoU/mAP；7≈GT；avg P88.8、FP19为计数差，可能含叠框；高阈值0.9不可取（重复）；不据此改默认/宣称验收。

