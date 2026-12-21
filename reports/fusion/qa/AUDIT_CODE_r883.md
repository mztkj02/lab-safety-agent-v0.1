# 逐行代码审计 · AUDIT_CODE_r883（只读）

- 审计人：`audit-code-r883`（子 agent；**未改任何代码/配置，未 commit**）
- 审计快照：2026-12-21 17:54 +08:00；核心文件 SHA256 前缀见 `AUDIT_CODE_r883.json` 的 `snapshot`
  - 期间其他 agent 仍在改：`src/job_runtime_r882.py`（17:44:45，已在改后复验结论）、`ui/index.html`（17:48:50）。
  - `app/server.py` = `FB3E9B1A4256…`（与 flowgap-audit-r881 快照一致）、`src/llm.py` = `192857F4A630…`、`src/pipeline.py` = `C85ECC422D6D…`。
- 方式：读全文/关键段 + 静态追踪调用点；对可执行结论跑了 8 个测试文件（**221 passed in 44.28s**）和 3 组一次性内存复现（不写仓库）。
- 范围：任务点名的 16 个核心模块 + 直接相关的 `src/agents.py`、`src/events.py`、`src/models.py`、`ui/index.html`。**未**逐行读完所有 100+ 文件；纯离线模块只做了接口级 spot-check（见 §5）。

## 0. 结论摘要

| 级别 | 数量 | 说明 |
|---|---:|---|
| **P0 阻断** | **1** | 视觉模型失败被折叠成「0 findings / 未识别到风险」，不进事件库、不进人审队列，GUI 也不显示 `analysis_errors`（静默漏报路径） |
| **P1 重要** | **4** | ① `report.md` 在 PPE 豁免/coverage 后不重渲染，与 JSON 不一致；② `promote_strategy` 对「缺 dev_metrics」不拦闸门（CLI 可绕过 Web 校验）；③ JobRuntime 精确边界误标 truncated + 成本上限可超一帧；④ 含空格/括号的常见文件名生成的 sample_id 过不了寻址正则，报告/反馈/媒体接口全 404 |
| **P2 建议** | **14** | 自适应并发到 cap 后永不降、静默丢帧、Anthropic 仅设 provider 时默认打到 OpenAI 地址、「待复核」三套口径、settings/test 不走内网直连、Origin:null/IPv6、流探针线程泄漏、ledger 并发断链、自进化无锁并发、视频时间线跨缺口合并等 |
| **P3 nit** | **15** | 死代码/累计状态、不可达默认值、`_box_to_percent` 1.5 启发式、固定 `.tmp` 名、rglob 全盘扫、非原子报告写、uploads 不留痕清理等 |

没有发现：路径穿越/任意文件写/任意文件读的**已可达**入口（上传名、报告寻址、frames、rollback 备份路径都有边界）；密钥在正常响应/错误文案里的回显（抽查的 `public_llm_settings`、settings 保存/测试、gateway、stream `repr` 路径均打码；stream query-token 的边界由 `AUDIT_SECURITY_r883` 负责，本文交叉引用不重复定级）。

---

## 1. P0 阻断

| ID | file:line | 现象 | 为什么是问题 | 建议怎么改 |
|---|---|---|---|---|
| **P0-1** | `src/agents.py:1230-1234,1305-1317`；`src/pipeline.py:211-214,242`；`src/models.py:178,210`；`app/server.py:3411-3418`；`ui/index.html`（无 `analysis_errors` 字样） | 感知调用重试后仍失败 → `PerceptionAgent` 吞成 `trace.error` + 空 findings；pipeline 把错误收进 `analysis_errors` 并写进 JSON，但 `findings=[]` → `event_store.import_report` 直接 `if not rows: return 0`（`src/events.py:278-279`）→ 0 事件、0 人审队列、`pending_review=0`；GUI 从未读取 `analysis_errors`（`rg analysis_errors ui/index.html` = 0 命中），页面照常渲染「未识别到明确风险」 | 安全工具把「模型挂了」显示成「画面没风险」；失败既不在事件库留痕，也不进入任何人审队列，是静默漏报路径。不是崩溃（所以没到 P0 阻断下载），但**安全语义上等价阻断**——flowgap-audit-r881 也独立给出同样 P0 | 当 `analysis_errors` 非空且无有效 findings 时，由 `/api/analyze` 写入一条 `analysis_failed` 事件（或强制 `needs_human_review` 的占位 finding）并给 `pending_review` 计数；`/api/status`/首屏用 `summary.analysis_error_count`（`models.py:178`）显示醒目失败横幅；单测覆盖「API 连续 429/超时 → 事件库有人审项、GUI 有告警」 |

---

## 2. P1 重要

