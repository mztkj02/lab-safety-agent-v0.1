# code_audit_r896_w3_misc — 第三波补漏 · 5 个外围模块逐行只读审计

- 审计人：`audit-w3-misc`（子 agent，只读；只新增本报告与同名 JSON，临时探针在 `D:\XHHinfo\tmp`）
- 时间：2026-12-21 22:55 +08:00
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 快照：`git HEAD = 9ad232a7fa85b0edddd0b5641ff9ea609aa1f7b5`
- 口径：按用户 21:57 改向——不追准确率，逐行查 bug / 反人性设计 / 该有却没有的功能。

## 0. 快照与覆盖

| 文件 | 行数 | SHA256 | mtime |
|---|---:|---|---|
| `src/lab_memory.py` | 342 | `7D7F12F6A7B560C975D66D3922FA8B57838A2B33B8A989A8C01FB9F2A158431A` | 2026-12-21 22:45:38 |
| `src/zone_registry.py` | 248 | `47556204CB00E38B64F95D23072486AF8A43A6CEF3C016AF37B32D6545A09228` | 2026-12-11 18:10:25 |
| `src/post_arbitration_audit.py` | 126 | `7F14623B5DD47F1366537F8780A59759E1D008D32E98F236618DF183FC4D61F2` | 2026-12-19 01:06:16 |
| `src/evidence_rules.py` | 125 | `54C5D2184EC061E6E4F8877DF379FF05CC38C468AF81D47347244C1667ACDFBA` | 2026-12-19 00:44:01 |
| `src/evidence_geometry.py` | 103 | `A8E2FE7881D3231E3758EC8AC8DC5A3A8363F3D2C0CCDB9A065AB6F69F3E78DC` | 2026-12-19 03:49:51 |

- **审计期间 lab_memory.py 被 audit-server-4 改过**：22:40:10 的快照为 333 行（SHA1 `D6F785A214C9`），22:45:38 变为 342 行（SHA1 `A19EA64CBB5F`，加 r896 的线程锁 / 原子写 / Windows `os.replace` 重试）。本报告所有 `lab_memory.py` 行号与证据原文都按 **342 行终稿快照**；22:40 版里已成立的两个问题（`EMPTY_STORE` 浅拷贝污染、`item_id` 复用）在终稿快照里原样仍存，行号已随 +9 行迁移重取。
- **逐行已读**：`lab_memory.py` 1–342（含改前 333 行版全文）、`zone_registry.py` 1–248、`post_arbitration_audit.py` 1–126、`evidence_rules.py` 1–125、`evidence_geometry.py` 1–103；合计 **944 行，5/5 文件 100%**。未读的只有这些文件之外的调用方段落（见 §4）。
- 复现方式：`D:\XHHinfo\tmp\w3_misc_probe.py`、`D:\XHHinfo\tmp\w3_misc_probe2.py`，`.venv\Scripts\python.exe -B`，只在 `tempfile.TemporaryDirectory()` 里写临时登记表/临时 zones.json；未调模型/网络，未改 app/src/ui/tests/数据，未 commit。

## 1. 总表

| ID | 级别 | 类别 | 标题 | 位置 | 验证 |
|---|---|---|---|---|---|
| W3-MISC-01 | **P1** | BUG | 中文「不确定/未知在通风橱1」不判 unknown，返回 0.85 置信的 `fume_hood_1`，可被传感器融合当同区佐证 | `src/zone_registry.py:26-29,190-191,212-214` | 已复现 |
| W3-MISC-02 | **P1** | BUG | R1 的 NEAR 词表不含乙醇/丙酮/易燃液体，「用酒精灯直接加热盛有乙醇的烧杯」被当「规范加热」降 uncertain | `src/evidence_rules.py:18-20,50-52` | 已复现 |
| W3-MISC-03 | **P1** | BUG | `apply_rules` 不看当前状态：已 rejected 的误报被「降级」复活成 uncertain 并 `needs_human_review=True` | `src/evidence_rules.py:81-86,114-124` | 已复现 |
| W3-MISC-04 | **P1** | BUG | 登记表子串匹配无词界：「硫酸」命中「硫酸铜/硫酸钠」，「乙醇」命中「乙醇胺」 | `src/lab_memory.py:280-304`（关键 292） | 已复现 |
| W3-MISC-05 | P2 | BUG | `_NEGATIVE_RE` 的单字「无」「非」任意位置命中：「通风橱1，无异常」→ unknown | `src/zone_registry.py:22-25,191` | 已复现 |
| W3-MISC-06 | P2 | BUG | 中文数字解析 `_chinese_number` 对「十十号/二十十号」抛 KeyError，`normalize_location` 直接崩 | `src/zone_registry.py:30-31,34-41,46` | 已复现 |
| W3-MISC-07 | P2 | BUG | 精确匹配按 id→name→alias 三个索引依次短路，同名跨索引冲突不判 ambiguous | `src/zone_registry.py:194-199` | 临时配置复现 |
| W3-MISC-08 | P2 | BUG | `post_arbitration` 只有一个槽：多步后处理互相覆盖，早一步的 source/before/after 丢失，审计链断 | `src/post_arbitration_audit.py:71-76,101-106,121-127` | 已复现 + 调用点确认 |
| W3-MISC-09 | P2 | BUG | `match_rule` 只返回第一个命中规则，`apply_rules` 再按 enabled 过滤 → 启 R4/R5 时被未启用的 R1/R3 抢先遮住，永不生效 | `src/evidence_rules.py:47-66,82-85` | 已复现 |
| W3-MISC-10 | P2 | BUG | `apply_rules` 非幂等：同一 finding 再过一遍会重复追加同一条 uncertainty 并重复计数 | `src/evidence_rules.py:86,124` | 已复现 |
| W3-MISC-11 | P2 | BUG | geometry 回填用 `setdefault("bbox_xyxy")`：finding 已有空的/非法 `bbox_xyxy` 时保留旧值，结果 `bbox` 有效而 `bbox_xyxy` 为空 | `src/evidence_geometry.py:71-81` | 已复现 |
| W3-MISC-12 | P2 | MISSING | 文档承诺「future producers: ppe_checks/spills/obstructions by id」，代码只索引 `facts.items`，PPE 等 finding 永远补不到框 | `src/evidence_geometry.py:3-5,57-64,88-90` | 已复现 |
| W3-MISC-13 | P2 | MISSING | `evidence_geometry` 没有生产调用者（仅离线 dry-run 脚本 + tests），主链 findings 的精确 bbox 回填形同虚设 | `src/evidence_geometry.py:50`（全文件） | grep + 调用点 |
| W3-MISC-14 | P2 | BUG | facts 里重复 `instance_id` 时 `dict.setdefault` 静默取第一条，无歧义标志，可能把错的框挂到 finding 上 | `src/evidence_geometry.py:58-64` | 已复现 |
| W3-MISC-15 | P2 | BUG | `dict(EMPTY_STORE, ...)` 浅拷贝共享 `items` 列表：外部删表后 upsert 会永久污染全局 `EMPTY_STORE`，之后任意新登记表初始化都带上旧条目 | `src/lab_memory.py:57-65,112,124,253` | 已复现 |
| W3-MISC-16 | P2 | BUG | 删一条后再新增用 `len(items)+1` 生成 `item_id` → 与现有 id 重复；且更新路径返回的 payload 没有 item_id | `src/lab_memory.py:251-257` | 已复现 |
| W3-MISC-17 | P2 | BUG | `load` 只校验 `items` 是 list，不校验元素；缺 name 的行能读入，`prompt_block` 立刻 KeyError（非 dict 则 upsert/find AttributeError） | `src/lab_memory.py:147-151,219,321-322` | 已复现 |
| W3-MISC-18 | P2 | DESIGN | 可选文本字段 `x or old` 语义：API 传空串永远清不掉 storage/hazard/notes/container/annotated_by | `src/lab_memory.py:242-248` | 已复现 |
| W3-MISC-19 | P2 | DESIGN | docstring 写「别名互相包含就更新，不新增重复条目」，代码只做集合精确相等，`无水乙醇` 与 `乙醇` 会并存两条 | `src/lab_memory.py:205-206,219-220` | 代码对照 |
| W3-MISC-20 | P2 | DESIGN | `prompt_block(limit=12)` 固定截断，第 13 条起只出现在「另有 N 条未列出」，模型永远看不到名称/危害 → 登记了也没效果 | `src/lab_memory.py:315-339` | 代码对照 |
| W3-MISC-21 | P2 | BUG | 锁只进程内：Web 请求与 `main.py annotate` CLI 同时 upsert 仍会丢更新（R896-S3-02 的线程锁修复未覆盖跨进程） | `src/lab_memory.py:81-95,214-256`；`src/main.py:229-231` | 静态确认 |

