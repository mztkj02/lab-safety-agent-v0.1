# A3 容器级本地检出基线（task-46）

- 日期：2026-12-19 · 执行人：a3-container-baseline · 分支 1218noon · CPU-only（torch 2.15.0+cpu / ultralytics 8.4.226 / rapidocr_onnxruntime 可用）
- 脚本：`scripts/a3_container_recall_baseline.py`（258 行，只读推理，含内存/时长守护）；明细：`reports/fusion/a3_container_recall_baseline.json`
- 命令：`.venv\Scripts\python.exe scripts\a3_container_recall_baseline.py`；lab  lanes 补跑一次独立重试（scratch 脚本 `D:\XHHinfo\tmp\a3_lab_retry.py`，守护阈值 1.6→1.2GB，其余逻辑同仓内脚本）
- 边界：未调任何云 API；未读 `data/real_ehs_blind_v1`（脚本对含 blind 路径硬断言拒读）；未改 src/、权重、配置；未提交 git。

## 1. 可用本地模型盘点（未下载任何东西）

| 权重 | 大小 | 内容 | 本次状态 |
|---|---:|---|---|
| models/lab_items_yolo.pt | 220MB | 自训 90+ 类实验室物品（meta mAP50 .916 / mAP50-95 .737） | 跑了 5/10 图（内存守护两次截停） |
| models/yolo11n.pt | 5.6MB | COCO 预训练（bottle/cup 作容器代理） | 全 10 图跑通 |
| models/chemeq25_yolo11n.pt | 26.7MB | chemeq25 微调 | 未跑（并发内存窗口紧，避免高内存） |
| models/heinsight_chemical.pt | 52MB | 化学名识别向 | 未跑 |
| RapidOCR（venv） | — | onnx 本地 OCR | 全 10 图跑通，RSS≈300MB |

样本：真实 EHS dev 6 张（`data/real_ehs_curated`，跨 NEFU24/25×2、SHU、UPC、BUCEA 来源）+ synth 4 张（flammable_near_heat_02/04、reagent_management_02/05，按 risk_type 粗参照；manifest evidence 字段为文件级乱码不可用）。实际读图：OCR 10/10、COCO 代理 10/10、lab_items 5/10。

## 2. 逐图结果（容器/热源视角）

| 图 | OCR框数(均conf) | lab_items_yolo | COCO代理 | 仓内人工粗标参照 |
|---|---|---|---|---|
| ehs_001 | 0 | 0 框 | bottle×2 (.85/.79) | 已知"上层两个试剂瓶"（storage_pilot_report.md:146）→ COCO 命中数吻合，lab 漏检 |
| ehs_005 | 1 ("D", .79) | 0 框 | bottle×1 (.28) | 已知"多个透明圆柱容器 .99"（real_ehs_probe）→ lab 漏检 |
| ehs_017 | 1 ("娃哈哈", .89) | 0 框 | bottle×2+cup (.27-.33) | 复核 yes；OCR 读到瓶身品牌字，与 COCO 瓶框互证；lab 漏检（centrifuge 在类表内仍 0） |
| ehs_027 | 0 | safety_shower×1 (.71) | 0 | 复核 high 争议"仅见纸箱，无加热设备"→ 疑似 FP（无 bbox 金标，存疑记录） |
| ehs_033 | 6 (.938) | three_neck_flask(.62)+conical_flask(.51) | bottle/cup×9 (≤.65) | 三格拼图通报；OCR 读通的是**图内通报文字**（"…加热炉上放置杂物试剂叠放、混放…"）而非瓶签 |
| ehs_037 | 0 | **未跑**（守护截停） | 0 | router_audit 记录 raw .34 test_tube_holder；本图本可复核该点，遗憾 |
| synth_fnh_02 | 1 ("COD") | 未跑 | bottle×1 (.28) | 场景定义含酒精灯+乙醇瓶 → 三 lane 均未检出热源 |
| synth_fnh_04 | 0 | 未跑 | cup+bottle×2 (.27-.29) | 场景含浓硝酸桶 → 弱命中 |
| synth_rm_02 | 1 ("CC", .51) | 未跑 | bottle×6 (.54-.76) | 场景=试剂瓶排 → COCO 计数吻合 |
| synth_rm_05 | 0 | 未跑 | cup×1 (.93) | 桶被读成杯（代理类粒度粗） |

关键数：真实 6 图上 lab_items_yolo 容器+热源合计 2 框（全在 ehs_033，conf .51/.62）；**热源/active 状态 0 检出**（6 真实+4 synth 均无）；OCR 试剂关键词命中 0/10。

## 3. 是否可用 & 成本

