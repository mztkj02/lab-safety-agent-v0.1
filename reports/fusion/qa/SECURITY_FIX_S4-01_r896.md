# R896-S4-01 安全修复：分析记录接口路径穿越 / 任意 JSON 读取

- **审计条目**：`R896-S4-01`（P0，SECURITY）
- **状态**：已修复，回归通过
- **修复日期**：2026-12-21
- **范围**：`src/report_pdf_r875.py`、`app/server.py`、`tests/test_report_pdf_r875.py`、新增 `tests/test_analysis_record_security_r896.py`
- **约束**：未 commit；未重启服务；未删除数据；未读取、打印或改动真实 API Key；未改其它模块

## 1. 根因

1. `app/server.py` 的 `GET /api/analysis_records/<path:record_id>` 把 URL 的 `<path:record_id>` 原样交给 `rp.load_analysis_record(record_id, root=project_root)`。该路由没有记录键形态校验，Flask 的 `path` 转换器又允许斜杠、反斜杠、盘符和 `..`。
2. `src/report_pdf_r875.py::load_analysis_record` 在 `Path(wanted).expanduser()` 后缀为 `.json` 且文件存在时，直接读取该任意 JSON，并把 `direct.resolve().parent.parent` 当作 session root；没有任何 `relative_to` 边界校验。`list_analysis_records` 的索引边界被完全绕过。
3. 详情接口把该 JSON 原样放进 `report` 返回。`configs/llm_profiles.json` 及 `llm_config.json` 含 `api_key` 字段，因此可被未授权本地 HTTP 客户端读出；项目外 marker JSON 也实测 200 返回。
4. PDF 路由虽已有部分校验，但只拦了 `/`、`\`、`..`，没拦 `:`（盘符）和 `.json` 文件名；并且校验的是可能被 `?record_id=` 覆盖后的值，`<record_key>` 本身可以带路径而不被检查。两入口没有统一口径。

审计证据：`reports/fusion/qa/code_audit_r896_server4.json` 的 `R896-S4-01`；动态复现脚本 `D:\XHHinfo\tmp\audit_s4_repro.py`。

## 2. 改法

### 2.1 数据层：默认拒绝路径，最终路径必须落在允许的 session roots 下

文件：`src/report_pdf_r875.py:1406`（`load_analysis_record`）

- 新参数 `allow_path: bool = False`。`record_id` 含 `/`、`\`、`:`、`..` 或以 `.json` 结尾时，默认直接抛通用 `KeyError`，不再进入直接路径分支。
- 允许的 roots 为 `dirs`（显式指定时）或 `_default_session_roots(root)`；先 `resolve()` 再判断，且只保留存在的目录。
- 仅当 `allow_path=True` 时尝试直接路径：必须是已存在的 `.json`，`Path(wanted).expanduser().resolve()` 必须能 `relative_to` 某个允许 root。项目外、`configs/` 等均在 `relative_to` 处被拒。
- 索引匹配（`id` / `sample_id` / `title`）得到的 `report_path` 同样先 `resolve()`，再对其所属 root 做 `relative_to` 校验；不满足即 `KeyError`。读取前还会再次校验，避免索引被投毒或符号链接逃逸。
- 错误统一为 `KeyError("找不到分析记录")`，不回显用户传入路径；空输入保留原有提示。成功返回结构不变。

### 2.2 HTTP 层：详情与 PDF 统一严格记录键校验

文件：`app/server.py:5703`（新增局部 `_analysis_record_key`）、`app/server.py:5736`（详情）、`app/server.py:5754`（PDF）

- 统一拒绝：空串、超长（>240 字符）、`/`、`\`、`:`、NUL、其它控制字符、`..`、含 `.json` 的键。校验前仅做首尾空白规范化，不做路径展开或文件访问。
- 详情：校验失败返回 `400 {"ok": false, "error": "记录 ID 不合法"}`；合法但不存在返回原有通用 404；其它异常仍只返回 `type(err).__name__`，不回显路径、参数或异常细节。
- PDF：`<path:record_key>` 必须先通过校验；若带 `?record_id=`，该值也必须通过；任一非法即 400（坏 path key 不能靠合法 query 洗白，坏 query 也不能绕过）。未改动合法请求的既有规则：有 query 时以 query 为实际 rid，否则用 `record_key`。
- 网络入口不调用 `allow_path=True`，所以 HTTP 层无法走直接路径分支。数据层的默认拒绝与最终 root 校验是第二道边界。

### 2.3 兼容性复核

- `scripts/make_report_pdf_r875.py` 的 `--report` 是独立的本机显式路径分支，直接读取 JSON 后渲染，不经 `load_analysis_record`；保留该 CLI 行为，不在 HTTP 暴露。
- `--id` / `--latest` 仍用索引 id 调用 `load_analysis_record`，默认路径校验对合法 id 无影响；`render_record_pdf` 也只按 id 读取。
- 全局检索确认除 CLI 的 `--report` 分支外，没有服务端或其它模块依赖“直接给 `load_analysis_record` 传路径”的默认行为，无需新增 `allow_path=True` 调用方。
- 既有单测 `tests/test_report_pdf_r875.py::test_load_analysis_record_by_path` 已改为 `test_load_analysis_record_by_path_requires_explicit_opt_in`：先断言默认 `KeyError`，再断言显式 `allow_path=True` 且位于 session root 内仍可读取。

## 3. 测试证据

### 3.1 新增回归测试

文件：`tests/test_analysis_record_security_r896.py`（7 个测试）

- `test_analysis_record_detail_rejects_all_path_shapes`：对项目外、项目内 `configs/`、允许的 `reports/sessions/` 根下三类 marker JSON，分别经绝对反斜杠路径、带盘符的 `/` 绝对路径、相对反斜杠路径、相对正斜杠路径、从 sessions 出发的 `..` 路径（URL 中为 `..%2F`）访问详情，全为 400/404；响应无 marker、无 `api_key`、无项目绝对路径、无 Traceback。另测纯 `.json` 文件名。
- `test_report_pdf_rejects_all_path_shapes`：PDF 的 `<record_key>` 重复上述完整形态矩阵，全被 400/404 拒绝且不泄露内容/路径。
- `test_report_pdf_record_key_and_query_id_use_same_validation`：验证坏 path key、坏 `?record_id=`、坏 path key + 好 query 均被拒；并确认非法请求从未进入 `render_record_pdf`。
- `test_llm_profiles_path_never_returns_api_key`：临时写 `configs/llm_profiles.json`（假 `api_key` 常量，非真实 key），用绝对/相对/正反斜杠/纯文件名等 6 种候选打详情、PDF path、PDF query；全部 400/404，响应无 api_key marker；`/api/analysis_records` 列表也不含 key。
- `test_valid_analysis_record_id_and_sample_still_work`：合法记录 `id` 与 `sample_id` 详情仍 200，记录结构与 `report` 正常；合法 PDF 仍 200 且 `%PDF` 开头；`?record_id=<sample_id>` 也兼容。
- `test_load_analysis_record_denies_paths_by_default_and_limits_opt_in`：直接调用 `load_analysis_record(路径)` 默认对项目外、配置区、sessions 内 marker 均 `KeyError`；`allow_path=True` 对项目外/配置区仍拒绝，仅 sessions root 内的 `.json` 可读；合法 id/sample_id 仍正常。
- `test_load_analysis_record_rejects_index_path_outside_session_roots`：模拟索引返回被替换成项目外路径的记录，即便 `allow_path=True` 也因最终 `relative_to` 校验失败而拒绝，覆盖“索引条目被投毒”的边界。

### 3.2 执行命令与结果

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tests\test_analysis_record_security_r896.py `
  tests\test_report_pdf_r875.py `
  tests\test_ui_wave2_r892.py -q
```