| ID | file:line | 现象 | 为什么是问题 | 建议怎么改 |
|---|---|---|---|---|
| **P1-1** | `app/server.py:3344-3387`（后处理）→ `3399-3410`（只重写 JSON）；`src/pipeline.py:860-866,869-925`（pipeline 已先写 `.md`） | `pipeline.analyze()` 落盘 JSON+MD 后，`/api/analyze` 才做 PPE 豁免（waive `ppe_missing`）和 coverage-gap 标注；之后**只把新 payload 写回 JSON**，MD 仅插入一行「报告 ID」，没有重渲染。`/api/report/<id>?format=md` 返回的是豁免前/标注前的旧结论和旧统计 | 同一份报告两个版本：JSON 里 PPE 已豁免、coverage 标灰，Markdown 仍写「需人工优先复核 / 高风险 / 原始等级」。用户下载 MD 会看到被 JSON 明确豁免的条目；`summary`、`by_status` 也是旧值。这是数据一致性 bug，不是风格问题 | 把 PPE/coverage 后处理下沉到 pipeline（`_save_report` 之前），或在 server 用同一 `payload` 重新调用 `_render_markdown`（`report_pdf_r875` 的 HTML 已从头构建不受影响）；加一个「JSON 与 MD 的 finding 数/状态一致」测试 |
| **P1-2** | `src/self_evolution.py:832-837`；对照 `app/server.py:3798-3805`；CLI 入口 `src/main.py:176-182` | `promote_strategy` 的闸门只拦 `gate.get("accepted") is False`；**draft 没有 `dev_metrics` / `accepted` 为 None 时直接放行**。Web `/api/promote` 在 server 里另行要求 `gate_accepted is True`，但 CLI `python src/main.py promote vX.Y --approved-by 张三` 和任何直接调用都绕过。已用临时目录复现：v0.2 无 dev_metrics → 返回成功、`strategy_current.json` 变 v0.2、change_log active。`tests/test_evolution_gate.py:161-179` 只覆盖 accepted=False，未覆盖缺失 | 文档/注释写「两道强制检查」，实际核心函数只有一条半；课程要求「开发集闸门」被 CLI 绕过。且 `rollback_strategy`（`self_evolution.py:1017-1024`）也复用 `promote_strategy`，语义更依赖「缺失=放行」 | `promote_strategy` 内统一成：`accepted is True` 或（`force=True` 且记录 `gate_override`）；对历史基线 `v0.9-rules-fast` 这类 `dev_metrics=None` 的**回滚目标**走单独白名单（现在 Web 已这么做），不要让「None 即通过」成为全局规则；顺带补「缺 dev_metrics 必拒」单测 |
| **P1-3** | `src/job_runtime_r882.py:1211-1216`（`_feed`）；`smoke`：`run_stream_jobs(..., max_frames=5)` over 5 帧 → `truncated=True, completed=False`；`max_cost_usd=0.05, cost_per_frame=0.02` → 提交 3 帧（$0.06），`cost_limit_hit=True, completed=False` | ① `max_frames` 在**取下一帧之前**比较 `_submitted >= max_frames`：读数正好等于上限时也置 `truncated=True`（5 帧视频 + 默认 120 上限的 120 帧视频同理），`completed=False`；② 成本守卫用 `已提交*单价 >= 上限` 在取下一帧前判断：`max_cost` 会被**多花一帧**（0.05 上限跑出 0.06），而恰好花完预算（5×0.02=0.10）也被标 `cost_limit_hit=True` | 预算护栏多花一帧，直接违反「上限」语义；`truncated` 假阳性会让报表/调用方误以为被截断，且 `completed=False` 阻断「正常完成」分支（`1340-1342`）。新模块尚未接 server，但一旦接上就是运行层默认行为 | 在每个循环里先取 item、判 `StopIteration`；若上轮已到 `max_frames` 才标 truncated。成本在提交前用 `(_submitted + 1) * cost_per_frame > max_cost_usd + eps` 判；恰好等于预算不算超限。补边界单测：帧数==上限、预算==帧数×单价 |
| **P1-4** | `app/server.py:3303-3315`（`safe_name`→`sample_id = Path(safe_name).stem`）vs `app/server.py:4083` / `1032-1037`（`re.fullmatch(r"[\w.-]+")`） | 上传文件名只做 `Path.name` 与后缀白名单，随后 `sample_id = stem` 原样作为报告主键；但所有按 sample_id 的寻址（`_find_report_json`、`/api/report/<sample_id>`、`/api/report/<id>/media`、`/api/feedback`、`/api/yolo/corrections`）都要求 `^[\w.-]+$`。浏览器/手机常见文件名 `IMG_1234 (1).jpg`、`实验 照片 #2.jpg` → `sample_id` 含空格/括号/`#` → 分析成功、`/api/latest` 还能看，但**刷新后按 ID 打开、反馈、框选纠错全部 404**，没有任何提示 | 上传校验与寻址校验不是同一个规则（两套口径）；这不是恶意输入，是日常文件名。用户看到「分析完成」却永远无法复核/纠错，自进化闭环断掉 | `/api/analyze` 落盘前把 `sample_id` 归一成同一白名单（如保留 `\w.-`，空格/括号转 `_`，并限制长度），或让 `_find_report_json` 用与实际目录名一致的校验；同时报告里显式返回 `sample_id` 并测试「带空格/括号/中文的文件名」全链路（analyze→latest→report→feedback） |

---

## 3. P2 建议

