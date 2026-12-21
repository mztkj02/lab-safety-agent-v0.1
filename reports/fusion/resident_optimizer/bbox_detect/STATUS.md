# bbox-detect 常驻状态（更新 2026-12-21 14:10 CST，r858）

## 当前状态（先看这里）
- **本轮 r858（热源续）：`heat_source_r858.md`**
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