结果（完整原始输出见 `reports/fusion/qa/security_fix_s4-01_pytest.txt`）：

```text
43 passed in 6.90s
```

退出码 0。输出前部有既有视频测试触发的 OpenCV/ffmpeg 提示（`moov atom not found`、stream timeout），不是 pytest 失败；43 项全部通过。套件包括新增 7 项、`test_report_pdf_r875.py`（含 CLI `--report` 兼容与 id 缺失返回 2 的既有测试）、`test_ui_wave2_r892.py`（含原分析记录列表/详情/PDF 测试）。

### 3.3 审计原始复现脚本复核

按原审计脚本 `D:\XHHinfo\tmp\audit_s4_repro.py` 的第 39-46 行复核两条绝对/反斜杠路径 payload：

```text
ABS PATH READ 400 report_keys= [] leaked_marker= False
ABS PATH READ 400 report_keys= [] leaked_marker= False
```

修复前为 200 且带出 marker；当前已变为 400、无 report key、无 marker。该脚本随后在第 53 行打到不属本条的 `R896-S4-07`（profiles 接口收到数组 JSON 体）并退出；本修复未改那条路径，也未借此扩展改动范围。

## 4. 边界与残余风险

1. **两层防线**：HTTP 层是严格字符/形态校验；数据层不管调用方、索引来源都会对解析后的路径做 `relative_to` 并拒绝默认路径入参。即使未来新增忘记校验的 HTTP 路由，也无法用路径定位项目外 JSON。
2. **符号链接**：用 `.resolve()` 后再 `relative_to`，sessions 内指向项目外的符号链接目标会被拒。文件系统级硬链接无法仅靠路径 containment 区分（需要本机写权限，属本机攻击者模型，不在 HTTP 路径穿越范围内）。
3. **`dirs` 与 `allow_path=True` 是可信本机 API**：只有本机代码可传入 `dirs` 或开启 `allow_path`；服务端未暴露这些参数。`?record_id=` 不能控制它们。
4. **CLI 显式 `--report` 仍有本机读任意 JSON 的能力**：这是任务书要求保留的显式 CLI 兼容（操作者主动执行、不经过 HTTP）；HTTP 详情/PDF 均不能触发该分支。
5. **未进入索引的 JSON 不会因本修复被服务端返回**：合法报告仍须由 `list_analysis_records` 从允许 roots 扫到且键匹配；`report` 字段本身按原设计返回该报告内容，本次只修复“非报告文件被当报告读取”。
6. **不重启服务**：本次只改源码与测试并用 Flask `test_client` 验证。运行中的服务进程是否需要重启加载新代码，由 lead 按部署流程决定；未执行服务重启。
