# gui-ai-transparency-r810：GUI「AI 透明」+ 视觉大模型强引导

> 时间：2026-12-21 00:35–01:05（Asia/Shanghai） · 负责人：`gui-ai-transparency-r810`
> 范围：`ui/index.html`、`app/server.py`、新增测试 `tests/test_gui_ai_transparency_r810.py`、本报告及截图目录。**未 commit**。
> 结论：已上线「首屏视觉模型引导卡 + 接入指引对话框 + AI 透明总览对话框 + `GET /api/ai_overview`」；未改 configs / versions / rules，未重启或 POST 活服务。

## 1. 用户在哪里看到（验收路径）

1. 打开 **场景分析** 首屏：页头正下方、值班总览上方出现琥珀色引导卡（桌面完整版，手机紧凑版）：
   - 标题：**「接入带视觉识图能力的大模型，准确率会高很多」**；正文点名 **Kimi K3.1 Pro**、**CommandCode DeepSeek V4.1 Flash**，说明走项目逻辑链路；并明确 **「不接外接模型、只靠内置 YOLO 容易出错」**（漏检 / 误报 / 域差，自训 YOLO11n pilot15 容器 AP50 仅约 0.22）。
   - 状态行实时显示：已配置 → 绿色 **「已检测到：<模型名> ✓」**；未配置 → 琥珀色 **「⚠ 未检测到视觉模型：仅靠内置 YOLO 容易出错」**。
   - 两个按钮：**「查看接入指引 / 配置视觉模型」** → 接入指引对话框；**「AI 透明：能力与边界」** → 总览对话框。
2. **接入指引**（`#aiGuide`）：顶部显示当前检测状态；给出「三步接入」（选服务商与模型 → API Key 填在「模型设置 → API Key」→ 先「测试连接」再「保存设置」）；写明检测规则（已填 API Key 且模型名非空 = 已配置；不显示 Key）；提供 **「预填 Kimi K3.1 Pro」**、**「预填 CommandCode DeepSeek V4.1 Flash」** 两个按钮（只填表单，不保存、不写 Key）；底部可去「模型设置」或「查看 AI 透明总览」。
3. **模型设置** 页：顶部新增视觉模型状态条（当前状态 + 「AI 透明总览」按钮）；服务商预设新增 **Kimi K3.1 Pro（Kimi Code）**、**CommandCode DeepSeek V4.1 Flash** 两项；保存成功后状态与首屏卡自动刷新。
4. **AI 透明 · 能力与边界**（`#aiOverview`，宽对话框，手机全屏宽）：NO-GO 横幅 → 视觉模型当前状态 → 6 个证据分区（数据量、VLM 标框、内置 YOLO、VLM 风险回放、吞吐与延迟、证据链/回滚）→ 已知问题 → 下一步 → 关键报告 → 快照时间与「探索性 / pilot15 / 非验收」脚注；右上/底部可刷新快照、跳转接入指引。

**真实运行态**（`.env` 提供 `SAFETY_LLM_API_KEY` + `SAFETY_LLM_MODEL=glm-4v-flash` + `SAFETY_LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4`）：首屏/设置页显示绿色 **「已检测到：glm-4v-flash ✓」**。
**未配置态**（用空 env 临时起服务模拟）：显示琥珀色告警；不会错误显示默认占位模型 `gpt-4o-mini` 为“已检测到”。

截图（`reports/fusion/resident_optimizer/flow_integration/gui_ai_transparency_r810/`）：

| 场景 | 桌面 1440×1000 | 手机 390×844 |
| --- | --- | --- |
| 已配置 · 首屏 | ![](gui_ai_transparency_r810/configured-desktop-1-first.png) | ![](gui_ai_transparency_r810/configured-mobile-1-first.png) |
| 未配置 · 首屏 | ![](gui_ai_transparency_r810/unconfigured-desktop-1-first.png) | ![](gui_ai_transparency_r810/unconfigured-mobile-1-first.png) |
| 接入指引 | ![](gui_ai_transparency_r810/configured-desktop-2-guide.png) | ![](gui_ai_transparency_r810/configured-mobile-2-guide.png) |
| AI 透明总览 | ![](gui_ai_transparency_r810/configured-desktop-3-overview-top.png) | ![](gui_ai_transparency_r810/configured-mobile-3-overview-top.png) |
| 总览底部 / 报告 | ![](gui_ai_transparency_r810/configured-desktop-4-overview-bottom.png) | ![](gui_ai_transparency_r810/configured-mobile-4-overview-bottom.png) |
| 模型设置状态条 | ![](gui_ai_transparency_r810/configured-desktop-5-settings.png) | — |

