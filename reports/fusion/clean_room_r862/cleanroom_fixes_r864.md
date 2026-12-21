# 干净客户端冷启动验收 r862 的坑修复（cleanroom-fixes-r864）

- 执行：`cleanroom-fixes-r864`（子 Agent）；时间：2026-12-21 12:53–13:2x（Asia/Shanghai）
- 工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`（HEAD 仍为 `96b4c6a2…`，**未 commit**；工作树原本已有大量未提交改动）
- 依据：`reports/fusion/clean_room_r862/CLEAN_ROOM_ACCEPTANCE_r862.md` §5 K1/K2/K3/K5/K7
- 边界：**未杀/未重启 8000**，未重建 `dist/lab-safety-agent-clean`（避免覆盖 r862 验收物；见 §6 重建建议）；所有测试用 `test_client` / 临时项目；干净副本冒烟用系统临时目录 + 随机空闲端口（60621），跑完已删除临时副本。
- 结论：**K1、K2（含 API 源假可用）、K3、K5、K7 已修**；K4（`/api/compare` 400，无入口）与 K6（策略版本上游状态）未动，仍为已知边界。

## 1. Findings 修复状态

| Finding | 状态 | 修复 / 证据 |
| --- | --- | --- |
| K1 本地 YOLO/化学相被静默跳过 | **已修** | `/api/status`、`/api/ai_overview` 新增 `warnings`、`local_weights_missing`、`local_weights`、`local_yolo_available`、`local_chemical_available`；`/api/gateway_status` 新增同名字段 + `local_warnings`（不改旧 `warnings`/`status`，避免破坏 gateway 回归）。GUI 顶部新增 `#localWeightsNotice`，缺失时显示「**本地权重缺失，已跳过本地 YOLO（仅 VLM）**」。 |
| K2 硬编码绝对路径 | **已修** | `configs/fusion_sources.json`、`configs/model_registry.json`、`models/lab_items_yolo.expert_router*.json` 全部 `D:/XHHinfo/...` → 相对仓库根；加载器按仓库根解析；`fusion_eval_r816.py` 复算 **AP50 0.8451 不变**。 |
| K2 API 源 `preds_path` 不在包内却 `available` | **已修** | `/api/fusion_sources`：`preds_path` 声明但不存在 → `status=cache_missing` / 「缓存缺失·需先跑预测」、`cache_missing=true`、`runtime_available=false`，顶层带 `cache_missing_sources` / `warnings` / `runtime_available_count`；`bbox_fusion.available_sources()` 对 API 源检查 `preds_path`。 |
| K3 「待复核」2 vs 1 | **已修** | 新报告 `summary.pending_review = 2`（队列口径），结果卡改读它；与 `/api/events.queue_count`、`/api/events/review-queue.count` 均为 2。`summary.needs_human_review=1` 保留原「逐条优先复核标记」语义，不再被结果卡当队列数。 |
| K5 `start_gui.bat` 写死 8000 / requirements 不含 ultralytics | **已修** | `.bat` 读 `%1` > `SAFETY_GUI_PORT` > 8000；`requirements.txt` 正式列出可选 `ultralytics>=8.0.0` 并注明本地 `.pt` 可选、会拉 torch。 |
| K7 无仓库级 LICENSE | **已修** | 新增 `LICENSE`：**该仓库未授予开源许可，仅内部使用**（不擅自给 MIT/Apache）；明确第三方依赖/权重/数据/图片仍受各自许可约束。 |
| K4 `/api/compare` 400 | 未动（边界） | `data/` 有意不入包，页面无入口；保持 r862 结论。 |
| K6 策略版本上游状态 | 未动（边界） | 属上游历史状态，未在本轮范围。 |

## 2. 改了什么

### 2.1 K2 相对路径（改 config 前已备份）

