# 逐行代码审计 · code_audit_r896_w3_shadow

- 审计员：audit-w3-shadow（独立审查）｜日期：2026-12-21（Asia/Shanghai）
- 范围：`src/autonomous_risk_shadow.py`(849) + `src/shadow_evidence_store.py`(830) + `src/risk_forecast.py`(757) + `src/sensor_fusion.py`(723) = **3159 行**
- 覆盖：**3159/3159（100%）**，全部用 read 工具按行号顺序分段通读；未读源码行：无。
- 约束：只写本报告 md/json；临时脚本与临时存储只在 `D:\XHHinfo\tmp`；未改 app/src/ui/tests，未联网调模型，未打印 .env/key，未 commit，未删业务数据。

## 0. 结论摘要

共 **18 条**：P0=**0** / P1=**6** / P2=**12**；分类 BUG 15 / DESIGN 2 / MISSING 0 / SECURITY 1；r883 仍存在 **2 条**（W3-SH-03、W3-SH-13）。

最重 3 条：
1. **W3-SH-02（P1 BUG）**：`rollback_to` 先截断 ledger 再读 queue；queue 损坏时返回失败但 ledger 已回卷，三份状态不一致，重试越界。
2. **W3-SH-05（P1 BUG）**：视觉融合里只要存在任意一个正常传感器事件，未关联的视觉风险就不生成，同一个视觉异常静默消失。
3. **W3-SH-06（P1 BUG）**：risk_forecast 只 glob 顶层报告，Web `sessions/<id>/` 报告全部漏读；train 报 no reports，eval 得 0 样本 NaN 指标。

另外确认：`frame_meta` 深度 6 泄漏 secret（W3-SH-01，SECURITY）；`candidate`/`warning` 视觉状态被当强证据可把高传感器报警升为 confirmed（W3-SH-04）；只读 `verify_ledger` 自动删损坏尾行并返回 ok（W3-SH-03，r883 仍存在）。

## 1. 总表

| ID | 级别 | 类别 | 标题 | 位置 | 信心 |
|---|---|---|---|---|---|
| W3-SH-01 | P1 | SECURITY | frame_meta 深度限制直接把容器 str()：达到深度 6 的 mapping 内 forbidden 键不再过滤而泄漏 | `src/autonomous_risk_shadow.py:152-190（关键 178-187）` | 确认 |
| W3-SH-02 | P1 | BUG | rollback_to 先截断 ledger 再读 queue；queue 损坏时返回失败但 ledger 已回卷，造成三份状态不一致 | `src/shadow_evidence_store.py:643-728（关键 684-709）` | 确认 |
| W3-SH-03 | P1 | BUG | verify_ledger 默认 recover_tail=True 会先删掉损坏的 ledger 尾行再验链，篡改/损坏可得到 ok:true；rollback 也先 recover 再验链（r883 仍存在） | `src/shadow_evidence_store.py:116-148,301-309,643-665` | 确认 |
| W3-SH-04 | P1 | BUG | 视觉融合把 candidate/warning 等未确认状态当作『强证据』，可把高传感器报警升为 confirmed | `src/sensor_fusion.py:315-320,469-473,520-531；src/evaluate.py:43-47` | 确认 |
| W3-SH-05 | P1 | BUG | 只要存在任意一个正常传感器事件，未关联的视觉风险就完全不再生成（inferred_risks 消失） | `src/sensor_fusion.py:644-653,556-566` | 确认 |
| W3-SH-06 | P1 | BUG | risk_forecast 仍只 glob 顶层报告并覆盖同名 sample：Web 会话子目录报告全部漏读，训练/评估静默当 0 样本 | `src/risk_forecast.py:561-565,686-693；对照 src/evaluate.py:92-116` | 确认 |
| W3-SH-07 | P2 | BUG | evaluate_forecast 对 0 报告不报错：逐类 Brier/ECE 变 NaN，risk_coverage=[]，CLI 仍 exit 0 并写非标准 JSON | `src/risk_forecast.py:600-635,645-655,710-722` | 确认 |
| W3-SH-08 | P2 | BUG | 训练/评估保存的 thresholds 在 RiskForecaster.forecast 中完全没用：上线预测恒用 0.9/0.85 而评估 F1 用 thresholds | `src/risk_forecast.py:348-355,372-390,394-420,600-603` | 确认 |
| W3-SH-09 | P2 | BUG | RiskForecaster.from_dict 不校验 weights 长度与 feature_names 一致，坏模型能加载，直到 forecast 才 ValueError matmul | `src/risk_forecast.py:260-267,296-299,394-396,494-502` | 确认 |
| W3-SH-10 | P2 | BUG | 训练/评估把 labels 缺失的报告当『全正常』负样本，没有覆盖率告警或跳过 | `src/risk_forecast.py:561-587,686-693` | 确认 |
| W3-SH-11 | P2 | BUG | shadow 证据的 source.gate_auto_confirm_allowed 取的是 gate 的 confirmed_emitted 不变量，名实不符 | `src/autonomous_risk_shadow.py:318-323` | 确认 |
| W3-SH-12 | P2 | BUG | 帧级 auto_candidate 分支不校验 gate_frame==rule_reentry_required，与 docstring『其余不一致状态 fail-closed』矛盾 | `src/autonomous_risk_shadow.py:37-45,651-669（关键 661-663）` | 确认 |
| W3-SH-13 | P2 | BUG | _lock 只是实例级 RLock，跨实例/进程无文件锁，并发追加会各自算同一个 next index（r883 仍存在） | `src/shadow_evidence_store.py:63-81,183-209,211-251,731-763` | 确认 |
| W3-SH-14 | P2 | BUG | orchestrator 导入失败时的降级哈希口径互相矛盾：append 用 sha(prev+record)，verify 用 sha(prev+{index,record})，所有条目必然验链失败 | `src/shadow_evidence_store.py:13-20,200-206,311-322` | 确认 |
| W3-SH-15 | P2 | BUG | verify_review_bindings 吞掉 audit 读取异常：损害触发后 ever_appended 变空，缺失 mirror 被当成 legacy 不再报错 | `src/shadow_evidence_store.py:393-408,496-518,636-639；verify_ledger 不调用 verify_audit（301-336）` | 较确认 |
| W3-SH-16 | P2 | BUG | withdraw mirror 在必填字段校验前 continue，缺 event_id/review_id 的撤回记录不会被发现 | `src/shadow_evidence_store.py:427-436,598-625` | 较确认 |
| W3-SH-17 | P2 | DESIGN | 模型阈值在训练集上按 F1 择优、无验证集/留出，之后又在测试集报告，指标有系统性乐观偏差 | `src/risk_forecast.py:358-391,600-603` | 确认 |
| W3-SH-18 | P2 | DESIGN | 注释/demo 断言『混合阈值 ∪ 规则 confirmed 后 F1 不低于规则基线』不成立：并集可能只加 FP 从而降低 F1 | `src/risk_forecast.py:412-419,610-620,645-650；tests/test_iter_forecast_evolution.py:190-215` | 确认 |

