# RETRO DRAFT L｜安全、隐私与证据可信度

> 项目：lab-safety-agent-v0.1（工科导论）  
> 性质：最终复盘并行草稿，供 lead 交叉校核与合成；本文只写报告，未改代码、未 commit。  
> 依据：`CODE_AUDIT_r896_MASTER.md`、`SECURITY_FIX_S4-01_r896.md`、`FIX_VIDEO_r896.md`、`FIX_LLM_r896.md`、`FIX_MODEL_r896.md`、`FIX_PROFILES_r896.md`、`FIX_SERVER_r896.md`、`FIX_PF03_r896.md`、`FIX_PF03_FINAL_r896.md`、`FIX_EVIDENCE_r896.md`、`FIX_W3_*`、`GOALS_r879.md` 及对应审计、源码只读抽查。  
> 口径：r896 主轮回归 **3736 passed, 2 skipped, 2 xfailed**；本地 commit `2edce92`（2026-12-22 00:39，未 push）；5/5 P0、91/91 P1 ID（去重 87/87）已修；主轮时 P2 334 只有少量顺带修，其后各 owner 的 P2 清扫见 §3（状态滚动，以 `P2_TRIAGE` 为准），仍**不是“全部安全缺陷清零”**。  
> 一句话：本轮堵住了最直接的任意 JSON 读、流接口 SSRF、`local_only` 绕过和账本“验前先改”等口子；但系统仍是单机研究原型，DPAPI 保存窗口与作用域、账本默认未启用防护、单机信任边界等仍在。修了 P0 不等于取得安全认证。

## 1. 威胁模型

**部署假设**：默认监听 `127.0.0.1`，`SAFETY_ALLOWED_HOSTS` 默认只允许 `127.0.0.1,localhost`，以 Host/Origin 白名单代替账号鉴权；无多租户、无账号密码体系。安全边界按“同一台 Windows 机器上的单用户与本机浏览器”设定，**不是公网服务**，也未做等保、个保或安全认证评估。

