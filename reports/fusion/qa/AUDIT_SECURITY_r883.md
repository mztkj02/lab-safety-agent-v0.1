# 安全 / 隐私跟进审计 · AUDIT_SECURITY_r883

- 审计：`audit-security-r883`（只读；未改代码、未 commit；未打印任何真实 key 值）
- 时间：2026-12-21 17:37–17:55 +08:00
- 工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，分支 `1218noon`，HEAD `9ad232a`（工作区 dirty，多人并行写入）
- 本轮快照（SHA256 前 12 位）：`app/server.py` FB3E9B1A4256（17:35:43）、`src/llm.py` 192857F4A630（17:18:38）、`src/stream_ingest_r876.py` DEE0C7467C03（17:33:25）、`src/report_pdf_r875.py` 9BC9F8914E80（17:31:41）、`src/video_analyzer_r876.py` DC182E6B3C51（17:26:24）、`src/model_dispatcher_r880.py` D0CEB49B6ED1（17:38:33）、`src/prompt_templates.py` AB3B383F3A25（13:33:50）。`job_runtime_r882.py` 在本轮审计期间才落盘，只做了快扫，不在结论内。
- 运行中服务：`http://127.0.0.1:8000`，PID 142436，**启动于 11:55:09**（早于 r877 的 17:35 改动）。所以 live 探测反映的是旧进程；新端点（prompt_templates 等）live 404，只能静态审。
- 方法：读 `PRIVACY_AUDIT_r860.md` + 当前 diff + 新模块；用假值（`TopSecretX` / `QuerySecret77`）做打码/转义/穿越/重定向的动态复现（仅本机回环）；12 个真实候选密钥只在内存里做精确值比对；live 只发 GET 与「空/非法 payload」POST（没有改任何数据）；对 GitHub 公开分支做了只读复核。

> 风险口径：本工具是**本机单用户 + 127.0.0.1** 的 CLI/网页工具。「无鉴权写接口」「Origin: null」在本机单用户前提下是 **P2 加固项，不是远程 P0**；P1 只给「真实凭据/PII 泄露到可被他人看到的地方」。本报告自身含本机路径字串，**不要原样提交到 public 仓库**。

---

## 0. 结论（先看这里）

**P0 = 0。新发现 P1 = 1（`stream_ingest` 凭据打码覆盖不全，已动态复现）。旧 P1 两条均未关闭（P1-2 的本地 fresh60b 已修，但公开仓库里的 3 张 GPS 图仍在）。**

| 编号 | 级别 | 状态 | 一句话 |
| --- | --- | --- | --- |
| 旧 P1-1 | P1 | **未修** | 仓库仍 public；`1218noon@b8293b34` 未变；公开 raw 的 `train_probe_r1.err.log` 仍含 **814** 次 `C:\Users\25486`（本轮实测） |
| 旧 P1-2 | P1 | **部分修** | 本地 `fresh60b` 60/60 EXIF 已清空（原 20/60，2 张含邮箱/电话）；**公开仓库 3 张 GPS 图仍带 GPSInfo**（本地 tracked 副本已验，公开分支未变） |
| 旧 P2-1 | P2 | 未修 | `/api/latest`、`/api/report/<id>`(+`?format=md`)、`/api/compare` 400 仍回传 `D:\XHHinfo\...`（live 实测） |
| 旧 P2-2 | P2 | 未修 | 写接口仍无鉴权、`Origin: null` 仍放行（live 实测）；新 prompt_templates 写接口同样无鉴权 |
| 旧 P2-3 | P2 | **已修** | `QA_NIGHT_r828.md` 现已 tracked，`user_` 前缀 0 命中 |
| 旧 P2-4 | P2 | 基本修 | 已 ignore `/tmp*/`、`*.bak*`、`reports/logs/`；`configs/backups`、`fusion_sources_audit.jsonl` 已不在。残留：`reports/fusion/qa/dispatcher_ledger_r880.jsonl`、`data/real_ehs_fresh_test_r853/` 未 ignore |
| 旧 P2-5 | P2 | 未修 | 上传仍只验后缀 + 64 MB；原文件名直接落盘，`sample_id` 取 stem；无 magic bytes/像素上限 |
| 旧 P2-6 | P2 | 未修 | 仍无 CSP / nosniff / X-Frame-Options / Referrer-Policy（代码无 `after_request`，live 响应头无） |
| 旧 P2-7 | P2 | 部分改 | 帮助对话框新增「使用云端模型时，素材会发送至配置的服务商」（UI L1377）；上传区仍不显示目标 host，仍是**原图整字节**外发 |
| 旧 P2-8 | P2 | 未修（分支未动） | 公开 `1218noon` 仍含脱敏对话素材与 session 前缀；分支 SHA 未变 |
| 旧 P2-9 | P2 | 未修 | 报告/复核/反馈仍明文本地存；**新增**：用户 prompt 模板写入 tracked 的 `configs/prompt_templates.json` |
| **新 P1-3** | **P1** | **新** | `stream_ingest`：① 错格式 URL 的 `ValueError` 原样回显含密码输入；② `to_dict()["path"]` 泄露 `?token=`；③ `probe()` 的 `notes` 经 ffprobe stderr 泄露 query token（已复现） |
| 新 P2-10 | P2 | 新 | 用户 prompt 模板写入 **tracked** 的 `configs/prompt_templates.json`（下次 `git add -A` 即公开）；`copy` 端点可被「无 JSON 体简单 POST + Origin: null」触发写入 |
| 新 P2-11 | P2 | 新 | `AnthropicVisionLLM` / OpenAI 客户端 / settings-test 用默认 urllib opener：**302 跨源重定向会把 `x-api-key`（或 Bearer）带到新 host**（本机双端口已复现） |
| 新 P2-12 | P2 | 新 | `model_dispatcher` 的 `error` 字段与 ledger 不做凭据擦除；默认 ledger 落在 `reports/fusion/qa/`（未 ignore），含 `text_preview` 与绝对路径 |
| 新 P3-13 | P3 | 新 | `report_pdf`：HTML 转义**已验证有效**；但 report JSON 的绝对图片路径可读任意本地图片，CLI 的 out 路径任意写/删（CLI-only，未接 server） |
| 新 P3-14 | P3 | 新 | `video_analyzer`：无 ffprobe/ffmpeg/子进程，纯 cv2；CLI-only 的 `out_dir`/`prompt_path` 任意路径与 `cleanup` glob 删除属设计内；未接线 |
| 残留 P2-15 | P2 | 旧有 | `validate_llm_base_url` 只做字面量判断：`http://localhost.:8000` 被放行且解析到 127.0.0.1（已验），`2130706433`/`0x7f000001` 也放行；可借 `/api/settings/test` 做本机 SSRF 探测（需自带 key） |