## 2. P1 详情

### W3-SH-01 · P1 · SECURITY — frame_meta 深度限制直接把容器 str()：达到深度 6 的 mapping 内 forbidden 键不再过滤而泄漏

- **位置**：`src/autonomous_risk_shadow.py:152-190（关键 178-187）`
- **证据原文**：`_sanitize_meta` 在 `if depth >= 6: return str(value)[:300]` 先于 `if isinstance(value, Mapping)` 执行；键过滤 `_is_forbidden_meta_key(sk)` 只在当前 mapping 循环中发生。复现：`{"a":{"b":{"c":{"d":{"e":{"payload":{"secret":"LEAK"}}}}}}}` → 输出 `"payload": "{'secret': 'LEAK', 'note': 'x'}"`。同深度 5 的 secret 会被过滤（对照组输出 False）。
- **触发条件**：调用 run_autonomous_risk_shadow(..., frame_meta=...) 传入嵌套 ≥6 层、且禁用键位于允许键之下的 dict。
- **影响**：违反模块 docstring 的『禁止字段零泄漏』承诺；token/secret/credential 等随审计 frame_meta 进入报告/持久层，属于隐私与凭据泄漏。
- **修法**：达到深度上限时不要对容器做 str()；返回固定占位（如 '<max-depth>'），或先按白名单/黑名单过滤到边界再截断。必须先过滤键再判断深度；字符串值不要 repr 容器。
- **测试建议**：构造 1–8 层嵌套的 secret/token/password 字段，断言任何深度输出都不含哨兵串；深度边界为 list/tuple/set/dict 都覆盖。
- **信心**：确认｜r883 仍存在：否
- **复现**：w3_shadow_repro.py: F1_LEAK True / F1_DEPTH5 False

### W3-SH-02 · P1 · BUG — rollback_to 先截断 ledger 再读 queue；queue 损坏时返回失败但 ledger 已回卷，造成三份状态不一致

- **位置**：`src/shadow_evidence_store.py:643-728（关键 684-709）`
- **证据原文**：第 685 行 `tmp.write_bytes(... keep ...); os.replace(tmp, self.ledger_path)` 已经落盘；第 695-699 行才 `q_before, _ = self._read_lines(self.queue_path, recover_tail=True)`，异常时 `return {"ok": False, "error": f"queue_read_failed:{exc}", "verify": chain}`。复现：两条合法 ledger 后把 queue 写成 `not-json\n{}\n`，`rollback_to(0)` 返回 queue_read_failed，但 `ledger_lines_after == 1`。
- **触发条件**：rollback_to(record_index) 时 queue 或 queue_events 中间行损坏、权限/IO 错误；或备份复制阶段抛 OSError。
- **影响**：调用方收到失败并可能重试，但 ledger 已截短，queue/status 未回卷；后续重试因 record_index 越界失败，或 queue 保留已删 ledger 的条目，形成孤儿状态。返回结果中也没有已截断的标志。
- **修法**：先读取并验证 ledger/queue/queue_events 全部输入并生成三份临时文件与备份，全部成功后再做原子替换；任何一步失败要恢复 ledger 备份或分阶段带事务日志重试；把『已变更』写进错误结果。
- **测试建议**：构造 corrupt queue/queue_events、只读目录、备份失败等故障注入，断言 rollback 返回失败后 ledger/queue/queue_events 字节不变；再测成功回卷。
- **信心**：确认｜r883 仍存在：否
- **复现**：w3_shadow_repro.py: F5_ROLLBACK False queue_read_failed ... ledger_lines_after 1

