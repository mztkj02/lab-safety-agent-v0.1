# 隐私与安全专项审计 · PRIVACY_AUDIT_r860

- 审计：`privacy-audit-r860`（隐私与安全专项）
- 时间：2026-12-21 12:34 +08:00
- 代码：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，分支 `1218noon`，HEAD `96b4c6a`（工作区 dirty：审计时点 `git status` 约 1,054 条（373 个 tracked 文件改动 + 2 删除 + 679 个未跟踪；并发写入会浮动），未 commit）
- 运行中服务：`http://127.0.0.1:8000`（PID 142436，`src\main.py serve --host 127.0.0.1 --port 8000`）
- 公开远端：`github.com/mztkj02/lab-safety-agent-v0.1` — GitHub API 返回 `private=false`、`visibility=public`；`main` @ `cb75ec76`，`1218noon` @ `b8293b34`（2026-12-20T12:50Z）。**本报告把「已公开分支上的内容」与「仅本地/未跟踪内容」分开定级。**
- 方法：读 `app/server.py`、`src/llm.py`、`src/model_gateway.py`、`ui/index.html` 等；对 `.env` + 11 个 HKCU 凭据变量做**仅内存**精确值扫描（从不打印值）；扫 20,402 个工作区文本文件、678 个本地 revision 的 7,823 个 blob（241 MB）、24 个 live API 响应；11,971 张图片做 EXIF 扫描；用 GitHub API 核对 8 个公开分支的树；全部 9 类写接口只用**非法/空 payload** 探测（未改动任何数据，未 commit）。
- 约束：未打印、未落盘任何真实 key 值；只写本文件与同名 `.json`。

> **提交前注意**：本报告为留证本身包含 `C:\Users\25486`、`D:\XHHinfo` 等本地路径字样，**不要原样提交到 public 仓库**；若要入库，请先将这些路径替换为 `%USERPROFILE%` / `<REPO>` 占位符（本文件不含任何真实 key 值）。

## 0. 结论（先看这里）

**P0 = 0，P1 = 2，P2 = 9。** 未发现真实 API Key 值泄露（工作区/全部本地 git 历史/全部 live API 响应均为 0 命中），未发现公网暴露的监听、未发现路径穿越、未发现可证实的 XSS/SSTI，也未发现向未授权第三方外发数据的路径。

但**仓库是 public 的**，两个 P1 都属于「已经公开/即将公开」的隐私泄露，而不是运行中服务被攻破：

| 编号 | 级别 | 问题 | 一句话证据 |
| --- | --- | --- | --- |
| **P1-1** | P1 | 公开 GitHub 分支泄露本机 Windows 账户名与绝对路径 | 公开分支 `1218noon` 含 10 个 `C:\Users\25486` 文件（`train_probe_r1.err.log` 一份即 814 次）；本地 tracked 947 文件含 `D:\XHHinfo`；`1211noon-opt`、`GUI` 分支也含该 log；`reports/audit/audit_script.py` 还含 `C:\Users\ASUS`。 |
| **P1-2** | P1 | 图片 EXIF 泄露 GPS / 个人邮箱 / 电话；fresh60b 带联系信息且即将入库 | 公开分支已有 **3 张 GPS EXIF 图**（`epaextra_001/002`、`r785/.../epaextra_002`）；未跟踪的 `fresh60b` 的 `freshb_001/002.jpg` 的 EXIF `Copyright/Artist` 含个人邮箱 + 手机号；`fresh60b` 60/60 有 Wikimedia `artist`（公开署名，须保留）。 |

**最小动作（按顺序）**：① 在 `git push` 之前清掉 P1-1/P1-2 的路径与 EXIF（或先把仓库设为 private / 删除公开分支历史）；② `reports/fusion/QA_NIGHT_r828.md`（未跟踪）含 `user_***`（= `COMMANDCODE_API_KEY` 前 9 字符），提交前改成 `user_***`；③ 把 `tmp/`、`configs/backups/`、`configs/*.bak`、`configs/fusion_sources_audit.jsonl` 加进 `.gitignore`。

---

## 1. Key / 凭据泄露审计

### 1.1 扫描口径与结果