| ID | file:line | 现象 | 为什么是问题 | 建议怎么改 |
|---|---|---|---|---|
| **P2-1** | `src/job_runtime_r882.py:626-629`（对照 `647-658` 的 idle 降并发分支） | `AdaptivePolicy.observe` 在 `workers >= cap` 时直接 `return hold reason=cap`，**先于** idle/减并发判断。已复现：cap=4、workers=4、连续 10 轮队列空/in_flight=0 → 始终 `hold cap` | 注释/文档写「线程数可增可减」「2 轮空闲 → −1」，实际一旦加满就永远降不下来；长期监控流会一直占满 16 路并发/连接 | 把 cap 判断移到 increase 分支内（`if action==increase and workers<cap`），让 idle 降并发在 cap 时仍生效；补「cap 后空闲→decrease」单测 |
| **P2-2** | `src/job_runtime_r882.py:1221-1224`；`1407-1425`（`jobs_from_frames`） | `FrameJob.from_any(item)` 抛 `TypeError/KeyError/ValueError` 时只 `continue`，**不计 dropped、不写日志、不进 summary**；`jobs_from_frames` 对没有 `index/frame_no` 的 dict 统一 `frame_no=0`，多个任务同号 → `ReorderBuffer.push` 判 duplicate 丢掉，只剩第一条 | 都是静默丢帧：`frames_total`/`submitted`/`dropped` 解释不了缺口；调用方拿到「0 dropped」却少帧 | `_feed` 记录 `invalid_jobs` 计数与前 3 条原因并写进 summary；`jobs_from_frames` 无显式序号时用 `position + offset` 兜底，不要全 0 |
| **P2-3** | `src/llm.py:39-44,94-103,884,1018-1022`；`ANTHROPIC_DEFAULT_BASE_URL`（`:51`）实际不可达 | `load_llm_settings` 的 `base_url` 默认永远是 `https://api.openai.com/v1`、`model` 默认 `gpt-4o-mini`；`AnthropicVisionLLM.__init__` 用 `base_url or settings["base_url"] or ANTHROPIC_DEFAULT_BASE_URL` → 只要用户**只设** `SAFETY_LLM_PROVIDER=anthropic`（+ Key），会拿 `x-api-key` 打到 `api.openai.com/v1/messages`、模型 `gpt-4o-mini` → 404。注释却说「Anthropic 兼容代理…只能靠 SAFETY_LLM_PROVIDER 指明协议」 | 文档/注释承诺的「只写 provider」路径是坏的；`ANTHROPIC_DEFAULT_BASE_URL` 成死默认。测试（`test_anthropic_support_r873.py`）每个 case 都显式传了 base_url，未覆盖 | `is_anthropic_endpoint(provider, base_url)` 为真且 base_url 仍等于 OpenAI 默认值时，改用 `ANTHROPIC_DEFAULT_BASE_URL`；model 同理给 Anthropic 默认（或直接报「请填模型名」）；补「只设 provider + key」单测 |
| **P2-4** | `app/server.py:1503`（`/api/settings/test`）；对照 `src/llm.py:768-774,934-940,214-222` | 测试连接直接 `urllib.request.urlopen`，**没用 `_no_proxy_opener`**：对内网网关（如 `agi.tongji.edu.cn`，注释点名）走系统代理会 403「当前网络环境不支持」，而真正分析时客户端会绕过代理成功；测试连接还硬编码 `timeout=15`（客户端默认 120，可被 `SAFETY_LLM_TIMEOUT` 覆盖） | 「测试连接通过才敢用」的按钮给出与主链相反的结论；慢模型/代理慢时假失败。另有 `SAFETY_LLM_DIRECT_HOSTS` 在测试路径完全不生效 | 测试连接共用 `_no_proxy_opener(url)`（把该 helper 提为公共函数），timeout 取 `SAFETY_LLM_TIMEOUT`/默认 120 或至少 30；补「内网 host 测试连接绕代理」测试 |
| **P2-5** | `app/server.py:1260-1264` | `guard_local_host`：`origin_host = urlparse(origin).hostname if origin else ""` → `Origin: null`（sandboxed iframe / data: / file: 页面）时 `origin_host=""`，`(origin_host and ...)` 为 False → **放行**；另 `host = request.host.split(":")[0]` 对 `[::1]:8000` 得到 `"["` → 即使 `allowed_hosts` 含 `::1` 也 403 | 本地单用户工具 + 默认绑 127.0.0.1，风险不高；但写接口（`/api/promote`、`/api/rollback`、`/api/fusion_sources PATCH`、`/api/feedback`）无鉴权，任意页面可用 sandboxed iframe 盲打 Origin:null 触发写操作；IPv6 localhost 不可用。`AUDIT_SECURITY_r883` 也报了 Origin:null | `Origin` 头存在时要求其 host 必须 ∈ allowed_hosts（`null`/空一律拒）；Host 用 `urllib.parse.urlsplit("//"+request.host).hostname` 解析；补 `Origin: null` 与 `[::1]` 两个测试 |
| **P2-6** | `app/server.py:3439`；`src/events.py:375-376`；`src/human_review_loop.py:208-224` | 「待复核」三套口径：① `/api/events` 的 `queue_count` = SQL `reviewer='' AND status NOT IN (rejected,resolved)`（所有未复核 finding，含已 confirmed 的规则结论）；② `/api/events/review-queue` = `HumanReviewLoop.list_pending`：在①基础上再按 `_reasons` 过滤（需 `needs_human_review`/低置信/abstain 等），且只跳过「confirmed 且已复核」；③ `summary.pending_review` = Python 重写的①。实测逻辑推演：一条 `status=pending`、reviewer 已填、只做过 `note` 的事件 → SQL `queue_count` 不算、`list_pending` **仍算**（`:219-221` 只对 confirmed 特殊处理）；一条已 confirmed、无 reviewer、无 reason 的规则 finding → ①③ 算、② 不算 | 同一页面两个「待复核」数字对不上；`pending_review` 的 r864 注释声称「与队列一致」，只与①一致，与真正的人审列表接口②不一致。用户无法判断该复核哪几条 | 定一个口径（建议②=真正动作列表），让 `queue_count` 直接 `len(list_pending)` 或 SQL 增加同样条件；`_pending_review_count` 复用同一函数；`note` 后的 reviewer 语义在 SQL 与 Python 里统一（note 是否应把事件移出待复核）；加一致性测试（同库断言 `queue_count == len(review-queue)`） |
| **P2-7** | `src/report_pdf_r875.py:882-883`（对照 `:643` 已算出的 `pending_review`、`:1344`、`:1352-1353`） | PDF 首页「待人工复核」卡用的是 `counts["needs_review"]`（= `summary.needs_human_review`，单项 flag 语义），而 `_summary_counts` 专门算出的 `pending_review` 从未被使用；`_meta_from_report` 的摘要文字也用 `needs_review` | 与 r864 明确统一的 `pending_review` 口径相反：一个样本 2 条 uncertain（flag=0/1）时 GUI 显示 2、PDF 显示 1。同一个词两个数 | 卡片改用 `counts["pending_review"]`（标签写清「待复核（队列）」），`needs_review` 若要保留就改叫「需优先人工复核」；索引摘要同改；对比 `/api/analyze` 与 `report.pdf` 的同一样本测试 |
| **P2-8** | `app/server.py:764-787`（`_pending_review_count`）vs `src/events.py:254-261,278-279,305-329` | Python 计数按 finding 逐条数；EventStore 用 `finding_id` 或内容签名生成 `event_id`，同 report 内**同签名的两条 finding 合成一条事件**（`ON CONFLICT`）；且 `import_report` 落库时**不写 `finding.reviewer`**，而 `_pending_review_count` 会跳过带 reviewer 的 finding。极端样例：同报告两条 `risk_type/location` 相同的无 bbox 规则 finding（`_finding_identity` 相同）→ `pending_review=2`，`queue_count=1` | 报告里 `summary.pending_review` 与 `/api/events` 队列数存在可构造的偏差；属于 r864「统一口径」的遗漏边界 | `_pending_review_count` 复用 EventStore 的 `_finding_identity` 去重（或直接把 pending 计数改为导入后回查 DB 的 `list_events(review_queue=True, limit=...)` 的 `count`）；导入时把 reviewer 也作为身份依据；补「同签名两条」单测 |
| **P2-9** | `src/stream_ingest_r876.py:635-652`（`_with_deadline`），被 `probe`（:835）与 `grab_frames`（:945）调用 | cv2 的 open/read 可能不遵守 timeout；超时后函数直接返回 `(False,None,None)`，**守护线程继续跑**，其中打开的 `VideoCapture` 没有任何路径 release（`read_one` 的 finally 只在函数内返回时执行）；反复「测试连接」不可达的流会累积阻塞线程 + 摄像头句柄 | 长期运行的探测/监控进程会线程/FD 泄漏；调用方以为超时已结束，底层还在连 | 超时后给 capture 设标记，让线程在 `read()` 返回时检查并 release（或在 `_open_capture` 成功后登记到可关闭表）；`probe` 做 in-flight 去重（同一 URL 同时只探一次）；测试用「永远阻塞的假 capture」断言 release 被调用 |
| **P2-10** | `src/stream_ingest_r876.py:220-224`（`_mask_text`）、`:725`、`:888`；`mask_url` 的 query 打码在 `:207-216`；另 `StreamSource.path` 含 query（`:408`）→ `to_dict()["path"]` | `_mask_text` 只匹配 `scheme://user:pass@` 形式，**不打码 query 里的 `?token=…`**；`_ffprobe_media` 把明文 URL 作为 argv 传入并把 stderr 经 `_mask_text` 写进 `error`/`notes`；`probe` 把 `ffprobe` 错误拼进 `notes` 返回。`AUDIT_SECURITY_r883` 已动态复现（ffprobe 404 时 query token 出现在 notes） | 流地址的 token/password 出现在 API/CLI 输出与日志，且被进程列表可见（argv）。本地工具，风险中等 | `_mask_text` 对文本里出现的 URL 再走一遍 `mask_url`（覆盖 query 键）；`to_dict()["path"]` 用 `mask_url` 后的 path/去掉 query；ffprobe 用 `-i` 传脱敏不可能（需要真 URL）→ 至少把 stderr 里 URL 全量过 `mask_url` 再外露；argv 的暴露在文档里声明 |
| **P2-11** | `src/model_dispatcher_r880.py:569-598`（`append_ledger`） | 写台账是「读最后一行 hash → 拼新行 → `open('a')` 写」，**无锁/无 CAS**。而 `JobRuntime` 的 `AdaptivePool` 是多线程并发调用 `analyze_fn`（`build_dispatcher_analyze_fn` 正是为它准备的，`job_runtime_r882.py:1430`）——两个 worker 同时 `dispatch_vision` 且 `ledger_path` 非空时，会读到同一个 `prev_hash`，两条记录同父 → `verify_ledger` 在第二条就报 `prev_hash 与上一条不接` | 台账的「防篡改/断链可验」承诺在它最自然的并发用法下失效（当前 server 未接 dispatcher，ledger 默认 None；属潜在 P2） | 用模块级/文件级锁（`threading.Lock` + 文件锁 `msvcrt.locking`/`fcntl`）包住整段读改写；或改为单写线程队列；`verify_ledger` 失败时能定位到并发而非篡改；补 8 线程并发 append 测试 |
| **P2-12** | `src/self_evolution.py:153-158`（cases 读改写）、`:679-684`（`next_version`→写）、`:783-784`（草案写）；`app/server.py:3709-3726`；`src/human_review_loop.py:386-392` | `record_feedback` 是「`_load_cases` → append → `_save_cases`（直接 `write_text` 无 tmp/锁）」；`propose_strategy_version` 是「`next_version()` → 写 `strategy_vX.Y.json`」。Flask 默认 threaded，两个并发 `/api/feedback`（或复核自动建草案）会：丢 case（后写覆盖先写）、或算出同一个 `new_version` 互相覆盖草案文件。`record_review_case` 同样无锁 | 自进化案例/草案是审计证据，丢失后不可恢复；并发双击/批量复核即可触发（虽然单用户概率低） | 自进化写路径加模块级 `RLock`（跨进程再考虑锁文件），cases 用「同目录 tmp + `os.replace`」；`next_version` 在锁内「分配+占位写」；或用一个 `evolution_lock` 包住 server 的两个入口 |
| **P2-13** | `src/video_analyzer_r876.py:477-519`（`build_timeline`）；`:211-231`（丢帧只 `continue`/`break`） | `build_timeline` 只按**列表相邻**判断「连续帧」：`failed` 帧会断开事件（对的），但 `sample_frames` 在 `imwrite` 失败时 `continue`、seek 读失败时 `break`，这些帧根本不出现在 `frames` 里；于是 1s 与 3s 两帧（2s 帧丢了）会被当成相邻合并成 `1s→3s count=2 covered_s=3s` 的连续风险 | 与模块自己写的「没看清的那一秒不能拼成风险持续」（`:480-482`）相矛盾；丢帧是静默的（`expected_frames` 与 `sampled_frames` 的差只在 meta 里，没有 `missing` 列表） | `build_timeline` 同时比较 `t` 与前帧 `t+step`（容差 0.25*step），不连续就强制关闭所有 open event；`sample_frames` 记录 `dropped_frames` 原因/序号并在 meta 暴露；补「t=1,3 两帧同风险→两个事件」单测 |
| **P2-14** | `app/server.py:3411-3414`；`ui/index.html`（无 `event_error`）；`app/server.py:1236`（仅启动 `sync_reports`） | `/api/analyze` 写报告成功但 `event_store.import_report` 抛错时，只把 `event_error` 塞进**本次响应**（没回写 JSON、没日志），UI 不读 `event_error`；报告已落盘但不在事件库/人审队列，且 `sync_reports` 只在 `create_app` 启动时跑一次，运行期不会自愈（除非重启） | 一次 SQLite 锁/磁盘抖动会让刚出的风险条目从复核台消失，用户无感；重启才补 | `event_error` 也写进报告 JSON 并在 UI 显示 + logger.exception；导入失败时安排一次延迟重试（或每个 `/api/events` 前增量 `sync_reports`）；把「报告已生成但未入库」作为状态暴露 |

