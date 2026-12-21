# r868 · 提示词模板：内置预设 + 用户自定义

- 日期：2026-12-21（Asia/Shanghai）｜工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 结论：**已交付** 7 套内置提示词（其中 4 套逐字引用 r867 的国产/小模型适配短版）、用户自定义模板的保存/覆盖/更新/删除/复制、4 个 HTTP API、模型设置页入口 + 提示词模板弹窗；**未 commit**。
- 回归：**194 passed, 2 skipped**（按要求命令；2 skipped 为 `test_server_api.py` 既有的文件符号链接环境跳过）。另把 r866 测试一并跑时为 **202 passed, 2 skipped**。
- 真实浏览器（Edge headless + CDP）：**85 条断言 / 22 次点击 / 10 张截图全过**；HTTP ≥ 400 = 0、console.error = 0、JS 异常 = 0。桌面 1440 与手机 **390px** 列表/全文/编辑区均无横向溢出。
- 边界：**模板库用于参考/自定义保存，未接分析流水线**；`GET /api/prompt_templates` 明确返回 `pipeline_wired: false`。分析实际提示词仍由 `configs/strategy_current.json`、`src/focused_review.py` 等决定，不会因这里的模板自动切换（详见 §7）。

## 1. 模板清单（`configs/prompt_templates.json` → `templates[]`）

| id | 名称 | task | provider / model | 字符数 | 来源 |
|---|---|---|---|---:|---|
| `risk_v31_default` | 风险盲评 v3.1（默认基线） | risk | commandcode / `deepseek/deepseek-v4.1-flash` | 5478（CRLF，10278 B） | `prompt_v31_blind_only_r816.md` **全文逐字**；sha256 `62afdc19af041723…` 与 r865 冻结值一致 |
| `risk_v32_alt` | 风险盲评 v3.2（备选） | risk | commandcode / `deepseek/deepseek-v4.1-flash` | 6536（12890 B） | `prompt_v32_blind_only_r822.md` **全文逐字**；sha256 `3c253bdfa134cd57…` |
| `bbox_v3_container` | 容器框 v3（统一 container-only tight） | bbox | commandcode / `deepseek/deepseek-v4.1-flash` | 348 | `reports/fusion/vlm_bench_r865/PROTOCOL.md` §1 代码块**逐字**；sha256 `f19fe5c35e3f9f6f…`（与 r865 各模型冻结值一致） |
| `risk_glm4v_short` | GLM-4V 风险短版（r867 · 实验性） | risk | zhipu / `glm-4v-flash` | 468 | r867 `adapters/prompts/glm4v_risk_v1.md` 逐字（去末尾换行） |
| `bbox_qwen25vl_short` | Qwen2.5-VL 3B 容器框短版（r867 · 实验性） | bbox | ollama / `qwen2.5vl:3b` | 196 | r867 `adapters/prompts/qwen25vl_bbox_v1.md` 逐字 |
| `risk_qwen25vl_short` | Qwen2.5-VL 3B 风险短版（r867 · 实验性） | risk | ollama / `qwen2.5vl:3b` | 315 | r867 `adapters/prompts/qwen25vl_risk_v1.md` 逐字 |
| `bbox_gemini_norm` | Gemini 容器框（0–1000 归一化，r867 · 实验性） | bbox | gemini / `gemini-3.5-flash-lite` | 296 | r867 `adapters/prompts/gemini_bbox_v1.md` 逐字 |

- 每个内置条目含 `id,name,task,provider,model,builtin:true,notes,text,created_at,updated_at`；顶层 `user_templates: []`（用户模板只存这里）。
- 顶层结构：`schema: "prompt_templates_v1"`、`version: 1`、`updated_at`、`templates[]`（内置只读）、`user_templates[]`（用户可写）。
- 4 份 r867 适配短版的正文与来源文件逐字一致（测试会重新读源文件比对）；`notes` 注明来源路径。r867 的 **`ADAPTERS_r867.md` 已于 13:44 落盘**（根目录同名副本 + `summary_r867.json`），其 A/B 结论已写入本库 4 个模板的 `notes` 与名称（带「实验性」）；若 r867 之后改 prompt 文件，需同步 `prompt_templates.json`。
- 选型依据（r865 横评 + r867 A/B，均为 in-sample 探索性、非验收）：
  - GLM-4V-Flash：`max_tokens` 硬上限 **1024**，v3.1 全量 3/71 张截断、2 张始终无判决；且阴性自动 FP 80%。短版改为扁平 `{sample_id,verdict,risk_types,confidence,evidence}`，明确“多数图片没有风险，没把握就判 no”。
  - Qwen2.5-VL 3B：Ollama 默认上下文 4096，v3.1+图只剩 ~310 token 输出（需原生 `/api/chat` + `num_ctx=8192`）；risk 阴性自动 FP 97.5%、几乎四类全报满；bbox AP50 0.0117。短版仅 1–2 段、`risk_types` 最多 2 个、bbox 最多 30 框。
  - Gemini-3.5-Flash-Lite：bbox 12/12 给 **0–1000 归一化**坐标且 `xyxy`/`yxyx` 轴序摇摆（严格像素口径 AP50 0.0279，容错 0.2001）。短版明确“0–1000 归一化整数、固定 `[x1,y1,x2,y2]`”并给 1000×800 换算示例。