### W3-SH-03 · P1 · BUG — verify_ledger 默认 recover_tail=True 会先删掉损坏的 ledger 尾行再验链，篡改/损坏可得到 ok:true；rollback 也先 recover 再验链（r883 仍存在）

- **位置**：`src/shadow_evidence_store.py:116-148,301-309,643-665`
- **证据原文**：`entries, info = self.load_ledger(recover_tail=True)`（304）→ `_read_lines` 在最后一行 JSON 解析失败时 quarantine 并把前缀重写（138-147）。复现：2 条合法 ledger 追加 `{"index":2,"broken"\n`，`verify_ledger(verify_bindings=False)` 返回 `ok True n_records 2 torn_tail_recovered True`，文件只剩 2 行。rollback_to 也在第 653 行 recover 后第 661 行才 verify，因此 EA-01 对『合法 JSON 之外的损坏尾行』不生效。
- **触发条件**：ledger 最后一行被截断、写成非法 JSON 或被篡改后无法解析；调用 verify_ledger()/rollback_to() 或任何导出/读取 API（默认 recover）。
- **影响**：只读 verify 会改写证据文件；被破坏的最后一条证据被静默丢弃并被判为整链 OK，绕开审计篡改检测。旧 r883 P3-11 的『verify 默认 recover 会改写 ledger 尾行』仍存在且影响不止尾行预测。
- **修法**：verify_ledger 与 rollback_to 必须用 recover_tail=False 读取；显式修复 API 再在加锁、备份并输出 recovered 标记后隔离尾行，verify 结果不得把恢复后的前缀当作完整链 OK。
- **测试建议**：在合法链后追加非法 JSON、半行、合法 JSON 但哈希篡改的三类尾行，断言 verify 返回 ok:false 且原文件字节不变；断言 rollback 拒绝。
- **信心**：确认｜r883 仍存在：是
- **复现**：w3_shadow_repro.py: F4_VERIFY True 2 True lines_after 2

### W3-SH-04 · P1 · BUG — 视觉融合把 candidate/warning 等未确认状态当作『强证据』，可把高传感器报警升为 confirmed

- **位置**：`src/sensor_fusion.py:315-320,469-473,520-531；src/evaluate.py:43-47`
- **证据原文**：强线索条件只有 `visual.get("status") not in {"uncertain", "rejected"}`，而 evaluate.KNOWN_STATUSES 还有 candidate、warning（以及 simulated/analyzed）。复现同区同时窗的高质量视觉线索：status=confirmed → (`confirmed`,0.9)；status=candidate → 仍 (`confirmed`,0.9)；status=warning → 仍 (`confirmed`,0.9)；rejected/uncertain → (`uncertain`,0.49)。
- **触发条件**：视觉线索 quality≥0.7、timestamp_quality_score≥0.7、severity 非 uncertain，status 为 candidate 或 warning；同区同时窗有 high 气体/温度传感器报警。
- **影响**：只被规则/网关列为候选或告警预警的视觉证据被当作确认级佐证，`inferred_risks.status` 变成 confirmed，违背『强线索还需状态支持』的保守口径，给出过强结论。
- **修法**：改为正向白名单，只把 confirmed（如产品确实要 simulated/analyzed 再明确列出）视为强线索；candidate/warning/未知状态一律 strong=False 并写入 missing_evidence。
- **测试建议**：参数化所有 evaluate.KNOWN_STATUSES + 未知字符串，断言只有 confirmed 等白名单能让 _strong=True/融合结果 confirmed；candidate/warning 必须保持 uncertain。
- **信心**：确认｜r883 仍存在：否
- **复现**：w3_shadow_repro.py: F6_STATUS candidate [('confirmed', 0.9)], warning [('confirmed', 0.9)]

### W3-SH-05 · P1 · BUG — 只要存在任意一个正常传感器事件，未关联的视觉风险就完全不再生成（inferred_risks 消失）

- **位置**：`src/sensor_fusion.py:644-653,556-566`
- **证据原文**：`if not sensors:` 才 `risks.extend(risk for visual in visuals if (risk := _visual_only_risk(visual)))`；有 sensors 时只会给未关联 visual 加 missing 文本。复现同一份 `ppe_missing` 视觉事件：`fuse_events([v], [])` → ['visual_inferred_risk']；加入一个 25°C、quality=0.95 的正常温度读数后 `fuse_events([v], [s_ok])` → []。
- **触发条件**：有视觉异常、同时有 ≥1 个传感器事件（即便只是正常温度读数且与视觉无关联）。
- **影响**：同一个视觉异常仅因多了一个正常传感器就从结果中消失；调用方按 inferred_risks 汇总时漏报，与没有传感器时行为相反，是核心安全结论的静默遗漏。
- **修法**：对所有未被任何传感器风险关联的视觉候选都生成 visual_inferred_risk（或明确单独输出 visual_only_candidates）；不要用 `if not sensors` 作为开关。
- **测试建议**：同一视觉事件分别配 []、正常温度、无关区域气体，断言视觉风险始终存在且状态 uncertain；并断言已关联的视觉不重复出现。
- **信心**：确认｜r883 仍存在：否
- **复现**：w3_shadow_repro.py: F7_NOSENSOR ['visual_inferred_risk'] WITH_SENSOR []