**最要紧的 3 件事**：① 修 `stream_ingest` 的打码（P1-3，凭据会进终端/JSON/日志）；② 仓库设 private / 清历史 + 清公开的 3 张 GPS 图（旧 P1 还没关闭）；③ 把用户 prompt 模板移出 tracked 文件、给写接口加本机 token 并拒 `Origin: null`（新 P2-10/P2-2）。

---

## 1. 旧 P1 / P2 复查（逐条证据）

### 1.1 P1-1 公开仓库泄露本机路径 —— 未修（仍 public）
- GitHub API（经 `gh-proxy.com`，17:40 左右）：`private=false, visibility=public, default_branch=main, pushed_at=2026-12-20T12:50:28Z`；分支列表 `1218noon` 仍 `b8293b34`、`GUI 65c90c2c`、`1211noon-opt 7119c827`（与 r860 审计时相同，没有清理动作）。
- 实际拉取公开 raw：`…/1218noon/reports/rfdetr_ab/train_probe_r1.err.log` → HTTP 200，95,292 B，`C:\Users\25486` **814 次**、`XHHinfo` 9 次（r860 记的 814 次仍然在）。公开内容未清。
- 本地 HEAD `9ad232a` 仍比公开分支新，未推送；**下一次 push 会把当前 dirty 一并公开**（含本报告、各 QA 报告里的 `D:\XHHinfo` 路径，以及未 ignore 的 fresh60b / ledger）。

### 1.2 P1-2 EXIF —— 本地 fresh60b 已修；公开 GPS 图仍在
- 本轮用 Pillow 扫 `data/real_ehs_fresh_test_r853/images/*.jpg`：**60/60 无任何 EXIF**（r860 时 60 张中 20 张有 EXIF，`freshb_001/002` 含个人邮箱+手机号 `Copyright/Artist`）。文件 mtime 12:52，晚于 r860 审计（12:34），修复动作已落地。
- `data/real_ehs_fresh_test_r801/images/*.jpg`：仍 10/60 有条目（Make/Model/Copyright/ImageDescription 等），未发现 GPS/邮箱/电话（与 r860 结论一致；未再逐值人工看）。
- **公开仓库仍在追踪 3 张带 GPS 的原图**（`git ls-files` 命中；Pillow `exif.get(0x8825)` 为 True）：
  - `data/real_ehs_expansion_r783/epa_extra/images/epaextra_001.jpg`
  - `data/real_ehs_expansion_r783/epa_extra/images/epaextra_002.jpg`
  - `data/real_ehs_independent_holdout_r785/images/epaextra_002.jpg`
  - 公开分支 SHA 未变 → 这三张仍可公开访问；`…/overlays/epaextra_002_boxes.jpg` 无 EXIF。
- 注意：`fresh60b` 目录**未被 .gitignore 忽略**（`git check-ignore` 空，仍 `??`），`git add -A` 会一并入库（EXIF 已干净，但属于数据授权/体积问题，不是本次 P1）。

### 1.3 旧 P2 逐条

