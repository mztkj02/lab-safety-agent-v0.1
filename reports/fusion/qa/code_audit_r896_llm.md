# r896 独立代码审计 · LLM / DispatcherLLM / 提示词模板

- 审计：`audit-llm`（只读代码；未改 app/src/ui/tests，未联网调模型，未 commit，未删数据）
- 快照：2026-12-21 22:11 +08:00
  - `src/llm.py` 1063 行，SHA256 `97931b6bd89128cb94e29308ce3b52c2cae966f143023263119a3faa7f3f3a14`
  - `src/dispatcher_llm_r884.py` 832 行，SHA256 `308978772ba80fc284107bf80d2a379fab7fcb84aff8e415b346d6067fb1e0a5`
  - `src/prompt_templates.py` 596 行，SHA256 `ab3b383f3a25e8430c9a11663be0d51c0b56610076a38389eae2246b3a5a853f`
- 范围：三份目标文件 **2491/2491 行已用 read 按行号顺序通读，无未读行**。只读查看了 `model_dispatcher_r880.py`、`pipeline.py`、`runtime.py`、`agents.py`、`app/server.py`、`ui/index.html` 与相关测试作调用链确认；这些辅助文件未全量覆盖。
- 方法：静态逐行 + 临时只读探针 `D:\XHHinfo\tmp\audit_r896_llm_probe.py`（假 key、回环端口、仅 tmp 落盘）。**没有发任何真实模型请求**，也未跑全量 pytest；以下 12 条动态/探针确认，2 条为纯静态确认。

## 0. 总表

- **共 14 条：P0 0 / P1 5 / P2 9**
- 分类：BUG 8 / SECURITY 3 / DESIGN 2 / MISSING 1
- 旧审计：`r883 仍存在` 6 条；新发现 8 条
- 最重 3 条：**LLM-01**（复用 Pipeline 后 routing/usage 全量累积，报告与花费台账串历史）、**LLM-03**（`local_only` 被常见多图轮绕过）、**LLM-02**（多个 JSON 围栏块时取错对象）。

| ID | 等级 | 分类 | 标题 | file:line | r883 |
|---|---|---|---|---|---:|---|
| LLM-01 | P1 | BUG | 同一 Pipeline 复用后 routing/usage 全量累积，历史调用混入本次报告并重复记账 | `src/dispatcher_llm_r884.py:464-570` | 新 |
| LLM-02 | P1 | BUG | `extract_json` 有多个围栏块时返回第一个而非文档承诺的最后一个 | `src/llm.py:325-343` | 新 |
| LLM-03 | P1 | SECURITY | 多图直连绕过 `local_only` 隐私策略，仍用 settings 的云端模型 | `src/dispatcher_llm_r884.py:644-698` | 新 |
| LLM-04 | P1 | DESIGN | 非法 `SAFETY_MODEL_DISPATCH_POLICY` 静默回退 `auto`（云端优先） | `src/dispatcher_llm_r884.py:116-118,442` | 新 |
| LLM-05 | P2 | SECURITY | `complete_json` / 多图直连不擦除异常中的密钥，且 `llm.py` 错文仍原样回显 | `src/dispatcher_llm_r884.py:678,684,755`；`src/llm.py:789-790,955-956` | r883 仍存在 |
| LLM-06 | P2 | SECURITY | 跨源 302 重定向仍把 `x-api-key` / `Authorization` 转发给新 host | `src/llm.py:225-233,779-785,945-951` | r883 仍存在 |
| LLM-07 | P2 | BUG | 失败/解析失败尝试的 token usage 丢失，花费只记成功的那次 | `src/dispatcher_llm_r884.py:583-590,733-748` | 新 |
| LLM-08 | P2 | BUG | `build_vision_llm(settings=...)` 只看传入 settings 选协议，构造时却重读全局配置 | `src/llm.py:1022-1033` | 新 |
| LLM-09 | P2 | BUG | 显式 `provider="anthropic"` 无 base_url 时仍拼到 `api.openai.com/v1/messages`；位置参数还不触发协议切换 | `src/llm.py:677-691,892-897,1029-1033` | r883 仍存在（残留） |
| LLM-10 | P2 | BUG | `get_llm` 的 dispatcher 构造异常直接回 Mock，注释承诺的旧直连兜底未执行 | `src/llm.py:1047-1063` | r883 仍存在 |
| PT-01 | P1 | DESIGN | 新建同名用户模板静默覆盖旧模板，UI 仍只提示“已保存” | `src/prompt_templates.py:383-407`；`ui/index.html:4057-4067` | 新 |
| PT-02 | P2 | BUG | 容错读取跳过坏条目，下一次任意保存会把它从磁盘静默删除 | `src/prompt_templates.py:157-172,224-229,459-471` | 新 |
| PT-03 | P2 | BUG | 模板写入锁仅进程内 RLock，跨进程读改写会丢更新 | `src/prompt_templates.py:46,239-258,459-471` | r883 仍存在（备注） |
| PT-04 | P2 | MISSING | 用户模板保存/复制后永远不进入分析流水线，模板库是孤岛 | `src/prompt_templates.py:11-13`；`app/server.py:1818-1820` | r883 仍存在（已知边界） |

---

## 1. 详情

### LLM-01 · P1 · BUG — 同一 Pipeline 复用后 routing/usage 全量累积