| 面 | 入口 / 资产 | 现有控制（有证据的） | 仍须假设或已知缺口 |
|---|---|---|---|
| 输入：上传 | 图片/视频 multipart、可能含人脸或工牌 | 全局 `MAX_CONTENT_LENGTH` 64 MB + 413；图片/视频后缀白名单；`Path(filename).name` 去目录、sample_id 归一；落入 `reports/uploads/<stamp>/`；sensor_events 单次 ≤1000 条 | 64 MB 与后缀限制是“大小/形态”，不是内容安全；EXIF 剥除不等于不含人脸/工牌；文件名与路径归一不能证明内容可信 |
| 输入：路径 | `/api/analysis_records/<path:record_id>`、报告 PDF 的 record_key/`?record_id=` | S4-01：HTTP 键校验 + 数据层默认拒路径 + `resolve()` 后 `relative_to` 会话根；非法键 400 | 本机 CLI `--report` 仍按操作者显式路径读任意 JSON；硬链接不靠路径 containment 区分 |
| 输入：URL | 流地址、模型 base_url、测试连接、重定向 | VID-01 默认拒私网/回环；PF-02 拒远程 http；local_only 严格回环；后续 P2 修了 S1-01/S2-11/MB-03/LLM-05/06 的 URL/重定向问题 | 仍存：VID-01 的 DNS 重绑定 TOCTOU；白名单主机全端口；CLI `allow_local=True` |
| 输入：JSON body / 文件名 | 4 个 POST 端点、模板名、sample_id | S4-07 非对象 JSON → 400；同名模板 PT-01 拒绝覆盖；sample_id 只允许单段文件名；后续 P2 已补 `/api/twin`（S2-12） | 不主张所有路由都已逐条验证；模板正文是自由文本 |
| 输入：prompt / 模型输出 | 用户提示词、图片中的文字、VLM/OCR 结论 | 模型输出不是直接结论：facts guard、证据缺失 fail-closed、status 白名单、规则/人审闸门（EV、SH、A、LAB 系列） | 未做提示词注入的专项测试，不声称已防护；证据缺失只意味着“转人审”，不意味着语义正确 |
| 存储：Key | `configs/llm_profiles.json`、旧 `llm_config.json`、`.bak` | PF-03 final：Windows DPAPI（CurrentUser）加密 `dpapi:v1:…`，主文件与旧明文首读自动迁移（先写 key 置空的 `.bak`）；`.bak` 不再含 Key；ACL 收紧到当前用户/SYSTEM/Administrators；损坏/跨用户密文当空 Key 不崩；另有 keyring/env 引用 fallback | `/api/settings` 先写明文、随后的 `load_llm_settings()` 再加密，极端崩溃窗口可能短暂留明文（下次 load 会迁移）；DPAPI 绑定当前 Windows 用户/机器，换机需重填；非 Windows 无 keyring 时拒绝写明文；不可解析旧 `.bak` 只收 ACL 不清原文 |
| 存储：记录/会话/events | 上传、分析报告、`reports/sessions/`、`events.sqlite3`、成本台账 | 事件存本地 SQLite；PREFS-02 修复 `review=resolved` 无法关闭 incident 的状态机断点；部分路径隐藏与 `_sanitize_note`、会话按项目根管理、保留/删除有脚本入口；后续 P2 修了 S4-04/S3-09/S1-03/VID-16/W3-LAB-18 | 上传/报告/会话/临时图仍是本机敏感文件，按明文留存对待；删除靠脚本而非自动处置 |
| 存储：审计账本 | shadow ledger、dispatcher ledger、成本 ledger | verify 默认只读、rollback 预校验、staged replace；哈希链可验断链；后续 P2 为 dispatcher ledger 加可选 HMAC 与外部锚点，新 ledger 移 `tmp/`、`text_preview` 改 `text_sha256`、相对路径 | HMAC/锚点**默认未启用**、锚点不自动保存；无密钥时整链重算或删尾仍可过；旧 `reports/fusion/qa/` ledger 不迁移不删除、`.gitignore` 未改，可能仍含正文/路径 |
| 模型外发 | 图片、提示词、API Key、请求头 | `local_only` 需 kind=local 且严格回环；多图不再绕策略；非法 policy 抛错；远程 http 默认拒；后续 P2 修了 LLM-05/06 的跳转与错误体回显 | `auto`/`local_first` 本来就可出网；只证明已审的视觉/多图路径；仍未对全部出网路径做统一强制 |
| 并发与回滚 | 库存、CostTracker、ledger、热状态、人审队列、反馈版本 | S3-02/S4-03/S4-02 锁与独立桶；FB-03/ORCH-01/W3-SH-02 校验顺序与状态回卷；40 并发不丢条 | r896 主轮主要是**进程内**锁；后续 P2 已为 lab_memory 补跨进程 `.lock`（W3-MISC-17）、shadow store 补跨进程文件锁（W3-SH-13），ledger 的跨进程互斥以 P2_TRIAGE 最新状态为准；多文件 replace 不是崩溃一致事务；未做断电注入 |
| 证据链完整性 | test 标签、experience、calibration/eval | W3-EXP-01 写前查泄漏；W3-EV-02/03 明确失败/缺标签样本；SH-04/05 只认 confirmed 强证据 | 旧 experience、旧指标产物未重扫/重写；哈希链只防“手改不重算”的误改，不是防篡改证明 |

**威胁主体**：同机其他本地账户或进程、用户浏览器中打开的恶意页面、被劫持/恶意的模型端点或代理、恶意 DNS/302、并发请求、操作者误改。**不假设**：不可信网络上的多用户部署、独立安全评估、或系统“从不外发”。由于所有写接口没有 token（审计 S2-13 明说“所有写接口仍无 token”），localhost 本身不能被当作授权。

## 2. 已修 P0/P1：此前风险 → 修后行为 → 剩余边界