备份：`reports/fusion/clean_room_r862/pre_r864_backup/`（含 2 个 config、3 个 expert router、`start_gui.bat`、`requirements.txt`）。
改后备份对比：`fusion_sources.json`、`model_registry.json`、`start_gui.bat`、`requirements.txt` 字节均变化；所有 JSON 重新 `json.loads` 校验通过。

| 文件 | 原路径（5 个） | 新路径（相对仓库根） |
| --- | --- | --- |
| `configs/fusion_sources.json` `coco_yolo_ens.weights_paths` | `D:/XHHinfo/datasets/lab-yolo/yolo26l.pt`、`D:/XHHinfo/relate-sandbox/weights/yolo26m.pt`、`D:/XHHinfo/datasets/lab-yolo/yolo26x.pt`、`D:/XHHinfo/tmp/yolo_rescue_weights/yolo11l.pt`、`.../yolo11x.pt` | `weights/coco_yolo_ens/yolo26l.pt`、`weights/coco_yolo_ens/yolo26m.pt`、`weights/coco_yolo_ens/yolo26x.pt`、`weights/coco_yolo_ens/yolo11l.pt`、`weights/coco_yolo_ens/yolo11x.pt` |
| `configs/model_registry.json` `coco_yolo_ens.weights_paths` | 同上 | 同上 |
| `models/lab_items_yolo.expert_router.json` / `_cpu.json` | `D:\XHHinfo\datasets\lab-yolo\runs\<run>\weights\...`、`...\rfdetr_ab\...` | `weights/expert_router/runs/<run>/weights/...`、`weights/expert_router/runs/rfdetr_ab/...` |
| `models/lab_items_yolo.expert_router_chemeq25.json` | `D:\XHHinfo\projects\lab-safety-agent-v0.1\models\lab_items_yolo.pt`、`...\chemeq25_yolo11n.pt` | `models/lab_items_yolo.pt`、`models/chemeq25_yolo11n.pt` |

- `configs/fusion_sources.json` 的 `coco_yolo_ens.notes` 里那条 `D:/XHHinfo/tmp/yolo_rescue_weights` 也改写为相对路径说明；`model_registry.json` 的 notes 同步；全文件 now 无 `XHHinfo`。
- 加载处：
  - `src/bbox_fusion.py::_resolve` 原本就基于 `ROOT`（仓库根），本轮补强 `_is_available`（见 2.2）。
  - `src/model_gateway.py::resolve_weights_path` 原本就基于 `ROOT`。
  - **`src/lab_yolo.py::_load_expert` 原本 `Path(spec["weights"])` 按 CWD 解析**；本轮补上「相对路径 → `PROJECT_ROOT / path`」（唯一超出任务列举文件的改动，必须，否则 expert router 相对路径不能工作；默认 expert router 关闭）。
- **本机 staging**：因 `test_model_gateway_r816` 要求「real registry 里所有相对 weights_paths 都真实存在」，把 5 个既有 coco 权重从原位置**硬链接**到 `weights/coco_yolo_ens/`（同盘硬链接，不额外占空间；`weights/` 已被 `.gitignore` 忽略，不入 git、不入 clean 包）。原外部文件未移动/未改。expert-router 权重未 staging（默认关闭，无测试要求存在）。
- 默认融合配方未动：`bf.active_sources()` 仍为 `[deepseek_vlm, owlv2, vlm_v3, kimi_vlm]`，8 路来源、权重 1.5/1.0/0.6/1.0、iou .46/conf_type max/count_norm 均不变。

### 2.2 K2 预测缓存可用性（API 源不再假 available）

- `src/bbox_fusion.py::_is_available`：
  - `kind == "api"`：先看声明的 `api_key_env`；**若声明了 `preds_path`，必须该文件存在**，否则 `False`；未声明 `preds_path` 的老语义保持（只按 env）。
  - 本地源：`weights_paths` 任一存在 **或** `preds_path` 存在即 True（旧代码只在 `weights_paths` 为空时才看 preds，导致已声明但暂不在仓库的权重把缓存预测也判死）。