**合计 21 条：P0 0 / P1 4 / P2 17。** 类别：BUG 16、DESIGN 3、MISSING 2、SECURITY 0。
r883 的 `AUDIT_CODE_r883.md` 经 grep **完全没有提到这 5 个文件**（`lab_memory|zone_registry|post_arbitration_audit|evidence_rules|evidence_geometry` 0 命中），所以本报告 21 条全部是「新发现，不是 r883 仍存在」。
与 r896 已有审计的关系：`R896-S3-02`（lab_memory 并发读改写无锁+非原子写）在本快照已被 server4 修好（RLock + fsync + os.replace），不重复报；**W3-MISC-21 是它残留的跨进程半**。`PIPE-07`（pipeline 构造时缓存 `inventory_block` 导致提示词陈旧）是 pipeline 侧的问题，本文不重复；W3-MISC-20 是 `prompt_block` 自身的 12 条硬上限，与 PIPE-07 成因不同。

---

## 2. 详情

### W3-MISC-01 · P1 · BUG — 中文不确定/未知限定词在句中被忽略，返回 0.85 置信的区域

- **位置**：`src/zone_registry.py:26-29`（`_UNKNOWN_RE`）、`:190-191`（唯一调用）、`:212-214`（alias 扫描）
- **证据原文**：
```python
_UNKNOWN_RE = re.compile(
    r"(?:^|\s)(?:unknown|none|null|n/?a|unregistered|不确定|未知|无法确定|无区域)(?:\s|$)",
    re.IGNORECASE,
)
...
prepared = _prepare_text(text)
if not prepared or _UNKNOWN_RE.search(prepared) or _NEGATIVE_RE.search(prepared):
    return UNKNOWN_ZONE_ID, 0.0
```
- **触发条件**：VLM/sensor 的 location 是自然中文短句，不确定词不在首尾或两侧没有空白：「不确定在通风橱1」「不清楚是否在通风橱1」「未知在通风橱1附近」。`_NEGATIVE_RE` 不含「不确定/不清楚/未知」，中文又没有空格满足 `(?:^|\s)…(?:\s|$)`。
- **实测**：三条分别返回 `('fume_hood_1', 0.85)`（应为 `('unknown', 0.0)`，模块 docstring 自己承诺「negated or ambiguous text stays unknown」）。
- **影响**：`src/sensor_fusion.py:72-76,304` 只按 zone id 相等就允许视觉与传感器互相佐证（`zone_confidence` 只写入行数据，不参与门槛），所以一句「不确定在通风橱1」的视觉事件能和 `通风橱1` 的燃气/温度告警融合成 confirmed 风险——把不确定性洗成了跨模态确认。
- **修法**：中文不确定词单独用无边界正则（如 `不确定|不清楚|未知|无法确定|无法判断|难以确认|说不准|可能在?…`），或把 `_UNKNOWN_RE` 拆成英文带边界 + 中文不带边界两个；不要依赖 `\s`。同时把「可能/大概/似乎」等弱限定纳入（可按需给不同 confidence）。
- **测试建议**：参数化 `normalize_location` 断言 `不确定在通风橱1`、`未知，可能是实验台2`、`不清楚是否在通风橱1`、`无法确定在通风橱1附近` 全为 `("unknown", 0.0)`；再加一条 `fuse_events` 测试：视觉 zone 为「不确定在通风橱1」、传感器为「通风橱1」时风险必须保持 uncertain。
- **信心**：高（两次探针均复现）。
- **r883**：新发现（旧审计未涉及本文件）。

### W3-MISC-02 · P1 · BUG — R1 把「正在加热乙醇」的真风险误当规范加热降级

