# 多 API Key / 多模型档案（r888）

> 适用版本：`src/model_profiles_r888.py` · 存储 `configs/llm_profiles.json`（**含明文 Key，已 gitignore**）
> 相关：`tests/test_model_profiles_r888.py`、`reports/fusion/qa/MULTIMODEL_r888.md`（含 UI 接线清单）

## 1. 一句话

一个档案 = 一个 API Key + 一个端点/模型 + 三类用途开关。可以加很多个档案，按用途分别多选：

| 用途 `tasks` | 中文 | 说明 |
| --- | --- | --- |
| `recognition` | 图像识别（bbox） | 看图片产出识别结果/框的模型，可多选 |
| `risk` | 风险分析 | 做风险分析的模型，可多选 |
| `orchestrator` | 统筹调度 AI（可选） | 只用于反馈→prompt 提案、路由/兜底决策等辅助；**不配也能跑**，主调度仍是本地确定性代码，不是 bbox/risk 的替代 |

同一档案可同时勾多个用途（例如「两者都做」= `recognition+risk`；也可再加 `orchestrator`）。**GUI 模型设置页分三块**：「识别模型（可多选）」「风险分析模型（可多选）」「统筹调度 AI（可选，可多选）」，每块列表都支持勾选 / 测试 / 删除。

## 2. 文件与安全

### 2.1 存储结构

`configs/llm_profiles.json`（schema `llm_profiles_v1`）：

```json
{
  "schema": "llm_profiles_v1",
  "profiles": [
    {
      "id": "p_3f9a1c2b7d10",
      "name": "我的 DeepSeek",
      "provider": "openai",
      "base_url": "https://api.deepseek.com/v1",
      "model": "deepseek-chat",
      "api_key": "sk-……（明文）",
      "protocol": "openai",
      "tasks": {"recognition": true, "risk": true, "orchestrator": false},
      "enabled": true,
      "created_at": "2026-12-21T10:00:00+00:00",
      "updated_at": "2026-12-21T10:00:00+00:00"
    }
  ],
  "active_default": "p_3f9a1c2b7d10"
}
```

- `provider` ∈ `openai / anthropic / commandcode / zhipu / kimicode / ollama / custom`。
- `protocol` ∈ `openai / anthropic`；`add_profile` 省略时自动推断：provider 是 `anthropic`（含别名 `claude`）、base_url 主机是 `anthropic.com` 或其子域、或路径以 `/messages` 结尾 → `anthropic`；其余 → `openai`。也可显式传 `protocol` 覆盖。
- `enabled` 是用户开关；`tasks` 三项全 `false` 时自动标 `enabled=false`。
- `active_default` 只是 UI 默认选中的档案，**不改变** `profiles_for()` 的候选顺序（顺序 = 保存顺序，稳定）。
- 旧文件缺 `orchestrator` 时按 `false` 读入（向后兼容 r888 最初的两任务版）。

### 2.2 安全提醒（务必读）

> **`configs/llm_profiles.json` 里是明文 API Key。**
> - **不要提交 git、不要贴到聊天/报告/截图、不要发给别人或第三方。** `.gitignore` 已加 `configs/llm_profiles.json` 与 `configs/llm_profiles.json.*`（覆盖原子写临时文件和 `.bak`）；`git check-ignore` 已验证。
> - 本模块**不提供任何 Key**，也不读取 `.env` / 环境变量写进这个文件；Key 只能由用户自己填。
> - Key 一旦泄露：立即去对应平台**吊销/轮换**，再在档案里更新（传新 `api_key`）。
> - 导出配置、发问题截图、备份整个目录之前，先删掉/打码 `configs/llm_profiles.json*`。
> - 文件权限：POSIX 下写为 `0600`（仅属主可读写）；Windows 下依赖本机用户目录 ACL，请勿放在共享盘/公共机器。
> - 本模块的 `public_state()` / `list_profiles()` / `profiles_for()` / `get_profile()` 默认 **绝不回显 Key**：只给 `api_key_masked: "***"` 与 `has_key: true/false`。日志只记 id / provider / protocol / 任务 / 是否 enabled / 是否有 key。
> - 删除档案时，主文件、`.bak` 备份、临时文件里的该 Key 都会被清除；Key 轮换/清空时旧 `.bak` 里对应 Key 也会被清空。**但文件系统/SSD 不保证物理擦除**；若 Key 已泄露，仍应到平台吊销。
> - 远端端点建议用 `https://`；`base_url` 不允许内嵌用户名/密码。本机 Ollama 可用 `http://localhost:11434/v1`。

### 2.3 原子写 + 备份

