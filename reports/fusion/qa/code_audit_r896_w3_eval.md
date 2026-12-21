# 第三波补漏代码审计 · W3-EV（评估/校准/置信门/工具/模型适配）

- 审计人：`audit-w3-eval`（子 agent，**只读审计**；未改 app/src/ui/tests、未 commit、未联网调模型、未打印 key/.env、未删数据）
- 快照时间：2026-12-21 22:55 +08:00（Asia/Shanghai）
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`；Python：`.venv\Scripts\python.exe`
- 方法：7 个文件逐行按 200–400 行分段用 read 通读（行号以 read 输出为准）+ 周边调用点只读核对 + `D:\XHHinfo\tmp` 下两个只读最小复现脚本（不写项目文件）。
- 结果：**28 条** — P0 **0** / P1 **10** / P2 **18**；类别：BUG 23 / DESIGN 3 / MISSING 2。
- 旧审计对照：对 `reports/fusion/qa/AUDIT_CODE_r883.md` 全文搜 7 个文件名/关键函数名无命中，没有可标记“r883 仍存在”的条目；本报告均按当前代码快照重新取证。

## 总表

| ID | 级别 | 类别 | 标题 | 位置 | 信心 |
|---|---|---|---|---|---:|
| W3-EV-01 | P1 | BUG | calibration._load_run 只读顶层目录，当前所有按会话分层的报告都读成 0 份 | `src/calibration.py:212-213` | 高 |
| W3-EV-02 | P1 | BUG | calibration 以“有报告的样本”为总体：漏报标签被静默丢掉，标签外报告反被当成正常负样本 | `src/calibration.py:248-264, 279-289` | 高 |
| W3-EV-03 | P1 | BUG | calibration._sample_confidence 把失败/空分析报告当 100% 置信，失败风险样本可拿 ECE=0、Brier=0 | `src/calibration.py:222-233` | 高 |
| W3-EV-04 | P1 | BUG | toolkit.detect_objects 把实验室 YOLO 加载/推理失败当成“未发现任何物体”且 ok=True | `src/toolkit.py:335-345` | 高 |
| W3-EV-05 | P1 | BUG | 置信门在 gateway decision=no_candidate 但 candidates 非空时无分支命中，候选被丢光并可能返回 clean no_candidate | `src/abstention_confidence_gate.py:462-492, 512-541` | 高 |
| W3-EV-06 | P1 | BUG | 置信门候选帧只看 candidate.needs_human_review：guard.needs_human_review/violations 活跃时 frame 仍可为 rule_reentry_required + human_required=False | `src/abstention_confidence_gate.py:502-508` | 高 |
| W3-EV-07 | P1 | BUG | 置信门没有比对 gateway candidates 与 guard.risk_candidates：guard 列 A 却接受 gateway 的 B 候选且不报 mismatch | `src/abstention_confidence_gate.py:471-481` | 高 |
| W3-EV-08 | P1 | DESIGN | 外部一致性主解读只按 κ 点差 >0.05 就宣称“确实可传承”，无视自己报告的 CI 重叠；且把 CI 重叠等同于“噪声内” | `src/external_agreement.py:322-327, 425-432` | 高 |
| W3-EV-09 | P1 | BUG | Fleiss κ 行校验是空操作（or True），缺票/未知 risk_type 仍被计入分母，返回有限但无意义的 κ；run_mode 也不校验模型返回标签 | `src/external_agreement.py:148, 171, 175-198, 267` | 高 |
| W3-EV-10 | P1 | BUG | evaluate.load_predictions 先判白名单再判 status：被复核驳回的错别字 finding 仍计 invalid 并污染正常样本 FPR | `src/evaluate.py:134-146` | 高 |
| W3-EV-11 | P2 | BUG | 外部一致性实验的“逐模型预测分布”用全部成功调用计数，不按主结果的 complete-case ids 过滤，分母与 n_images 不一致 | `src/external_agreement.py:385-389, 407-414` | 高 |
| W3-EV-12 | P2 | BUG | evaluate 的 --names 不校验数量/唯一性：同名实验（或同为 reports 的目录）在 out-json 里互相覆盖 | `src/evaluate.py:664-676` | 高 |
| W3-EV-13 | P2 | DESIGN | TOOL_MANIFEST 明说“没有 reason 的申请会被视为无效”，execute_all 却照常执行并 ok=True，只悄悄写 reason_missing | `src/toolkit.py:49-50, 171-182` | 高 |
| W3-EV-14 | P2 | BUG | read_text 的 min_score 只在第一次创建 OCR 引擎时生效，后续请求换阈值被静默忽略 | `src/toolkit.py:268-275` | 高 |
| W3-EV-15 | P2 | BUG | crop_region 对带 alpha 的 PNG 截图必崩：RGBA region 直接 save 成 JPEG | `src/toolkit.py:209; src/tools.py:280-285` | 高 |
| W3-EV-16 | P2 | BUG | toolkit 的通用 COCO 回退权重硬编码 D:\XHHinfo\relate-sandbox 绝对路径，换机/换目录必然回退失败 | `src/toolkit.py:540-543` | 高 |
| W3-EV-17 | P2 | BUG | execute_all 对单轮第 5 个及以后请求直接切片丢弃，既不执行也不反馈 | `src/toolkit.py:167-183` | 高 |
| W3-EV-18 | P2 | BUG | lab_yolo 专家路由路径完全不应用 HardOverrideMap，人工硬覆盖只在单模型路径生效 | `src/lab_yolo.py:241-260, 375-390` | 高 |
| W3-EV-19 | P2 | DESIGN | 低置信度复核队列只追加且到 1MB 就永久拒写，没有轮转/出队/去重；CLI 只能读，队列会变成废纸 | `src/lab_yolo.py:288-299 (对比 src/main.py:153-174)` | 高 |
| W3-EV-20 | P2 | MISSING | 专家路由在本 checkout 没有权重且所有分支 eager 加载：一个分支缺失会拖垮整个路由；回退后 _error 仍保留 | `src/lab_yolo.py:214-238, 362-366` | 高（权重缺失按当前 checkout 实测；路径可能由发布包补齐） |
| W3-EV-21 | P2 | BUG | nms=False 不只关去重，还提前 return 一并跳过 generic vessel 抑制 | `src/lab_yolo.py:312-313, 331-347` | 中高 |
| W3-EV-22 | P2 | BUG | Qwen3VLAdapter 构造 LLM 时丢弃 settings.provider，自定义 Anthropic 兼容代理会走错 OpenAI 协议 | `src/model_zoo.py:290-300; src/llm.py:678-692` | 高 |
| W3-EV-23 | P2 | MISSING | “统一多模型适配层”实际只有 Qwen 可用；其余 6 个注册适配器只是假设后端有模块级 predict 的骨架 | `src/model_zoo.py:126-181, 259-327` | 高 |
| W3-EV-24 | P2 | BUG | calibration 把 abstain 标签当风险正例，而 evaluate 明确排除；两套评测口径不一致 | `src/calibration.py:255, 286, 310-312` | 高（当前数据未出现 abstain，属口径缺陷） |
| W3-EV-25 | P2 | BUG | McNemar / paired_bootstrap 遇到不同长度输入静默截断到较短者，不报错也不按样本 ID 对齐 | `src/calibration.py:148-152, 177-182` | 高 |
| W3-EV-26 | P2 | BUG | calibration._load_run 静默吞掉损坏报告，并让 normalize 后的重名 sample_id 后写覆盖 | `src/calibration.py:212-218` | 高 |
| W3-EV-27 | P2 | BUG | external_agreement CLI 不校验 --models/--limit：空 models 可产出全 NaN 报告并写出非法 JSON，负 limit 直接 traceback | `src/external_agreement.py:116-118, 355-361, 385-389` | 高 |
| W3-EV-28 | P2 | BUG | 置信门对非 Mapping 的 violations/class_check 单元直接当空，畸形 guard 可得 clean no_candidate（与 fail-closed 声明相反） | `src/abstention_confidence_gate.py:393-400, 518-521` | 中高（当前 facts_v2_guard 输出为 Mapping，但门自称防御畸形输入） |

## 覆盖范围

| 文件 | 总行数 | 已读行号 | 状态 |
|---|---:|---|---|
| `src/evaluate.py` | 690 | 1-690 | 全读 |
| `src/external_agreement.py` | 487 | 1-487 | 全读 |
| `src/calibration.py` | 421 | 1-421 | 全读 |
| `src/model_zoo.py` | 419 | 1-419 | 全读 |
| `src/lab_yolo.py` | 404 | 1-404 | 全读 |
| `src/toolkit.py` | 563 | 1-563 | 全读 |
| `src/abstention_confidence_gate.py` | 641 | 1-641 | 全读 |
| **合计** | **3625** | **3625** | **已覆盖 100%** |

快照 SHA256 前 12 位（审计读取时）：evaluate `ea9b43cc3411`、external_agreement `241f8d7d46a8`、calibration `089e5714c330`、model_zoo `641b9570e1b7`、lab_yolo `8c3da493c454`、toolkit `2c09dae8f016`、abstention_confidence_gate `d15b89186b91`。其他 agent 在并行修改，但以上 7 个文件本轮读取时未再变动。

**未覆盖 / 边界**：没有逐行审这 7 个文件以外的源码；为判定调用语义只读了 `risk_registry.py`、`experience_eval.py`、`llm.py`、`facts_v2_guard.py`、`fact_candidate_gateway.py`、`knowledge_base.py`、`tools.py`、`main.py` 的局部片段，不算对其余文件做完整审计。未联网、未调真实模型；本机没有 torch/ultralytics，YOLO 专家分支为静态核对 + fake 复现；未跑全量 pytest（只按需导入模块做最小复现）。复现脚本：`D:\XHHinfo\tmp\w3_eval_repro.py`、`D:\XHHinfo\tmp\w3_eval_repro2.py`（临时，可删）。

## 最小复现结果摘要（节选）

- evaluate：`rejected` + 非白名单类型 → `invalid_samples=1, false_positive_samples=1, normal_fp_rate=1.0, rejected_findings=0`；同场景换成白名单类型 → `invalid=0, fp=0`。
- calibration：当前真实目录 `iter_v13_1218` 递归 43 个报告、`_load_run` 返回 0；`evaluate_calibration` → `sample_count=0, ece=nan, brier=nan`。失败空报告 `_sample_confidence=1.0`；只含该失败风险报告的校准 → `sample_count=1, ece=0.0, brier=0.0`。加入 labels 外报告后 `sample_count=2`，其 `truth_positive=False`。
- external_agreement：ragged ratings → κ=-0.142857；含 `bogus` 标签的 ratings → κ=0.333333（未报错）。
- abstention gate：gateway `no_candidate` + 非空 candidates → `frame_decision='no_candidate', candidates=0, human_review_required=False`；guard `needs_human_review=True` + 高置信 reentry → `frame_decision='rule_reentry_required', human_review_required=False`（frame_reasons 仍有 guard_needs_human_review）；guard risk_candidates=['food_or_drink']、gateway 只给 ppe_missing → 接受为 `rule_reentry_required`、human=False；violations 为 list → clean no_candidate。
- toolkit：无 reason 请求仍执行 `ok=True`；OCR 首次 min_score=0.5 后再请求 0.9，引擎仍 0.5；FakeDetector(error=...) → `ok=True`、`实验室 YOLO 检出 0 个目标`；RGBA PNG crop → `OSError: cannot write mode RGBA as JPEG`。
- model_zoo：`is_anthropic_endpoint('anthropic', custom_url)=True`，而 Qwen adapter 等价调用 `is_anthropic_endpoint(None, custom_url)=False`。

## 发现详情

### W3-EV-01 · P1 · BUG · calibration._load_run 只读顶层目录，当前所有按会话分层的报告都读成 0 份

- **位置**：`src/calibration.py:212-213`
- **信心**：高

**证据原文**

```text
for p in sorted(Path(reports_dir).glob("*_report.json")):
    sid = normalize_sample_id(p.name.replace("_report.json", ""))