- **位置**：`src/evidence_rules.py:18-20`（HEAT/VESSEL/NEAR 词表）、`:50-52`（R1 条件）
- **证据原文**：
```python
NEAR = ("周围", "旁边", "附近", "易燃物", "纸张", "溶剂瓶", "试剂瓶", "敞口", "洒", "泄漏")
...
if risk_type == "flammable_near_heat":
    if _hit(evidence, HEAT) and _hit(evidence, VESSEL) and not _hit(evidence, NEAR):
        return "R1"
```
- **触发条件**：默认启用的 R1/R2 下，证据含加热设备+容器词，却用「乙醇/丙酮/甲醇/乙醚/易燃液体/有机溶剂」描述被加热的易燃物，且没有恰好命中 NEAR 那 9 个词。
- **实测**：`match_rule("flammable_near_heat", "用酒精灯直接加热盛有乙醇的烧杯") == "R1"` → `apply_rules` 后 status 从 confirmed 变 uncertain、confidence 0.9→0.49、`needs_human_review=True`。`用电热套加热烧瓶中的丙酮` 同样被 R1 降级。这与 RULE_DESCRIPTIONS 里「未见周围易燃物」相反——乙醇就在烧杯里。
- **影响**：一个最简单、最典型的真易燃风险描述（酒精灯直热乙醇）会被系统自己压成 uncertain；易被误报治理「顺手」消掉，且默认开启。
- **修法**：R1 反向条件不能用 9 个词的缺席来证明；把易燃物词（乙醇、丙酮、甲醇、乙醚、异丙醇、乙酸乙酯、易燃液体、可燃液体、有机溶剂等）加入「不适用 R1」词表，或要求证据明确出现「规范/正常/无易燃物/空烧杯」等肯定措辞才降级；至少把「易燃」「乙醇」「丙酮」加入 NEAR。
- **测试建议**：把 `用酒精灯直接加热盛有乙醇的烧杯`、`电热套加热烧瓶中的丙酮` 列为保持 confirmed 的反例；补 `空烧杯在电热套上加热` 才降级的正例。跑 `tests/test_evidence_rules.py` 回归。
- **信心**：高（已复现）。
- **r883**：新发现。

### W3-MISC-03 · P1 · BUG — `apply_rules` 把已 rejected 的误报复活为 uncertain

- **位置**：`src/evidence_rules.py:81-86,114-124`（循环无 status 守卫，末尾直接写 `finding.status = "uncertain"` / `needs_human_review = True`）
- **证据原文**：
```python
    for finding in findings:
        rule = match_rule(getattr(finding, "risk_type", ""),
                          getattr(finding, "evidence", "") or "")
        if not rule or rule not in enabled:
            continue
        ...
        finding.status = "uncertain"
        finding.severity = "uncertain"
        finding.review_verdict = "rule_downgraded"
        ...
        finding.needs_human_review = True
```
- **触发条件**：复核 Agent 已把一条 R1/R2 文本 find 判为 `rejected`（`src/agents.py:2009-2015` 设 `item.status="rejected"` 且**不从 reviewed 列表移除**），随后 `src/pipeline.py:411` 无条件 `apply_rules(reviewed, enabled_rules)`；find 的 status 是 `"rejected"`，`apply_rules` 完全不看它。
- **实测**：`RiskFinding(risk_type="flammable_near_heat", evidence="用酒精灯直接加热盛有乙醇的烧杯", status="rejected", confidence=0.2)` 经 `apply_rules` 后：`status=uncertain, severity=uncertain, needs_human_review=True, review_verdict=rule_downgraded`，还追加「证据规则降级（R1）」。
- **影响**：人审/复核刚驳回的误报被重写成待人工复核项，等于规则引擎推翻人工复核结论；事件库/报告的状态和待复核数都会变，也污染 `rule_counts`。
- **修法**：循环开头只对 `status in ("confirmed", "warning")`（或至少排除 `rejected/safe/simulated`）应用规则；`status=="uncertain"` 时最多补理由不要再计一次。加注释说明「降级」不能升级已拒绝项。
- **测试建议**：`test_rejected_finding_is_not_resurrected`：rejected + R1 证据 → 调用后仍 rejected、review_verdict/needs_human_review 不变、counts 为空；再用 pipeline 级测试确认 rejected 项不回流人审。
- **信心**：高（已复现）。
- **r883**：新发现。

### W3-MISC-04 · P1 · BUG — 试剂登记表的子串查找没有词界，命中「硫酸铜」里的「硫酸」

- **位置**：`src/lab_memory.py:280-304`，关键 `:292`（`self._match_name(text, n.lower())`）与 `:298`（`text.find(name)`）
- **证据原文**：
```python
names = [item.get("name", ""), *(item.get("aliases") or [])]
if any(n and self._match_name(text, n.lower()) for n in names):
    hits.append(item)
...
@classmethod
def _match_name(cls, text: str, name: str) -> bool:
    start = text.find(name)
    ...
```
- **触发条件**：登记了名字本身是常见化合物前缀的试剂，`find(scene_text)` 在模型场景描述里做纯子串匹配。`_UTENSIL_SUFFIX` 只挡「灯/棉/棉球/炉/喷灯/温度计」这 6 类器具词，不挡化学词尾。
- **实测**：登记「硫酸」「乙醇」后 `find("向烧杯中加入硫酸铜溶液") -> ['硫酸']`、`find("用无水乙醇胺清洗") -> ['乙醇']`、`find("硫酸钠固体放在台面") -> ['硫酸']`；只有 `find("这是一瓶乙醇")` 是正确命中。
- **影响**：`src/pipeline.py:194-195,256` 用 `inventory_hits` 生成 `check_incompatibility` 警告并写入报告 inventory_hits；把硫酸铜/硫酸钠当硫酸、把乙醇胺当乙醇，会产出错误试剂身份与错误相容性告警，还可能让 VLM 沿用错误名称。
- **修法**：用最长匹配并按化学词边界拦截：命中后若紧跟的 1–2 字是成盐/衍生物词尾（铜、钠、钾、钙、镁、铵、盐、酯、胺、酸酐、溶液里的「盐」等）则不算；或维护「名称不得作为其他已登记名称前缀」的冲突校验；至少把 `_UTENSIL_SUFFIX` 扩展成 `_FALSE_FRIEND_SUFFIX` 并对每个登记名做单测。不要只靠 `text.find`。
- **测试建议**：新增参数化：登记硫酸/乙醇/盐酸 → 文本「硫酸铜」「硫酸钠」「无水乙醇胺」「盐酸盐」不得命中；「一瓶乙醇」「加入硫酸」必须命中；`酒精灯` 仍不命中。
- **信心**：高（已复现）。
- **r883**：新发现。

### W3-MISC-05 · P2 · BUG — `_NEGATIVE_RE` 的单字「无/非」任意位置命中，正常地点句被打成 unknown