- 每次写：锁内读改写 → 同目录临时文件 → `fsync` → `os.replace` 原子替换。
- 写前把上一版写到 `configs/llm_profiles.json.bak`（只保留最近一份，`0600`）。
- 删除档案 / 换 Key / 清空 Key 时，备份中对应 id 的 `api_key` 会被清空；不会出现“主文件删了、备份里还留着旧 Key”。
- 备份只用于恢复上一版**配置结构**，不保留被轮换/删除的 Key。

## 3. 怎么加多个 Key

Python（`sys.path` 里有 `src` 时；或 `from src import model_profiles_r888 as mp`）：

```python
import model_profiles_r888 as mp

# 第 1 个：OpenAI 兼容端点，做识别 + 风险
p1 = mp.add_profile(
    name="我的 DeepSeek",
    provider="openai",                       # 或 "custom" / "zhipu" / "commandcode" / "kimicode" ...
    base_url="https://api.deepseek.com/v1",
    model="deepseek-chat",
    api_key="sk-你的第一个key",
    tasks={"recognition": True, "risk": True},   # orchestrator 缺省 False
)
# p1 是 public view：不含 api_key，只有 api_key_masked="***" / has_key=True

# 第 2 个：Anthropic 协议（协议自动推断为 anthropic）
p2 = mp.add_profile("Claude 识别", "anthropic", "https://api.anthropic.com",
                    "claude-sonnet-4-5", "sk-ant-你的第二个key", tasks="recognition")

# 第 3 个：只做统筹调度 AI（可选；不勾识别/风险）
p3 = mp.add_profile("调度助手", "openai", "https://api.openai.com/v1",
                    "gpt-5-mini", "sk-你的第三个key", tasks="orchestrator")

# 第 4 个：本机 Ollama，无 Key 可用
mp.add_profile("本机 Ollama", "ollama", "", "qwen2.5vl:3b", "", tasks="recognition")
# provider=openai/anthropic/ollama 且 base_url 留空时会用默认地址
```

`add_profile(name, provider, base_url, model, api_key="", protocol=None, tasks=None, *, path=None, config_path=None, id=None, enabled=None)`：

- `protocol` 省略 → 推断；显式传入必须是 `openai` / `anthropic`。
- `tasks` 省略 → `recognition=true, risk=true, orchestrator=false`；可传 dict、任务名列表、`"recognition,risk"`、`"both"`（识别+风险）、`"all"`（三项全开）、`"none"`。
- `id` 省略自动生成 `p_<12位hex>`；显式 `id` 重复会报错。
- 返回 **public view**：`id/name/provider/base_url/model/protocol/tasks/enabled/created_at/updated_at/api_key_masked/has_key/selected_tasks/usable/warnings`，**绝不含 `api_key`**。
- 查看全部（安全，无 Key）：`mp.public_state()`；`mp.list_profiles()`；`mp.summary()`；`mp.get_profile(id)`。
- 仅内部需要明文时：`mp.get_profile(id, include_key=True)` / `mp.load_profiles()`——不要打印、不要回传给前端。

`base_url` 校验：必须 `http://` 或 `https://` 且带主机名；拒绝空白/控制字符/反斜杠/用户名密码/查询串/`#`；末尾 `/` 自动去掉。

## 4. 怎么勾任务（给用户选开关）

三类用途都可以多选；同一模型可以勾多个。**勾选即启用**：

```python
# 全量设置三类开关（GUI 三个勾选框直接映射）
mp.set_tasks(p1["id"], recognition=True, risk=True, orchestrator=False)
mp.set_tasks(p3["id"], recognition=False, risk=False, orchestrator=True)  # 只做统筹调度
mp.set_tasks(p2["id"], recognition=True, risk=False)  # orchestrator 省略 → 保留原值

# 只开/关一个档案（不改变任务勾选）
mp.set_enabled(p2["id"], False)
mp.set_enabled(p2["id"], True)

# 按用途取模型（public view，无 Key；顺序 = 保存顺序，稳定）
mp.profiles_for("recognition")   # enabled 且勾了 recognition
mp.profiles_for("risk")
mp.profiles_for("orchestrator")
```

语义：

- 只要三类里**至少一项为 `true`** → `enabled=true`（调 `set_tasks` 时）；`set_enabled(True)` 也可重新启用。
- 三项**全 `false`** → 允许保存，但自动 `enabled=false` 并带 `warnings`；不会出现在任何 `profiles_for(task)` 里。此时 `set_enabled(True)` 无效（保持 disabled 并警告），必须先勾至少一个任务。
- `enabled=false` 但任务仍勾着 → 三类都查不到；重新 `set_enabled(True)` 即恢复。
- **`orchestrator` 是可选角色**：没有任何档案勾它也能跑（主调度 = 本地确定性代码）；勾了它只是多给“反馈→prompt 提案 / 路由/兜底决策”等辅助用途，不改变 bbox/risk 的确定性判定链路。
- 计数：`mp.summary()` → `total/enabled/disabled/recognition/risk/orchestrator/both/all_three/neither/with_key/active_default`；任务计数只算 `enabled` 且勾了该任务的档案。`both` = 识别+风险都勾（不要求 orchestrator）；`all_three` = 三项都勾。

