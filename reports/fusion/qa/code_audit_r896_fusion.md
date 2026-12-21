# r896 融合/跟踪/推演模块只读代码审计（audit-fusion）

- 审计员：audit-fusion　完成时间：2026-12-21T22:30:53+08:00
- 范围：`src/twin.py`、`src/bbox_fusion.py`、`src/tracking.py`。只读；未改 app/src/ui/tests；未联网、未调模型、未 commit。未查准确率分数。
- 快照：twin.py 1610 行 / bbox_fusion.py 1193 行 / tracking.py 888 行，共 **3691 行**，全部按行号顺序 `read` 通读；快照 sha256 见 json 的 `snapshot`。
- 结果：**16 条**：P0=0 / P1=3 / P2=13；BUG=14 / DESIGN=2 / MISSING=0 / SECURITY=0。r883 仍存在 2 条（BF-04、BF-05）。
- 未单列 P0/SECURITY/MISSING；没有为了凑类型硬造问题。
- 最重 3 条：**TW-01** 窗口内未触发误报「避免」；**TW-02** 隔离栏选错人-危险源对；**TR-01** restricted_area_entry 首帧门槛不满足后永不补发。

## 一、总表

| ID | 级别 | 类型 | 标题 | 位置 | 旧状态 | 信心 |
|---|---|---|---|---|---|---|
| TW-01 | P1 | BUG | 仿真窗口内未触发被写成「避免了触发」，本质是延迟被误报为消除 | `src/twin.py:1071,1080-1081; src/twin.py:1108-1126` | 新 | 确认 |
| TW-02 | P1 | BUG | _suggest_barrier 把第一个人的位置和半径最大的另一个危险源的中点当隔离栏位置 | `src/twin.py:1027-1040` | 新 | 确认 |
| TW-03 | P2 | BUG | UTF-8 BOM 报告先按 utf-8 解码成功，json.loads 再拒绝，utf-8-sig 分支永远到不了 | `src/twin.py:450-457,696-700` | 新 | 确认 |
| TW-04 | P2 | BUG | 用 round(duration/dt) 取步数，实际仿真结束时刻可早于或晚于声明的 duration_s | `src/twin.py:917,927-929,991-994` | 新 | 确认 |
| TW-05 | P2 | DESIGN | 绕行被场地边界缩到 0.65m 后，对照表/twin.json 仍只标「偏移 1.30m」，实际偏移没有导出 | `src/twin.py:777-784,982-983,1013-1015,1088-1098; scripts/run_twin_demo.py:95-105` | 新 | 确认 |
| BF-01 | P2 | BUG | WBF count_norm 用簇内框数而非不同来源数；同一来源的重复框被当作跨来源一致性奖励 | `src/bbox_fusion.py:530-535,560-572` | 新 | 确认 |
| BF-02 | P2 | BUG | expand_boxes 裁剪到图像后不检查宽高，完全在画外的框会变成 x2<x1 的负宽/负高框 | `src/bbox_fusion.py:237-252` | 新 | 确认 |
| BF-03 | P2 | BUG | fuse_sources 对拼错的 method 不报错，静默落到 WBF，和 fuse() 的行为不一致 | `src/bbox_fusion.py:1137-1167; src/bbox_fusion.py:589-600` | 新 | 确认 |
| BF-04 | P2 | BUG | add_user_model 读写配置共用固定 .tmp 名且无锁，并发添加会丢失更新 | `src/bbox_fusion.py:1038-1055` | r883 仍存在（原 P3-10，含 src/continuous_learning.py、src/model_gateway.py 同类） | 确认 |
| BF-05 | P2 | BUG | 字符串 "false" 被 bool() 当 True：enabled/tested/count_norm 等开关反向生效 | `src/bbox_fusion.py:732-733,1160` | r883 仍存在（enabled；tested/count_norm 同类新增） | 确认 |
| BF-06 | P2 | BUG | expand_boxes 接受 bbox 别名输入却只更新 xyxy，旧 bbox 值原样保留成过期坐标 | `src/bbox_fusion.py:165,237-251` | 新 | 确认 |
| TR-01 | P1 | BUG | restricted_area_entry 只在进入区域首帧判定；首帧 conf 低于规则阈值或 min_duration>0 后永不补发 | `src/tracking.py:813-826,844-858` | 新 | 确认 |
| TR-02 | P2 | BUG | PPE 区的 bbox 重叠被塞进 center_inside，使同区其他中心点规则（含 restricted_area_entry）被非中心重叠误触发 | `src/tracking.py:785-801,823-826` | 新 | 确认 |
| TR-03 | P2 | DESIGN | 全局 min_confidence 在 tracker/规则前先过滤，规则级低于全局的 min_confidence 永远不可达 | `src/tracking.py:596-601,614-624,752-756,825-828` | 新 | 确认 |
| TR-04 | P2 | BUG | 超范围时间戳的 OverflowError/OSError 没被 update 捕获，破坏『不可用返回 TrackingResult』约定 | `src/tracking.py:76-94,737-740` | 新 | 确认 |
| TR-05 | P2 | BUG | load_tracking_config 固定 utf-8 读文件，带 BOM 的合法配置直接 JSONDecodeError | `src/tracking.py:466-471` | 新 | 确认 |

