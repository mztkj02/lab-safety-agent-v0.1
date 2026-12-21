# GUI 准确率参考表 / 文案刷新到 Kimi 授权后的最新数（r838）

> 范围：`app/server.py`、`ui/index.html`、`tests/test_gui_model_accuracy_r816.py`、`tests/test_gateway_wiring_r825.py`、新增 `tests/test_gui_refresh_r838.py`、本报告 + `gui_refresh_r838_api_snapshot.json`。
> **未 commit**；未改 `src/bbox_fusion.py`、`configs/*`、`src/model_gateway.py`。G6 的 server 侧修复见 §4（`tests/test_usermodel_flow_r839.py` 由 usermodel-fix-r840 统一更新，本任务不改）。
> 时间：2026-12-21 08:30–08:55（Asia/Shanghai）。**全部数字仍仅供参考、非验收**。

## 0. 一句话结果

`GET /api/model_accuracy` 从 r816 的 **12 行 / 3 组** 刷新为 **23 行 / 4 组**（bbox / 56 张 AI GT / r785 风险 / v3.1 吞吐）；Kimi 从“仅历史参考、不默认使用”改为 **“已授权、可进融合（Kimi Code）”**；`/api/fusion_sources` 读真实 config 已展示 `kimi_vlm`（enabled、weight 1.0、AP50 .6497）并透出含 Kimi 的默认融合 / 无 Kimi 旧锚点 / LOO；另按 lead 追加完成 G6（registry 名与运行时统一为 `<id>`、同名覆盖去重、`user_added` 识别为 user）。

## 1. 改了哪些文件

| 文件 | 改动 |
| --- | --- |
| `app/server.py` | `MODEL_ACCURACY_STATIC` 刷新（23 行、4 组、`kimi_policy`、新免责声明、18 个 key_reports）；`FUSION_SOURCES_FALLBACK` 6→8 路并与当前 config 对齐；`FUSION_SOURCE_LABELS` / `FUSION_FAMILY_LABELS` 补 v3/Kimi；`FUSION_METHOD_NOTE`；`_builtin_for_settings_model` 增加 Kimi→`kimi_vlm`；`exploratory_view` 增加 tp/gt/preds、`includes_kimi`、无 Kimi 锚点、LOO、`update_r838`；`kimi_in_default_fusion`；**G6**：registry 名=<id>、去重归一、`user_added` is_user；融合脚注数据 |
| `ui/index.html` | Kimi 标签 `含 Kimi · 仅参考` → `含 Kimi · 已授权`（颜色由红/黄改蓝，不再像告警）；新增 `.acc-kimi-note` 授权说明条；`acc-foot` 改为新边界；融合摘要按 API 动态显示“含 Kimi（已授权纳入）/ TP 63/71 / 无 Kimi 旧锚点 79.18% / 搜索上界 79.51% / LOO 去 Kimi −12.27pp”；脚注说明 config 与 registry 各自改哪里、同名以 config 为准 |
| `tests/test_gui_model_accuracy_r816.py` | 旧断言更新到 r838（Kimi 已授权、新数字、4 组、fallback 8 路、Kimi 设置 `maps_to_builtin`、新 UI 文案） |
| `tests/test_gateway_wiring_r825.py` | 仅静态兜底相关数字：enabled 4 路（deepseek_vlm/owlv2/vlm_v3/kimi_vlm）、权重和 4.1、总源 8、`fusion_total` 8 |
| `tests/test_gui_refresh_r838.py` | **新增** 9 个测试：最新数字/边界、union/zoom 两口径、key_reports 存在、真实 config 的 Kimi/探索性字段、fallback、Kimi 设置不泄密、UI 文案、registry 名与 is_user（G6）、同名覆盖去重（G6/G4 API 层） |
| `reports/.../gui_refresh_r838_api_snapshot.json` | 真实 Flask test_client 的 API/UI 证据快照（只读生成） |

## 2. 新准确率表（23 行 / 4 组）

**分组**：`bbox`（pilot15，15 图/94 框）· `confirmed56`（56 张，AI 预标 GT 未经用户确认）· `risk`（r785 holdout，71 张/31 阳性，回溯）· `throughput`（v3.1 真实协议 paced 60 帧 @1FPS，非准确率）。未变的 10 行原样保留（DeepSeek pilot15 69.2/95.7/82.4、YOLO11n 21.99、COCO YOLO 56.65、YOLO-World 53.4、GDINO 53.34、DeepSeek+YOLO 72.29/72.47、v3-56 33.66、v3+YOLO-56 36.73、v2 风险 38.7、v3 风险 16.1）。

### 2.1 新增 / 改值 / 改文案的行（按表中顺序）