## 5. 怎么删除（撤销 Key 用途）

```python
mp.delete_profile(p1["id"])     # 返回被删档案的 public view（无 key）
```

删除会：

1. 从 `profiles` 移除该档案；`profiles_for()` / `to_dispatcher_candidates()` / 调度候选立刻不再包含它 → 该 Key 的用途即撤销；
2. 重写 `configs/llm_profiles.json`，**主文件里不再有该档案及其 `api_key`**；
3. `.bak` 备份里该 id 的 `api_key` 同时清空（旧 Key 不会留在备份里）；
4. 若它是 `active_default` → 改成剩余第一个；删到空 → `active_default=null`、`profiles=[]`，**允许**；
5. 删空后再次 `load_profiles()` **不会**从旧 `llm_config.json` 自动复活；只有显式 `migrate_from_llm_config(force=True)` 才重建 `default`。

找不到 id 抛 `ProfileNotFound`（`ProfileError` 子类）。删完可 `mp.summary()` 确认 `total=0`。

> 轮换 Key：`mp.update_profile(id, api_key="sk-新key")`；清空并停用：`mp.update_profile(id, clear_key=True)`。
> 传掩码 `"***"` / `"********"` / 空串给 `api_key` 都表示“不改 Key”，不会被掩码覆盖真 Key。

## 6. 首次迁移（从旧的模型设置）

- 档案文件**不存在**时首次 `load_profiles()`：若同目录 `llm_config.json` 有配置 → 自动生成 `id="default"` 的档案（name「默认模型（迁移自模型设置）」），`tasks={recognition:true, risk:true, orchestrator:false}`，`active_default="default"`。**原 `llm_config.json` 只读、字节不变**。
- 生成后不再自动迁移/覆盖：之后修改 `llm_config.json` 不会改档案；已有档案时 `migrate_from_llm_config()` 返回 `reason="store_exists"`；用户删空后返回 `store_empty`。
- 只从 `llm_config.json` 的 `api_key` 字段迁移；**不会**把 `.env` / 环境变量里的 Key 写进新文件。
- 旧配置缺 model / 坏 JSON / 空配置 → 生成空档案（`profiles=[]`），不崩溃、不破坏旧文件；`reason` 分别为 `invalid_llm_config` / `empty_llm_config` / `no_llm_config`。未知 provider 归 `custom`。
- 需要重新导入：`mp.migrate_from_llm_config(force=True)`（仅当档案为空时生效；已有档案永不覆盖）。

## 7. 接调度器 / 识别 / 风险 / 统筹

```python
# 1) 按用途给 dispatcher/route（含 key，但 repr/str/json.dumps 不出现 key）
cands = mp.to_dispatcher_candidates("recognition")
c = cands[0]
c["api_key"]                 # 可取到（内部用）
repr(c)                      # ProfileCandidate({... 'has_key': True ...})，无 key
c.to_settings(include_key=True)   # 完整 settings dict；c.to_settings(include_key=False) / c.redacted() 返回 ***
# 字段：id/profile_id/name/provider/base_url/model/protocol/image_format/tasks/enabled/source/has_key
# require_key=True 时跳过“无 key 且非本机”的档案；本机 Ollama 允许无 key

# 2) 直接生成 r880 的 VisionBackend（按档案 protocol 选类，不发请求）
backends = mp.to_dispatcher_backends("recognition")   # OpenAICompatBackend / AnthropicBackend / LocalBackend
# 可直接交给 Dispatcher；顺序与档案保存顺序一致

# 3) 构造 llm.py 的客户端（同步调用 / analyze_image / complete_json 等）
llm = mp.build_llm_callable(p1["id"])                  # 按 protocol → OpenAICompatibleVisionLLM / AnthropicVisionLLM
llm = mp.build_llm_callable(public_view)               # 传 public view 也行：按 id 重读 key
# 远程无 key → ProfileError（消息不含 key）；本机无 key → 用占位 key
# 显式 protocol="openai" 即使 base_url 像 Anthropic 也走 OpenAI 类（尊重档案设置）

# 4) 给 POST /api/profiles/<id>/test 用：一次最小 JSON 探活，错误文本脱敏
mp.probe_profile(p1["id"])   # → {"ok": bool, "profile_id", "model", "protocol", "latency_ms", "error"?}
```

