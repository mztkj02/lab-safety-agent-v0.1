# Release 只读轻量审计

- 审计时间：2026-12-18 10:52 +08:00；最后更新 10:53 +08:00（快照；工作树仍在变化）
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 范围：`reports/release/`、`plugins/dsh-team-chat/`，以及发布/推送/回滚所直接依赖的 README、requirements、Git 同步脚本和验收指针
- 约束：未跑 GPU、未跑全量 pytest、未重跑 blind_v1、未改核心代码、未执行 Git 推送
- 总体裁决：**当前发布物不可交付、当前仓库不可直接推送；项目整体安全验收仍为 NO-GO。**

## 1. 结论摘要

| ID | 级别 | 发现 | 关键证据 | 影响 |
|---|---|---|---|---|
| B1 | **BLOCKER** | 发布哈希校验失败，归档是旧快照且缺插件 | `verify_release.py` 实跑 6 个文件哈希不匹配；zip 25 项、`plugin_entries=0` | 交付包与磁盘发布视图不一致 |
| B2 | **BLOCKER** | GitHub 同步清单不安全，未使用显式 allowlist | 模拟 `github_sync_plan.local_files()`：61,569 文件 / 2.51GB；包含 `.venv/`、`configs/llm_config.json`、`tmp_*`、大体积数据与报告 | 可能推送凭据文件、第三方图片、缓存和超大文件 |
| B3 | **BLOCKER** | 源码级回滚不可复现，且没有已批准 known-good 目标 | `ROLLBACK.md:86` 声称恢复“已归档的 tracked diff”，但目录无 `.diff/.patch`；当前策略 `approved=false` | 回滚文档无法按描述执行 |
| B4 | **BLOCKER** | 当前环境依赖检查失败 | `pip check`：`ultralytics-platform 0.1.129 requires httpx, which is not installed` | 不能声称发布环境依赖一致 |
| M1 | **MUST-FIX（已修复，待重建验证）** | 证据索引相对路径整体错一层 | release-packager 已补正；复跑路径检查 0 缺失 | 旧 manifest/zip 仍含旧版索引 |
| M2 | **MUST-FIX** | 验收报告内部哈希与实物不一致 | `acceptance_status.md:211` 的 ChemEq25 SUMMARY 为 `891b...`，实物为 `e33f...` | 证据链存在矛盾 |
| M3 | **MUST-FIX** | 根 README 有过时/夸大表述 | `README.md:13` 称“已接入传感器融合”，验收报告为 unavailable；`README.md:414` 称无 torch/ultralytics | 公开仓库首页会误导验收 |
| M4 | **MUST-FIX** | 快速开始缺少虚拟环境创建步骤 | `README_RELEASE.md:45`、`RUN_COMMANDS.md:12` 直接调用 `.venv\Scripts\python.exe` | 干净机器无法按文档起步 |
| M5 | **MUST-FIX** | 插件 @ 候选列表有 8 个可复现缺陷 | `reports/team_chat/autocomplete_audit.md`：12 PASS / 8 FAIL | 不能宣称候选交互已完整验收 |
| M6 | **MUST-FIX** | 插件定向消息语义未实现 | `index.js:103-120` 的 `to` 只参与显示，仍广播全部 descendants | 与“定向消息”文档不符 |
| M7 | **MUST-FIX（已修复，待重建验证）** | 打包脚本会纳入 `__pycache__`/`.pyc`，checksum 文件带 BOM | 脚本已排除缓存、目录已清理、BOM 已移除 | 旧 manifest/zip 仍为旧快照 |
| M8 | **MUST-FIX** | `check_env.py` 有警告仍返回 0 | `scripts/check_env.py:48-49` | 不能把 exit 0 当作环境就绪门禁 |

## 2. BLOCKER 详情

### B1 发布哈希与归档完整性

实跑：

```powershell
.\.venv\Scripts\python.exe reports\release\verify_release.py
```

结果：`hash_verification=FAIL`，72 个受检文件中有 6 个发布文件哈希不匹配：

- `build_release_manifest.py`
- `DELIVERY_CHECKLIST.md`
- `evidence/INDEX.md`
- `GUI_AND_TEAM_CHAT.md`
- `README_RELEASE.md`
- `verify_release.py`