- **位置**：`src/zone_registry.py:22-25`，应用在 `:191`
- **证据原文**：`r"|非|不是|并非|不在|没有|未在|除了|除外|其他|别的|不同|另一个|另外一个|无"`
- **触发条件**：location 句子里含「无」「非」「其他」等字但不是否定位置，如「通风橱1，无异常」「没有发现异常，位于实验台2」「非常靠近实验台2」。
- **实测**：`normalize_location("通风橱1，无异常") == ("unknown", 0.0)`；`没有发现异常，位于实验台2` 同样 unknown（后者被判负也合理，但前者只是「无异常」）。
- **影响**：把「通风橱1 无异常」这种很自然的描述丢成 unknown → 传感器融合无法按同区域匹配（只损失关联，不会错配）。这是安全侧的保守误杀，P2。
- **修法**：移除裸单字「无」「非」，改为明确的否定短语（「非通风橱」「不在…」「无…区域」），或在匹配「无」时要求后接区域/位置相关词（「无区域」「无定位」）。「无异常」这类应排除在否定词之外。
- **测试建议**：新增 `通风橱1，无异常`→`fume_hood_1`、`没有看到人，位于实验台2` 保留区域、`非通风橱1` 仍 unknown。
- **信心**：高（已复现）。
- **r883**：新发现。

### W3-MISC-06 · P2 · BUG — 中文数字「十十号」让 `normalize_location` 抛 KeyError

- **位置**：`src/zone_registry.py:30-31`（正则）、`:34-41`（`_chinese_number`）、`:46`（`_prepare_text` 中调用）
- **证据原文**：
```python
def _chinese_number(value: str) -> str:
    if "十" not in value:
        return "".join(str(_CHINESE_DIGITS[char]) for char in value)
    tens, ones = value.split("十", 1)
    number = (_CHINESE_DIGITS.get(tens, 1) if tens else 1) * 10
    if ones:
        number += _CHINESE_DIGITS[ones]
```
- **触发条件**：模型输出/传感器地址含「十十号」「二十十号」「第十二三号」等非规范中文数。`_CHINESE_NUMBER_RE = r"([零〇一二三四五六七八九十]+)号"` 会匹配到并调用。
- **实测**：`_prepare_text("十十号")` → `KeyError: '十'`；`ZoneRegistry.load().normalize_location("十十号通风橱")` 同样直接抛 KeyError（不是返回 unknown）。
- **影响**：`normalize_location` 被 `sensor_fusion._sensor_row/_visual_row`、`tracking.TrackingEngine` 的配置解析调用；异常没有兜底，会中断整次融合/跟踪。输入来自 VLM/OCR 文本，错字形是现实存在的。
- **修法**：把 `_chinese_number` 改成严格校验：仅接受 `[一二...九]?十[一二...九]?` 或纯位数；不合法时 `return value` 原样回退（而不是抛）。或者在 `_prepare_text` 里 try/except 跳过替换。
- **测试建议**：参数化 `_prepare_text("十十号")` 不抛异常且原样返回；`normalize_location("十十号通风橱")` 返回 unknown；`第十二号`→`12号`、`二十号`→`20号` 保持。
- **信心**：高（已复现）。
- **r883**：新发现。

### W3-MISC-07 · P2 · BUG — 精确匹配的 id/name/alias 三索引依次短路，跨索引歧义不判 unknown

- **位置**：`src/zone_registry.py:194-199`
- **证据原文**：
```python
for index, confidence in ((self._ids, 1.0), (self._names, 0.98), (self._aliases, 0.95)):
    matches = index.get(compact, set())
    if len(matches) == 1:
        return next(iter(matches)), confidence
    if len(matches) > 1:
        return UNKNOWN_ZONE_ID, 0.0
```
- **触发条件**：自定义 zones.json 中，一个 zone 的 name 恰好等于另一个 zone 的 alias（例如 zone_a alias「共用」、zone_b name「共用」）；或者 alias 文本同时命中不同 index。当前 `configs/zones.json` 没这种冲突，属配置可触发的潜在错误。
- **实测**：用临时 zones.json（zone_a alias=共用、zone_b name=共用）加载后 `normalize_location("共用") == ("zone_b", 0.98)`，而不是 `("unknown", 0.0)`。
- **影响**：模块宣称「ambiguous text stays unknown」，但跨索引不检查；当前配置侥幸无冲突，一旦运营加 zone 就可能静默选错区域，进而让 sensor fusion 错配。
- **修法**：先跨 index 求并集：`all_matches = self._ids.get(compact,set()) | self._names.get(compact,set()) | self._aliases.get(compact,set())`；若 `len(all_matches)>1` 返回 unknown，`len==1` 再按来源定 confidence。
- **测试建议**：加临时配置测试（同上）；再加当前 config 的回归确认现有别名解析不变。
- **信心**：高（临时配置已复现）。
- **r883**：新发现。

### W3-MISC-08 · P2 · BUG — `post_arbitration` 单槽覆盖，多步后处理的审计链只剩最后一步

- **位置**：`src/post_arbitration_audit.py:71-76`、`:101-106`、`:121-127`（三处都直接 `audit["post_arbitration"] = {...}`）；相关调用：`pipeline.py:467-476`（ensure 新增 zoom 项）→ `pipeline.py:511-518`（goggles veto 降级）；`pipeline.py:411`（evidence_rule 降级）→ `pipeline.py:840-846`（temporal persistent 加分）
- **证据原文**：
```python
    audit["post_arbitration"] = {
        "source": source,
        "action": "downgrade",
        "before": before,
        "after": _snapshot(finding),
    }
```
- **触发条件**：同一 finding 经过两次以上后置处理。真实路径①：ppe_zoom 新增 ppe_missing 项（ensure，action=`rule_reentry`）→ goggles veto 把它降级（downgrade，source=`goggles_detected_veto`）。②：evidence_rules 的 R1/R2 降级 → 视频多数帧持续守到，temporal persistent 走 `annotate_post_arbitration`（before 只传 confidence/status）。两次都会覆盖 `post_arbitration`、`review_opinion`、`selected_source`、`reason`。
- **实测**：`annotate(...,source="fusion")` 后 `downgrade(...,source="evidence_rule:R1")`，`audit["post_arbitration"]["source"] == "evidence_rule:R1"`，只剩一个槽（`keys: input, post_arbitration, review_opinion, selected_source, reason`），第一步无痕。
- **影响**：模块的承诺是「仲裁之后任何改判都必须留下来源、前后状态与理由」；现在前面一步的 before/after 与来源丢失。人工复核审计时无法还原「本项系 ppe_zoom 新增、后又被 goggles 否决」或「先被 R1 降级、后经跨帧加分」的完整经过。
- **修法**：把 `post_arbitration` 改为历史数组（如 `post_arbitration_log` append，`post_arbitration` 仅保留最新作兼容），或每次 append 到 `audit.setdefault("post_arbitration_history", []).append(...)`；`review_opinion`/`selected_source`/`reason` 也保留初值到 input 或 history 里。
- **测试建议**：顺序调用 ensure→downgrade、downgrade→annotate，断言两条来源都保留且顺序正确；跑 pipeline 的 ppe_zoom/goggles 组合用例。
- **信心**：高（已复现；调用顺序从 pipeline 源码确认）。
- **r883**：新发现。

