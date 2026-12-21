# QA 全量测试体检 + 失败排查（r855，2026-12-21）

- 时间：2026-12-21 11:27–11:48（Asia/Shanghai）；执行：`docs-polish-r855`
- 目录：`D:\XHHinfo\projects\lab-safety-agent-v0.1`；HEAD `96b4c6a` + **未提交工作树**（终态 1047 项，见 §3）
- 环境：Windows，`.venv` Python **3.12.14**，pytest **9.2.0**
- 命令：`.venv\Scripts\python.exe -m pytest -q tests/ -ra --tb=short`
- 原始日志：基线 `reports/fusion/qa_r855_pytest_raw.txt`；终态 `reports/fusion/qa_r855_pytest_after_gui3_raw.txt`
  （中间两次：`qa_r855_pytest_after_gui_raw.txt`、`qa_r855_pytest_after_gui2_raw.txt`，仅留档）

## 1. 全量结果（先看）

### 1.1 终态全量（r855 GUI 改动 + EA-03 修复落地后，**以这一行为准**）

2026-12-21 11:45 起跑，**42.07 s**，HEAD `96b4c6a` + 未提交树（1047 项）：

| passed | failed | skipped | xfailed | warnings |
| ---: | ---: | ---: | ---: | ---: |
| **2618** | **1** | **2** | **2** | 3 |

- 唯一失败仍是 `tests/test_prelabel_guard.py::test_prelabel_guard_self_test`（既有回归，§2）。
- 2 skipped 同基线（symlink 权限）；2 xfailed = `tests/test_combined_expert_audit.py` 的 2 项。
- r855 变化：新增 `tests/test_gui_controls_r855.py` **16 passed**；G3（`test_gap_settings_saved_visual_model_should_enter_fusion`）
  去掉 strict xfail 后**转通过**，故 xfailed 3→2；`tests/test_gui_refresh_r838.py` / `test_usermodel_flow_r839.py` /
  `test_gui_model_accuracy_r816.py` 同步更新。EA-03（回滚列表断链）与 EA-04（当前版回滚文案）均由 r855 修复，
  在 `resident_optimizer/evidence_audit/test_evidence_gap_r831.py` 中移除 xfail 转通过；EA 专项单独跑
  `test_evidence_gap_r831.py + test_evidence_gap_r852.py` → **20 passed, 3 xfailed**（剩 EA-05/06/07）。这些文件不在 `tests/`，不改变全量计数。
- 对 r843 记录（2590 passed）：终态 **+28 passed**。
- ⚠ 本轮曾出现 2 次**中间态**失败（见 §1.3），终态复跑均不再出现；若 CI 复现，按 §1.3 排查，不当成源码回归。

### 1.2 基线全量（r855 GUI 改动落地前，11:27–11:28）

| passed | failed | skipped | xfailed | warnings | 用时 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **2601** | **1** | **2** | **3** | 3 | **37.56 s** |

- 唯一失败：`tests/test_prelabel_guard.py::test_prelabel_guard_self_test`（稳定复现，单跑 0.29s；根因见 §2）。
- 2 skipped：`tests/test_server_api.py:251` ×2 —— Windows 当前令牌无 symlink 权限（`WinError 1314`），属已知环境限制。
- 3 xfailed（均为 strict，见测试文件）：
  - `tests/test_combined_expert_audit.py::test_error_is_cleared_after_successful_expert_retry`
  - `tests/test_combined_expert_audit.py::test_hard_override_is_applied_on_expert_success_path`
  - `tests/test_usermodel_flow_r839.py::test_gap_settings_saved_visual_model_should_enter_fusion`（G3）
- 3 warnings：`src/calibration.py:134` 的 `np.trapz` DeprecationWarning（numpy 迁移提示，非失败）。
- 对比 r843 记录（2590 passed / 1 failed / 2 skipped / 3 xfailed）：本轮 **+11 passed**，失败集不变，无新增失败。
- ⚠ 基线时 G3 为 `xfail(strict=True)`；r855 已修好并同步去掉 marker，终态为 passed（见 §1.1）。

### 1.3 中间两次全量的时序 flake（均未在终态复现）