---

## 4. P3 nit / 死代码 / 边界

| ID | file:line | 现象 | 为什么是问题 | 建议 |
|---|---|---|---|---|
| **P3-1** | `src/llm.py:1025-1031`、`:996-1008` | `get_llm` 用 `except Exception` 把**任何**构造异常都静默退成 `MockLLM`（不记日志、不暴露原因）；`describe_backend` 只看 `has_key` 判 `mode=api`。当前唯一常见构造异常是缺 Key（此时两者一致），但 e.g. `base_url` 为空/`anthropic_messages_url` 抛错时会出现「status 说 api、实际 Mock」 | 排障时以为在用真模型；report.mode 仍是 mock 所以不冒充真实结论（这点没问题） | `get_llm` 记录/返回 `fallback_reason`（`video_analyzer._resolve_llm` 已有好范例），`describe_backend` 复用同一判定 |
| **P3-2** | `src/pipeline.py:399-402,485,506` | `self.rule_counts` / `ppe_zoom_hits` / `goggles_veto` 只在 `self` 上累加，从不 reset、也不被读——Pool 复用同一 `SafetyAnalysisPipeline` 实例 → 跨样本累计 | 死状态，误导后续维护者以为有统计；无功能影响 | 删掉，或放进本次 report（并在 `analyze()` 开头重置） |
| **P3-3** | `src/pipeline.py:747-758` | `_temporal_fuse` 以 `(risk_type, location, rule_id)` 为 key 聚合：同一帧同一位置两条同类型 finding（如两处洒漏、不同 evidence/bbox）会被合并成一条，取最高 confidence 那条的 evidence，其余丢失 | 可能少报实例；视频跨帧按类型合并是设计目标，但**同帧不同实例**不该合并（且 key 不含 track/instance/bbox） | key 在单帧内带 `instance_id`/`bbox`；跨帧再按类型/位置聚合并保留全部实例 |
| **P3-4** | `src/report_pdf_r875.py:519-525` | `_box_to_percent` 用 `max(abs(v)) <= 1.5` 猜「归一化坐标」：像素框在小图或位于左上角（如 `[0,0,1,1]` px、图 896px）会被当成 0–1 归一化 → 画成 100% 全图框 | 极端样例的框叠错；常见框值 >1.5 不受影响 | 优先用 `bbox_norm_xyxy`/显式标记；无标记时仅在 `all(0<=v<=1)` 且至少一个 >0 时按归一化；并校验像素框 ≤ size |
| **P3-5** | `src/report_pdf_r875.py:380-425` | `resolve_report_image` 接受报告里任意绝对路径（`input_path`/`source_image`/`finding.source_image`），不限制在 uploads/项目内，然后 base64 嵌进 HTML/PDF | 伪造/被改过的 report JSON 可让 PDF 生成器读取本机任意图片文件并带出；纯本地 CLI、需能改报告文件，风险低 | 复用 server 的 `_resolve_report_image_source` 边界（uploads + report 的 frames）；CLI 显式 `--allow-any-path` 才放开 |
| **P3-6** | `src/report_pdf_r875.py:1167-1171,1123-1126` | `generate_pdf` 先 `pdf_path.unlink()` 再启动 Edge；打印失败/超时会把旧 PDF 删掉；`_stamp_page_numbers` 的临时名 `stem+".stamped.pdf"` 固定，并发出同一文件会撞 | 失败丢旧交付物；并发同路径竞态 | 写到同目录唯一 `.tmp.pdf`，成功后再 `os.replace`；失败保留旧文件 |
| **P3-7** | `src/stream_ingest_r876.py:195-196` | `mask_url` 在 `parts.netloc` 为空时 `return raw`：`rtsp:user:pass@host`（缺 `//`）或畸形地址会原样回显；调用处 `describe_stream` 的 `ValueError` 会把它带出 | 安全审计已提「畸形 URL ValueError 回明显明文密码」；修 `_mask_text` 时一并修 | 无 netloc 时做兜底正则打码 `:...@`，或直接返回 `***`（`mask_url` 的 docstring 本来就承诺「解析失败返回 ***」） |
| **P3-8** | `app/server.py:1285,3664,3777,3820,3894`（及 `3531/3602` 之外未校验 dict 的） | `data = request.get_json(silent=True) or {}` 后直接 `data.get(...)`：body 为非空 JSON 数组/字符串时 → `AttributeError` → 500（不是 400）；`api_twin` 同理 | 输入健壮性小问题，客户端 bug 会被当服务器错 | 统一 `if not isinstance(data, dict): return 400`（部分端点已这么做） |
| **P3-9** | `app/server.py:4108-4117`（`_find_report_json` 的 rglob 回退）、`:4018`（`api_latest` 每次 rglob） | report_id 传了但精确目录不存在时，会 `sessions_dir.rglob("*_report.json")` 全量读+解析每个 JSON；`/api/latest` 每次请求也全盘 rglob。`reports/sessions` 目前仅 6 份，量大了是 O(N) 同步阻塞 | 性能债 | 维护一份 report_id→path 索引（或 SQLite 索引），`/api/latest` 用事件库/缓存最近 mtime |
| **P3-10** | `src/continuous_learning.py:130-132`；`src/model_gateway.py:196-198`；`src/bbox_fusion.py:1052-1054` | 三处都用**固定 `.tmp` 名** + `os.replace` 且调用侧无锁（`CorrectionStore` 每次请求 new 实例；`save_registry`/`add_user_model` 也可能被并发调用）。并发写会互相覆盖 `.tmp` 或 `FileNotFoundError` | 低并发本地场景少见；`add_user_model` 在 server 内有 `fusion_lock`，但 CLI/其他调用没有 | tmp 名带 `pid+thread+uuid`；读改写加锁 |
| **P3-11** | `src/human_review_loop.py:307-312`（`_next_ledger_index`）、`src/shadow_evidence_store.py:80,105-114` | `_next_ledger_index()` 在锁外读 `len(ledger)` 预测本条镜像的 index，并把它写给 shadow queue 的 `ledger_index`；并发 review 时预测会偏。`ShadowEvidenceStore._lock` 是**实例级**，跨实例/跨进程无效；`load_ledger(recover_tail=True)`（verify 默认）会**改写** ledger 尾行 | 概率低；但一旦偏，`rollback_to` 按 `_ledger_head_index` 回卷 queue 会多删/少删 | shadow queue 的状态事件改为「先 append 拿真实 index，再回填」；`_read_lines` 的 recover 模式不要被只读 verify 默认使用（或加文件锁） |
| **P3-12** | `src/job_runtime_r882.py:1077,1262-1266`；`:945-961,1104-1110` | `self._emitted` 保存全部 `FrameResult`（无上限），长时间监控流内存线性涨；`stop()` 在 worker 线程（如 `on_progress` 内）调用时，`AdaptivePool.close()` 会 `thread.join()` 当前线程 → `RuntimeError: cannot join current thread`（抛出后被 `_worker` 的 `except Exception: pass` 吞掉，`_pool._closed` 已置位但线程清理不完整） | 持续流场景的内存/收尾健壮性 | 长流只留滑窗 + 计数，或提供 `retain_frames=False`；`close()` 跳过 `threading.current_thread()` |
| **P3-13** | `src/video_analyzer_r876.py:40,153-160`；`src/stream_ingest_r876.py:897-900,1012` | `video_analyzer` 默认 `out_dir = runs/video_r876/<视频stem>`，每次 `cleanup` 先删同目录旧帧 → 同名不同视频/并发分析互相清帧；`stream_ingest` 默认目录只精确到**秒**，同一秒两次 `grab_frames` 共用目录且 `prefix_001…` 同名覆盖 | 并发/重名时引用帧被删或串帧 | 目录带内容 hash/随机后缀；`cleanup` 只清本轮前缀；默认用 `mkdtemp` |
| **P3-14** | `src/pipeline.py:860-866`（`_save_report`） | JSON/MD 直接 `write_text` 非原子；`/api/latest`、`sync_reports` 可能读到半个 JSON（被 `except JSONDecodeError` 静默跳过）；随后 server 重写 JSON 才原子 | 刚生成瞬间的读窗口；概率低 | JSON 用 tmp+replace；MD 也原子写 |
| **P3-15** | `app/server.py:3302-3309,3329-3333` | 先 `upload.save(saved)` 再交 pool；`PoolTimeout/Capacity` 返回 503 或后续异常时，`reports/uploads/<stamp>/<file>` 留在盘上；uploads 无清理策略（`cleanup_reports.py` 只看 reports?） | 64MB 上限下反复失败上传会把盘吃满；且孤儿文件无引用 | 拒单/异常时删本次 `upload_dir`；或排队成功后再落盘；定时清理无引用 uploads |

