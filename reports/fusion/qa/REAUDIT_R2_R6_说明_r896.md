# R2–R6 复审与修复说明（2026-12-22）

> 本文说明 v2.2（`ca4d603`）之后这一轮「反复复审 → 修复 → 再复审」做了什么、修了什么、还剩什么。

## 1. 为什么要做

v2.2 的 28 路审计（430 条）修完并全量 4294 passed 后，用户要求「修完再查，直到连续两遍找不到 bug」。
于是从 `ca4d603` 起又做了多轮**独立逐行复审**（R2→R6），每轮找新 bug → 修 → 跑全量 → 下一轮复审
（复审员只读，不改生产代码；每条都带复现探针）。

## 2. 轮次与结果

| 轮 | 对象 | 新增 | 修复 | 说明 |
|---|---|---:|---:|---|
| R2 | server（4 段）/ UI（4 段）/ src 12 分区 | P1 18 / P2 83 / P3 25 | 全部 P1 + 绝大多数 P2 | 见 `reports/fusion/qa/reaudit2/` |
| R3 | 补审 R2 缺的 llm / fusion / reporting + facts / feedback / experience | 48（P2 25 / P3 23） | P2 25 + 1 P3 | 29245 行逐行；见 `reaudit3/` |
| R4 | 复审 R3 修复 | 15（P2 9 / P3 6） | 14 | 见 `reaudit4/` |
| R5 | 复审 R4 修复 | 9（P2 3 / P3 6） | 7 | 见 `reaudit5/` |
| R6 | 复审 R5 修复 | 7（P2 3 / P3 4） | 5 | 见 `reaudit6/` |
| R7 | 复审 R6 修复 + R2 遗留 P2 | 14（P2 6 / P3 8） | P2 6 全修 + 1 P3 | 见 `reaudit7/` |
| R8 | 复审 R7 修复 | 8（P1 1 / P2 4 / P3 3） | P1 1 + P2 3 | 见 `reaudit8/` |
| R9 | 复审「全部修好」批次 | 17（P2 4 / P3 13） | P2 4 + P3 6 | 见 `reaudit9/` |
| R10 | 复审 R9 修复 | 7（P2 3 / P3 4） | 全部 7 条 | 见 `reaudit10/` |
| R11 | 第二遍全面复审（server 全文 / ui 全文 / src core / eval-lab） | 22（P2 11 / P3 11） | 全部 22 条 | 见 `reaudit11/` |

各轮发现都是 P2/P3 级（R3 之后没有 P0/P1）。R3 起补上了之前因限流没读的 3 个 src 分区
（llm / fusion / reporting）。

## 3. 修了什么（按主题）

**安全 / 隐私**
- 远程 `http://` 会明文发 API Key 与图片：settings、server 校验、model_roles、registry kind=api/local_endpoint、
  env 覆盖、build_vision_llm、backend_from_llm_settings 全部拒绝（本机回环 http 与
  `SAFETY_ALLOW_PRIVATE_LLM=1` 仍可）。
- URL 打码：`?token=`/`&pass=` 脱敏；密码含 `/ ? #`、数字端口的畸形 URL、query/fragment 里 `@` 的畸形串都打码
  （宁可多打码：合法 URL 的 path/query 带 `@` 会被改坏，已知 P3）。
- 其他：设置测试重定向泄漏、retention 预览 token 一次性校验、evidence 锁序与事务、
  guard 表外 flags 崩溃、gateway/adapter 的 fail-closed 缺口等。

**正确性 / 数据**
- calibration 空报告 P(风险)=0、RISK_TYPES 补 2 类；load_bench 顶层 list；pilot 实测 token 预估（库 + CLI）；
  external_agreement 非有限 κ 写 null + `degenerate_kappa`。
- 证据/复核：judge 逐 claim、guard needs_human 不得被规则升级、withdrawn case 不再进入反馈、
  undo 级联撤回的 ledger 镜像不再计入、注入样本隔离作用于返回工件。
- 融合/规则/主链/模型：temporal 状态优先、inventory 证据去文件名、judge abstain、claim 未解析→人审、
  local_only host 校验、env key 引用保持、rules 的 OCR/距离/年龄/PPE 边界等。

**并发 / 停止 / 资源**
- streaming close 不再被满队列+sink 阻塞；迭代源 stop() 可打断；JobRuntime stop() 可打断阻塞 reader；
  成本护栏移到 next() 之前；orchestrator 幂等缓存不再逐出；checkpoint 只存 queue 长度（O(n)）。
- knowledge_base 跨进程文件锁（thread-local 可重入，build() 自身也拿锁）。
- runtime `_checkout` 每轮重算 LLM 配置摘要；risk_forecast 原子写 + replace 重试。

**UI**
- duty 告警改读 SQL 端点、retention 预览失效/409、prefsDirty、settings/inventory 迟到 GET 保护、
  clear-key 刷新状态、bbox 批准失败不清卡、pending YOLO 纠错多条可逐条批准等。

## 4. 验证

- 全量：`.venv\Scripts\python.exe -m pytest tests -q --tb=short` →
  **4397 passed / 2 skipped**（`reports/fusion/qa/full_pytest_r6_after_fixes.txt`）。
  基线 `ca4d603` 是 4294 passed。
- 每轮修复都配了回归测试（`tests/test_r2_*`, `tests/test_r3_*`, `tests/test_r4_*`）。
- 复审报告与探针：`reports/fusion/qa/reaudit2..7/`，每份含表格、行号、复现、修法。

## 5. 还没做的（如实记录）

- **R2-UI4-04**（P2）：fusion `run_artifacts` 记录的 Markdown 下载仍走 `/api/report/<sample_id>`（只搜
  reports/sessions）→ 404 退前端简化版。
- **R2F-01**：active_evidence_rule_evaluator 的 generic spill 液体自证，既有 6 个契约测试锁定该行为 →
  wontfix（设计边界，默认 off 的 shadow 原型）。
- 若干 P3（不影响主流程，逐条列在 `reaudit3/4/5/6` 的 closure 文档）：
  e.g. `SAFETY_ALLOW_PRIVATE_LLM` 只在 settings 路径生效、forecast replace 重试挡不住仍开着的句柄、
  `_is_intranet_host` 不认 `::1`、override_env="false" 当 True、main.py evaluate 重名覆盖、
  evolution_v2 gate macro 口径、POSIX flock 无超时、锁路径依赖 TEMP 等。
- 连续两轮零新增尚未达成：R6/R7/R8/R9 都仍有新发现。R9 之后剩 R9-A-06、R9-B-02..06、R6-B-02、R2F-01 未修。

## 6. 怎么复跑

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\.venv\Scripts\python.exe -m pytest tests -q --tb=short
# 复审探针
.\.venv\Scripts\python.exe reports\fusion\qa\reaudit3\probes\repro_r3_src_llm.py
```


## 5. R10 / R11（第二遍全面复审）

- R10：复审 R9 修复，7 条全修（`reaudit10/R10_CLOSURE_r896.md`）。
- R11：**第二遍全面复审**——不再只看 diff：server 8057 行、ui 7458 行、src core 12 文件、
  src eval-lab 20 文件，四路独立复审员逐段读源码并写可执行探针，新增 22 条（P2 11 / P3 11）全部已修
  （`reaudit11/R11_CLOSURE_r896.md`，含 22 条逐条处置）。
- 仍未闭合的遗留 P3：R9-A-06、R9-B-02..06、R6-B-02、R2F-01。