DOM 探针原始结果：`gui_ai_transparency_r810/configured-result.json`、`gui_ai_transparency_r810/unconfigured-result.json`（headless Edge，CDP，未联网）。

## 2. 改了什么

| 文件 | 改动 |
| --- | --- |
| `app/server.py` | 上一路已有 `AI_OVERVIEW_STATIC`（+82 行）做事实基线；本轮在 `create_app()` 内新增 `_vision_model_overview()` 与 `GET /api/ai_overview`（约 L469–L525），`Cache-Control: no-store`；更新静态快照：吞吐分区改用 r809 实测，补 r809 漏报归因、下一步与 2 份关键报告（+146 行 / 相对 HEAD，含上一路 +82）。 |
| `ui/index.html` | 首屏引导卡、设置页状态条、provider 选项（commandcode）、`#aiGuide` / `#aiOverview` 两个 `<dialog>`、对应 CSS（含 ≤760/≤640 响应式）、JS 渲染/检测/预填/跨对话框导航（+305/−2 行）。未新增侧栏 `.tab`。 |
| `tests/test_gui_ai_transparency_r810.py` | 新增 6 个测试（209 行）：端点结构/数字口径/报告路径、未配置默认态、配置态检测且不回显 Key、env 检测且不落盘、no-store 与稳定性、GUI 静态骨架与文案/接线/移动端隐藏规则。 |

未改：`configs/`、`versions/`、`rules/`、`.env`、`src/`；未 commit。`state` / `loadSettings` 只做了向后兼容的小改（共享的 `settingsLoadSeq` 防止“预填”被旧请求覆盖）。

## 3. `GET /api/ai_overview` 契约

```jsonc
{
  "ok": true, "exploratory": true, "independent_acceptance": false,
  "snapshot_at": "2026-12-21T00:42:00+08:00", "generated_at": "<动态>",
  "acceptance": {"status": "NO-GO", "label": "NO-GO · 未独立验收", "summary": "..."},
  "sections": [ {"id": "data|vlm-bbox|yolo|vlm-risk|throughput|evidence", "title", "badge", "source", "items":[{"label","value","note"}]} ],
  "known_issues": ["..."], "next_steps": ["..."],
  "key_reports": [{"title","path"}],
  "vision_model": {
    "configured": false, "label": "未检测到视觉模型", "model": "gpt-4o-mini", "configured_model": "",
    "provider": "openai", "base_url": "...", "has_api_key": false, "key_source": "config", "override_env": false,
    "detection": "未填写 API Key。仅靠内置 YOLO 容易漏检、误报并受跨场景域差影响……",
    "recommendations": [{"name":"Kimi K3.1 Pro","provider":"kimicode","base_url":"https://api.kimi.com/coding/v1","model":"k3.1-pro","image_format":"data_uri","note":"..."},
                        {"name":"CommandCode DeepSeek V4.1 Flash","provider":"commandcode","base_url":"https://api.commandcode.ai/provider/v1","model":"deepseek/deepseek-v4.1-flash","image_format":"data_uri","note":"..."}]
  }
}
```

- 只读：复用 `load_llm_settings()` / `public_llm_settings()`（读 `.env`/环境变量 + 本机 `configs/llm_config.json`），**不写文件、不调用模型**。
- 检测口径：`configured = has_api_key 且 model 非空`；`key_source` 区分 `env` / `config`；仅返回 `has_api_key` / 掩码，**不回显 Key**（测试断言原始响应无 secret、无 `********`）。
- 检测到 ≠ 已验证图片输入能力：接口 `detection`、指引与总览都明确要求用户「测试连接 + 用带图样例验证」。
- 真实运行态：`.env` 配置被检测为 `configured=true, label="已检测到：glm-4v-flash ✓", key_source="env"`（provider 仍为默认 `openai`，故指引不再展示 provider，只展示接口地址，避免误标）。