### W3-SH-06 · P1 · BUG — risk_forecast 仍只 glob 顶层报告并覆盖同名 sample：Web 会话子目录报告全部漏读，训练/评估静默当 0 样本

- **位置**：`src/risk_forecast.py:561-565,686-693；对照 src/evaluate.py:92-116`
- **证据原文**：`for p in sorted(reports_dir.glob("*_report.json")):`（562/689）只读一层且 `reports[sid] = json.loads(...)` 直接覆盖；evaluate.py 已改为 `_iter_report_data` 的 `rglob("*_report.json")` 并重复 sample_id 直接 raise。复现：把唯一报告放 `sessions/sess1/x1_report.json` 后 `evaluate_forecast` 得 sample_count=0、risk_coverage=[]；平铺到顶层才为 1。
- **触发条件**：报告位于 reports/sessions/<id>/（Web 端实际布局），或两个文件名归一后相同 sample_id（如 x1_report.json 与 web_x1_report.json）。
- **影响**：CLI train 报 no reports found；CLI eval 返回 sample_count=0 的 NaN 指标并 exit 0（见 W3-SH-07），主评估/训练流程对 Web 报告完全失效；重复 ID 时静默丢一份报告，违反 evaluate 的显式唯一性约定。
- **修法**：复用 evaluate._iter_report_data（或 evaluate 的递归实现）：rglob、从 report JSON 的 sample_id 取 ID（缺失时退回文件名）、重复 ID 报错并提示冲突路径。
- **测试建议**：嵌套 sessions 目录 + 重复归一 ID 的双案例；断言嵌套报告被读到、重复 sample_id 抛 ValueError、错误的标签覆盖被拒绝。
- **信心**：确认｜r883 仍存在：否
- **复现**：w3_shadow_repro.py: F8_NESTED_SAMPLES 0; F8_TOPLEVEL_SAMPLES 1

## 3. P2 详情

### W3-SH-07 · P2 · BUG — evaluate_forecast 对 0 报告不报错：逐类 Brier/ECE 变 NaN，risk_coverage=[]，CLI 仍 exit 0 并写非标准 JSON

- **位置**：`src/risk_forecast.py:600-635,645-655,710-722`
- **证据原文**：没有样本时 `np.mean((yp-yt)**2)`/`_ece` 返回 NaN，`round(nan,4)` 仍是 nan；`risk_coverage` 的 range 为空；`cmd_eval` 直接 `json.dumps(metrics)`（默认 allow_nan=True，输出 `NaN`）并 `return 0`。复现 E1：sample_count 0，ppe_missing auc None、brier nan、risk_coverage 0，stderr 出现 numpy Mean of empty slice 警告。
- **触发条件**：reports_dir 为空、路径写错，或被 W3-SH-06 的 glob 漏干净。
- **影响**：评测命令表面成功，产出不可被严格 JSON 解析的指标；下游若按 NaN 比较或直接展示会得出空白/异常，错误数据目录长期无告警。
- **修法**：`if len(reports)==0: raise ValueError/return error`，CLI 返回非 0；对 support==0 的类别不要写 NaN，用 null + unsupported 标记；json.dumps(allow_nan=False)。
- **测试建议**：空目录、全无标签样本两个场景：断言不产出 metrics 或返回明确失败；断言落盘 JSON 可用 allow_nan=False 解析。
- **信心**：确认｜r883 仍存在：否
- **复现**：w3_shadow_repro2.py: E1_EMPTY 0 None nan 0; E1_JSON_SNIP ... NaN

### W3-SH-08 · P2 · BUG — 训练/评估保存的 thresholds 在 RiskForecaster.forecast 中完全没用：上线预测恒用 0.9/0.85 而评估 F1 用 thresholds

- **位置**：`src/risk_forecast.py:348-355,372-390,394-420,600-603`
- **证据原文**：`train` 逐类扫描并保存 `thresholds[rt] = best_t`，`evaluate_forecast` 用 `yp >= forecaster.thresholds.get(rt,0.5)` 算 F1；但 `forecast` 中 `predicted = list(rule_confirmed) + [rt for rt,p in top if p >= 0.9 ...]` 从不读取 self.thresholds。复现 F9：把全部 thresholds 设为 0.01 后 forecast(空报告) 的 predicted_risks 仍为 []。
- **触发条件**：任何按 train 阈值重新选型的模型；或评估后试图通过阈值调召回/精确率的调用方。
- **影响**：评估 F1 衡量的模型决策规则与实际报告的 predicted_risks 不同；调阈值只改指标不改线上结果，报告/README 对模型 F1 的说法误导。
- **修法**：在 forecast 中按 self.thresholds[rt] 决定 model_positive 再与 rule_confirmed 合并（并统一定义 hybrid），或删除 thresholds 并让 evaluate 也使用同一 0.9/规则并集口径；注释说明。
- **测试建议**：构造预测概率 0.8 的固定权重，thresholds=0.7 时 predicted 含该类型、thresholds=0.9 时不含；并断言 evaluate 的 f1 与 forecast.predicted 口径一致。
- **信心**：确认｜r883 仍存在：否
- **复现**：w3_shadow_repro.py: F9_THRESHOLD_001 []

