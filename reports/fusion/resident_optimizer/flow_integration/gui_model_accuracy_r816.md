# GUI：识别准确率（参考）+ 本地多路融合 / 我的模型（r816 收尾）

> 范围：`app/server.py`、`ui/index.html`、新增 `tests/test_gui_model_accuracy_r816.py`、本报告与截图目录。
> 崩溃前那一路已加 `/api/model_accuracy`、`/api/fusion_sources` 与 `#modelRef` 相关 CSS；本次补齐了**缺失的 UI 弹窗 / HTML 骨架 / JS 渲染与接线**、准确率表缺的两行数字、融合配置/注册表/设置三种「我的模型」来源，以及测试与报告。**未 commit**。
> 时间：2026-12-21 01:33–01:52（Asia/Shanghai）。

## 0. 用户在哪看到

打开页面后，**首屏「AI 透明：能力与边界」→ 弹窗底部「识别准确率 / 融合来源」**；也可从 **「查看接入指引 / 配置视觉模型」→ 底部同名按钮**，或 **「模型设置」→「识别准确率 / 融合来源」** 进入同一个只读弹窗。

弹窗分两块：
1. **识别准确率（参考）**：12 行、3 组（pilot15 / 56 张 AI GT / r785 风险盲评），每行有「探索性」标签，含 Kimi 的行另有「含 Kimi · 仅参考」并整行浅黄底；顶部黄色免责声明。
2. **本地多路融合 / 我的模型**：方法说明 + 参数 + 内置来源卡片（状态 / 启用 / 权重 / 实测 AP50 / 备注）+ 「我的模型」卡片（未实测 / 已启用/已停用 / 权重 0.30 / 我的模型 · 可开关 / 当前设置）。无用户模型时展示引导文案（去模型设置或写 `configs/model_registry.json`）。

没有在首屏 AI 引导卡再加第三个按钮：实测会让 390px 首屏「换一组」触控中心掉出 844px 视口，`tests/test_gui_a11y.py::test_dom_keyboard_focus_and_touch_targets` 会失败；入口放在现有对话框与模型设置里，保持 9 个 `role="tab"` 不变。

## 1. 识别准确率（参考）表

`GET /api/model_accuracy` 返回 `title/badge/disclaimer/groups/rows/key_reports`，`Cache-Control: no-store`，只读（POST 405）。

**免责声明（原文）**：`仅供参考、非验收；测试集/口径不同（pilot15 / 56 张 AI GT / r785 风险盲评），不能横向比较，也不等于验收准确率；用户自加模型未实测。`
`exploratory=true`、`independent_acceptance=false`、`badge=仅供参考 · 非验收`；每行 `acceptance=参考 · 非验收`。

| 分组 | 方法 | 数字（pilot15 容器 AP50，除注明外） |
| --- | --- | --- |
| bbox · pilot15（15 图 / 94 框） | DeepSeek V4.1 Flash（VLM 标框） | **69.2% / 95.7% / 82.4%**（容器 / 热源 / 2 类 mAP50，探索性） |
| bbox | Kimi K3.1 Pro（VLM 标框） | **64.97%** · 仅供历史参考、不默认使用、含 Kimi |
| bbox | 自训 YOLO11n | **21.99%**（训练域 mAP50 0.773、新域明显失效） |
| bbox | COCO YOLO 5 模型集成 | **56.65%** |
| bbox | YOLO-World v2 large | **53.4%**（开放词表零样本） |
| bbox | GroundingDINO-tiny（开放词表） | **53.34%**（短提示词零样本；本次补行） |
| bbox | DeepSeek + YOLO 融合 | **72.29% / 72.47%**（72.29=vlm_ens+yolo_ens；72.47=vlm_v3+yolo_ens，union-NMS；本次补第二口径） |
| bbox | DeepSeek + Kimi WBF | **81.55%** · 含 Kimi，仅作参考、不推荐上线 |
| confirmed56（56 张独立确认，AI GT 未经用户确认） | VLM v3（DeepSeek） | **33.66%** |
| confirmed56 | VLM v3 + YOLO 融合 | **36.73%** |
| risk · r785 holdout（71 张 / 31 阳性） | VLM v2 风险盲评 | 保守漏报 **38.7%（12 / 31）** |
| risk | VLM v3 风险盲评（回溯） | 保守漏报 **16.1%（5 / 31）**（r785 已参与调优，非独立验收） |