- **file:line**：`src/dispatcher_llm_r884.py:464-474,504-538,541-570`；影响点 `src/pipeline.py:225-241`；复用依据 `src/runtime.py:101-176`。
- **旧审计**：新（r883 未提）。
- **证据原文**：
  ```python
  # dispatcher_llm_r884.py
        with self._lock:
            calls = [dict(c) for c in self.routing_logs]
  ...
            "calls": len(calls),
  ...
            "usage": {**self._usage_totals, "calls_with_usage": len(self.usage_log),
                      "calls": len(calls)},
            "usage_log": [dict(u) for u in self.usage_log],
  ...
        with self._lock:
            self.routing_logs.append(log)          # _record：只追加，无按次游标/重置
  ...
        with self._lock:
            self.usage_log.append(entry)          # _record_usage：同上
  ```
  ```python
  # pipeline.py:230,241 —— 调用次数特意用差值，dispatch 却用了全量
  "dispatch": (self.llm.routing_summary() if hasattr(self.llm, "routing_summary") else None),
  ...
  model_calls=int(getattr(self.llm, "calls", 0)) - calls_before,
  ```
  ```python
  # runtime.py:101-102（节选）
  class PipelinePool:
      """按项目、策略、构造参数和生效 LLM 配置缓存 Pipeline 的线程安全运行池。"""
  ```
- **触发条件**：默认 `PipelinePool` 复用同一个 `SafetyAnalysisPipeline`（同一个 `DispatcherLLM`）连续分析第 2、3… 张图片；或单次分析内多轮工具调用后再次分析。
- **影响**：第二份报告的 `config.dispatch` 仍含前一张的 `routing_log`、`calls`、`failed_calls`、`fallback_used` 与 `usage_log`。`app/server.py:4567-4643` 把整个 `usage_log` 逐条写入 `reports/cost_ledger_r885.jsonl`，因此历史 token 被重复记账，`est_cost_usd` 与报告调用数虚高；`failed_calls` 永不复位时，后续成功报告仍显示 `ok:false / fallback:human_review`，严重误导排障。
- **最小复现**：临时探针同一 `DispatcherLLM` 连续两次单图成功，每次 10/5 token：第 1 次 `calls=1 total=15`；第 2 次 `calls=2 usage_log=2 total=45`，而非本次 1 次/15 token。
- **修法**：给 `routing_summary` 增 `since` 游标（`routing_logs`/`usage_log` 起始索引 + 已记 usage 总量）并在 `pipeline.analyze()` 开始取快照、组装报告时只输出本次增量；累积统计可另留 `lifetime`。或每轮分析开始显式 `begin_run()` 重置本次状态（保留 lifetime 计数）。
- **测试建议**：同一 `PipelinePool`（或同一 DispatcherLLM 假后端）连续分析两次，断言第二份 `dispatch.calls`、`usage_log` 长度、token 合计只含第二次；连续三次后 post 到 cost tracker 只增加当前 usage；前次有 fallback、本次首候选成功时 `dispatch.ok is True` 且 `fallback_used is False`。
- **信心**：确认（动态复现）。

### LLM-02 · P1 · BUG — `extract_json` 多围栏块取第一个而非最后一个

- **file:line**：`src/llm.py:325-343`（docstring `329-330`，实现 `335-337`）。
- **旧审计**：新。
- **证据原文**：
  ```python
  # 329-330 文档承诺
  另外，当我们自己拼的提示词里也带有 JSON 示例时（模拟模式需要回读提示词），
  真正的载荷通常在最末尾，所以候选顺序是：围栏块（取最后一个）→ 整段文本 → 配平对象（倒序）。
  # 335-337 实现按正序收集，并未反转
  candidates: List[str] = [m.group(1) for m in JSON_BLOCK_RE.finditer(text)]
  candidates.append(text)
  candidates.extend(reversed(_balanced_objects(text)))
  ```
- **触发条件**：模型回答含多个围栏 JSON 块，且第一个是示例/进度/旧结论、最后一个是本次正式答案（模型常见“示例 + 答案”格式）。模型只回一个块时不受影响。
- **影响**：返回第一个可解析对象，而不是真正的最后答案；`findings` 变成示例/旧对象，调用方可能读成空 findings，导致核心结论错、漏报或证据对不上。无任何校验会提示这是错块。
- **最小复现**：`extract_json("```json\\n{\\"example\\":1}\\n```\\n最终答案：\\n```json\\n{\\"findings\\":[{\\"risk_type\\":\\"spill_or_obstruction\\"}]}\\n```")` 实得 `{"example": 1}`。
- **修法**：围栏候选也倒序（`list(...)[::-1]`）；优先取最后一个完整围栏中的对象。若产品希望保留正序，则改文档并另加“载荷必须含预期键”的 schema 校验（但无法解决示例块被误当答案）。补多围栏并携带 trailing text 的单测。
- **测试建议**：两个围栏块（示例在前、答案在后）断言最后一次答案；仅正文+一个围栏；倾倒顺序的配平对象；不合法最后块时回退到前一个合法块的行为要与文档一致。
- **信心**：确认（动态复现）。

### LLM-03 · P1 · SECURITY — 多图直连绕过 `local_only` 隐私策略