```

**触发条件**：对 reports/iter_v13_1218、final_risk_eval、sessions 等把 <sample>_report.json 放在子目录（multi/、sessions/<id>/）的运行目录做校准/对比。

**影响**：本机直接复现：iter_v13_1218 递归有 43 个 *_report.json，calibration._load_run 返回 0；evaluate_calibration 返回 sample_count=0、ece/brier=nan。compare_runs 也会 no common samples。而 src/evaluate.py:92-102 已用 rglob 修了同一问题，calibration 未同步。

**修法**：复用 evaluate._iter_report_files/_iter_report_data 的递归逻辑（同时得到 sample_id 以报告内字段为准、重复 ID 报错）；不要只改 glob 后仍用文件名当 ID。若需兼容旧平铺目录，一并测试平铺+会话目录。

**测试建议**：临时目录放 reports/sessions/<id>/<sample>_report.json + labels.csv，断言 _load_run 数量=1、evaluate_calibration sample_count=1；对真实 iter_v13_1218 跑只读 smoke 断言 43。

### W3-EV-02 · P1 · BUG · calibration 以“有报告的样本”为总体：漏报标签被静默丢掉，标签外报告反被当成正常负样本

- **位置**：`src/calibration.py:248-264, 279-289`
- **信心**：高

**证据原文**

```text
reports = _load_run(Path(reports_dir))
for sid, report in reports.items():
    truth = labels.get(sid, set())
    ...
    "sample_count": len(y_true)
