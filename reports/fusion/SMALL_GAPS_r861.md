# 小缺口修复 r861（QA r855 §4 中的安全项）

- 时间：2026-12-21 12:29–12:45（Asia/Shanghai）；执行：`small-gaps-r861`
- 目录：`D:\XHHinfo\projects\lab-safety-agent-v0.1`；**未 commit**
- 依据：`reports/fusion/qa_r855_fulltest.md` §4、`reports/fusion/SOFTWARE_README_r855.md` §2.2/§10
- 边界：**未改** `app/server.py`、`ui/index.html`；**未改** `configs/fusion_sources.json` / `configs/model_registry.json` 现有值；未改数据或其它配置值。

## 0. 结论

| QA §4 缺口 | 本轮 | 关键证据 |
| --- | --- | --- |
| 1. 缺 `start_gui.ps1` + 端口写死 | **已补** | 新文件；端口占用提前中文提示；`-Port`/`-Host`/`SAFETY_GUI_PORT`；真实启动 `/api/status` 200 |
| 2. `check_env.py` 不读 `.env`、WARN 不计数 | **已修** | 实跑与 `src/main.py status` 一致（`api` / `glm-4v-flash`）；新增 3 个测试 |
| 3. 缺 example 配置 + 缺 `.gitignore` 规则 | **已补** | 2 个 example（脱敏、可被 loader 读取）；`.gitignore` 补权重/临时/备份；`git check-ignore` 验证 |
| 4. 训练门禁 strict 根写死 | **已修**（可配） | `test_prelabel_guard.py` **5 passed**；`--self-test` → `SELF-TEST OK`；默认缺失仍 fail-closed |
| 5. 日志/审计/许可/仓库卫生 | **未做** | 不在本轮；仅补了 `.gitignore` 的权重/临时/备份部分 |

## 1. 逐项改动

### 1.1 `start_gui.ps1`（新增）

- 参数：`-Port`（默认 8000）、`-Host`（默认 127.0.0.1）。PowerShell 的 `$Host` 是只读自动变量，所以实现为
  `[Alias('Host')][string]$BindHost = '127.0.0.1'`，命令行 `-Host 0.0.0.0` 正常工作。
- 端口：`-Port` 未显式传入时读 `SAFETY_GUI_PORT`（校验 1–65535）；显式 `-Port` 优先于环境变量。
- 启动前用 `TcpClient` 探测端口；占用时输出中文提示（含建议的下一个端口与 `-Port` 用法）并 `exit 1`，不再直接抛 Flask 原始报错。
- Python 选择：`.venv\Scripts\python.exe` → 回退 `python`；缺 Python 时中文报错退出。
- 顺序：`[1/2]` 跑 `scripts/check_env.py`（非 0 只警告、继续）→ 打印 `URL: http://<host>:<port>` 与 Ctrl+C 提示 → 前台执行
  `src/main.py serve --host <host> --port <port>`；非 0 退出时给换端口提示。
- 文件为 **UTF-8 with BOM**，Windows PowerShell 5.1 下中文正常；`Parser::ParseFile` 0 错误。
- 本机 PowerShell 执行策略为 Restricted，直接 `.\start_gui.ps1` 会被系统拦截（不是脚本问题）；推荐：
  `powershell -ExecutionPolicy Bypass -File .\start_gui.ps1 -Port 8001`（已写进脚本 `.NOTES`）。
- 实测（临时脚本，在临时空闲端口上；未占 8000/8123）：
  - 占用端口 `-Port 51913` → 返回码 1，输出含 `[WARN]`、端口号、`-Port` 提示；
  - `SAFETY_GUI_PORT=51913` 且不传 `-Port` → 命中同一占用（返回码 1）；同时传 `-Port 51914` 时按 51914 检测（显式优先）；
  - 正常启动 `-Port 51920` → `GET /api/status` 返回 200，`backend.mode=api`、`has_api_key=true`；日志含 `[1/2]`、`[OK] API Key 已配置`、
    `URL:   http://127.0.0.1:51920`；`taskkill /T /F` 后无残留监听。
  - **未做** Ctrl+C 自动按键验证（脚本前台同步运行、无 `pause`；Ctrl+C 为控制台标准行为）。

