# 模型接入说明（r873，2026-12-21）

> 面向**第一次给这个系统接模型的人**。照着做即可，不需要读源码。
> 一句话：系统本身**不含任何 API Key**；你把自己能用的模型接口填进来，它就能从「模拟模式」变成真实识别。
> 相关：`docs/模型接入说明.md`（2026-10 的旧版，只讲 OpenAI 兼容）、`reports/fusion/SOFTWARE_README_r855.md`（装与跑）。

---

## 0. 先看清三种接法

| 方式 | 需要什么 | 费用 | 数据去哪 | 适合谁 |
| --- | --- | --- | --- | --- |
| **A. 用自己的云端 API Key** | 一个带视觉（能看图）的模型 Key | 看平台（有免费额度） | 只发到**你填的 base_url** | 想要最好识别效果、答辩现场要跑真图 |
| **B. 本地接口（Ollama / LM Studio / vLLM / llama.cpp）** | 本机装好推理服务 + 一个视觉模型 | 免费（吃自己显卡） | **不出本机** | 数据不能外传 / 没网 / 想零成本演示 |
| **C. 项目内本地小模型（bbox 多路融合源）** | 仓库自带权重（`models/`、`weights/`） | 免费 | 不出本机 | 想做检测框融合，不依赖云端 |

三种可以**同时用**：A 或 B 当「分析主力 VLM」，C 当「bbox 融合源」。
两种协议都支持：**OpenAI 兼容**（`/chat/completions`）与 **Anthropic Messages**（`/v1/messages`）。

> **本项目不随包提供任何 API Key。** 所有 Key 都由你自己申请、只存在你本机。
> Key 的存放/回显/出网边界见第 4 节，请务必读完。

---

## 1. 方式 A：用你自己的 API Key

### 1.1 GUI 五步（推荐）

1. 启动服务：`.venv\Scripts\python.exe src\main.py serve --port 8000`，浏览器开 `http://127.0.0.1:8000`。
2. 左侧进 **「模型设置」**，在 **「服务商预设」** 里选一个：
   - `OpenAI`、`智谱 GLM`、`Kimi K3.1 Pro（Kimi Code）`、`CommandCode DeepSeek V4.1 Flash`、
     **`Anthropic Claude（Anthropic 兼容）`**、`自定义 OpenAI 兼容接口`。
   选预设会自动填 `base_url` / 模型名 / 图片格式，**只填表单，不写配置**。
3. 填 **API Key**（密码框，输入后不回显；保存后再打开页面只显示 `********`）。
4. 点 **「测试连接」**：这一步会真的发一次极小请求（`max_tokens: 1`）验证地址/模型/Key 三者是否都对。
   - OpenAI 兼容 → `POST {base_url}/chat/completions`，`Authorization: Bearer <key>`
   - Anthropic → `POST {base_url}/v1/messages`，`x-api-key: <key>` + `anthropic-version: 2023-06-01`
5. 点 **「保存设置」**。默认**环境变量优先**；只有勾选 **「允许此页配置覆盖环境变量」** 后，页面保存的配置才真正接管分析。
   保存后页面顶部会显示「已检测到：`<模型名>` ✓」。

> 测试通过只代表**接口连通**；是否真能看图，请用一张带图样例跑一次分析（「场景分析 → 试用样例」）。

### 1.2 各平台怎么填

| 平台 | 服务商预设 | `base_url` | 模型名示例 | 图片格式 | 备注 |
| --- | --- | --- | --- | --- | --- |
| OpenAI | `OpenAI` | `https://api.openai.com/v1` | `gpt-4o-mini` | `data_uri` | 大陆需代理 |
| Anthropic Claude | `Anthropic Claude` | `https://api.anthropic.com/v1` | `claude-sonnet-4-5` | 忽略 | 走 Messages 协议；大陆需代理 |
| 智谱 GLM | `智谱 GLM` | `https://open.bigmodel.cn/api/paas/v4` | `glm-4v-flash` | `base64` | 有免费额度，国内直连 |
| Kimi Code | `Kimi K3.1 Pro` | `https://api.kimi.com/coding/v1` | `k3.1-pro` | `data_uri` | 全帧带图较慢 |
| CommandCode | `CommandCode DeepSeek` | `https://api.commandcode.ai/provider/v1` | `deepseek/deepseek-v4.1-flash` | `data_uri` | 短提示更快 |
| 阿里云百炼（Qwen） | `自定义` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen3-vl-flash` / `qwen-vl-max` | `data_uri` | 额度有期限 |
| DeepSeek 官方 | `自定义` | `https://api.deepseek.com/v1` | 按控制台视觉模型名填写 | `data_uri` | 需该 key 有视觉权限 |