### W3-MISC-09 · P2 · BUG — 启用的规则被未启用的高优先规则「遮住」而不生效

- **位置**：`src/evidence_rules.py:47-66`（match_rule 只返回第一个命中）、`:82-85`（apply_rules 拿到后被 enabled 过滤就 continue）
- **证据原文**：
```python
    for finding in findings:
        rule = match_rule(getattr(finding, "risk_type", ""),
                          getattr(finding, "evidence", "") or "")
        if not rule or rule not in enabled:
            continue
```
- **触发条件**：`enabled=("R4",)` 或 `("R5",)` 等只开启后置实验规则的配置；证据同时满足前序规则。R4 和 R5 是文档说「需显式开启」的规则。
- **实测**：证据「加热板加热烧瓶，可能是乙醇」→ `match_rule == "R1"`，`apply_rules(..., enabled=("R4",))` → counts={}、status 仍 confirmed（R4 本该命中）。「锥形瓶装有不明液体，可能管理不当」→ `match_rule == "R3"`，enabled=("R5",) 同理不生效。同样被遮的还有 R4 被 R1、R5 被 R3。
- **影响**：用户按文档开启 R4/R5，但最典型的 R4/R5 证据往往同时命中 R1/R3，于是开了等于没开，产出与预期不符且没有告警。
- **修法**：`match_rule` 改成 `match_rules(...)` 返回全部命中（如 ["R1","R4"]），`apply_rules` 取第一个 `in enabled` 的；或 `match_rule(risk_type, evidence, enabled=...)` 只返回启用的规则。
- **测试建议**：为 R4/R5 加「同时命中 R1/R3 但只启 R4/R5 时仍生效」的用例；并保留现有 R1 默认测试。
- **信心**：高（已复现）。
- **r883**：新发现。

### W3-MISC-10 · P2 · BUG — `apply_rules` 非幂等：二次调用重复追加同一降级说明

- **位置**：`src/evidence_rules.py:86`（每次 `counts[rule] += 1`）、`:124`（无条件拼接 note）
- **证据原文**：`finding.uncertainty = (finding.uncertainty + "；" + note).strip("；")`
- **触发条件**：同一 finding 对象被 `apply_rules` 处理两次（重试、二次复核/缓存复用、或同一批对象被重复传入）。
- **实测**：同一条（R1 证据）调两次 `apply_rules([f])` 后 `f.uncertainty` 变成「证据规则降级（R1）：…；证据规则降级（R1）：…」两遍；每次 counts 都 `{'R1': 1}`，累计会翻倍。
- **影响**：报告 uncertainty 文本重复（肉眼难看、长度膨胀），`rule_counts` 累计虚高；审计里看不出是重试还是真两条。
- **修法**：入口跳过已 `review_verdict=="rule_downgraded"` 的 finding，或先按同一 note 去重；counts 只在首次应用时计。
- **测试建议**：连续两次 apply_rules 断言 uncertainty 只含一次 note、第二次 counts 为空（或 0）；用现有 test_evidence_rules 回归。
- **信心**：高（已复现）。
- **r883**：新发现。

### W3-MISC-11 · P2 · BUG — `setdefault("bbox_xyxy")` 保留已有的空/非法 bbox_xyxy，回填后两字段不一致

- **位置**：`src/evidence_geometry.py:71-81`
- **证据原文**：
```python
        existing = _first_box(f)
        if existing is not None:
            out.append(f)
            continue
        ...
        if box is not None:
            f["bbox"] = box
            f.setdefault("bbox_xyxy", list(box))
            f["geometry_source"] = SOURCE
```
- **触发条件**：finding 自带 `bbox_xyxy: []`（或非法/倒序值）而 `bbox` 缺失/空；规则 finding 的 to_dict 常会带一个空 `bbox_xyxy`。`_first_box(f)` 认为两者都无效（返回 None → 继续回填），但 `setdefault` 发现 key 已存在就不覆盖。
- **实测**：`{"instance_id":"i1","bbox_xyxy":[],"bbox":[]}` + facts 有效框 → 结果 `bbox=[10,20,100,120]`、`bbox_xyxy=[]`、`enriched_count=1`。
- **影响**：下游若按无歧义的优先顺序读 `bbox_xyxy`（绝大多数检测/规则代码，如 `models.from_dict`、`agents._detection_bbox` 都先认 `bbox_xyxy`）就会得到空框，等于回填无效且两个字段互相矛盾；本次测试只因只断言 `bbox` 没抓到。
- **修法**：回填时只要 `bbox_xyxy` 无效就显式覆盖：`if _first_box({"bbox_xyxy": f.get("bbox_xyxy")}) is None: f["bbox_xyxy"] = list(box)`；或干脆统一只写 `bbox` 并删除陈旧 `bbox_xyxy`。
- **测试建议**：给 `test_evidence_geometry.py` 加「finding 自带 bbox_xyxy=[]/非法值、facts 有合法框」用例，断言两个字段一致且 `valid_bbox(result["bbox_xyxy"]) is True`。
- **信心**：高（已复现）。
- **r883**：新发现。

### W3-MISC-12 · P2 · MISSING — 文档承诺支持 ppe_checks/spills/obstructions，代码只读 facts.items

- **位置**：`src/evidence_geometry.py:3-5`（docstring）、`:57-64`（只 `facts.get("items")`）、`:75-77`（只按 instance_id 查 `by_key`）
- **证据原文**：
```
only match an existing instance id to a real numeric bbox already in
``facts.items`` (or, for future producers, ppe_checks/spills/obstructions by id).
...
    items = facts.get("items") if isinstance(facts.get("items"), list) else []
    by_key: Dict[str, Mapping[str, Any]] = {}
    for row in items:
```
- **触发条件**：facts 只有 `ppe_checks`/`spills`/`obstructions`（没有 items，或有 items 但目标对象在 ppe_checks 里，如 `person_id`）。
- **实测**：`{"items": [], "ppe_checks":[{"person_id":"p1","bbox_xyxy":[1,2,3,4]}]}` + finding `{"risk_type":"ppe_missing","instance_id":"p1"}` → `enriched_count=0, unresolved_count=1`。
- **影响**：PPE 缺失/洒漏/障碍类 finding 无法从对应结构化事实拿到 bbox；主动取证 `plan_active_evidence` 又依赖 finding 的 bbox 才发定向 crop（`active_evidence.py:92+`），这些类别的补证一直缺位。这是模块自称支持但没做的部分。
- **修法**：按文档把 `facts["ppe_checks"]`、`facts["spills"]`、`facts["obstructions"]` 都建索引，并接受 `person_id`/`item_id`/`container_id` 作为 key；key 冲突（同 id 多个来源不同框）按 W3-MISC-14 的方式判歧义。
- **测试建议**：三条分别用 ppe_checks/spills/obstructions 的 fixture 断言 enriched_count==1 且 matched_item 来源字段正确。
- **信心**：高（已复现）。
- **r883**：新发现。

