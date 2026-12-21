# 二次复核预注册：高分辨率 3×3 切片复查（r833，2026-12-21 07:35）

## 0. 一句话
v3.1∪v3.2 并集在 r785 回溯 3/31=9.68%（保守漏报）卡在 3 个「弱可见证据」漏：
`labshield_164_head`(spill，4 版 prompt 均漏)、`labshield_082_head`(packaging，小烧杯口沿)、`epaextra_002`(packaging，低清+外部 caption)。
本轮不动主 prompt，试**二次复核器**：对每张原图做 3×3 重叠切片并放大到 ~1024px，用小而专的复核 prompt 逐片只查 spill / packaging，
把切片报出的 suspect 类型**并回**并集预测。看能否救回漏报、代价是多少新增阴性 FP。

## 1. 为什么要切片
- 三个漏都依赖小像素证据：164 的湿膜约 60px 见方、082 的小烧杯约 70–85px 宽、002 原图 640×480 还是旋转的。
- v3.2 全文 prompt 原图→164 把该处说成「极淡的哑光白环，无亮边/高光」、082 说「口沿连续光滑」→ 不是规则没写，是原图分辨率下看不见/看不见形态。
- 可行性小探针（**非评测**，只确认机制）：r833 探针把 164 的 220×170 区域放大 4×→ v3.2 全文 prompt 判 spill partial；
  082 的 180×180 放大 5×→ 判 packaging partial（同时多报了 spill）。2 次探针只说明「放大后模型能看见」，不能当分数。
- r785 已被 v3/v3.1/v3.2/并集的诊断与措辞设计使用 → 本轮同样只是**回溯调试**，不是独立验收。

## 2. 冻结不变
- 数据：`data/real_ehs_independent_holdout_r785/manifest.json` 71 张原图（同文件、同 sha）。
- gold / scorer：`scripts/evaluate_holdout_r777.py` 原样 import（`score`, `load_gold`, `load_predictions`）；不修改。
- 主预测：`v312_union_predictions_r785_statusfilled.csv`（v3.1∪v3.2 类型并集，原 status 回填）逐字不改；本轮只做「并回」。
- 模型：CommandCode `deepseek/deepseek-v4.1-flash`（latest），`reasoning_effort=off`，`temperature=0`，`max_tokens=700`。
- 只在 `reports/fusion/resident_optimizer/risk_recall/` 下写；不 commit；不打印 key；不调别的厂商模型。