- **r867 A/B 实测（重要，短版并未治好判别力，仅为实验性/诊断模板，不作默认）**：
  - GLM risk 全 71：短 `glm4v_risk_v1` 保守漏报 **30/31 = 96.77%**、阴性自动 FP **1/40 = 2.5%**（旧 v3.1：38.7% / 80%）；格式全对（71/71 纯 JSON、0 截断、均 55 token、墙钟 67.5s vs 349.6s），但几乎全判 no，**不可用**；诊断臂 v1b 93.5%/2.5%、v1c 83.9%/15%。
  - qwen risk 全 71：短 `qwen25vl_risk_v1` 漏报 **11/31 = 35.48%**、阴性自动 FP **25/40 = 62.5%**（旧：12.9% / 97.5%；v1b 29.0%/100%）；FP 降但漏报升 2.75 倍，**仍不可用**。
  - qwen bbox 全 56：短 `qwen25vl_bbox_v1` AP50 **0.0098**（TP 9/439，900 框；旧 0.0117，TP 13，301 框），v1b 0.0065，**更差**；模型 53/56 仍无视像素指令输出 0–1000、6/56 原样抄示例框、23/56 重复到 1024 token 上限。
  - Gemini bbox 短版：**只落 prompt、未跑 A/B**（免费额度不足），无新数据、不能声称有效。
  - r867 结论：短 schema 只治格式/成本，不治判别力；不建议设默认或接分析流水线。r868 按任务要求仍把 4 份主臂 prompt 收为**内置只读参考模板**，但名称/`notes` 明示「实验性」与 A/B 数字，默认基线仍是 `risk_v31_default` / `bbox_v3_container`，且 `pipeline_wired:false`。

## 2. 模块：`src/prompt_templates.py`（纯标准库，499 行）

| 函数 | 行为 |
|---|---|
| `load_store(path=None, project_root=None)` | 读库；不存在返回空库；JSON 损坏抛 `PromptTemplateError`（**不会静默覆盖**）；坏条目/重复 id 跳过 |
| `list_templates(..., full=True)` | 内置在前、用户在后；`full=False` 去掉 `text`；返回 `text_len` 等 |
| `get_template(id, ...)` / `get` | 取单个（含全文）；不存在/非法 id 抛 `TemplateNotFoundError` / `PromptTemplateError` |
| `save_user_template(name, task, text, provider='', model='', notes='', *, template_id=None, ...)` | 新建或更新；返回含 `id/created` 的完整模板 |
| `delete_user_template(id, ...)` | 仅删 `user_*`；内置 → `BuiltinTemplateError`；不存在 → `TemplateNotFoundError` |
| `copy_builtin_to_user(id, name=None, ...)` | 内置 → 新 `user_*` 副本；默认名「原名（副本）」，已占用则「（副本 2）」…，不覆盖旧副本；显式 `name` 时按同名覆盖 |
| `reset_builtin(...)` | 内置只读，重新从磁盘载入内置列表并返回 id；**不改用户模板**；需要改内置内容 → 另存 user 副本 |