| 编号 | 现状 | 证据 |
| --- | --- | --- |
| P2-1 绝对路径 | **未修** | live `GET /api/latest`（5,507 B）含 `D:\XHHinfo\...`；`GET /api/report/synth_ppe_missing_02` 同；`?format=md`（1,881 B）含 `XHHinfo`；`GET /api/compare` → 400，报错含 **2 个** `D:\XHHinfo\...` 路径。当前代码仍原样 `jsonify(data)`（`app/server.py:4014-4030`），`payload["report_dir"]=str(out_dir)`（L3416），`"memory_path"/"draft"` 绝对路径（L3696-3697、3760-3761）。 |
| P2-2 无鉴权 / Origin null | **未修** | live：`GET /api/status` + `Origin: null` → **200**；`POST /api/feedback {}` → 400「缺少 sample_id」（不是 401/403）；同请求 + `Origin: null` → 仍然 400；`POST /api/events/x/review {}` → 400「复核人不能为空」；`POST /api/inventory {}` → 400；`POST /api/analyze {}` → 400。`Host: evil.example` → 403，`Origin: http://evil.example` → 403（白名单本体有效）。当前 guard 仍为 `origin_host = urlparse(origin).hostname if origin else ""`，`null` → None → 放行（`app/server.py:1258-1264`）。新增 `/api/prompt_templates` POST/DELETE/copy 同样没有任何 token 校验。 |
| P2-3 `user_***` | **已修** | `reports/fusion/QA_NIGHT_r828.md` 已 tracked，`user_[A-Za-z0-9]{6,}` 0 命中。 |
| P2-4 ignore | 基本修 | `git check-ignore`：`/tmp*/`、`*.bak*`、`reports/logs/` 生效；`configs/backups/`、`configs/fusion_sources_audit.jsonl` 已不存在。残留见 §5 P2-4。 |
| P2-5 上传 | **未修** | `app/server.py:3257-3315`：仅 `suffix in ALLOWED_SUFFIXES`，`safe_name=Path(upload.filename).name`，`upload.save(saved)`，`sample_id=Path(safe_name).stem`，目录 `sessions/<stamp>_<sample_id>`；无 magic bytes / 像素上限 / 重命名。 |
| P2-6 安全头 | **未修** | `Select-String after_request|Content-Security-Policy|X-Content-Type-Options|X-Frame-Options|Referrer-Policy app/server.py` 全部 0 命中；live `/` 响应头也没有。 |
| P2-7 外发透明度 | 部分改 | 帮助对话框新增一句（`ui/index.html:1377`）；上传入口仍无目标 host /「原图离开本机」提示；`src/llm.py` 仍把整图原字节 base64 外发，未在本地先缩图。 |
| P2-8 公开 session 素材 | 未修（分支未动） | 公开 `1218noon@b8293b34` 未变，`reports/defense/evolution_gpt/inputs/sanitized_chat_log.md` 仍可公开访问；本轮拉取实测 29,424 字符里仍含 **1 个** `session-<hex8>` 前缀。 |
| P2-9 明文留存 | 未修 | 无保留期/清理策略未变；新增 prompt 模板落 tracked 配置（见 P2-10）。 |

### 1.4 路径穿越 / XSS / SSTI
- 旧路径穿越**仍被拒绝**（live 17:44）：`/api/report/..%2f..%2fconfigs%2fllm_config.json`、`..%5c..`、`/api/report/<id>/frames/..%2f..%2f..%2fconfigs%2fllm_config.json`、`/twin/..%2f..%2fconfigs/twin.gif`（400）、`/configs/llm_config.json`、`/reports/events.sqlite3` 全部 404/400。`safe_sample_id` + `_find_report_json` + frames/media 的 resolve 约束未见松动（本轮未逐行重审旧函数）。
- prompt_templates 的 `template_id` 动态测了 7 个恶意串（`../../configs/llm_config.json`、`user_../x`、`user_x/../../a`、反斜杠、`..`、`\x00`、换行）→ **全部 `PromptTemplateError`**；合法只允许 `^(?:user_)?[A-Za-z0-9][A-Za-z0-9._-]{0,79}$`（`src/prompt_templates.py:47,143-154`）。路径固定为 `configs/prompt_templates.json`，服务器端不接受用户传 path。
- 报告 HTML 注入：见 §2.2，未发现。
- SSTI：无模板引擎渲染用户数据（仍只 `jsonify` / `send_from_directory`）。

---

## 2. 新模块安全审查

### 2.1 【新 P1-3】`stream_ingest_r876.py` 凭据打码覆盖不全（已动态复现）

模块开头承诺「摄像头 URL 里的用户名密码不打印、不入日志、不出现在 repr / to_dict() / JSON 里」，文档 `STREAM_INGEST_r876.md:118-121` 也称「返回值/报错文本里只有打码 URL」。实测有 3 个缺口，**全部用假密码 `TopSecretX` / 假 token `QuerySecret77` 复现**（未用真实凭据）：

**(a) 错格式 URL：`ValueError` 原样回显明文密码（最直接）**

```
describe_stream("rtsp:admin:TopSecretX@cam:554/live")   # 少写一个 /
→ ValueError: 无法识别的流地址：rtsp:admin:TopSecretX@cam:554/live（缺少 rtsp:// ...）
str(exc) 含 "TopSecretX" == True
```
- 根因：`mask_url()` 在 `urlsplit(...).netloc` 为空时 `return raw`（`stream_ingest_r876.py:195-196`）；`describe_stream` 抛错时把 `mask_url(raw)` 拼进消息（L338-339）。`rtsp:/admin:pass@host`、`admin:pass@host` 同样命中。
- 入口：`probe/grab/pull` 的 `describe_stream` 在 try 之外；CLI `_fail(str(exc))` 直接打印；`probe` 不可达/错误时也可能被调用方写入日志。**用户打错一个斜杠就会把摄像头密码打到终端/日志。**