- `app/server.py::_fusion_status`：`excluded`/`training` 优先；API 源 `preds_path` 声明但不存在 → `cache_missing`；`local_weights` 且状态 ready/available/ok、声明了路径但权重与缓存全缺 → `missing_weights`（不再因为 config 写 `status: ready` 就显示「可用」）。`FUSION_STATUS_LABELS` 增加 `cache_missing: 缓存缺失·需先跑预测`。
- `app/server.py::_fusion_source_view` 新增字段：`preds_declared`、`preds_available`、`cache_missing`、`runtime_available`；`_fusion_sources_payload` 新增 `cache_missing_sources`、`runtime_available_count`、`warnings`（只对已启用且缓存缺失的源提示）。
- GUI：融合来源卡支持 `cache_missing` 状态，已启用但 `runtime_available=false` 加「运行时不可用」pill；`/api/fusion_sources.warnings` 以 banner 显示。
- 干净包实测（临时干净副本）：`deepseek_vlm`/`vlm_v3`/`kimi_vlm` → `cache_missing`；`owlv2`（enabled）→ `missing_weights`；`runtime_available_count=0`；顶层 warnings：`缓存缺失·需先跑预测：deepseek_vlm、owlv2、vlm_v3、kimi_vlm…`、`本地权重缺失，已跳过：owlv2`。

### 2.3 K1 权重缺失显式提示

- `app/server.py::_local_weights_info` 检查 `models/lab_items_yolo.pt`、`models/heinsight_chemical.pt`（与 `scripts/check_env.py` 同一组两个文件）。
- `/api/status`、`/api/ai_overview` 追加 `warnings` / `local_weights_missing` / `local_weights` / `local_yolo_available` / `local_chemical_available`。
  - 两缺失时 warning 为：`本地权重缺失，已跳过本地 YOLO（仅 VLM）；化学相检测同样跳过；缺失：models/lab_items_yolo.pt、models/heinsight_chemical.pt`。
  - 两个都存在时为空；只有 chemical 缺失时用「化学相检测」措辞。
- `/api/gateway_status`：**旧 `warnings` 与 `status` 不动**（`test_gateway_wiring_r825` 用临时项目断言 `warnings==[]`/`status=="ok"`；`summary` 字段也保持）；新增 `local_weights_missing`、`local_weights`、`local_yolo_available`、`local_chemical_available`、`local_warnings`。网关原有 `summary.missing_weights` 仍保留（clean 冒烟里为 5）。
- GUI：`ui/index.html` 在 `.page-head` 下新增 `#localWeightsNotice`（`.banner.warn`，`role=status`，`aria-live=polite`）；`renderLocalWeightsNotice()` 读 `/api/status` 的 `local_weights_missing` / `warnings`，在 boot、每次 `renderEnv`、保存设置后重取 status 时刷新；离线模式隐藏。模拟模式且缺权重时也会显示（并说明未配 VLM API 时仅能演示）。
- 兼容：mock/无权重旧路径不变；权重存在时（主仓 `models/` 有 .pt）`/api/status.warnings=[]`。

### 2.4 K3 统一「待复核」口径

**根因（r862 数据）**：三处不同东西被并排显示：
- 值班总览 `queueCount` = 复核队列条数：`rejected` 的 spill 不在队列，2 条 `uncertain` 在 → **2**（`/api/events` 的 `queue_count` 与 `/api/events/review-queue.count` 都是 2）。
- 结果卡 `reportReviewCount` 用 `summary.needs_human_review` = `finding.needs_human_review` 的 **逐条标记** 之和：只有被 `rejected` 的 spill `needs_human_review=true` → **1**（且这条反而不在队列）。
- 数字都不假，但把「队列条数」和「优先复核标记数」并排比，必然误导。