- **原子写 + 备份**：同目录 `.<name>.<pid>.<tid>.tmp` 写入 → `flush` + `fsync` → 旧文件复制为 `prompt_templates.json.bak` → `os.replace`；临时文件异常时清理。进程内用 `threading.RLock` 串行化写。
- **id 规则**：`user_<slug>`。ASCII slug 小写、只留 `[a-z0-9_-]`；纯中文名回退 `user_tpl-<sha1[:8]>`；不同名 slug 冲突追加 `-<sha1[:8]>`。例：`"My Lab Prompt"` → `user_my-lab-prompt`；`"我的试剂模板"` → `user_tpl-xxxxxxxx`。
- **同名覆盖/防重复**：名称去首尾空白、内部空白折叠、忽略大小写比较；同名再次保存 → 更新原条目（id 不变，`created:false`）。带 `template_id` 可改名/改任务（id 不变）；改名撞到其他用户模板 → 400 类错误。
- **校验**：`name` 1–80 字符单行；`task ∈ {risk,bbox}`；`text` 非空白、≤ **20000** 字符、无 NUL/非法控制字符；`provider/model` ≤120；`notes` ≤500；用户模板最多 200 个；字段类型错误一律拒绝且不写盘。
- **不接流水线**：模块没有“激活模板/切换 prompt”状态；只做读取、校验与持久化。

## 3. HTTP API（`app/server.py`，r868 段约 L1372–L1480）

| 方法/路径 | 请求 | 成功响应 | 错误 |
|---|---|---|---|
| `GET /api/prompt_templates` | `?full=1`（`1/true/yes/full`）返回 `text` 全文；默认摘要 | `{ok, templates[], count, builtin_count, user_count, full, max_text_len:20000, max_name_len:80, max_user_templates:200, tasks:[{id,label}], pipeline_wired:false, note}` | 库损坏 → 400 |
| `POST /api/prompt_templates` | JSON `{name, task, text, provider?, model?, notes?, id?}`；`id` 仅用于更新已有 `user_*` | `{ok, id, created, updated, template}` | 字段/内置 id/非法 id → 400；`id` 不存在 → 404 |
| `DELETE /api/prompt_templates/<id>` | — | `{ok, deleted, template}` | 内置/非法 id → 400；不存在 → 404 |
| `POST /api/prompt_templates/<id>/copy` | 可空 `{}`，可选 `{name}` | `{ok, id, copied_from, created, template}` | 用户模板/非法 id → 400；内置不存在 → 404 |

- 返回均走既有 `_json_no_store`（`Cache-Control: no-store`）。
- **防路径**：id 只允许 `(user_)?[A-Za-z0-9][A-Za-z0-9._-]{0,79}`，拒绝 `/`、`\`、`..`、NUL；id 从不拼文件路径（只做列表查找）；`%2F` 穿越在 Flask 路由层得到 404/405，不会 200。
- 例：`curl -s 'http://127.0.0.1:8000/api/prompt_templates'`；`curl -s -X POST http://127.0.0.1:8000/api/prompt_templates -H 'Content-Type: application/json' -d '{"name":"我的模板","task":"risk","text":"只输出 JSON。"}'`；`curl -s -X POST http://127.0.0.1:8000/api/prompt_templates/risk_v31_default/copy`。
- `pipeline_wired:false` + `note` 是 API 的如实声明，不是占位文案。

## 4. GUI 入口与交互（`ui/index.html`）

**入口**：`模型设置`（`#panel-settings`）顶部新增「提示词模板」卡（`#settingsPromptEntry`，L1175）→ 按钮 `#settingsOpenPrompts`「查看提示词模板」。**没有新增 tab**，沿用现有设置页与 `dialog`/`ai-dialog` 风格，无外部库/外链。

