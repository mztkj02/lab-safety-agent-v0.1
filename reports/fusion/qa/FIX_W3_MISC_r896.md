# FIX_W3_MISC_r896 — 修 W3-MISC-01/02/03/04（4 个 P1）

- 执行：`audit-w3-misc`（2026-12-21 23:5x +08:00）
- 范围：只改 `src/zone_registry.py`、`src/evidence_rules.py`、`src/lab_memory.py` + 新增 `tests/test_fix_w3_misc_r896.py`；未动其他源码/UI/数据，未 commit，未重启，未调模型/网络，未打印 key。
- 方式：先写复现失败测试 → 跑红 → 最小修 → 跑绿 → 相关回归。原始输出：[`reports/fusion/qa/fix_w3_misc_r896_pytest.txt`](fix_w3_misc_r896_pytest.txt)（290 passed in 10.01s）。

## 1. 改动文件（SHA256 前缀）

| 文件 | 修前 | 修后 | 行数 |
|---|---|---|---:|
| `src/zone_registry.py` | `47556204CB00E38B` | `2D350481589127F3` | 252 |
| `src/evidence_rules.py` | `54C5D2184EC061E6` | `A2B61DF8270BDE2D` | 135 |
| `src/lab_memory.py` | `7D7F12F6A7B560C9` | `8FBAE28DA4BEEAAD` | 359 |
| `tests/test_fix_w3_misc_r896.py`（新增） | — | `B9DCFFE3264E00A6` | 109 |

（lab_memory 的修前快照仍是 W3 报告终稿 342 行 `7D7F12F6…`；本任务期间没有其他人改动它。）

## 2. 红 → 绿

- **先红**（只跑新测试，改代码前）：
  - 首次跑：15 failed, 8 passed —— 其中 1 条是测试 fixture 自己没给「乙醇」登记别名 `酒精`，已先改测试（加 alias）再跑；
  - 修正 fixture 后的干净红：**14 failed, 9 passed in 0.55s**，失败点正好覆盖 4 个 P1：
    - W3-MISC-01：`不确定在通风橱1` / `不清楚是否在通风橱1` / `未知在通风橱1附近` / `不确定，可能在实验台2` → 返回 `('fume_hood_1'|'bench_2', 0.85)` 而不是 unknown；`无法确定，但看起来在通风橱1` 已因「无」被拦所以没过红。
    - W3-MISC-02：`match_rule("flammable_near_heat", "用酒精灯直接加热盛有乙醇的烧杯") == "R1"`、`…加热烧瓶中的丙酮 == "R1"` → 被降 uncertain/0.49。
    - W3-MISC-03：rejected + R1 证据经 `apply_rules` 变 uncertain、needs_human_review=True。
    - W3-MISC-04：`find("向烧杯中加入硫酸铜溶液") == ['硫酸']` 等 7 组假阳性；`find("取 5 mL 酒精倒入烧杯")` 最初因 fixture 少别名未命中（测试修正后通过）。
- **修后**：`tests/test_fix_w3_misc_r896.py` → **23 passed in 0.52s**。
- **相关回归**（16 个测试文件，含新测试）：**290 passed in 10.01s**，原始输出已存 `reports/fusion/qa/fix_w3_misc_r896_pytest.txt`（UTF-8 文本）。
  - 命令：`.venv\Scripts\python.exe -m pytest tests\test_fix_w3_misc_r896.py tests\test_zone_registry.py tests\test_evidence_rules.py tests\test_lab_memory.py tests\test_sensor_fusion_integration.py tests\test_fix_server_r896.py tests\test_repo_sanity.py tests\test_sensor_fusion.py tests\test_tracking.py tests\test_video_tracking.py tests\test_video_tracking_r896_leak.py tests\test_evidence_fix_r896.py tests\test_pipeline_fixes_r896.py tests\test_fusion_audit_r896.py tests\test_active_evidence.py tests\test_active_evidence_rule_evaluator.py -q --tb=short`
- 环境：`.venv\Scripts\python.exe -B`（`PYTHONDONTWRITEBYTECODE=1`、`PYTHONIOENCODING=utf-8`）。

## 3. 四条修复明细

### W3-MISC-01 · zone_registry · 中文「不确定/未知」句内限定词（`src/zone_registry.py:30-35,195-197`）

- 原因：`_UNKNOWN_RE` 用 `(?:^|\s)…(?:\s|$)` 包中文不确定词，中文句子没有空格就永不命中；`_NEGATIVE_RE` 又不含这些词 → 继续走 alias 扫描，返回 `('fume_hood_1', 0.85)`，可被 `sensor_fusion` 当同区证据。
- 修法（最小）：新增 `_UNKNOWN_CJK_RE = re.compile(r"不确定|不清楚|未知|无法确定|无法判断|难以确认|难以确定|说不准|无区域")`，在 `normalize_location` 的 unknown 判定里 `or _UNKNOWN_CJK_RE.search(prepared)`。**没有**改动原英文 `_UNKNOWN_RE`、alias 扫描与置信度逻辑；也没有把「可能/似乎」纳入（避免扩大误杀，见 §5 残留）。
- 测试（新文件）：5 条参数化句内不确定 → `("unknown", 0.0)`；对照组 `位于通风橱1附近`/`实验台2`/`fume hood 1`/`unknown` 仍正常。

### W3-MISC-02 · evidence_rules · R1 把「直热乙醇/丙酮」当规范加热（`src/evidence_rules.py:21-27,56-58`）