---

## 5. 做对了什么（防止误报）

- **密钥不回显（主路径）**：`public_llm_settings` 只给 `api_key: "********"`／`has_api_key`（`src/llm.py:106-123`）；`/api/settings` 保存时「留空/掩码沿用的旧 Key 只能留在同一 base_url，绝不把 env Key 写进 config」（`app/server.py:1393-1412`）；测试连接在异常文案里 `replace(settings["api_key"], "********")`（`:1524-1525`）；gateway 有 `_scrub_gateway_secrets` 全字段递归擦除（`:1162-1177,3200`）并在 `model_gateway._get_models` 只返回「HTTP 码/异常类型」不返回 URL/头/响应体；`stream_ingest` 的 `StreamSource.__repr__/__str__/to_dict` 打码、`_mask_text` 兜底（其 query-token 缺口见 P2-10，已在安全审计复现）。
- **路径安全**：`safe_sample_id` + `_find_report_json` 拒绝 `/`、`..`、`*`、`?`，`/twin`、`/api/report/.../media` 都过它；报告原图强制 `is_relative_to(reports/uploads)` 且限图片后缀（`server.py:1067-1083`）；视频帧要求是 `report_dir/frames` 直接子文件（`:1086-1102`）；`/api/fusion_sources/rollback` 校验备份路径在 `configs/` 内（`:2725-2729`）；静态走 `send_from_directory`；prompt 模板 id 正则 `^(?:user_)?[A-Za-z0-9][A-Za-z0-9._-]{0,79}$`（`prompt_templates.py:47,143`）。
- **上传边界**：64MB `MAX_CONTENT_LENGTH`（`server.py:1228`）+ 413 处理；后缀白名单 `IMAGE_SUFFIXES|VIDEO_SUFFIXES`；`Path(upload.filename).name` 去目录。`sample_id` 字符集问题见 P1-4，但不是路径穿越。
- **Anthropic 协议实现**（`src/llm.py:361-523,855-993`）：端点幂等规范（`/v1`/已带 `/messages`）、`x-api-key`+`anthropic-version`、`max_tokens` 必填、`system` 顶层、content block 数组、BMP/TIFF→JPEG、响应 `content[].text` 拼接、`stop_reason` 提示、401/403 立刻失败、429/529 重试、404 给出可操作提示、**只在成功时计数**。`/api/settings/test` 与客户端共用 `build_anthropic_payload`/`anthropic_headers`/`anthropic_messages_url`，没有两套协议（`:1481-1511`）。测试覆盖 24 个 Anthropic 用例且全过。
- **重试/超时**：`RETRYABLE_STATUS` 含 408/409/425/429/5xx/529；`_retry_after_seconds` 上限 120s；退避带抖动；400 在 OpenAI 路径降级去 `response_format` 重发；不重试 400/404/401/403（除非 403 是内网代理「网络环境」明确提示）；错误体按 UTF-8→GB18030→UTF-16 解码。
- **人审写回事务性**：`submit()`/`undo()` `BEGIN IMMEDIATE`，undo 只允许**最新一条**（`human_review_loop.py:685-720`），before/after 全列快照恢复；`resolve()` 也补 `human_review_actions`；post-commit 的 case/draft/shadow-queue 失败被「显式回报」而非隐藏（`:576-611,723-768`）。
- **哈希链**：`append_mirror_record` 幂等（同 record_hash 判重）、`verify_ledger` 逐条验 prev+hash 并交叉校验 live event 行摘要、action 覆盖、undo 关联、case/draft 存在与 digest（`shadow_evidence_store.py:352-641`）；`rollback_to` 对**已断链的 ledger 拒绝截断**（EA-01）、备份唯一；audit 链独立可验。
- **并发基础**：`EventStore` 每操作独立 SQLite 连接（`events.py:146-168`），避免 Flask 多线程共享连接；`PipelinePool` 有全局/项目并发上限与超时（`server.py:1240-1246`）；`prompt_templates` 全程模块级 `RLock` + 同目录唯一 tmp + fsync + `.bak`（`prompt_templates.py:239-265,459-474`）；`_sync_settings_user_model` + G5 编辑都在 `fusion_lock` 内。
- **mock 不冒充真实**：`MockLLM` 输出带 `simulated`/`_MOCK_DISCLAIMER`；`AnalysisReport.mode = self.llm.mode`，MD 明确写「模拟模式（不可作为真实识别结论）」；video_analyzer 帧状态 `simulated`；`a`. `llm.get_llm` 的静默回退见 P3-1，但报告仍标 mock。
- **报告 HTML 转义**：`report_pdf_r875._esc`（`html.escape(quote=True)`）逐字段使用；`image_uri` 来自 base64 data URI；`border-color` 来自固定 severity 色表；唯一 `_boundary_html` 只对**静态常量**做 `**→<b>`（`:1013-1016`）。抽查的 UI 模板 `innerHTML` 6 处插值均包 `esc()`（`ui/index.html:1813,2151,2298,2303,2315,3790,4348`）。
- **其它**：`_SameOriginRedirectHandler` 阻断跨源重定向（`model_gateway.py:241-249`，注：urllib 302 的另一条转发路径见安全审计）；`_box_to_percent` 有 NaN/Inf 防护（`:512-513`）；`iou`/`compute_ap50` 逻辑核对正确（贪心匹配、all-point 插值、按置信排序）；`workers_from_bench` 公式与 doc 一致（9.9→15、1→2）；`sample_frames` 用 `ceil(usable*fps-1e-9)` 避免了 24s/1fps 的 off-by-one（`video_analyzer_r876.py:162-168`），与 JobRuntime 的错误正相反；`normalize_frame_payload` 白名单过滤 + gap/unknown 显式记账；`job_runtime.ReorderBuffer` 的重复/缺口/stale/window 逻辑自洽（新增 `_seen` 防已发射序号回流）；`prompt_templates` 逻辑与注释一致（内置只读、同名覆盖、副本顺延、上限）。
- **测试**：本次跑 `tests/test_anthropic_support_r873.py`、`test_dispatcher_r880.py`、`test_job_runtime_r882.py`、`test_stream_ingest_r876.py`、`test_video_analyzer_r876.py`、`test_report_pdf_r875.py`、`test_ops_r875.py`、`test_ux_frontdoor_r877.py` → **221 passed in 44.28s**（说明：新模块的 own-tests 全绿，但不覆盖上述 P1-2/P1-3/P1-4/P0-1 的边界）。