### W3-MISC-13 · P2 · MISSING — evidence_geometry 无生产调用者，只在离线 dry-run 里生效

- **位置**：`src/evidence_geometry.py:50`（`enrich_findings_from_facts`）；全仓 grep：`src/**/*.py` 除自身 0 命中，`app/server.py` 0 命中
- **证据原文**（grep 结果）：
```
src/evidence_geometry.py:50  def enrich_findings_from_facts(...)
scripts/geometry_enrichment_dev_dry_run.py:15  from evidence_geometry import ...
tests/test_evidence_geometry.py:6  from evidence_geometry import ...
app/pipeline.py: evidence_geometry 0 命中；app/server.py 0 命中
```
- **触发条件**：任何真实 `/api/analyze`、pipeline、CLI 分析路径。
- **影响**：模块文档说给 findings 补精确 bbox，但主链从不调用——findings 的 geometry 仍是空，`active_evidence` 的 `no_reliable_bbox` skip（dry-run 报告 189 份里 105 条 skip）无法改善。**这模块目前只是一份「测完就搁置」的能力**，用户看不到任何功能变化。
- **修法**：在 findings 产出后（pipeline 合并前/后）调用 `enrich_findings_from_facts(findings, facts)` 并接收返回的 dict 列表（注意现有调用方对 RiskFinding 对象的属性依赖，转换要闭环），或明确在文档/README 写明「仅离线测量、未交付」并删掉承诺性描述。
- **测试建议**：加一个端到端：带 instance_id 的 finding + facts 有框 → `analyze` 报告的 finding 带 `geometry_source` 且 bbox 正确；否则至少用 grep 断言型测试保证「生产入口有 import」。
- **信心**：中高（grep + 调用点；不排除产品方有意先 dry-run）。
- **r883**：新发现。

### W3-MISC-14 · P2 · BUG — facts 重复 instance_id 时静默取第一条，可能错配框

- **位置**：`src/evidence_geometry.py:58-64`
- **证据原文**：
```python
    for row in items:
        if not isinstance(row, Mapping):
            continue
        for key in ("instance_id", "id"):
            if row.get(key) not in (None, ""):
                by_key.setdefault(str(row[key]), row)
```
- **触发条件**：`facts["items"]` 里两行同 `instance_id`（模型复用了 `item_1` 这种自拟 id，或同名 `id`/`instance_id` 交叉），框不同。
- **实测**：两条 instance_id=i1，name=第一瓶/[1,2,3,4] 与 第二瓶/[10,20,30,40] → 结果取第一瓶的框，provenance.matched_item.name=第一瓶，无任何歧义提示。
- **影响**：finding 会得到一个看似「精确匹配」的框，实际可能是另一只瓶的；叠加 active evidence 的 crop/视觉证据会错位——比 resolved none 更坏（模块自己的原则是「No guessing」）。
- **修法**：`by_key` 改为存列表；同一 key 存在多行且 bbox 不同时，该 key 视为歧义 → 不 enrich（unresolved 计数 + reason `ambiguous_instance_id`），或至少 provenance 里标记 conflicts 并拒绝。
- **测试建议**：加重复 instance_id 用例，断言 enriched_count==0、unresolved_count==1、不写 geometry_source；同 id 同框重复行可容忍。
- **信心**：高（已复现）。
- **r883**：新发现。

### W3-MISC-15 · P2 · BUG — `EMPTY_STORE` 浅拷贝共享 items 列表：一次删表后的 upsert 会污染全局并传染新登记表

- **位置**：`src/lab_memory.py:57-65`（EMPTY_STORE 的 `"items": []`）、`:112`（`dict(EMPTY_STORE, updated_at=_now())` 初始化新文件）、`:124`（FileNotFound 时同样浅拷贝）、`:253`（`data["items"].append(payload)`）
- **证据原文**：
```python
return dict(EMPTY_STORE, updated_at=_now())
...
data["items"].append(payload)
```
- **触发条件**：登记表在 `LabInventory(...)` 构造之后被外部删除（清理脚本、杀软隔离、手动删 memory/lab_inventory.json），随后走 upsert（读 → 文件不存在 → 拿 EMPTY_STORE 浅拷贝 → append）。
- **实测**（临时目录）：`a=LabInventory(p1)` → `p1.unlink()` → `a.upsert("乙醇", hazard_class="flammable")` → 全局 `EMPTY_STORE["items"]` 变成 `['乙醇']`；随后 `b=LabInventory(p2)`（全新路径）初始化出来的表就已含 `['乙醇']`；再删 p1 后 `a.load()` 也从「空表」复活出乙醇。
- **影响**：跨文件/跨项目/测试之间的试剂数据串味；被删的数据在内存里永不消失，并被写进未来的新文件。在单元测试里会让后续「空表」断言随机失败；对真实用户则是删了登记表之后又写回一条旧试剂。
- **修法**：`copy.deepcopy(EMPTY_STORE)` 或改成 `_empty_store()` 工厂每次新建；`_load_unlocked` 的 FileNotFound 分支同样用工厂。
- **测试建议**：复现上面的临时目录流程：upsert→断言 `EMPTY_STORE["items"] == []`、第二个仓库 items 为空、删除后 load 为空表；再跑一遍 `test_lab_memory*`。
- **信心**：高（已复现）。
- **r883**：新发现。

### W3-MISC-16 · P2 · BUG — 删除后新增会复用 item_id；更新返回值又缺 item_id