- 原因：R1 只在缺席 `NEAR`（9 个「旁边/周围/敞口/泄漏」词）时成立，词表不含被加热物本身（乙醇/丙酮/易燃液体等）→ 「用酒精灯直接加热盛有乙醇的烧杯」被判 R1。
- 修法（最小）：新增 `R1_FLAMMABLE = ("乙醇","丙酮","甲醇","乙醚","异丙醇","乙酸乙酯","有机溶剂","易燃液体","可燃液体","易燃","可燃")`；R1 条件加 `and not _hit(evidence, R1_FLAMMABLE)`。其余 R2–R5 / NEAR / HEAT / VESSEL 及默认开关不变；`酒精灯火焰直接加热烧杯中的液体` 仍命中 R1（既有正例）。
- 测试：两条易燃加热证据 → `match_rule==""`、`apply_rules` counts=={}、status 保持 confirmed/confidence 0.9；原有 normal-heating 仍 R1。

### W3-MISC-03 · evidence_rules · rejected 被 apply_rules 复活（`src/evidence_rules.py:89-91`）

- 原因：`apply_rules` 遍历 `reviewed` 时完全不看 `finding.status`；复核 Agent 留下的 `status="rejected"` 项（仍在 reviewed 列表里）会被改写成 `uncertain`、`needs_human_review=True`，并追加降级说明、计入 counts。
- 修法（最小）：循环开头 `if getattr(finding, "status", "") == "rejected": continue`。只排除 rejected，不碰其他状态/幂等性（W3-MISC-10 属 P2，未在本次范围）。
- 测试：rejected + R1 证据 → 调用后 `counts=={}`，status 仍 `rejected`、review_verdict/uncertainty/needs_human_review 不变。

### W3-MISC-04 · lab_memory · 子串误命中（`src/lab_memory.py:279-288,306-321`）

- 原因：`_match_name` 只用 `text.find(name)`，仅当别名后面紧跟 `_UTENSIL_SUFFIX`（灯/棉/棉球/炉/喷灯/温度计）才排除，不识别「硫酸铜/硫酸钠/乙醇胺/丙酮酸」等其它化合物。
- 修法（最小、只判断紧邻 tail 前 3 字，不扫整句）：
  - 新增 `_COMPOUND_SUFFIX`：`铜/亚铜/钠/钾/钙/镁/铵/锌/铁/亚铁/铝/钡/铅/银/锰/铬/镍/钴/锶/锂/铯/铷/氢/盐/酯/胺/酐/根/酸/醛/酮/醚/酚`；
  - 新增 `_ESTER_ALKYL` + 规则 `tail[1]=="酯" and tail[0] in ("甲","乙","丙","丁","异丙",…)`，覆盖 `乙酸乙酯/乙酸甲酯`；
  - `_is_false_friend_tail(tail)` 统一判断，`_match_name` 改为 `if not cls._is_false_friend_tail(tail): return True`，未命中则继续找下一次出现（与原来 utensil 循环一致）。
- 测试（新文件）：7 组假阳性（硫酸铜/硫酸钠/硫酸钾+硫酸铵/乙醇胺/乙醇钠/丙酮酸/乙酸钠）→ []；正例（一瓶乙醇/加入硫酸/硫酸溶液/乙醇溶液/丙酮句）仍命中；`酒精灯`/`酒精棉球` 仍排除、`取5mL酒精` 仍命中。

## 4. 影响与兼容性

- 仅 3 个源文件 + 1 个新测试文件；`git diff` 只包含上述增量（无删改其它逻辑）。
- `zone_registry` 现有的 11 条 alias 用例、否定用例、重复 alias 歧义用例、sensor/tracking 共用 zone_id 用例全部通过。
- `evidence_rules` 原有 13 条用例（含 R1 规范加热、R2 水渍、R3/R4/R5、审计写回）全部通过；`tests/test_evidence_fix_r896.py`、`test_pipeline_fixes_r896.py`、`test_fusion_audit_r896.py` 等也过。
- `lab_memory` 原有 22 条（含 pipeline e2e 报告 inventory_hits、utensil 排除、short keyword）全部通过；`test_fix_server_r896.py` 的登记表并发/损坏用例也过。
- 未 commit、未重启服务、未删数据、未使用网络/模型；临时红日志只在 `D:\XHHinfo\tmp\w3_misc_red*.txt`。

## 5. 残留（**未在本次范围**，仍是 P2）

- W3-MISC-05 `_NEGATIVE_RE` 裸「无/非」；06 中文数字 KeyError；07 三索引短路歧义 — 均未动。
- W3-MISC-08 post_arbitration 单槽覆盖、09 启用规则被前序规则遮、10 apply_rules 非幂等 — 未动。
- W3-MISC-11–14 evidence_geometry；15–21 lab_memory 其他边界（EMPTY_STORE 浅拷贝、item_id 复用、畸形 items、清空字段、limit=12、跨进程锁） — 未动。
- 本次修法的已知边界：① `_UNKNOWN_CJK_RE` 只补了 不确定/不清楚/未知/无法确定/无法判断/难以确认/难以确定/说不准/无区域，未纳入「可能/似乎/大概」（避免把「可能位于通风橱1」以外的正常表述扩大误杀；与 W3-MISC-01 的原始建议一致可另议）；② W3-MISC-04 的 `_COMPOUND_SUFFIX` 是词尾枚举（紧邻），不是完整化学命名解析：`盐酸小檗碱`、`乙醇酸`（已由「酸」挡）、`硫酸铜溶液`（已由「铜」挡）等常见形态可挡，但 `盐酸小檗碱` 这类「盐酸+药名」仍可能命中——本次按最小修不扩语义模型，可记后续；③ W3-MISC-02 只补 R1_FLAMMABLE 常见词，未穷举所有易燃试剂，且保留 `NEAR` 缺席判定；④ W3-MISC-03 只跳过 rejected，不解决 W3-MISC-10 的幂等（再次调用同一 confirmed 仍会重复追加说明）。