`profiles_for(task)` 返回 public view（无 key）——不要拿它去读 `api_key`；要带 Key 的候选请用 `to_dispatcher_candidates(task)`。

## 8. API 速查

| 函数 | 作用 |
| --- | --- |
| `load_profiles(path=None, config_path=None)` | 读原始数据（**含 key，内部用**）；首次自动迁移 |
| `save_profiles(data, path=None, *, backup=True, redact_ids=())` | 校验 + 原子写 + 备份；`redact_ids` 的 key 在备份中清空 |
| `public_state(path=None)` | `{schema, profiles(public), active_default, summary}`，给 `GET /api/profiles` |
| `list_profiles()` / `get_profile(id, include_key=False)` | public view 列表 / 单个 |
| `add_profile(name, provider, base_url, model, api_key="", protocol=None, tasks=None, *, id=None, enabled=None, path=None, config_path=None)` | 新增；返回 public view |
| `update_profile(id, *, name=None, provider=None, base_url=None, model=None, api_key=None, protocol=None, tasks=None, enabled=None, clear_key=False, path=None, config_path=None)` | 局部更新（换端点保留 Key 有守卫，见 §2.2 / 报告） |
| `delete_profile(id)` | 删除档案 + Key（含备份脱敏）；返回被删 public view |
| `set_tasks(id, recognition, risk, orchestrator=None)` | 设置三类开关；`orchestrator=None` 保留原值 |
| `set_enabled(id, enabled)` | 启/停（全不勾任务时拒绝启用） |
| `set_active_default(id)` | 设置 UI 默认选中（不改候选顺序） |
| `profiles_for(task)` | 按用途过滤（enabled + tasks[task]），稳定顺序，public view |
| `to_dispatcher_candidates(task, *, require_key=False)` | dispatcher 候选（含 key；repr/JSON 脱敏） |
| `to_dispatcher_backends(task, *, timeout=120, max_tokens=1024, require_key=True)` | 构造 r880 后端列表 |
| `build_llm_callable(profile_or_id, *, timeout=120, max_retries=2, rate_limit_retries=6)` | 构造 llm.py 客户端 |
| `probe_profile(id, *, timeout=20)` | 最小探活 + 脱敏结果 |
| `summary()` | 计数（见 §4） |
| `migrate_from_llm_config(path=None, config_path=None, *, force=False)` | 迁移旧配置（默认只首次/空档案 force 才生效） |
| `infer_protocol(provider, base_url)` / `validate_base_url(url)` / `public_view(profile)` | 纯函数 |

**换端点守卫（重要）**：`update_profile(id, base_url=...)` 若 `scheme://host:port` 变了且本次没传新 `api_key` → 旧 Key 自动清空、档案停用并 warning，避免把旧 Key 发到新端点；同源只改路径则保留 Key。换端点请同时传新 Key（可加 `enabled=True`）。

## 9. GUI 接线（详见 QA 报告 §7）

模型设置页加「多模型 / API Key 管理」，分三块：
1. **识别模型（可多选）** — `recognition`；
2. **风险分析模型（可多选）** — `risk`；
3. **统筹调度 AI（可选，可多选）** — `orchestrator`（不配也能跑，主调度仍是本地确定性代码）。

每块列表展示 `name / model / base_url / api_key_masked / has_key / enabled`，提供勾选、测试、删除；新增/编辑表单含 `name/provider/base_url/model/api_key/tasks/enabled`；编辑时 Key 只显示 `***`，用户不改就不传 `api_key`（或传 `***`）。接口：`GET /api/profiles`、`POST /api/profiles`、`PATCH /api/profiles/<id>`、`PATCH /api/profiles/<id>/tasks`、`POST /api/profiles/<id>/test`、`DELETE /api/profiles/<id>`。服务端直接把 `public_state()/add_profile/update_profile/delete_profile/set_tasks/probe_profile` 接上即可，**不要把原始 `load_profiles()` 返回给前端**。

## 10. 边界 / 限制

- 明文存储（用户明确要求 Key 写进文件）；**未做**加密/KMS/系统钥匙串。
- 线程锁只在单进程内生效；多进程同时写同一文件未做跨进程文件锁（当前 GUI 单进程足够）。
- 每个档案 `image_format` 固定 `data_uri`（OpenAI 兼容标准；智谱当前配置也是 data_uri）；暂不支持逐档案 `base64` 开关。
- 迁移只做一次；不读取环境变量 Key；不把旧 `llm_config.json` 删除或改写。
- 本模块不调用真实 API；`probe_profile` 是唯一会发请求的辅助（由 UI 测试按钮触发）。
- `orchestrator` 只定义“勾选/过滤/计数/候选”能力；**模型实际如何被反馈微调/路由消费由后续接入决定**，本模块不改主流程。
