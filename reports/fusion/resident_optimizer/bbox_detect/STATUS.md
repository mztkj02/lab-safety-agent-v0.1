# bbox-detect 常驻状态（更新 2026-12-22 08:00 CST，r901）

- **本轮 r901：终稿复盘 bbox 口径核对（只读）** → `retro_bbox_consistency_r901.md`：终稿 v2.1（07:49）的 bbox 数字（.3984 / 66.08% / 73.9% / 37.9% / .8451，旧尺退役、in-sample 非验收）与本线 manifest 一致，无需更正。唯一缺口：终稿未提热源专项（只有 GT 计数）→ 如需一句热源口径可取 r857/r858 的「pilot15 探索 .7783/.7866；56 仅 4 个不全 GT，不可用」。
- **r900：终稿清单** → `FINAL_MANIFEST_bbox_detect_r900.md`（+ `final_manifest_bbox_detect_r900.py`）：27 个主交付文件 present 27/27、25 项数字断言 25/25 pass（数字取自 JSON 产物，未重跑模型）。
- **r899：一页总账** → `BBOX_DETECT_SUMMARY_r899.md`（最终数字/边界/已排除方向/产物索引，给最终报告直接引用）。**没有新实验、没有调参。**
  - 主尺 GT v2（852 container，AI 非 gold）：best_r837 .3984（TP446/852）；r826 .3420；r817 .3390；gdino_base .3233；owlv2 .2914；yolo-world .2892；Kimi .2732；v3 .2167；qwen3-vl:8b .0782；tile56 .1181。clean52 .6954；dense4 .2712；oracle：Kimi+v3 47.8% / 六方法 66.08% / 全源 73.9%。硬线 90% 未达、NO-GO。
  - 旧尺（GT v1 439）已退役：.4674/.4852 仅作历史；+3px 在 GT v2 下 .3032（应关）。
  - 团队 12-22 03:xx 已 commit 8101ee2（P2 cleanup，4273 passed）；bench 的 P2（含 MB-01）已全修；我 r897/r898 的 MB-01 影响/复验与 r886 benchmark GT 口径均已落档。
- **r898：MB-01 修复后复验** → `mb01_fix_verify_r898.md`。
  - 队友 P2 修复已改 `src/model_benchmark_r878.py::detect_coordinate_scale`（01:54）：加 `xmax>=900 and ymax>=900` 才判 norm_0_1000。
  - 只读复验 56×3 套真实预测：v3/Kimi/best 都不再把 labshield_164_head 误判（修前 v3/Kimi 中招，AP −4.59pp/−3.99pp）；[950,100,990,200]@1920×1080 → pixel，[100,100,950,950] → norm。
  - 残留小边界：max<900 的 0–1000 归一化输出仍按 pixel（启发式固有；可用 scale_mode 手工选）。队友回归 `p2_tests_audit-bench.txt` 313 passed/2 skipped。
- **r897（用户 21:57 改向代码审查）→ 审计 P2 MB-01 在 benchmark56 的实测影响** → `mb01_scale_impact_r897.md`。
  - `src/model_benchmark_r878.py:154-176` detect_coordinate_scale 把合法像素框（整批 max∈[900,1000] 且长边>1000）误判 norm_0_1000；56 张中 10 张长边>1000 可能触发。
  - 实测：**v3 → labshield_164_head(max 991) 中招**：GT v2 AP50 .2157→.1698（−4.59pp），TP 242→221；**Kimi r837 同张** .2729→.2330（−3.99pp），TP 366→344；best_r837 不受影响。GT max 也 991。
  - 建议：修 MB-01（`mx<=longest` 即像素，别用 900–1000 判归一化）；对外「模型评测」准确率数字会被这张图自伤 ~4pp。未改 src。
  - 主线状态（23:30）：全量 pytest 3585 passed，commit d8d31e7 已做；用户不再追准确率，主线=逐行审计修 bug/UX。
