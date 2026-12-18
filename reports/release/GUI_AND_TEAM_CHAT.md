# GUI 截图与团队聊天室插件说明

## 1. 当前 GUI 截图

截图时间：2026-12-18；通过本地 `127.0.0.1:8765` GUI 实际打开并切换页签捕获，未点击“运行分析”，未调用真实模型。

| 截图 | 内容 |
|---|---|
| `images/gui_current_overview.png` | 当前 GUI 首页、真实模型配置状态、策略版本、输入与结果页签 |
| `images/gui_current_inventory.png` | 试剂登记与相容性提醒 |
| `images/gui_current_export.png` | Markdown/JSON 报告导出与示意风险推演入口 |

当前页面显示策略版本 `v0.9-rules-fast`。该版本在 `configs/strategy_current.json` 中仍为 `pending_api_evaluation`、`approved=false`；截图只证明 UI 状态，不证明策略已批准。

## 2. 历史模拟模式截图

`images/legacy/` 复制自项目原有 `docs/images/`：

- `ui_analysis_mock.png`：模拟模式识别结果与证据/不确定性/依据。
- `ui_inventory_mock.png`：试剂登记表与相容性提醒。
- `ui_twin_mock.png`：2D 示意风险推演与报告导出。

这些截图中的策略版本与数据是历史演示状态，截图明确标注“模拟模式”，**不能作为真实识别或验收证据**。风险推演是 2D 运动学示意，不是 Blender、不是物理仿真、不参与风险判定。

## 3. 启动 GUI

```powershell
Set-Location 'D:\XHHinfo\projects\lab-safety-agent-v0.1'
.\.venv\Scripts\python.exe src\main.py serve --host 127.0.0.1 --port 8000
```

浏览器打开 `http://127.0.0.1:8000`。Windows 可双击 `start_gui.bat`。

## 4. DSH 团队聊天室插件

### 4.1 身份与版本

- 包名：`@local/dsh-team-chat`
- 版本：`1.2.0`
- 来源：`D:\XHHinfo\projects\dsh-team-chat`
- Release 内自包含副本：`../../plugins/dsh-team-chat/`
- DSH 版本：`0.3.0-rc.1`
- 当前 profile：`C:\Users\25486\.dsh\profiles\desktop`

自包含副本逐文件复制并核对 SHA256，包含：

- `index.js`：Host 端消息总线、`/api/team-chat`、广播与 `team_chat` 工具。
- `client.js`：右侧栏 UI 与 @ 候选列表。
- `package.json`、`cordis.patch.yml`、`icon.svg`。
- `docs/DETAIL.md`、`locale/zh.json`、`locale/en.json`。
- `test_broadcast.mjs`：广播测试。
- `test_autocomplete.mjs`：@ 候选列表逻辑回归测试。

### 4.2 功能

- DSH 右侧栏“科研团队”页签。
- 成员发布进展、读取最近消息、添加 Agent。
- 支持 `@成员` 高亮；`to` 当前仅用于消息展示标签，**不限制广播范围**。
- 输入 `@` 时弹出微信/QQ 式成员候选列表，支持按名称子串过滤，最多显示 8 个候选。
- 候选可点击选择；键盘支持 `ArrowUp` / `ArrowDown` 移动、`Enter` / `Tab` 确认、`Escape` 关闭。
- 选中后插入 `@成员 ` 并将光标留在成员名后，便于继续输入指令。
- Host 端 `/api/team-chat` 接口需要认证。
- 广播会把消息作为上下文更新发送给各 root agent 的子智能体。
- UI 每 2 秒拉取一次最新状态。

### 4.3 在本项目中的用途

- 接活前先 `team_chat read` 查看任务板与聊天室。
- 认领任务时发送 `[接活]`，写明范围、依赖和重复边界。
- 关键进展、阻塞、验收结论通过聊天室广播，避免只留在私有思考中。
- 本 Release 的 T21 认领与 lead-b 边界确认均通过该插件完成。

### 4.4 存储与限制

- 消息存储：`C:\Users\25486\.dsh\profiles\desktop\team-chat.json`
- 最多保留最近 500 条消息。
- 本地 JSON 文件，不是审计数据库；没有加密、签名或不可篡改保证。
- `test_autocomplete.mjs` 当前为 **20 passed / 0 failed**，`test_broadcast.mjs` PASS；覆盖光标位于 token 中间、中文输入法 Enter、发送竞态、非 ASCII 成员名、名册缩小、按钮 click handler 和空格处理。真实浏览器焦点、触摸、屏幕阅读器与 DSH 宿主 Esc 传播仍未验收。
- 插件 `package.json` 未声明 `engines.dsh`；目前仅验证 DSH `0.3.0-rc.1`，不能据此保证其他 DSH 版本兼容。
- 插件是协作工具，**不是 lab-safety-agent 的运行依赖**。
- 插件源码已复制到项目 `plugins/dsh-team-chat/`，最终 Release 归档会包含该目录，迁移时无需依赖原 `D:\XHHinfo\projects\dsh-team-chat` 路径。
- 插件消息和聊天记录没有复制进本 Release 包。

### 4.5 安全边界

- 不要在聊天室发送 API Key、cookie、token 或密码。
- 聊天室广播是上下文，不是新的权限授权。
- 验收结论以 `reports/team_chat/acceptance_status.md` 和原始证据为准，不以聊天消息替代证据。