| ID / 级别 | 此前风险 | 修后行为（含回归证据） | 剩余边界 |
|---|---|---|---|
| R896-S4-01 P0 | 记录详情/PDF 把 record_id 当路径，可读任意本机 `.json`（含 Key 配置），项目外 marker 实测 200 | HTTP 统一验键（空、>240、斜杠/反斜杠/盘符/NUL/控制字符/`..`/`.json` → 400）；数据层 `allow_path=False` 默认，`resolve()` 后必须在 session root 内，索引投毒也拒；新增 7 回归，43 passed | CLI `--report` 仍可按操作者显式路径读 JSON（不经 HTTP）；硬链接无法靠路径 containment 防；合法报告正文仍整份返回 |
| W3-EXP-01 P0 | 人工纠错一条 test 图可把 test 样本 id/标签关系写入 experience，污染评测与 few-shot 证据 | `record_correction()` 写前对 test 集 id 调 `check_no_leakage()`，命中即抛错不落盘；dev 正例仍写；6 passed / 相关 54 | 未重扫历史 experience，不能假设旧文件从未含 test id；这是写路径闸门，不是数据隔离 |
| W3-LAB-01/02 P0×2 | 中文别名子串误命中（无水硫酸铜→硫酸等）；VLM 自报名 + 泛“瓶”证据 + 库存名命中即确认试剂并回填 `label_text` | CJK 整名 + 限定词白名单；“VLM 一律 `vlm_unconfirmed`”，不反查库存、不用库存名补证据；20 新回归 / 334 相关 | 规则仍是枚举整名，不是化学命名解析；新库存试剂已可经 OCR 标签确认（W3-LAB-07），但仍无人工确认 API；OCR 低置信门已由 W3-LAB-10 另修（阈值 0.7） |
| VID-01 P1 | 流 API 接受任意 URL/本地路径：内网探测（SSRF）+ 任意本地视频抓帧外读 | 四个入口默认 `allow_local=False`；对主机名解析的**每个**地址校验，拒 loopback/私网/链路本地/保留/组播/未指定；仅公网或显式 `SAFETY_STREAM_ALLOWED_HOSTS/CIDRS`；HTTP 走默认值即拒；10 新测试 / 123 passed | DNS 校验后 `cv2.VideoCapture` 会重新解析，TTL=0 重绑定不是强防；白名单按主机/CIDR、不按端口；本机 CLI 仍显式 `allow_local=True` |
| MD-01 / MD-13 / PF-01 / LLM-03 P1 | `local_only` 只信 `kind=local`；`127.` 前缀/`*.local` 判本机；多图直连绕过策略回 settings 云端 | `local_only` 必须 kind=local **且** `ipaddress` 严格回环；无 base_url 的 local 标签、远端 LocalBackend 全排除；LocalBackend(None) 归一 127.0.0.1；多图只取策略候选、无候选 fail closed；非法 policy 抛错；25+22 新回归，150/134 passed | `auto/local_first` 仍可出网（设计如此）；只覆盖已审的视觉/多图调度门，不能推出所有出网都经过它；本地端点自身会不会再转发，不在本模型内 |
| R896-PF-02 P1 | 远程 `http://` 端点被接受且无警告，Key 与图片明文出网 | 新增/更新拒远程 http；历史档案可读但 `usable=False` + warning；dispatcher 跳过、build/probe 不发请求；gateway 新增拒、`check_health` 请求前返回 `unreachable` | 旧远程 http 档案仍留在 store；`auto`/`api_only` 下既有 registry 远程 http 的 URL 策略未统一，报告自认需后续抽共享 helper |
| R896-PF-03 P1 | Key 明文落主文件与 `.bak`；Windows `chmod(0o600)` 不设 ACL，本机其他用户可读 | 先修 ACL + `.bak` 脱敏（6 回归/140）；**final 再上 Windows DPAPI CurrentUser 加密**，主文件与旧明文首读迁移、旧 `llm_config` 兼容读/回写、损坏密文按空 Key；新增 15 加密回归 / 277 相关 passed | `/api/settings` 先写明文再由紧随 load 加密的极端崩溃窗口；DPAPI 同用户可解、跨用户/机器不可解；不可解析旧 `.bak` 不清原文；ACL 修补失败仅 warning |
| LLM-04 P1 | 非法 `SAFETY_MODEL_DISPATCH_POLICY` 静默回退 `auto`（云端优先） | 非空非法值在 `normalize_policy`/构造阶段即 `ValueError`；仅空/缺省用 auto；16 新回归 | LLM-10 后续 P2 已修：`get_llm()` 构造失败会回退旧直连并记 `LAST_LLM_FALLBACK_REASON`，不再直接 Mock；但该回退与 LLM-04 的 fail-closed 有交互，见 §3「待复核」 |
| W3-SH-01 P1 | `frame_meta` 到深度 6 直接 `str(容器)`，secret/token 绕过黑名单随字符串泄漏 | 超深度一律返回固定 `<max-depth>`，不再序列化容器（含嵌套 list）；13 新回归 / 154 相关 | 只修这一 sanitize 入口；其他日志/事件字段的脱敏未在本轮全部证明 |
| W3-SH-03 P1 | `verify_ledger` 默认先删损坏尾行再验链，篡改/损坏可得 `ok:true`；rollback 同样先 recover | verify 默认 `recover_tail=False` 只读；rollback 读取禁用 recover；确需恢复必须显式 opt in；坏尾行验 false 且文件字节不变 | 链无密钥/无外部锚点，删尾或整链重算仍可通过（MD-11 后续 P2 已加可选 HMAC/外部锚点，默认未启用）；跨进程锁 W3-SH-13 已随后续 P2 修（跨进程文件锁） |
| W3-SH-02 P1 | rollback 先截 ledger 再读 queue，queue 坏 JSON 时返回失败但 ledger 已回卷 | 预读校验 ledger/queue/review events，三份 staged 临时文件后再 replace，失败从备份恢复；坏 queue 时四份文件字节不变 | 三文件 replace 不是跨文件崩溃一致事务；未做断电/崩溃注入；只保证本路径失败一致 |
| R896-S3-02 P1 | 试剂登记表并发读改写无锁、写非原子，40 并发只留 30；损坏 JSON 当空表覆盖 | 模块级按 resolved-path 共用 RLock 包住读改写；mkstemp + flush/fsync + replace；损坏抛 `InventoryDataError` 且原文件不动；40 并发全留 | r896 主轮为进程内 RLock；后续 W3-MISC-17 已补跨进程 `.lock`；不保证多实例部署 |
| R896-S4-03 / S4-02 P1 | 共享 CostTracker 并发串桶、ledger 丢行；benchmark usage 恒 None，估算 token 被写成已测 | 每 analyze/benchmark 独立 tracker；ledger append 串行锁；从 `_post` 抓 provider usage，`threading.local` 隔离；20 新回归 / 435 相关 | 跨进程同时写同一 ledger 无互斥；无 usage 时仍回退成本估算（不称已测） |
| FB-03 / ORCH-01 P1 | 回滚先改后校验，失败也污染；`rollback_to` 只截 ledger，热状态/防抖/人审队列不回滚，队列锚点被改写 | FB-03 先校验再还原；ORCH-01 回卷相应状态并保持队列锚点；126 相关 | 各子系统各自回滚，不是全部存储的统一时间点；未做全量故障注入 |
| R896-EV-01 / EV-04 / EV-09 P1 | 任一 hazard=false 就 suppressed 其余未观察；无 flags/label/evidence 的裸对象也判强；多类 risk 永远 no_rule_candidate | 只有**全部** hazard 字段显式 false 才 suppressed，部分 false 落人审；每个 inventory 对象必须有 evidence（guard + gateway 双防线）；不可映射 risk_type 显式 `adapter_unsupported_risk_type`，不调 evaluator、不造事实 | 4 类风险仍缺 B1e 结构化事实契约（EV-09 只标“不支持”）；不能称规则链已全接通 |
| A-01 P0 | crop 复检重建 facts，把已 confirmed 的 `ppe_missing` 0.8 清空（已确认风险静默消失） | 按身份合并 facts，保留旧字段；14 回归 | 只证明本合并路径，不能推出所有 Agent 合并都无损 |
| W3-SH-04/05 P1 | candidate/warning 等未确认视觉被当强证据，可把高传感器报警升 confirmed；任一正常传感器事件让 visual-only 风险消失 | 强视觉只认 `confirmed`；未关联 visual 始终独立生成 `visual_inferred_risk`（uncertain） | 阈值/校准仍有 P2；“保留”不等于“判对”，冲突仍应人审 |
| W3-EV-02/03 P1 | calibration 以“有报告样本”为总体，漏标签被丢；失败/空报告当 100% 置信，可打出 ECE=0、Brier=0 | 改以 labels 为权威总体，缺报告/失败/标签外分列；失败样本 confidence=None 并剔除；重复归一 ID 显式报错；16 新回归 / 473 相关 | 无 analysis_errors 的干净空报告仍按旧契约 confidence=1.0；旧指标产物未重写，不要引用旧 ECE=0 结论 |
| PT-01 P1 | 新建同名用户模板静默覆盖旧正文，界面仍报成功 | 无 `template_id` 同名即拒绝且不写盘/不备份，只有显式 id 才更新；copy 同名冲突拒绝；51 passed | 提示词是自由文本，未做注入测试；用户模板仍落 `configs/prompt_templates.json`（tracked），S2-13 类型缺口相关 |