- **r896：heat_source GT 缺框候选 sidecar** → `heat_gt_candidates_r896.json/.md/.py`。
  - 56 的 heat GT 仍只有 4 框（= GT v2 heat，r871 未改）；预测在 4 框外还有 2 个候选：**commons_308 bunsen_burner [70,480,190,580]**（目检清晰，high）与 **commons_321 白色方盒设备 [333,230,400,285]**（疑似 hot_plate，medium/low 需人判）。
  - **候选非 GT、未确认、不进任何 AP/验收**；人工确认 commons_308 后 heat GT → 5 框，heat AP 需重算。
  - 其他线状态：r895 qwen3-vl:8b 56/56 完成（GT v2 AP50 .0782 / TP115）；r886 benchmark56 仍内嵌旧 GT v1（UI r892 已注明并加入 GT v2 .3984；`data/benchmark56/benchmark.json` mtime 仍 17:25）。

> **r895 已完成（qwen3vl-56-resume，21:52）**：qwen3-vl:8b 56 张 bbox **56/56**（42→56，剩 14 张增量续跑 temp0.7/top_p0.8/presence_penalty1.5/seed1，14/14 JSON，wall 32m04s）；**GT v2 AP50 0.0782 / TP 115 / preds 368**（GT v1 对照 .1486 / TP112 / preds368；GT v2 dense4 .0042、clean52 .2316）；已 `ollama stop qwen3-vl:8b`（`ollama ps` 空，模型保留）。详见 `vlm_bench_r865/local_big/REPORT.md` §10；**勿重跑 / 勿重复评测**。

## 当前状态（先看这里）
- **本轮 r887：GT v2 下重评已有候选源** → `gtv2_candidates_r887.md/.json`（不调参、不新跑模型）。
  - GT v2 全 56 AP50：best_r837 .3984 | r826 .3420 | r817 .3390 | **gdino_base .3233** | owlv2 .2914 | yolo-world .2892 | kimi .2732 | v3 .2167 | tile56 .1181。
  - **dense4 AP：yolo-world .3071 > gdino_base .2950 > r817 .2782 > r826 .2776 > owlv2 .2758 > best_r837 .2712 > kimi .1298 > v3 .0873** → 开放词表多框源在极小瓶上更能打；旧尺权重可能不适合 GT v2（勿在 56 再调，只作诊断）。
  - 换尺后 gdino_base .2773→.3233（+4.6pp）而 v3 .3366→.2167；所有已有源并集 oracle GT v2 **630/852=73.9%**（dense4 372/568）。
  - r886：benchmark56 内嵌旧 GT v1；sidecar `benchmark56_gtv2_addendum_r886.json` 已备（未改 data/src/app）。data/benchmark56 截至 18:00 未变。
- 队友 TASKLIST_r891（18:08）：方法 1–4 试完未破局；评测 UI、可视化等仍待做。
- **本轮 r886：benchmark56 / 应用内评测的 GT 口径核对** → `benchmark56_gt_version_r886.md`。
  - `data/benchmark56/benchmark.json`（新，17:25）内嵌的是 **旧 GT v1（r786）**：439 container + 4 heat，与 r786 逐项一致（已验 == True）；`src/model_benchmark_r878.py` 优先读它 → 应用内 AP50 是旧尺。
  - 旧尺 vs GT v2：v3 .3366→.2167、Kimi .3157→.2732、r837 best .4674→.3984、+3px .4852→.3032（r871 重评）。→ 应用内若把旧尺 AP50 叫「准确率」会高估 4–12pp；UI 需带口径说明；heat 仅 4 个不全 GT 别展示为 AP。
  - 交付 sidecar（仅 bbox_detect）：`benchmark56_gtv2_addendum_r886.json`（56 图 container_gt_v2/heat_gt_v2 + changed 标记；439→852）、`build_benchmark56_gtv2_addendum_r886.py`。**未改 data/benchmark56、src、app**。