**任何 OpenAI 兼容服务都能接**：只要它实现了 `/chat/completions` 且支持 `image_url`/裸 base64 图片。
填错 `image_format` 是常见 400 来源：OpenAI/多数平台用 `data_uri`，智谱一类只吃裸 `base64`。

**Anthropic 兼容代理**：如果用的是转发 Anthropic Messages 协议的代理，把「服务商预设」选 **Anthropic Claude**、
`base_url` 填代理根（例如 `https://your-proxy.example/anthropic/v1`），程序会自动补 `/messages`；
已经写全 `/messages` 的也照原样使用。

### 1.3 用 `.env` / 环境变量（不想开 GUI 时）

在**项目根目录**建 `.env`（已在 `.gitignore`，不会进 git）：

```ini
# 通用（OpenAI 兼容，或任何 Anthropic 兼容代理）
SAFETY_LLM_PROVIDER=openai                 # 走 Anthropic Messages 时写 anthropic
SAFETY_LLM_API_KEY=你的Key
SAFETY_LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4
SAFETY_LLM_MODEL=glm-4v-flash
SAFETY_LLM_IMAGE_FORMAT=base64             # data_uri 或 base64（Anthropic 协议忽略此项）

# 可选
SAFETY_LLM_TIMEOUT=120                     # 单次请求超时（秒）
SAFETY_LLM_MAX_TOKENS=2048                 # 正文 token 上限；Anthropic 必填，默认 2048
SAFETY_LLM_TEMPERATURE=0                   # 默认 0，同图重跑结论更稳
SAFETY_LLM_RATE_LIMIT_RETRIES=6            # 429 额外重试次数
SAFETY_LLM_DIRECT_HOSTS=agi.tongji.edu.cn  # 内网网关：强制直连，别走系统代理
```

Anthropic 官方直连示例（Keys 与 `SAFETY_LLM_PROVIDER` 二选一即可，域名含 `anthropic.com` 时自动走 Messages 协议）：

```ini
SAFETY_LLM_API_KEY=sk-ant-...
SAFETY_LLM_BASE_URL=https://api.anthropic.com/v1
SAFETY_LLM_MODEL=claude-sonnet-4-5
```

生效优先级：**环境变量 > `.env` > `configs/llm_config.json`（GUI 保存的）**；
勾选「允许此页配置覆盖环境变量」并保存后，配置文件反过来优先。

验证：

```powershell
.venv\Scripts\python.exe src\main.py status        # 应显示 模型模式：api
.venv\Scripts\python.exe scripts\probe_llm.py data\synth\synth_ppe_missing_01.jpg
.venv\Scripts\python.exe scripts\check_env.py      # 启动前自检（已会读 .env，不打印 Key）
```

> `check_env.py` 与 `status` 使用同一套优先级；早前版本「不读 `.env`」的问题已修（r873 起文档同步更正）。

---

## 2. 方式 B：本地接口（免费，数据不出本机）

### 2.1 起一个本地视觉模型

**Ollama**（最省事）：

```powershell
ollama pull qwen2.5vl:3b          # 小显存够用；效果一般（见第 5 节）
ollama pull qwen3-vl:8b           # 显存 ≥ 8–12GB 再上，效果好一些
ollama serve                       # 默认 http://127.0.0.1:11434
```

**LM Studio**（图形界面，开 Local Server，端口 1234）、**vLLM**（`--port 8000`）、**llama.cpp**
（`llama-server --port 8080`）同理：它们都提供 **OpenAI 兼容** 的 `/v1/chat/completions`。

### 2.2 接到系统里

1. **必须先放行本机/私网地址**（否则保存设置会被拒）：
   默认禁止 `localhost` / 私网 IP，避免误配把 Key 发到内网。要接本地服务就设：

   ```powershell
   $env:SAFETY_ALLOW_PRIVATE_LLM = "1"     # 当前窗口有效；写进 .env 也行
   ```