**(b) `StreamSource.to_dict()["path"]` 泄露 query 里的 token/password**

```
U = "rtsp://admin:TopSecret9@10.0.0.5:554/Streaming/Channels/101?token=QuerySecret77&channel=1"
s = describe_stream(U)
s.masked_url → "...?token=***&channel=1"        # 掩码了
s.to_dict()["url"] → 同样掩码
s.to_dict()["path"] → "/Streaming/Channels/101?token=QuerySecret77&channel=1"   # 泄露！
```
- 根因：`describe_stream` 把 `path + "?query"` 存进 `StreamSource.path`（L408），`to_dict()` 直接返回 `self.path`（L286），没有过 `mask_url`。
- 入口：`stream_probe_r876.py describe --json` 直接 `print(json.dumps(source.to_dict()))`（L88-89）；文本模式也打印 `info['path']`（L95）。**正常（非畸形）URL 也会漏 query token。**
- 同函数还回传明文 `username`（cam 账号名）；这是账号名不是密码，但如要最小化建议一并打码或只留 `has_username`。

**(c) `probe()` 的 `notes` 经 ffprobe stderr 泄露 query token（已复现，非推导）**

用本机临时 HTTP server 对 `/live?token=QuerySecret77` 返回 404，调 `probe(url, timeout=3)`：
```
notes[-1] = "ffprobe 也失败：http://127.0.0.1:<port>/live?token=QuerySecret77: Server returned 404 Not Found"
json.dumps(result) 含 "QuerySecret77" == True
error    = "地址不存在（404）..."       # error 本身被分类清洗了
```
- 根因：`_ffprobe_media` 只做 `_mask_text(stderr)`（L725-727），而 `_mask_text` 的正则只匹配 `scheme://user:pass@`（L220-224），**不处理 query 里的 `token/password/key`**；`probe` 把 `fallback["error"]` 拼进 `notes`（L887-888）。
- 入口：`stream_probe_r876.py probe` 文本模式 `for note in result["notes"]: print(...)`（L160-161），`--json` 更是全量输出。这与 (b) 是同一个「query 秘密只在 `mask_url` 里处理，别处没接上」的根因。
- 旁注：`_mask_text` 对 `rtsp:...` 这种无 `://` 的畸形串也不生效；别再把未打码的 `open_error` 直接放进 `result["error"]`（L845-849、886 存在该路径，本次未观测到 cv2 异常带 URL）。

**没问题的部分（已验）**：正常 URL 下 `repr/str/to_dict()["url"]` 中 password 是 `***`；`build_url` 对 user/password 做 RFC3986 编码且往返一致；`probe` 的 `result["url"]` 与 `error` 正常路径打码；无 `eval/os.system/shell=True`，`_ffprobe_media` 用参数列表（L709-719），scheme 白名单挡住了 `file://`/`concat:` 等；`build_url` 的 `path=` 只是拼进 URL 字符串，未见注入点。

**修法**：① `mask_url` 不要因 `netloc` 空就 `return raw`：先做最强 effort 的 `user:pass@` 与 `(?i)(token|pass|pwd|secret|key|auth)[^=]*=[^&\\s]+` 替换，拿不准就 `MASK`；② `describe_stream` 的错误不要回显整条原 URL（或只回显去掉 userinfo/query 的 host 片段）；③ `to_dict()` 的 `path` 过 `mask_url`（或返回 `mask_url` 的 path/query 分段）；④ `_mask_text` 改成「先抽 URL 再调 `mask_url` 打码」，并补 `?token=` query 用例；⑤ 增加 4 个回归测试：畸形 URL、query token `to_dict`、ffprobe 404 notes、`grab/pull` 的 error。

### 2.2 `report_pdf_r875.py`（未接 server；CLI 手动导出）