```

**触发条件**：标注里的样本缺报告（分析失败/未跑）或报告目录含标注外样本（例如整目录混入 dev/其他运行、Web 会话）。

**影响**：复现：labels 有 risk1(ppe_missing)+normal1(normal)，只有 risk1 报告时 sample_count=1（normal1 被丢）；再加 outsider 空报告后 sample_count=2，且 outsider 的 truth_positive=False→被当正常负例。ECE/Brier/AURC 与 compare_runs 的总体随“哪些报告没崩”变化，指标会系统性偏乐观或污染；_per_type_correct 也一样按 reports 遍历。

**修法**：以 labels 为权威总体做 inner join：遍历 labels 中参与校准的样本，缺报告单列 missing 或按约定计入失败（至少不要悄悄丢）；遇到 labels 外 report 明确 warning/剔除，不赋 truth=normal。compare_runs 也基于同一公共总体并显式报告丢弃数量。

**测试建议**：构造 labels={a:ppe_missing,b:normal}，只给 a 报告→断言报告 missing=1 或 sample_count=2（按定义）；额外 outsider 报告→断言被拒绝/忽略且不进 y_true；对照完整集合 ECE 手算。

### W3-EV-03 · P1 · BUG · calibration._sample_confidence 把失败/空分析报告当 100% 置信，失败风险样本可拿 ECE=0、Brier=0

- **位置**：`src/calibration.py:222-233`
- **信心**：高

**证据原文**

```text
findings = report.get("findings") or []
...
if unc:
    return 1.0 - max(unc)
return 1.0
```

**触发条件**：report.analysis_errors 非空但 findings 为空（或只有 rejected/candidate/warning 等不被计入的条目）；或任何空 findings 报告。当前仓库有 110 个含 analysis_errors 的报告。

**影响**：复现：_sample_confidence({'findings': [], 'analysis_errors':['failed']}) == 1.0；labels 写 risk1=ppe_missing 时 evaluate_calibration 给 sample_count=1、ece=0.0、brier=0.0，即“彻底没跑成”被算成最准的高置信正例。正常样失败则是 y_true=0/y_prob=1，Brier=1.0。校准/可靠性结论失真，且看不到失败率。

**修法**：_sample_confidence 不返回 1.0 兜底；先检查 analysis_errors/状态，失败样本从校准集剔除并单列 failure_count，或把无结论样本按弃权处理（不能当最大置信）。无 findings 的干净报告若是设计为高置信正常，应显式由 status/summary 决定，而不是默认值。

**测试建议**：analysis_errors+空 findings 不得给样本级 confidence=1.0；有失败风险样本的 calibration 输出需含失败计数且 ECE/Brier 不参与该样本；正常空 findings 的语义单独固化。

### W3-EV-04 · P1 · BUG · toolkit.detect_objects 把实验室 YOLO 加载/推理失败当成“未发现任何物体”且 ok=True

- **位置**：`src/toolkit.py:335-345`
- **信心**：高

**证据原文**

```text
detections = LabYoloDetector(lab_weights).detect(current_image)
if not detections:
    text = "实验室 YOLO 未发现任何已标注类别的物体。"
...
return ToolResult(..., ok=True, ...)
```

**触发条件**：lab_items_yolo.pt 存在但损坏、torch/ultralytics 导入失败、模型加载或 predict 抛异常：LabYoloDetector.detect 在 src/lab_yolo.py:371-373 捕获后设置 self._error 并 return []。

**影响**：复现：FakeDetector(error='simulated model-load failure').detect→[]，toolkit._detect_objects 返回 ok=True、summary='实验室 YOLO 检出 0 个目标'、observation='...未发现任何已标注类别的物体。'。模型会把这当阴性证据而不是工具故障，可能漏报；detector.error 和 review_queue_error 都未暴露。

**修法**：保留 detector 实例（复用模型），调用后检查 det.error 是否非空；非空时返回 ok=False 的“检测器故障，无法下结论”，不要与真实空检测合并；把错误写进 raw/观察。

**测试建议**：FakeDetector 抛错/设置 error→ToolResult.ok is False 且 observation 含故障；真正空 detections 且 error='' 才 ok=True；覆盖 torch ImportError 与 corrupt checkpoint 模拟。

### W3-EV-05 · P1 · BUG · 置信门在 gateway decision=no_candidate 但 candidates 非空时无分支命中，候选被丢光并可能返回 clean no_candidate

- **位置**：`src/abstention_confidence_gate.py:462-492, 512-541`
- **信心**：高

**证据原文**

```text
elif gw_enabled and gw_decision_raw in ("", "candidates_processed") and gw_cands_raw:
    ...
elif gw_enabled and gw_decision_raw == "no_candidate" and not guard_risk_candidates:
    specs = []
...
if specs: ... else: # Gate 2
```

**触发条件**：gateway 返回 decision='no_candidate'，但 candidates 数组非空（gateway 内部不一致/版本兼容/字段篡改）；guard 的 class_checks 全是 checked_not_found 且无风险标记。

**影响**：复现：clean guard（ppe_missing checked_not_found）+ gateway {'decision':'no_candidate','candidates':[{'risk_type':'ppe_missing','decision':'human_review'}]} → 输出 frame_decision='no_candidate'、candidates=0、human_review_required=False。首个分支要求 decision∈('', 'candidates_processed')，后续分支又要求空 candidates，specs 因此为空并落入 Gate 2 的 clean 分支；明确的人审候选被静默丢弃。

**修法**：在分支之前做一致性校验：gw_cands_raw 非空时不论 decision 都必须处理；decision=no_candidate 且 candidates 非空直接 F_HUMAN + fail_closed reason（保留候选并 build），不得进 Gate 2；为 decision×candidates×guard_risk_candidates 组合加表驱动单测。

**测试建议**：上述复现断言 frame_decision != 'no_candidate' 且 candidate 数量=1；再测 decision='no_candidate' + 空 candidates + guard_risk_candidates 非空仍走 mismatch；不变量断言覆盖 candidates 非空却 clean 的情况。

### W3-EV-06 · P1 · BUG · 置信门候选帧只看 candidate.needs_human_review：guard.needs_human_review/violations 活跃时 frame 仍可为 rule_reentry_required + human_required=False

- **位置**：`src/abstention_confidence_gate.py:502-508`
- **信心**：高

**证据原文**

```text
any_human = any(c["needs_human_review"] for c in candidates)
frame_decision = F_HUMAN if any_human else F_REENTRY
frame_reasons = _dedupe(guard_flag_reasons + ...)
human_required = any(c["needs_human_review"] for c in candidates)
```

**触发条件**：guard status=ok、needs_human_review=True（或有 active violations），但 gateway 对候选给出 rule_reentry_required 且绑定对象 confidence>=阈值（例如上游 gateway 忽略 global_human 标志、历史结果回放或手工构造的 gateway）。

**影响**：复现：guard.needs_human_review=True、ppe_missing 绑定对象 confidence=0.95、gateway candidate decision=rule_reentry_required → 输出 frame_decision='rule_reentry_required'、human_review_required=False，frame_reasons 同时含 'guard_needs_human_review'。自相矛盾；下游按 human_review_required 跳过人审，guard 的全局人审要求被静默覆盖（docs 称 blocked/human 永不降级、fail-closed）。

**修法**：frame 级 human_required/frame_decision 必须并入 guard_nh 与 active_viol（例如 any_human or guard_nh or active_viol → F_HUMAN 或独立 guard_flagged）；不变量校验增加“guard_nh/active_viol ⇒ human_review_required=True”。

**测试建议**：上述复现断言 human_review_required=True 且 frame_decision 不是 F_REENTRY；再测 violations 非空 + 高置信 reentry、blocked 候选仍保持 blocked；测试 guard_nh=False 的高置信 reentry 仍为 reentry（保留原行为）。

### W3-EV-07 · P1 · BUG · 置信门没有比对 gateway candidates 与 guard.risk_candidates：guard 列 A 却接受 gateway 的 B 候选且不报 mismatch

- **位置**：`src/abstention_confidence_gate.py:471-481`
- **信心**：高

**证据原文**

```text
elif gw_enabled and gw_decision_raw in ("", "candidates_processed") and gw_cands_raw:
    for c in gw_cands_raw:
        specs.append((str(c.get("risk_type") or ""), c, None))