2. 在「模型设置」选 **`自定义 OpenAI 兼容接口`**，填：
   - `base_url`：Ollama → `http://127.0.0.1:11434/v1`；LM Studio → `http://127.0.0.1:1234/v1`；
     vLLM → `http://127.0.0.1:8000/v1`；llama.cpp → `http://127.0.0.1:8080/v1`
   - `模型名称`：`ollama` 里 `ollama list` 看到的名字，如 `qwen2.5vl:3b`
   - `API Key`：本地服务通常不校验，**随便填一个非空值**（如 `local`）即可，程序不接受空 Key
   - `图片格式`：`data_uri`
3. 「测试连接」→「保存设置」。本地接口也可以写 `.env`，省去每次开 GUI。

> **GUI 的「模型网关 / 本地发现」** 会探测常用端口（Ollama 11434 / LM Studio 1234 / vLLM 8000 / llama.cpp 8080），
> 但它**只发 `GET /models` 做健康检查**，不调推理、不烧额度；发现结果只展示，**不会自动注册或接管路由**。
> 真要当主力，仍按上面第 2 步手工填一次。

### 2.3 本地模型当「分析主力」还是「融合源」

- **当分析主力（推荐先这样）**：按 2.2 填进「模型设置」并保存 = 主链路的视觉模型。
  好处：免费、数据不出本机；代价：小模型识图能力弱，风险结论更依赖人工复核。
- **当 bbox 融合源**：本地端点要先登记到 `configs/fusion_sources.json → user_models[]` 或
  `configs/model_registry.json`（`kind: api`，`capabilities` 含 `bbox`），才会进多路融合。
  当前版本**不会自动入路由**，需要手工登记；新源默认「未实测、权重 0.30」。

---

## 3. 方式 C：项目内本地小模型（bbox 多路融合源）

仓库自带/可选的本地检测源，用于**检测框（bbox）多路融合**，不是风险判定的最终裁判：

| 来源 | 权重位置 | 说明 |
| --- | --- | --- |
| YOLO 集成（COCO 现成模型） | `weights/coco_yolo_ens/` | **pilot15** 容器 AP50 约 **0.5665**（TP 58/71，探索性）；不是 56 张口径 |
| 自训 YOLO（实验室物品 / 化学器材） | `models/lab_items_yolo.pt`、`models/heinsight_chemical.pt` | 缺失时自动跳过本地 YOLO，只留 VLM |
| OWLv2（开放词表） | `reports/fusion/resident_optimizer/openvocab/...` | 零样本，补 VLM 漏框 |
| GroundingDINO / Florence-2 | 同上目录 | 开放词表补充源 |
| 用户的 VLM bbox（方式 A/B 的模型） | 运行时预测 | 保存设置后自动登记为「我的模型」，默认未实测 |

查看与在线调权重：「模型设置 → 识别准确率 / 融合来源」。缺失权重时页面会明确提示「本地权重缺失，已跳过本地 YOLO（仅 VLM）」。
这些数字都是**内部探索性**，不是验收结论；具体证据见 `reports/fusion/` 下各轮报告。

---

## 4. Key 与隐私边界（务必读）

- **本项目不随包提供任何 API Key**，仓库里也没有可用 Key。你要用自己的。
- **Key 只存在你本机**，两个位置二选一：
  - GUI 保存 → `configs/llm_config.json`（已在 `.gitignore`；写入时尽力设为仅本人可读，Windows 下权限语义有限）
  - `.env`（已在 `.gitignore`）或环境变量
- **页面不回显 Key**：设置接口只返回 `has_api_key` 与掩码 `********`；测试连接/保存的错误信息里也会把 Key 替换掉。
- **Key 不进日志、不进报告**：报告里只有「模型名 / 调用次数 / 模式（api|mock）」，没有 Key；`scripts/probe_*.py` 等调试脚本也不打印 Key。
- **请求只发给你填的 `base_url`**：系统没有内置上报/遥测/二次转发；换平台就是改 `base_url`。
- **换接口地址必须重新输入 Key**（安全守卫）：留空或 `********` 时不会把旧 Key 发到新端点，也不会把环境变量里的 Key 复制进配置文件。
- **本地接口（方式 B/C）数据不出本机**；云端模型（方式 A）意味着**你上传的图片会发给该服务商**，涉密/涉隐私素材请用本地接口或脱敏后再跑。
- **不要**把 `.env`、`configs/llm_config.json` 发到群里/提交仓库；组内每人各自配一份 Key（免费额度并发很低，共用容易互相 429）。

