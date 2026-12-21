# 通知接口（webhook）使用指南 · r885

> 本地优先、无遥测：LabScope 除了调用**你自己配置的模型 API** 之外，唯一可能的外发请求就是本页的 webhook——而且只在你在设置里**主动开启并填写 URL** 后才会发。默认 `notify_enabled=false`、`notify_webhook=""`，所以开箱即用状态下没有任何通知外发，也没有任何遥测上报。

## 1. 配置（默认关闭）

偏好文件：`configs/ux_preferences.json`

```json
{
  "notify_enabled": false,
  "notify_webhook": ""
}
```

| 字段 | 含义 |
|---|---|
| `notify_enabled` | 总开关。**只有显式 `true` 才会发**；`false` / 字符串 / 缺省都不发。 |
| `notify_webhook` | 接收通知的 URL。留空 = 不发（`skipped: webhook_missing`）。必须是 `http://` 或 `https://`。 |

设置页接好之前，可以这样改（在仓库根目录）：

```powershell
.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'src'); import preferences_r885 as p; p.set('notify_webhook', 'https://...你的 webhook...'); p.set('notify_enabled', True)"
```

验证连通性（发一条测试消息）：

```powershell
.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'src'); from preferences_r885 import load; from notifier_r885 import notify; print(notify({'title':'连通性测试','message':'LabScope webhook 测试'}, load()))"
```

成功后应看到 `'ok': True, 'status': 'sent', 'http_status': 200`。关闭时 `status='skipped'`，不会发任何请求。

## 2. 统一接口

```python
from notifier_r885 import notify

result = notify(event, prefs)          # prefs = preferences_r885.load() 的 dict
```

- `event`：`dict`（推荐）或 `str`。常用键：`title`、`message`；其余键会原样带入 generic 信封（`event` 字段），或在微信/钉钉文本里以 JSON 附加。
- `prefs`：偏好 dict（至少含 `notify_enabled`、`notify_webhook`）。
- 可选参数：`timeout=3.0`（秒）、`format="auto" | "generic" | "wecom" | "dingtalk"`。
- **永不抛异常**（网络/HTTP/坏 URL 都吞成返回值），主流程不会因为通知失败而中断。不做自动重试（避免重复告警）。

返回 dict：

| 字段 | 说明 |
|---|---|
| `ok` | 只有真正送达（2xx 且服务商 `errcode==0`）才为 `True`。 |
| `status` | `sent` / `skipped` / `error` |
| `skipped` / `attempted` | 是否跳过 / 是否真的发起了请求 |
| `reason` | `notify_disabled`、`webhook_missing`、`http_error`、`timeout`、`network_error`、`provider_errcode`、`redirect_blocked`、`invalid_webhook_url` 等 |
| `http_status` | HTTP 状态码（没发请求时为 `None`） |
| `error` | 失败时的简短原因；**不含 webhook URL/密钥** |
| `format` / `host` | 实际使用的格式 / 仅主机名（不含 path、query、token） |
| `provider_errcode` / `provider_errmsg` | 微信/钉钉风格响应里的 `errcode`/`errmsg`（若有） |

### 格式自动识别

`format="auto"`（默认）按 webhook 主机名选格式，也可显式覆盖：

| 主机 | 格式 | 发出的 JSON |
|---|---|---|
| `qyapi.weixin.qq.com` | `wecom` | `{"msgtype":"text","text":{"content":"LabScope ..."}}` |
| `oapi.dingtalk.com` / `*.dingtalk.com` | `dingtalk` | `{"msgtype":"text","text":{"content":"LabScope ..."}}` |
| 其他任意 URL | `generic` | 见下方通用信封 |

文本内容 = 标题 + 正文（+ 其余字段的 JSON），自动保证以 `LabScope` 开头，并按 UTF-8 截断到 ≤2000 字节（企业微信 text 上限 2048 字节）。

## 3. 企业微信群机器人

1. 企业微信里打开目标群 → 群设置 → **群机器人** → 添加机器人 → 复制 Webhook 地址，形如  
   `https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxxxxxxx`
2. 把该 URL 填入 `notify_webhook`，设 `notify_enabled=true`（见上）。
3. 我们的 `wecom` 格式直接符合官方 text 消息体：

```json
{"msgtype": "text", "text": {"content": "LabScope 未戴护目镜\n连续 2 帧 ..."}}
```

4. 成功响应是 `{"errcode":0,"errmsg":"ok"}`；若 `errcode != 0`（如 key 失效、频率限制）会作为 `status="error", reason="provider_errcode"` 返回，不抛异常。
5. 机器人限频约 20 条/分钟；本模块不做重试/排队，短时间大量告警请先在应用侧防抖（默认 `alert_debounce_frames=2`）。

## 4. 钉钉群机器人

1. 钉钉群 → 群设置 → 智能群助手 → 添加机器人 → **自定义** → 安全设置选 **自定义关键词**（推荐关键词填 `LabScope`）→ 复制 Webhook，形如  
   `https://oapi.dingtalk.com/robot/send?access_token=xxxxxxxx`
2. 把 URL 填入 `notify_webhook`，设 `notify_enabled=true`。我们发出的 `dingtalk` 文本消息以 `LabScope` 开头，关键词校验可通过：

```json
{"msgtype": "text", "text": {"content": "LabScope 告警\n..."}}
```