...
# 只有 gateway 无候选时才用 REASON_GATEWAY_MISMATCH
```

**触发条件**：gateway 有候选，但候选 risk_type 集合与 guard.risk_candidates 不一致（gateway 多出/改名/漏掉候选）；只要新 risk_type 恰好在 guard class_checks 有高置信绑定证据即可。

**影响**：复现：guard risk_candidates=['food_or_drink']，class_checks 对 ppe_missing 有高置信 o1，gateway candidate {'risk_type':'ppe_missing','decision':'rule_reentry_required'} → 输出 candidate risk=['ppe_missing']、decision=rule_reentry_required、human_review_required=False，未出现 REASON_GATEWAY_MISMATCH。模块 docstring:25-26 明确承诺“候选与 guard 不一致 → 保守生成 human_review”，但代码只在 gateway 候选为空时检查，gateway 可凭一个未列入 guard risk_candidates 的 B 绕过 guard 的候选授权。

**修法**：所有使用 gw candidates 的路径先比较集合：set(c.risk_type) 必须等于/包含于 guard_risk_candidates（按定义选全等，并保留重复检测）；extra 或 missing 一律 fail_closed_reason=REASON_GATEWAY_MISMATCH 且 decision=F_HUMAN；不要仅凭 class_checks 有绑定就保留 reentry。

**测试建议**：guard 列 food+ppe 证据，gateway 只给 ppe 或只给 food 或改名/空 risk_type，逐项断言 human=True 且 reasons 含 mismatch；guard 与 gateway 全等且高置信时保持 reentry。

### W3-EV-08 · P1 · DESIGN · 外部一致性主解读只按 κ 点差 >0.05 就宣称“确实可传承”，无视自己报告的 CI 重叠；且把 CI 重叠等同于“噪声内”

- **位置**：`src/external_agreement.py:322-327, 425-432`
- **信心**：高

**证据原文**

```text
overlap = not (ez["kappa_lo"] > kz["kappa_hi"] or ez["kappa_hi"] < kz["kappa_lo"])
... "重叠" if overlap else "不重叠" ... ("因此 κ 的变化在噪声内。" if overlap else "因此 κ 的变化站得住。")
...
elif d_kappa > 0.05:
    "这说明经验包确实编码了一套可传承的判断标准——"
```

**触发条件**：点估计 d_kappa>0.05 但两个边际 κ 的 95% CI 重叠（n=324 下相当常见；无需真差异）。

**影响**：同一份报告“置信区间”段说变化在噪声内，而“解读”段无条件断言“经验包确实编码了可传承的判断标准、判断更趋一致”。这会把不显著的点估计写成核心结论。另：两个 95% CI 重叠并不证明差异为 0（overlap≠equivalence），当前文本把“重叠”直接等同于“噪声内”也过度；反之不重叠也不必需用于判断（可用配对差 CI 直接判）。

**修法**：解读以置信区间为准：对 Δκ 做配对 bootstrap（同一批图/两条件），仅当 Δκ 的 CI 下限>0 才写“更趋一致”；点差只作描述。CI 重叠改写成“本次数据不足以判定”，不要写“在噪声内”。可同时给出非显著说明及样本量限制。

**测试建议**：构造 d_kappa=+0.06 且两个边际 CI 重叠的 payload，断言解读不得含“确实/证实”；构造配对差 CI 下限>0 的 payload 才允许正向结论；CI重叠文本不得写“噪声内”。

### W3-EV-09 · P1 · BUG · Fleiss κ 行校验是空操作（or True），缺票/未知 risk_type 仍被计入分母，返回有限但无意义的 κ；run_mode 也不校验模型返回标签

- **位置**：`src/external_agreement.py:148, 171, 175-198, 267`
- **信心**：高

**证据原文**

```text
rows = [r for r in ratings if len(r) == len(set(r)) or True]
...
if label in index:
    tally[index[label]] += 1
...
p_i.append(agree / (k * (k - 1)))
p_e = sum((t / (n_subjects * k)) ** 2 for t in totals)
...
preds[record["id"]] = outcome["answer"].get("risk_type", "")
```

**触发条件**：任何一行缺一票/长度不一致/有类别外标签（模型拼错、旧 prompt 类别、任意字符串）。experience_eval.call_model 只要求 risk_type 非空，不检查是否属于 RISK_TYPES。

**影响**：复现：fleiss_kappa([['normal','normal'],['normal']], RISK_TYPES) 返回 -0.142857；fleiss_kappa([['normal','normal'],['bogus','bogus']], RISK_TYPES) 返回 0.333333。缺票/未知标签行仍参与 n_subjects、k 分母，但 tally/总数少计，P_i、P_e 被扭曲却能算出有限值；主流程只用“所有模型两条件都有键”筛 ids，空/错标签仍算有投票。κ 可用于错误结论。

**修法**：在 run_mode 按 allowed labels 校验并记录为 error（不要写入 preds）；fleiss_kappa 每行先断言 len(row)==k（且所有行同 k）且每个标签在 categories 中，否则抛 ValueError 或明确过滤；删掉 `or True`；bootstrap 复用同一校验。

**测试建议**：长度不一致行→抛错/被过滤；未知标签→抛错（不得返回 0.333）；空字符串/NaN 标签同样拒绝；主流程一组模型返回非法标签时 ids 排除该图且 errors 计数增加。

### W3-EV-10 · P1 · BUG · evaluate.load_predictions 先判白名单再判 status：被复核驳回的错别字 finding 仍计 invalid 并污染正常样本 FPR

- **位置**：`src/evaluate.py:134-146`
- **信心**：高

**证据原文**

```text
if risk_type not in RISK_TYPE_WHITELIST:
    invalid.add(risk_type)
    continue
