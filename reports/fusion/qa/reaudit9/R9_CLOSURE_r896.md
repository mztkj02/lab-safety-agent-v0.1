# R9 复审 · 修复结算（2026-12-22）

R9 复审对象：`9e188e4..ed95ed5` 的「全部修好」批次（R8/R7/R6/R5/R4 遗留 + R3 22 条 P3 + R2-UI4-04）。
3 位独立复审员；报告 `reports/fusion/qa/reaudit9/reaudit9_a.md` / `_b.md` / `_c.md`。

## R9 新增 17 条（P0 0 / P1 0 / P2 4 / P3 13）

| ID | 级别 | 摘要 | 处置 |
|---|---|---|---|
| R9-A-01 | P2 | `_json_safe(result)` 仍逐帧深拷贝全队列 → O(n²) 未闭合 | 已修：懒快照 `_QueueSnapshot`（构造 O(1)，读时 copy），_json_safe 后再挂上 |
| R9-A-02 | P2 | duplicate 的队列快照直接引用内部缓存 dict → 调用方改动污染后续结果 | 已修：懒快照读取时 deepcopy；隔离测试通过 |
| R9-A-03 | P3 | storage 置信度取所有布尔匹配行 max，不要求 evidence/≥0.7 | 已修：只算有 evidence 且 ≥MIN_FACT_CONFIDENCE 的行 |
| R9-A-04 | P3 | KB 锁路径 Path.home() 随 HOME 变 → 仍不互斥 | 已修：锁放 `<root>/knowledge/.lab_kb.lock`（gitignore） |
| R9-A-05 | P3 | home 不存在/只读时锁文件打不开 | 已修：同上（root 内，自动 mkdir） |
| R9-A-06 | P3 | chemical_phase Kuhn 最大基数但不最大分数 | 未修 |
| R9-B-01 | P2 | total-only usage 在 server 重建 usage 时丢 total → CostTracker (0,0) → 预算护栏被绕过 | 已修：server 传 total_tokens；normalize_usage 支持 total-only → (total, 0) |
| R9-B-02 | P3 | env=1 时 profile public_view.usable=False、dispatcher 候选为空 | 未修 |
| R9-B-03 | P3 | model_profiles 仍用旧 local 名单（.localhost/[::] 不一致） | 未修 |
| R9-B-04 | P3 | env=1 时 model_gateway.check_health / add_user_model 仍拒 | 未修 |
| R9-B-05 | P3 | dispatcher `_is_local_url` 不认 *.localhost / host.docker.internal（locality 分类） | 未修 |
| R9-B-06 | P3 | 新 env 门用 os.getenv，不读调用方传入 env 映射 | 未修 |
| R9-C-01 | P2 | risk_forecast 原地覆盖兜底重开 R2-AUX-06 原子性回归 | 已修：撤掉原地覆盖，重试（20×50ms）仍失败就抛 |
| R9-C-02 | P3 | FACT-06 只拒 total==0，注释说「小于预扣不可信」 | 注释已改（provider 的 >0 total 是权威值，既有测试锁定 42<148 接受） |
| R9-C-03 | P3 | subset 在切片之后算 → 恒 False | 已修：切片前记 _total_available |
| R9-C-04 | P3 | 兜底对 legacy fusion 记录 report_id_for_path ValueError → 500 | 已修：try/except ValueError → parent.name/stem |
| R9-C-05 | P3 | 兜底不校验 sample_id → 任意 sample_id + 他人 report_id 可读报告 | 已修：record.sample_id 不匹配 → 404 |

## 已核验闭合（R9 复审员）
R7-A-02/03、R8-A-05/06、R6-A-04、R7-A-08 最大基数、R7-B-03 主例、R3-LLM-05/07/08/09/10、R3-REP-03、
R4-LF-07 四路、R5-B-04 role/registry 路线、R7-B-01 三字段、FB-09 锁、FACT-07、REP-04/05/06/07、FB-07/08/10、
EXP-04/05/06、FUS-03、ui 语法。

## 全量
`reports/fusion/qa/full_pytest_r9_after_fixes.txt`。