**弹窗** `#promptTemplates`（L1303，`.ai-dialog.pt-dialog`，`aria-labelledby="ptTitle"`）：
- 顶部说明“模板库仅用于参考与自定义保存，不会自动改变分析流水线实际使用的提示词”；筛选 `全部 / 内置 / 我的模板`（带计数，`aria-pressed`）+「＋ 新建我的模板」。
- 卡片网格：名称、`task · 标签`（`risk · 风险盲评` 琥珀色 / `bbox · 容器框` 蓝色）、`内置`/`我的` 徽标、服务商/模型/字符数、`notes`。
- 「查看全文」→ 卡片展开 `.pt-full`（`white-space:pre-wrap; overflow-wrap:anywhere; word-break:break-word`，`max-height:44vh` 内部滚动，可聚焦）→ 按钮变「收起全文」。
- 内置卡片只有 `查看全文` + `复制为我的模板`（无编辑/删除，前端 + 后端双重只读）。
- 「复制为我的模板」→ `POST /api/prompt_templates/<builtin>/copy` → 自动切「我的模板」过滤、展开编辑器（名称默认「…（副本）」、task/provider/model/notes/原文预填）→ 编辑 textarea →「保存到「我的模板」」`POST /api/prompt_templates`（更新带 `id`，id 不变）→ 提示消息 + 卡片出现。
- 用户卡片有 `编辑`（id 不变更新）与 `删除`：**两步确认**（第一次变「再点一次确认删除」并提示，第二次才 `DELETE`；不依赖 `confirm()` 弹窗）。删除后如无我的模板显示空态。
- 编辑器：`ptName`（maxlength 80）、`ptTask`、`ptProvider`（120）、`ptModel`（120）、`ptNotes`（500）、`ptText`（**maxlength 20000** + 实时 `n / 20000` 计数）；前端校验空名称/空正文/超长；`esc()` 转义所有名称/备注/正文/属性，正文中的 HTML 只作为文本显示。
- **390px**：`dialog.pt-dialog{width:96vw}`；`@media (max-width:640px)` 下 `.pt-grid` 单列 `minmax(0,1fr)`、表单 `.pt-row2` 单列、卡片头/徽标换行、按钮 `flex:1 1 auto` 且 ≥40px、`.pt-full` max-height 38vh；输入框 `font-size:16px` 继承既有移动端规则。
- 关键 JS：`renderPromptTemplates`（L3203）、`loadPromptTemplates`、`openPromptTemplates`（L3280）、`openPromptEditor`、`submitPromptEditor`、`copyPromptTemplate`、`deletePromptTemplate`、`bindPromptTemplates`（L3462）；`bindPromptTemplates()` 在既有 `bindEvents()` 中调用。

截图在 `reports/fusion/qa/prompt_presets_r868_shots/`（本报告位于 `reports/fusion/vlm_bench_r865/adapters/`，故用 `../../qa/...` 引用）。

![桌面：7 个内置模板列表（3 列）](../../qa/prompt_presets_r868_shots/01_desktop_list_7_builtin.png)

![桌面：复制内置后进入编辑区（预填全文/来源/模型）](../../qa/prompt_presets_r868_shots/03_desktop_copy_editor.png)

![手机 390：模板列表单列，不溢出](../../qa/prompt_presets_r868_shots/08_mobile_390_list.png)

![手机 390：v3.1 全文换行展示，内部滚动](../../qa/prompt_presets_r868_shots/09_mobile_390_full_text.png)

![手机 390：复制后编辑区，字段单列不溢出](../../qa/prompt_presets_r868_shots/10_mobile_390_copy_editor.png)

其余证据截图：`02_desktop_v31_full_text.png`、`04_desktop_saved_user_template.png`、`05_desktop_user_full_text_escaped.png`、`06_desktop_delete_armed.png`、`07_desktop_after_delete.png`（同一目录）。

## 5. 真实浏览器验证（Edge headless + CDP）

- 脚本：`reports/fusion/qa/prompt_presets_r868_verify.mjs`；跑法：
  `"C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe" reports/fusion/qa/prompt_presets_r868_verify.mjs`
- 隔离：临时根 `D:\XHHinfo\tmp\r868_prompt_presets\proj`（复制 ui/configs/versions/rules/memory 等，`user_templates` 清零、不带 `.env`、不复制 models）；临时 Flask 进程 + 临时端口；**不读写真实 configs**。
- 证据：`reports/fusion/qa/PRESETS_R868.json`（85 断言、22 点击、请求清单、断言详情）+ 10 张截图。
- 关键实测：
  - 内置：`counts = all 7 / builtin 7 / user 0`；7 张卡片均为“内置”，仅 `view` + `copy` 动作；risk/bbox 任务徽标正确。
  - 全文：v3.1 展开后文本 **5394 字符 = 规范化后模型文本**（源文本 5478 字符，含 84 个 CRLF；浏览器 HTML/textarea 按规范把 CRLF→LF）；含 `Stage 1 候选`、`最终自检`；`pre.scrollWidth <= clientWidth`；桌面 `document.scrollWidth <= innerWidth`、无子元素越界。
  - 复制：`user_v31`（默认名「风险盲评 v3.1（默认基线）（副本）」）；textarea 5394 字符 = 规范化全文；服务商/模型预填 `commandcode` / `deepseek/deepseek-v4.1-flash`；消息含 `user_*` id；自动切到「我的模板」并只显示该副本。
  - 保存：编辑名称/备注/provider/model/正文（含 HTML 探针 `<b id="ptXssProbe">…</b>`）→ 5454 字符；API 返回 `count 8 / builtin 7 / user 1`；磁盘 `user_templates[0].text` 等于编辑后正文；磁盘内置 v3.1 仍 5478 字符、未变；`.bak` 为编辑前副本（1 个 user）；`.tmp` 无残留。
  - 转义：正文里的 `<b id="ptXssProbe">` 未生成元素（`#ptList #ptXssProbe` 不存在）、`window.__ptXss` 未定义、全文视图按字面显示，且与编辑后正文完全相等。
  - 刷新持久化：`Page.reload` 后重新从设置入口打开 → 我的模板仍在（8 个）；「我的模板」筛选 1 张。
  - 删除：第一次点删除仅 `data-armed=1`（文字变「再点一次确认删除」、模板仍在、提示解释）；第二次点 → 回到 7 个内置、空态「还没有我的模板」、API `user_count=0`、消息「已删除」。
  - 新建 + 编辑已有：`ptNew` 空编辑器 → 保存 `bbox / ollama / qwen2.5vl:3b` → 再编辑正文 → 同 id 更新（仍 1 个用户模板）→ 两次确认删除。
  - 手机 390：`innerWidth=390`、`document.scrollWidth=390`、弹窗 `left=17 right=373 width=356`；7 张卡片 left/right 均在 0..391；全文 `pre left=43 right=347 scrollWidth=302 clientWidth=302 whiteSpace=pre-wrap`；编辑区 `left=30 right=360 width=330`、textarea `42..348`、`scrollWidth=clientWidth=304`；关闭弹窗后页面仍不溢出。
  - 网络：GET（含 `?full=1`）、POST 保存、POST `/copy`、DELETE `user_*` 均经真实浏览器发出；`httpErrors=[]`、`consoleErrors=[]`、`exceptions=[]`。