- 候选真实秘密 12 个（仅内存加载，不落盘不打印）：`.env` 的 `SAFETY_LLM_API_KEY`（49 字符）+ HKCU `Environment` 的 `COMMANDCODE_API_KEY`、`KIMI_CODE_API_KEY`、`ZHIPU_API_KEY`、`OPENAI_API_KEY`、`MOONSHOT_API_KEY`、`GEMINI_API_KEY`、`STEPFUN_API_KEY`、`TONGJI_API_KEY`、`MINIMAX_API_KEY`、`ARK_API_KEY`、`OLLAMA_API_KEY`。
- **工作区文本扫描（20,402 文件，排除 `.venv/weights/.git/node_modules/.cache` 及图片/权重二进制）**：12 个真实值里只有 `SAFETY_LLM_API_KEY` **在 `.env` 自身**命中 1 次；其余 11 个 HKCU 值 **0 次**出现。未发现其他文件含真实值。
- **git 全历史（678 revisions、13,523 objects、7,823 个可扫 blob / 241.0 MB）+ reflog**：精确值 **0 命中**；暂存区 `git diff --cached` 为空；`git stash` 为空。
- **`.env` 与 `configs/llm_config.json`**：`.env` 被 `.gitignore:17` 忽略且 `git log --all -- .env` 为空（从未进过历史）；`configs/llm_config.json` 被 `.gitignore:24` 忽略、从未跟踪，当前 `api_key` 为空串；`.env.example` 只有模板占位（`SAFETY_LLM_API_KEY=`）。HKCU 11 个 key 均不在仓库。
- **`.credentials.yaml` / `~/.dsh`**：代码里 **无任何 `.credentials` 引用**；`~/.dsh` 只被 `scripts/team_claim_audit.py:16` 读取 `profiles/desktop/team-chat.json`（离线审计脚本，见 P2-8），Server 不读。`app/server.py:887-899` 只从 HKCU `Environment` 按**变量名**取 `apiKeyEnv` 的值，仅用于 `Authorization` 头。
- **`user_***`**：工作区仅 4 处 — `reports/fusion/QA_NIGHT_r828.md` 的第 16 / 179 / 183 / 191 行；该文件**未跟踪、未进任何历史**，且不在公开分支。该字符串是 HKCU `COMMANDCODE_API_KEY` 的**前 9 字符**（真实 key 93 字符）。全值未出现在任何位置。→ 见 P2-3。
- **`sk-` 形态串**：工作区/历史命中均为假值：`tests/*` 的 `sk-SENTINEL`/`sk-test`/`sk-r825`，`reports/fusion/gui_usability_probe.py:21-22` 的 `SECRET_NEW`/`SECRET_ENV`，`reports/fusion/*.json` 的 schema 名（`risk-skill-...`），`tmp/*` 的 `sk-...`（29 字符，假的浏览器测试值）。**真实 `sk-` 0 个**。
- **暂存/凭据文件**：未跟踪 `tmp/_r855_browser.mjs:233`、`tmp/r855_gui_project/configs/llm_config.json:6` 的 `sk-...` 是 29 字符测试 sentinel；`tmp/` 未进 `.gitignore`（见 P2-4）。无 `.env.*`、无 `secrets.json`、无私钥被跟踪。

### 1.2 Live API 响应是否回显 key / env 值

已实测 `GET`：`/api/status`、`/api/settings`、`/api/model_accuracy`、`/api/fusion_sources`、`/api/gateway_status`、`/api/ai_overview`、`/api/versions`、`/api/events`、`/api/events/review-queue`、`/api/review-loop/feedback`、`/api/yolo/corrections`、`/api/inventory`、`/api/latest`、`/api/compare`、`/api/report/<id>`(+`?format=md`、`/media`、`/frames`)、`/`。扫描 12 个真实值 + `sk-`/`Bearer`/`user_***` 形态：**全部 0 命中**。