- **file:line**：`src/dispatcher_llm_r884.py:692-698`（分流）、`644-659`（直连）、`628-642`（从 `self.settings` 建 client）；交叉证据 `src/agents.py:1216-1231`、`752-757`、`src/model_dispatcher_r880.py:808-809`。
- **旧审计**：新。
- **证据原文**：
  ```python
  # 692-698：>1 张直接绕开 dispatcher
  def analyze_images(self, prompt, image_paths, task="perception"):
      paths = [Path(p) for p in (image_paths or [])]
      ...
      if len(paths) == 1:
          return self._dispatch_vision_call(task, prompt, paths[0])
      return self._direct_multi_image(task, prompt, paths)
  # 646-659：签名明确说明不降级，且从 self.settings 取当前模型
      model = str(self.settings.get("model") or "").strip()
      ...
      client = self._build_direct_client()
      ...
      data = client.analyze_images(prompt, list(paths), task=task)
  ```
  ```python
  # model_dispatcher_r880.py:808-809
  if self.policy == "local_only" and backend.kind != "local":
      reasons.append("policy=local_only 排除云端后端（照片不外发）")
  ```
  Agent 的常见路径会把裁图追加到 `images` 再整组传：`src/agents.py:1216-1218` 执行 `self.registry.execute_all(...)` 后把 `new_images` 加入列表；`1231` 调 `self.llm.analyze_images(prompt, images, task="perception")`。易燃预查的 `images.append(crop_path)`（752-757）也经常使 len>1。
- **触发条件**：用户显式设置 `SAFETY_MODEL_DISPATCH_POLICY=local_only`（本机优先、照片不出本机），当前 settings 是云端模型；命中任一多图调用（裁图工具回填、`perception_flammable` 整图+裁图、后续 `above1` 的工具复核轮）。
- **影响**：`candidates()` 明明只选本机后端，`analyze_images` 的 len>1 分支却用 `self.settings` 的云端请求 `client.analyze_images`，把整图+裁图发给外网；这是对明示 `local_only` 隐私承诺的直接破坏，并绕过候选去重/健康过滤/降级策略。
- **最小复现**：`DispatcherLLM(settings=cloud, policy="local_only", backends=[cloud, local])` → `candidates.selected == ["local2"]`；调用 `analyze_images(..., [img,img2])` 时 `_build_direct_client()` 被调用且构造出的 client 为 `cloud-m` @ `https://cloud.invalid/v1`，探针 `direct_called_for_2_images=1`。
- **修法**：多图分支不能用 `self.settings` 任意建直连；应从 `self.dispatcher.candidates()["selected"]` 取策略允许的首个后端，用 `backend.make_client()` + 其多图能力。对 `local_only` 无本机多图能力时直接 `LLMCallError` / 人审（或把多图拆成策略允许的单图调用），绝不能回退 settings 云端。若产品不支持多图调度，也必须先做 `policy` 检查并拒绝。
- **测试建议**：设置 cloud settings + local backend + `local_only`，两张图调用，断言任何 cloud `make_client` 未被调用、没有 HTTP；断言 `local_first` 在 local 成功时不触云；用 `perception_flammable` 集成样例覆盖 images len=2。
- **信心**：确认（静态调用链 + 动态探针）。

### LLM-04 · P1 · DESIGN — 非法策略名静默回退 `auto`

- **file:line**：`src/dispatcher_llm_r884.py:84,116-118,186,442`。
- **旧审计**：新。
- **证据原文**：
  ```python
  DEFAULT_POLICY = "auto"
  ...
  def normalize_policy(policy: Any) -> str:
      key = str(policy or "").strip().lower()
      return key if key in VALID_POLICIES else DEFAULT_POLICY
  ...
  self.policy = normalize_policy(policy or os.getenv("SAFETY_MODEL_DISPATCH_POLICY") or DEFAULT_POLICY)
  ```
- **触发条件**：用户为隐私把 policy 设为 `local-only`（连字符）、`local only`、大小写都能正常处理但拼写错误 `local_olny`、或空值以外任何非 `VALID_POLICIES`；无任何警告/报错。
- **影响**：本以为“只本机、照片不出网”，实际回退 `auto`（云端 API 主路优先）。错误不暴露，日志 notes 还写 `policy: auto`，用户很难发现隐私已放宽。
- **最小复现**：`normalize_policy("local-only") == "auto"`；带 `backends=[cloud,local]` 的 `DispatcherLLM(policy="local-only")` 实得 `policy=auto`、候选首选 `cloud`（`first_kind=api`）。
- **修法**：对非空且不在 `VALID_POLICIES` 的输入显式 `raise ValueError(...支持...)`；只在完全未设置时使用默认 auto。环境变量读入时就 fail closed，不要用 `normalize_policy` 吞掉错拼；如需要兼容写 `local-only` 可显式映射到 `local_only`，但其他仍报错。
- **测试建议**：`normalize_policy("local-only")` 期望报错（或明确映射）；`SAFETY_MODEL_DISPATCH_POLICY=typo` 时构造应报错、绝不得返回 auto；未设置时才 auto。
- **信心**：确认（动态复现）。

### LLM-05 · P2 · SECURITY — 适配器两条旁路不擦密钥，`llm.py` 错文仍原样回显