### 1.2 `scripts/check_env.py`（只做保守补读 `.env`）

- 新增 `load_env_file()`：与 `src/llm.py::load_env_file` 同一最小语义（`KEY=VALUE` / `export` / 引号 / 注释，**已有环境变量优先**）；
  只写 `os.environ`，不打印也不返回任何值。
- 新增 `resolve_settings()` / `key_source()`：与 `src/llm.py::load_llm_settings` 同一优先级——默认 `.env`/环境变量覆盖
  `configs/llm_config.json`；仅当该配置 `override_env=true` 时配置优先。**不 import `src.llm`**（自检要能在依赖未齐时运行，且避免加载重依赖）。
- 输出保留原有行文，仅把“模型配置”改为生效值，并新增 `.env` 读取与 Key 来源行；**不回显 Key**。本机实跑：

  ```
  [OK] 已读取 .env（5 项；不显示值；已有环境变量优先）
  [OK] 模型配置：https://open.bigmodel.cn/api/paas/v4 / glm-4v-flash
  [OK] API Key 已配置
  [OK] API Key 来源：.env / 环境变量（不显示值；与 src/main.py status 使用同一优先级）
  完成：0 个警告
  ```

  与 `src/main.py status`（`模型模式：api`、同 base_url/model、`API Key：已配置`）一致；不再出现“API Key 为空，将使用模拟模式”。
- WARN 计数补齐：Key 为空（原只打印不计数）、无配置且无 Key（原不计数）、配置不可读（原有）都 `warnings += 1`；
  无 `llm_config.json` 但 `.env` 有 Key 时视为 OK（不再误报）。脚本仍始终 `return 0`（信息性自检，与 release 文档口径一致）。
- 未改依赖/权重/Git LFS 检查，未打印 `.env` 任何值。

### 1.3 example 配置 + `.gitignore`

- 新增 `configs/fusion_sources.example.json`、`configs/model_registry.example.json`：从当前两个未跟踪配置**结构完整复制**
  （source/model 名称、enabled/weight、分数、notes 等均保留），没有新增/删除来源。
  - `D:/XHHinfo/...` 绝对权重路径全部替换为仓库内相对占位 `weights/coco_yolo_ens/*.pt`；notes 里的本机路径同步改写。
  - 顶层新增 `notes` 字段（JSON 不能注释）：说明这是模板、占位路径要改、不含 Key、pilot15 数字是探索性、`last_health` 是示例快照。
  - 两个源文件本来就没有 Key 值；`apiKeyEnv` 保留为**环境变量名**（`COMMANDCODE_API_KEY` 等，不是密钥）。
  - 验证：JSON 可解析；`bbox_fusion.load_config(example)` → 8 sources / 4 enabled（与当前默认集一致）；`model_gateway.load_registry(example)` → 6 models；
    全文无 `XHHinfo`；示例未被 `secret_scan` 命中。当前 `configs/fusion_sources.json` / `model_registry.json` 仍未跟踪、未被 ignore，值未动。
- `.gitignore` 新增（第 104–113 行，只增不删）：
  - `weights/`（任意层级的 weights 目录；同时覆盖根 `weights/` 与 `reports/fusion/resident_optimizer/openvocab/weights/`）、
    并显式再列 `reports/fusion/resident_optimizer/openvocab/weights/`；
  - `/tmp*/`（**锚定仓库根**：覆盖 `tmp/`、`tmp_chemist_eye_5/`、`tmp_ds_lowap_a/`；避免误伤已跟踪的
    `reports/fusion/vlm_mainpath_baseline_r787/tmp_png/...`）；
  - `*.bak*`。
  - 原有 `.gitignore` 已覆盖 `.venv/`、`.env`、`__pycache__/`、`*.py[cod]`、`*.mp4`，未重复添加。
  - `git check-ignore` 实测：上述权重/临时/`.bak` 均命中；`configs/fusion_sources.json`、两个 example、`tests/`、`scripts/`、`start_gui.ps1`
    与已跟踪的 `tmp_png` 均**不**被忽略。

### 1.4 训练门禁 strict_v2 根可配（修 `test_prelabel_guard_self_test`）