- `/api/settings` 仅返回 `api_key: "********"`、`has_api_key: true`、`key_source: "env"`（`src/llm.py:97-100`）；保存时把 `********`/空串视为占位、不允许把 env key 迁移到新 base_url（`app/server.py:1106-1108, 1126-1145`）。
- `/api/gateway_status` 只返回**变量名**与布尔：`key_env: "COMMANDCODE_API_KEY"`、`key_configured: true`、`detail: "HTTP 200，115 个模型"`；无 value、无 Bearer。`_scrub_gateway_secrets`（`app/server.py:905-920`）+ `_gateway_health_view` 白名单（923-964）+ `model_gateway._scrub`（`src/model_gateway.py:119,353`）三层兜底；`_get_models` 的 detail 只含状态码/异常类型（`src/model_gateway.py:313`）。
- `/api/settings/test` 的异常消息会把 key 替换为 `********`（`app/server.py:1224-1225`）；失败时 `HTTPError` 只回状态码（1220-1221）。
- 原始 `GET /api/status` 的 `backend` 只含 `base_url/model/has_api_key/mode/image_format`（`src/llm.py:648-652`），无 key。
- 注：本机 `origin/1218noon` 与 GitHub API 的 `1218noon` 不同（本地 ref 旧）；以 API 为准。`/api/compare` 因数据里重复 `sample_id` 返回 400（既有数据状态，不是本次探测造成），错误文本含 2 条绝对路径 → P2-1。

---

## 2. 隐私 / PII

### 2.1 最重：public 仓库泄露本机账户名与路径（P1-1）

GitHub API（经 `gh-proxy.com` 代理）实测：`"private": false, "visibility": "public"`；公开分支 8 个（`main`、`1218noon`、`1211noon`、`1211noon-opt`、`GUI`、`CCYX`、`upstream-study`、`backup/teammate-v0.13-core`）。`1218noon` @ `b8293b34e5` 有 7,390 文件，`pushed_at: 2026-12-20T12:50:28Z`。

- 公开 `1218noon` 原始文件**实际拉取**确认含 `C:\Users\25486` 的 10 个文件：`reports/fusion/a4_normal30_independent_probe.md`、`gui_screenshot_review.md`、`gui_usability_review.md`、`swarm_mobile_rerun.md`、`team_claim_audit.md`、`reports/release/GUI_AND_TEAM_CHAT.md`、`reports/release/build_week1_pdf.py`、`reports/rfdetr_ab/train_probe_r1.err.log`（该文件 814 次）、`train_probe_r1.log`、`train_resume_e10.log`。
- 同一份 `train_probe_r1.err.log` 也在公开的 `1211noon-opt`、`GUI` 分支；`reports/audit/audit_script.py`（public `1218noon`）含另一台机器的 `C:\Users\ASUS`。
- 本地 tracked 文件里 **947 个**含 `D:\XHHinfo`（相对项目根也能推断的本地绝对路径），65 个含邮箱（抽查为论文/机构公开联系邮箱，属公开信息，不是用户邮箱）；`25486` 是 Windows 用户目录名（本机账户名，非学号证据）；未发现学号形态串。
- 本地约 **680 个未跟踪条目**（含 `configs/fusion_sources.json`、`configs/model_registry.json`、`data/real_ehs_fresh_test_r853/` 等）尚未公开；它们含 `D:/XHHinfo/...` 权重路径、EXIF 联系信息等。**一次 `git add -A && push` 就会把它们一并公开。**
- 最小修复：① 先把 GitHub 仓库设为 private（或删掉含个人路径的公开分支）→ 再清理；② 用 `git filter-repo`/BFG 把历史中 `C:\Users\25486`、`C:\Users\ASUS`、`D:\XHHinfo` 替换成 `%USERPROFILE%`/`<REPO>`（至少要覆盖 1218noon/GUI/1211noon-opt 的可达历史）；③ 新产物统一用相对路径/占位符（已有 `_sanitize_note`，`app/server.py:546-549`，但只用于部分 notes）；④ 在 `scripts/` 提交前加一个 `secret_scan` + `path_scan` 门禁。

### 2.2 图片 / 数据源 EXIF 与人物（P1-2）

对 `data/`、`reports/`、`tmp/` 下 11,971 张图片扫 EXIF：432 张有 EXIF，**8 张含 GPS**、9 张含个人邮箱、9 张含电话、178 张含 `Artist`、131 张含 `Copyright`、17 张描述含人物关键词。