## 二、详情

### TW-01 [P1] 仿真窗口内未触发被写成「避免了触发」，本质是延迟被误报为消除

- **文件行号**：`src/twin.py:1071,1080-1081; src/twin.py:1108-1126`
- **旧状态**：新　**信心**：确认
- **证据原文**：1071 `avoided = base.triggered and not res.triggered`；1080-1081 `elif avoided: verdict = "避免了触发"`。`triggered` 只是 `triggered_at is not None`（995），即有限 duration_s 窗口里的观察结果，代码没有区分「永不触发」和「窗口内来不及触发」。
- **触发条件**：`twin.counterfactual(twin.demo_scene(), duration_s=2.0, dt=0.1)`：不干预在 1.3s 触发；减速×0.5 在 2.5s 触发（窗口改成默认 8s 即显示「推迟 1.20 s 触发」），2.0s 窗口却显示「避免了触发」。
- **影响**：同一干预只改展示/推演时长，结论就从「推迟」变成「避免」；用户会把还没发生的事件当成已被消除，属于核心对照结论错误，也会高估隔离栏/减速的效果。
- **修法**：不要用 `not res.triggered` 直接断言 avoided。改为「在 X s 推演窗口内未触发」并加 `horizon_censored=True`（或 `avoided=None`）；若要对「是否避免」下结论，应延长到事件发生或证明后续不再接近危险源。summary 措辞同步修改。
- **测试建议**：同一 demo 场景分别以 duration_s=2.0 与 8.0 跑 counterfactual，断言 2.0 时 verdict 含「窗口内未触发」且不是「避免」；再把窗口延长后应显示实际触发时刻/推迟量。
- **复现**：动态复现（tmp/audit_fusion_r896_probe2.py）：H2.0 slow_down×0.5 -> triggered False/verdict 避免了触发；H8.0 -> triggered True/2.5s/推迟 1.20 s。

### TW-02 [P1] _suggest_barrier 把第一个人的位置和半径最大的另一个危险源的中点当隔离栏位置

- **文件行号**：`src/twin.py:1027-1040`
- **旧状态**：新　**信心**：确认
- **证据原文**：1029-1033 `for p in scene.persons: for h in scene.hazards: if h.danger_radius > best_danger: best_danger = h.danger_radius; best = (p, h)`。`best` 随 hazard 半径更新，但 p 停在首个人的轮次；同半径的后续 person 不会刷新 best。
- **触发条件**：多 finding 且半径不同：`food_drink`/右侧实验台（H1 radius .70）与 `chemical_spill`/地面通道（H2 radius 1.15）。P1→H1 是 (8.1,.6)→(8.1,3.6)，P2→H2 是 (2,1.3)→(5,1.3)。`_suggest_barrier` 返回 (6.55,0.95)（P1 与 H2 的中点），而 P1 自己路径的中点是 (8.1,2.1)。counterfactual 的隔离栏行仍是 1.3s 触发/「触发时刻不变」。
- **影响**：多风险报告里的「隔离栏（阻挡路径）」不是挡在所选最危险路径上，可能完全没挡住那个人；用户会据此错误判断隔离栏无效/有效。该错误只在 hazard 半径不一致时出现，demo 单风险看不出来。
- **修法**：先建立已一一对应的 (person, hazard) 对（h.hazard_id 与 p.person_id 的编号一一对应，或按 person 的目标槽/来源映射配对），再按该路径危险半径排序取最大值；不要在 p×h 的笛卡尔积上分别取最大。
- **测试建议**：构造两个半径不同的 finding（food_drink=.70、chemical_spill=1.15，按上述 location），断言 barrier 中点等于 P1→H1 的 (8.1,2.1)；再加入同半径但顺序不同的 finding，断言 pick 的 pair 一致；验证隔离栏使 P1 不再触发。
- **复现**：动态复现（tmp/audit_fusion_r896_probe.py / probe2.py）：suggested barrier x=6.55,y=.95；P1→H1 midpoint 8.1,2.1；barrier 行 triggered True、触发时刻不变。

