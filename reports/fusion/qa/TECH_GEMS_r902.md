# LabScope 技术细节巧思全清单（r902，2026-12-23）

> 来源：复盘 §2（主链/硬门/状态机/预算）、§6 踩坑、§10 UX、§11 安全、§15.7–15.9、§16 补记。
> 口径：**默认主链**（不设环境变量、不改策略时的行为）。共 67 条，按主题分 8 组。

## 一、判定：把「不确定」关进确定性边界（1–11）

1. **一次感知，不是三个 LLM 投票**：默认只有 1 次 VLM 感知调用（combined_precheck）；风险分析、证据复核、仲裁全是确定性代码（analysis.use_llm=false、review.use_llm=false）。便宜、可复现。
2. **三态 + 路由不是结论**：confirmed / uncertain / rejected 是证据状态；auto_candidate 只是路由标签，恒写 auto_confirm=false、confirmed=false。真正 confirmed 只能来自人工。
3. **证据只能降不能升**：证据规则 R1/R2 默认只把 finding 降到 uncertain；LLM 复核也只能 downgrade/reject；仲裁以规则为权威。
4. **coverage gate**：没被覆盖的风险类型（coverage_gap / unmapped）一律 auto_decision_allowed=false + 强人审；不删 finding，交给人。
5. **失败不能伪装成「没发现风险」**：非 mock 且有 analysis_errors → 追加 analysis_failed 伪 finding（high / uncertain / confidence 0 / 必人审），标题写「分析未完成：模型调用失败，不能当作『未发现风险』」。
6. **rejected 单向终态**：复核、证据规则都不能把已 rejected 的 finding 复活。
7. **工具补证按身份 merge**：crop/OCR 复检只合并、不清空已 confirmed 的旧事实（A-01 的修法）。
8. **中文子串 + 否定双保险**：CJK 整名 + 限定词白名单、否定窗口；「无明火」不算热源、「无水硫酸铜」不算硫酸。
9. **VLM 自报不算数**：VLM 自报试剂名一律 vlm_unconfirmed，不反查库存；OCR 置信度 < 0.7 不认；化学相只当描述线索、不当试剂名。
10. **关人审 ≠ 自动同意**：human_review_enabled=false 时 human 帧变 record_only（不升 auto、不告警、队列空）。
11. **可选 LLM 只出现在允许的位置**：默认关闭的 analysis/review、secondary review 全是 shadow only、applied=false，不回写 findings。

## 二、告警 / 通知：不吵、不漏、不越界（12–19）

12. **per-camera 连续帧去抖**：只有 auto_candidate 连续命中才计 streak，默认 2 帧（偏好 1–10 可调）；high_risk_immediate 时高危 1 帧。
13. **重复画面不涨 streak**：同 content_hash、同 report_id、缓存 / neardup 合并帧（independent=false）→ 原样返回，不重复计数。
14. **risk_types 连续性**：与上一帧 risk_types 不相交 → streak 重置为 1，不把不同风险拼成「连续」。
15. **上传缺省 camera scope**：upload:<report_id>，防两张无关上传被当同一摄像头。
16. **告警只是候选**：状态 pending_human_confirmation、shadow_only=true，alert_id=ALERT-<hash>；持续 auto 不重复触发。
17. **通知默认关 + opt-in**：只有 alert_triggered && notify_enabled 才发；只发摘要白名单，不带图片、证据、凭据。
18. **通知失败不伤主流程**：AsyncNotifier 3s 超时、不跟重定向、队列 100；失败只记 mainpath.alert.error，分析结果照常返回；通知结果回写 alerts/notifications。
19. **state 原子写 + 进程内共享锁**；state.json 损坏 → 当空状态，不炸主链。

## 三、预算与模型调度（20–28）

20. **预算前门**：非 mock 的 /api/analyze 先 start_execution + check_budget，超了就 402 —— 一个模型都还没调。
21. **未知单价 fail-closed**：不认识价格 → can_proceed=false，不当作免费。
22. **逐调用 gate + 记账**：真实 usage → cost ledger；没 usage → est_cost_usd=null，绝不记 0 装实测。
23. **候选排序**：当前 settings → risk 档案 → registry；按 (base_url, model) 去重；没 key / 非本机剔除。
24. **失败换候选、不原地重试**：429/超时换下一路；全失败 → analysis_failed → 人审。
25. **local_only 严格**：必须 kind=local 且 ipaddress 回环；非法 policy 抛错，不静默回 auto（云端优先）。
26. **多图直连走策略候选**：不绕回 settings 云端；无候选 fail closed。
27. **本次调用用量单独记**：routing_summary(consume=True) 清增量，避免 Pool 复用串账。
28. **多模型档案按用途路由**（recognition / risk / orchestrator）+ 预设一键填 + 「保存并测试」实测 1937ms。

## 四、安全 / 隐私（29–40）