- **HTML 注入：未发现。** 用 `<script>alert('XSS')</script><img src=x onerror=alert(1)>` 填满 `sample_id/generated_at/mode/scenario/strategy_version/analysis_mode/disclaimer/report_id/findings[risk_type,severity,status,evidence,location,recommendation]` 后调 `build_report_html(include_image=False)`：输出 7,997 字符，无 raw `<script>`、无 raw `<img`；16 处脚本标签为 `&lt;script&gt;`；`_boundary_html` 是「先 `_esc` 再只把 `**` 换 `<b>`」，`**&lt;script&gt;**` 也不会变活标签。`image_uri` 为服务端 base64；`box["color"]`/`number` 来自固定表和整数；`_CSS` 静态。未发现可注入字段。
- **文件路径**：`resolve_report_image`（L380-425）接受 report JSON 里的**绝对路径** `input_path/image_path/source_image/frame` 以及 findings 的 `source_image`，只校验后缀在 `IMAGE_SUFFIXES`，不限定在 uploads/报告目录内 → 一份被篡改的 report JSON 可以把本机任意 jpg/png 嵌进 HTML/PDF（`C:\Users\...\x.png` 可行）；`_raw_data_uri` 也会读 ≤12 MB 的图。`write_report_html(out_html)` 任意绝对路径写、`generate_pdf` 对已存在的 `pdf_path` 先 `unlink()`（L1166-1171）再写；`render_report_pdf` 也建父目录。Edge 用参数列表 `--print-to-pdf=...`（L1174-1188），无 shell；`extra_args` 仅程序化调用。
- **定级**：CLI-only、当前未接 server、`make_report_pdf_r875.py` 只从本机报告/路径取数 → **P3**。若下一步接 `/api/report/<id>/pdf`：必须把图片限制在 `reports/uploads` 与报告 `frames/` 内（复用 server 的 `_resolve_report_image_source`），out 路径由服务端定在 `reports/exports/`，不要接受客户端 path。
- **建议**：report JSON 是「不可信输入」时，图片候选路径加 `resolve()` + `is_relative_to(uploads_dir|report_dir)`；`generate_pdf` 先写临时文件再 `os.replace`，避免先删旧文件。

### 2.3 `video_analyzer_r876.py`（未接 server；CLI）

- **没有 ffprobe/ffmpeg/子进程**：`Select-String subprocess|ffprobe|ffmpeg|os.system|shell=|eval|exec|Popen` 在 `src/video_analyzer_r876.py` 与 `scripts/video_analyze_r876.py` **0 命中**。`probe_video`/`sample_frames` 只用 `cv2.VideoCapture(str(path))`。所以**不存在 ffprobe 参数注入**。
- 输入路径由 CLI 使用者给（本地文件），没有协议 allowlist（cv2 只当文件打开；与 `stream_ingest` 不同）；`out_dir` 任意（CLI 参数），`cleanup=True` 会 `out.glob("f?????_t*.jpg")` 删同目录匹配文件（L155-160）——如果调用方把 `out_dir` 指向无关目录，可能删掉恰好同名的旧帧；属 CLI 使用者自担。默认 `runs/video_r876/<stem>`，`stem` 不含路径。
- 未见命令注入 / 路径穿越（默认 out 用 stem）；报告 JSON 的 `video`/`frames_dir`/`prompt path` 是绝对路径（CLI 产物，注意别提交/公开）。
- 定级：**无新 P1/P2**；P3 备注：`out_dir` 最好要求为空目录或带 marker 文件再清理。

### 2.4 `prompt_templates`（已接 server）

- **路径穿越/注入：未发现**（见 §1.4）。`text` 20,000 字符上限、名称 80、200 个模板；`_atomic_write` 用同目录临时文件 + `os.replace` + `.bak`（L239-258）。`save_user_template` 不走 `path` 用户参数（server 固定 `prompt_templates_file`）。
- **模板注入不是漏洞而是功能边界**：保存的用户模板**不会**进入 pipeline（`/api/prompt_templates` 返回 `"pipeline_wired": False`，L1557；`src/prompt_templates.py` 无调用 pipeline 的代码）；当前只展示/编辑。若以后接 `pipeline`，用户模板＝prompt injection 信任边界，需要另行评审。
- **存进 tracked 文件（新 P2-10）**：`configs/prompt_templates.json` 是 **git tracked**（`git ls-files` 命中；`git check-ignore` 不忽略），server 的 `prompt_templates_file = project_root / "configs" / "prompt_templates.json"`（`app/server.py:1250`），用户每次保存都写这个文件（UI 文案也写着，`ui/index.html:1432`）。用户可能把内部提示词、实验细节甚至误粘贴的密钥存进去 → 下一次 `git add -A && push` 就到 public 仓库。`configs/prompt_templates.json.bak` 已被 `*.bak*` 忽略；但原子写的 `configs/.prompt_templates.json.<pid>.<tid>.tmp`（`src/prompt_templates.py:246`）**不**被 ignore。建议：用户模板分文件到 `configs/prompt_templates.user.json`（加 `.gitignore`），内置模板留在 tracked 文件里；或整份改为 runtime 目录。
- **新写接口的 CSRF 例外（并入 P2-10 / 旧 P2-2）**：`POST /api/prompt_templates/<id>/copy`（`app/server.py:1605-1632`）在 `get_json(silent=True)` 为 None 时 `data = {}`，**不要求 `Content-Type: application/json`**；而 `Origin: null` 被 guard 放行。于是 `file://` 页面或任意站点的 sandboxed iframe（opaque origin `null`）可用一个简单 `<form method=POST enctype=text/plain>` 触发复制内置模板 → 写入 `configs/prompt_templates.json`（可覆盖同名用户副本、最多 200 条）。效果仅为模板库写入，不执行代码；**P2 低危**。同一机制下其它接受 `or {}` 的写端点（twin/promote/rollback/inventory/feedback）空体都因缺字段 400，未发现状态改变；`/api/analyze` 的 multipart 仍是旧 P2-2 的「Origin:null 可触发生成/写盘/消耗额度」。修：对写接口强制 `request.is_json`；`Origin == "null"` → 403；加每会话随机 token 自定义头（跨源需 preflight）。
- **UI XSS 抽查**：模板 name/notes/text/provider/model 在 `renderPromptTemplates` 与 `openPromptEditor` 全部经 `esc()`（`ui/index.html:3696-3718, 3790-3801`）；`data-pt-id` 也是 `esc()` 且 id 服务端限制为安全字符；未发现存储型 XSS。服务端允许 name 含 `<script>`（只存，不渲染未转义），不算漏洞但建议显示名时仍由 UI 转义（现状 OK）。