1. `qa_r855_pytest_after_gui_raw.txt`（11:39）：`test_acceptance_runner_writes_evidence_events_and_rollback` 失败。
   产物 `manifest.json`：`queue.capacity=2, produced=5, dropped=3, drop_rate=0.6`，`frames_processed=2`、`events=0`
   → `expected_events=false`。单跑该文件 **3 passed（0.24s）**、终态全量通过。
   这是**时序敏感**：mock detector 很快、producer 一次塞 5 帧，容量 2 的队列在 CPU 繁忙时被 consumer 来不及消费而丢 3 帧；
   测试用 `--max-drop-rate 1` 允许丢帧，却又要求必须有事件。建议：测试加 `--queue-size 8`（或更大）/减低 production 速度，
   或在 runner 里对 `expected_events` 门限考虑丢帧，别用"丢帧容忍 + 必出事件"的组合。
2. `qa_r855_pytest_after_gui2_raw.txt`（11:43）：`test_gui_controls_r855.py::test_ui_walkthrough_endpoints_and_assets_are_200`
   `GET /prototype.html` 404。当时 `gui-controls-r855` 正在写该测试文件（mtime 11:43:56，恰好覆盖运行窗口）；
   单跑该文件 **16 passed（4.57s）**、终态全量通过。判为并发修改测试/夹具的瞬时态，不是产品缺陷。

## 2. 失败排查：`test_prelabel_guard_self_test`

### 2.1 现象

```
AssertionError: assert ['train_detec...manifest.csv'] == []
  Left contains 2 more items, first extra item: 'train_detector gate did not reject the candidate dataset'
```

直接调用 `scripts/validate_prelabel_manifest.py::self_test()` 返回 2 条：

1. `train_detector gate did not reject the candidate dataset`
2. `train_detector gate rejected a valid confirmed GT fixture: cannot build holdout index (refusing to train): strict_v2 manifest is required but missing: D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2\image_manifest.csv`

### 2.2 根因链

1. **提交 `5d849b2`（2026-12-18，"Harden focused review, training gates, and evaluation integrity"）**给
   `scripts/train_detector.py::gate_training_data()` 加了强制训练门禁：每次都用
   `prelabel_guard.build_default_holdout_index(project_root, max_distance=...)` **重新构建 holdout 索引**。
2. `build_default_holdout_index()` 在不传 `strict_v2_root` 时用硬编码默认值
   `prelabel_guard.DEFAULT_STRICT_V2_ROOT = D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2`。
   **该目录现已不存在**（`D:\XHHinfo\datasets\lab-yolo` 下只有 `unified_v12_clean_lowap`、`unified_v13_clean_weak2` 等；
   全盘 `D:\XHHinfo` 也搜不到 `image_manifest.csv`），于是 `add_strict_manifest()` 抛
   `FileNotFoundError: strict_v2 manifest is required but missing` → `gate_training_data` 包成
   `GateError("cannot build holdout index ...")`。
3. self-test 自己用 `_make_fixture()` 在**临时目录**造了 `strict_v2` 并构造了带 `strict_v2_root=strict` 的 `holdout`，
   但随后调用 `train_detector.gate_training_data(out)` 时，gate 内部**不接收**外部 holdout，也没有
   manifest 字段/env 可覆盖 strict 根 → 又去读那个不存在的硬编码路径。
4. self-test 对 candidate 的断言只认错误文本含 `"validator rejected"` 或 `"human_confirmed"`；实际拿到的是
   `"cannot build holdout index"` → 断言 1 失败；confirmed GT fixture 也被同一错误拒绝 → 断言 2 失败。
   两条失败同一根因。

### 2.3 定性：既有问题（已提交代码的回归），**不是 r790–r855 未提交改动引入**

- `git log -- scripts/train_detector.py scripts/validate_prelabel_manifest.py tests/test_prelabel_guard.py`
  最后一次改动均为 `5d849b2`（12-18）；三个文件当前均**无未提交修改**（`git status` 干净）。
- 同一提交同时加了 gate 与 self-test，但 fixture 没覆盖 gate 重算 holdout 的路径；随后 `strict_v2` 数据目录从磁盘消失，
  使问题暴露。属"既有回归 + 数据路径迁移遗漏"。
- 影响不止测试：**当前机器上任何真实 `train_detector.py --data-dir <human_confirmed_GT> --gate-only` 都会以
  "cannot build holdout index ... strict_v2 manifest is required but missing" 被 fail-closed 拒绝**；
  门禁逻辑本身是保守设计，但默认路径已失效，训练入口实际不可用。

### 2.4 修复建议（只读分析，**未改源码**）