**口径来源**（`key_reports`，均已验证文件存在）：
- `reports/fusion/resident_optimizer/fusion/results_r813_test/summary_pilot15_r813.json`、`.../fusion/results_r813_test/rows_pilot15_r813.json`（DeepSeek / YOLO / 融合 / Kimi）
- `reports/fusion/resident_optimizer/bbox_detect/kimi_bbox_pilot15_r813.md`
- `reports/fusion/resident_optimizer/yolo_rescue/ensemble_result_r808.md`（COCO YOLO 集成 0.5665）
- `reports/fusion/resident_optimizer/openvocab/results/openvocab_rows.json`（GDINO-tiny 0.5334 等）
- `reports/fusion/resident_optimizer/vision_zoo/openvocab/rows.json`（YOLO-World `world_l` 0.534）
- `reports/fusion/resident_optimizer/risk_recall/v31_analysis_r814.md`（风险 38.7% → 16.1%）
- `reports/fusion/POST_RELEASE_1218NOON.md`（pilot15 / 56 张背景）

> 口径提醒：`vision_zoo` 的 YOLO-World .534 与 `openvocab` r813 重测（最好 .4544）来自不同提示词/设置，不可混用；表里按任务口径列 .534，并在报告中保留两个来源。风险两行分别是 r785 盲评与回溯，**不是同一份独立测试**。

## 2. 本地多路融合 / 我的模型

`GET /api/fusion_sources` 返回 `builtin_sources[]`、`user_models[]`、合并 `sources[]`、`counts`、`method/method_note/params`、`config_source/config_present/config_error`、`registry_present/registry_source/registry_error`、`disclaimer`；`Cache-Control: no-store`，`weights_editable=false`（本页只读，不提供在线编辑），绝不回显 API Key 或本机绝对路径。

### 2.1 内置来源（缺 config 时的静态兜底，6 路）

| name | 标签 | 状态 | 权重 | 启用 | 已实测 pilot15 容器 AP50 |
| --- | --- | --- | --- | --- | --- |
| `deepseek_vlm` | DeepSeek VLM | 可用 | 0.40 | 是 | 0.6923 |
| `coco_yolo_ens` | COCO YOLO 集成 | 可用 | 0.25 | 是 | 0.5665 |
| `yolo_world` | YOLO-World v2 large | 可用 | 0.15 | 是 | 0.534 |
| `grounding_dino` | GroundingDINO | 可用 | 0.10 | 是 | 0.5334（本次由「权重缺失」改为实测可用） |
| `owlv2` | OWLv2 | 可用 | 0.10 | 否（可开） | 0.4761（本次补齐实测） |
| `ctg2_yolo11s` | CTG2.0 微调 | 在训 | 0.30 | 否 | 未实测（在训，权重未就绪） |

无用户模型时启用 4 路；每张卡片同时打「状态 / 已启用·已停用 / 权重」标签，并注明探索性、非验收。`params` 展示 IoU、置信度、框数归一、聚合方式、最大框数。

### 2.2 来源优先级与容错

1. **`configs/fusion_sources.json`（融合运行时为权威）**：存在则读 `defaults/sources[]/user_models[]`；兼容 `status: ready|pending`（`ready`→可用；`pending` 按 notes 在训/权重文件缺失/未实测细分）、`schema_version`、`weights_paths` 存在性检查。缺文件/坏 JSON/结构不符 → 200 + 静态兜底 + `config_error` 说明（不 500）。
2. **`configs/model_registry.json`（模型网关）**：只把 `user_added=true` / `source=user` / `origin=user_*` 的条目并入「我的模型」；内置条目不重复展示；`enabled`、`weight_for_fusion`（默认 0.3）、`tested_accuracy_ref.tested` 映射为状态，不暴露 `apiKeyEnv`/`baseURL` 密钥信息。
3. **「模型设置」的 provider + model**：有 Key（或已保存非默认模型）时自动登记为 `我的模型`：`source_type=user`、`origin=settings`、权重 0.3、`tested=false`、状态「未实测」、`can_toggle=true`、`configured_current=true`；与内置同源时给 `maps_to_builtin` 并在 notes 提醒「只启用一路，避免重复计权」。同一模型在 config `user_models` 或 registry 已存在时**合并、不重复**。

**落盘实测（01:50–01:53）**：`configs/fusion_sources.json` 已由 `fusion-runtime-r816` 写入（9,144 B，`schema_version` / `updated_at` / `description` / `defaults` / `sources[]` / `user_models[]`），`/api/fusion_sources` 无需重启自动切换为 `config_source=configs/fusion_sources.json`、`config_present=true`、`config_error=null`。实际 config：`defaults={method:wbf, iou_thr:0.46, conf_thr:0.0, conf_type:avg, count_norm:true, max_det:300, user_model_weight:0.3}`；启用 6 内置中的 4 路（DeepSeek VLM 1.0 / COCO YOLO 0.40 / GroundingDINO 0.50 / OWLv2 0.70）+ 设置用户模型 1 路，共启用 5 路；YOLO-World 0.15、CTG2.0 0.30 停用（CTG2 status=`excluded` → 标签「已排除」，实测 AP50 .1531，不参与融合）；`configs/model_registry.json` 已落盘（6 个内置、无 user 条目），`registry_present=true`。config notes 内的本机绝对路径（如 `D:/XHHinfo/...`）已由 `_sanitize_note` 替换为「（本机路径）」，`weights_paths` 不返回；用户模型仍只有 `.env` 设置的 `glm-4v-flash`（未实测 / 0.30 / 可开关 / 当前设置）。新测试也覆盖了 `excluded` 状态与路径打码。