### W3-SH-09 · P2 · BUG — RiskForecaster.from_dict 不校验 weights 长度与 feature_names 一致，坏模型能加载，直到 forecast 才 ValueError matmul

- **位置**：`src/risk_forecast.py:260-267,296-299,394-396,494-502`
- **证据原文**：`from_dict` 生成 `LogisticModel.from_dict` 并直接传 `list(data.get("feature_names") or FEATURE_NAMES)`，无维度检查；`predict_proba` 直接 `X @ self.weights`。复现 F10：feature_names=['only_one']、ppe_missing.weights=[1.0]，from_dict 成功，随后 forecast 在 `X @ weights` 抛 `ValueError: matmul ... mismatch`。
- **触发条件**：模型 JSON 来自旧版本/手工编辑/部分写入，权重长度与 feature_names 不一致或缺少五类模型。
- **影响**：加载阶段不失败，pipeline 的可选预测路径直到逐帧 forecast 才报错（被外层吞成 config.risk_forecast_error），错误定位困难；坏模型滞留磁盘。
- **修法**：load/from_dict 时校验 feature_names 长度==每个模型 weights 长度、RISK_TYPES 都有模型、thresholds keys 合法；不符抛带字段名的 ValueError。
- **测试建议**：weights 少/多 1、feature_names 改变、缺模型三类文件；断言 load 阶段明确报错并给 rt/长度。
- **信心**：确认｜r883 仍存在：否
- **复现**：w3_shadow_repro.py: F10_FROMDICT_ACCEPTED_THEN ValueError matmul ... mismatch

### W3-SH-10 · P2 · BUG — 训练/评估把 labels 缺失的报告当『全正常』负样本，没有覆盖率告警或跳过

- **位置**：`src/risk_forecast.py:561-587,686-693`
- **证据原文**：`truth = labels.get(sid, set())`（571）随后 `y_true[rt].append(1.0 if rt in truth else 0.0)`（585）；_load_samples 同样 `set(labels.get(sid, set()))`。复现 E2：labels 只有 x1，目录里一份 y1 未标注报告 → `evaluate_forecast(... sample_count=1, support=0)`，记为 5 类全负，无任何 warning。
- **触发条件**：labels.csv 漏标/少标样本、sample_id 归一后不匹配、部分报告来自新数据。
- **影响**：未标注样本被静默当成正常负样本；训练学到错误标签，评估虚增假阳性/拉低召回；labels 与 reports 覆盖缺口永远不会被发现。
- **修法**：对 reports 的 sid 集与 labels keys 做差集：训练跳过并打印/记录 missing_label_count，评测也跳过并报 coverage；或要求全覆盖否则失败。normal 标签须显式存在（labels 里 normal 表示已标注无风险）。
- **测试建议**：一份有标签、一份缺标签：断言缺标签样本不计入 y_true/y_prob 且 metrics 有 coverage 说明；全缺时明确报错。
- **信心**：确认｜r883 仍存在：否
- **复现**：w3_shadow_repro2.py: E2_UNLABELED 1 0 0.0 0.0

### W3-SH-11 · P2 · BUG — shadow 证据的 source.gate_auto_confirm_allowed 取的是 gate 的 confirmed_emitted 不变量，名实不符

- **位置**：`src/autonomous_risk_shadow.py:318-323`
- **证据原文**：`"gate_auto_confirm_allowed": gate_invariants.get("confirmed_emitted") is True,`。abstention_confidence_gate.py:602-607 的 invariants 是 `confirmed_emitted: False`，没有 auto_confirm_allowed 字段；同字段映射把『是否已发射确认』当成『是否允许自动确认』。
- **触发条件**：每次 _project_candidate 生成 evidence.source；若上游 gate 某天真发出 confirmed_emitted=True，该 shadow 字段会显示 True 而不是 fail-closed。
- **影响**：审计字段语义错误：读者会以为 gate 允许自动确认；该值不能作为 shadow 的授权依据，且当 gate 违约时反而变成 True。
- **修法**：改名为 gate_confirmed_emitted 并原样映射；若要 gate_auto_confirm_allowed，应从 gate 的合同/显式字段读取（通常应恒 False，且在发现 confirmed_emitted=True 时 fail-closed）。
- **测试建议**：monkeypatch gate invariants confirmed_emitted True/False，断言输出字段语义正确，且 confirmed_emitted=True 触发拒绝而不是继续投影。
- **信心**：确认｜r883 仍存在：否
- **复现**：w3_shadow_repro.py: F2 打印源码行；gate invariants 见 abstention_confidence_gate.py:602-607