归档检查：

- `lab-safety-agent-week1-release-20261218.zip` 的 SHA256 与 `.zip.sha256` 一致，说明不是简单传输损坏，而是**旧快照**。
- zip 仅 25 项，`plugins/dsh-team-chat/` 条目为 0。
- zip 缺 `SEVEN_DAY_SUMMARY.md`、`package_release.py`；zip 内上述 6 个文件也与磁盘内容不一致。
- `release_manifest.json` 没有 `plugin_files` 段，因此 `package_release.py:56-59` 的插件校验会空过。
- `release_manifest.json` 的 `release_files` 也未覆盖 `SEVEN_DAY_SUMMARY.md`、`package_release.py`；当前 verifier 只检查“清单中列出的文件”，无法发现未列交付物缺失。

**必须动作：**最终 freeze 后重新生成 manifest → SHA256SUMS → zip → checksum，并复跑 verifier；另做一次 zip 条目与磁盘逐文件比对，确认插件 9 个源文件存在且哈希一致。

### B2 GitHub 推送清单与凭据边界

`.gitignore` 正确忽略 `.env`、`configs/llm_config.json`、模型权重等，但 `scripts/github_sync_plan.py` **不读取 `.gitignore`**，使用的是不完整的 denylist。只读模拟 `local_files()` 得到：

| 顶层目录 | 文件数 | 字节数 |
|---|---:|---:|
| `.venv` | 20,988 | 312,101,520 |
| `data` | 31,964 | 1,100,228,477 |
| `reports` | 7,962 | 1,016,485,746 |
| 合计 | **61,569** | **2,512,942,839** |

清单还包含：

- `configs/llm_config.json`（被 `.gitignore` 忽略的凭据承载文件；审计时存在，但未检测到非空秘密字段）
- `tmp_chemist_eye_5/`、`tmp_ds_lowap_a/`
- `data/chemeq25/chemeq25_v3.zip`（约 146MB）、`chemeq25_v5.zip`（约 147MB）
- 多个 100MB 以上的 `reports/rfdetr_ab/*.pkl`

静态高置信度扫描在 `reports/release/`、`plugins/dsh-team-chat/` 和现有 zip 中未发现 OpenAI/GitHub/AWS/私钥样式泄漏；3 张当前 GUI 截图也未显示明文凭据。但**扫描没命中不等于推送清单安全**：同步脚本会把指定为敏感的文件名纳入计划。

另有两项推送工具风险：

- `scripts/github_device_push.py:128-138` 支持 `--token` 把 PAT 放进命令行，并自行提示 token 已出现在聊天记录；进程命令行/历史记录可能泄露。
- 同文件 `50-56`、`109-114` 关闭 TLS 证书校验并把 token 嵌入 URL；不应作为公开仓库发布流程。

**必须动作：**改为显式 allowlist（只允许 `src/`、`app/`、`ui/`、`tests/`、`scripts/`、`configs/*.example.json`、批准的文档/清单等）；对最终 plan 做 secret scan、大小上限和人工逐项 review；未完成前禁止 `git add .` 或运行现有同步脚本。审计未执行推送。

### B3 回滚不可复现

- `ROLLBACK.md:86` 要求按 `release_manifest.json` 的 diff hash 恢复“已归档的 tracked diff”，但 `reports/release/` 中没有 `.diff` 或 `.patch`。
- manifest 记录打包时 diff 为 `e574bdc...`；审计时当前 tracked diff 已变为 `5fe541ab...`，说明工作树在打包后继续变化。
- 当前 `configs/strategy_current.json:11-14` 为 `pending_api_evaluation`、`approved=false`；历史策略文件没有可证明的 `approved=true` known-good 目标。
- `reports/acceptance/last_pass.json` 与 `rollback_pointer.json` 使用 `D:\XHHinfo\...` 绝对路径，迁移机器后失效。

**必须动作：**在 freeze 提交上归档 tracked diff 和未跟踪交付物内容哈希；明确一个经过批准的 known-good 版本（或明确当前没有）；验收指针改为相对路径或带解析规则。