- 根因同 QA §2：`gate_training_data()` 不接受外部 holdout，重算时落回不存在的默认路径；self-test fixture 的 strict 目录在临时路径。
- `scripts/prelabel_guard.py`：新增 `STRICT_V2_ROOT_ENV = "SAFETY_STRICT_V2_ROOT"` 与 `resolve_strict_v2_root()`，
  优先级 **显式参数 > 环境变量 > `DEFAULT_STRICT_V2_ROOT`**；`build_default_holdout_index()` 改用该 helper，相对路径按 `project_root` 解析。
  默认路径未改；找不到 manifest 仍抛错（fail-closed，不静默跳过 holdout）。`prelabel_dataset.py` / validator CLI 也自动支持该环境变量。
- `scripts/train_detector.py`（第 87–105 行）：`gate_training_data()` 读取 `manifest.holdout.strict_v2_root`
  （优先）→ `SAFETY_STRICT_V2_ROOT` → 默认路径，并传给 `build_default_holdout_index()`；`holdout` 非 dict 也容错。
  抓不到 holdout 时 `GateError` 增加可操作提示：要确认哪些 CSV、如何设环境变量 / 在 manifest 的 `holdout.strict_v2_root` 指定含
  `image_manifest.csv` 的 strict_v2 目录；仍拒绝训练。
- `scripts/validate_prelabel_manifest.py`：self-test 构造 candidate manifest 时写入
  `"holdout": {"max_dhash_hamming": 2, "strict_v2_root": str(strict)}`（第 512 行），复制出的 confirmed GT 继承同一临时 strict 根，
  gate 因此能重建同一 holdout；CLI `--dataset-dir` 也从 manifest 读取 `strict_v2_root`（第 655–668 行）。
- 验证：
  - 修前失败，修后 `pytest -q tests/test_prelabel_guard.py` → **5 passed**；`python scripts/validate_prelabel_manifest.py --self-test` → `SELF-TEST OK`。
  - 一次性探针（临时 fixture，已清理）：manifest 无 `holdout` 且无环境变量 → `GateError` 且含 `SAFETY_STRICT_V2_ROOT` 提示（仍 fail-closed）；
    `SAFETY_STRICT_V2_ROOT=<临时 strict_v2>` → `gate_training_data(confirmed_out)` **PASS**（`mode=train`, sha 长度 64）。
  - 不设任何覆盖时 `build_default_holdout_index()` 仍报
    `FileNotFoundError: strict_v2 manifest is required but missing: ...\unified_v4_clean_strict_v2\image_manifest.csv`（没有把缺失数据当成通过）。

## 2. 变更文件清单（均未 commit）

新增：

- `start_gui.ps1`
- `configs/fusion_sources.example.json`
- `configs/model_registry.example.json`
- `tests/test_small_gaps_r861.py`（4 个测试）
- `reports/fusion/SMALL_GAPS_r861.md`（本文件）
- `reports/fusion/small_gaps_r861_pytest_raw.txt`（全量 pytest 原始日志）

修改：

- `scripts/check_env.py`
- `scripts/prelabel_guard.py`
- `scripts/train_detector.py`
- `scripts/validate_prelabel_manifest.py`
- `.gitignore`

未触碰：`app/server.py`、`ui/index.html`、`configs/fusion_sources.json`、`configs/model_registry.json`、`data/`、其他配置值。

## 3. 测试与验证

| 命令 / 探针 | 结果 |
| --- | --- |
| `.venv\Scripts\python.exe -m pytest -q tests/test_prelabel_guard.py -ra --tb=short` | **5 passed in 1.00s**（含原唯一失败 `test_prelabel_guard_self_test`） |
| `.venv\Scripts\python.exe -m pytest -q tests/test_small_gaps_r861.py tests/test_prelabel_guard.py` | **9 passed in 0.55s** |
| `.venv\Scripts\python.exe -m pytest -q tests/ -ra --tb=short`（全量） | **2623 passed, 2 skipped, 2 xfailed, 3 warnings in 52.15s**，exit 0 |
| `.venv\Scripts\python.exe scripts\validate_prelabel_manifest.py --self-test` | `SELF-TEST OK`（exit 0） |
| `scripts/check_env.py` 实跑 vs `src/main.py status` | 均 `api` / `glm-4v-flash` / Key 已配置；`完成：0 个警告` |
| `start_gui.ps1` 端口/启动探针 | 占用 → rc 1 + 中文提示；`SAFETY_GUI_PORT` 生效；`-Port` 优先；正常启动 `/api/status` 200，日志含 URL |
| `git check-ignore` / loader / secret_scan on examples | 忽略规则符合预期；example 可加载；示例无 `XHHinfo`、无密钥命中 |