---

## 5. 更强的视觉模型能做得更好（如实说明）

**r895 口径校订（先看这段）**：对外 bbox 主口径是 **GT v2（852 container，AI 共识 GT、非 gold、非验收）**——含 Kimi 最佳融合 **.3984**（TP 446/852，preds 1424，in-sample 诊断）；旧 GT 439 的 **.4674** 只是**旧尺**，不可与 GT v2 直接比较。**+3px 外扩在旧 GT 下 .4852 → GT v2 .3032（TP 446→341，−9.52pp），不应启用。** oracle：旧 GT 8 源并集 74.26%（326/439，旧尺）；**GT v2 6 方法并集覆盖 66.08%（563/852）**——这是覆盖上限，不是 AP。整体仍 **NO-GO**（完成度自评 62%）。

同一套代码、同一套提示词，只换视觉模型，56 张图的容器 bbox AP50 差异极大（**r865 横评：统一 prompt、旧 GT 439 尺、in-sample，探索性、非验收**；下表旧尺分数**不能与 GT v2 .3984 直接并列**）：

| 模型 | 容器 AP50 | TP/GT | 备注 |
| --- | --- | --- | --- |
| Kimi Code `k3.1-pro` | **0.4044** | 220/439 | 统一 prompt 最强单模型；云端，全帧带图 mean 88.75s/请求（56/56 严格 JSON，墙钟 2609s，r865） |
| Qwen3.8-Omni（CC 视觉专用） | 0.3049 | 179/439 | r872 横评 |
| nemotron-3.5-super-vl（CC 视觉专用） | 0.2391 | 147/439 | r872 横评 |
| DS-vision（CC 视觉专用） | 0.2202 | 124/439 | r872 横评 |
| DeepSeek `latest`（统一 prompt 单次） | 0.1628 | 102/439 | preds 493；r865 统一 prompt（写像素措辞，模型实际按 0–1000 回答） |
| DeepSeek `latest` + 显式 0–1000 归一化措辞 | **0.2360** | 132/439 | preds 780；另一套 prompt（r871 grid），不可与上一行混比 |
| DeepSeek `fast`（统一 prompt 单次） | 0.1712 | 114/439 | 与 latest 差 +0.0084，统计上分不开 |
| DeepSeek 旧 v3（4-pass 多裁） | 0.3366 | 180/439 | **不是单次调用基线**，不可与上表单次结果直接比 |
| 本地 `qwen3-vl:8b`（Ollama） | **0.0782**（GT v2）/ 0.1486（旧 GT） | 115/852 | **56/56 已跑完（r895）**：GT v2 主口径 AP50 **0.0782**（TP 115/852，preds 368，recall 13.50%、precision 31.25%，32/56 有 TP；clean52 .2316、dense4 .0042）；旧 GT 439 对照 .1486（TP112）；12 张子集 .3032 不可混比。**不建议投入** |
| 本地 `qwen2.5vl:3b`（Ollama） | **0.0117** | 13/439 | 基本不可用（探针另测；v3.1 长 prompt 还受 4096 ctx 限制） |
| 智谱 `glm-4v-flash` | 0.0000 | 0/439 | **TP 0/439、44 个框、解析 44.64%**（25/56 有有效框，r878）；风险侧漏报 38.7% / 阴性自动 FP 80%（r865）；bbox 不可用 |
| Kimi 56 张最佳融合（旧 GT 439；r837） | **0.4674**（旧尺） | 255/439 | r837 配方：v3 .45 + yoloWBF .40 + owl .10 + kimi 1.00（WBF avg / iou .38 / CN），同一批 56 张上调参；**旧尺、已过时** |
| 同一预测用 GT v2 852 框重评 | **0.3984**（主口径） | 446/852 | in-sample 诊断、AI 共识 GT、非验收；preds 1424 |
| 最佳 +3px（旧 .4852） | **0.3032**（GT v2） | 341/852 | 旧 GT 红利，**不应启用** |

结论（必须原样讲，不要美化）：