### TW-03 [P2] UTF-8 BOM 报告先按 utf-8 解码成功，json.loads 再拒绝，utf-8-sig 分支永远到不了

- **文件行号**：`src/twin.py:450-457,696-700`
- **旧状态**：新　**信心**：确认
- **证据原文**：451 `for enc in ("utf-8", "utf-8-sig", "gb18030", "gbk")`；696-699 `text, encoding = _read_text(path)` 后 `json.loads(text)`。`utf-8` 编码器把 BOM 解成一个 U+FEFF 字符而不是报错，utf-8-sig 永远轮不到。
- **触发条件**：读取由 Windows 记事本/`Set-Content -Encoding utf8BOM` 写出的合法 *_report.json（以 `EF BB BF` 开头）。
- **影响**：抛 `TwinReportError: 报告不是合法 JSON ... Unexpected UTF-8 BOM`；CLI 随后回退内置 demo 场景，用户看到的是另一个场景而不是自己的报告。
- **修法**：把 `utf-8-sig` 放到 `utf-8` 前面（或解码后 `.lstrip("\ufeff")` 并保留原编码元数据）；错误消息保留原因。
- **测试建议**：把 DEMO_REPORT 的 JSON 加 UTF-8 BOM 写入 tmp 文件，`load_scene_from_report` 应成功且 sample_id/findings 一致；再加 BOM+GB18030 对照。
- **复现**：动态复现：tmp 文件 with_bom.json -> TwinReportError，原文含 Unexpected UTF-8 BOM。

### TW-04 [P2] 用 round(duration/dt) 取步数，实际仿真结束时刻可早于或晚于声明的 duration_s

- **文件行号**：`src/twin.py:917,927-929,991-994`
- **旧状态**：新　**信心**：确认
- **证据原文**：917 `n_steps = int(round(duration_s / dt))`；927 `for k in range(n_steps + 1): t = round(k * dt, 6)`；992 返回 `duration_s=duration_s`（请求值）。twin.json 的 duration 由 script 另行写请求值（scripts/run_twin_demo.py:95）。
- **触发条件**：duration_s/dt 不是整数。如 `simulate(demo_scene(), 1.0, 0.3)` 最后一步 t=0.9；`(8.0, 0.3)` 最后 t=8.1；`(1.1, 0.4)` 最后 t=1.2。
- **影响**：声称 1.0s 实际只算到 0.9s，声称 8.0s 实际算到 8.1s（最多约半个 dt 偏差，1.1/.4 为 0.1s）。触发时刻、最小距离和「窗口内未触发」的结论会随 dt 改变；动画帧时间戳与 duration 文案也不一致。
- **修法**：用 `math.floor(duration_s/dt + 1e-9)` 作为完整步数，再对剩余时间做最后一步（或至少令 `SimResult.duration_s = steps[-1].t` 并把实际结束时刻写进 rows/twin.json）；不要用 round。
- **测试建议**：参数化 (1.0,.3),(1.1,.4),(8.0,.3)，断言 steps[-1].t <= duration_s 且 duration_s-steps[-1].t < dt；或最后一步恰为 duration_s；并对比 dt=.1/.3 的 triggered_at_s 误差说明。
- **复现**：动态复现（tmp/audit_fusion_r896_probe.py）：1.0/0.3 -> last t 0.9；1.1/0.4 -> 1.2；8.0/0.3 -> 8.1，返回值 duration_s 均为请求值。

### TW-05 [P2] 绕行被场地边界缩到 0.65m 后，对照表/twin.json 仍只标「偏移 1.30m」，实际偏移没有导出

- **文件行号**：`src/twin.py:777-784,982-983,1013-1015,1088-1098; scripts/run_twin_demo.py:95-105`
- **旧状态**：新　**信心**：确认
- **证据原文**：783 `applied *= 0.5`；982 `detour_applied_m` 只在 SimResult.params；1013-1015 标签仍写 `"绕行（偏移 %.2f m）" % applied["offset"]`（请求值）；1088-1098 的 row 没有实际偏移。run_twin_demo.py:98 只序列化 `base.params`，干预的 params 不进 twin.json，CLI 打印的是 `cf["rows"]` 的 name。
- **触发条件**：绕行路径平移后越界，如 location=sink 或 shelf（单个 spill finding 即可）。`simulate(sink_scene, 8, .1, {"type":"detour","offset":1.3})` 的 `params["detour_applied_m"]==[0.65]`，但 `result.label`、counterfactual row.name 仍是「绕行（偏移 1.30 m）」；sink 行「推迟 0.10 s 触发」、shelf 行「触发时刻不变」。
- **影响**：用户拿名义 1.3m 解读一次实际只有 0.65m 的绕行，误以为算法评估过完整绕行；文档 768-769 说「缩减后的实际偏移会由调用方记录，不让名义值骗人」，但导出层丢掉 params，CLI/twin.json 根本看不到 applied_detour_m。
- **修法**：把 `applied_detour_m` 放进每个 counterfactual row（或直接写进 row.name/label 的「实际 x.xx m」），并在 `|applied|<|requested|` 时 mark `detour_clipped=True`；被拦在边界导致 0 时也明确写出。同步给 run_twin_demo 的 twin.json 写 intervention params。
- **测试建议**：sink/shelf 场景断言 row 含 applied_detour_m=.65 且文案为实际值；室内可完整绕行的 bench_center 断言 applied==1.3；绕行被缩为 0 时文案不能仍称偏移 1.3m。
- **复现**：动态复现（tmp/audit_fusion_r896_probe7.py）：sink applied [0.65] 但 label/row 仍 1.30m，shelf applied [0.65] 且 verdict 触发时刻不变。

