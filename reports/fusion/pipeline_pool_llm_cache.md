# PipelinePool LLM 配置缓存失效修复报告

- 任务：`task-20`（rev2，owner `pool-llm-cache`）
- 项目 / 分支：`D:\XHHinfo\projects\lab-safety-agent-v0.1` / `1218noon`
- 基线 HEAD：`8aaca00`；实施期间并行任务提交了 `50eb060`（focused second-opinion / evidence rule 审计，不含本任务文件），本任务的 `src/runtime.py`、`tests/test_runtime.py` 仍是叠加在 `50eb060` 之上的未提交改动。
- 日期：2026-12-19（Asia/Shanghai）
- 改动范围：`src/runtime.py`、`tests/test_runtime.py`，以及本报告；**不提交 git、不调用任何真实模型 API、不跑 `blind_v1`**。

## 1. 结论

已修复 `PipelinePool` 的缓存键：现在每次 `analyze` 都会经 `load_llm_settings(project_root)` 读取**当前生效**的 LLM 配置，并把 `provider / base_url / model / image_format / API Key 摘要 / override_env` 的 SHA-256 摘要作为缓存键的末段。

- 生效 LLM 配置不变：仍命中同一 pipeline（`hits` 增加）。
- 任一上述字段变化：旧摘要键不再命中，新请求**新建 pipeline**；同项目下旧摘要的空闲 pipeline 被立即 `close()`，正在被请求使用/创建中的旧实例在当前请求结束后由 `_finish`/创建完成路径关闭，不会在 idle TTL 300s 内继续复用旧 `self.llm`。
- API Key 明文不进入缓存键、`stats()` 或运行时日志；缓存键只含不可逆摘要。

## 2. 实现细节（`src/runtime.py`）

### 2.1 生效配置摘要

新增：

- `_api_key_digest(api_key)`：`sha256("lab-safety-llm-key:" + api_key)` 的 64 位 hex；空 Key 用空串占位（不改变空 Key 的旧语义）。
- `_llm_settings_digest(project_root)`：调用 `load_llm_settings(project_root)`，取实际生效值（环境变量优先规则、`override_env`、`.env`/config 优先级都由既有 loader 决定），组成：

```json
{
  "provider": "...",
  "base_url": "...",
  "model": "...",
  "image_format": "...",
  "api_key_sha256": "<64 位 hex 或空串>",
  "override_env": false
}
```

对规范化 JSON（`sort_keys=True`、紧凑分隔符）求 SHA-256，返回 64 位 hex。缓存键与 `stats()` 中都不保存配置明文或明文 Key。

### 2.2 缓存键结构

```text
base_key = (root_key, strategy_key, strategy_digest, _freeze(pipeline_kwargs))
key      = base_key + (llm_digest,)
```

`timestamp`/`sensor_events` 仍不参与缓存键；前四段语义与旧版一致，现有策略内容变化、`force_mock`/`ablation` 等构造参数变化的隔离不变。

### 2.3 旧实例退役

新增 `PipelinePool._retire_superseded_locked(key)`，只在缓存未命中、准备创建新配置实例时调用：

- 匹配条件：`entry_key[0] == key[0]`（同一项目根）且 `entry_key[-1] != key[-1]`（LLM 配置摘要不同）。LLM 设置按项目生效，所以同项目下其他策略 / `force_mock` / `ablation` 组合的旧摘要 pipeline 也一并退役；摘要相同的其他项不受影响。
- 空闲且非创建中的旧项：在条件锁内从 `_entries` 摘除并标记关闭，锁外经既有 `_dispose_many` 调 `close()`（只关闭一次，`destroys` 计数仍准确）。
- 正在被请求使用的旧项：只从 `_entries` 摘除，不提前关闭；持有它的请求继续完成，最后一个用户离开时 `_finish` 发现已不在 `_entries`，将其标记 retired 并关闭。
- 正在创建中的旧项：从 `_entries` 摘除；创建完成后仍把 pipeline 交给发起该次创建的请求使用（不再返回 `PoolClosedError`），该请求结束后同样由 `_finish` 关闭；其他等待者会重新解析缓存。
- `close()`/异常路径的原有语义保留（`close()` 时仍在创建中的请求仍得到 `PoolClosedError`，分析异常仍销毁实例并重建）。

### 2.4 安全与观测面

- 未新增任何日志输出；`stats()` 字段与形状未变，不返回 LLM 设置、摘要或 Key。
- 缓存键末段仅为摘要 hex；测试断言伪造 Key 字面量不出现在 `entry.key`/`stats()` 的 `repr` 中。
- 未修改 `src/llm.py`、`app/server.py`、`src/pipeline.py`；配置文件本身仍是既有明文落盘逻辑，不在本任务范围。

## 3. 新增回归（`tests/test_runtime.py`，5 个）

所有新测试使用临时项目目录 + `FakePipeline`，其中 `_llm_config()` 只写入测试用的假 Key 字面量；不构造真实 LLM、不触网。

1. `test_llm_settings_changes_invalidate_cache_and_retire_old_pipeline`
   - 基线连续两次请求命中同一实例；
   - 依次只改 `provider`、`base_url`、`model`、`image_format`、`api_key`、`override_env`（六项各改一次）：每次都新建 pipeline、旧实例 `closed == 1`、随后同配置请求再次命中；最终 `creates == 7`、`destroys == 6`、`hits == 7`、`pool_size == 1`；
   - 断言缓存键/`stats()` 的 `repr` 不含明文假 Key；键为 5 元组且末段是 64 位小写 hex。