- 推理本身不重：lab 模型加载 1.2s、单图 0.11-1.6s、峰值 RSS≈810MB；OCR 单图 0.6-3.7s、RSS≈300MB；COCO 单图 ≤0.08s。**阻塞是并发内存而非算力**：运行时全机 avail 仅 1.5-2.2GB（DSH 自身 ~4.7GB + 队友并发），1.6GB 守护两次截停 lab lane（第一次 1/10，重试 5/10），已如实记入 JSON blocks。
- 结论：管线可用、权重在位、脚本可复跑；**但检出质量不达标**——低分辨率真实图（260-400px）上 lab_items_yolo 对试剂瓶/器皿大面积漏检，疑似域差（训练集以清晰图为主）叠加 conf=0.25 一刀切；COCO 代理反而在 6/10 图给出容器存在性信号；OCR 只能读拼图类高分图里的通报文字，读不清瓶签。

## 4. 与 A3 方案的差距

1. A3 要的"容器级证据"目前只能到**存在性代理**（bottle/cup 框 + lab_items 偶发精确命中），到不了"哪瓶是什么试剂、是否敞口、热源是否 active"。
2. 热源 lane 整体缺失：lab 类表有 alcohol_lamp/hot_plate 等 11 类但 5 图 0 检出；COCO 无对应类。active 与否更是无标注体系支撑。
3. 无 bbox 金标使"漏检 vs 图上真没有"无法定量归因（ehs_027 的 safety_shower 即无法判定 FP/TP）。
4. 值得继续：这是零 API、分钟级成本的 recall 候选生成器雏形；**需要什么**——①真实图 100-200 张容器/热源 bbox+active 粗标（哪怕只标类别+位置）②安静窗口或 GPU 把 10 张跑满复核 chemeq25/阈值影响 ③高分辨率原图或局部放大（repo 已有 ppe_zoom.py 先例）才能救 OCR 瓶签路线。

## 5. 未做 / 局限

- 无真实容器 bbox 金标，对照全靠仓内既有报告粗标 + 场景定义，不能外推 recall/precision 数字。
- lab lane 未跑满（ehs_037 + 4 张 synth 缺）；chemeq25、heinsight、tiled 方案未跑；rfdetr 权重不在仓内。
- 目视粗标未做：当前执行路由（Qwen3.8-Flash）不支持图像输入，read_image 被拒，改以 T01 人工复核/路由审计/known-report 为粗标参照。
- 未动任何模型文件/阈值/数据；未提交 git。

## 6. 下一步建议

1. 夜间/无并发窗口直接复跑 `scripts/a3_container_recall_baseline.py`（脚本已支持中断续存 JSON），补齐 lab lane 10/10。
2. 给 real_ehs_curated 里"图内可验证"19 张（T01 名单）做容器/热源粗 bbox 标，A3 的 recall 评测才有分母。
3. 若继续容器路线：先测 conf=0.10-0.15 + 逐类阈值（models/lab_items_yolo.thresholds.json 现值偏严，router_audit 已示 .34/.43 截框问题），再看是否需真实域微调。
4. OCR 瓶签路线建议降级：仅对高分辨率/放大 crop 启用，别在 260px 整图上花预算。


## 追加（round671）：内存窗口补跑完成 10/10，结论不变

- 之前两轮 `lab_items_yolo` 因内存守护（默认1.6GB）只跑5/10或1/10；本轮无并发、全机 avail≈2.23GB 时用 `A3_MIN_AVAIL_GB=1.0`（脚本新增 env 覆盖，**默认仍1.6**）重跑，**blocks=0，OCR/COCO/lab 三 lanes 全部 10/10**；JSON 已更新为完整轮（generated_at 2026-12-18T22:47:42Z）。
- 真实 EHS 6张 `lab_items_yolo` 仍：`ehs_001/005/017/037` **0 框**，`ehs_027` 1框 safety_shower .714（疑似FP），`ehs_033` 2框 three_neck_flask .616 + conical_flask .510；**热源/active 全部0**。真实图结论与首轮一致，非内存偏差。
- 新补齐的 synth 4张: `synth_flammable_near_heat_02`: vessel×4 (.947/.862/.731/.536)；`synth_flammable_near_heat_04`: biosafety_cabinet×1 (.532)；`synth_reagent_management_02`: 0框；`synth_reagent_management_05`: vessel×1 (.877)。说明标签有“vessel”类但真实EHS域未泛化。
- OCR/COCO proxy 结果与首轮一致（OCR试剂关键词0/10；COCO容器代理真实图有 bottle/cup 但类别粒度粗）。
- **仍然：现有 lab_items_yolo 达不到真实EHS容器/热源证据要求；A3硬前提是真实容器/热源bbox+active人工标注（模板已备），不是再调一个置信阈值。**
- 全量回归/上线均不受（脚本未接pipeline，零API）。