### B4 依赖一致性

```powershell
.\.venv\Scripts\python.exe -m pip check
```

结果 exit 1：

```text
ultralytics-platform 0.1.129 requires httpx, which is not installed.
```

`requirements-resolved.txt` 只有 `httpx2==2.16.0`，没有 `httpx`。此外该文件是 `pip freeze` 快照，不是跨平台 lockfile，且包含 Git 来源依赖：

```text
clip @ git+https://github.com/ultralytics/CLIP.git@7ffa84b...
```

在本机 GitHub 直连受限的环境下，不能把该快照当作可直接复现的安装清单。

**必须动作：**修正依赖或明确移除不需要的 `ultralytics-platform`，直到 `pip check` 通过；提供受限版本/哈希的 lockfile，或明确 freeze 仅作环境记录。

## 3. MUST-FIX 详情

### M1 证据索引路径

**状态：已由 release-packager 修复，待最终重建。** 原问题为 `reports/release/evidence/INDEX.md` 比发布目录深一层，但外部路径少写了一层 `../`。例如：

- `../../README.md` 实际解析到 `reports/README.md`，应为 `../../../README.md`
- `../chemeq25_v3/SUMMARY.md` 实际解析到 `reports/release/chemeq25_v3/...`，应为 `../../chemeq25_v3/SUMMARY.md`
- `../../plugins/dsh-team-chat/` 应为 `../../../plugins/dsh-team-chat/`

修复后复跑相对路径检查，`reports/release/` 下 Markdown 的 0 个缺失引用。`../MODEL_WEIGHTS_SHA256.txt`、`../images/...` 这类指向发布目录自身的路径保持正确。

### M2 验收哈希矛盾

`reports/team_chat/acceptance_status.md:211`（及 release 快照）记录 ChemEq25 SUMMARY 哈希为 `891b8744...`，但实物与 `evidence/manifest.json` 均为：

```text
e33fe79777b0c637a6b2f6ba39db6f3ae2f17aed8421a0e93512e41005bdecd1
```

需修正文档或说明这是旧版本摘要，不能同时作为当前证据。

### M3 README 表述

`reports/release/README_RELEASE.md` 与 `ACCEPTANCE_SUMMARY.md` 对验收口径总体克制：明确 NO-GO、blind_v1 FAIL、传感器 unavailable、combined opt-in、冻结构建未完成，**未发现把检测器子目标外推为整体通过**。

但根 `README.md` 在公开仓库首页存在过时/误导表述：

- 第 13 行“已接入……传感器融合”与验收报告“sensor provider unavailable”冲突。
- 第 14 行“9.9–15.1 FPS”是旧区间；当前 release 基准为 116 帧 9.711 FPS，且仅为单一 benchmark harness。
- 第 414 行“无 torch / ultralytics”与当前环境快照冲突。
- 首页缺少当前 blind_v1 FAIL / 整体 NO-GO 的醒目提示。

`SEVEN_DAY_SUMMARY.md:11` 的“能稳定触发预期事件”建议改为“单一 benchmark 案例触发预期事件”，避免把单案例结果写成稳定性结论。

### M4 运行命令

通过项：

- `RUN_COMMANDS.md` 中的 `run_acceptance.py`、`benchmark_streaming.py` 参数与脚本 argparse 一致。
- 引用的 `scripts/check_env.py`、`configs/llm_config.example.json`、示例图片、视频、4 个权重和 `start_gui.bat` 均存在。
- `DEPENDENCIES.md` 与 `requirements.txt`、`requirements-streaming.txt` 的声明一致。

问题：

- 快速开始直接使用 `.venv\Scripts\python.exe`，但没有先创建 `.venv`；干净机器会失败。
- `scripts/check_env.py` 对缺依赖、缺模型、空 Key 只记 warning，最后仍返回 0；不能作为发布门禁。
- macOS/Linux 段同样假设 `.venv` 已存在。

建议补充 `python -m venv .venv`（或项目 `scripts/bootstrap.py`），并明确 `check_env.py` 是信息性自检而非严格验收。

### M5 插件候选列表

轻量验证结果：