| 组 | row id | 方法 | 新数字 | 关键备注 |
| --- | --- | --- | --- | --- |
| bbox | `vlm-kimi-pilot15` | Kimi K3.1 Pro 单源 | 64.97% | **文案改**：2026-12-21 已授权纳入多路融合（kimi_vlm 单源）；不再“仅历史参考/不用” |
| bbox | `deepseek-kimi-wbf-pilot15` | 含 Kimi 多路 WBF（当前 config 默认） | **84.51%（TP 63 / 71）** | **81.55% 旧口径被取代**；deepseek_vlm 1.5 + owlv2 1.0 + vlm_v3 0.6 + kimi_vlm 1.0；WBF max / iou .46 / CN；in-sample |
| bbox | `no-kimi-anchor-pilot15` | 无 Kimi 旧锚点（对照） | **79.18% / 79.51%** | 旧 config 默认 / 搜索上界，仅对照；含 Kimi 较旧默认 +5.33pp；LOO 去 Kimi −12.27pp（AP50 .7224） |
| confirmed56 | `kimi-only-confirmed56` | Kimi Code 单源 | **31.57%（TP 218 / 439）** | 864 框；AI GT 非人工金标 |
| confirmed56 | `nokimi-best-confirmed56` | 无 Kimi 同预算重搜最佳（r837） | **42.90%（TP 266 / 439）** | 3156 框；v3 .3 + yolo 1.6 + gdino 3 + owl 1；r817 旧最佳 41.69% 仍列在备注 |
| confirmed56 | `kimi-fusion-confirmed56` | 含 Kimi 多路融合（r837 最新搜索） | **46.74%（TP 255 / 439）** | v3 .45 + yoloWBF .4 + owl .1 + kimi 1；WBF avg / iou .38 / CN；1424 框；较旧最佳 .4169 +5.05pp，较同预算无 Kimi .4290 +3.84pp（bootstrap 均差 +4.17pp，95% CI +0.97~+8.26pp，p=0.997） |
| confirmed56 | `subset52-confirmed56` | 漏 4 张 GT 审计问题图后（52 图，事后） | **47.94% / 60.76%** | v3 / 无 Kimi 旧最佳；剔 commons_293、commons_245、commons_095、risk_164；非预注册、仅诊断 |
| risk | `vlm-v31-risk-r785` | VLM v3.1 单套 | **12.9%（4 / 31）** | 阴性自动 FP 9/40；触达 27/31=87.1%；静默漏 3/31=9.7%；auto 9/9 |
| risk | `union-v31-v32-risk-r785` | v3.1 ∪ v3.2 并集 | **9.68%（3 / 31）** | FP 13/40；E2E auto10 / 人审32 / 无候选29；触达 28/31=90.3%；静默漏 2/31；auto 10/10 |
| risk | `union-zoom-anytile-risk-r785` | union + 3×3 切片（any-tile，r833） | **6.45%（2 / 31）** | FP 15/40；E2E auto10 / 人审34 / 无候选27；触达 29/31=93.5%；auto 10/10；**zoom 639 次 DS 调用** |
| risk | `union-zoom-gated-risk-r785` | union + zoom 门控（r834；r839 复测） | **6.45%（2 / 31）** | FP 13/40；r839 复测仍 2/31；r840 status 回填后 E2E auto10 / 人审32 / 无候选29、触达 29/31、auto 10/10 |
| throughput | `v31-throughput-w8` | v3.1 真实协议 · 8 workers | **60/60 · 1.02 FPS** | 中段 45/44s=1.023；尾排空 5.37s；延迟 mean 6.00s/p95 10.00s；单 key 单时段 |
| throughput | `v31-throughput-w16` | v3.1 真实协议 · 16 workers | **59/60 · 1.05 FPS** | 1 次 `finish_reason=length` 截断→严格失败并 fail-closed 转人审；中段 46/44s=1.046；尾排空 8.58s |

> 口径提醒：lead 背景里的 **E2E union+zoom auto10/human34/none27、FP 15/40** 对应 `any-tile`（r833）行；r834 的 zoom 门控（仅 union 有候选时并回 zoom）把阴性 FP 降回 13/40，但 r834/r839 原始 CSV 丢失了 10 个 `yes`→`partial`，r840 回填 status 后 E2E 才是 auto10 / 人审32 / 无候选29。两行都保留，避免把两个口径混成一个。

### 2.2 数字来源（key_reports 均验证存在，共 18 个）