### W3-SH-12 · P2 · BUG — 帧级 auto_candidate 分支不校验 gate_frame==rule_reentry_required，与 docstring『其余不一致状态 fail-closed』矛盾

- **位置**：`src/autonomous_risk_shadow.py:37-45,651-669（关键 661-663）`
- **证据原文**：`elif any_auto_cand and not any_human_cand: frame_decision = FRAME_AUTO_CANDIDATE; frame_rule = "all candidates auto_candidate and gate frame rule_reentry_required"`；分支并未检查 gate_frame，注释里的条件实际没执行。复现 F3（monkeypatch gate 返回 frame_decision='no_candidate' 但 candidates 含一条 rule_reentry_required+any_high_confidence）：输出 frame_decision='auto_candidate', fail_closed=False。
- **触发条件**：gate 输出自相矛盾（frame_decision 不是 rule_reentry_required 但候选已投影为 auto），或未来 gate 增加新帧值/字段；封装的防御性校验只检查帧值在白名单。
- **影响**：声称对畸形上游输出 fail-closed 的模块实际会 fail-open，给影子候选贴 auto_candidate 标签。
- **修法**：仅当 `gate_frame == _GATE_F_REENTRY`（以及 gate_human=False、所有候选的 gate_decision 对齐）时允许 FRAME_AUTO_CANDIDATE；其他组合一律 HUMAN_REVIEW_REQUIRED 并记录不一致原因。
- **测试建议**：参数化 gate_frame 为所有 _KNOWN_GATE_FRAMES，在候选均为 rule_reentry_required 时只有 reentry 帧应得 auto；其余应 human 或 fail_closed。
- **信心**：确认｜r883 仍存在：否
- **复现**：w3_shadow_repro.py: F3_FRAME auto_candidate auto_candidate False

### W3-SH-13 · P2 · BUG — _lock 只是实例级 RLock，跨实例/进程无文件锁，并发追加会各自算同一个 next index（r883 仍存在）

- **位置**：`src/shadow_evidence_store.py:63-81,183-209,211-251,731-763`
- **证据原文**：`self._lock = threading.RLock()`（80）；`append_ledger_entry` 在 `with self._lock` 下 `existing,_=self.load_ledger(...)`、`expected_idx = len(existing)`、`_append_line`；跨 ShadowEvidenceStore 实例无共享锁也无 os 文件锁。docstring 自称 single-writer prototype。旧 AUDIT_CODE_r883.md:77 P3-11 已指出实例级锁与 recover 读改写。
- **触发条件**：Web 并发 review/两条 queue worker 各创建一个 ShadowEvidenceStore；或者多进程共同写同一 root。
- **影响**：两个我读到同一旧长度并写相同 index/prev_hash，产生分叉重复链，verify 失败或回卷锚点错；Q 的 ledger_index 预测也会偏。Python 的 GIL 不能保护跨进程。
- **修法**：在 root 放锁文件并持有 OS 锁（msvcrt/portalocker/fcntl 封装）覆盖整个 read-modify-append 临界区；或固定单一写进程队列。锁内重新读 ledger 并在追加后再把真实 index 回填给 queue。
- **测试建议**：两个线程/两个进程各自打开 store 并发 append 100 条记录，断言 index 连续唯一、verify_ledger ok、无重复 index；再测 rollback 锚点。
- **信心**：确认｜r883 仍存在：是
- **复现**：代码审计确认；旧 P3-11 原句『ShadowEvidenceStore._lock 是实例级，跨实例/跨进程无效』。顺序两实例会被 record_hash 幂等挡住，但并发竞态仍存在。

### W3-SH-14 · P2 · BUG — orchestrator 导入失败时的降级哈希口径互相矛盾：append 用 sha(prev+record)，verify 用 sha(prev+{index,record})，所有条目必然验链失败

- **位置**：`src/shadow_evidence_store.py:13-20,200-206,311-322`
- **证据原文**：append fallback：`calc = _sha(expected_prev + _canon(entry["record"]))`；verify fallback：`body = {k: val for k, val in e.items() if k not in ("record_hash", "prev_hash")}; ... e.get("record_hash") != _chain_hash(prev, body)`。body 含 index 与 record，与 append 口径不同，因此任一 fallback 写入后 verify 必 mismatch。
- **触发条件**：autonomous_risk_orchestrator 因依赖/循环导入/PYTHONPATH 缺失导入失败，两个全局都变 None，即走 fallback。
- **影响**：降级路径看起来可用（append 成功）但 verify 必失败，且真实 append 的哈希与标准 orchestrator 也不兼容；导致误报篡改或无法迁移。
- **修法**：把规范化哈希抽为单一模块级函数同时用于 append/verify；fallback verify 应该对 entry['record']（经同一 _json_safe）也使用 seq 约束；为 fallback 加单测。
- **测试建议**：monkeypatch `_orch_verify_ledger=None` 且 `_orch_compute_record_hash=None`，append 一条后 verify 应 ok；与主路径写入的 ledger 互认。
- **信心**：确认｜r883 仍存在：否
- **复现**：静态对照 lines 204 vs 316-317；未实际破坏模块导入。