**修复**：
- `app/server.py::_pending_review_count(findings)`：按 `EventStore.list_events(review_queue=True)` 的同一规则计数 —— 无 `reviewer` 且 `status not in {rejected, resolved}`。
- `api_analyze` 在全部 finding 变换（PPE 豁免、coverage policy）之后、写 reports 之前写入 `payload["pending_review"]` 与 `payload["summary"]["pending_review"]`（随报告 JSON 落盘，`/api/latest` 也有）。
- `ui/index.html::reportReviewCount(data)`：优先 `summary.pending_review`；旧报告按同一规则现算（`!reviewer && status∉{rejected,resolved}`）；仅离线演示样例（`strategy_version==='offline'`）沿用 `needs_human_review` 标记；结果卡「待复核」badge 加 title 说明口径。
- **未改** `summary.needs_human_review` 的语义（仍是「优先复核」逐条标记；报告 MD 里「需人工优先复核 1 条」与此一致）；结果卡 headline 改用队列数：「发现 3 项线索，2 项需要复核」。
- 验证（新测试 `test_pending_review_count_matches_queue_endpoints`，r862 同构数据：2 uncertain(conf .49) + 1 rejected needs_human_review=true）：`summary.needs_human_review==1`、`summary.pending_review==2`、`/api/events.queue_count==2`、`/api/events/review-queue.count==2`、`/api/latest.summary.pending_review==2`。

### 2.5 K5 启动 / 依赖

- `start_gui.bat`（改为 **CRLF**，`call "%PY%"`，`setlocal EnableExtensions`）：
  - 端口优先级：**第 1 个参数 `%~1` > `SAFETY_GUI_PORT` > `8000`**；主机同理 `%~2` > `SAFETY_GUI_HOST` > `127.0.0.1`。
  - `check_env.py` 仍先跑；服务失败时打印 `If port N is in use, try: start_gui.bat 8001`。
  - 实测（stub `python.bat` 记录转发参数）：`start_gui.bat 8234`（env=8123）→ `--port 8234`；无参数 env=8123 → `--port 8123`；都无 → `--port 8000`；`--host 127.0.0.1` 正常。`call` 与真实 `.venv\Scripts\python.exe` 也验证可用。
- `requirements.txt`：正式列出 `ultralytics>=8.0.0`，注释写明「本地 .pt 目标检测可选；会拉起 torch；干净包无权重时装了也不会有本地检测」。
- `README.md`：补 `start_gui.bat [port]` / `SAFETY_GUI_PORT`、`--port`、权重缺失提示与 `LICENSE` 说明。
- `start_gui.ps1` 原本已支持 `-Port` + `SAFETY_GUI_PORT`，未改。

### 2.6 K7 许可

- 新增仓库根 `LICENSE`（中文）：未授予开源许可、仅内部使用；不得复制/修改/分发/公开传播/商用；第三方依赖、预训练权重、数据集、图片仍受各自许可约束；对外发布需另补正式许可与数据声明。**没有**写 MIT/Apache。
- `reports/fusion/clean_room_r862/work/build_clean_copy.py`：拷贝清单加 `LICENSE`；clean README 优先取新 `README_clean_r864.md`（旧 r862 版保留）。
- 新增 `reports/fusion/clean_room_r862/work/README_clean_r864.md`：按 r864 修正「已知边界」并更新启动/依赖/许可说明。
- 数据/图片版权仍在主仓 `reports/...`；对外分发前仍需人工确认（K7 的边界未变）。

### 2.7 既有测试的一处 fixture 修正（未弱化断言）

`tests/test_gui_refresh_r838.py::proj_with_config` 原本只拷 `configs/fusion_sources.json` 不拷任何预测缓存；r864 后 API/缓存源缺 `preds_path` 会正确变 `cache_missing`，该测试仍断言 `kimi.status=="available"` 会失败。修法：fixture 按 config 的 `preds_path` 把主仓真实 preds 文件一并拷进临时项目（**真实项目本就带这些缓存**），断言全部原样保留。这正是修复后的正确语义；不是放水。

## 3. 备份 / 关键哈希