### BF-01 [P2] WBF count_norm 用簇内框数而非不同来源数；同一来源的重复框被当作跨来源一致性奖励

- **文件行号**：`src/bbox_fusion.py:530-535,560-572`
- **旧状态**：新　**信心**：确认
- **证据原文**：560 `n_boxes = len(scores)`；561 `factor = (min(n_boxes, K) / K) if (count_norm and K > 0) else 1.0`；571 `n_sources` 却是 `len(sources_list)`（distinct sources）。同一来源的多个框会多次追加到 c[3]/c[4]，并令 c[5][si] 递增（534）。
- **触发条件**：两个正权来源 K=2，A 对同一目标输出两个重叠框（conf .9/.8，IoU≥iou_thr），B 对该样本无框，count_norm=True。
- **影响**：输出 conf=.85、source_counts={'A':2}、n_sources=1，但 factor=min(2,2)/2=1.0；只有一个来源时本应只有 .425（按 distinct source 归一）。模型自身的重复框被误当成「两个来源一致」，置信度虚高，影响排序、阈值和 max_det 选择；与 doc「cross-source agreement is rewarded」矛盾，也把同源权重在加权均值中计两次。
- **修法**：count_norm 用参与簇的不同来源数 `len(c[5])`（或先在来源内做去重再入池）；若确实要按成员框数计，至少改文档并在 n_sources 字段明确区分「成员框数/来源数」。同时让 source-weight 均值对同源多框先聚合，避免同源权重被重复计。
- **测试建议**：A 两重叠框 .9/.8、B 空：断言 n_sources==1 且 factor 不高于 0.5；A .9 + B .8 不同来源：factor==1 且 conf==.85；A 两重叠框 + B 一个重叠框：按 distinct source 定义断言。
- **复现**：动态复现（probe.py）：fuse_wbf -> conf .85, n_sources 1, source_counts {'A':2}, factor 1.0。

### BF-02 [P2] expand_boxes 裁剪到图像后不检查宽高，完全在画外的框会变成 x2<x1 的负宽/负高框

- **文件行号**：`src/bbox_fusion.py:237-252`
- **旧状态**：新　**信心**：确认
- **证据原文**：242-251 先 `nx1,ny1,nx2,ny2 = x1-px,...`，再 `nx1=max(0,nx1); nx2=min(width,nx2)`，之后 `nb["xyxy"]=[nx1,ny1,nx2,ny2]`，没有 `nx2<=nx1` / `ny2<=ny1` 的丢弃或校验。
- **触发条件**：expand_boxes({'s':[{'xyxy':[200,200,220,220],...}]}, 0.0, {'s':(100,100)})，即图像 100x100、框完全在图外；或 expand_px>0 把靠右/下的框推到越界。
- **影响**：返回无效的 [200,200,100,100]；下游 `_clean_box` 会因 x2<x1 把它交换成 [100,100,200,200] 并当作合法框（完全在图外），消费者也可能得到负面积 IoU。融合后 expand_px 的启用路径同样受影响。
- **修法**：裁剪后用 `if nx2 <= nx1 or ny2 <= ny1: continue` 丢弃空框（或钳制到图像边界后再校验正面积）；expand_px=0 时也不要凭 image_sizes 生成非法框；单测覆盖完全出界、部分出界、贴边零宽。
- **测试建议**：上述 100x100 出界框断言结果为空或至少所有框面积>0 且在 [0,W]×[0,H]；再加 [95,95,120,120] expand 10 -> 不越界且正面积。
- **复现**：动态复现（probe.py）：{'xyxy':[200.0,200.0,100.0,100.0],...}；部分在画的 [90,90,95,95]+20 -> [70,70,100,100]。