### W3-SH-15 · P2 · BUG — verify_review_bindings 吞掉 audit 读取异常：损害触发后 ever_appended 变空，缺失 mirror 被当成 legacy 不再报错

- **位置**：`src/shadow_evidence_store.py:393-408,496-518,636-639；verify_ledger 不调用 verify_audit（301-336）`
- **证据原文**：`try: audit_rows,_=self._read_lines(self.audit_path,recover_tail=False) except Exception: audit_rows=[]`。因此 ever_appended/ever_fb/rolled_back all empty；`elif aid in ever_appended: missing.append(aid) else: legacy.append(aid)` 把曾经镜像但现在被删的 action 归为 legacy_unmirrored。verify_ledger 只走 verify_review_bindings，没有调用 verify_audit。复现 E3：注入一条 action 且 audit 写成 not-json 时，返回 `ok True errors [] note='no review/feedback mirror records in ledger'`；即使 ledger mirror 被删也一样。
- **触发条件**：store_audit.jsonl 中间行损坏/不可读，或被攻击者破坏；同时 ledger 中的 review/feedback mirror 被删除。
- **影响**：audit 是复核镜像缺失检测的唯一历史来源；其损坏被静默吞掉，删 mirror 后 action_mirror_missing/feedback_mirror_missing 不再触发，verify_review_bindings 仍 ok。审计链完整性也从不验证。
- **修法**：audit 读取/验链失败必须直接 res['ok']=False 并加 error code；verify_ledger 同步 verify_audit；对任何 ever_appended 的 review/feedback 做缺失检测，且不要把 audit 异常路径标成 legacy。
- **测试建议**：构造一条带 mirror 的合格 ledger/audit，删 mirror 并把 audit 写成坏 JSON，断言 verify 返回 ok:false 且含 audit_corrupt；正常 legacy 场景仍应通过。
- **信心**：较确认｜r883 仍存在：否
- **复现**：w3_shadow_repro2.py: E3_CORRUPT_AUDIT_BINDINGS {'ok': True, 'errors': [], 'coverage': {}, 'note': 'no review/feedback mirror records in ledger'}

### W3-SH-16 · P2 · BUG — withdraw mirror 在必填字段校验前 continue，缺 event_id/review_id 的撤回记录不会被发现

- **位置**：`src/shadow_evidence_store.py:427-436,598-625`
- **证据原文**：`if action == "withdraw": continue` 出现在 `for key in ("event_id","review_id","action","before_sha256","after_sha256","reviewed_at"): if not rec.get(key): bad(...)` 之前；后面的 withdraw 检查只检查 draft_version 对应文件和 case_ids 的 withdrawn 状态。若撤回 mirror 有合法 draft_version 但 review_id/event_id 为空，仍可通过该循环。
- **触发条件**：withdraw 的镜像记录被截断字段/手工伪造但策略文件仍标记 withdrawn；或调用方传空 review_id。
- **影响**：撤回证据绑定不完整仍显示绑定校验通过；你无法由 ledger 定位是谁撤回了哪条 review/event。
- **修法**：withdraw 也要校验它实际需要的字段（review_id、reviewed_at、draft_version 等；event_id 可缺但不是静默跳过所有校验），并至少验证 review_id 对应审计/操作记录存在。
- **测试建议**：withdraw mirror 缺 review_id/event_id/reviewed_at，且 draft 已 withdrawn、case withdrawn：断言 verify_review_bindings ok:false 并指出缺字段。
- **信心**：较确认｜r883 仍存在：否
- **复现**：静态代码路径；未构造完整 events.sqlite3 夹具复现。

### W3-SH-17 · P2 · DESIGN — 模型阈值在训练集上按 F1 择优、无验证集/留出，之后又在测试集报告，指标有系统性乐观偏差

- **位置**：`src/risk_forecast.py:358-391,600-603`
- **证据原文**：第 372–373 行注释原文『在训练集上做阈值扫描：每个风险类型单独选使 F1 最大的阈值』，代码 `for t in (...): ... if f1 > best_f1: best_t,best_f1 = t,f1`，然后 evaluate_forecast 用同一阈值算 F1。CLI train 直接在传入 reports（通常是训练集）选阈值。
- **触发条件**：按文档用 dev 集 train、test 集 eval 评估；每个风险类型的阈值从训练样本挑 F1 最大。
- **影响**：报告里的模型 F1 不是新数据性能的诚实估计；在少样本/不平衡的 5 类上很容易挑到只对训练集最好阈值（best_f1 初始 -1 强制选一个），用于模型选择会过拟合。
- **修法**：在训练集内部分层切验证（或独立 dev）选阈值，并记录阈值来源；或者固定 0.5，不做训练集扫描；评估报告标注阈值选择所用数据。
- **测试建议**：构造独立验证集测试：确保阈值来自 val 而非 test；对随机标签/小样本断言不因训练集扫描而在新闻 test 上报告提高。
- **信心**：确认｜r883 仍存在：否
- **复现**：静态代码：train 循环 374-390；无任何 holdout 参数。

### W3-SH-18 · P2 · DESIGN — 注释/demo 断言『混合阈值 ∪ 规则 confirmed 后 F1 不低于规则基线』不成立：并集可能只加 FP 从而降低 F1