- 全量对比 r855 终态（2618 passed / 1 failed / 2 skipped / 2 xfailed）：**+5 passed** = 修复 1 个失败 + 新增 4 个测试；失败 1 → 0。
- 2 skipped 仍为 Windows 无 symlink 权限（`tests/test_server_api.py:251`，WinError 1314）；2 xfailed 仍为
  `tests/test_combined_expert_audit.py` 两个已登记缺口；3 warnings 仍为 `src/calibration.py:134` 的 `np.trapz` DeprecationWarning。
- 全量日志：`reports/fusion/small_gaps_r861_pytest_raw.txt`。少数测试会重写 `reports/` 运行产物（README §7 已知），本轮未手工干预。
- `scripts/secret_scan.py` 仍有 21 处既有命中（`.venv` 包元数据、`.tf446` 内 transformers 测试、7 个 tests 文件），**不在**本轮新增/修改文件中。

## 4. 还剩什么 / 交接

1. **QA §4.5 未做**：服务端日志落盘与轮转、仓库级 `LICENSE`、更大范围的仓库卫生；不在本轮安全小改清单内。
2. **真实训练仍被数据缺口挡住**：本机仍没有可用的 strict_v2 目录；self-test 通过只证明“fixture + 可配根”路径正确。
   真实训练前需恢复 strict_v2（含 `image_manifest.csv` 与 val/test 图）并设置 `SAFETY_STRICT_V2_ROOT`，或在 GT 的 manifest 写
   `holdout.strict_v2_root`。`train_detector.py:147` 仍写死 `D:\XHHinfo\relate-sandbox\weights\yolo26m.pt`（当前是未使用变量；实际
   `YOLO(base)` 用 `--model`，默认 `yolo26n.pt`），建议后续一并去掉/参数化。
3. **`start_gui.bat` / `start_gui.sh` 仍写死 8000**：本轮只新增 `.ps1`，未改 bat/sh；如需统一，可让 bat 转发到 ps1 或接受参数（本轮未动）。
4. **文档仍是 r855 时点**：`SOFTWARE_README_r855.md` §2.2/§10、`qa_r855_fulltest.md` 仍写着“check_env 不读 .env / 无 start_gui.ps1 / self-test 失败”。
   这些是快照，本轮未改；需要一次文档同步（或由 lead 在总报告里注明以 r861 为准）。
5. **example 与当前 registry 的既有漂移**：`configs/fusion_sources.json` 有 8 个 sources，而 `configs/model_registry.json` 只有 6 个
   models（没有 `vlm_v3`、`kimi_vlm` 的 registry 条目）；example 忠实复制当前结构，未擅自补值。另 example 的 `preds_path` 指向未随仓库分发
   的 pilot15 产物，新环境需重新生成或自行把 `enabled` 设 false。
6. **`.gitignore` 边界**：`weights/` 规则会同时忽略 `reports/.../special_model/.../weights`、`bbox_detect/sam_r838/weights`、
   `reports/chemeq25*/.../weights` 等所有名为 weights 的目录（`git ls-files` 确认这些目录下当前无已跟踪文件）；`/tmp*/` 特意锚定仓库根。
   `_work/`、`.tf*/`、`configs/backups/`、`configs/fusion_sources_audit.jsonl` 本轮**未**加 ignore（不在安全清单里，避免越权）。
   `reports/fusion/resident_optimizer/` 仍会以未跟踪出现（里面还有非权重文件），属预期。
7. **`check_env.py` 与 `src/llm.py` 的 `.env` 解析是两份实现**：为保持自检轻量未 import `src.llm`；若以后改 `.env` 语法或优先级，要两边同步
   （当前由 `tests/test_small_gaps_r861.py` 锁定主要行为）。