备份目录 `reports/fusion/clean_room_r862/pre_r864_backup/`（`fusion_sources.json`、`model_registry.json`、3 个 `lab_items_yolo.expert_router*.json`、`start_gui.bat`、`requirements.txt`）。

| 文件 | r864 前 SHA256 前 16 | r864 后 SHA256 前 16 |
| --- | --- | --- |
| `configs/fusion_sources.json` | `412461DA2B5290FC` | `4EBDBDFD7878248D` |
| `configs/model_registry.json` | `05ECFEC6C22B5157` | `EBE11D28A3C09E34` |
| `models/lab_items_yolo.expert_router.json` | `4136D8F2E23E6B2D` | `376C798FA9FE52B7` |
| `models/lab_items_yolo.expert_router_chemeq25.json` | `4873533A8A345C13` | `7AF6F86DEFAA46AD` |
| `models/lab_items_yolo.expert_router_cpu.json` | `D87B514AE91C59F6` | `077D1713E9AA389B` |
| `start_gui.bat` | `520ECE9797724435` | `DFBC0D86F45C695C` |
| `requirements.txt` | `2E087779399A46C0` | `015DE089E2C3CB0E` |

其他：`LICENSE` `CD1E6FE6…`；`app/server.py` `8134A0ED…`；`ui/index.html` `865FA666…`；`src/bbox_fusion.py` `00058DCD…`；`src/lab_yolo.py` `8C3DA493…`。

## 4. 验证结果

### 4.1 目标回归

```powershell
.venv\Scripts\python.exe -m pytest -q tests/test_bbox_fusion_r816.py tests/test_model_gateway_r816.py `
  tests/test_gateway_wiring_r825.py tests/test_usermodel_flow_r839.py tests/test_gui.py tests/test_gui_a11y.py `
  tests/test_gui_ai_transparency_r810.py tests/test_gui_controls_r855.py tests/test_gui_high_risk_ppe_r773.py `
  tests/test_gui_model_accuracy_r816.py tests/test_gui_refresh_r838.py tests/test_server_api.py `
  tests/test_selfevo_api_r791.py tests/test_cleanroom_r864.py
# 209 passed, 2 skipped in 27.44s   （改动前基线：196 passed, 2 skipped in 38.42s）
```

- 新增 `tests/test_cleanroom_r864.py`：**13 passed**（相对路径扫描、相对解析、expert router 解析（fake torch/ultralytics）、`available_sources` preds 语义、clean 项目 status/ai_overview warnings、有/无权重两态、gateway 同步、fusion `cache_missing`、缓存存在恢复 available、pending_review 与两端点一致、UI 静态接线、bat 端口真实转发、LICENSE/requirements）。
- 附加相关：`tests/test_events.py tests/test_combined_expert_audit.py tests/test_chemeq25_risk_consumption.py` → **33 passed, 2 xfailed**。
- 未跑全量 `pytest tests`（旧套件 2600+ 项，需旧 data/weights；本轮按 lead 指定集合 + 相关补充）。`pip install -r requirements.txt` 新列 ultralytics 未实际重装（本机已装 ultralytics/torch；不联网改环境）。

### 4.2 `scripts/fusion_eval_r816.py` 复算（config 默认不变）

```
[config] enabled=['deepseek_vlm', 'owlv2', 'vlm_v3', 'kimi_vlm'] AP50=0.8451 TP=63 preds=252 (expected AP50=0.8451 TP=63 preds=252) ok=True
[verify] singles_ok=True anchors_ok=True config_default_ok=True total_ok=True
```

`reports/fusion/resident_optimizer/fusion/runtime_r816_results.json` 被脚本正常重写（未提交）。**AP50=0.8451 未变**；8 路单源、锚点全部 ok。

### 4.3 干净副本真实 HTTP 冒烟（`work/r864_clean_smoke.py`，证据 `evidence_r864/`）