- `node --check`：`index.js`、`client.js`、`test_broadcast.mjs`、`test_autocomplete.mjs` 均通过。
- `test_broadcast.mjs`：PASS。
- `test_autocomplete.mjs`：**12 PASS / 8 FAIL**。

8 个失败包括：光标在 mention 中间破坏 token、IME Enter 提前插入/发送、发送竞态清草稿/重复 POST、非 ASCII 成员名无法识别、名册缩小后索引越界、候选按钮无 `onClick`、插入多补空格等。详见 `reports/team_chat/autocomplete_audit.md`。至少先修该报告列出的 1–4 项，再宣称 @ 候选交互完整可用。

### M6 插件定向消息与分发声明

- `index.js:103-120` 的 `to` 只影响展示文本，仍向所有 root 的 descendants 广播；文档应改为“仅标签”或实现真正定向投递。
- `package.json` 未声明 `engines.dsh`。按当前 DSH 规则，没有 `engines.dsh`/peer 声明的插件可在任意版本加载；发布说明却写测试版本 `0.3.0-rc.1`。分发时应补明确兼容范围。
- Release 内副本为 1.1.0，原插件目录已为 1.2.0；`package.json` 与 `docs/DETAIL.md` 哈希不一致。要么冻结并明确声明 1.1.0 快照，要么同步后重新哈希。

### M7 打包卫生

- **已修复**：`build_release_manifest.py` 与 `package_release.py` 已排除 `__pycache__`/`.pyc`，`reports/release/__pycache__` 已清理。
- **已修复**：`lab-safety-agent-week1-release-20261218.zip.sha256` 的 UTF-8 BOM 已移除。
- `package_release.py` 先写归档再检查嵌套 zip/插件存在性，失败时可能留下坏归档；建议先验证、写临时文件、原子替换。

以上修复发生在 10:52 快照之后，因此旧 `release_manifest.json` 与旧 zip 仍未反映这些变更；B1 在最终重建前仍然成立。

## 4. 已通过/未发现问题的项目

- 模型、配置和 evidence manifest 中列出的 48 个外部文件哈希均通过 verifier；失败集中在发布目录自身。
- 现有 zip 的 SHA256 与 `.zip.sha256` 记录一致。
- `reports/release/`、插件源码和现有 zip 的高置信度秘密模式扫描为 0；GUI 截图未见明文凭据。
- 插件 Host 路由声明 `auth: 'required'`；客户端使用 same-origin credentials。
- 插件广播测试通过；JavaScript 语法检查通过。
- Release README 明确“交付包不是整体验收通过证书”，未发现验收夸大。

## 5. 建议的最小修复顺序

1. **先冻结范围**：lead 明确是否最终 code freeze；未 freeze 前只修文档/脚本，不生成最终 zip。
2. **修推送门禁**：显式 allowlist + plan secret scan + 大小限制 + 人工 review；禁止现有同步脚本直接运行。
3. **修证据与回滚**：证据索引路径、ChemEq25 SUMMARY 哈希、known-good 目标、相对指针、tracked diff 归档。
4. **修环境与插件**：`pip check` 通过；@ 候选列表 1–4 项缺陷；`to` 语义；`engines.dsh`。
5. **重建发布物**：manifest → SHA256SUMS → zip → checksum → verifier → zip 磁盘逐文件比对。
6. **保持验收裁决不变**：即使打包校验通过，blind_v1 FAIL 仍意味着整体安全验收 NO-GO。

## 6. 本次实际执行的轻量检查

```powershell
.\.venv\Scripts\python.exe reports\release\verify_release.py
.\.venv\Scripts\python.exe -m pip check
node --check plugins/dsh-team-chat/index.js
node --check plugins/dsh-team-chat/client.js
node --check plugins/dsh-team-chat/test_broadcast.mjs
node --check plugins/dsh-team-chat/test_autocomplete.mjs
node plugins/dsh-team-chat/test_broadcast.mjs
```

另执行了只读 zip 元数据/内容比对、Git 状态与 diff 哈希、同步清单模拟、秘密模式扫描和截图检查。未执行 GPU、全量 pytest、浏览器验收、blind_v1 复跑或任何推送。