- **位置**：`src/lab_memory.py:251-257`
- **证据原文**：
```python
if item is None:
    payload["item_id"] = f"item_{len(data['items']) + 1:03d}"
    data["items"].append(payload)
else:
    item.update(payload)
self.save(data)
return payload
```
- **触发条件**：先 upsert A、B（id item_002、item_003），`remove("A")` 后再 upsert C → `len(items)+1 == 2` → C 也拿 `item_002`。另：更新已有条目时 `payload` 没带 `item_id`，`return payload` 与新建分支结构不一致。
- **实测**：stored ids `['item_001','item_003','item_003']`；更新后返回 payload `"item_id" in ... == False`。
- **影响**：`item_id` 是 `agents.py:421-423` 匹配 `inventory_ids`、报告/API 的条目身份；重复 id 下 `inventory_ids` 集合无法区分两条、报告里若按 id 关联会串。API `payload["item"]` 对更新请求缺 `item_id`，前端拿到新条目/旧条目两种形状。
- **修法**：`item_id` 用 `max(已有序号)+1` 并查重（或 uuid/单调计数器）；更新分支 `payload["item_id"] = item.get("item_id")`。另建议 `remove` 不回收 id。
- **测试建议**：`test_item_id_not_reused_after_remove` 断言三条 id 两两不同；`test_upsert_update_returns_item_id` 断言更新返回值带原 id。
- **信心**：高（已复现）。
- **r883**：新发现。

### W3-MISC-17 · P2 · BUG — `load` 不校验 items 元素；缺 name 的行读得进但 prompt_block 立即 KeyError

- **位置**：`src/lab_memory.py:147-151`（只检查 `isinstance(data.get("items"), list)`）、`:219`（`candidate.get`，元素非 dict 则 AttributeError）、`:321-322`（`bits = [item["name"]]`）
- **证据原文**：
```python
if not isinstance(data.get("items"), list):
    raise InventoryDataError(...)
...
for item in items[:limit]:
    bits = [item["name"]]
```
- **触发条件**：人工编辑/损坏的登记表，items 是 list 但某元素缺 `name`：`{"version":1,"items":[{"aliases":["x"]}]}`。`load()` 返回成功，`prompt_block()` 抛出 `KeyError: 'name'`。
- **实测**：临时文件写入上面 JSON → `inv.items()` 正常返回；`inv.prompt_block()` → `KeyError: 'name'`；`inv.find("x")` 还用 `item.get` 返回了缺名条目。若元素是字符串，`upsert` 里 `candidate.get` 会 AttributeError。
- **影响**：`pipeline` 构造时 `self.inventory_block = self.inventory.prompt_block()`（`pipeline.py:88`）会直接构造失败，或每次 `/api/inventory` 的 `check_incompatibility` 拿到缺字段 item 崩溃；错误提示还是裸 KeyError 而非「登记表已损坏」。
- **修法**：`_load_unlocked` 逐条校验 item 是 dict、`name` 为非空 str、`aliases` 为 list[str]（其余字段类型容错），不合法就抛 `InventoryDataError`（带 index），保持与 JSON 损坏同口径、不覆盖原文件。
- **测试建议**：给 `load` 加坏 items 用例（缺 name、元素为 str、aliases 非 list）断言抛 `InventoryDataError`；现有「损坏不覆盖」测试一并跑。
- **信心**：高（已复现）。
- **r883**：新发现。

### W3-MISC-18 · P2 · DESIGN — 可选字段用 `x or old`：空串清不掉 storage/hazard/notes

- **位置**：`src/lab_memory.py:242-248`
- **证据原文**：
```python
"container": container or (item or {}).get("container", ""),
"storage": storage or (item or {}).get("storage", ""),
"hazard": hazard or (item or {}).get("hazard", ""),
...
"notes": notes or (item or {}).get("notes", ""),
```
- **触发条件**：更新已有条目，希望把「存放位置」「危害说明」「备注」等清空；API 用 `data.get(...) or ""`（`app/server.py:4396-4400`）传进空串。
- **实测**：upsert(storage="A柜", hazard="易挥发", notes="n1") 后再 upsert(storage="", hazard="", notes="") → 返回仍是 `A柜 | 易挥发 | n1`。
- **影响**：用户把试剂从危险柜移到普通台面/删除备注时改不掉旧值（只能删掉整条再重登）；错误的存放位置还进入提示词和相容性判断。这是「反人性设计」。
- **修法**：区分「未提供」与「清空」：参数默认 `None`，`x if x is not None else old`；server 层对客户端没传的字段不传 None，明确传 "" 时才清空。
- **测试建议**：upsert 带 storage 再 upsert(storage="") 断言变空；不传 storage（None）断言保持旧值。
- **信心**：高（已复现）。
- **r883**：新发现。

### W3-MISC-19 · P2 · DESIGN — 文档说「别名互相包含就更新」，代码只做精确相等，重复条目录

- **位置**：`src/lab_memory.py:205-206`（docstring）对照 `:219-220`（代码）
- **证据原文**：
```
同名（或别名互相包含）就更新，不新增重复条目——否则登记表会被同一个试剂
的多条记录淹没，相容性检查也会重复报警。
...
names = {candidate.get("name", ""), *(candidate.get("aliases") or [])}
if name in names or any(a in names for a in alias_list):
```
- **触发条件**：先登记「乙醇」aliases=["酒精"]，再登记「无水乙醇」；代码里 `name in names` 为 False，`any(a in names ...)`（alias_list 为空）也为 False → 新增第二条。
- **影响**：与 docstring 承诺相反，同一试剂登记多次会产出重复记录（提示词重复、相容性重复告警）——正是注释说要避免的事。要么实现包含匹配，要么改文档并在提交时提示「疑似同名条目」。
- **修法**：如果「包含」是产品意图，就做规范化后的子串/包含判断并复用现有条目（同时注意 W3-MISC-04 的误命中问题，二者要一起设计）；如果只想要精确，则把 docstring 改写并给重复提示。
- **测试建议**：按产品决策补一条用例：登记乙醇后再登记无水乙醇时，期望是一条还是两条；若一条则断言 aliases 合并。
- **信心**：中高（代码对照；未跑该段，因为只读临时验证可复现）。
- **r883**：新发现。

### W3-MISC-20 · P2 · DESIGN — `prompt_block(limit=12)` 硬上限：第 13 条起登记了也没有提示词效果

- **位置**：`src/lab_memory.py:315-339`（`:321` `for item in items[:limit]`，`:332` 只报「另有 N 条未列出」）
- **证据原文**：
```python
def prompt_block(self, limit: int = 12) -> str:
    ...
    for item in items[:limit]:
        ...
    more = f"\n（另有 {len(items) - limit} 条未列出）" if len(items) > limit else ""
```
- **触发条件**：登记表超过 12 条（正常实验室很容易超过）；`pipeline.py:88` 用默认 limit 调用，没有任何排序/搜索/分页。
- **影响**：第 13 条起模型只看到「另有 N 条未列出」，看不到名称/危害，而后面又指示「如画面中出现上述物品，请用登记表里的名称称呼它」；用户新登记的条目排最后被截掉，会觉得「登记了没用」，且不会收到任何提示。规则侧 `inventory_hits` 仍用全部条目，提示词与规则口径不一致。
- **修法**：提高/配置上限；或只把名称+危害类别压成紧凑列表（每条 <20 token，几十条也可承受）；至少按与当前画面相关的命中优先列出并显式警告用户「超过 12 条，部分未注入」。
- **测试建议**：登记 13 条后调用 prompt_block，断言第 13 条名称出现（或返回 warning）；并确认 pipeline 的 prompt 与 inventory_items 一致。
- **信心**：中高（代码直接可见，未专门跑 13 条用例）。
- **r883**：新发现。