**补充（输入面）**：S4-07（P2）已让 `profiles/test`、`stream/probe`、`stream/snapshot`、`stream/start` 四个 POST 遇到数组/字符串/数字 body 返回 400，而不是 500（12 case）；同类 `/api/twin` 已由后续 P2 清扫补上（S2-12）。64 MB 上限 + 后缀白名单 + 文件名去目录是本轮前既有机制，不是 r896 新修，也不宣传成“上传安全”；它不改变“素材可能含人脸/工牌、可能被发送到用户选择的云端”这一事实。

## 3. 仍未修 / 接受的风险

> 时点：r896 主轮（约 00:39 前）后，01:55–02:25 各 owner 已对 334 条 P2 逐条清扫并更新 `p2_status_*.json`/`P2_FIX_*`。本稿主轮时列过的 S1-01/S1-03/S2-11/S2-12/S2-13/S3-09/S4-04、LLM-05/06/10、MB-03、MD-11/12、PF-08/09、VID-16、W3-LAB-18、W3-SH-13 等后来都已转 fixed（部分仍是可选防护/默认关闭）。**下表不再沿用主轮“P2 未清”的清单**，只列仍成立的设计残余与未评估项；逐条状态以最新 `P2_TRIAGE`/`p2_status` 为准。

| 类别 | 当前事实 | 影响与处置 |
|---|---|---|
| Key 静态加密后的残余 | PF-03 final：密钥静态为 DPAPI CurrentUser 密文或 keyring/env 引用；仍存在 `/api/settings` 写明文→紧随 load 加密的极短崩溃窗口、DPAPI 同用户/本机作用域、非 Windows 无 keyring 拒写、不可解析旧 `.bak` 保留原文、Git 历史/旧备份可能残留明文 | 不得说“绝对安全/跨机可解/任何进程读不到”；共享前查 Git 历史与旧备份并轮换；彻底消除保存窗口需 server 改为直接加密写盘 |
| 账本默认未启用防护 | MD-11/12 后续 P2：可选 `SAFETY_DISPATCH_LEDGER_HMAC_KEY` + `verify_ledger(expected_entries/expected_hash)` 外部锚点、`ledger_anchor()`；新 ledger 移 `tmp/`、`text_preview`→`text_sha256`、相对路径、错误走 `_scrub`。但默认不设 HMAC、锚点不自动保存；旧 QA ledger 不迁移不删、`.gitignore` 未改 | 默认仍不能称“防篡改/不可抵赖”；要用需手动设 HMAC 并把锚点存外部；发布前清旧 ledger，仍不要提交 ledger |
| 单机信任模型、无账号体系 | 仍无账号/权限/token；S2-13 已补 `Origin:null` 403 与 prompt copy 非 JSON 400，Host/Origin 默认 `127.0.0.1,localhost`；放宽 `SAFETY_ALLOWED_HOSTS` 或反代即改变假设 | 不把 localhost 当授权，不暴露到局域网/公网；多人使用需另设计鉴权与审计 |
| 可出网的设计选择 | `auto`/`local_first` 可走云端；`local_only` 只覆盖已审的视觉/多图调度路径；stream 白名单按 host/CIDR 不按端口；CLI `allow_local=True`、`SAFETY_ALLOW_PRIVATE_LLM=1` 是显式逃生门；`--report` 可按本机路径读 JSON | 对外只能说条件式（`local_only` + 回环后端）；共享机器上别把逃生门当默认 |
| 待复核：LLM-04×LLM-10 回退交互 | LLM-04 要非法 policy fail-closed；LLM-10 让 `get_llm()` 在 dispatcher 构造异常、返回 None 或关闭时回退 `build_vision_llm()`（`src/llm.py:1152-1164`），而非法 policy 的 ValueError 正在此路径。静态证据：`local_only` 拼错可能走旧单模型直连（是否云端取决于 settings）；未见该组合回归 | 潜在覆盖口，建议 policy 非法时直接报错不回落直连，或让直连助手也遵守 policy；本文未做联网复现 |
| P2 清扫剩余 | 按最新广播仍有少量 handoff/wontfix，例：S4-11 stream 采集 `grab_frames` 无 `cancel_event`（stop 不能快停）、PT-04 用户模板未接流水线、UI3-16/UI4-07 分页待 server/events | 建残余台账、不算已修；状态仍在滚动，以 `P2_TRIAGE` 最新为准 |
| 仓库/数据合规 | GOALS_r879 记得仓库仍 public、建议转 private；fresh60b EXIF 已剥；上传/会话/记录本地留存 | 公开前转私有或彻底清；剥 EXIF 不解决人脸/工牌/实验信息；拿不到授权就别对外放真实素材 |
| 未评估项 | 未做 prompt injection 专项测试；无账号/权限体系；未做公网、多用户、速率滥用、供应链与杀软评估；未做独立渗透 | 在披露中明确“未评估/不适用”，不要臆造已防护 |