- **已公开（1218noon）GPS 3 张**：`data/real_ehs_expansion_r783/epa_extra/images/epaextra_001.jpg`、`epaextra_002.jpg`、`data/real_ehs_independent_holdout_r785/images/epaextra_002.jpg`（含 GPS 定位，未打印坐标）。
- **本地未公开的 fresh60b（r853）**：60 张中 20 张有 EXIF；`freshb_001.jpg`、`freshb_002.jpg` 的 EXIF `Copyright` 含个人邮箱、`Artist` 含姓名+手机号（另 `_work/staging/` 有 2 张同样含邮箱/电话）；这些属 `fresh60b`，目前 **未跟踪**（`git ls-files data/real_ehs_fresh_test_r853` = 0），但 README 计划交付/共享。**提交前必须处理。**
- **fresh60（r801）**：60 张中 10 张有 EXIF（仅 Make/Model/Copyright 等，**无 GPS、无邮箱/电话**）。未跟踪。
- **`artist` 是否算 PII**：`fresh60` 与 `fresh60b` 各 60/60 条都有 `artist`（分别 45/51 个不同署名，Wikimedia Commons 的 CC BY/BY-SA/CC0/PD 图片）。这是**公开的许可署名**（多数是用户名/机构名，少数真名），不是用户隐私，**不应删除**（CC BY/BY-SA 的法定署名义务）；按许可在 manifest/CREDITS 保留即可。真正应最小化的是 EXIF 里的邮箱/电话/GPS，以及描述中的个人姓名。
- 人物：`fresh60b` 的 title/description 至少 5 条含 person/student/scientist 词（如 `freshb_007` 明写一名学生姓名、`freshb_052/054` 为人物演示照等）；**未做人脸/车牌检测**（限制，不宣称有/无）。若公开再分发需评估肖像/许可；至少把人名从公开摘要里去掉。
- 最小修复：`exiftool -all= -overwrite_original` 或 PIL 重存（保留 ICC/朝向），清除后把 attribution 写进 manifest；扫描范围应覆盖 `_work/`、`reports/`；把 EXIF 门禁加入 `scripts/recipe`/CI。

### 2.3 响应 / 页面 / 日志 / 报告里的本机路径

- **Live API（已实测，localhost）**：
  - `GET /api/latest` 与 `GET /api/report/synth_ppe_missing_02`：200，`input_path = D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\uploads\...\synth_ppe_missing_02.jpg`。
  - `GET /api/report/synth_ppe_missing_02?format=md`：200，md 第 3 行 `- 输入：``D:\XHHinfo\...```。
  - `GET /api/compare`：400，`重复 sample_id=...: D:\XHHinfo\...\reports\sessions\...\..._report.json 与 D:\XHHinfo\...`（2 条绝对路径）。
  - 代码中的同类路径：`/api/analyze` 的 `report_dir`（`app/server.py:2945`）、`/api/feedback` 的 `memory_path`/`draft`（3225-3229, 3286-3287）。
  - `/api/status`、`/api/model_accuracy`、`/api/fusion_sources`、`/api/gateway_status`、`/api/ai_overview`、`/api/versions`、`/api/events*`、`/api/inventory`、`/api/settings` 实测**无** `C:\Users`/`XHHinfo`/绝对盘符。
  - 其它 14 个 `reports/sessions` 报告（gitignored）也都在 json 的 `input_path` 与 md 第 3 行含绝对输入路径。
- 页面 `/`（215,682 B）：无 `C:\Users`/`XHHinfo`/绝对路径。
- 日志/报告：`reports/tool_calls.jsonl`（gitignored）记录 tool 参数/结果摘要（含 `session_id`），未见 key；`reports/review_queue.jsonl`（999,968 B，未 ignore、未跟踪）同；`reports/fusion/fusion_sources_audit.jsonl`、`configs/backups/*.json`（存在时）含 actor/备份路径（相对）。
- 最小修复：输出前统一经 `_sanitize_note`（`app/server.py:546-549`）或新 `public_path()`：`input_path` 只回 `reports/uploads/<stamp>/<name>` 相对路径；`/api/compare` 错误只回 `sample_id`；`report_dir`/`memory_path`/`draft` 回相对路径。

### 2.4 用户输入记录在哪里（是否被日志/报告保存）