- 用与 `build_clean_copy.py` 同口径在系统临时目录构建干净副本：**157 文件**（r862 156 + LICENSE），`has_pt=false`、`has_reports_preds=false`、`has_license=true`。
- 启动自己的 server 于随机空闲端口 **60621**（`subprocess.Popen`，跑完 terminate 并删临时副本）；**未触碰 8000**。
- `evidence_r864/clean_smoke.json`：`ok=true`，10 项 checks 全 true：`server_ready`、`status_warns_local_yolo`、`status_no_local_weights`、`ai_overview_same_warning`、`api_sources_cache_missing`、`owlv2_missing_weights`、`gateway_syncs_local_weights`、`ui_has_local_weight_notice`、`ui_has_cache_missing_label`、`events_empty_on_fresh_copy`。
- 实测干净副本 `/api/status.warnings = ["本地权重缺失，已跳过本地 YOLO（仅 VLM）；化学相检测同样跳过；缺失：models/lab_items_yolo.pt、models/heinsight_chemical.pt"]`；`/api/gateway_status.summary.missing_weights=5` 且 `local_warnings` 同文案；`/api/fusion_sources` 状态见 §2.2。
- `evidence_r864/server_stderr.log` 10 行（Flask 启动提示 + 请求日志），`Traceback/Error` 0 条。

## 5. 交付文件

| 路径 | 说明 |
| --- | --- |
| `app/server.py` | K1/K2/K3 后端（warnings、fusion cache_missing、pending_review） |
| `src/bbox_fusion.py` | `_is_available` preds 语义 + 文档 |
| `src/lab_yolo.py` | expert router 相对权重按 `PROJECT_ROOT` 解析 |
| `ui/index.html` | 权重缺失 notice、融合 cache_missing/运行时不可用、结果卡统一 pending_review |
| `configs/fusion_sources.json`、`configs/model_registry.json` | 相对路径（原文件备份在 `pre_r864_backup/`） |
| `models/lab_items_yolo.expert_router*.json` | 相对路径 |
| `start_gui.bat`、`requirements.txt`、`README.md`、`LICENSE` | K5/K7 |
| `weights/coco_yolo_ens/*.pt` | 本机硬链接 staging（gitignored，不入包；仅为本机 runtime 测试/真实可用） |
| `tests/test_cleanroom_r864.py` | 新增 13 项回归 |
| `tests/test_gui_refresh_r838.py` | fixture 补 preds 文件（断言不变） |
| `work/README_clean_r864.md`、`work/build_clean_copy.py` | clean 包 README 与构建清单（含 LICENSE） |
| `work/r864_clean_smoke.py`、`evidence_r864/clean_smoke.json`、`server_std*.log` | 干净副本真实 HTTP 冒烟脚本与证据 |
| `pre_r864_backup/` | 改前备份 |

报告：`reports/fusion/clean_room_r862/cleanroom_fixes_r864.md`（本文件）。

## 6. 未做 / 交给 lead

1. **未重建 `dist/lab-safety-agent-clean`、未重打 zip/manifest**：r862 验收物仍为旧包；需要时由 lead 在确认后重跑 `work/build_clean_copy.py`（现已会拷 `LICENSE` 且优先用 `README_clean_r864.md`）→ `pack_clean_zip.py` → `verify_deliverable.py`。注意 `build_meta`/manifest 的 `acceptance` 字样仍是 `clean-room-r862`，若要改名请 lead 决定。
2. `configs/model_registry.json` 的 `last_health` 仍为 `ok / 5/5`：因主仓已把 coco 权重硬链接到 `weights/coco_yolo_ens/`，本机确实存在；**干净包**无权重时 `/api/gateway_status` 会实时探测为 `missing_weights`（冒烟已确认 summary.missing_weights=5），不会沿用旧 `last_health`。
3. K4 `/api/compare` 400、K6 策略版本历史状态未改（边界）。
4. 未 commit；8000 等既有进程均未触碰。
5. 若 lead 之后要改 `ui/index.html`/`app/server.py`（如反馈草案晋升按钮），可以直接接手；`cleanroom-fixes-r864` 已停止改这两文件。