if status in POSITIVE_STATUSES: ...
elif status == "rejected": ... rejected.add(risk_type)
```

**触发条件**：报告中有 status=rejected（或 candidate 等非阳性）且 risk_type 不在白名单的 finding。仓库真实报告已有 6 个 rejected 的 'flamable_near_heat'（如 reports/final_risk_eval/multi/12703057_report.json、7518749_report.json、final_risk_eval_ppe/multi 同类）。

**影响**：复现：labels={s1:normal}，report s1 只有 {risk_type:'flamable_near_heat',status:'rejected'} → invalid_prediction_samples=1、false_positive_samples=1、false_positive_rate_on_normal=1.0，rejected_findings=0。人工已经驳回的条目既没进 rejected 又被算成系统无效误报；正常图误报率和 invalid 率被抬高。有效类型的 rejected 则 invalid=0/fp=0。

**修法**：先按 status 分流再验 risk_type：rejected 条目只进 rejected（或单独 rejected_invalid_types），绝不进 invalid/FP；只有代表系统仍输出的状态（confirmed/simulated/analyzed/warning/uncertain，是否含 candidate 需定口径）才计 invalid。未知 risk_type 的 rejected 给单独诊断字段。

**测试建议**：上述复现断言 rejected_findings=1、invalid=0、fp=0；同时保留正例无效 risk_type→invalid 计 FP 的旧断言；覆盖 rejected 的 validation 单测。

### W3-EV-11 · P2 · BUG · 外部一致性实验的“逐模型预测分布”用全部成功调用计数，不按主结果的 complete-case ids 过滤，分母与 n_images 不一致

- **位置**：`src/external_agreement.py:385-389, 407-414`
- **信心**：高

**证据原文**

```text
ids = [r["id"] for r in records if all(r["id"] in preds[m][mode] for m in models for mode in MODES)]
...
for label in preds[model][mode].values():
    dist[label] = dist.get(label, 0) + 1
```

**触发条件**：任一 (模型,条件) 有部分失败或额外成功记录，导致每行成功预测数不同；主指标只用交集 ids。

**影响**：主结果 n_images=len(ids)，但分布表每一行统计的是该模型该条件全部成功 preds（可能 >n_images 且各行互不相同）。读者会把分布与 n_images 对照、或从分布算非 normal 比例，结果与主指标 non_normal 不一致；报告没有打印分母。

**修法**：分布也遍历 ids（交给 render_report 的 data 同步修改），并在表头标明“仅纳入 n=len(ids) 的完整图”；失败数另表。若想展示全成功分布，需给每行分母。

**测试建议**：m1/m2 各缺不同 id，断言 distributions 合计都=len(ids) 且和 non_normal 一致；errors 计数不变。

### W3-EV-12 · P2 · BUG · evaluate 的 --names 不校验数量/唯一性：同名实验（或同为 reports 的目录）在 out-json 里互相覆盖

- **位置**：`src/evaluate.py:664-676`
- **信心**：高

**证据原文**

```text
names = args.names.split(",") if args.names else None
...
name = names[idx] if names and idx < len(names) else reports_dir.name
...
payload = {name: metrics for name, _, metrics in runs}
```

**触发条件**：--reports runs/a/reports runs/b/reports 且未给 --names（两个 basename 都是 reports）；或 --names 重复；或 --names 多于 /少于 --reports。

**影响**：Markdown 总表出现两行同名，out-json 的同名字典键被后者覆盖，只剩一份指标；多给的 name 静默丢弃，少给的回退到 basename。横向对比产物与屏幕输出不一致，且无提示。

**修法**：解析后立即要求 len(names)==len(reports)（若允许省略则全部用 fallback 并保证唯一）；校验 name 非空且不重复，否则 argparse.error；默认名加入序号/父目录。

**测试建议**：重复 --names 或两个同 basename 目录→CLI 退出非 0 并提示；合法 2 组→out-json 有 2 个不同键且与 md 行对应。

### W3-EV-13 · P2 · DESIGN · TOOL_MANIFEST 明说“没有 reason 的申请会被视为无效”，execute_all 却照常执行并 ok=True，只悄悄写 reason_missing

- **位置**：`src/toolkit.py:49-50, 171-182`
- **信心**：高

**证据原文**

```text
没有 reason 的申请会被视为无效。
...
# 目前不强制丢弃缺理由的申请（会让演示与模拟模式直接失效）
"reason": reason,
"reason_missing": not reason,
```

**触发条件**：模型/调用方提交 {"tool":"search_rules","args":{"query":"x"}} 不带 reason。

**影响**：复现：execute_all 对无 reason 请求返回 ok=True、reason_missing=True、observations 含 EXECUTED（工具真执行）。提示词契约与实际行为相反：模型学不到必须说明理由，审计里只有软标记；对滥用限制也无约束。注意源码注释承认是有意不强制，但没改 manifest，等于对模型撒谎。

**修法**：二选一并保持单一事实来源：要么 execute_all 在调用前拦下无 reason 请求（不执行，改写一条 invalid 调用记录/观察），要么把 manifest:49-50 改为“缺 reason 仍执行但会记录 reason_missing”。若担心演示/模拟，给相应调用方显式补 reason 而不是改契约。

**测试建议**：无 reason 的请求断言不被执行且 calls 含 reason_missing+error（按选定语义）；manifest 文本与行为一致；有 reason 正常成功。

### W3-EV-14 · P2 · BUG · read_text 的 min_score 只在第一次创建 OCR 引擎时生效，后续请求换阈值被静默忽略

- **位置**：`src/toolkit.py:268-275`
- **信心**：高

**证据原文**

```text
if getattr(self, "_ocr_engine", None) is None:
    self._ocr_engine = ocr_cn.CnOcr(min_score=float(args.get("min_score", 0.5)))
...
blocks = self._ocr_engine.read(self._load_rgb(current_image))
```

**触发条件**：同一 ToolRegistry 第一次调 read_text 用默认/低 min_score，之后用更高或更低的 min_score 想过滤文字（ocr_cn.CnOcr.read 支持 min_score 参数，见 vision/ocr_cn.py:40-47）。

**影响**：复现：引擎初始 min_score=0.5，再请求 min_score=0.9 后 self._ocr_engine.min_score 仍是 0.5；后续仍把 0.3 分低置信文字返回，模型以为按 0.9 过滤了。跨图/跨轮请求阈值不一致且无提示。

**修法**：每次调用把 args 的 min_score 传给 read(rgb, min_score=...)，或阈值变化时重建/记录有效阈值；对 min_score 做 [0,1] 数字校验并在 observation 标明实际阈值。

**测试建议**：同一 registry 连续两次 read_text min_score 0.5→0.9，断言第二回传给 engine.read 的 min_score=0.9（用 fake engine 记录参数）；非数值输入得到清晰失败。

### W3-EV-15 · P2 · BUG · crop_region 对带 alpha 的 PNG 截图必崩：RGBA region 直接 save 成 JPEG

- **位置**：`src/toolkit.py:209; src/tools.py:280-285`
- **信心**：高

**证据原文**

```text
out = self.cropper.crop(current_image, box, tag=tag)
...  # tools.py:284-285
out = self.output_dir / f"{image_path.stem}_{tag}.jpg"
region.save(out, "JPEG", quality=90)
```

**触发条件**：输入为 RGBA PNG（常见截图/标注导出图）；Pillow crop 后仍是 RGBA，JPEG 不支持该 mode。工具会从 execute 的通用 except 返回 ok=False '工具 crop_region 执行失败：cannot write mode RGBA as JPEG'。

**影响**：复现：Image.new('RGBA',(80,80),(255,0,0,128)).save(png)，ImageCropper.crop 抛 OSError: cannot write mode RGBA as JPEG。模型最常用的“局部放大看细节”流程对常见 PNG 直接失效，只得到笼统异常；不是可恢复的裁剪失败反馈。

**修法**：tools.py 保存前 `region = region.convert('RGB')`（需要透明可先合成白底），或输出 PNG；`ImageCropper.crop` 捕获 save 错误返回 None/错误，使 toolkit 走已有失败 ToolResult。图片需保持 exif 方向也可顺带处理。

**测试建议**：RGBA PNG / P 模式 PNG / RGB JPEG 三种输入调用 crop，断言均产出可读 JPEG 且文件存在；模拟无写权限时返回干净的 ok=False 而非 traceback。

### W3-EV-16 · P2 · BUG · toolkit 的通用 COCO 回退权重硬编码 D:\XHHinfo\relate-sandbox 绝对路径，换机/换目录必然回退失败

- **位置**：`src/toolkit.py:540-543`
- **信心**：高

**证据原文**

```text
def _default_yolo_weights() -> Path:
    candidate = Path(r"D:\XHHinfo\relate-sandbox\weights\yolo26m.pt")
    return candidate