**融合 pilot15 探索性数字（config 的 `exploratory_pilot15` 块，01:56 起展示）**：`/api/fusion_sources` 透出 `config_default_ap50=0.7918`、`search_best_ap50=0.7951`、`base_pair_best_ap50=0.744`、`protocol/note`（已做路径打码）；弹窗融合摘要里显示「融合 pilot15（探索性、非验收）：当前配置容器 AP50 **79.18%** · 搜索上界 **79.51%**（同一 pilot 上选权重，in-sample 上界，不是独立验收；不含 Kimi）」。**这两个数不进「识别准确率（参考）」表**，不能当作验收准确率；它们是同一 pilot 上搜索/选权重的上界，搜索最优食谱的 GDINO 权重 1.5 未用于默认配置（默认 0.5 → 79.18%）。

**02:25 复读**：`fusion-runtime-r816` 于 02:21 更新 config（9,435 B）——仅给 `yolo_world` 增加 `accept_any_label: true` 并更新 notes/`updated_at`；6 源权重/启用状态与 `exploratory_pilot15` 三数字（.7918/.7951/.744）均未变。用真实工程根重读 `/api/fusion_sources` 仍为 `config_source=configs/fusion_sources.json`、`config_error=null`、`counts={builtin:6,user:1,enabled:5}`、YOLO-World 停用 .534、CTG2.0 已排除 .1531，无本机路径/Key 泄露；`tests/test_gui_model_accuracy_r816.py` 19 passed。`accept_any_label` 只出现在 config notes 说明中，不需要 GUI 改动。

> 兼容说明：`configs/fusion_sources.json` 缺失/损坏/结构不符时仍走静态兜底（`config_source=static-fallback` + `config_error`），不会 500；测试用 tmp 工程覆盖这三种情况，真实 config 的存在不影响测试。

### 2.3 权重的实际生效位置

页面只读展示；启用/权重在 `configs/fusion_sources.json` 的 `sources[].weight/enabled` 与 `user_models[].weight/enabled` 中修改（由融合运行时消费）。「我的模型」默认 `weight=0.3`、`tested=false`、`enabled=true`，仅登记注册状态，**不保证推理已跑通**；页脚明确「不代表已参与融合或推理已跑通」。

## 3. 测试

新增 `tests/test_gui_model_accuracy_r816.py`（**19 项**）：

- 准确率接口：契约/免责声明/title/badge/no-store；全部规定数字（69.2/95.7/82.4、Kimi .6497、.2199、.5665、.534、.5334、.7229/.7247、.8155、.3366/.3673、38.7%/16.1%）；Kimi 仅历史参考；`key_reports` 真实存在；稳定与只读（POST 405）。
- 融合来源：无 config 静态兜底（6 路/标签/状态/权重/AP50/启用数，`exploratory_pilot15=null`）；`configs/fusion_sources.json` 读取（ready/pending/缺权重/自定义参数/用户模型/`exploratory_pilot15` 三数字与协议）；缺省权重 0.3 回填；坏 JSON 与错误结构回退；`excluded`→「已排除」且 notes 本机绝对路径打码（`D:/XHHinfo/...`→「（本机路径）」）；`model_registry.json` 用户模型（内置排除、未实测/已实测、权重、can_toggle、不泄密钥/路径）。
- 我的模型：settings POST 后自动出现（0.3 / 未实测 / 可开关 / configured_current / 同源提示 / counts）；与 config `user_models` 同模型不重复。
- GUI 静态：弹窗骨架/唯一 id/aria/不新增 tab；入口接线（settings / aiOverview / aiGuide）；`/api/model_accuracy` + `/api/fusion_sources`、`Promise.allSettled`、两个渲染区块；免责声明与标签文案；离线提示；移动端表格横向滚动。

执行命令（项目 `.venv`）：

```
.venv\Scripts\python.exe -m pytest -q tests/test_gui.py tests/test_gui_a11y.py tests/test_gui_high_risk_ppe_r773.py tests/test_gui_ai_transparency_r810.py tests/test_server_api.py tests/test_selfevo_api_r791.py tests/test_gui_model_accuracy_r816.py
```