- 验证时发现并修正：复制成功提示原先不含 `user_*` id（只显示名称）；已改为「…（副本）」（`user_v31`），便于用户知道副本 id，之后重跑全过。

## 6. 测试

- 新增 `tests/test_prompt_presets_r868.py`：**51 项**（40 项 config/模块 + 7 项 API + 4 项 GUI DOM/JS/CSS 契约）。
  - 配置：7 个内置模板契约、v31/v32 源文件全文（含 sha256）、bbox prompt 逐字 sha、r867 四份短版与源文件一致且 notes 含来源。
  - 模块：list/get、缺失/损坏文件、slug/中文回退/冲突后缀、同名覆盖、按 id 改名、同名冲突、内置只读、复制副本顺延、显式名覆盖、reset 保留用户、数量上限、20000 边界、11 组非法参数不写盘、坏条目跳过、`.bak` 内容与原子写清理。
  - API：默认摘要 vs `?full=1`、创建/同名更新/id 更新/新 app 持久化、15 组非法 payload（400/404）、非对象/坏 JSON、删除仅 user_*、复制多次不覆盖、指定名复制、无模板配置文件的旧项目可用（保存后自动建文件）。
  - GUI：入口在 `#panel-settings` 且无新 tab；弹窗 DOM/aria/筛选/关闭；JS 接线（`?full=1`、POST/DELETE/copy、`esc(t.text)`/`esc(t.name)`/`esc(t.notes)`、20000 maxlength）；移动端 CSS 契约；弹窗无外链。
- 按要求回归命令（在真实仓库运行，未改真实配置）：

```powershell
.venv\Scripts\python.exe -m pytest -q tests\test_prompt_presets_r868.py tests\test_gui*.py tests\test_server_api.py tests\test_gateway_wiring_r825.py tests\test_cleanroom_r864.py
# 实际执行时显式列出 7 个 test_gui*.py 文件（PowerShell 不展开通配符）：
# 194 passed, 2 skipped in 21.50s
```

  另额外包含 `tests/test_ui_click_fixes_r866.py` 时：**202 passed, 2 skipped in 23.40s**（证明与 r866 改动兼容）。2 skipped 为既有 symlink 用例，环境无建 symlink 权限，与本轮无关。
- 测试与浏览器都只写临时目录；真实 `configs/prompt_templates.json` 在验证后确认 `builtin=7, user=0`，无 `.bak`。

## 7. 局限与边界（如实）