1. **模型能力差异是主要矛盾**：换更强的视觉模型，识别/定位会明显变好；但**即使最好的单模型也只有 0.40 左右的 AP50**，
   远达不到「独立检测 mAP@50 ≥ 90%」的硬线，所以系统整体仍是 **NO-GO**、必须人工复核。
2. **本地小模型（qwen2.5vl:3b / qwen3-vl:8b）只能当免费演示或辅助**。**大的本地视觉模型（千问 72B 级等）我们只作参考、不内置、不下载**——
   显存/权重/许可证都不适合随包分发，也不在本项目验收范围内。
3. **如果你本机有更好的识图 AI（更强的 VLM、内部视觉服务、专用检测器），接上后系统会更好**：
   走方式 A/B 填进「模型设置」即可当主力；或在「融合来源」里登记成额外的 bbox 源。我们只保证接线与协议正确，
   具体精度取决于你接入的模型，请自行用你的数据复测并如实记录。

---

## 6. 常见问题

| 现象 | 原因 / 处理 |
| --- | --- |
| 页面显示「模拟模式」/ `status` 是 `mock` | 没有生效的 API Key。检查：GUI 是否保存、是否勾选「覆盖环境变量」、`.env` 是否在**项目根目录**、是否重开过终端 |
| `连接失败：请先填写 API Key` | Key 为空或是掩码 `********` 且没有可继承的旧 Key。重新粘贴一次 Key |
| `更换接口地址时必须重新输入 API Key` | 安全守卫：换 `base_url` 不能沿用旧 Key（防止 Key 被发到未授权端点）。重填 Key 即可 |
| `连接失败（HTTP 401/403）` | Key 错/过期/无该模型权限；也可能本机代理把内网网关请求转发到了公网出口 |
| 连续 `429` | 免费模型并发/频率限制。脚本自带指数退避 + `Retry-After`；把批量脚本 `--sleep` 调大，或隔几分钟再跑 |
| Anthropic 返回 `529` / `overloaded_error` | 服务过载，程序会退避重试；仍失败就稍后再试 |
| 401 但 Key 明明是对的（校内网关） | 网关只允许内网直连：关系统代理，或设 `SAFETY_LLM_DIRECT_HOSTS=agi.tongji.edu.cn` |
| `400` 且提示图片格式不支持 | 切 `图片格式`（`data_uri` ↔ `base64`）；Anthropic 只收 JPEG/PNG/GIF/WEBP（BMP/TIFF 会自动转 JPEG，需装 Pillow） |
| Anthropic `404` | `base_url` 填错：官方应是 `https://api.anthropic.com/v1`（程序自动补 `/messages`）；自建代理需确认按 Messages 协议转发 |
| Anthropic 返回「没有文本内容」 | `max_tokens` 太小被截断，设 `SAFETY_LLM_MAX_TOKENS=4096`；也可能触发内容过滤 |
| 保存本地地址被拒（私网/localhost） | 设 `SAFETY_ALLOW_PRIVATE_LLM=1` 后再保存/测试 |
| 请求超时 | 大图/带视频帧时变慢。设 `SAFETY_LLM_TIMEOUT=180`，或降低帧数 |
| 坐标怎么对 | 约定 **0–1000 归一化**整数坐标（x 0→1000、y 0→1000，左上为原点），不是像素。提示词里已写明；换模型时别改这个约定 |
| 保存后分析还是旧模型 | 确认是否被环境变量覆盖（页面会显示「Key 来源」）；改了配置后新的分析请求会用新 pipeline（缓存键已含配置摘要） |

---

## 7. 一页速查

```text
想最快跑通：GUI → 模型设置 → 选预设（智谱免费 / 你自己的 Key）→ 填 Key → 测试连接 → 保存
想数据不出本机：设 SAFETY_ALLOW_PRIVATE_LLM=1 → base_url 填 http://127.0.0.1:11434/v1 → 模型 qwen3-vl:8b
想用 Claude：预设 Anthropic Claude → https://api.anthropic.com/v1 → claude-sonnet-4-5 → 填 x-api-key
想换更强的模型：改 base_url + 模型名 + Key（三步），其余代码不动
想自检：python src/main.py status / scripts/probe_llm.py 一张图 / scripts/check_env.py
```

> 记住两条底线：**Key 永远只在你本机**；**任何模型输出都必须人工复核**，未识别到风险 ≠ 安全。