- 报告 JSON 保存：`input_path`、`scenario`、`observed_at`（上传时的可选时间）、`sensor_events`（最多 1000 条）、`high_risk_experiment`、`experiment_risk_level`、`mode/config`、`traces` 的 `input_summary/output_summary`（不存原始 prompt/图片 base64）；`/api/analyze` 写 `reports/sessions/<stamp>_<sample_id>/`。
- 复核：`events.sqlite3` 与 `reports/sessions` 保存 `reviewer`、`review_note`、`resolution`；`/api/events`、`/api/events/<id>` 会返回。当前库 4 条、`reviewer` 均为空。
- 反馈/自进化：`memory/cases.json`、`versions/strategy_*.json` 的 `change_log`、`reports/...` 保存 `note/reviewer`；`/api/feedback` 返回 `memory_path/draft`；`/api/versions` 返回 `approved_by`；`/api/review-loop/feedback` 返回 `records`。
- 试剂登记：`memory/lab_inventory.json` 保存 `name/aliases/annotated_by/notes`，`/api/inventory` 返回（当前 5 KB）。
- 内部聊天/会话：`reports/defense/evolution_gpt/inputs/sanitized_chat_log.md` 与 `sources.json`（**public 1218noon**）含团队聊天摘要与一个 DSH session id（`session-e30f7eec-…`，含 workspace `--C-Users-<USER>-.dsh-dsh_wechat--`）；实测无 key/`25486`/邮箱；属“已脱敏但含会话标识”的公开材料 → P2-8。
- 未发现服务端把完整请求体、Key 或原始 prompt 写入普通日志；Flask 访问日志只记 method/path/status（不含 query 中的 key——本来 key 也不走 query）。

---

## 3. 攻击面

### 3.1 监听 / 鉴权 / CORS / debug

- **监听 `127.0.0.1:8000`**（`Get-NetTCPConnection` → LocalAddress 127.0.0.1；进程 cmdline `serve --host 127.0.0.1 --port 8000`）。默认 `--host 127.0.0.1`（`src/main.py:513`），`start_gui.bat:9`、`start_gui.sh:12` 也显式 127.0.0.1。`--debug` 默认 False（`src/main.py:515`），当前进程未带 `--debug`。
- **无登录/无 token**；但 Flask 前置 `guard_local_host`（`app/server.py:994-1006`）做 Host/Origin 白名单（默认 `127.0.0.1,localhost`，可用 `SAFETY_ALLOWED_HOSTS` 扩）。实测：`Host: evil.example` → 403，`Origin: http://evil.example` → 403，`Origin: http://localhost:8000` → 200。这挡住了 DNS rebinding 与普通跨源读取。
- **`Origin: null` 会通过**：`origin_host=""` 时条件为 False，实测 `Origin: null` → 200。`file://` 页面或 sandbox iframe 可以发**简单请求**（multipart `/api/analyze`），响应因无 CORS 读不到，但能触发分析/落盘/消耗外部模型额度。JSON 写接口需 `application/json`，跨源需 preflight；响应无 `Access-Control-Allow-Origin`，故被浏览器拦。
- **CORS 头**：全部响应无 `Access-Control-Allow-Origin`（好）；`OPTIONS` 返回 200、`Allow: GET, POST, HEAD, OPTIONS`，但无 CORS 允许头。
- **安全响应头缺失**：`/` 无 `Content-Security-Policy`、`X-Content-Type-Options`、`X-Frame-Options`、`Referrer-Policy`（P2-6）。
- **写接口无鉴权（全部）**：`POST /api/twin`、`/api/settings`、`/api/settings/test`、`/api/analyze`、`PATCH /api/fusion_sources`、`POST /api/fusion_sources/{update,toggle,weight,rollback}`、`/api/promote`、`/api/rollback`、`/api/feedback`、`/api/inventory`、`DELETE /api/inventory/<name>`、`/api/events/<id>/review`、`/review/undo`、`/api/yolo/corrections*`。
  实测空/非法 payload：toggle 404、weight 400、rollback 404、promote 400、rollback 400、feedback 400、inventory 400、DELETE 404、event review 400 — 全部是**业务校验错误而非 401**，证明无认证。业务闸门仍在（promote 要 `gate_accepted==true` + `reviewer`；rollback 要 `reviewer` 与 `can_rollback`；feedback 要 `note`≤500 字；`_placeholder_api_key` 防掩码回写），但**任何本机进程/浏览器扩展/同账户用户都可调**。在「本机单用户 + 仅 127.0.0.1」前提下定 P2；若共用 Windows 账户、端口转发或 `SAFETY_ALLOWED_HOSTS` 放宽，升级评估。

### 3.2 路径穿越 / 模板 / XSS / 上传