3. **不支持「加签」安全模式**：加签需要在 query 里追加 `timestamp` + `sign`（HMAC-SHA256），本模块未实现。请改用**自定义关键词**（`LabScope`），或把 generic 格式接到你自己的中转服务。
4. 成功响应 `{"errcode":0,"errmsg":"ok"}`；非 0 同样会作为 `provider_errcode` 错误返回。

## 5. 邮件网关 / 自建中转（generic 格式）

本模块**不直接发 SMTP 邮件**；要收邮件，请把 webhook 指向一个 HTTP 邮件网关或你自建的中转（serverless / 小脚本），由它把 JSON 转成邮件。generic 请求体：

```json
{
  "schema": "notify-r885-v1",
  "source": "labscope",
  "sent_at": "2026-12-21T18:30:00+08:00",
  "title": "未戴护目镜",
  "text": "连续 2 帧检测到 ppe_missing",
  "event": {
    "title": "未戴护目镜",
    "message": "连续 2 帧检测到 ppe_missing",
    "risk_types": ["ppe_missing"],
    "camera_id": "cam-0",
    "track_id": "t-3"
  }
}
```

- 请求头：`Content-Type: application/json; charset=utf-8`、`User-Agent: LabScope-Notifier/r885`；**不带任何 Authorization**。
- `event` 是调用方传入的原始事件（不可 JSON 序列化的值会转成字符串），可能包含告警描述/风险类型/相机和 track 等；**不要往里塞密钥**。
- 中转只认一个 HTTP POST 地址即可；把邮件主题映射为 `title`、正文映射为 `text` 或格式化的 `event`。

最小中转示意（仅示例、不在本包内；SMTP 凭据请放环境变量，不要写进代码或提交）：

```python
# relay.py - POST http://127.0.0.1:8787/hook  ->  SMTP 邮件
import json, os, smtplib
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, HTTPServer

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        msg = EmailMessage()
        msg["Subject"] = body.get("title", "LabScope 告警")
        msg["From"] = os.environ["SMTP_FROM"]
        msg["To"] = os.environ["SMTP_TO"]
        msg.set_content(body.get("text", "") + "\n\n" + json.dumps(body.get("event", {}), ensure_ascii=False, indent=2))
        with smtplib.SMTP_SSL(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", 465))) as s:
            s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"])
            s.send_message(msg)
        self.send_response(200); self.end_headers(); self.wfile.write(b'{"ok":true}')
    def log_message(self, *a): pass

HTTPServer(("127.0.0.1", 8787), H).serve_forever()
```

然后把 `notify_webhook` 设为 `http://127.0.0.1:8787/hook`。（仅本机监听；如需跨机请自行加鉴权/TLS，别把无鉴权中转裸露公网。）

## 6. 安全提醒（务必读）

- **webhook URL 里带机器人密钥**（`key=` / `access_token=`），等同于密码。`configs/ux_preferences.json` 是仓库文件：**不要把真实 URL 提交到 git**，也不要贴进 issue、报告、截图、聊天记录。
  - 提交前检查 `git diff configs/ux_preferences.json`，确保 `notify_webhook` 为空。
  - 已经被提交/泄露过：立刻到企业微信/钉钉后台**重置/删除机器人**并换新 URL。
  - 也可只在本机临时设置（设置页或 `preferences_r885.set(...)`），不落进版本库。
- 本模块返回结果/错误信息**只带 host**，不带 URL、query、token；不跟随重定向（3xx 返回 `redirect_blocked`，避免 POST 被转到别的来源）；不加额外鉴权头。
- 打开通知即表示你同意把调用方传入的告警事件内容发到所填的第三方服务；不需要就别开。
- 仅本机单人使用：不要把 GUI/中转直接暴露公网。
- 告警阈值（`alert_debounce_frames`、`high_risk_immediate`）与通知开关是两件事：通知关闭时告警仍在界面队列里，只是不外发。

## 7. 常见问题

| 现象 | 原因 / 处理 |
|---|---|
| `status="skipped", reason="notify_disabled"` | `notify_enabled` 不是 `true`。 |
| `status="skipped", reason="webhook_missing"` | `notify_webhook` 为空。 |
| `reason="provider_errcode"` | 机器人拒收：key 错、关键词不匹配（钉钉需含 `LabScope`）、被限频。看 `provider_errmsg`。 |
| `reason="redirect_blocked"` | URL 返回 3xx；本模块不跟随。请填最终地址。 |
| `reason="timeout"` | 3 秒内没响应（`timeout` 可调）；网络不通或对端慢，告警仍留在界面队列。 |
| 钉钉开启「加签」后不通 | 本模块不支持加签；改用自定义关键词 `LabScope` 或 generic 中转。 |
| 想改消息格式/收件人 | generic 格式 + 自建中转（见 §5）；或改 `notifier_r885.build_payload`。 |

## 8. 相关文件

- `src/notifier_r885.py` — `notify(event, prefs)`、`build_payload(event, url="", format=None)`
- `src/preferences_r885.py` — `load/save/get/set`，`notify_enabled` / `notify_webhook` 校验
- `configs/ux_preferences.json` — 默认关闭，`notify_webhook` 为空
- `tests/test_prefs_cost_r885.py` — 本地 mock webhook 测试（不联网）
- `reports/fusion/qa/PREFS_COST_r885.md` — r885 QA 报告（API / 测试 / UI 接法）