## 4. 总览数字与口径（均标「探索性 / pilot15 / 非验收」）

| 主题 | GUI 展示（结构化字段 `value` + `note`） | 边界 |
| --- | --- | --- |
| 数据量 | **335 图 / 3100 框**；pilot15 15 图 / 94 框；56 张确认 56 图 / 439 容器框 | 训练集不是独立测试集；56 张 GT 为 Kimi AI 框、未经用户确认、非人工金标 |
| VLM 标框 | pilot15：**mAP50 82.44%**，容器 **69.23%**，热源 **95.65%**；56 张独立确认：容器 **AP50 0.3366** | 82.44% 仅在 15 图上、同 pilot 选权重，偏乐观；0.3366 说明 pilot15 结果未站住 |
| 内置 YOLO | 自训 YOLO11n pilot15 容器 **AP50 ≈ 0.22（0.2199）**；现成 COCO YOLO **0.5210**；多现成 YOLO 融合 **0.5665** | 自训训练域 mAP50 0.773 但新域失效；只靠 YOLO 易漏检/误报/受域差影响 |
| VLM 风险回放 | 保守漏报 **12/31 = 38.7%**；阴性自动误报 **18/40 = 45%**；auto/human/none = **12 / 29 / 30**；静默漏报 **9**（gold 阳性） | r799 风险盲评口径；auto 候选 12 条中 9 条 gold 阳性；没有候选 ≠ 没有风险 |
| 吞吐（r809 更新） | Kimi k3.1-pro 8 路：**0.232 请求/s**、平均延迟 17.78s、**28/32 完整 JSON**、可用 JSON 0.203/s；DeepSeek V4.1 Flash 短风险提示 8 路：**2.440 FPS**、平均 2.334s；1 FPS paced 24 帧含尾 **0.943 FPS**、queue p95 0.005s、端到端 p95 3.385s；完整监控链路 **尚未验收** | 均带图 **API 请求吞吐**，不含视频到达/检测器/规则/账本/UI；Kimi 全帧 40 路/留余量 50 路是线性外推不是实测，仅建议低比例复核；r799 0.33 ms/帧是编排估算，不是 FPS |
| 证据链 | 回放 **71/71 条 verify ok**；回滚探针通过、篡改拒绝 | replay_candidate_only 原型，不代表默认生产整链验收 |

r809 新增写入总览（原「待实测」已过期）：吞吐分区改为上表口径；`known_issues` 增加 r809 漏报归因（草案、未重跑）：12 个保守漏报中 10 个为试剂类、7 例把“有标签但小字不可辨”判 no，阴性误报多来自在用器皿/未知液体等过报；`next_steps` 改为按 r809 方案接真实视频/检测器/账本做全链路长测（1 FPS 采样 → 本地门控 → 512/768 JPEG → DeepSeek 8 路异步池 + 有界队列/短缓存/定期全帧审计；Kimi 仅低比例复核）；`key_reports` 增加 `throughput_r809.md`、`risk_miss_analysis_r809.md`。**NO-GO / 未独立验收不变。**

## 5. 验证

### 5.1 自动化测试（最终一次，全部改动完成后）

```
.venv\Scripts\python.exe -m pytest -q tests/test_gui_ai_transparency_r810.py tests/test_gui.py \
  tests/test_gui_a11y.py tests/test_gui_high_risk_ppe_r773.py tests/test_server_api.py \
  tests/test_selfevo_api_r791.py -rs
=> 80 passed, 2 skipped in 16.82s
```

- 2 个 skip 均为 `test_server_api.py:251` 的环境限制：当前 Windows 账号无创建符号链接权限（`WinError 1314`），与本轮改动无关。
- 新增测试 `tests/test_gui_ai_transparency_r810.py`：**6 passed**（单独跑 0.34s）。
- `tests/test_gui_a11y.py`：**3 passed**（含 headless Edge 真实 Tab 8 步、1440/390 无横向溢出、触控热区）。为让既有 a11y 断言继续通过：手机 ≤640 隐藏引导卡标题/长文/数字行，只保留「状态 + 强提示 + 两个按钮」紧凑条；未改导航 tab 数（仍 9 个 `role="tab"`）。

