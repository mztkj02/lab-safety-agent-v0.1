# STATUS · minimax-bbox-56-r819（MiniMax-M3.1-Flash 56 张容器 bbox 评估票）

- 本轮：CommandCode 直连 `minimax/minimax-m3.1-flash`（`temperature=0.1`, `reasoning_effort=low`）对 `merged_boxes_r786` 的 56 张独立集逐图输出 container-only tight bbox；AP50 与 r817 同口径（439 container，AI 预标 GT，未用户确认，非 gold）。
- 结果：**MiniMax-only AP50 0.3226 / TP 189 / preds 620**（recall .4305, precision@full .3048）；v3 0.3366 / 180 / 567；GLM-4V-flash 另路 0.0000 / 1 / 140。配对 bootstrap Δ(MiniMax−v3) = −0.012，95% CI [−0.104, +0.075] → 同档略低、分不开。
- 成功率：**HTTP 56/56、JSON 解析 56/56**（0 重试、0 salvage、56/56 finish=stop）；44/56 有框，12 张零框；620 框；tokens 131,195；墙钟 320.7 s（并发 2）。
- 互补：MiniMax 相对 v3 新增 62 TP、相对 v3∪YOLO 新增 31 TP；v3∪YOLO∪MiniMax 覆盖 298/439（v3∪YOLO 267）。
- 融合（探索性，w/th 均在 56 张上选）：v3 anchor + MiniMax only-new w=.7 → **.3884**（+0.0518/+52 TP）；v3+YOLO(.7) anchor + MiniMax only-new w=.7@th=.7 → **.3893**（+0.0220/+28 TP）；greedy v3+YOLO(.7)+MiniMax w=.7 → **.4061**（+0.0393/+26 TP）。反例：w=1 等权 → .2881 / .2972（掉点）。
- 配置偏离：MiniMax `reasoning_effort=off` 被 400 拒；默认不传 effort 思考无界（6000/14000 reasoning、空 content、HTTP 524）→ 全部 56 张统一 `reasoning_effort=low` 重跑，默认档前 7 行存 `archive_default_effort/` 不参与评分。prompt/预处理与 GLM 那路逐字相同。
- 结论：**能当 56 张的独立模型评估票（非人工 GT / 非验收）；可作融合候选源（only-new, w≈.7），初步 +0.02~+0.05 AP50，但只是同 56 张 in-sample 探索信号，需冻结权重后另测；不可等权并入。** GLM-4V-flash 票不能用。
- 产物：`run_minimax56_r819.py` / `eval_minimax56_r819.py` / `analyze_minimax56_r819.py` / `make_overlays_r819.py`；`minimax56_preds_r819.json`、`minimax56_eval_r819.json`、`minimax56_analysis_r819.json`、`minimax56_run_status_r819.json`、`raw/`、`sent/`、`overlays/`、`archive_default_effort/`、报告 `minimax56_bbox_r819.md`。
- 边界：只写 `reports/fusion/resident_optimizer/alt_vlm/minimax56/`，未 commit；未改目录外文件；MiniMax 仅用于评估/审计。