- **file:line**：`src/dispatcher_llm_r884.py:755,678,684`；`src/llm.py:788-790,954-959`。
- **旧审计**：`r883 仍存在`（`AUDIT_SECURITY_r883.md` P2-11 的补充：`_decode_error_body` 原样进 RuntimeError；旧 P2-12 的 dispatcher scrub 主路已修，但这里新暴露两条旁路）。
- **证据原文**：
  ```python
  # llm.py
  detail = _decode_error_body(err.read())
  last_err = RuntimeError(f"HTTP {err.code}: {detail}")
  ...
  f"Anthropic 鉴权失败（{err.code}），请检查 API Key（请求头 x-api-key）：{detail[:200]}"
  ```
  ```python
  # dispatcher_llm_r884.py complete_json 的异常分支
  "error": f"{type(exc).__name__}: {exc}"[:500],
  # _direct_multi_image 的异常分支
  "error": f"{type(exc).__name__}: {exc}"[:300],
  ```
- **触发条件**：上游 401/400/404 错误体把请求密钥回显（OpenAI 系常见 “Incorrect API key provided: sk-…”，或网关回显）；发生在 `DispatcherLLM.complete_json()` 或 `analyze_images()` 的 >1 图路径。`Dispatcher._secrets()` 只对 `VisionBackend.call_vision` 生效，这两条没走它。
- **影响**：key 进入 `routing_log.attempts[].error`、`LLMCallError`、`routing_summary()`、`report.config.dispatch`，并随报告 JSON / API 响应 / 日志留存；模型档案的 key 同样会泄露。旧审计已指出 llm 层未 scrub；现主路 call_vision 已擦，但不是全覆盖。
- **最小复现**：假 `_post` 抛 `RuntimeError("HTTP 401: invalid api key fake-SECRET-KEY")` → `complete_json` 的异常文本与 `routing_summary()` JSON 均含 fake-SECRET-KEY；多图路径同样含 fake-DIRECT-SECRET。
- **修法**：在 `llm.py` 所有 HTTPError/异常构造处统一 `scrub_error(detail, self.api_key)`（含 Anthropic 401/403、OpenAI 400/404/429 等）；`DispatcherLLM` 的 `complete_json`、`_direct_multi_image` 捕获后调用 `model_dispatcher_r880._scrub(..., keylist)`（含 settings/api_key 及全部 backends 密钥）；`LLMCallError` 也不得拼未擦的 exc。
- **测试建议**：假后端/假 _post 的 401 body 含 key，断言异常、routing_summary、usage/attempt log、报告 dict 均不含 key；`chat/completions` 与 Anthropic 两协议各一例；多图和 complete_json 两条旁路都覆盖。
- **信心**：确认（动态复现；假值）。

### LLM-06 · P2 · SECURITY — 跨源 302 仍转发 `x-api-key` / `Authorization`

- **file:line**：`src/llm.py:225-233,779-785,945-951`（两者都是 `urllib.request.build_opener(ProxyHandler({}))` / `urllib.request.urlopen` 默认重定向）。
- **旧审计**：`r883 仍存在`（`AUDIT_SECURITY_r883.md` P2-11，旧审已在双端口动态复现）。
- **证据原文**：
  ```python
  def _no_proxy_opener(url: str):
      ...
      if not _is_intranet_host(host):
          return None
      return urllib.request.build_opener(urllib.request.ProxyHandler({}))
  ```
  ```python
  _opener = _no_proxy_opener(f"{self.base_url}/chat/completions")
  if _opener is not None:
      with _opener.open(req, timeout=self.timeout) as resp:
  ...
  else:
      with urllib.request.urlopen(req, timeout=self.timeout) as resp:
  ```
- **触发条件**：所配置端点/代理/网关返回 302，Location 指向另一 host/scheme；默认 `HTTPRedirectHandler` 会保留 `Authorization` / `x-api-key` 再发到新 host（POST 可能降级 GET，但头仍在）。
- **影响**：API Key / Bearer 泄露给重定向目标（CDN、登录域、误配代理）；本机工具下需端点先给出重定向，评 P2。
- **最小复现**：本地回环双端口，A 对 POST `/v1/messages` 返回 302 到 B；B 收到 `x-api-key: FAKE-REDIRECT-KEY` 与 `Authorization: Bearer FAKE-REDIRECT-BEARER`（探针两布尔均 true）。
- **修法**：自定义 `HTTPRedirectHandler.redirect_request` 拒绝跨 origin（scheme/host/port）重定向，或重定向时剥离 Authorization/x-api-key/content-type；最好对 API 请求禁用重定向；`/api/settings/test` 的裸 urlopen 同改。
- **测试建议**：本机两个 HTTPServer 或 mock handler，POST 带假密钥，断言跨源 302 不转发头且报错；同源 302 可跟随并保留。OpenAI 与 Anthropic 两路径各一条。
- **信心**：确认（旧审计已复现；本次回环探针再次确认）。

### LLM-07 · P2 · BUG — 失败/解析失败尝试的 token usage 丢失

- **file:line**：`src/dispatcher_llm_r884.py:583-590`（单图）、`733-748`（complete_json）、`663-671`（多图成功才记）。交叉：`src/model_dispatcher_r880.py:881-892`（attempt 摘要不带 usage）。
- **旧审计**：新。
- **证据原文**：
  ```python
  # _dispatch_vision_call：res.usage 只来自成功那一次（Dispatcher 全失败为空）
  usage = _norm_usage(res.get("usage"))
  ...
  if usage:
      self._record_usage(task, model_name, usage)
  ```
  ```python
  # complete_json：先 extract_json，再取 attempt_usage；解析异常就执行不到 737
  candidate_data = extract_json(text)
  ...
  attempt_usage = _norm_usage(_usage_from_raw(raw if isinstance(raw, Mapping) else None))
  ```