2. `test_llm_env_changes_invalidate_cache_and_override_env_is_part_of_key`
   - 无保存配置时改 `SAFETY_LLM_MODEL`、`SAFETY_LLM_API_KEY` 分别新建并关闭旧实例（环境变量优先）；
   - 保存 `override_env=True` 的配置后新建；随后再改环境变量 `model`/`api_key` 仍命中（保存配置覆盖环境变量，且 `override_env` 本身在摘要中）；环境/保存假 Key 均不在键或 stats 中。
3. `test_llm_config_change_retires_old_pipelines_across_options_and_strategies`
   - 同一项目下默认、`force_mock=True`、另一策略三份旧配置 pipeline 都存活；改模型后的新请求将三者全部关闭（`destroys == 3`），新请求使用新配置实例；其他策略/构造参数随后按当前配置各自成项。
4. `test_busy_old_pipeline_closes_after_inflight_request_finishes`
   - 旧 pipeline 的 `analyze` 阻塞在事件上时保存新配置；新配置请求立即拿到新实例并完成，旧实例此时 `closed == 0` 且已从缓存摘除（`pool_size == 1`）；放行旧请求后它正常成功、随后 `closed == 1`；统计 `creates == 2`、`destroys == 1`、`hits == 0`；再次请求命中新实例。
5. `test_superseded_pipeline_creation_still_serves_creator_then_disposes`
   - 旧配置的 `factory` 阻塞在创建阶段时保存新配置；新配置请求（另一个 worker）先完成创建与分析，旧 `factory` 放行后旧请求仍拿到自己的实例并成功，结束后被关闭；最终缓存只保留新配置实例，后续命中。

原有 11 个 `tests/test_runtime.py` 用例未改动，继续覆盖命中/键隔离、LRU 淘汰、容量/并发/超时、异常销毁重建、工厂异常、TTL、冷启动单实例、同实例串行、close 后拒绝等。

## 4. 验证记录

项目 `.venv`（Python 3.12.14），均使用 `-p no:cacheprovider`。

| 命令 | 结果 |
| --- | --- |
| `python -m pytest tests/test_runtime.py -q -p no:cacheprovider`（新回归加入后、跨选项用例加入前） | **15 passed in 0.40s** |
| `python -m pytest tests/test_runtime.py tests/test_runtime_integration.py tests/test_gui.py -q -p no:cacheprovider`（最终代码） | **57 passed in 1.54s** |
| 逐文件计数（最终工作树） | `tests/test_runtime.py` 16、`tests/test_runtime_integration.py` 5、`tests/test_gui.py` 36 |
| `python -m pytest -q -p no:cacheprovider`（最终代码的全量） | **1032 passed, 2 skipped, 2 xfailed, 3 warnings in 19.38s** |

说明：基线时三个指定测试文件合计 33 passed（`test_runtime.py` 11、`test_runtime_integration.py` 5、`test_gui.py` 17）。测试期间 `tests/test_gui.py` 被**其他并行任务**扩充到 36 个用例（本任务只改 `src/runtime.py` 与 `tests/test_runtime.py`，未触碰 `test_gui.py`）；因此定向合计为 57、全量为 1032。全量中 3 条 warning 为既有 `calibration.py` 的 `numpy.trapz` DeprecationWarning。测试日志仅写到系统临时目录，未新增仓库跟踪外文件。

另做了一次未提交的并发压力探针（仅内存 monkeypatch `runtime.load_llm_settings`，不写仓库）：8 个 worker 各 80 次请求 + 1 次最终请求，期间每约 0.5ms 切换一次配置（含 `force_mock` 随机变化）。结果：**641 次请求，0 异常、0 超时、0 容量错误、0 destroy 错误；630 creates、68 hits、629 destroys、destroy 后余 1 个缓存项；最终请求拿到的是最终配置的 pipeline（模型/Key 均为最终值），结束后 `pool_size == 1`**。该探针表明配置高频切换时旧实例全部被回收且没有泄露或错误复用。

## 5. 边界与未覆盖

- 摘要覆盖的是任务指定的六个生效字段。`SAFETY_LLM_TEMPERATURE`、`SAFETY_LLM_MAX_TOKENS`、`SAFETY_LLM_REASONING_EFFORT`、`SAFETY_LLM_TIMEOUT`、`SAFETY_LLM_RATE_LIMIT_RETRIES`、`SAFETY_LLM_DIRECT_HOSTS` 等非 GUI 设置不在本次缓存键范围；运行中修改它们仍不属于“保存新 API/模型配置”即时生效的保证范围。
- `load_llm_settings` 对损坏/不可读配置文件仍沿用既有回退（默认设置）；若配置文件写入一半或损坏，摘要会落到默认值而非报错，这是既有 loader 的语义。
- 保存配置后若先前已有旧配置请求在排队，该请求可能按其启动时读到的旧快照创建临时的旧配置实例；新配置请求仍不会复用它，并会在下一次未命中时把它退役。这是请求级配置快照与并发保存的固有竞态。
- GUI 保存路径 `app/server.py` 与连接测试未修改；本次只修 `PipelinePool` 缓存复用，不改变“连接测试只测文本、不代表视觉可用”的既有边界。
- 未调用真实模型/视觉端点；所有回归均为确定性 fake pipeline。

## 6. 文件变更

- `src/runtime.py`：+65 / -7 行（`git diff --numstat`）：LLM 摘要、缓存键末段、旧项退役、被顶替的创建路径处理、文档字符串更新。
- `tests/test_runtime.py`：+349 / -0 行：`json` 导入、测试 helper/fixture、5 个新回归用例。
- `reports/fusion/pipeline_pool_llm_cache.md`：本报告（未纳入 git 暂存）。