---

## 6. 逐文件结论（任务点名文件）

| 文件 | 结论 | 发现 |
|---|---|---|
| `src/llm.py` | **基本正确**。Anthropic 两协议、重试/超时/错误分类实现扎实；`__new__` 透明切换在 `isinstance` 路径有规避（dispatcher 已处理）。 | P2-3（Anthropic provider-only 默认 OpenAI URL）、P3-1（get_llm 吞异常→Mock）、P3-7（stream 归属另一文件） |
| `src/pipeline.py` | 主链逻辑完整；失败被收进 `analysis_errors` 但不下沉人审（P0）。 | P0-1、P1-1（MD 由它先写、server 后改）、P3-2 死状态、P3-3 时间融合合并、P3-14 非原子写 |
| `app/server.py` | 路径/密钥/上传边界大体到位；`_find_report_json` 严但和上传端不一致。 | P0-1（不形成事件）、P1-1、P1-4、P2-4/5/6/8/14、P3-8/9/15 |
| `src/human_review_loop.py` | 事务/latest-only undo/幂等桥接做得好；`list_pending` 与 SQL 口径不同。 | P2-6、P3-11、P2-12（自动草案并发） |
| `src/self_evolution.py` | 版本/规则快照/撤回设计完整；**闸门在核心函数漏 None**，写路径无锁。 | P1-2、P2-12、P3 级：`rollback_strategy` 先 `_restore_rules_snapshot` 再 `promote_strategy` 校验，后者抛错时会留下已改的规则库（`:1017-1024`） |
| `src/shadow_evidence_store.py` | 哈希链/幂等/回卷/绑定校验最扎实的一块；未见可绕过校验的 bug。 | P3-11（实例级锁 + recover 读改写）；`/api/review-loop/feedback` 每次会顺带 verify 全链（性能随记录增长） |
| `src/bbox_fusion.py` | WBF/Union-NMS/IoU/AP50 数学核对无明显错；权重/标签/expand 参数一致。 | P3-10（固定 tmp）；`_normalise_entry` 用 `bool(entry.get("enabled", True))`，config 若写字符串 `"false"` 会被当启用（P3 小）；未发现 P1 |
| `src/model_gateway.py` | key 只读 env、同源重定向、detail 不泄 URL/头；`route` 排序与文档一致。 | P3-10（save_registry 固定 tmp）；`_models_url` 对带 query 的 baseURL 直接拼 `/models` 会错（`:263-275`，P3，未见于配置） |
| `src/model_dispatcher_r880.py` | 错误分类/降级/台账设计好，`dispatch_vision` 永不抛；**尚未接 server**（全库仅 tests 导入）。 | P2-11（并发 ledger 断链）；`build_backends_from_registry` 用 `is_anthropic_endpoint(None, base_url)` 忽略 entry 的 `provider`（registry 无该字段时可接受） |
| `src/job_runtime_r882.py` | ReorderBuffer 设计正确、自适应策略公式有依据；边界与状态机有实锤 bug。 | P1-3（实测）、P2-1（实测）、P2-2、P3-12；`_feed` 背压/停止逻辑无死锁；`build_dispatcher_analyze_fn` 的 `payload.get("predicted_risk_types")` 若是字符串会被 `list()` 拆成字符（P3，模型 JSON 一般不如此） |
| `src/video_analyzer_r876.py` | 采样 `ceil` 边界正确、单帧失败隔离、mock 标记正确、线程池顺序还原正确。 | P2-13（跨缺失帧合并）、P3-13（默认目录冲突/清旧帧）；未接 server（仅 CLI/tests） |
| `src/stream_ingest_r876.py` | 协议识别/厂商模板/URL 打码主体完整；`_with_deadline` 超时泄漏与 query-token 打码缺口。 | P2-9、P2-10、P3-7、P3-13；未接 server |
| `src/report_pdf_r875.py` | HTML 转义、bbox/百分比、分页盖章、记录索引都稳；口径与路径边界有缺口。 | P2-7（待复核数）、P3-4/5/6；未接 server（仅 CLI/tests） |
| `src/prompt_templates.py` | **本批最干净**：锁、原子写、备份、校验、id 正则、内置只读都到位，未发现真问题。 | 无（唯一注意：`_LOCK` 仅进程内，多进程 CLI 并发写仍可能覆盖） |
| `src/mainpath_orchestrator_r788.py` | 离线纯 replay（`_safe`/时间戳/候选分级）；接口级 spot-check 无阻断问题；**未接主链**。 | 无 P0/P1；注意 `route priority` 是文档约定、非实测 |
| `src/risk_judge_mainpath.py` | 纯函数、无 I/O；CORE7/GAP 分流、spill/packaging/reagent 规则与 docstring 一致；spot-check 未见错。 | 无 P0/P1；**未接主链** |