- **推荐（生产侧，约 10 行）**：让 strict 根可配置并让 self-test 使用自己的 fixture。
  在 `gate_training_data()` 里：`strict_root = manifest.get("holdout", {}).get("strict_v2_root") or os.environ.get("SAFETY_STRICT_V2_ROOT")`，
  有值则 `build_default_holdout_index(project_root, max_distance=..., strict_v2_root=strict_root)`；
  `validate_prelabel_manifest.self_test()` 在构造 candidate manifest 时把 `holdout={"strict_v2_root": str(strict)}` 写进去
  （或 setenv）。同时把 `prelabel_guard.DEFAULT_STRICT_V2_ROOT` 改成当前真实数据位置（若数据还在别处）。
- **最小（只让测试转绿，2–3 行）**：在 `self_test()` 的 gate 调用前临时把
  `prelabel_guard.DEFAULT_STRICT_V2_ROOT = strict`（`finally` 恢复）。
  **已验证此假设**：用临时脚本（`tmp/_r855_fixprobe.py`，未入库）先 `_make_fixture(root)` 再把
  `prelabel_guard.DEFAULT_STRICT_V2_ROOT` 指向 fixture 的 `strict_v2`，`self_test()` 返回 `[]` → 其余 20+ 项自测全部通过。
  缺点：真实训练在本机仍会被拒（默认路径依旧不存在），测试会掩盖这个问题。
- **数据侧**：恢复 `unified_v4_clean_strict_v2`（至少 `image_manifest.csv` + val/test 图像）或更新默认路径；
  仅恢复 manifest 可让 gate/测试通过，但真实训练/评测还需要图。
- 建议同时给 `gate_training_data` 的 `GateError` 文本加可操作提示（当前只说 "cannot build holdout index"，
  用户不知道要补哪个目录）。

## 3. `git status --short` 概览与提交建议（未 commit）

### 3.1 数量（终态 11:46；基线 11:27 为 1038 项）

- 终态默认 `git status --short`：**1047 项 = 368 modified + 677 untracked + 2 deleted**
  （含本轮 `README.md` 指针、`SOFTWARE_README_r855.md`、`qa_r855_fulltest.md`、4 个 pytest 原始日志、
  `tests/test_gui_controls_r855.py` 等；基线 11:27 为 1038 = 367 M + 669 ?? + 2 D）。
- 终态 `git status --short -uall`（展开未跟踪目录）：**25,010 项 = 368 M + 24,640 ?? + 2 D**（基线 24,958）。
- 终态默认视图按顶层目录：`reports` 974（358 M + 616 ??）、`data` 27（25 ?? + 2 D）、`scripts` 16、`tests` 13、
  `src` 8（4 ?? + 4 M）、`configs` 2 ??、`tmp*` 3、`weights` 1 ??、`app` 1 M、`ui` 1 M、`README.md` 1 M。
- `-uall` 下的大头：`reports/fusion/resident_optimizer` **7,597 文件 / 约 6.0 GB**（其中 `openvocab` 4.5 GB：
  HF 权重 `model.safetensors`、`mobileclip_blt.ts`、`.tf446` 里还夹着整套 site-packages）；
  `data/chemeq25_v3_clean` 9,037 文件；`reports/risk_parallel` 4,031 文件 / 140 MB；`weights/` 337.6 MB；`tmp*/` 462 文件 / 97.5 MB。
- 2 deleted：`data/augmentation_candidates/manifest.json`、`data/augmentation_candidates/review.csv`（需确认是恢复还是有意删）。

### 3.2 建议提交清单（分批，**先别 `git add -A`**）

1. **核心源码**：`src/bbox_fusion.py`、`src/model_gateway.py`、`src/mainpath_orchestrator_r788.py`、`src/risk_judge_mainpath.py`（新）；
   `src/human_review_loop.py`、`src/self_evolution.py`、`src/shadow_evidence_store.py`、`src/experience_dataset.py`（改）。
2. **服务/界面**：`app/server.py`、`ui/index.html`。
3. **配置**：`configs/fusion_sources.json`、`configs/model_registry.json`（**当前未跟踪，新克隆会缺**）；
   建议补 `configs/*.example.json`；`.env`、`configs/llm_config.json` 不入库。