**结果：`99 passed, 2 skipped in 16.80s`**（旧套件 80 passed + 2 skipped；新增 19 项全过；无失败；config 落盘、补探索性融合行后最终复跑）。其中 `tests/test_gui_a11y.py` 真实 Edge headless 的 1440×1000 / 390×844 Tab、焦点环、触控热区与横向溢出断言全过。

## 4. 浏览器实测与截图

截图目录：`reports/fusion/resident_optimizer/flow_integration/gui_model_accuracy_r816/`

- `desktop-1-first.png`（首屏）、`desktop-2-modelref-accuracy.png`（准确率表）、`desktop-3-modelref-fusion.png`（内置来源 + 我的模型）、`desktop-4-modelref-bottom.png`
- `mobile-1-first.png`、`mobile-2-modelref-accuracy.png`、`mobile-3-modelref-fusion.png`、`mobile-4-modelref-bottom.png`
- `gui_modelref_result.json`：实测指标（Edg/159，1440×1000 与 390×844）

实测（`ok=true`、**consoleErrors=[]**）：从「AI 透明」弹窗点「识别准确率 / 融合来源」后 `modelRef` 打开；准确率表 12 行、融合卡片 7 个（6 内置 + 本机 `.env` 的 1 个设置模型 `glm-4v-flash`，自动登记为未实测 / 0.30 / 当前设置）。桌面弹窗 `clientWidth=985/scrollWidth=985`，文档 `scrollWidth=1440=innerWidth`；移动端弹窗 `356/356`，文档 `390/390`，仅准确率表在 `.acc-wrap` 内横向滚动（`clientWidth=322 / scrollWidth=760`），不撑破页面；移动端表格上方显示左右滑动提示。**最终截图（01:53）为真实 config 落盘后的状态**：摘要显示「配置：configs/fusion_sources.json；已读取模型注册表 configs/model_registry.json」，6 张内置卡片显示实际权重/启用状态（CTG2.0 为「已排除」、YOLO-World 为「已停用」）。

> 截图脚本在 `tmp/gui_modelref_screenshot_r816.mjs`（临时验证用，不属于交付代码）。截图用的临时服务 `http://127.0.0.1:8765` 已由本次会话后台启动，仅用于实测。

## 5. 边界与遗留

- 所有数字均为**参考、非验收**；`MODEL_ACCURACY_STATIC` 的 `snapshot_at` 固定为 2026-12-21T01:35:00+08:00，后续新实验需人工更新（未做自动聚合）。
- 页面**没有在线开关/权重编辑器**；要真正改变融合行为，改 `configs/fusion_sources.json`（`enabled/weight`）并由融合 runtime 使用。GUI 只保证「能看见来源、状态、权重与我的模型」。
- 「我的模型」只登记注册状态；`tested=false` 时不显示 AP50，不宣称可用；用户自加模型推理是否跑通取决于运行时。
- 权重/状态以 `configs/fusion_sources.json` 为准（与静态兜底 .40/.25/.15/.10/.10/.30 完全不同；也与 registry 的 `weight_for_fusion` .35/.30/.12/.08/.08/.07 不同）。本页不参与计算，只展示 config；若运行时有改动，刷新弹窗即更新。`/api/fusion_sources` 不校验配置语义（如权重和是否 1），只做容错展示。
- 风险两行是 r785 盲评 / 回溯诊断，非独立验收；pilot15 是在同一 pilot 上选权重，偏乐观；56 张 GT 为 AI 框未经用户确认。
- 融合区显示的 pilot15 `.7918`（当前配置）/ `.7951`（搜索上界）是 `exploratory_pilot15` 的 in-sample 结果，**不是独立验收**，也不属于准确率参考表；其中 GT 为 Kimi 预标后经用户确认，搜索食谱未直接进默认配置。

## 6. 修改文件

- `app/server.py`：`MODEL_ACCURACY_STATIC`（+GDINO-tiny 行、DeepSeek+YOLO 双口径、Kimi 历史参考、免责声明、key_reports）；`FUSION_SOURCES_FALLBACK`（GDINO/OWLv2 实测、权重）；`_fusion_status`（ready/pending）；`_load_registry_user_models`；`_fusion_sources_payload` 并入 registry + 设置去重 + 元信息。
- `ui/index.html`：`#modelRef` 弹窗（`modelRefBody`、刷新、去模型设置）、三个入口、`renderAccuracyTable/renderFusionItem/renderModelRef/loadModelRef/openModelRef`、状态与事件、移动端滑动提示、`#settingsAiPanel` 第二按钮。
- `tests/test_gui_model_accuracy_r816.py`：新增 19 项测试。
- `reports/fusion/resident_optimizer/flow_integration/gui_model_accuracy_r816.md` + `gui_model_accuracy_r816/` 截图与 metrics 结果。
- 未改 `src/bbox_fusion.py`、`configs/fusion_sources.json`、`src/model_gateway.py`、`configs/model_registry.json`。