```

**触发条件**：项目不在 D:\XHHinfo 或该 sandbox 路径不存在；实验室权重缺失时走 COCO 回退（detect_objects 的 else 分支）。

**影响**：回退分支把 ~D:\XHHinfo\relate-sandbox 的私有路径当唯一候选；项目根下即使放了 yolo26m.pt 也永远提示“目标检测权重不在本地，跳过”。可移植/可安装性坏掉，且默认路径不属于项目数据。

**修法**：改为项目相对路径（如 self.project_root/'models'/'yolo26m.pt' 或 vision/models/yolov8n.onnx 优先）、支持 SAFETY_YOLO_WEIGHTS 已是环境变量；_default_yolo_weights 接受 project_root 参数。

**测试建议**：tmp_path/project_root 下 models/yolo26m.pt 不存在→ok=False 提示；存在 dummy→走对应路径（不实际加载）；断言不再出现 D:\XHHinfo 字面量。

### W3-EV-17 · P2 · BUG · execute_all 对单轮第 5 个及以后请求直接切片丢弃，既不执行也不反馈

- **位置**：`src/toolkit.py:167-183`
- **信心**：高

**证据原文**

```text
for req in requests[:4]:  # 单轮最多 4 个，防止模型刷调用
    result = self.execute(req, current_image)
```

**触发条件**：模型一次 tool_requests 列出 5 个及以上（manifest 只说“一次可申请多个”，未告知上限 4）。

**影响**：多余请求没有任何 observation、call 记录或 reason；模型可能以为自己发出的工具都执行了，把缺失观察当阴性结论；审计也看不到被截断的调用。

**修法**：允许执行但显式记录 truncated；或循环后为每个被截请求写一条 ok=False 的 observation/call（tool 名、reason、'单轮最多4个'）；manifest 写明上限。

**测试建议**：传 5 个请求断言 4 执行 + 1 被拒并用 observation/call 留痕；传 4 个全执行；检查日志 len 对应。

### W3-EV-18 · P2 · BUG · lab_yolo 专家路由路径完全不应用 HardOverrideMap，人工硬覆盖只在单模型路径生效

- **位置**：`src/lab_yolo.py:241-260, 375-390`
- **信心**：高

**证据原文**

```text
_detect_expert: label = names.get(cls_id, str(cls_id)) ... detections.append({"label": label, ...})
单模型路径: label = apply_override(names.get(cls_id, str(cls_id)), overrides)
```

**触发条件**：SAFETY_LAB_YOLO_EXPERT_ROUTER=1 且纠错库里有已批准的原标签→纠正标签映射；任一专家分支检出原标签。

**影响**：同一张图在专家路由开启/关闭时输出不同标签：专家路径绕过人工硬覆盖（模块 docstring 第6行把“人工硬覆盖”列为运行时优化）。已审核纠正被静默忽略，可能把 vessel 错报等顽固别名带进物品/规则推断。

**修法**：_detect_expert 构造 detections 时也 apply_override（先按原 label 做 classes 过滤，再做标签覆盖；或统一在后处理前应用）；把 overrides 传入 _detect_expert。

**测试建议**：fake 专家模型输出已批准覆盖的标签，断言最终 label 与单模型路径相同；未批准别名不变；覆盖后 NMS/阈值用新标签。

### W3-EV-19 · P2 · DESIGN · 低置信度复核队列只追加且到 1MB 就永久拒写，没有轮转/出队/去重；CLI 只能读，队列会变成废纸

- **位置**：`src/lab_yolo.py:288-299 (对比 src/main.py:153-174)`
- **信心**：高

**证据原文**

```text
if size + len(line) > self.review_queue_max_bytes:
    self._review_queue_error = ("复核队列已达大小上限 ... 跳过新条目")
    return
with self.review_queue_path.open("ab") as handle:
    handle.write(line)
```

**触发条件**：持续巡检/视频帧：每帧同框低置信/重复/generic_vessel 都会被 _queue_review 追加，条目无去重；累计超过默认 1,000,000 bytes。

**影响**：写满后所有新 review 候选永久跳过（除非人工删文件），唯一消费入口 main.py cmd_review_queue 只读打印、不 ack/不清理（153-174）。队列无轮转、无状态、无去重，填满后低置信复核流程静默失效；重复写同一图/同一框还会加速填满。

**修法**：加按 (image,label,bbox,reason) 去重/冷却、按天数或大小轮转（.1/.2）保留最新、提供 ack/清空（或把条目写入 DB 队列）；成功写后清空 _review_queue_error 并在 UI 暴露容量/丢弃计数；队列入口若长期不可用应在 manifest/报告提示。

**测试建议**：小 max_bytes 连续写多条断言触发轮转/保留尾部；重复输入不膨胀；失败后恢复写入会清 error；GUI/CLI 能看到被丢弃数。

### W3-EV-20 · P2 · MISSING · 专家路由在本 checkout 没有权重且所有分支 eager 加载：一个分支缺失会拖垮整个路由；回退后 _error 仍保留

- **位置**：`src/lab_yolo.py:214-238, 362-366`
- **信心**：高（权重缺失按当前 checkout 实测；路径可能由发布包补齐）

**证据原文**

```text
for name, spec in (config.get("branches") or {}).items():
    ...
    model = YOLO(str(weights))