### BF-03 [P2] fuse_sources 对拼错的 method 不报错，静默落到 WBF，和 fuse() 的行为不一致

- **文件行号**：`src/bbox_fusion.py:1137-1167; src/bbox_fusion.py:589-600`
- **旧状态**：新　**信心**：确认
- **证据原文**：1142-1154 只有 `ml in ("union_nms","unionnms","nms")` 才走 NMS；1155 无条件 `return fuse_wbf(...)`。`fuse()` 589-600 对未知 method 则明确 `raise ValueError`。
- **触发条件**：配置 `defaults.method` 或 fuse_sources(method=...) 写成拼写错误（如 "typo_method"、"weighted_box_fusion"）；或 CLI 通过该入口把 NMS 方法写错。
- **影响**：用户以为在用 Union-NMS，实际静默用 WBF（或反之），两种算法的置信度/框坐标不同，且不会报错，结果被误用。
- **修法**：在分支前规范并校验 method 属于已知别名集合，未知时抛与 fuse() 相同的 ValueError；也可直接转调 fuse() 并让 fuse_sources 传参，消除双实现。
- **测试建议**：fuse_sources(..., method='typo') 必须 ValueError 且消息与 fuse 一致；'union_nms'/'unionnms'/'nms' 走 NMS，'wbf'/'weighted' 走 WBF 的 diff 测试；config defaults.method 错拼同样抛错。
- **复现**：动态复现（probe.py）：fuse_sources(..., method='typo_method') 返回 1 个框；fuse(...同 method) 抛 ValueError。

### BF-04 [P2] add_user_model 读写配置共用固定 .tmp 名且无锁，并发添加会丢失更新

- **文件行号**：`src/bbox_fusion.py:1038-1055`
- **旧状态**：r883 仍存在（原 P3-10，含 src/continuous_learning.py、src/model_gateway.py 同类）　**信心**：确认
- **证据原文**：1052 `tmp = p.with_suffix(p.suffix + ".tmp")`；1053-1054 `tmp.write_text(...); os.replace(tmp, p)`。`load...` 与 `user_models` 读改写不在锁内；两个 add_user_model 同时读同一旧文件，后写覆盖先写，或 os.replace 争同一 tmp 抛 FileNotFoundError。
- **触发条件**：server/CLI 两个线程或两个进程几乎同时 add_user_model 不同名称；或与另一写者同时保存 fusion_sources.json。
- **影响**：已添加的用户模型从配置消失（丢失更新），或另一次调用异常；不会自动重建。旧审计 r883 已复现同型，本文件仍在。
- **修法**：使用 `tmp = p.with_name(p.name + "." + str(os.getpid()) + "." + uuid4().hex + ".tmp")` 原子写，并在函数/模块级加跨线程锁（server 外层已有 fusion_lock 但 CLI/其他调用无）；若跨进程则用文件锁或读改写重试比对 mtime。
- **测试建议**：两个线程各 add 不同 name，join 后读回 config 应同时存在两者，无 FileNotFoundError；并发 20 次断言 user_models 包含全部名。
- **复现**：静态确认（与 r883 P3-10 同位置；本次未改文件、未做并发写）。

### BF-05 [P2] 字符串 "false" 被 bool() 当 True：enabled/tested/count_norm 等开关反向生效

- **文件行号**：`src/bbox_fusion.py:732-733,1160`
- **旧状态**：r883 仍存在（enabled；tested/count_norm 同类新增）　**信心**：确认
- **证据原文**：732 `out["enabled"] = bool(entry.get("enabled", True))`；733 `out["tested"] = bool(entry.get("tested", False))`；1160 `count_norm=bool(count_norm if count_norm is not None else defaults.get("count_norm", True))`。非空字符串 "false"/"0"/"no" 的 bool 都是 True。
- **触发条件**：fusion_sources.json/registry 中把一个布尔项写成字符串（常见手改配置）：{"name":"x","enabled":"false"} 或 defaults.count_norm="false"。
- **影响**：明确写着禁用的用户模型仍被启用并加入融合，或写着 count_norm=false 仍执行归一化；tested:"false" 还会显示为已测试，误导选择。旧审计 r883 已指出 enabled，本文件此处仍在且同类更广。
- **修法**：用项目已有的显式布尔解析（只把 True/"true"/1/"1"/"yes"/"on" 等视为真，"false"/"0"/"no" 为假），对非法类型抛 ValueError；count_norm 同样走该解析，不要直接 bool()。
- **测试建议**：参数化 enabled/tested/count_norm 为 "false","0","no",False 均判 False；"true","1","yes",True 判 True；非法值（如 []）报错。断言 enabled:"false" 的模型不出现在 active_sources 或 fuse_sources 的 included。
- **复现**：动态复现（probe.py）：_normalise_entry({'name':'x','enabled':'false','tested':'false'}) -> enabled True, tested True。