- **触发条件**：候选 A 已收到带 usage 的 200 响应，但正文非 JSON / 空正文 → `VisionBackend.call_vision` 标 parse/empty 后换候选 B 成功；或 complete_json 的候选 A 返回非 JSON、B 成功。`Dispatcher` 对失败 attempt 只保留 error/kind/latency，不保留 usage；适配器也只读成功的 `res.usage`。
- **影响**：实际已扣费/消耗的 A 调用 token 完全不计；`usage_log` 只记 B，`usage`/`est_cost_usd` 偏低。LLM-01 解决后，这会是花费账本另一处系统性漏记，且无法从报告追回。探针 A 100/20 + B 10/5 → usage_log 只有 B，totals 仅 10/5。
- **修法**：`Dispatcher.dispatch_vision` 返回每次 attempt 的 usage（可单独放 `attempt["usage"]`，对外日志仅留计数）；适配器在全部 attempts 上累加 `res["attempts"]` 的 usage，无论 ok/失败都调用 `_record_usage`（parse/empty 尤其）。`complete_json` 在 `extract_json` 之前/`finally` 提取 attempt_usage，失败也记。加 `usage_missing` 计数。
- **测试建议**：脚本后端第一次返回带 usage 的坏 JSON、第二次成功；断言两条 usage 都进 `usage_log`/总 token；`VisionBackend.call_vision` 的 parse/empty 失败带 usage；complete_json 同例；同例预算/成本允许追账。
- **信心**：确认（动态复现）。

### LLM-08 · P2 · BUG — `build_vision_llm(settings=...)` 忽略传入的 settings

- **file:line**：`src/llm.py:1022-1033`；构造函数 `694-708`/`882-897`。
- **旧审计**：新。
- **证据原文**：
  ```python
  def build_vision_llm(settings: Optional[Dict[str, str]] = None, **kwargs: Any) -> BaseLLM:
      settings = settings or load_llm_settings()
      provider = kwargs.pop("provider", None) or settings.get("provider")
      base_url = kwargs.get("base_url") or settings.get("base_url")
      if is_anthropic_endpoint(provider, base_url):
          return AnthropicVisionLLM(provider=provider, **kwargs)
      return OpenAICompatibleVisionLLM(provider=provider, **kwargs)
  ```
  `settings` 里除 `provider`/用于判协议的 `base_url` 外，`api_key/base_url/model/image_format` 均未传入；`__init__` 随后再次 `settings = load_llm_settings()`。
- **触发条件**：调用方按签名把一份 **非全局、已校验** 的 `settings` 传给 `build_vision_llm(settings=...)`，但不另行重复传 `api_key/base_url/model` 关键字（例如临时项目根、测试隔离、GUI 保存前预览、调用方自己的配置字典）。现有 server 主链传了显式 kwargs，所以主链目前多数不受影响。
- **影响**：实际构造用磁盘/环境里的“另一个配置”（探针：传入 provided-model @ provided.invalid，实得 ambient-model @ ambient.invalid，且 key 也是 ambient）；轻则模型名/地址错、重则把请求发到错误 provider 或 Key 错；文档承诺的“settings 缺省时读 load；kwargs 优先”不成立。
- **最小复现**：monkeypatch `load_llm_settings` 返回 ambient，调用 `build_vision_llm(settings={"provider":"openai","base_url":"https://provided.invalid/v1","model":"provided-model","api_key":"provided-fake-key","image_format":"data_uri"})`，实得 `base_url=ambient.invalid`、`model=ambient-model`、ambient key。
- **修法**：合并配置后再构造：`effective = {**load_llm_settings(), **(settings or {})}`，再 `effective.update(kwargs)`，显式把 `api_key/base_url/model/image_format` 传下去；或 `build_vision_llm` 直接把 settings 传入构造函数支持 dict。不要只把 settings 用来选协议。
- **测试建议**：隔离临时根/假 load，传入 settings 所有字段，断言 client 的 base_url/model/key/image_format 均为传入值；传入 anthropic provider 但 settings 无 base_url 时应使用 Anthropic 默认，不是全局 OpenAI；kwargs 覆盖 settings 优先。
- **信心**：确认（动态复现）。

### LLM-09 · P2 · BUG — 显式 Anthropic 覆盖/位置参数仍走错协议地址

- **file:line**：`src/llm.py:677-691`（`__new__` 只看 kwargs）、`892-897`（Anthropic `__init__` 的 base_url 取 settings）、`1029-1033`。
- **旧审计**：`r883 仍存在`（`AUDIT_CODE_r883.md` P2-3：只设 provider 的 Anthropic 路径；环境变量 `.env` 路径已由 `load_llm_settings` 修正，但显式参数和位置参数仍残留）。
- **证据原文**：
  ```python
  # __new__ 只看关键字参数；positional 调用直接跳过协议判断
  provider = kwargs.get("provider")
  base_url = kwargs.get("base_url")
  if provider is None and base_url is None:
      ... settings = load_llm_settings()
      ...
  ```
  ```python
  # AnthropicVisionLLM.__init__：settings["base_url"] 若仍是 OpenAI 默认，会优先于 ANTHROPIC_DEFAULT_BASE_URL
  self.base_url = (base_url or settings["base_url"] or ANTHROPIC_DEFAULT_BASE_URL).rstrip("/")
  self.model = model or settings["model"]
  self.messages_url = anthropic_messages_url(self.base_url)
  ```