...
self._error = f"实验室 YOLO 专家路由失败，已回退单模型：{exc}"
# 之后 fallback 成功也不清 _error
```

**触发条件**：当前配置 models/lab_items_yolo.expert_router.json 的 weights 全指向 weights/expert_router/runs/...；本 checkout `weights/expert_router` 不存在（目录不存在）。设置 SAFETY_LAB_YOLO_EXPERT_ROUTER=1 后首个 YOLO(missing) 就抛错，整轮 fallback 到单模型；或任意一个分支权重损坏。

**影响**：专家路由功能在当前仓库实际不可用且只落进 _error；detect 回退单模型成功后 _error 仍保留“专家路由失败”，后续调用方读 .error 会误以为当前检测失败；单支缺失也会使其余可用专家全部不生效。

**修法**：分支逐支 try/except + 权重存在检查，缺失/坏分支记录并跳过，保留其他可用分支；如设计上必须全有，则启动/probe 时应明确 unavailable 并暴露每支状态；detect 开头清 _error，回退成功后将 error 放独立字段（degraded_reason）并清空 error；同时把缺失权重作为打包/验收项。

**测试建议**：仅部分分支权重存在→可用分支仍出结果且 degraded_reason 列出缺失；全部缺失→明确 unavailable；回退成功后 error==''；用 fake YOLO 不依赖真权重。

### W3-EV-21 · P2 · BUG · nms=False 不只关去重，还提前 return 一并跳过 generic vessel 抑制

- **位置**：`src/lab_yolo.py:312-313, 331-347`
- **信心**：中高

**证据原文**

```text
if not self.nms:
    return [self._format_detection(row) for row in above]
...
# 此后才是 generic_vessel 抑制循环
```

**触发条件**：构造 LabYoloDetector(nms=False)；同日检出一个 generic vessel 与更高置信的具体 vessel/仪器框（IoU>=nms_iou）。

**影响**：nms=False 时 generic_vessel_suppressed 逻辑完全不执行，同一物体的 vessel 通用框和具体框都进最终结果；调用方以为只关闭重复框 NMS，实际还改变类别去噪口径。

**修法**：把 generic_vessel 抑制移出 nms 分支，无论 nms 与否都执行；NMS 只控制同标签 IoU 去重。或把参数改名/文档写清是总开关；测试 nms True/False 两组。

**测试建议**：nms=False + vessel(0.6)+beaker(0.9) 高 IoU→只保留 beaker；nms=True 同结果；同标签仅 NMS 受开关影响。

### W3-EV-22 · P2 · BUG · Qwen3VLAdapter 构造 LLM 时丢弃 settings.provider，自定义 Anthropic 兼容代理会走错 OpenAI 协议

- **位置**：`src/model_zoo.py:290-300; src/llm.py:678-692`
- **信心**：高

**证据原文**

```text
return llm.OpenAICompatibleVisionLLM(
    api_key=settings["api_key"],
    base_url=settings["base_url"],
    model=self.model,
)
# 未传 provider；llm.py __new__ 仅在 provider is None and base_url is None 时才读 settings
```

**触发条件**：用户设置 SAFETY_LLM_PROVIDER=anthropic（或 model settings 选 Anthropic）且 base_url 是自建代理（域名不含 anthropic.com）；启用 qwen3_vl adapter。

**影响**：复现 is_anthropic_endpoint('anthropic', 'https://proxy.example/anthropic/v1')=True，而 Qwen adapter 实际等价的 is_anthropic_endpoint(None, 同 URL)=False（因为 __new__ 看到 base_url 非空，不读 settings.provider）。于是拿 Anthropic 配置构造 OpenAI-compatible 客户端，请求走错协议/端点。

**修法**：调用时显式传 provider=settings.get('provider')（以及必要时 timeout/image_format 同源配置）；或让 __new__ 无论 base_url 是否给出都只在 provider 缺省时读取 settings.provider。补单测覆盖 anthropic+custom URL。

**测试建议**：fake llm.load_llm_settings 返回 provider='anthropic', base_url='https://proxy.example/anthropic/v1'，断言传给 LLM 构造器（或实际实例类）走 Anthropic；真实 is_anthropic_endpoint 单测双分支；原 OpenAI 配置仍工作。

### W3-EV-23 · P2 · MISSING · “统一多模型适配层”实际只有 Qwen 可用；其余 6 个注册适配器只是假设后端有模块级 predict 的骨架

- **位置**：`src/model_zoo.py:126-181, 259-327`
- **信心**：高

**证据原文**

```text
def _predict(self, backend, image_path, **kwargs):
    predict = getattr(backend, "predict", None)
    if not callable(predict):
        raise NotImplementedError(f"{self.name} adapter skeleton: inference not implemented")
    return predict(image_path, **kwargs)
```

**触发条件**：把 grounding_dino / sam2 / rf_detr / anomalib / supervision / trackers 的 enabled 设为 true 并装好依赖+权重。

**影响**：这些适配器没有覆写推理，直接对 import 出来的包对象取 module.predict；真实 GroundingDINO/SAM2/RF-DETR/Anomalib/Supervision/trackers 都不提供统一签名的模块级 predict(image_path)，结果只会 unavailable('...inference not implemented' 或 backend 不兼容)，集成仍为空壳。tests/test_model_zoo.py 只覆盖 fake backend 的通用协议（并明确测 probe 报 skeleton），不给真正后端接入背书。

**修法**：要么为每个后端实现真实 adapter（加载模型、调其 API、转 VisionDetection），要么在 manifest/README/配置明确标为 stub 并从“可用后端”移除；可按优先级只保留 Qwen。禁止把未实现适配器写成“统一多模型”已可用的结论。

**测试建议**：每个标记可用的 adapter 用 fake 真实 API 形状（如 package 类、并非 module.predict）跑通；对未实现者断言配置启用即提示 stub 而非静默 unavailable。

### W3-EV-24 · P2 · BUG · calibration 把 abstain 标签当风险正例，而 evaluate 明确排除；两套评测口径不一致

- **位置**：`src/calibration.py:255, 286, 310-312`
- **信心**：高（当前数据未出现 abstain，属口径缺陷）

**证据原文**

```text
positive = any(t != "normal" for t in truth)
...
t = rt in truth
...
truth = {t for t in labels[sid] if t != "normal"}
```

**触发条件**：labels CSV 含 risk_type=abstain 的样本（evaluate.py:38/211/269 支持并跳过 ABSTAIN 标签；当前 web_labels 暂无，但这是已声明支持的标签型）。

**影响**：abstain 标签在 calibration 被判为 y_true=1.0、且 exact_match 永远要求 pred 含 'abstain'（_sample_positive 不可能给出），该样本被记为风险正例并在 McNemar/准确率里恒错。两工具对同一标注集的 sample_count/accuracy 对不上。

**修法**：共用 evaluate.ABSTAIN 常量：calibration 的 y_true、_per_type_correct、compare_runs 都先排除 true_set=={abstain}，输出 abstain_label_samples 计数；若要与 evaluate 完全对齐，Brier/ECE 的分母也只包含可评样本。

**测试建议**：labels 含一个 abstain 样本+一个 ppe_missing 样本；断言 evaluate 与 calibration 都不把 abstain 计正例/样本数一致，compare_runs 不恒判它错。

### W3-EV-25 · P2 · BUG · McNemar / paired_bootstrap 遇到不同长度输入静默截断到较短者，不报错也不按样本 ID 对齐

- **位置**：`src/calibration.py:148-152, 177-182`
- **信心**：高

**证据原文**

```text
n = min(len(a), len(b))
b01 = sum(1 for i in range(n) if not a[i] and b[i])
...
n = min(len(a), len(b))
diff = a[:n] - b[:n]
```

**触发条件**：调用方传入长度不同的 a/b 序列（如报告缺失导致 common 变化、按不同顺序排序/过滤）。

**影响**：尾部样本被无声丢弃，若两边只是长度不同且按序号配对不保证同一 ID 时还会错配；p 值和均值差看起来正常。异常在公共 API 被吞掉，集成 bug 被隐藏。

**修法**：入口校验 len(a)==len(b)，不等则 raise ValueError（或改成接收 sample_id→bool 映射按 key 对齐）；调用处传同一 common 顺序。不要用 min 截断。

**测试建议**：长度 3 vs 2 的输入 → 抛 ValueError；长度相同但传有序 ID 的 compare_runs 结果与手算一致；空序列维持现有返回。

### W3-EV-26 · P2 · BUG · calibration._load_run 静默吞掉损坏报告，并让 normalize 后的重名 sample_id 后写覆盖

- **位置**：`src/calibration.py:212-218`
- **信心**：高

**证据原文**

```text
try:
    report = json.loads(p.read_text(encoding="utf-8"))