- **路径穿越：未发现**。`safe_sample_id` 只允许 `[\w.-]+` 且禁 `.`/`..`（`app/server.py:775-780`）；`_find_report_json` 对 `sample_id`/`report_id` 用同一正则（3592-3600）；`/api/report/.../media` 原图必须 resolve 在 `reports/uploads` 内且后缀在 `IMAGE_SUFFIXES`（810-826）；帧必须是报告目录 `frames/` 直接子文件（829-845）；`static_files` 与 `twin_files` 用 `send_from_directory`（1014-1016, 1067-1073）。实测 `/api/report/..%2f..%2fetc%2fpasswd`、`/..%2f..%2fconfigs%2fllm_config.json`、`/twin/..%2f..%2fconfigs/twin.gif`、`/api/report/..%5c..%5cconfigs%5cllm_config.json`、`/configs/llm_config.json`、`/reports/events.sqlite3` 均 400/404，无泄漏。
- **SSTI**：无 `render_template`、无用户可控模板；只 `send_from_directory` + `jsonify`，N/A。
- **XSS**：`ui/index.html:1291` 定义 `esc()`（转义 `&<>"'`），71 处 `innerHTML` 全部经人工抽查：`renderRisk`、`renderReport`、`renderEvents`、`renderEventDetail`、`renderAiOverview`、`renderAccuracyTable`、`renderFusionItem`、`renderGateway*`、`renderInventory`、`renderVersions`、`renderBboxCorrection` 的可变值基本都包 `esc()`；`renderFusionItem` 的数值、`twin` 的 `contact_sheet/gif`（`ui/index.html:3092-3104`）与预览 blob URL（3163-3165）来自服务端/本地可控值。**未发现可证实的 XSS 链路**；残留视作低风险，靠 CSP 加固（P2-6）。
- **上传校验**：仅后缀白名单（`IMAGE_SUFFIXES={jpg,jpeg,png,webp,bmp,gif,tif,tiff}`、`VIDEO_SUFFIXES={mp4,mov,avi,mkv,webm}`，`src/pipeline.py:37-38`）+ 总请求体 64 MB（`app/server.py:971`）+ `Path(upload.filename).name` 取 basename（2849）→ 无 svg/html，无穿越。**不足**：不验 magic bytes/真实 MIME、不限像素/解压炸弹、无 `secure_filename`（中文/空格/超长名直接落盘）、无并发/配额；`upload.save` 直接存原文件（2852-2855）。都是本地工具下的加固项（P2-5）。
- **SSRF**：`/api/settings/test` 可向任意公网 http(s) 发 `POST /chat/completions` 并带用户填的 key；`validate_llm_base_url`（`app/server.py:783-798`）默认禁止 localhost/私网/链路本地（除非 `SAFETY_ALLOW_PRIVATE_LLM=1`），且换 base_url 必须重填 key。仅本机可调，风险低。
- **错误处理**：404/413/500 为通用文案；`/api/analyze` 的 `分析失败：{err}`（2880）与 `/api/compare`（3569-3570）可能带内部路径（已实测 compare）。

---

## 4. 外发（Egress）

**默认生效路径（`.env`）**：`SAFETY_LLM_BASE_URL` → `https://open.bigmodel.cn/api/paas/v4`（智谱），模型 `glm-4v-flash`，`image_format=base64`，`SAFETY_LLM_API_KEY` 有值 → 鉴定为真实 API 模式。`src/llm.py:622-628` 把整张图片 `path.read_bytes()` 做 base64 放进 `image_url`，随 chat completions POST 发出；key 只在 `Authorization: Bearer` 头（547-555）；不落日志、不入 URL；错误体不用回显 key（1224-1225）。**用户上传的原图（含可能的 EXIF/PII）会整图发给智谱**——这是产品设计的 BYO-API 外发，但 UI 没有醒目的「图片会离开本机」提示（P2-7）。

**模型网关（`/api/gateway_status`）**：只对注册表里 `kind=api` 的 `baseURL` 发 `GET <baseURL>/models`（`src/model_gateway.py:308-339, 433-452`），带 `Authorization: Bearer <apiKeyEnv 指向的 env>`，**不传图、不传提示词**；跨源重定向被禁（241-252）；detail 只含状态码/异常类型并 scrub（313, 353）；key 只从进程 env 或 HKCU `Environment` 按变量名取（`app/server.py:866-902`）。当前 `deepseek_vlm` → `https://api.commandcode.ai/provider/v1`，实测 `ok`（HTTP 200，115 个模型）。
此外注册表/脚本里出现的 endpoint：`https://api.kimi.com/coding/v1`、`https://api.openai.com/v1`（仅配置/脚本）；`127.0.0.1` Ollama 11434 本地发现（当前发现 qwen2.5vl:3b 等 4 个，**只列不调用**）。
**未发现**：遥测、统计、未授权第三方 URL、把 key/图片发给非用户配置的端点；`scripts/*` 的 Kimi/CommandCode 探针是手动离线脚本、不在 Server 请求路径。
**可改进**：① 上传处明确写「将发送到 <host>，由你的 Key 计费」；② 外发前缩图/裁剪（当前整图原字节）；③ 把 `base_url` 显示在每次分析结果里便于核对。