29. **报告 id 当路径？不行**：HTTP 统一验键（空、>240、斜杠、盘符、NUL、../.json 全 400）+ session root 内 + allow_path=False 默认。
30. **SSRF 全口**：视频/流 URL 默认拒 loopback/私网/link-local/元数据；只公网或显式 allowlist；HTTP 默认拒；URL 打码，密码不入日志。
31. **帧路径必须在 runs 下**：resolve + relative_to，防路径穿越。
32. **Key 的纪律**：加密存本机、界面脱敏、不入日志/报告；换 base_url 要重输 Key；.bak 不留 Key；Windows ACL 收紧（当前用户+SYSTEM+Admins）。
33. **远程 http 拒绝**：明文 http 会把 Key 和图发出去 → 拒；历史远程 http 档案 usable=False。
34. **哈希账本**：append_run_evidence 哈希链；verify 默认只读不改坏尾；rollback 先校验三份文件再原子替换，失败恢复原 bytes。
35. **人工复核留痕**：before/after + undo；event_id = uuid5(report_id+finding 身份)；重导入不覆盖已复核事件。
36. **晋升有闸**：reviewer 必填 + dev_metrics.accepted is True + 版本号正则；rollback 只退曾生效版本，未生效走撤回。
37. **防泄漏查写入口**：record_correction() 写 experience 前查 test 集 id（check_no_leakage），命中即抛。
38. **反馈调优 opt-in** + preview 只读、draft 不自动应用；prompt 同名不静默覆盖、模板不自动切主提示词。
39. **脱敏任意深度**：超深度一律 `<max-depth>`，不 str(容器) 漏 secret；verify 响应不带本机绝对路径。
40. **并发安全**：inventory 按 resolved path 的 RLock + mkstemp/fsync/replace；40 并发全留（原 30）；损坏抛 InventoryDataError、原文件不动。

## 五、把数字说老实（41–47）

41. **搜参集 ≠ 测试集**：pilot15 .8451（在 15 张里搜了 74,637 次参数）直搬 56 张只剩 .3980 → 之后只报 in-sample 上界。
42. **换尺不能比**：GT v1 → v2 全部重算，旧尺退役。
43. **带 n、带 CI**：风险漏报 6.45%（n=31）→ Wilson 95% CI 上限 20.7%，点估计过线 ≠ 达标。
44. **「经验包涨 4–7pp」** → 59% 的收益来自 3 张图，阶梯对照后只剩 +1.2pp（噪声）。
45. **对照只变一个变量**；先报层再报 n；oracle 覆盖率 ≠ AP（不排序、不扣 FP）。
46. **Token 账本**：按 message id 去重（去掉 160 条 isSeeded 副本）；22 组 provider×model、按天、主/子；no usage 不当 0。
47. **质量靠流程**：修复 → 探针 → 全量回归；4,397 passed / 2 skipped；18 轮独立复审 R11 22→10→2→6→4→4→0→0。

## 六、感知与工程小细节（48–55）

48. **四路并行 + 几何融合**：YOLO / OCR / VLM 物品 / 化学相四线程；fuse_lab_items 保留多实例。
49. **缺权重不崩**：缺模型文件/词表 → 写 note 继续，只剩 VLM；不是 500。
50. **头部裁剪 2×**：整图 VLM 5/5 漏护目镜 → 裁出头部放大 2 倍，同样的模型 5/5 判对。
51. **PPE 豁免的缝**：只有 high_risk_experiment=true 才保留 ppe_missing；否则删除并重算 summary —— AI 不能自己标 high。
52. **字段严校验**：confidence 必须有限 0–1（NaN/字符串/100 直拒），check_type 白名单，非法预检记 validation_error。
53. **结构化 JSON**：非法 JSON → invalid_json → 判官转 human，不硬解析。
54. **时序融合**：按签名/场景差聚类，按「不同画面数」算持续性，同一张重复图不算持续。
55. **最终口径一致**：PPE 豁免、coverage、判官跑完后用最终 payload 重渲染 MD；JSON 与 MD 同一份。

## 七、人性化小细节（UX）（56–63）

56. **首屏 5 层提醒折叠**；上传区首屏可见（1440 与 360 都测）。
57. **选到非法文件先清旧状态**，再告诉你为什么拒 —— 不拿上一张图跑。
58. **打开历史记录滚到结果**并聚焦标题，不跳回页首。
59. **mock 与真实分开说**：「模拟调用 N 次（未真实调用）」；llm_unconfigured 明示；大横幅。
60. **高危默认勾选**；豁免要主动取消，摘要/报告/明细三处回显。
61. **「保留天数」如实写**：只是清理脚本参数，要手动跑（附可复制的 dry-run 命令）。
62. **上传前说清图会发去哪**；只允许 https 或本机回环；本地模型可选（图片不出本机）。
63. **390/360 小屏不横向溢出**；短药丸标签；多模型设置页 4 张卡改版。

## 八、Swarm / Teamwork 的工程化（64–67）

64. **team_chat 接活/完成 + 可接活清单**；独占写范围（一个文件只许一个 agent）。
65. **lead 复验 + 跑全量**；子 agent 不 commit；id 去重后再派修（4 组重复 P1）。
66. **事实落文件不是刷屏**（92% 是播报）；28 路审计 7.38 万行 → 430 条（P0 5 / P1 91 / P2 334）。
67. **每轮复审都全量回归**（4,397 passed），两轮零新发现才收口。

---

**答辩挑 6 条做一页**：① 一次感知 + 确定性三态门；② 预算前门 / 未知价 fail-closed；③ 同帧不涨 streak / 通知 opt-in；④ 哈希账本 + 回滚 + 晋升闸门；⑤ 搜参集 ≠ 测试集 / 带 CI；⑥ 头部裁剪 2× + 缺权重降级。