except Exception:
    continue
out[sid] = report
```

**触发条件**：报告 JSON 截断/编码错；或顶层同时存在 web_x_report.json 与 x_report.json（normalize_sample_id 后同为 x），亦或时间戳前缀不同但归一后同名。

**影响**：损坏报告被当成不存在，sample_count 变小、ECE/Brier 仍在剩余子集给点估计，用户不知道结果不完整；重名时按排序后写覆盖先写且无报错（evaluate._iter_report_data 会 raise）。数据完整性问题，影响校准指标可信度。

**修法**：不要 `except: continue`：记录路径+异常并 raise 或至少让 load 返回 errors 且 main 报错；重复归一 sample_id 抛 ValueError（复用 evaluate 的 seen 逻辑）。测试损坏 JSON/重名文件均 fail loud。

**测试建议**：写坏 JSON 到报告目录→evaluate_calibration/CLI 报清晰错（或 errors 非空且不输出数值）；x_report.json + web_x_report.json 同名→抛错；正常多文件不受影响。

### W3-EV-27 · P2 · BUG · external_agreement CLI 不校验 --models/--limit：空 models 可产出全 NaN 报告并写出非法 JSON，负 limit 直接 traceback

- **位置**：`src/external_agreement.py:116-118, 355-361, 385-389`
- **信心**：高

**证据原文**

```text
models = [m.strip() for m in args.models.split(",") if m.strip()]
...
if limit and limit < len(records):
    rng = random.Random(seed)
    records = sorted(rng.sample(records, limit), key=lambda r: r["id"])
...
ids = [r["id"] for r in records if all(r["id"] in preds[m][mode] for m in models for mode in MODES)]
```

**触发条件**：`--models ""`（或只给逗号）→ models=[]；`--limit -1`。

**影响**：models=[] 时 all(空生成器)=True，ids=全部 records；随后 fleiss kappa 无票数返回 nan、pairwise/unanimous/non_normal nan，round(nan) 仍为 nan，payload 写入非标准 JSON NaN 且 render 出 nan 表/“变化 nan”；程序返回 0 像成功。负 limit 使 random.sample 抛 ValueError（Sample larger than population or is negative），整轮无捕获。

**修法**：argparse 后校验：models 至少 1 个且去重、limit>=0；不满足用 parser.error 给出可读错误；不要让空 models 穿过 all()。summary 内 nan 序列化用 allow_nan=False。

**测试建议**：--models '' → 退出非0且不写报告；--limit -1 → 退出非0可读提示；--limit 0/正值正常；ids 空或 n<2 时返回明确错误而非 NaN 报告。

### W3-EV-28 · P2 · BUG · 置信门对非 Mapping 的 violations/class_check 单元直接当空，畸形 guard 可得 clean no_candidate（与 fail-closed 声明相反）

- **位置**：`src/abstention_confidence_gate.py:393-400, 518-521`
- **信心**：中高（当前 facts_v2_guard 输出为 Mapping，但门自称防御畸形输入）

**证据原文**

```text
viol_raw = g.get("violations") if isinstance(g.get("violations"), Mapping) else {}
...
for rt, cell in cc.items():
    if isinstance(cell, Mapping):
        class_states[str(rt)] = str(cell.get("state") or "")
...
elif class_states and all(s == "checked_not_found" ...) and not guard_nh and not active_viol:
    frame_decision = F_NO_CANDIDATE
```

**触发条件**：历史/上游 guard 结果形状漂移：violations 是活跃项列表（_active_count 本身支持 list/set），或某个 class_checks 值是 state 字符串而不是 {'state':...}。

**影响**：复现：guard status=ok 且全部 checked_not_found，但 violations=['evidence_missing']（列表）→ 输出 frame_decision='no_candidate'、guard_violations=[]、human_required=False。非 Mapping 的 class_check 单元被跳过，若剩下的单元都是 checked_not_found 也可冒充 clean。模块 docstring 称其他不一致 fail-closed，实际畸形输入被当成无违规。

**修法**：对 violations 既接受 Mapping[名称→计数] 也接受 list[str]/bool：非空一律视为 active（未知形状更应 human）；class_checks 每个 key 都应有合法 Mapping+state，非 Mapping/未知 state 加入 unexpected/fail-closed，不要跳过。把 guard 原始类型问题写入 notes。

**测试建议**：violations 为 list/set/str/非0 数、class_checks 值为字符串/None 时断言 human_review_required=True 且非 clean；空 Mapping/空 list 仍允许 clean；正常 guard 回归不变。

## 未覆盖

- 其余全部 src/app/ui 文件不在本子任务范围；本报告不声称它们没有 bug。
- 未执行真实模型/网络评测，因此未对准确率结论或线上数据做实测；复现仅覆盖逻辑层。
- 运行时曾因上游其他 agent 并行改动产生中间结果；本报告以所列 7 文件快照为准，修改前请对行号。

## 返工建议优先级

1. 先修 W3-EV-01～W3-EV-03（calibration 三连：读不到、总体错、失败当满分）— 这三项会让所有校准/显著性结论失效。
2. 再修 W3-EV-04（toolkit 失败当无物体）与 W3-EV-05～W3-EV-07（gate 三条 fail-open）— 都是“静默把不安全状态当正常”的同一家族。
3. W3-EV-08/09 是外部一致性统计口径（解读越权、κ 可被脏标签污染）；W3-EV-10 是评测误差实锤（已有真实报告命中）。
4. P2 按表中优先级处理；建议每项配一条回归最小例，改动前先补旧测试不动点。