---

## 5. 持久化与 Web 可访问性

| 数据 | 位置 | 进 git？ | 可被 Web 访问？ |
| --- | --- | --- | --- |
| 上传原图 | `reports/uploads/<stamp>/<原文件名>`（保留原文件名、EXIF） | 否（gitignored） | 仅 `/api/report/<id>/media` 按报告 `input_path` 返回（必须在 uploads 内） |
| 报告 JSON/MD、帧、crops | `reports/sessions/<stamp>_<sample>/` | 否（gitignored） | `/api/report/<id>`、`?format=md`、`/frames`、`/media`；**md/json 含绝对路径** |
| 复核/证据 | `reports/events.sqlite3`（57 KB）、`reports/review_queue.jsonl`（1.0 MB） | 未显式 ignore，目前均未跟踪 | 通过 `/api/events*`、`/api/review-loop/feedback`；无直接下载路由 |
| 自进化 | `memory/cases.json`、`memory/lab_inventory.json`、`versions/strategy_*.json`、`reports/experiment_*` | 部分 tracked（versions 等） | 通过 `/api/versions`、`/api/inventory`；无直接路由 |
| 融合配置备份/审计 | `configs/fusion_sources.json.bak`、`configs/backups/*.json`、`configs/backups/last_edit.json`、`configs/fusion_sources_audit.jsonl` | **不在 .gitignore**（`git check-ignore` 空） | 否（静态路由只服务 `ui/`；实测 `/configs/...` 404） |
| twin 推演 | `reports/twin/<report_id>/{twin.gif,contact_sheet.png}` | 未跟踪 | 是：`/twin/<id>/<path:filename>`（`send_from_directory`，限定该目录） |
| 临时 GUI 工程 | `tmp/r855_gui_project/configs/llm_config.json`（`sk-...` 假值）、`tmp/_r855_browser.mjs` | 否，但 tmp 整个未 ignore | 否 |

- **备份/回滚目录不可被 web 访问**（已测 `/configs/llm_config.json`、`/reports/events.sqlite3` 404；`app/server.py` 无 `configs/`、`reports/` 静态路由）。`/twin/...` 只有 twin 产物；`send_from_directory` 限制在该目录。
- 用户输入落盘见 §2.4：均为**明文**、无加密、无保留期/清理策略；`reports/uploads` 当前 7 文件 / 1.8 MB，`reports/sessions` 14 文件 / 432 KB。`reports/events.sqlite3` 等是本地敏感数据，本地账户其他进程可读。
- `configs/fusion_sources.json`、`configs/model_registry.json` 目前**未跟踪**（`git status`），含 `D:/XHHinfo/...` 权重路径（registry 5 处、fusion 6 处 `XHHinfo`）——不要原样提交。

---

## 6. 定级清单与最小修复

### P0 阻断（0）
无。真实 key 值 0 泄露；无 0.0.0.0 监听；无未授权外网可达；无穿越；无 RCE。

### P1 尽快修（2）
- **P1-1 public 仓库泄露本机用户名 + 绝对路径 + 内部会话路径**。证据与清单见 §2.1。最小修复：先 private 或删公开分支 → `git filter-repo` 清 `C:\Users\25486`、`C:\Users\ASUS`、`D:\XHHinfo` 历史 → 之后提交走 path_scan 门禁。可接受替代：只公开 `main`（旧、1148 文件、无这些文件）并保持 feature 分支不公开。
- **P1-2 EXIF 泄露 GPS / 个人邮箱与电话**。公开 3 张 GPS；未公开 fresh60b 的 2 张含邮箱+电话（见 §2.2）；`fresh60b` 5+ 张描述有人名。最小修复：`exiftool -all=` 重存并替换公开历史中的 3 张 GPS 图（转 tree 的历史也要清）；fresh60b 入库前清 EXIF、把 attribution（artist/license/page）留在 manifest；`_work/staging` 不入库。