- **触发条件**：(a) `build_vision_llm(provider="anthropic", api_key="k", model="claude-x")` 或 `AnthropicVisionLLM(api_key="k", model="claude-x")` 时，全局 settings 仍是默认 OpenAI；(b) `OpenAICompatibleVisionLLM("k","https://api.anthropic.com/v1","claude-x")` 位置参数传 Anthropic 地址。
- **影响**：`messages_url` 变成 `https://api.openai.com/v1/messages` → 404（或在错误 host 上发送）；位置参数返回 OpenAI 客户端，用 `Authorization: Bearer` 打 Anthropic `/chat/completions`，必失败。`build_vision_llm(settings)` 的修复路径会绕过这个，但直接关键字/位置构造仍会踩。
- **最小复现**：假 load 返回默认 OpenAI 配置，`build_vision_llm(provider="anthropic", api_key="ant-fake-key", model="claude-fake")` → `messages_url=https://api.openai.com/v1/messages`；`OpenAICompatibleVisionLLM("fake","https://api.anthropic.com/v1","claude-fake")` → `OpenAICompatibleVisionLLM`。
- **修法**：Anthropic 类在未显式给 base_url/model 时应忽略 OpenAI 默认并使用 Anthropic 默认（按协议默认值而不是 settings 的 OpenAI 值）；`__new__` 在关键字为空/协议未判时同时检查位置参数（可在函数签名里把参数绑定后判断 `cls is`）；`build_vision_llm` 显式传 base_url/model（见 LLM-08 修法）。
- **测试建议**：只设 provider 的两种入口（env、显式 kwarg、位置参数）都必须得到 `AnthropicVisionLLM` 且 `messages_url` 含 `api.anthropic.com/v1/messages`；settings 是 OpenAI 默认但显式 provider=anthropic 时同断言；显式 base_url anthropic 的位置构造必须返回 Anthropic。
- **信心**：确认（动态复现）。

### LLM-10 · P2 · BUG — `get_llm` dispatcher 构造异常静默变 Mock，不走旧直连

- **file:line**：`src/llm.py:1047-1063`（异常分支 `1053-1059`）。
- **旧审计**：`r883 仍存在`（`AUDIT_CODE_r883.md` P3-1：裸 `except Exception` 吞异常、无原因；现在变成“dispatcher 构造失败直接 Mock”，旧 report 仍标 mock）。
- **证据原文**：
  ```python
  if callable(dispatcher_enabled) and dispatcher_enabled():
      try:
          llm = build_dispatcher_llm()
      except Exception:  # noqa: BLE001 - 构造失败退回旧直连（旧路径自己会处理无 key → Mock）
          llm = None
      if llm is not None:
          return llm
      return MockLLM()
  try:
      return build_vision_llm()
  except Exception:
      return MockLLM()
  ```
- **触发条件**：默认 dispatcher 路径下 `build_dispatcher_llm()` 因任一非“无候选”异常抛出（例如 `build_candidate_backends`/`Dispatcher` 构造异常、配置损坏/不兼容依赖），即便旧 `build_vision_llm()` 仍可用或本可给出真实错误。
- **影响**：调用方拿到 `MockLLM`，报告标 `mode=mock`；无法知道配置/代码坏了，排障成本高；注释说“退回旧直连”但代码未执行该分支。不会冒充真实结论（安全底线在），但属于静默降级、功能丢失。探针在 `build_dispatcher_llm` 抛异常时实得 `MockLLM`（即使给 direct sentinel 能构造）。
- **修法**：`except Exception as exc:` 记日志/存 `fallback_reason`（不打印 key），并 `return build_vision_llm()`（或重抛明确的“构造失败”让 server 显示）；只有无可用 key/无候选才 Mock。`describe_backend` 与报告 `mode` 同样反映 fallback_reason。
- **测试建议**：mock `build_dispatcher_llm` 抛异常 + mock direct 成功 → 应返回 direct 且 mode=api；mock direct 也抛 → 至少保留 reason/状态可见；缺 key 时仍 Mock 并标 unconfigured。
- **信心**：确认（动态复现）。

### PT-01 · P1 · DESIGN — 新建同名用户模板静默覆盖旧模板

- **file:line**：`src/prompt_templates.py:383-407`（`template_id is None` 时同名→existing；`existing.update` 改 text）；`src/llm.py` 无涉；UI `ui/index.html:4057-4067` 忽略 `created`。
- **旧审计**：新（r883 说 prompt_templates 最干净，未提同名覆盖 UX）。
- **证据原文**：
  ```python
  else:
      key = _name_key(name)
      for entry in users:
          if _name_key(entry["name"]) == key:
              existing = entry
              break
  ...
  if existing is not None:
      existing.update({..., "text": text, ...})
      return existing, False
  ```
  UI 保存后只显示：
  ```javascript
  state.ptMsg = { kind: 'ok', text: `已保存到「我的模板」：${(saved.template && saved.template.name) || name}（${saved.id}）` };
  ```