### BF-06 [P2] expand_boxes 接受 bbox 别名输入却只更新 xyxy，旧 bbox 值原样保留成过期坐标

- **文件行号**：`src/bbox_fusion.py:165,237-251`
- **旧状态**：新　**信心**：确认
- **证据原文**：165 `xy = raw.get("xyxy", raw.get("bbox"))` 说明 bbox 别名是受支持输入；249-250 `nb = dict(raw); nb["xyxy"] = [nx1,ny1,nx2,ny2]` 从未改/移除 nb["bbox"]。
- **触发条件**：传入只含 bbox 键的框：`expand_boxes({'s':[{'bbox':[10,10,20,20],'conf':.9,'label':'container'}]}, 2.0, {'s':(100,100)})`。
- **影响**：输出同时含 `bbox:[10,10,20,20]`（旧）和 `xyxy:[8,8,22,22]`（扩后）。任何仍按 bbox 读取的旧消费者拿到未扩坐标，同一对象两套坐标互相矛盾；序列化给前端也会暴露两份不同几何。
- **修法**：输出时删掉旧键 `nb.pop("bbox", None)`（统一为 xyxy），或用同一新坐标同步更新 bbox 别名；文档说明只保证 xyxy。
- **测试建议**：输入 {'bbox':...} 经 expand_boxes(2px) 后若保留 bbox 必须与 xyxy 一致，否则断言 bbox 不存在；dict(raw) 原输入不被修改。
- **复现**：动态复现（probe.py）：输出 bbox [10,10,20,20] + xyxy [8.0,8.0,22.0,22.0]。

### TR-01 [P1] restricted_area_entry 只在进入区域首帧判定；首帧 conf 低于规则阈值或 min_duration>0 后永不补发

- **文件行号**：`src/tracking.py:813-826,844-858`
- **旧状态**：新　**信心**：确认
- **证据原文**：816-817 只有新进入时才 `state.zones[name] = _ZoneState(...); entered_zones.add(name)`；823-824 `if event_type == "restricted_area_entry" and zone_name not in entered_zones: continue`；825-828 conf 过滤、844-845 duration 过滤都在后面。默认 config 全局 min_confidence=.35、restricted_area_entry 规则 min_confidence=.5。
- **触发条件**：人已在区域内，tracker 首帧给 confidence .4（高于全局 .35，低于规则 .5），下一帧 .8；或配置 restricted_area_entry.min_duration_seconds=1.0。默认配置下这种置信度波动很常见。
- **影响**：restricted_area_entry 永不产生：后续帧 zone_name 不在 entered_zones 被 continue，不会重试；首帧已满足时才会发。安全感知识别里 restricted_area_entry 是高风险事件，漏一次就漏整段进入。min_duration_seconds>0 的合法配置也永远不触发（改代码后仍如此）。
- **修法**：不要用「是否首帧进入」作为该事件的唯一 gate。给每个 zone 的 state 加 `entry_emitted`（或 `entry_reported`）布尔：首次 duration/conf/class 等条件都满足时发一次并置位，离开区域时清理；_emit 的 cooldown/dedup 已防重复。min_duration>0 时在后续帧累计（现有 duration 逻辑本就能算）再发。
- **测试建议**：默认 config 参数下 FakeTracker 回放 conf [.4,.8,.8] 同一 track -> .8 时应有 restricted_area_entry（当前 0 个）；[.8] 首帧 -> 有；min_duration=1.0 且至少 1s 在区内 -> 第 1s 发 1 次；离开重入在 cooldown 外可再发。
- **复现**：动态复现（tmp/audit_fusion_r896_probe5.py，准默认 config）：[.4,.8,.8] 三帧 events 全空；[.8,.8,.8] 首帧 1 个；min_duration=1.0 三帧 t=0/1/2 全空，min_duration=0 首帧触发。

### TR-02 [P2] PPE 区的 bbox 重叠被塞进 center_inside，使同区其他中心点规则（含 restricted_area_entry）被非中心重叠误触发