4. **测试**：新增 12 个（含 r855 `tests/test_gui_controls_r855.py` 16 项）+ `tests/test_shadow_e2e_loop_r759.py`（改）；
   G3 strict xfail 已移除并转通过；EA-03 的 xfail 在 `reports/.../evidence_audit/test_evidence_gap_r831.py` 内同步移除。
5. **脚本**：`scripts/fusion_eval_r816.py`、`model_gateway_probe.py`、`train_stageB/C_r795/r797.py`、`ultrafast_bbox_r804.py` 等 14 新 + 2 改。
6. **文档/证据（精选）**：`README.md`（指针 4 行）、`reports/fusion/SOFTWARE_README_r855.md`、`qa_r855_fulltest.md`、
   `COMPLETION_SCORE_r843.md`、`resident_optimizer/evidence_audit/EVIDENCE_AUDIT_r852.md`、`MODEL_GATEWAY_PLAN_r817.md`、`resident_optimizer/flow_integration/reviewloop_fix_r841.md`、
   `resident_optimizer/evidence_audit/fix_ea03_r855.md`、`resident_optimizer/flow_integration/gui_controls_r855.md`、
   `resident_optimizer/*/STATUS.md`、各轮关键 `*.md/.json`；**不要**提交 `resident_optimizer/openvocab/weights/**`、
   `*.safetensors`、`*.pt`、`*.pkl`、`_work/`、`.tf*/`、`tmp*/`、`weights/`。
7. **`.gitignore` 补充**：`reports/fusion/resident_optimizer/**/weights/`、`*.safetensors`、`**/_work/`、`**/.tf*/`、
   `reports/**/*.pkl`、`configs/fusion_sources.json.bak`、`configs/backups/`、`configs/fusion_sources_audit.jsonl`、`tmp*/`。

## 4. 软件细节缺口（5 条最值得补，给 lead）

1. **`start_gui.ps1` 缺失 + 端口写死**：只有 `start_gui.bat` / `start_gui.sh`，Windows PowerShell 用户没有入口；
   bat 把 `--port 8000` 写死且端口占用时只抛原始 Flask 报错。建议补 `start_gui.ps1`（参数 `-Port`、读 `SAFETY_GUI_PORT`）、
   启动前检测端口并给中文提示。
2. **`scripts/check_env.py` 与实际配置矛盾（已复现）**：它只读 `configs/llm_config.json`（Key 为空）并打印
   "API Key 为空，将使用模拟模式 / 0 个警告"，但 `.env` 里有 Key、`src/main.py status` 显示 `api` 模式（`glm-4v-flash`）。
   `start_gui.bat` 第一行就跑它 → 用户被误导。建议改用 `src.llm` 的 `.env` 加载逻辑，WARN 计入 warnings。
3. **关键配置未入库 + 缺样例**：`configs/fusion_sources.json`、`configs/model_registry.json` 未跟踪，新克隆没有网关/融合配置；
   且没有 `fusion_sources.example.json` / `model_registry.example.json`。建议入库当前默认 + 提供 example + 启动时校验 schema 并给修复提示。
4. **训练门禁路径写死 + 报错不可操作**（见 §2）：`D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2` 不存在 →
   任何训练被拒；`train_detector.py` 里还写死 `D:\XHHinfo\relate-sandbox\weights\yolo26m.pt`。建议路径全部可配置（env/manifest），
   缺失时打印期望目录与恢复命令。
5. **日志/审计/许可/仓库卫生**：服务端无日志文件与轮转（只有 stdout；工具日志 `reports/tool_calls.jsonl`，融合审计 r855 新增
   `configs/fusion_sources_audit.jsonl`）；仓库无 `LICENSE`；`reports/fusion/resident_optimizer` 下 6 GB 权重/缓存未 ignore。
   建议补 `LICENSE`、日志落盘与轮转、`.gitignore` 规则，并在 README 的"已知缺口"中保留。

> r855 已修/已交付：EA-03 回滚列表断链（`fix_ea03_r855.md`）、EA-04 当前版回滚文案；G3 设置保存的视觉模型进融合 +
> G5 融合来源在线开关/权重（`tests/test_gui_controls_r855.py` 16 passed）。EA-05/06/07 仍在；上面 5 条是仍值得补的软件细节。

> 另见：`reports/fusion/SOFTWARE_README_r855.md`（使用说明）、`reports/fusion/COMPLETION_SCORE_r843.md`、`reports/fusion/resident_optimizer/evidence_audit/EVIDENCE_AUDIT_r852.md`。