- **触发条件**：用户点“新建我的模板”，名字和已有用户模板相同（忽略首尾空白/大小写/连续空格，例如已有 `Mine`，新建填 `mine` 或 ` MINE `）；保存请求不带 `id`（新模板就是如此）。
- **影响**：旧模板被整条覆盖（task/provider/model/notes/text 全部变），无二次确认、无“已存在是否覆盖”提示，返回 `created:false` 被 UI 丢弃，仍显示保存成功；用户很长的一段提示词可丢（`.bak` 只有一版，下一次写入即被覆盖）。模块文档将其定义为“同名覆盖”，但对新建流程是反人性的数据丢失。
- **最小复现**：临时 store 先 `save_user_template("Mine","risk","ORIGINAL")`，再 `save_user_template("mine","bbox","REPLACEMENT")` → `created=False`、同 id、text 变 REPLACEMENT。
- **修法**：仅当调用方显式传 `template_id` 时更新已有条目；新建未带 id 且同名时应抛 `PromptTemplateError("已有同名模板...")` 或自动起「副本」名，由前端弹确认后再用 id 更新。UI 应根据 `created` 区分“已新建/已覆盖”；API 返回明确 `overwrote_existing` 标记。
- **测试建议**：新建同名应 400/自动改名（不得静默覆盖，旧 text 保留）；显式 template_id 更新同名自己可成功；改名与其他同名报错；copy 自动名不覆盖。
- **信心**：确认（动态复现）。

### PT-02 · P2 · BUG — 容错读取跳过坏条目，下一次保存把它们静默删除

- **file:line**：`src/prompt_templates.py:157-172,224-229,459-471`。
- **旧审计**：新。
- **证据原文**：
  ```python
  def _normalise_entry(...):
      ...
      try:
          ...
      except PromptTemplateError:
          return None
  ...
  for item in users_raw:
      entry = _normalise_entry(item, builtin=False)
      if entry and entry["id"] not in seen:
          seen.add(entry["id"]); users.append(entry)
  ```
  ```python
  with _LOCK:
      store = load_store(path=p)
      entry, created = _upsert_user(store, ...)
      _atomic_write(p, store)
  ```
- **触发条件**：模板库 JSON 中有一条格式坏/校验不过的 user 条目（旧版本写入、手工编辑、部分损坏）；先 GET/list 容错跳过，随后任意一次保存/删除/复制触发 `load_store`→整库 `_atomic_write`。
- **影响**：读取时只跳过，写回时 `store` 已不含坏条目，于是磁盘上永久消失（仅 `.bak` 留一版；下一次成功写入 `.bak` 又把它盖掉）。用户没得到任何警告，属于静默数据丢失。
- **最小复现**：临时 store 放 `user_good` + `{"id":"user_bad","text":null}`；`load_store` 只返回 good；再 `save_user_template("Another",...)` 后磁盘用户条目只剩 good/another，bad 消失（`.bak` 有 bad）。
- **修法**：把 `load_store` 分为“严格读写（写路径遇到坏条目直接报错/拒绝保存）”与“只读容错展示”；或保留 original raw 列表中不可解析项原样回写并计数 `dropped_entries`，API 明确告警。修复数据后才允许写。
- **测试建议**：坏条目存在时 list 可容错，但 save/delete 应拒绝或原样保留坏条目；断言 `.bak`/原始条目数量；加 `dropped_entries` 告警字段（如产品要容错）。 
- **信心**：确认（动态复现）。

### PT-03 · P2 · BUG — 模板写入锁仅进程内，跨进程读改写丢更新

- **file:line**：`src/prompt_templates.py:46,239-265,459-471,485-493,526-547`。
- **旧审计**：`r883 仍存在`（`AUDIT_CODE_r883.md` §6 备注：`_LOCK` 仅进程内，多进程 CLI 并发写仍可能覆盖；未列为正式编号）。
- **证据原文**：
  ```python
  _LOCK = threading.RLock()
  ...
  with _LOCK:
      store = load_store(path=p)
      ...
      _atomic_write(p, store)
  ```
- **触发条件**：两个进程同时保存/删除模板库（例如 Flask 常驻服务 + 手动 CLI/脚本，或两个终端脚本）；各加载同一旧 store，最后 `os.replace` 者覆盖先写者的更新。
- **影响**：丢模板更新（原子替换保证文件不撕裂，但不保证 lost-update 不发生）；`.bak` 也可能被交错备份覆盖。
- **修法**：在 `_LOCK` 之外加跨进程文件锁（Windows `msvcrt.locking` / `filelock` / 独立唯一 `.lock` 文件），覆盖 load→update→atomic replace；或把写操作集中到单写者。读也应拿共享锁。
- **测试建议**：两个子进程各循环保存 20 个不同名称模板，最后条目数应为 40 且无覆盖；并发 delete/save 的 `os.replace` 不出现 FileNotFound；lock 超时有明确错误。
- **信心**：确认（静态；标准 TOCTOU 读改写，未跑并发复现）。

### PT-04 · P2 · MISSING — 模板库不入分析流水线（已明示的孤岛）

- **file:line**：`src/prompt_templates.py:11-13`；`app/server.py:1818-1820`；`ui/index.html` 模板说明。
- **旧审计**：`r883 仍存在`（`AUDIT_SECURITY_r883.md` §2.4 提醒：模板保存后不会进入 pipeline，API `pipeline_wired:false`；这里是产品功能缺口，不是安全漏洞）。
- **证据原文**：
  ```python
  # prompt_templates.py:11-13
  本模块只负责模板内容的读取、校验与持久化；**不接分析流水线**：GUI/API
  保存的模板不会自动改变 pipeline / strategy_current.json 实际使用的提示词，
  仅用于参考、复制与用户自定义保存。
  ```
  ```python
  # app/server.py:1819-1820
  "pipeline_wired": False,
  "note": "模板库仅用于参考与自定义保存；分析流水线实际使用的提示词仍由 configs/strategy_current.json 等配置决定，不会因这里的模板而自动切换。",
  ```