- **位置**：`src/risk_forecast.py:412-419,610-620,645-650；tests/test_iter_forecast_evolution.py:190-215`
- **证据原文**：注释原文『因此混合后的 F1 不低于规则基线』，但 hybrid = rule_positive ∪ predicted；union 只保证 recall 不降，precision 可能下降。反例：规则 TP=1,FP=0,FN=0 → F1=1；混合在同一类再加 2 个 FP → TP=1,FP=2,FN=0 → F1=0.5。唯一测试 test_evaluate_forecast_hybrid_not_worse_than_rule 只在一个 3 样本固定数据集上断言、名不副实。
- **触发条件**：任何模型高概率增量在规则负样本上产生误报（规则 precision 高而模型多报），hybrid F1 会低于 rule F1。
- **影响**：报告/审查若引用『混合保证不弱于规则』会错误信任指标护栏；测试名制造该假保证，后续改动不会发现回归。
- **修法**：删除该无依据保证；若产品要求 safety floor，则按类型逐类保护（如 hybrid 只在提高 F1 时取模型增量，或直接默认仅并集并明确指标可能下降）；把测试改名并补含 FP 的反例测试。
- **测试建议**：构造上面 TP/FP 反例（规则的 1 个 TP 样本 + 模型多报 2 个 FP 样本），断言 hybrid_macro_f1 < rule_macro_f1；再断言如需 guarantee 的实现确实不降。
- **信心**：确认｜r883 仍存在：否
- **复现**：集合反例见 evidence；未改 evaluate 夹具。

## 4. 已读行号范围 / 未覆盖

全部为 `read` 工具按行号顺序分段通读，不是 grep 抽样：

- `src/autonomous_risk_shadow.py`：1–300、301–600、601–849（849 行，100%）
- `src/shadow_evidence_store.py`：1–280、281–560、561–830（830 行，100%）
- `src/risk_forecast.py`：1–280、281–560、561–757（757 行，100%）
- `src/sensor_fusion.py`：1–280、281–550、551–723（723 行，100%）
- 未覆盖目标源码：无（0 行）。
- 语境抽查（不计入 3159 行）：`src/abstention_confidence_gate.py:400-639`、`src/autonomous_risk_orchestrator.py:210-319`、`src/evaluate.py:20-129`、`tests/test_sensor_fusion.py:1-282`、`tests/test_iter_forecast_evolution.py:185-215`、`src/pipeline.py:270-275`。

## 5. 复现与核对

- 脚本：`D:\XHHinfo\tmp\w3_shadow_repro.py`（F1–F10）、`D:\XHHinfo\tmp\w3_shadow_repro2.py`（E1–E4）。只在 `D:\XHHinfo\tmp` 建临时 store/report 目录，结束即清理。
- 关键输出：`F1_LEAK True`；`F4_VERIFY True 2 True lines_after 2`；`F5_ROLLBACK False queue_read_failed ... ledger_lines_after 1`；`F6_STATUS candidate [('confirmed', 0.9)]`；`F7_NOSENSOR ['visual_inferred_risk'] WITH_SENSOR []`；`F8_NESTED_SAMPLES 0`；`F9_THRESHOLD_001 []`；`E1_EMPTY 0 None nan 0`；`E2_UNLABELED 1 0 0.0 0.0`；`E3_CORRUPT_AUDIT_BINDINGS ok True`。
- 本轮没有跑全量测试、没有修改任何源码；以上均为只读代码与最小复现结论。

## 6. 跨文件备注与已看未报

- abstention_confidence_gate.py:400-639 的候选 decision 与 frame 关系说明：正常 gate 不会返回 W3-SH-12 的畸形组合，但 shadow 模块自称对上游畸形输出 fail-closed，因此按鲁棒性缺陷列 P2。
- evaluate.py:92-116 已经用 rglob + 重复 sample_id 显式报错；risk_forecast.py:561-565/686-693 还没跟上，导致 Web 报告漏读。
- sensor_fusion 的强线索 definition 与 evaluate.py:43-47 的正式 status 词表不对齐，是 W3-SH-04 的直接证据。
- snapshot_sha256_r896.json 只是审计时点记录；非 findings。

- shadow_evidence_store.verify_audit 自身的链校验公式逐条核对无算术错误；rollback_to 对 record_index=-1、乱序输入、删除 mirror id 的计算已读不报。
- autonomous_risk_shadow._json_safe 仅用于候选证据，不是安全边界；未报。
- sensor_fusion 的时间解析/时区校验/质量 [0,1]、Paho 懒加载、MQTT decode 字段错误处理基本合理，无依据不报。
- risk_forecast._auc 并列平均秩、_ece 分箱、LogisticModel 梯度公式逐行核对未见错误。
- risk_forecast eval 的 rule_baseline 参数未使用（仅 API 死参数），价值低未单列。
- risk_forecast._drivers 的 contribution 只是 w*v，不含 bias，注释称『可解释驱动』略夸大，但未到 bug 门槛。
- risk_forecast 空特征权重默认 0 的类直接给 0.5，属模型退化设计，未单列。