- **pilot15 含 Kimi .8451 / 无 Kimi .7918/.7951 / LOO**：`configs/fusion_sources.json` 的 `exploratory_pilot15`（r836）→ `reports/fusion/resident_optimizer/fusion/fusion_kimi_r836.md`、`results_kimi_r836/config_check_r836.json`。
- **56 张含 Kimi .4674、无 Kimi 同预算 .4290、Kimi-only .3157、52 图 .4794/.6076、bootstrap**：`reports/fusion/resident_optimizer/fusion/results_kimi56_r837/summary_final_r837.json`（08:37 最终版，已含 `same_budget_nokimi_search`）、`best_recipe_r837.json`；旧 .4169 在 `results_r817/summary_r817.json`。
- **r785 风险 / E2E**：`risk_recall/zoom_r833/report_r833.md`（any-tile）、`zoom_r834/report_r834.md`（gated）、`zoom_r839/report_stability_r839.md`（复测）、`fp_gate/REPORT_r840.md`（status 回填）、`flow_integration/e2e_v31_r823.md`、`e2e_union_r824.md`、`e2e_union_zoom_r834.json`。
- **吞吐**：`throughput/throughput_v31_e2e_r831.md`（w8/w16 paced 60 帧）。
- **既有行**：r813/r808/r814/openvocab/POST_RELEASE_1218NOON（保留在 key_reports）。

## 3. `/api/fusion_sources` 与 UI 文案

- **读真实 config**（`config_source=configs/fusion_sources.json`，`config_error=null`）：`counts={builtin:8,user:1,total:9,enabled:5}`（含设置里的 1 个用户模型）；内置启用 `deepseek_vlm 1.5 / owlv2 1.0 / vlm_v3 0.6 / kimi_vlm 1.0`（权重和 4.1）；`kimi_vlm`：enabled=true、weight=1.0、tested=true、AP50=.6497、status=available、family_label=`Kimi 视觉标框（Kimi Code）`，notes 含“用户 2026-12-21 授权纳入多路融合”。
- **exploratory_pilot15 视图**新增：`config_default_tp=63`、`gt=71`、`preds=252`、`recipe_sources=[deepseek_vlm,owlv2,vlm_v3,kimi_vlm]`、`includes_kimi=true`、`kimi_authorized=true`、`no_kimi_config_default_ap50=.7918`、`no_kimi_search_best_ap50=.7951`、`kimi_loo_ap50=.7224`、`kimi_loo_delta_ap50=.1227`、`gain_vs_no_kimi_config_default=.0533`、`update_r838`；顶层 `kimi_in_default_fusion=true`。旧字段（config_default_ap50/search_best_ap50/base_pair_best_ap50/protocol/note）保留。
- **静态兜底**（config 缺失/损坏时）由 6 路旧默认改为 **8 路、4 路启用、含 `kimi_vlm`/`vlm_v3`**，默认参数对齐 iou .46 / conf_type max / count_norm；CTG2.0 从“在训/未实测”改为与 config 一致的 `excluded`（AP50 .1531）。
- **Kimi 设置去重**：`_builtin_for_settings_model` 命中 `kimicode`/`k3.1-pro` → `kimi_vlm`，用户模型 notes 提示“与内置来源 kimi_vlm（Kimi Code 识图…）同源，只启用一路，避免重复计权”。
- **旧文案清理**：UI 不再有 `含 Kimi · 仅参考` / `含 Kimi 的结果仅作历史参考，不默认使用` / `不含 Kimi）`；`/api/model_accuracy` 不含 `仅历史参考` / `不默认使用` / `不推荐上线`。
- **config note/description 时点问题**：`configs/fusion_sources.json` 仍是 r836 时点文本（“56 张 Kimi 票不完整，未做 56 含 Kimi 融合”）。按约束不改 config；`/api/fusion_sources` 的 `exploratory_pilot15.update_r838` 明确补注“r837 已补齐并完成 56 含 Kimi 融合（.4674）；以 /api/model_accuracy 为准”，不影响真实数字。

## 4. 追加项：G6 / G4（server 侧）

按 lead 追加与 usermodel-fix-r840 协调，**只改 `app/server.py`**，`tests/test_usermodel_flow_r839.py` 由 usermodel-fix-r840 统一更新（本任务未改）：

1. **统一 name**：`_load_registry_user_models` 的 `name` 由 `user_registry:<id>` 改为 `<id>`（无 id 才用旧式兜底），与运行时 `bbox_fusion.load_sources` / WBF 归因一致。
2. **同名覆盖去重**：把 `user_registry:` 前缀归一后再按 name（以及 model）比对；config `user_models` 先入列，registry 同名项被跳过 → **只显示一行**，权重/标签取 config，`counts.user` 不虚增。
3. **is_user 正确**：`_fusion_source_view` 把 `user_added is True` 也识别为 user（`source_type=user`、`can_toggle=true`、`default_weight=.3`；无 origin 时给 `user_config`），与 bbox_fusion r840 已落盘的 `source_type:"user"` 兼容。
4. **脚注**：区分 config 的 `fusion_sources.json → user_models[]` 与 registry 的 `model_registry.json → enabled/weight_for_fusion`，写明同名以 config 为准、只显示一行。