- **文件行号**：`src/tracking.py:785-801,823-826`
- **旧状态**：新　**信心**：确认
- **证据原文**：787-790 center_inside 是中心点命中；791-796 对含 persistent_ppe_missing 的区，只要 `_bbox_zone_coverage(state.bbox, polygons[name]) > _EPSILON` 就 `center_inside.add(name)`；799-801 把该集合直接作为 `inside`，后续所有 zone.rules 共用。
- **触发条件**：zone rules 同时包含 persistent_ppe_missing 与 person 中心点规则（如 restricted_area_entry）；person bbox 只有一小条压进区域而中心在线外。验证：zone y∈[100,200]，bbox=[40,80,60,110] 中心 y=95（线外），ppe_missing=['goggles']，rules=[persistent_ppe_missing, restricted_area_entry] -> 同帧两个事件都发。
- **影响**：bbox 边缘擦到 PPE 区即可触发 restricted_area_entry，即使人的中心在区外；对其他中心点规则同理。当前默认 tracking.json 的 ppe_zone 只有 PPE 规则所以未现，但允许的配置组合会给出假阳性状态。
- **修法**：不要改写 center_inside。把「中心点命中」和「bbox 覆盖命中」分成两个集合：区域进入/停留用中心点（以及现有 area_rule_types 的 coverage gate），只有 persistent_ppe_missing 的判定额外查看 coverage>eps。
- **测试建议**：上述混合规则复现：应只发 persistent_ppe_missing，不发 restricted_area_entry；中心点真的移入后再断言 restricted 发；纯 area 规则区保持现测试。
- **复现**：动态复现（probe3.py）：同帧 events ['persistent_ppe_missing','restricted_area_entry']，track.zone='ppe'，bbox 中心 y=95 在区外。

### TR-03 [P2] 全局 min_confidence 在 tracker/规则前先过滤，规则级低于全局的 min_confidence 永远不可达

- **文件行号**：`src/tracking.py:596-601,614-624,752-756,825-828`
- **旧状态**：新　**信心**：确认
- **证据原文**：753-756 `rows = [row for row in rows if row["class_name"].casefold() in self.classes and row["confidence"] + _EPSILON >= self.min_confidence]` 发生在 tracker.update 前；rule.min_confidence 在 827 `state.confidence + _EPSILON < rule.min_confidence` 后置。默认 rules 的 min_confidence=.5 高于全局 .35 是对的方向，但配置允许更低。
- **触发条件**：config 全局 min_confidence=.5，restricted_area_entry.min_confidence=.2（或全局 .35、某规则 .25），传入 confidence .3 的 person。
- **影响**：该行在 tracker 前已经被丢弃，规则自己的 .2 永远看不到；用户按规则级 override 调低阈值完全不生效且无警告/日志，会以为「提高灵敏度」已经生效。
- **修法**：全局预过滤阈值应取所有启用规则的最宽松值（如 `min(self.min_confidence, min(enabled rule thresholds))`），或移除预过滤只保留逐规则判定；tracker 需要预过滤时可另设 tracker_min_confidence 并文档说明。载入时也可校验 rule.min_confidence < min_confidence 并 warn。
- **测试建议**：EchoTracker 场景：global .5/rule .2/row .3 -> 目前 events=0，global .2 时 events=1；改为 .2 rule 可发后断言；另断言默认配置的 .35/.5 行为不变（.4 行进 tracker 但不发事件）。
- **复现**：动态复现（probe3.py）：global .5 + rule .2 + conf .3 -> 0 events；global .2 -> 1 event。

### TR-04 [P2] 超范围时间戳的 OverflowError/OSError 没被 update 捕获，破坏『不可用返回 TrackingResult』约定

- **文件行号**：`src/tracking.py:76-94,737-740`
- **旧状态**：新　**信心**：确认
- **证据原文**：738-740 `try: now, _ = _timestamp(timestamp) except (TypeError, ValueError) as exc: return TrackingResult(status="unavailable"...)`；`_timestamp` 83 `datetime.fromtimestamp(seconds, tz=timezone.utc)` / 93 `astimezone` 会抛 OverflowError/OSError，且 `_finite_number` 只查 finite，无 datetime 可表示范围上限。
- **触发条件**：update(..., timestamp=1e300) 或 1e20 -> OverflowError；timestamp=1_000_000_000_000 -> OSError [Errno 22]。
- **影响**：update() 直接抛异常而不是返回 status='unavailable'；streaming.process_frame 的第 658-673 行虽会捕获并记 tracker_errors/degraded，video_tracking.py:105-114 把异常归成『detector failed at frame』，排查方向错误；调用方若没外层 try 整个帧处理链中断。
- **修法**：在 update 的 except 加 `(OverflowError, OSError)`，并给 `_timestamp` 加合理 epoch 上限/检查 `datetime.fromtimestamp` 结果；在 `_timestamp` 内抛 ValueError 统一由上层返回 unavailable。
- **测试建议**：timestamp ∈ {1e300, 1e20, 1e12, float('inf'), -1} 均返回 status='unavailable' 而不抛；边界 0、2038-01-01、合理大值确认可用。
- **复现**：动态复现（probe4.py）：1e300/1e20 -> OverflowError；1e12 -> OSError；status 均未返回。