---

## 7. 最值得马上修的 5 条

1. **P0-1｜失败必须进人审**：`analysis_errors` 非空且无 findings → 写一条 `analysis_failed` 事件/占位 finding 并让 GUI 显示 `summary.analysis_error_count`。现在「模型挂了」=「未识别到明确风险」，且不在复核队列。
2. **P1-2｜闸门收口**：`promote_strategy` 必须要求 `accepted is True`（`force=True` 才豁免并留痕），把 CLI/直接调用堵死；`v0.9-rules-fast` 用单独白名单处理，不要用「None 即通过」。
3. **P1-1｜报告双版本**：PPE 豁免/coverage 后重新渲染 `.md`（或把后处理移进 pipeline），否则下载的 Markdown 仍在报已豁免的 `ppe_missing`。
4. **P1-3｜JobRuntime 边界**：`max_frames` 达到上限不标 truncated；成本上限用「下一帧是否超预算」判，别多花一帧/别把恰好用完标超限（已复现 5 帧→truncated、$0.05→$0.06）。
5. **P1-4｜sample_id 归一**：上传端允许的文件名（空格、括号、`#`）必须能过 `_find_report_json` 的 `[\w.-]+`；否则 `IMG_1234 (1).jpg` 这类日常文件名分析完就再也打不开/不能反馈。