## 4. 合规与披露建议

**1）能说与不能说的界线**

| 可以说（有证据） | 不可说（超证据） |
|---|---|
| “在单机单用户假设下，r896 的 5 个 P0、91 个 P1 ID 已修并带回归；最终 3736 passed / 2 skipped / 2 xfailed，commit `2edce92`” | “已通过安全认证”“无漏洞”“P0 清零即安全”“达到等保/个保要求” |
| “`local_only` 会排除非回环/非 local 后端；多图、非法 policy 与远程 http 的新增入口已收紧” | “图片永不出本机”（`auto/local_first` 仍可出网，且只覆盖已审视觉路径） |
| “Key 磁盘静态用 Windows DPAPI（CurrentUser）加密 + 旧明文自动迁移；`.bak` 不再含 Key，ACL 已收紧” | “任何进程都读不到 Key”“跨机器/换用户也能解密”“永远不会有明文窗口” |
| “账本能验出链条断点，rollback 失败不会先改文件；verify 默认只读；可选 HMAC/外部锚点” | “账本默认防篡改/不可抵赖”（默认无密钥、无外部锚点，整链重算仍过） |

**2）对外发布/演示前的最低检查**：① 按 GOALS 建议把仓库转 private 或彻底清后公开；当前文件已 DPAPI 迁移，仍要扫 Git 历史、旧备份/编辑器快照并轮换其中明文 Key，不要只删当前文件；② 清理 `reports/uploads`、`sessions`、`frames`、临时裁剪图与含 `text_preview`/绝对路径的 ledger，使用有授权的数据，演示图去人脸/工牌/门牌；③ 只监听 loopback，`SAFETY_ALLOWED_HOSTS` 最小化，不暴露到局域网/公网；端点只用 HTTPS，`local_only` 时确认后端是回环；④ 残余风险清单（含 P2 清扫后的 handoff）定 owner/截止，接受要有署名，不能口头“默认安全”；⑤ 如果怀疑 Key 曾随记录/接口/仓库存档外泄，按泄露处置：先到提供方吊销/轮换，再清文件与排查请求日志，不能只做“删文件”。

**3）披露措辞**：建议统一写“**内部代码审计 + 自测回归**：共审约 7.38 万行快照，主轮修 5 P0/91 P1；P2 334 分域清扫后多数转 fixed，仍有 handoff/wontfix，状态以 `P2_TRIAGE` 为准；修复由同一开发团队完成，未做独立渗透测试、未做公网/多用户评估、未做安全认证”。测试总数是工程健康的证据，不是安全覆盖率；红→绿测试多由修复者自写，不能当作独立验收。项目当前仍是 **NO-GO 的研究原型**，不应作为无人值守安全员或合规产品对外宣传。