- 新目标：`reports/fusion/GOALS_r879.md`（17:45）+ `DESIGN_DECISIONS_r885.md`（用户 9 问答案：单机单人、人工复核可关、workers 默认 8、单次 $0.5、数据保留1天、exe、告警防抖连续2帧可调、没测过只警告）。
- **⚠ 新尺子：队友 `bbox_methods_r871/gt_repair/gt_v2_56.json`** —— 4 张 dense 图 container GT 被 AI 重标，56 图 **439 → 852** container（dense4 155→568；52 clean 不动；**heat 仍 4 框未变**）。GT v2 是 AI 重标非 gold。**旧尺 .4674/.4852 已过时**：GT v2 下 r837 best **.3984/TP446**、+3px 外扩 **.3032**（崩，不默认开）、六方法并集 oracle 563/852=66.08%（r871 报告 `bbox_methods_r871/gt_repair/gt_v2_r871.md`）。
- **本轮 r872：Kimi/v3 分解换 GT v2 尺** → `kimi56_decomp_gtv2_r872.md/.json`。
  - GT v2：both 201、仅 Kimi 165、仅 v3 41、都漏 **445** → Kimi+v3 oracle **407/852 = 47.8%**（旧尺 57.2%）；clean52 仍 75.0%（213/284，未变）；dense4 oracle 194/568=34.2%。
  - GT v2 的 dense4 里 **95.8%（544/568）是 max side ≤40px 极小瓶**（<20px 141、20–40px 403）；<20px 任一源只命中 38（27%），20–40px 174（37.9%）；Kimi 小框优于 v3（<20px 31 vs 14）。
  - heat GT 在 gt_v2_56.json 与 r786 坐标完全一致（4 框）→ r857/r858 热源结论不变；commons_308 bunsen 仍无 GT。
  - 队友 r871 其他新方法都是负结果：grid（.236 best，0–1000 归一化措辞略好但远低于）`bbox_methods_r871/grid/REPORT.md`；SoM `.1934` `bbox_methods_r871/som/REPORT.md`。未重做。
- **r858（热源续）：`heat_source_r858.md`**
  - 目检 r857 的 2 个 56 "FP"：commons_308 左下清晰 Bunsen burner（r786 heat GT 漏标）；commons_321 白色方盒设备（面板 1010，疑似 hot plate）→ **56 heat GT 不全，AP/FP 不可直接用**。commons_321 源文件扩展名 .jpg 实为 PNG（defect；转换副本 `view_commons_321_r858.png`）。
  - prompt v3（hotplate 底座与上方 mantle/bath 拆开、更紧框、三脚架整组）：pilot15 AP50 **.7866**（TP19/23，25框，R .826）vs v2 .7783（18/23）→ 平手；56 **1.0000（TP4/4，5框）但 in-sample（v3 看过 56 的 v2 结果才写）+ IoU 只 .578–.633 踩线 → 不能叫达标**。
  - v3 用量：pilot15 15 calls / 12,695+1,054 tokens；56 56 calls / 41,470+532 tokens；无错。
- 队友 r861 prompt v4 / 整图2× / WBF3 都是负结果（`promptv4_r861.md`）→ 未重做；container 默认结论仍是 .4852(+3px 外扩) 本体 in-sample 且不建议默认开。
- **r857：热源 heat_source 首次单遍 VLM 评测** → `heat_source_r857.md/.json`。
  - DeepSeek V4.1 latest 直连、reasoning_effort=off、temp0、≤1024px、单遍、固定 prompt；每图 ~1.6s，56 图 14.5s。
  - pilot15（探索性）：prompt v1 AP50 **.2495**（TP8/23）→ v2（装配/火焰/三脚架规则）**.7783**（TP18/23，preds21，R .783，P .857）。仍低于历史 95.65%（agent 多轮 v2+v1 融合，不可直接比）。
  - **expand56 首测（诊断，r786 只有 4 个 heat GT）**：AP50 **.5000**，TP 2/4（commons_331 bunsen、commons_177 alcohol_lamp），2 miss（risk_074 IoU .214、commons_115 .273），另有 2 个预测在 commons_308/commons_321（GT 无 heat，疑似漏标待看）。**4 个 GT 无统计意义；不是验收。**
  - 结论：热源是没验证过的短板；56 的 heat GT 只有 4 框且不全 → 先补 GT，再谈 prompt/多票。未接入任何融合。