### TR-05 [P2] load_tracking_config 固定 utf-8 读文件，带 BOM 的合法配置直接 JSONDecodeError

- **文件行号**：`src/tracking.py:466-471`
- **旧状态**：新　**信心**：确认
- **证据原文**：468 `payload = json.loads(config_path.read_text(encoding="utf-8"))`。`read_text('utf-8')` 把 BOM 留在字符串开头，json.loads 拒绝 Unexpected UTF-8 BOM；同仓库 bbox_fusion.py:119 用 utf-8-sig。
- **触发条件**：用户在 Windows 记事本/VS Code『UTF-8 with BOM』保存 configs/tracking.json 或传给 TrackingEngine(config=<path>)。
- **影响**：整个 tracking 无法初始化（JSONDecodeError），不是 unavailable 降级；视频跟踪/streaming 起来就失败。默认仓库 config 目前无 BOM，但用户编辑常见。
- **修法**：用 `read_text(encoding='utf-8-sig')`（并给 load_tracking_config 包一层明确 ValueError），与 bbox_fusion 保持一致。
- **测试建议**：把 tracking.json 加 BOM 写 tmp，load_tracking_config 返回含 zones/rules 的 dict；TrackingEngine(config=bom_path) 可构造。
- **复现**：动态复现（probe4.py）：BOM config -> JSONDecodeError Unexpected UTF-8 BOM。

## 三、已读覆盖与未覆盖

| 文件 | 行数 | 已读行号 | sha256 | mtime |
|---|---:|---|---|---|
| `src/twin.py` | 1610 | 1-300,301-630,631-960,961-1290,1291-1610 | `c5aeec70f0a3c1bc2e50df881debcc046893df1260ffdfcc4013f26496b8dafe` | 2026-11-29 15:00:27 |
| `src/bbox_fusion.py` | 1193 | 1-300,301-600,601-900,901-1193 | `00058dcd6441aeaf5246d4dbb7ef6ca68f48aeb5a72efbcc469a034813361ebd` | 2026-12-21 13:05:19 |
| `src/tracking.py` | 888 | 1-300,301-600,601-888 | `2f9108b1ce3ad23dd9ef47aeb23fd77de4cafd71cee51c8bb75974962ce59950` | 2026-12-18 09:49:34 |

- **目标文件未覆盖行段**：无（3691/3691 行）。全部用 `read` 工具按行号顺序分段（每段 300–330 行）通读，未用 grep 代替阅读。
- **跨文件只读核对（非全量）**：`scripts/run_twin_demo.py` 28-218；`src/video_tracking.py` 1-148；`src/streaming.py` 620-749、950-1049；`src/zone_registry.py` 170-248；`tests/test_tracking.py` 1-75、320-439；r883 两份旧审计的相关条目。
- **动态复现**：`D:\XHHinfo\tmp\audit_fusion_r896_probe.py`、`..._probe2.py`、`..._probe3.py`、`..._probe4.py`、`..._probe5.py`、`..._probe7.py`、`..._trace.py`（全部仅本地合成输入、只读项目文件；probe 输出在 tmp）。
- **未覆盖/限制**：未跑全量 pytest（未写 tests/缓存）；未加载真实 supervision/ByteTrack 后端，只按适配器源码核对；BF-04 为静态确认（r883 旧审计已复现同类）；动态复现未覆盖并发写配置。
- **与 r883 的关系**：保留了 r883 P3-10 的 `add_user_model` 固定 `.tmp`（BF-04）与 `bool("false")` enabled（BF-05，另附 tested/count_norm）；r883 提到且已修的未重复；r883 未列的新增为其余 14 条。

## 四、复现要点（摘）

1. TW-01：`counterfactual(demo_scene(), 2.0, .1)` → 减速×0.5「避免了触发」；同场景 `8.0` → 「推迟 1.20 s 触发」。
2. TW-02：两 finding（food_drink .70/右侧、chemical_spill 1.15/通道）→ `_suggest_barrier`=(6.55,0.95)，但 P1 自己路径中点是 (8.1,2.1)；隔离栏行仍 1.3s「触发时刻不变」。
3. TR-01：准默认 config（全局 .35/规则 .5）FakeTracker 置信度 [.4,.8,.8] 同 track 在区域里 → events 全空；首帧 .8 → 正常发。`min_duration_seconds=1` 也永远不发。
4. BF-01：A 源两个重叠框 .9/.8、B 空、K=2 → conf=.85、n_sources=1、factor=1.0。
5. BF-02：100×100 图上 [200,200,220,220] → expand_boxes 返回 [200,200,100,100] 负宽框；BF-06：bbox 别名输入扩后旧 bbox 不更新。