### P2 建议（9）
1. **P2-1 API 回传本机绝对路径**（localhost）：`/api/latest`、`/api/report/<id>`(+md)、`/api/analyze.report_dir`、`/api/feedback.memory_path/draft`、`/api/compare` 400 错误。修：统一输出相对路径/脱敏 helper。
2. **P2-2 写接口无鉴权 + `Origin: null` 放行**：已实测无 401；本机监听 + Host/Origin 白名单有效。修：`Origin == "null"` → 403；加每会话随机 token（如 `X-Safety-Token` 或 SameSite cookie），或至少要求自定义头，保留 127.0.0.1 监听；文档写明「仅本机单用户」。
3. **P2-3 `user_***`（COMMANDCODE_API_KEY 前 9 字符）出现在未跟踪的 `reports/fusion/QA_NIGHT_r828.md`（L16/179/183/191）**；全 key 0 泄露。修：提交前把 4 处替换为 `user_***`（并考虑扫 `reports/fusion/qa/` 是否要 ignore）。
4. **P2-4 `.gitignore` 缺口**：`configs/*.bak`、`configs/backups/`、`configs/fusion_sources_audit.jsonl`、`tmp/` 均未 ignore（`git check-ignore` 空）。修：加上；`tmp` 的两个 `sk-` 测试文件不要提交；未跟踪的 `configs/fusion_sources.json`、`configs/model_registry.json` 先脱敏权重路径再考虑提交。
5. **P2-5 上传仅校验后缀 + 64 MB**：无 magic bytes/像素上限/`secure_filename`；`sample_id` 直接取上传文件名 stem。修：Pillow `verify()`/`Image.open` 限像素；随机化落盘名；保留原显示名但校验长 度/字符。
6. **P2-6 缺安全响应头**：`/` 无 CSP/X-Content-Type-Options/X-Frame-Options/Referrer-Policy；XSS 抽查未发现（`esc` 覆盖好）。修：加 `default-src 'self'`（按现有内联脚本调整）、`nosniff`、`frame-ancestors 'none'`。
7. **P2-7 外发透明度**：默认把整图原始字节（base64）发往 `open.bigmodel.cn`；上传区无醒目提示，UI 仅在模型设置显示；无遥测/其他第三方（已核）。修：上传处显示目标 host +「图片将离开本机」；可选先缩图。
8. **P2-8 public 分支的 `reports/defense/evolution_gpt/inputs/{sources.json,sanitized_chat_log.md}` 含 DSH session id 与内部聊天摘要**（无 key/25486/邮箱；workspace 名以 `<USER>` 脱敏）；`scripts/team_claim_audit.py:16` 还会读 `~/.dsh/.../team-chat.json`。修：提交前去掉 session id/workspace 名，确认聊天摘要可公开；脚本不要进公开分支或改读参数路径。
9. **P2-9 本地明文持久化用户输入**：报告含 `observed_at`/`sensor_events`、复核 `reviewer/review_note/resolution`、反馈 `note`、登记 `annotated_by/notes`；明文存于 `reports/sessions`、`events.sqlite3`、`memory/cases.json`、`versions`，无保留期。修：在 README/UI 写明本地留存范围与清理方式（如 `reports/sessions`、`uploads` 可定期清）；不要把这些目录打进交付包。

---

## 7. 限制（不要过度解读）

- 人脸/车牌未做模型检测；仅做了 EXIF/描述文本检查，**不能宣称图片一定无人脸/车牌**。
- 秘密扫描覆盖 ≤8 MB 文本（工作区）/ ≤20 MB blob（git）；>20 MB 的权重、大 sqlite/二进制未做逐字节；HKCU 11 个 env 值 + `.env` 值是已知候选，未知格式/未知来源的 key 无法证明不存在。
- `.venv`、`weights`、`.cache` 按约定未扫；`reports/` 中大量历史实验产物仅做模式扫描，未逐份人工复核。
- 公开仓库状态取自 GitHub API（经 `gh-proxy.com`，2026-12-21 ~12:30 +08）；本地分支 `1218noon@96b4c6a` 比公开的 `b8293b34` 新，且约 约 680 个未跟踪条目尚未公开——**「未公开」不等于安全，下一次 push 即公开**。
- 未做破坏性写操作/越权写验证（只用空 payload 证明无鉴权），未更改任何配置/数据；live 探测未使用任何 key。
