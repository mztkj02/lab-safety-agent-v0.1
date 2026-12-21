# 干净bbox训练集逐图标注 r789（Kimi-K3.1-Pro·同济；637张；非GT/只训练）

- 目的：为用户叫停旧v13弱标签后的**新来源干净训练集**。每张图都由Kimi逐张看原图并标框；不沿用旧标签。**只用于训练，不是人工GT/不是验收**；holdout r785 71张已全部排除（637池不含其id/sha）。
- 逐张必读：read_image原图（不要只看文件名/标题猜）；每张输出boxes（可空）+uncertain+notes。
- 类别（只用这两个）：
  * container：独立可单独使用的容器（试剂瓶/储液瓶/洗瓶/烧杯/锥形瓶/圆底烧瓶/多颈烧瓶/容量瓶/试管/离心管/量筒/量杯/小瓶/广口瓶/细口瓶/瓶罐等）；**不计**仪器本体、冷凝管、漏斗/分液漏斗、培养皿/表面皿、管路、夹具/铁架台、试管架、移液枪/滴管、耗材、食品盒/餐具。
  * heat_source：加热装置本体（本生灯/酒精灯/热板/加热套/水浴锅等；一装置一框；注明active线索：火焰/通电/热板指示灯）。多火焰小罐逐个框。
- 框：原图像素xyxy整数 [x1,y1,x2,y2]，x1<x2<=width,y1<y2<=height；紧贴目标；遮挡只框可见部分也可，但不要猜完全看不见的；看不清放uncertain（approx_xyxy+reason）。
- 每图box_id=批次内唯一，建议 `<sample_id>_c01` / `_h01`。
- 每批输出 `reports/fusion/clean_bbox_annotation_r789/parts/batch_NN_boxes.json`：
  {"annotator":"Kimi-K3.1-Pro (Tongji)","schema":"clean-bbox-train-r789-v1","batch":NN,"n":20,"not_gold":true,"purpose":"training_only","items":[{"sample_id","width","height","boxes":[{"box_id","label","xyxy","type","desc","confidence"}],"uncertain":[{"label","approx_xyxy","reason"}],"notes"}]}
- 写完用python或PowerShell自校验：n=20、sample_id与roster完全一致、box_id唯一、label枚举、坐标合法；报告 VALIDATION_OK。
- 无目标容器/热源→boxes=[]并在notes写"no target container/heat_source visible"；不要硬凑。
- 纪律：只读自己batch roster + 原图 + 本协议；不读holdout/gold/其他batch；不改其他文件；不commit；先team_chat post `[接活] clean-bbox r789 batchNN`，完成post `[完成] ...`+handoff。