---

### 方法与限制

- 只读：未修改源码、配置、数据；只在 `reports/fusion/qa/` 新增本报告与同名 JSON。
- 可执行验证：`job_runtime_r882` 的 3 个边界（截断/成本/降并发）在**当前**文件（17:44 版）上复现；`self_evolution.promote_strategy` 缺 `dev_metrics` 放行用临时目录复现（仓库外）。
- 无法/未验证：`api/settings/test` 的内网代理差异、`Origin: null`、stream query-token 泄漏是依据代码路径的静态结论（其中 query-token 由 `AUDIT_SECURITY_r883` 动态复现）；P0-1 的「GUI 不显示」是 grep 结果（`ui/index.html` 无 `analysis_errors`/`analysis_error_count`），非浏览器实测。
- 未逐行：`src/agents.py`（2239 行）只读了感知错误/复核错误/仲裁关键段；`shadow_evidence_store.verify_review_bindings` 只读核对了主路径；`bbox_fusion` 数学段逐行但未跑数值对拍；纯离线的 `mainpath_orchestrator_r788`/`risk_judge_mainpath` 只做接口级检查。
- 并发编辑：`job_runtime_r882.py` 与 `ui/index.html` 在我审计期间被其他 agent 更新；本报告行号以 17:54 快照为准（hash 见 JSON）。