### W3-MISC-21 · P2 · BUG — 线程锁不跨进程：Web 请求与 CLI `annotate` 并发 upsert 仍会丢更新

- **位置**：`src/lab_memory.py:81-95`（`_INVENTORY_LOCKS` 是模块级 `threading.RLock` 字典，无文件锁）、`:214-256`（持锁读改写）；`src/main.py:229-231`（`annotate` 子命令另起进程 `LabInventory(...).upsert(...)`）；`app/server.py:4353-4354`（每个请求新建 LabInventory）
- **证据原文**：
```python
_INVENTORY_LOCKS: Dict[str, threading.RLock] = {}
...
with _inventory_lock(self.path):
    data = self.load()
    ...
    self.save(data)
```
- **触发条件**：server 进程收到 `/api/inventory` POST 的同时，用户在终端跑 `python src/main.py annotate ...`（或另一个 server/测试进程）。两者各自有独立锁对象，都读到旧 JSON，各自 os.replace，后写覆盖先写；`os.replace` 原子只保证文件不撕裂，不保证读改写不丢。
- **影响**：人工登记的一条试剂被静默覆盖丢失（正是 server4 修的 R896-S3-02 的另一半）；由于 CLI annotate 是文档提供的人工登记入口，这不是纯理论场景。
- **修法**：在 threaded lock 外再加进程间文件锁（Windows `msvcrt.locking` / `portalocker`；或锁文件 + O_EXCL 重试），把 load→改→save 整段包住；或让 CLI 走 HTTP API 而不直接写文件。
- **测试建议**：两个进程各 upsert 20 条不同名字（交错写），断言最终 items 为 40 条不丢失；临时目录即可。
- **信心**：中高（静态确认：全文件只有 threading.RLock；调用路径已核实）。
- **r883**：新发现；与 R896-S3-02 同源但线程级修复未覆盖跨进程，**不重复记入它的线程并发结论**。

---

## 3. 建议修复顺序（给 lead）

1. **W3-MISC-02**（R1 真阳性降级，默认开启，改动最小：扩 NEAR 词表/加易燃物词）。
2. **W3-MISC-03**（rejected 复活，pipeline 默认路径）。
3. **W3-MISC-01**（不确定性 zone 被当 0.85 融合佐证）。
4. **W3-MISC-04**（登记表子串误命中）。
5. 其余 P2 按模块分批：zone_registry（05/06/07）→ evidence_rules（09/10）→ post_arbitration_audit（08）→ evidence_geometry（11-14）→ lab_memory 边界（15-21，其中 21 可与 server4 的锁修复合并处理）。

## 4. 已读行号范围 / 未覆盖

| 文件 | 已读行号 | 未覆盖 |
|---|---|---|
| `src/lab_memory.py` | 1–342（22:45:38 终稿快照；22:40:10 的 333 行版也读过 1–333） | 该文件 0 行未读 |
| `src/zone_registry.py` | 1–248 | 0 行未读 |
| `src/post_arbitration_audit.py` | 1–126 | 0 行未读 |
| `src/evidence_rules.py` | 1–125 | 0 行未读 |
| `src/evidence_geometry.py` | 1–103 | 0 行未读 |

- **合计 944 行全读**（其中 lab_memory 终稿 342 行；改前旧快照另算）。
- **跨文件只读核对（非全量，只读调用点）**：`src/pipeline.py:74,87-88,130-170,194-199,256,333,354-433,450-528,735-853`；`src/agents.py:233-477,1039-1041,1266-1267,1510-1537,1895-2066,2205-2316`；`src/sensor_fusion.py:60-87,160-235,304`；`src/tracking.py:628-657`；`src/main.py:227-250`；`app/server.py:4350-4424`；`configs/zones.json` 全文、`configs/strategy_current.json` 的 `evidence_rules` 字段（当前为 `["R1","R2"]`）、`tests/test_zone_registry.py` 全文、`tests/test_evidence_rules.py` 全文、`tests/test_evidence_geometry.py` 全文；`reports/fusion/qa/AUDIT_CODE_r883.md` 全文（grep 过本 5 文件 0 命中）。
- **未覆盖**：没有全量读上述调用方文件的其他段落；没有跑整仓 pytest（只跑了两个临时探针脚本，均 `.venv\Scripts\python.exe -B`，无网络/模型/浏览器）；没有修改 app/src/ui/tests/configs/数据；没有 commit/删除数据。`app/server.py` 在本次审计时也有其他 agent 改动，本文对它的引用只为调用点上下文，不作为行号基准。
- **无法验证/保留**：`lab_memory.py` 在 22:45 之后是否还会被 server4 继续改动未知；本文全部结论以 §0 的 SHA256 为准（写报告前再次核对）。`W3-MISC-13` 是否属「有意先 dry-run」存疑，按文档承诺口径报为 MISSING（中等信心）。`W3-MISC-21` 为静态确认，未做双进程压测复现。

## 5. 看到但未单列（避免噪声；供参考）

- `zone_registry.py`：只写 `name` 不写 alias 的 zone，句子中出现全名（如「位于甲区附近」）不会命中（alias 扫描只遍历 aliases；临时配置已验证返回 unknown）。当前 `configs/zones.json` 每条都把全名写进了 aliases，故当前不可达，不单列。
- `zone_registry.get_default_registry` 有 `lru_cache(maxsize=1)`：运行中改 `configs/zones.json` 后验收不到，需重启。属可接受配置约定。
- `lab_memory`：`upsert` 名字匹配区分大小写（`Ethanol` vs `ethanol` 会新建两条）；`find` 每次 `items()` 都读盘；`prompt_block` 对 `hazard`/`storage` 等自由文本不做转义直接拼进提示词（本地人工输入，注入风险低）。未单列。
- `evidence_rules` 的 R1–R5 本身就是 dev 集启发式（注释已承认 R3 误伤真阳性），本文只报了与自身描述/调用合同相矛盾的（02/03/09/10），没有把「规则不完美」泛泛列为 bug。