- **Kimi 56/56 已补齐**（队友 r837：`kimi56_all_r827.json` 54 + `kimi56_last5_r837.json` 补 risk_111/commons_293 → 官方 primary merge `fusion/results_kimi56_r837/kimi56_boxes_r837.json` 56 张 / 864 框；Kimi-only 56 **AP50 .3157 / TP 218**）。含 Kimi 的 56 调参最优 `.4674`（TP255，`fusion/results_kimi56_r837/best_preds_56_kimi_r837.json`）；无 Kimi .4169。**均 in-sample 探索、非盲测非验收。**
- 本轮 r846：全 56 误差分解 `kimi56_decomp_r846.md/.json/.py` —— Kimi/v3 oracle 覆盖 both 147 + onlyK 71 + onlyV 33 = **251/439 = 57.2%**，两源都漏 **188**；52 clean 上限 **213/284 = 75.0%**；20–40px 167 GT 仅覆盖 56（33.5%）；Kimi conf≥.85 命中仅 48.5%（v3 89.4%）。
- 上一轮 r828（54 张分解）→ `kimi56_decomp_r828.md`；r827（Kimi 续跑 54/56）→ `kimi56_bbox_r827.md`。全 56 数字以 r846 为准。
- 队友最新（都已读，不要重做）：
  - `tile56_r838.md`：3×3 tile-only AP .1773 很差；best+tile 56 .4819（+1.45pp，全在 dense4，52 clean 无益）→ 不进默认。
  - `sam_r838.md`：SAM/SAM2.1 tight 掉点；纯外扩 +2/+3px 才涨（+.0157），无 SAM 增量。
  - `bbox_expand_r844.md`：外扩三口径不一致，**默认关闭**（post_expand_px=0），已 opt-in 接入 `src/bbox_fusion.py`。
  - `croprefine_r845.md`：VLM 裁框重框替换 −7.62pp，不好；只有包络+2px 与纯外扩对照无显著差。
- pilot15 配置已含 Kimi：.8451（探索性）；图片来源 fresh60 只有 DS/Kimi 模型预标注，**无 gold**（`fresh60_r835/SUMMARY_r842.md`：DS↔Kimi 互证 .4434/.4339）。
- Kimi Code 5h 额度 08:07 仍 429；handoff 说 09:55–10:35 仍满等重置。CommandCode DS latest 可用（价格 ~$19 余）。同济积分不可用。
- 主交接：`reports/fusion/RESIDENT_OPTIMIZER_r802_HANDOFF.md` §10（08:30）、§11（09:00 定稿）；**硬验收未达标，NO-GO**。

## 下一次可直接做的事
1. **heat GT 补齐/人看**：56 的热源 GT 只有 4 框（risk_074、commons_115、commons_331、commons_177），r857 还有 2 个预测在 commons_308/commons_321（GT 无 heat，疑似漏标）→ 需人看；否则 heat AP 无意义。
2. 热源 prompt 迭代（pilot15 探索性）：r857 v2 在 pilot15 .7783（TP18/23）→ 试 type 分支/多票/「只框 burner 本体」；注意 pilot15 历史 95.65% 是 agent 多轮标注 v2+v1 融合，不可直接比。
3. fresh60 已被 data_license 判定为**已用候选池（非盲测、无 gold）**（`data_license/fresh60_usage_ledger_r848.md`）；不要把它当 clean test，也不要把 DS/Kimi 共识框当 GT 用于验收。
4. 任何新融合/权重/阈值都别在 56 上再搜；56 上 oracle 上限 57.2%、clean52 75%，要过 80 得先有可信 GT + dense 口径 + 20–40px 召回。
5. 等 Kimi 额度时可选：对 r837 alt 合并 822 框（last5 重标 commons_095/commons_355/epa_big）做敏感性——r837 报告已有 alt_merge_sensitivity 数字，无需重算。

## 复现入口
- r846：`kimi56_decomp_r846.py` → `kimi56_decomp_r846.json`（输入 r837 `kimi56_boxes_r837.json`、`vlm_bbox_expand56_r800/v3_part*.json`、`merged_boxes_r786.json`）。
- r827 续跑：`kimi56_finish_r827.py`（幂等增量、`--only`；raw `kimi56_rest_r827_raw.jsonl`）；评测 `eval_kimi56_r827.py` → `kimi56_eval_r827.json`（54 张）。
- r828 分解：`kimi56_decomp_r828.py/.json`；zoom 探针：`zoom_probe_r827.py/.json`（未采用）。
- 上游：`reports/fusion/vlm_bbox_expand56_r800/v3_part*.json`（v3）、`reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json`（GT56 AI 框）。

## 纪律
- 新产出只写 `reports/fusion/resident_optimizer/bbox_detect/`；不覆盖主线；不 commit；不重启服务；不打印 key。
- 56 已被调参用过 → 只叫「诊断/探索性」；pilot15 只叫探索性；**都不是验收**。fresh60 无 gold，不能当验收。