## 3. 切片方法（对每张原图，与内容无关）
- 3×3 网格：`tileW=round(0.40*W)`，`tileH=round(0.40*H)`；x 起点 = {0, (W-tileW)//2, W-tileW}；y 同理；
  相邻切片重叠约 0.2W / 0.2H（边缘对象不会只落在裁切边）。坐标做去重；71 张每张 9 片（共 639 次调用）。
- 每片用 PIL LANCZOS 缩放到最长边 1024（小图放大可到 8×，大图适度缩小），存 jpg(q=90) 于 `zoom_r833/tiles/{sid}/r{i}c{j}.jpg`。
  tile 记录原图归一化坐标 (x0,y0,x1,y1) 到 `zoom_r833/tiles_manifest_r833.json`。
- 不做旋转归一（主 prompt 的「mentally rotate」由模型自己处理；切片旋转不改变内容）。

## 4. 复核 prompt（逐字；每片调用一次，只发这一片 + 本 prompt）
```text
你是实验室图像风险复核员。输入是某张实验室原图的一个局部放大切片（不是整图；原图其他区域在别的切片里）。只复核下面两类可见风险。

A. spill_or_obstruction（泄漏/阻塞）
算：台面或地面上可见自由液体、湿滩、液滴、汞珠；或一处局部的反光膜/水膜状斑——轮廓不规则，带亮白高光边/高光断口/亮斑，或与周围台面有明显明暗差。
不算：规则闭合、均匀的圆形干水渍环；均匀的整片台面反光；金属托盘或器皿表面的镜面反光；器皿内部的液体；纸张/标签印刷图案；陈旧污渍、锈斑、划痕；普通阴影。

B. packaging_damage（容器破损）
算：玻璃器皿的口沿/杯口/瓶口/管口/瓶身边缘可见凹缺、锯齿、参差崩边、不规则缺块、裂纹；或可见玻璃碎片。
不算：正常的导流嘴（规则连续的弧线尖嘴）；完整光滑的口沿；单纯的器皿反光/高光；裁切边缘造成的形状中断；失焦/模糊造成的轮廓不清。

判读要求：
- 只依据这张切片内确实可见的形态证据；不要猜化学品身份。
- 被裁切、遮挡、失焦导致看不清的，不算阳性证据；但若仍能看到上述形态证据，可以 suspect=true。
- 不确定时填 suspect=false，并在 evidence 里说明原因。
- evidence ≤60字，写清 位置 + 看到了什么（颜色/亮边/轮廓/断口等）。

只输出一个 JSON 对象，不要 markdown 围栏，不要别的文字：
{"spill_or_obstruction":{"suspect":true,"evidence":"..."},"packaging_damage":{"suspect":false,"evidence":"..."}}
```

## 5. 聚合与判定规则（先写死）
- 每片解析 `spill_or_obstruction.suspect` / `packaging_damage.suspect`（bool）。解析失败重试（最多 3 次，仍失败记 null 并在报告里列出，不静默补 0）。
- **any-tile 规则（主规则）**：某样本某类只要有 ≥1 片 suspect=true → `zoom_flags` 加入该类。
- 辅助报告（非主）：≥2 片同意；每类的切片命中数分布。
- 最终预测（并回）：`final_types = union_types ∪ zoom_flags`，`auto_decision_allowed=true`，`prediction_status = partial`（非空）或 `no`（空）。
  仅改「类型集合」，不改 union 原 CSV。
- 用 `evaluate_holdout_r777.score` 重算，报：保守漏报（misses_conservative / 31）、配对转移 union→union+zoom（hit→hit / hit→miss / miss→hit / miss→miss）、
  阴性自动 FP 样本数（原 13/40 → ?）、新 FP 样本 id、per-type TP/FN/FP、阳性上新增的错标类型、gap 违规、abstain。

## 6. 预注册的成败判据（回溯，非验收）
- 只有同时满足下面两条，才认为二次复核「值得继续做」：
  1) union∪zoom **保守漏报 ≤2/31**（从 3/31 至少救回 1 个）；
  2) 相比 union 的 13/40 阴性自动 FP，**新增 FP 样本 ≤5**（总样本级 FP ≤18/40）。
- 若救回 0 个，或新增 FP >5 → 记为负结果，不建议主线接；保留数据供下一轮改法。
- 不设「达标/验收」字样；所有数字仅 r785 回溯。

## 7. 已知偏差/限制
- 切片网格、复核 prompt 的措辞（尤其「规则闭合干水渍环不算 / 渐变亮边算」）是看过 3 个漏的图与 v3.2 的驳回文本后写的 → 过拟合风险高，必须用 fresh 独立集验证。
- 二次复核只查 spill / packaging 两类（因为 3 个残余漏都是这两类）；不是完整四类复核。
- 切片会丢全局上下文：可能把器皿裁切边/反光误当缺损 → 这正是要实测的 FP 代价。
- 成本：639 次小调用（约 9× 主路径调用数）；本轮只测效果，不算吞吐/成本收益。

## 8. 产物
- 本文件；驱动 `zoom_recheck_r833.py`；切片 `zoom_r833/tiles/`；逐样本结果 `zoom_r833/results/{sid}.json`；
  汇总 `zoom_r833/score_union_plus_zoom_r785.json`、`zoom_r833/report_r833.md`。