1. **不接分析流水线**：模板库只用于参考/复制/自定义保存；`GET /api/prompt_templates` 的 `pipeline_wired` 为 `false`，并带 `note`。当前分析实际使用：`configs/strategy_current.json` 里的 perception/analysis/review 提示词、`src/focused_review.py`、`src/active_evidence.py` 等各模块自己的 prompt；**没有“选中模板→分析时生效”的开关，也没有改 pipeline 代码**。下一步若接入，需要定义 task→pipeline 节点的映射、版本/回滚与评测（未做，避免在本轮引入行为变化）。
2. **v3.1 换行规范化**：内置 v3.1 原文件是 CRLF（5478 字符，sha256 `62afdc19…`），磁盘/API 保留原文；浏览器 HTML 与 textarea 按规范显示/编辑为 LF（5394 字符）。因此“全文逐字”指磁盘/API 层；从 GUI 复制并保存后，`user_*` 副本正文是 LF（少 84 个 CR），不要再拿 `user_*` 的 sha 与内置源文件比较。v32/bbox/适配短版为 LF。
3. **r867 适配 prompt 是实验性快照，不是推荐默认**：4 份短版逐字来自 `adapters/prompts/*.md`（2026-12-21 13:29 读取）。r867 的 A/B 已给出负面结论（GLM risk 96.77% 漏报 / 2.5% FP；qwen risk 35.48% 漏报 / 62.5% FP；qwen bbox AP50 0.0098；Gemini 未跑）。r868 按任务要求把它们保留为**内置只读参考模板**（id 固定：`risk_glm4v_short` 等），但在名称与 `notes` 中明示「实验性」及 A/B 数字；**默认基线仍为 `risk_v31_default` / `bbox_v3_container`**，不接流水线、不自动判定。r867 原建议“可放 user_templates、勿作默认”，本库未把它们设为默认或激活模板；若后续希望降级为纯用户模板，只需从 `templates[]` 移到 `user_templates[]`（API/模块无需改动）。若 r867 之后更新 prompt 文件，需要同步 config 并重跑 `test_r867_adapter_templates_copy_adapter_prompt_text`。
4. **内置不可改**：没有编辑/删除内置的 API；`reset_builtin` 只是重新从磁盘加载内置定义并保留用户模板（不是从硬编码默认值恢复被手改的 JSON）。要改内置内容 → 复制为 user 副本。若有人手动改坏 JSON 内置段或整库损坏，`load_store` 会报 400，不会静默覆盖。
5. **并发**：单进程内 `RLock` + 原子替换；多进程/多 worker 同时写是 last-write-wins，`.bak` 保留上一次写入前内容。当前本地服务单进程使用，够用；多 worker 部署需文件锁或中心存储。
6. **命名/检索**：重名按大小写/空白不敏感覆盖；按 id 更新才能保留 id 改名；中文名 id 为哈希 `user_tpl-xxxxxxxx`（可读性有限，GUI 用名称展示）。
7. **性能**：每次 GET 读整库（当前 < 40KB，7 内置 + ≤200 用户模板），未做缓存；长文本（每模板 20KB）通过 `?full=1` 一次性返回，当前规模足够。
8. **评测口径**：本报告只描述工程实现；文中 r865 数字（GLM 38.71%/80%、qwen 97.5%、bbox 0.0117、Gemini 0.0279/0.2001 等）是既有探索性横评，不是验收；模板库本身不做准确率声明。

## 8. 文件清单

- 新增：`configs/prompt_templates.json`（7 内置 + `user_templates: []`）
- 新增：`src/prompt_templates.py`
- 新增：`tests/test_prompt_presets_r868.py`（51 tests）
- 修改：`app/server.py`（import；`prompt_templates_file` L1127；4 个路由 L1372–L1480 左右）
- 修改：`ui/index.html`（PT CSS L487 起 + 640px 段；设置页入口 L1175；弹窗 L1303；JS L3188 起；`bindEvents` 中调用 `bindPromptTemplates()`）
- 新增验证：`reports/fusion/qa/prompt_presets_r868_verify.mjs`、`reports/fusion/qa/PRESETS_R868.json`、`reports/fusion/qa/prompt_presets_r868_shots/`（10 张）、本报告
- 关联：`reports/fusion/vlm_bench_r865/adapters/ADAPTERS_r867.md`（r867 最终 A/B；本库 4 份短版取其主臂 prompt 并在 `notes` 中写入其结论）。
- 未 commit；未改真实 `.env` / `configs/llm_config.json` / `versions/` / `memory/` / `reports/sessions/`；未回退/改动 r866 已落地逻辑，r866 的 8 项测试仍通过（含 r866 共 202 passed / 2 skipped）。
- 复现：
  ```powershell
  .venv\Scripts\python.exe -m pytest -q tests\test_prompt_presets_r868.py
  "C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe" reports\fusion\qa\prompt_presets_r868_verify.mjs
  ```