- **触发条件**：用户在内置模板上“复制为我的模板”、编辑并保存；之后点分析，期望用自己模板，但流水线根本不读 `configs/prompt_templates.json`。
- **影响**：模板编辑器/7 套内置模板无法影响实际分析，只是文档柜；用户需要改 `strategy_current.json` 或源码。虽 UI/接口已如实披露（不算隐瞒），但不满足“模板可选用于分析”的合理期待，是现成功能的半成品。
- **修法**：若本迭代要闭环：在 `/api/analyze` 接受 `template_id`（或“使用我的模板”选择），解析为模板文本后显式传入 pipeline；记录模板 id/版本/hash 到报告；对模板文本做 prompt 注入边界/长度校验并移到非 tracked 用户库（旧 P2-10 已做）。若坚持仅参考，则把 UI 标题/操作改成“提示词收藏/资料库”，避免“模板”让人误以为会生效。
- **测试建议**：选用户模板分析 → 捕获传入 pipeline 的 prompt 为模板全文且报告记录 template_id；未选时保持原 prompt；非法/不存在模板 400；`pipeline_wired` 如改 true 需更新测试。
- **信心**：确认（静态；与旧审计一致）。

---

## 2. 做对了什么 / 防误报

- **提示词模板的主体边界稳**：`validate_template_id` 只允许 `^(?:user_)?[A-Za-z0-9][A-Za-z0-9._-]{0,79}$`，显式拒 `/`、`\\`、`..`、NUL；API 的模板路径固定为 `configs/prompt_templates.json`，用户不能传 path。r883 的 7 个穿越假值目前仍拒绝。原子写采用同目录唯一 tmp（pid+tid）+ `fsync` + `.bak` + `os.replace`，`finally` 清理 tmp；读取损坏库抛 `PromptTemplateError` 且不静默覆盖。**没有**发现新的路径穿越/任意文件写。
- **Anthropic 协议主路径基本正确**：`x-api-key` + `anthropic-version`、`max_tokens` 必填、system 顶层、content block、BMP/TIFF→JPEG 转码、响应文本拼接、404 可操作提示、429/529 重试；`build_anthropic_payload` 对非法角色报错、温度夹到 0~1、max_tokens≥1。未发现 SSTI/命令注入/路径穿越。
- **失败不装作成功**：单图 `DispatcherLLM` 全候选失败抛 `LLMCallError`，不返回空 findings；`MockLLM` 有 `_MOCK_DISCLAIMER`，报告 mode 为 mock，不冒充真实结论。
- **公开设置不直接回显 Key**：`public_llm_settings` 只给 `********` / `has_api_key`，`describe_backend` 不含 key；本次未打印真实 key/.env。
- **已修的 r883 项不重复计**：r883 P2-3 的 env/config provider-only 路径已修、P2-12 的 `VisionBackend.call_vision` / dispatcher ledger scrub 主路已修；仅把仍存在的残留列在 LLM-05/06/09/10（其中 P2-3、P3-1 只标残留路径，不把已修主路径再报一遍）。

## 3. 覆盖与限制

- **目标三文件全读**：`src/llm.py` 1–1063；`src/dispatcher_llm_r884.py` 1–832；`src/prompt_templates.py` 1–596。合计 **2491 行；未覆盖行号：无**。
- **辅助只读（非全量）**：`src/model_dispatcher_r880.py` 240–649 / 747–1216 / 1228–1282；`src/pipeline.py` 190–264；`src/runtime.py` 90–279；`src/agents.py` 20–119 / 635–829 / 1205–1294 / 1600–1714；`app/server.py` 1788–1902 / 4540–4659 / 5290–5364 / 5530–5604 / 5860–5939；`tests/test_wiring_mainpath_r884.py` 130–339 / 775–819；`tests/test_prompt_presets_r868.py` 60–294；旧审计 `AUDIT_CODE_r883.md`、`AUDIT_SECURITY_r883.md`。其余调用方未全读。
- **动态验证**：`D:\XHHinfo\tmp\audit_r896_llm_probe.py` 已运行；用假 key 与本地回环 HTTP（127.0.0.1 双端口）复现 LLM-01/02/03/04/05/06/07/08/09/10、PT-01/02。未发真实模型请求，未读/打印 `.env` 值，未改三份目标源码，未 commit。
- **未做/疑点**：未跑全量 pytest/未启动 Web 服务；LLM-03 由调用链 + stub 探针确认（没有让真实视频请求）；PT-03 为静态 TOCTOU 结论，未跑跨进程压测；PT-04 为已文档化产品边界。模型真实输出频率（多围栏 JSON、上游回显 Key、302 重定向）未统计，所以相应条目给的是“触发条件 + 影响”，不虚构发生次数。
- **优先级建议**：先修 LLM-01（账单/报告串历史）→ LLM-03（local_only 隐私）→ LLM-02（错 JSON）→ LLM-04（策略拼错静默放宽）→ PT-01（模板静默覆盖）→ 其余 P2。