回归：`tests/test_gui_refresh_r838.py` 新增 `test_registry_user_model_uses_runtime_name_and_is_user`、`test_config_same_name_override_dedups_registry_row_and_keeps_user_flags`（37 passed：r816 + r838 + gateway_wiring）。usermodel-fix-r840 已改完 `test_usermodel_flow_r839.py`：G1/G2/G4/G6/G7 转 pass，G3 保留 1 个 strict xfail；该文件 8 passed / 1 xfailed。

## 5. 测试与验证

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
# r838 直接相关
.\.venv\Scripts\python.exe -X utf8 -m pytest -q tests/test_gui_model_accuracy_r816.py tests/test_gui_refresh_r838.py tests/test_gateway_wiring_r825.py
# → 37 passed

# lead 指定集合（tests/test_gui*.py 全 6 个 + server_api + selfevo + gateway + model_gateway）
.\.venv\Scripts\python.exe -X utf8 -m pytest -q tests/test_gui.py tests/test_gui_a11y.py tests/test_gui_ai_transparency_r810.py tests/test_gui_high_risk_ppe_r773.py tests/test_gui_model_accuracy_r816.py tests/test_gui_refresh_r838.py tests/test_server_api.py tests/test_selfevo_api_r791.py tests/test_gateway_wiring_r825.py tests/test_model_gateway_r816.py
# → 152 passed, 2 skipped（r838 改动前同集合同口径为 143 passed；新增 test_gui_refresh_r838.py 9 个）
```

- **`tests/test_bbox_fusion_r816.py` 的 2 项既有失败**（`test_real_config_weights_and_availability`、`test_runtime_reproduces_r813_anchors_and_config_default`，Obtained .6858 / Expected .8451）是 r836 config 变更后遗留的**非本任务**失败；r838 基线跑就存在，usermodel-flow-r839 也记录过。usermodel-fix-r840 已修 bbox_fusion 动态加载（vlm_v3/kimi_vlm），现在该文件 19 项全过、config 默认复算回到 .8451/TP63/71/preds252（本任务未改 bbox_fusion/config/该测试）。
- **JS**：抽出 `ui/index.html` 内联脚本做 `node --check` → **OK**（无语法错误）。
- **API/HTML 证据**：`gui_refresh_r838_api_snapshot.json`（08:43 生成）确认 `model_accuracy` 23 行/4 组、`kimi_policy.authorized=true`、`kimi_vlm` enabled/weight 1.0/AP50 .6497、enabled 权重和 4.1、旧 Kimi 文案为 false、新文案/LOO/旧锚点为 true。
- **未做真实浏览器截图**（可选）：本环境未安装 agent-browser/Playwright；页面为数据驱动，行数增至 23 只影响弹窗内滚动，既有的 `test_gui_a11y`（触控/焦点/溢出）与 `test_gui_gateway_wiring` 均通过。
- **队友修复后联跑（08:46）**：含 `tests/test_bbox_fusion_r816.py`、`tests/test_usermodel_flow_r839.py` 的同一集合 → **179 passed, 2 skipped, 1 xfailed**（1 xfailed=G3「设置保存的视觉模型未入运行时」仍保留）。bbox 的 2 项旧失败与 usermodel 的 5 个 strict xfail（G1/G2/G4/G6/G7）均由 usermodel-fix-r840 修复并经联跑确认；其中 G4/G6 的 server 侧由本任务完成，G6 的测试期望由 usermodel-fix-r840 更新为 `<id>`。
- 本次未 commit。

## 6. 边界 / 未做

- 数字全是**内部实测、探索性、参考**：pilot15 in-sample；56 张 AI 预标 GT 未经用户确认且含 Kimi 搜索为同集搜参；r785 回溯（zoom 门控看过 r833 同集 2 个新增 FP）；R831 吞吐为单 key 单时段，不是 SLA/召回验收。**NO-GO 未变**。
- 未改 `AI_OVERVIEW_STATIC`（r810 的 AI 透明总览仍展示 VLM v3 56 张 0.3366、v2 风险 38.7%、`Kimi 仅做低比例复核` 等旧时点表述）。本任务按 lead 范围只刷新「识别准确率（参考）」表/文案与融合来源视图；AI 总览若需同步建议单列一轮（会牵动 `test_gui_ai_transparency_r810` 的既有断言）。
- 未改 `configs/fusion_sources.json`；若 fusion-runtime 后续把 r837 的 56 结果写回 config，`MODEL_ACCURACY_STATIC` 的 56 行仍需按新数字再刷新（当前为 08:42 快照）。
- 旧数字 `.4169` 保留为 r817 旧最佳对照；同预算无 Kimi 重搜最终为 `.4290`（中间曾见 .4251，最终版 summary 已覆盖）。