### 5.2 浏览器实测（headless Edge / CDP，临时服务 8791=已配置、8792=空 env 未配置，均只 GET，已停止）

| 检查 | 已配置 | 未配置 |
| --- | --- | --- |
| 首屏状态 | `ai-guide-status ok`，「已检测到：glm-4v-flash ✓」 | `ai-guide-status warn`，「⚠ 未检测到视觉模型」 |
| 1440 文档宽 / 390 文档宽 | 1425 / 390（≤ 视口） | 1425 / 390 |
| 390 下引导卡高 / 「换一组」top | 125.1px / 787.1px（<844，可点） | 同左 |
| 手机总览 `bodyScrollWidth` | **356 = 对话框宽**（修复前 520，报告路径不换行导致） | 356 |
| 对话框宽 | 指引 730 / 总览 1000（桌面）；356（手机） | 同左 |
| 总览内容 | NO-GO、335/3100、0.5665、38.7%、0.232、2.440 FPS、关键报告均在；7 个卡片含摘要、18 个 item、7 条报告 | 同左 |
| JS 异常 | 0 | 0 |

交互实测（已配置桌面）：点「AI 透明」→ 总览 open；总览内「接入视觉模型」→ 总览 close、指引 open；「去模型设置填写」→ 指引 close、切到 `tab-settings`、设置页状态条 `ai-status-panel ok` 且显示「已检测到：glm-4v-flash ✓」、Key 输入框仍为空；点「预填 CommandCode DeepSeek V4.1 Flash」→ 服务商 `commandcode`、base `https://api.commandcode.ai/provider/v1`、模型 `deepseek/deepseek-v4.1-flash`、格式 `data_uri`、焦点落在 `setApiKey`、**未点击保存/测试连接**（没有向后端写配置）。

## 6. 边界、未做与风险

- 未重启、未 POST 活服务；未做真实模型调用（不消耗配额）。临时预览服务（8791/8792）已停止；浏览器只触发了读取接口。启动 `create_app` 时会按既有启动逻辑读取/同步未跟踪运行时库 `reports/events.sqlite3`，未通过任何写 API 修改它。
- 已验证的是结构、文案、布局、状态检测与交互接线；**「接入 VLM 后准确率更高」仍是探索性证据，不是验收结论**。56 张独立确认 0.3366 与 pilot15 82.44% 的差距已在首屏、指引、总览三处同时展示。
- `测试连接` 仅验证 `/chat/completions` 连通并返回 choices，不证明图片输入可用；指引已写明需用带图样例验证。建议后续给设置页加“带图探针”。
- 总览是**只读快照**：`snapshot_at` 手工更新（2026-12-21T00:42:00+08:00），后续新证据需要改 `AI_OVERVIEW_STATIC` 并更新此时间；没有自动从 reports 计算数字，避免评测口径漂移。
- 未新增“AI 透明”独立导航 tab（既有 a11y 测试依赖原导航 Tab 顺序/8 步断言）；入口为首屏卡、设置页状态条、指引/总览互跳。若后续需要常驻导航入口，需同步调整 `tests/test_gui_a11y.py` 的 Tab 序列断言。
- 真实运行态 provider 默认 `openai` 与 `.env` 的 base_url（智谱）不一致是既有配置表现（未改配置）；本轮只避免在指引里显示误导性的 provider。
- r809 为另一位队友的探索性探针，本轮仅转述其报告口径（未复跑）；风险归因 r809 为草案，未重跑。

## 7. 交接 / 下一步

1. 主线可把「视觉模型已配置」检测复用到分析前提醒（目前首屏状态卡已足够；未阻断运行）。
2. 若要求“未配置时强制引导”，可在 `runBtn` 前加一次确认——本轮未做（避免改变既有分析流程与测试）。
3. 建议把 `GET /api/ai_overview` 纳入发布前冒烟；当前仅记录于本报告与新测试。
4. 若后续评测口径更新，只需改 `AI_OVERVIEW_STATIC` 的对应 `value/note/badge/source` 并更新 `snapshot_at`；UI 与测试无需改结构（测试断言的关键数字需同步）。