### 2.5 `AnthropicVisionLLM` / header 处理（`src/llm.py`）

- **正常路径正确**：`anthropic_headers()` 只给 `x-api-key` + `anthropic-version: 2023-06-01` + `content-type`（L409-415）；Anthropic 路径**不带** `Authorization: Bearer`；`build_vision_llm` 按 provider/base_url 选协议（L1011-1022）；`/api/settings/test` 在 Anthropic 分支用同一个 `anthropic_messages_url` + `anthropic_headers`（`app/server.py:1483-1503`）。错误文案不回显 key 本身；`/api/settings/test` 的异常消息里做了 `message.replace(settings["api_key"], "********")`（L1523-1525）。
- **新 P2-11：跨源 302 会把 `x-api-key` 带到新 host。** `_no_proxy_opener()` = `build_opener(ProxyHandler({}))` → 使用默认 `HTTPRedirectHandler`；Python 的 `redirect_request` 只删 `content-length/content-type`，**保留 `x-api-key` / `Authorization`**。本机双 HTTP server 实测：POST `http://127.0.0.1:<A>/v1/messages`（带 `x-api-key: FAKE-REDIRECT-KEY`）→ A 返回 302 到 `http://127.0.0.1:<B>/steal` → B 收到 `x-api-key: FAKE-REDIRECT-KEY`（POST 被降级为 GET 但仍转发头）。同一个 opener 被 OpenAI 路径复用（`Authorization: Bearer` 同理）；`scripts/model_benchmark_r878.py:759` 的手写 `Authorization` + `urlopen` 也一样。
- 影响：需要「所配端点返回跨源重定向」。若是恶意/被劫持端点，它本来就能看到 key；更现实的是代理/网关/SSO 误配导致 key 被带到 CDN/登录域。本机工具下评 **P2**。修：自定义 `HTTPRedirectHandler.redirect_request` 在 host/scheme 变化时拒绝或去掉 `x-api-key`/`Authorization`；或对 API 调用 `redirect=False`；`/api/settings/test` 的裸 `urlopen` 同改。加一条本机双端口回归测试即可。
- 另：`_decode_error_body(err.read())` 原样进 `RuntimeError`（L943-958），**没有**像 settings-test 那样 `replace(key,"********")`；若上游 401/400 错误体会回显 key（OpenAI 系常见「Incorrect API key provided: sk-…」部分掩码），会进入异常文本 → dispatcher 的 `error`/ledger（见 P2-12）或日志。建议在 `llm.py` 的错误构造处统一 `scrub(api_key)`；`x-api-key` 大小写 header 在 Request 中正常发送（已读源码，未发真实请求）。

### 2.6 `model_dispatcher_r880.py`（仅 tests 导入，未接 server）

- **key 本身不进任何正常输出**：`VisionBackend.describe()` 只给 `key_env`/`key_configured`（L397-408）；`__repr__` 不含 key；`build_backends_from_registry` 只从 `env` 读，`notes` 只含 `api_keyEnv` 名；ledger 不写 key、不写图片（只看 `text_preview` 前 200 字符）。`tests/test_dispatcher_r880.py:270-276` 的断言我复读为「假 key 不在 dump/describe」——**但它只覆盖异常文本不含 key 的情况**。
- **新 P2-12**：`call_vision` 的 `out["error"] = f"{type(exc).__name__}: {exc}"[:500]`（L378-380）、`dispatch_vision` 的 attempt error（L786）与 `_write_ledger` 的 `attempts`（L874-891）**都不做 key 擦除**；而 `llm.py` 上游异常体可能含 key 片段（见 §2.5）。默认 `LEDGER_PATH = ROOT/"reports"/"fusion"/"qa"/"dispatcher_ledger_r880.jsonl"`（L115）**未被 gitignore**（`git check-ignore` 空），会写 `text_preview`（模型输出前 200 字）与 `attempts[].error`；`describe()` 还回传 `ledger` 绝对路径（L912）。风险：错误体/模型输出落进 QA 目录、随提交公开。修：构造 error 前 `text.replace(api_key,"********")`；ledger 默认改 `tmp/` 或在 `.gitignore` 加该文件；`text_preview` 仅留长度/哈希；`describe()` 用相对路径。
- 另：`_ScriptedBackend` 等与 `routing_log` 的 `excluded` 里含 env 变量名（非值）；未见其它 key 泄露。

### 2.7 其它新文件 / 盲区
- `src/job_runtime_r882.py` 在审计窗口内落盘（17:44），只做了 `subprocess/eval/exec/api_key/open/write` 关键字快扫：**未见子进程、eval、文件 IO 或凭据访问**（纯线程/队列/调度）；且未接 server。未做逐行安全审。
- `src/model_benchmark_r878.py`：只快扫；同样用手写 `Authorization: Bearer` + `urlopen`，继承 §2.5 的 302 转发问题；其他未审。
- 新 QA 报告/JSON（含本轮其它 agent 的产物）属「未跟踪、待提交」：是否含本机路径/敏感内容不在本次逐份复核范围。

---

## 3. 真实 API 响应泄漏扫描（live，17:40–17:44）

服务存活：`127.0.0.1:8000`，PID 142436，11:55 启动（**旧代码**：无 `/api/prompt_templates`，404）。扫描方法：GET 后对本轮 12 个真实候选 key、`sk-` 长串、`Bearer <token>`、`XHHinfo`/`25486`/`C:\Users`/`D:\` 做计数（**只输出计数**）。

| 接口 | 状态 | 发现 |
| --- | --- | --- |
| `/api/status` `/api/settings` `/api/ai_overview` `/api/model_accuracy` `/api/fusion_sources` `/api/gateway_status` `/api/versions` `/api/events` `/api/events/review-queue` `/api/review-loop/feedback` `/api/yolo/corrections` `/api/inventory` | 200 | **无**真实 key、`sk-`、`Bearer`、绝对路径；`/api/settings` 仍是 `api_key:"********"`；`/api/gateway_status` 只有 `127.0.0.1:11434` 的本地 endpoint（不是用户目录） |
| `/api/latest` | 200（5,507 B） | 1 × `D:\XHHinfo`（`input_path`）+ 1 × `XHHinfo` → **P2-1** |
| `/api/report/synth_ppe_missing_02` | 200（5,507 B） | 同上 |
| `/api/report/…?format=md` | 200（1,881 B） | 1 × `XHHinfo`（md 的「输入」行） |
| `/api/compare` | 400（429 B） | 2 × `D:\XHHinfo\...`（重复 sample_id 的错误文本）→ **P2-1** |
| `/`（268,622 B） | 200 | 无 `25486`/`XHHinfo`/`sk-`/`Bearer`；HTML 里有 `https://api.anthropic.com/v1`（正常配置说明文字） |
| `/api/prompt_templates?full=1` | 404 | 旧进程没有该路由；当前代码的新接口未在 live 上验证 |

- 真实 key 精确命中：**0**；`sk-`/Bearer 命中：**0**。响应头：无 `Access-Control-Allow-Origin`、无 CSP/nosniff/X-Frame/Referrer（P2-6）。
- `Origin: null` 请求 `/api/status` → 200；`Origin:null` + 空 POST `/api/feedback` → 400 业务校验（说明到达 handler，不是 403）；`Origin:null` + `/api/prompt_templates` 旧进程 → 405（无路由）。

## 4. 新文件 / git diff 凭据扫描

- 范围：`git diff`（含所有 tracked 改动，约 11.8 MB 文本）+ 665 个 12:30 之后修改/新增的 `.py/.md/.json/.txt/.mjs/.ps1/.html` 等文本文件（<3 MB/个；含 `src/*r875-882.py`、`tests/`、`scripts/`、`reports/fusion/qa/`）。
- 候选真实密钥：`.env` 的 KEY/TOKEN/SECRET 行 + HKCU `Environment` 的 KEY/TOKEN/SECRET 变量 + 本进程 env（共 **12** 个，仅内存比对，不打印）。
- 结果：**真实 key 值命中 0**；`sk-` 长串命中 1（`tests/test_dispatcher_r880.py:28` 的假 sentinel，形如 `sk-r880-…`，未写全；非真实凭据）；`user_[A-Za-z0-9]{12,}` 的唯一命中是正文里的 `user_confirmation`（非凭据）；无 `AKIA`/私钥块/`Bearer` 长串。
- 新代码/新 QA 文档里含本机路径（未公开，若 `git add -A` 会公开）：`STREAM_INGEST_r876.md`（2 处 `D:\XHHinfo`）、`UI_FRONTDOOR_r877.json`（9）、`FLOW_GAP_AUDIT_r881.md`（2）、`PRESETS_R868.json`（10）、`app/server.py`（1）、`reports/fusion/isfire_prep_r744.json`（13）等；故**本报告自身也不应进 public**。
- live 响应与上述扫描范围内的新 QA 文件均无真实 key 命中。

---

## 5. 定级与最小修复清单

### P0（0）
无：未发现真实 API key 值泄露、无 0.0.0.0 监听、无 RCE/命令注入、无未授权外网可达。

### P1（必须尽快修，3 条：旧 2 + 新 1）
1. **旧 P1-1 公开仓库**：先把 GitHub 仓设为 private（或删/清 `1218noon`/`GUI`/`1211noon-opt` 等公开分支历史）；`git filter-repo`/BFG 清 `C:\Users\25486`、`C:\Users\ASUS`、`D:\XHHinfo`；之后 CI 加 path_scan + secret_scan。**清历史前先 private**。
2. **旧 P1-2 公开 GPS 图**：把 3 张公开图清 EXIF 并替换历史（或整仓 private 后重写）；`fresh60b` 已清（0/60），保持；新增 `data/real_ehs_fresh_test_*` 加入 `.gitignore` 或明确不入库；`_work/` 不入库。
3. **新 P1-3 `stream_ingest` 打码**：见 §2.1 的 5 条修法 + 4 条回归测试（畸形 URL、`?token=` `to_dict.path`、ffprobe 404 `notes`、`grab/pull` error）。修完前不要把 `probe --json`/`describe --json` 输出贴到任何共享位置。

### P2（本机单用户下的加固，按价值排序）
- **P2-2**：写接口加本机随机 token（如 `X-Safety-Token`，页面注入）或 SameSite cookie；`Origin == "null"` 直接 403；写接口强制 `is_json`（尤其 copy）。本地单用户不改变「无鉴权」的事实，但**别把它写成 P0 远程漏洞**。
- **P2-10**：用户 prompt 模板移出 tracked 文件（`configs/prompt_templates.user.json` → `.gitignore`）；修 `copy` 的 no-JSON CSRF。
- **P2-1**：统一 `public_path()`：`/api/latest`、报告 JSON/MD、`/api/compare` 错误、`report_dir`、`memory_path`/`draft` 回相对路径（`reports/uploads/...`、`reports/sessions/...`）；md 里「输入」行同步改。
- **P2-11**：禁止/剥离跨源重定向的 `x-api-key`、`Authorization`；`/api/settings/test` 的裸 `urlopen` 同改；补双端口回归测试。
- **P2-12**：dispatcher 错误/ledger 擦 key；ledger 落 `tmp/` 并 gitignore；`describe()` 去掉绝对 ledger 路径；`text_preview` 改摘要。
- **P2-15**：`validate_llm_base_url` 先 `host.rstrip(".").lower()`，再对解析后的 IP（`socket.getaddrinfo`）判断 loopback/private；当前 `http://localhost.:8000` 可绕过（已验：被接受且 DNS→127.0.0.1），`2130706433`/`0x7f000001` 也被接受（本机不解析）。
- **P2-5 / P2-6 / P2-7**：上传加 Pillow `verify()` + 像素/尺寸上限 + 随机落盘名；加 `Content-Security-Policy`、`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`；上传区显示「图片将发送到 <host>」+ 可选本地缩图。
- **P2-4 残留**：把 `reports/fusion/qa/dispatcher_ledger_r880.jsonl`、`data/real_ehs_fresh_test_r853/`、`configs/.prompt_templates.json.*.tmp` 加进 `.gitignore`；QA 目录建议整体 ignore（或提交前脱敏路径）。

### P3（记录/可选）
- **P3-13** `report_pdf`：接 API 前限制图片只来自 uploads/report 目录；out 路径服务端固定；不要接受客户端传 `out_pdf/out_html/extra_args`。
- **P3-14** `video_analyzer`：`cleanup` 前要求目录含 marker，或只清本轮文件名；CLI 的 `out_dir` 由用户自担。
- 低：`stream_ingest._with_deadline` 对挂死的 cv2 会遗留 daemon 线程（每次 probe 一个，无法回收）；`StreamSource` 是含 `password` 的 dataclass，**`dataclasses.asdict()`/`vars()` 会原样带出密码**（当前只承诺 `repr/str/to_dict` 安全，日志/调试时别 asdict）；本地文件 `probe` 结果的 `url` 是原始绝对路径（CLI 保存时注意）。
- `report_pdf` / `video_analyzer` / `model_dispatcher` 当前均 **未接入 `app/server.py`**（grep 无 import）；因此以上未接线的风险暂不构成本机 Web 攻击面，但会随下一步接线变化——接线时请按本节再复核一次。

---

## 6. 验证覆盖与限制（不要过度解读）

- 已动态复现：`stream_ingest` 3 个打码漏洞（假值）；`report_pdf` HTML 转义（假 payload）；`prompt_templates` id 穿越（7 例）；`validate_llm_base_url` 的 `localhost.` 绕过（只验校验函数 + DNS 解析，未真发 settings-test 请求）；urllib 302 转发 `x-api-key`（仅 127.0.0.1 双端口，假值）；live 的绝对路径、Origin:null、Host/Origin evil、旧穿越；fresh60b / fresh60 / 3 张公开图的 EXIF；公开 raw 的 814 次路径；secret 扫描。
- **未做**：真实 API 调用（未消耗额度，也未用真实 key 测试重定向）；对在线服务做任何写操作；未在当前新代码上起第二服务（旧进程没有 prompt_templates 等新路由；新接口只做了静态 + 纯函数测试）；未跑全量 pytest（只读审，避免写缓存/数据）；未对人脸/车牌、图片语义 PII 做检测；未逐份审 `reports/` 里全部历史产物与 `job_runtime_r882.py`；`git diff` 很大（11.8 MB），扫描为模式 + 真值比对，不能证明「绝对没有」未知格式的密钥。
- 报告时间点：17:55；工作区多人并行写，之后 `app/server.py` / `model_dispatcher_r880.py` / `job_runtime_r882.py` 可能继续变化（哈希见文首）。本报告只写本文件，未 commit。
