# P2_TRIAGE_r896 — 334 P2 分域分派表

- 生成：lead；依据 28 份 code_audit_r896_*.json 中级别 P2。
- 本轮原则：**按主文件唯一 owner**（一个文件只能一个写者）；同一 P2 被多报告引用时只归一位。
- 总 334；每个 owner 的条目含原始 audit key + id。
- 状态如何记：owner 写 `reports/fusion/qa/p2_status_<owner>.json`（[{id,status: fixed|already_fixed|wontfix|handoff,reason,test}]）并写 `P2_FIX_<owner>_r896.md`。
- 不许改别人 primary 文件；需要跨文件修复 → status=handoff 写清需要哪个 owner。

## audit-ui-1 — 56 条

**写范围**：ui/index.html

- `UI1-03` [ui1] 上传入口未在素材旁说明素材会发给哪个云端服务商 — ui/index.html:988-1020 (context-only: 1552)
- `UI1-04` [ui1] 纠错表单允许「实际正常（误报）」+「高风险」等自相矛盾组合并原样入库 — ui/index.html:1320-1338 (cross: ui/index.html:5821-5823; app/server.py:413
- `UI1-05` [ui1] 纠错说明无 maxlength=500，服务端会拒绝但前端不提示长度 — ui/index.html:1340-1342 (compare 1261; app/server.py:4156-4157)
- `UI1-06` [ui1] 纠错人没有可见输入框，填完说明后才被 window.prompt() 拦一道 — ui/index.html:1312-1346 (cross: ui/index.html:5809-5812)
- `UI1-07` [ui1] 默认「只看待复核队列」与状态筛选互斥；「处理待复核」按钮不清旧筛选 — ui/index.html:1214-1234 (cross: ui/index.html:3261-3266, 3337, 3790-3793)
- `UI1-08` [ui1] 顶栏面包屑在 390px 折成两行、320px 一字一行并溢出 55px 顶栏 — ui/index.html:116-121, 640, 661-712
- `UI1-09` [ui1] 11 个表单控件没有程序化可访问名称（label 未 for、也未包裹） — ui/index.html:1158-1202, 1314-1343
- `UI1-10` [ui1] 页脚/分组标题/placeholder 小字对比度 3.89 / 3.57 / 3.13，低于 4.5 — ui/index.html:100, 220, 228
- `UI1-11` [ui1] role=tablist 下直接放非 tab 的分组标题与 .nav-bottom 包裹层 — ui/index.html:875-891
- `UI1-12` [ui1] 试剂登记与纠错反馈的结果区没有 aria-live，读屏用户听不到成功/失败 — ui/index.html:1204, 1345 (compare 1238, 1268, 1309)
- `UI1-13` [ui1] 监控流 URL 用 text 输入框且 placeholder 明示 user:pass@，明文密码停留在页面 — ui/index.html:1124, 1128 (cross: ui/index.html:5250-5252)
- `UI1-14` [ui1] 首屏「当前 .env 模型 GLM-4V-Flash bbox 0.0000」等准确率是写死的，不会随配置更新 — ui/index.html:960-962 (cross: app/server.py:216, 263, 611-614)
- `UI1-15` [ui1] 同一设置页对「统筹调度 AI」一次说可用、一次说没有消费端 — ui/index.html:1404, 1434 (also 1432)
- `UI1-16` [ui1] 「模型评测」默认基准仍是已宣告作废的旧 GT 439，与 852 框准确率表不可比 — ui/index.html:1359, 1376 (also 1354, 962; app/server.py:5028-5032)
- `UI1-17` [ui1] 没有跳转到主内容的 skip link，键盘用户每次要穿过 12 个导航 tab — ui/index.html:865-911, 918
- `UI2-02` [ui2] 融合开关/调权/回滚后网关摘要不刷新，同弹窗两个「已启用 N 路」/权重合计自相矛盾 — ui/index.html:2970-3043, 2785-2825
- `UI2-03` [ui2] 保存设置成功但 fusion_user_model 持久化失败被吞，仍提示「设置已保存」 — ui/index.html:2438-2450
- `UI2-04` [ui2] 设置表单无脏保护：切 tab 重新拉设置/迟到的 GET 回填会清掉已输入的 API Key 与模型 — ui/index.html:2368-2379, 2410-2411, 3193
- `UI2-05` [ui2] AI 透明快照加载失败仍显示旧快照且不提示；无并发序号；指引卡一直「正在检测」 — ui/index.html:2551-2556, 2504, 2513-2540
- `UI2-06` [ui2] 融合写操作忽略 audit_error，界面仍宣称每次改动都记审计 — ui/index.html:2983, 3013-3015, 3037
- `UI2-07` [ui2] 权重保存/展示按 2 位小数，服务端按 4 位存：0.333 实际存 0.333 却显示 0.33 — ui/index.html:3014-3015, 2616
- `UI2-08` [ui2] 开关值未变（changed=[]/applied=false）时仍提示「已写入…写前已备份」 — ui/index.html:2983
- `UI2-09` [ui2] 没有「清除已保存 API Key」入口：留空=保留，撤销凭据只能手改 config — ui/index.html:2410-2411
- `UI2-10` [ui2] loadModelRef 清空 fusionDraft：点刷新/重开弹窗会静默丢未保存的权重输入 — ui/index.html:2950-2952, 3054, 3819-3821, 3831-3834
- `UI2-11` [ui2] 测试连接/保存设置只禁用被点的按钮，两请求可并发、提示互相覆盖 — ui/index.html:2429-2431, 3809-3810
- `UI3-05` [ui3] runTwin 没有请求序号/报告绑定，也无防重：旧报告的推演结果可以写进新报告的 twinBox，连点会重复请求 — :
- `UI3-06` [ui3] 「确认并应用这条纠错」失败时，整张待确认卡被错误横幅替换，批准入口消失且无法原地重试 — :
- `UI3-07` [ui3] 待确认的 YOLO 纠错只在内存 state.bboxCorrection；切走 bbox tab 再回就清空，后端有 pending 列表但 UI 从不读取，无法再批准 — :
- `UI3-08` [ui3] 列表「一键复核」与详情表单复核没有共享互斥，同一事件可同时在两条路径 POST，乱序响应把详情写回旧状态 — :
- `UI3-09` [ui3] openEvent 的响应还要求事件仍在当前筛选结果中，否则静默丢弃；打开失败也只写到列表顶部的 eventSummary — :
- `UI3-10` [ui3] 413 的专用人话错误映射是死代码：api() 对 413 抛的 Error 不带 status，最终落到「系统内部出错」 — :
- `UI3-11` [ui3] 「三步开始」的折叠状态在已接入→未接入(或离线)时卡住：折叠着、展开按钮又被 hidden，三步与操作按钮再也展开不了 — :
- `UI3-12` [ui3] 试剂登记成功后只清「名称/备注」，别名、存放位置、危害类别、形态、登记人全留着；登记下一条时会把上一条的别名/柜位一起提交 — :
- `UI3-13` [ui3] 切换「服务商」下拉会无提示覆盖用户手填的 base_url / 模型名 / 图片格式 — :
- `UI3-14` [ui3] 提示词模板编辑器的未保存内容会被「新建我的模板/编辑/复制」直接覆盖，关闭弹窗(Esc)无未保存提示 — :
- `UI3-15` [ui3] /api/analyze 没有超时、AbortController 或取消按钮；请求挂住时 runBtn 永久 disabled 且整个输入区 inert，只能刷新 — :
- `UI3-16` [ui3] 事件列表无分页/加载更多，只拿后端默认 limit=200；超过 200 条后旧事件不可达且计数被截断不提示 — :
- `UI3-18` [ui3] loadInventory 失败时只换列表文案，不清 invWarnings，旧相容性提醒留在「登记表读取失败」下面 — :
- `UI3-19` [ui3] YOLO 纠错提交/批准的响应没有帧/报告序号保护，切帧后旧帧的「待确认」卡仍会显示（且卡片不标帧名） — :
- `UI4-04` [ui4] setInterval 轮询没有在途/代次保护，慢响应可把已完成界面回退或覆盖任务指针 — :
- `UI4-05` [ui4] 编辑一个已停用的模型档案并保存，会静默重新启用它 — :
- `UI4-06` [ui4] 编辑档案时把 protocol 选回「auto」保存不会生效（该选项是死控件） — :
- `UI4-07` [ui4] 「我的分析记录」固定只取 50 条且无分页/加载更多，却把返回条数写成「共 N 条」 — :
- `UI4-08` [ui4] 视频分析失败后，等待区仍停在「正在分析素材 / 分析结束后会自动显示结果」 — :
- `UI4-09` [ui4] 离线演示的「下载 PDF」仍可点，但打开的是不存在的后端 API — :
- `UI4-10` [ui4] 离线模式下面板 loader 的离线分支成了死代码：档案/评测/监控流/记录一直显示「正在读取…」 — :
- `UI4-11` [ui4] 点了「停止采集」后，进度标题变成「—」：没有处理 server 的 stopping 状态 — :
- `UI4-12` [ui4] refreshVersions 吞掉错误/不查 res.ok，失败时版本页把「未过闸门·不可晋升」当成事实显示 — :
- `UI4-13` [ui4] 服务端 Markdown 下载失败时静默退化为前端简化版，用户不知道报告少了执行过程/工具证据 — :
- `UI4-14` [ui4] 花费汇总失败被完全吞掉，顶栏花费药丸长期停留在旧值或「—」，15 秒轮询永不报错 — :
- `UI4-15` [ui4] 评测基准配置读取失败后仍可勾确认并开跑：modelsLoaded=false 被当作「可用」 — :
- `UI4-16` [ui4] 「保存并测试连接」分支把保存警告（含旧 Key 被清除/档案被停用）丢掉了 — :
- `UI4-20` [ui4] 花费药丸把 0 和小钱显示成六位小数（本次 est. $0.000000） — :
- `UI4-21` [ui4] 评测完成（done）后标题仍写「评测运行中」，只有小字进度加「（完成）」 — :
- `UI4-22` [ui4] 新档案表单：预设不填名称；校验红条「请填写名称。」出现在卡片顶部、离名称框很远且换预设后不消失 — :
- `UI4-23` [ui4] analyze 响应中的 event_error / markdown_warning 从未在 UI 显示：事件入库失败变成「成功报告」 — :

## audit-server-4 — 36 条

**写范围**：app/server.py

- `R896-S1-01` [server1] validate_llm_base_url 仅字面量判断，私网/回环可绕过（r883 P2-15 仍存在） — app/server.py:1302-1317
- `R896-S1-02` [server1] _pending_review_count 与 EventStore 复核队列口径仍不一致（r883 P2-8 仍存在） — app/server.py:978-1001
- `R896-S1-03` [server1] _sanitize_note 漏打码中文紧邻的盘符路径与 UNC 路径 — app/server.py:888-895
- `R896-S1-04` [server1] config 不可读时用户模型仍可编辑（can_toggle=True），点击必然 409 — app/server.py:1169-1170,1194-1196
- `R896-S1-05` [server1] 「我的模型」未按 runtime 规则过滤 capabilities / fusion_source，纯文本模型被当成融合源 — app/server.py:1215-1291
- `R896-S1-06` [server1] registry 用户模型的 kind 被改成 "user"、status 另算，可用性与 runtime 相反 — app/server.py:1270-1284
- `R896-S1-07` [server1] 事件入库失败只在内存响应里，报告写盘后再塞 event_error；仅启动时 sync，重启前不自愈（r883 P2-14 仍存在） — app/server.py:1497-1498（联动 3808-3813, 3833-3836）
- `S2-02` [server2] registry 的 excluded 用户模型在融合页仍显示可启用、可调权，写接口也真的修改它，但运行时永远跳过 — app/server.py:2816-2917
- `S2-03` [server2] /api/fusion_sources 把 registry 中运行时不会加载的用户模型也算作已启用，counts.enabled 可高于实际融合来源 — app/server.py:2405-2428, 2659-2664
- `S2-04` [server2] 当前设置模型用子串匹配去重 registry/用户模型：把名字更长的另一个模型误当成“当前设置”，当前模型不会登记进融合 — app/server.py:2244-2254, 2448-2456
- `S2-05` [server2] 多步回滚历史在切换 fusion_sources / model_registry 目标时被静默丢弃，之前的改动再也无法从接口回滚 — app/server.py:2155-2182
- `S2-06` [server2] 环境变量和本地配置里都已有 Key 时，仅勾选“允许此页配置覆盖环境变量”仍强制重新输入 Key — app/server.py:1673-1674
- `S2-07` [server2] 仅由环境变量提供的“当前设置”模型被合成为 enabled 的来源并计入 counts.enabled，但尚未持久化，运行时也不会加载它 — app/server.py:2441-2488, 2659-2664
- `S2-08` [server2] 融合页免责声明写死“当前 config 默认启用 kimi_vlm”，kimi_in_default_fusion 也只跟探索性实验配方而不是实际配置，停用 Kimi 后仍显示启用 — app/server.py:2634-2638, 2655
- `S2-09` [server2] 换模型保存设置时内部把 fusion 配置写了两次，.bak 被后一次写前快照覆盖成中间态：旧模型和新模型同时 enabled；手工按 .bak 恢复会双重计权 — app/server.py:2292-2334
- `S2-10` [server2] registry 用户模型同时有旧 weight 字段时，页面显示和历史权重读 weight_for_fusion，运行时优先读 weight：页面调权后运行时权重不变 — app/server.py:1265-1269, 2878-2885
- `S2-11` [server2] /api/settings/test 仍裸用 urllib.request.urlopen：不按内网直连策略绕代理，且跨源 302 可能把 API Key 带到新 host — app/server.py:1765
- `S2-12` [server2] /api/twin 对非对象 JSON（如数组）直接 data.get，抛 AttributeError 返回 500 而不是 400 — app/server.py:1547-1549
- `S2-13` [server2] Host/Origin 防护仍接受 Origin: null，且 prompt_templates/copy 仍允许无 JSON 体的简单 POST（r883 仍存在） — app/server.py:1522-1526, 1870-1872
- `R896-S3-03` [server3] /api/alerts?limit=200 实际最多只返回 50 条；limit=0 反而返回 1 条 — :
- `R896-S3-04` [server3] 网关“真实调度候选”预览忽略调度停用与尝试预算，fallback_chain 还列出不会被调用的候选 — :
- `R896-S3-05` [server3] YOLO 纠错台账并发保存丢记录（30 线程只剩 2 条）——r883 P3-10 仍存在 — :
- `R896-S3-06` [server3] /api/inventory 的 aliases 含非字符串时抛 AttributeError，被当成 500 服务器错误 — :
- `R896-S3-07` [server3] 通用/专用“待复核队列”仍是两套成员口径；加一个筛选反而会多出非待办事件（r883 P2-6 仍存在） — :
- `R896-S3-08` [server3] 专用复核队列把“本页条数”当总数：超过 200 条永远显示 200，且没有分页/加载更多 — :
- `R896-S3-09` [server3] /api/evidence/verify 的“去路径”清洗只删 key 不清值，错误 detail 可带回本机绝对路径 — :
- `R896-S3-10` [server3] 非法 camera_id 被静默换成“本次上传独立 scope”，同一摄像头的连续帧防抖悄悄失效 — :
- `R896-S4-03` [server4] 共享单例 CostTracker 的 execution bucket 被并发 start_execution 重置，花费串账 — app/server.py:4545-4553,4596,5155-5158,4952
- `R896-S4-04` [server4] 视频/评测 job 响应泄漏本机绝对路径（只剥了 frame_path） — app/server.py:5251-5253,5391-5398 (上游 src/video_analyzer_r876.py:643-685)
- `R896-S4-05` [server4] 监控流「抓一帧」固定文件名：第二次抓取覆盖第一次，frame_url 永远相同 — app/server.py:5500-5515 (上游 src/stream_ingest_r876.py:1244,1299-1301)
- `R896-S4-06` [server4] /api/stream/snapshot 对非法 URL 回 500，而 probe 回 200、start 回 202 异步报错 — app/server.py:5496-5506 (上游 src/stream_ingest_r876.py:1283,431)
- `R896-S4-07` [server4] 4 个 POST 端点不校验 JSON 顶层是 dict：传数组 → AttributeError 500 — app/server.py:4854-4856,5473-5475,5495-5497,5531-5533
- `R896-S4-08` [server4] 视频/流/评测产物无任何留存上限或清理：内存 prune 不删盘，坏上传也永久落盘 — app/server.py:4555-4564,5297-5307,5554,5208-5244,5500-5502
- `R896-S4-09` [server4] 历史索引 history_r893.jsonl 只写没读；三类 job 只存内存，重启后全部 404 — app/server.py:4531-4533,5229-5247,5269-5276,5400-5407,5660-5667
- `R896-S4-10` [server4] PDF 缓存只按 report mtime + 原路径原地写：模板/图片变了仍给旧 PDF，失败/并发可留下坏文件 — app/server.py:5751-5765 (上游 src/report_pdf_r875.py:1167-1171,1123-1126)
- `R896-S4-11` [server4] 监控流「停止」在采集阶段完全无效，最多要等 36 秒；接口却先回 ok — app/server.py:5556-5610,5669-5678

## audit-video — 23 条

**写范围**：src/stream_ingest_r876.py, src/video_analyzer_r876.py, src/report_pdf_r875.py, src/video_tracking.py

- `R896-S4-12` [server4] PDF「待人工复核」仍用 needs_review，不用 pending_review — src/report_pdf_r875.py:883,1344,1352-1353 (对照 641-643)
- `R896-S4-13` [server4] 时间线只按数组相邻判断连续，丢帧/时间跳变仍合并成持续风险 — src/video_analyzer_r876.py:486-518 (联动 src/stream_ingest_r876.py:1257-1258)
- `R896-S4-14` [server4] _box_to_percent 以 max<=1.5 猜归一化：小图左上角像素框被画成全图 — src/report_pdf_r875.py:519-527
- `R896-S4-15` [server4] PDF 的 resolve_report_image 仍接受报告里任意绝对路径图片并嵌入 — src/report_pdf_r875.py:390-425
- `R896-S4-16` [server4] generate_pdf 先 unlink 旧 PDF，失败会丢上一份；盖章临时名固定 — src/report_pdf_r875.py:1167-1171,1123-1126
- `VID-02` [video] 只有用户名（无冒号）的 userinfo token 完全不脱敏；to_dict() 还返回原始 username — :
- `VID-03` [video] grab_frames 先开 capture、后建目录；mkdir 失败时 capture 永不 release — :
- `VID-04` [video] grab_frames(prefix=...) 不净化，../ 前缀可把帧写到 out_dir 外（CLI 暴露 --prefix） — :
- `VID-05` [video] ffprobe 可读但 cv2 抽不到帧时 error 为空，前端只显示「请求失败（HTTP 200）」 — :
- `VID-06` [video] video_tracking 在引擎构造 / probe / reset 抛错时泄漏已打开的 VideoCapture — :
- `VID-07` [video] 离线视频分析没有取消 / 停止 / 总超时；线程池必须等全部帧跑完 — :
- `VID-08` [video] PDF 默认只列 8 条发现、6 条建议，截断无任何提示 — :
- `VID-09` [video] analyze_video(fps=0) 在参数校验前先 1.0 / fps -> ZeroDivisionError — :
- `VID-10` [video] 容器 native_fps=0 时把帧序号当秒：逐帧取 120 帧却标成 0–119 秒 — :
- `VID-11` [video] measured_fps 用未取整 wall 算、wall_s 只留 3 位；快 mock 下两字段对不上且测试偶发失败 — :
- `VID-12` [video] grab_frames(max_seconds=...) 不是硬上限：read() 可阻塞到 read_timeout，期间不检查 deadline — :
- `VID-13` [video] 时间线只按列表相邻判断连续；丢帧/时间跳变仍合并成持续风险（r883 P2-13 仍存在） — :
- `VID-14` [video] PDF「待人工复核」仍用 needs_review，未用 pending_review（r883 P2-7 仍存在） — :
- `VID-15` [video] _box_to_percent 仍以 max<=1.5 猜归一化；小图/退化像素框被画成全图（r883 P3-4 仍存在） — :
- `VID-16` [video] resolve_report_image 仍接受报告里任意绝对路径图片并嵌入（r883 P3-5 仍存在） — :
- `VID-17` [video] generate_pdf 仍先 unlink 旧 PDF 再打印；盖章临时名仍固定（r883 P3-6 仍存在） — :
- `VID-18` [video] 帧目录默认按 stem / 秒级时间戳共用并 cleanup，同名/并发互删互覆盖（r883 P3-13 仍存在） — :
- `VID-19` [video] probe/pull_once 的「不抛异常」契约被畸形 URL / 非正超时打破；snapshot 最终 500 — :

## audit-w3-eval — 18 条

**写范围**：src/toolkit.py, src/lab_yolo.py, src/calibration.py, src/external_agreement.py, src/model_zoo.py, src/evaluate.py, src/abstention_confidence_gate.py

- `W3-EV-11` [w3_eval] 外部一致性实验的“逐模型预测分布”用全部成功调用计数，不按主结果的 complete-case ids 过滤，分母与 n_images 不一致 — src/external_agreement.py:385-389, 407-414
- `W3-EV-12` [w3_eval] evaluate 的 --names 不校验数量/唯一性：同名实验（或同为 reports 的目录）在 out-json 里互相覆盖 — src/evaluate.py:664-676
- `W3-EV-13` [w3_eval] TOOL_MANIFEST 明说“没有 reason 的申请会被视为无效”，execute_all 却照常执行并 ok=True，只悄悄写 reason_missing — src/toolkit.py:49-50, 171-182
- `W3-EV-14` [w3_eval] read_text 的 min_score 只在第一次创建 OCR 引擎时生效，后续请求换阈值被静默忽略 — src/toolkit.py:268-275
- `W3-EV-15` [w3_eval] crop_region 对带 alpha 的 PNG 截图必崩：RGBA region 直接 save 成 JPEG — src/toolkit.py:209; src/tools.py:280-285
- `W3-EV-16` [w3_eval] toolkit 的通用 COCO 回退权重硬编码 D:\XHHinfo\relate-sandbox 绝对路径，换机/换目录必然回退失败 — src/toolkit.py:540-543
- `W3-EV-17` [w3_eval] execute_all 对单轮第 5 个及以后请求直接切片丢弃，既不执行也不反馈 — src/toolkit.py:167-183
- `W3-EV-18` [w3_eval] lab_yolo 专家路由路径完全不应用 HardOverrideMap，人工硬覆盖只在单模型路径生效 — src/lab_yolo.py:241-260, 375-390
- `W3-EV-19` [w3_eval] 低置信度复核队列只追加且到 1MB 就永久拒写，没有轮转/出队/去重；CLI 只能读，队列会变成废纸 — src/lab_yolo.py:288-299 (对比 src/main.py:153-174)
- `W3-EV-20` [w3_eval] 专家路由在本 checkout 没有权重且所有分支 eager 加载：一个分支缺失会拖垮整个路由；回退后 _error 仍保留 — src/lab_yolo.py:214-238, 362-366
- `W3-EV-21` [w3_eval] nms=False 不只关去重，还提前 return 一并跳过 generic vessel 抑制 — src/lab_yolo.py:312-313, 331-347
- `W3-EV-22` [w3_eval] Qwen3VLAdapter 构造 LLM 时丢弃 settings.provider，自定义 Anthropic 兼容代理会走错 OpenAI 协议 — src/model_zoo.py:290-300; src/llm.py:678-692
- `W3-EV-23` [w3_eval] “统一多模型适配层”实际只有 Qwen 可用；其余 6 个注册适配器只是假设后端有模块级 predict 的骨架 — src/model_zoo.py:126-181, 259-327
- `W3-EV-24` [w3_eval] calibration 把 abstain 标签当风险正例，而 evaluate 明确排除；两套评测口径不一致 — src/calibration.py:255, 286, 310-312
- `W3-EV-25` [w3_eval] McNemar / paired_bootstrap 遇到不同长度输入静默截断到较短者，不报错也不按样本 ID 对齐 — src/calibration.py:148-152, 177-182
- `W3-EV-26` [w3_eval] calibration._load_run 静默吞掉损坏报告，并让 normalize 后的重名 sample_id 后写覆盖 — src/calibration.py:212-218
- `W3-EV-27` [w3_eval] external_agreement CLI 不校验 --models/--limit：空 models 可产出全 NaN 报告并写出非法 JSON，负 limit 直接 traceback — src/external_agreement.py:116-118, 355-361, 385-389
- `W3-EV-28` [w3_eval] 置信门对非 Mapping 的 violations/class_check 单元直接当空，畸形 guard 可得 clean no_candidate（与 fail-closed 声明相反） — src/abstention_confidence_gate.py:393-400, 518-521

## audit-bench — 17 条

**写范围**：src/model_benchmark_r878.py, src/accuracy_estimator_r890.py, src/cost_tracker_r885.py

- `MB-01` [bench] 像素坐标最大分量落在 900–1000 被误判为 0–1000 归一化 — :
- `MB-02` [bench] 合法空框 {"boxes":[]} 被判 parse_ok=false，parse_rate 被拉低 — :
- `MB-03` [bench] 跨源 302 会转发 Authorization: Bearer（r883 仍存在） — :
- `MB-04` [bench] 带 error 的响应即使含 usage 也被丢弃，费用估算退回默认 token — :
- `MB-05` [bench] run_with_pilot 把 pilot 图在全量里重跑，顶层 token 只算全量 — :
- `MB-06` [bench] extract_json 命中第一个可解析对象就返回，示例块能冒充答案 — :
- `MB-07` [bench] 同一次评测的 cost_estimate 用经验每图单价，台账用假设 token 单价，两个 est. 对不上 — :
- `MB-08` [bench] 并发/滞后建议只用成功请求的 latency，失败/超时请求的耗时被排除 — :
- `MB-09` [bench] pilot 校准后的预估在花完全量钱之后才生成，没有中途确认/停点 — :
- `MB-10` [bench] 非数值 latency_s 直接让整轮评测崩溃（r887 同处有保护） — :
- `MB-11` [bench] 传入 gt 比 images 短时 zip 静默截断样本 — :
- `AE-01` [bench] 关闭时写下的 not_enabled 标记在重新开启后仍被 load_estimate 返回，页面显示“未开启” — :
- `AE-02` [bench] SQLite 读错误时返回/写入部分结果，describe_result 不提示 diagnostics.error — :
- `AE-03` [bench] describe_result 无论 ci.level 是多少都写死“95% CI” — :
- `CT-02` [bench] 有未知单价调用时 exceeded 永远 False，预算门对未定价模型天然放行 — :
- `CT-03` [bench] 合法 JSONL 但 token 字段非整型时 summary("all") 崩溃，累计花费面板 500 — :
- `CT-04` [bench] estimate_cost(prices={}) 忽略调用方显式空表，改读磁盘价格表 — :

## audit-w3-misc — 17 条

**写范围**：src/lab_memory.py, src/evidence_geometry.py, src/zone_registry.py, src/evidence_rules.py, src/post_arbitration_audit.py

- `W3-MISC-05` [w3_misc] _NEGATIVE_RE 的单字「无/非」任意位置命中：「通风橱1，无异常」→ unknown — src/zone_registry.py:
- `W3-MISC-06` [w3_misc] 中文数字解析 _chinese_number 对「十十号/二十十号」抛 KeyError，normalize_location 直接崩 — src/zone_registry.py:
- `W3-MISC-07` [w3_misc] 精确匹配按 id→name→alias 三索引依次短路，同名跨索引冲突不判 ambiguous — src/zone_registry.py:
- `W3-MISC-08` [w3_misc] post_arbitration 只有一个槽：多步后处理互相覆盖，早一步的 source/before/after 丢失，审计链断 — src/post_arbitration_audit.py:
- `W3-MISC-09` [w3_misc] match_rule 只返回第一个命中规则，apply_rules 再按 enabled 过滤 → 启 R4/R5 时被未启用的 R1/R3 抢先遮住，永不生效 — src/evidence_rules.py:
- `W3-MISC-10` [w3_misc] apply_rules 非幂等：同一 finding 再过一遍会重复追加同一条 uncertainty 并重复计数 — src/evidence_rules.py:
- `W3-MISC-11` [w3_misc] setdefault('bbox_xyxy') 保留已有的空/非法 bbox_xyxy，回填后两字段不一致 — src/evidence_geometry.py:
- `W3-MISC-12` [w3_misc] 文档承诺支持 ppe_checks/spills/obstructions，代码只读 facts.items — src/evidence_geometry.py:
- `W3-MISC-13` [w3_misc] evidence_geometry 无生产调用者，只在离线 dry-run 里生效 — src/evidence_geometry.py:
- `W3-MISC-14` [w3_misc] facts 重复 instance_id 时静默取第一条，可能错配框 — src/evidence_geometry.py:
- `W3-MISC-15` [w3_misc] EMPTY_STORE 浅拷贝共享 items 列表：一次删表后的 upsert 会污染全局并传染新登记表 — src/lab_memory.py:
- `W3-MISC-16` [w3_misc] 删除后新增会复用 item_id；更新返回值又缺 item_id — src/lab_memory.py:
- `W3-MISC-17` [w3_misc] load 不校验 items 元素；缺 name 的行读得进但 prompt_block 立即 KeyError — src/lab_memory.py:
- `W3-MISC-18` [w3_misc] 可选字段用 x or old：空串清不掉 storage/hazard/notes — src/lab_memory.py:
- `W3-MISC-19` [w3_misc] 文档说「别名互相包含就更新」，代码只做精确相等，重复条目录 — src/lab_memory.py:
- `W3-MISC-20` [w3_misc] prompt_block(limit=12) 硬上限：第 13 条起登记了也没有提示词效果 — src/lab_memory.py:
- `W3-MISC-21` [w3_misc] 线程锁不跨进程：Web 请求与 CLI annotate 并发 upsert 仍会丢更新 — src/lab_memory.py:

## audit-w3-bridge — 16 条

**写范围**：src/claim_disagreement.py, src/continuous_learning.py, src/tools.py, src/crop_ocr_reentry.py, src/storage_sidecar.py, src/focused_review.py, src/models.py, src/second_opinion_facts_bridge.py, src/selective_escalation.py

- `A-07` [agents] 规则检索缓存只按 risk_type 建键，而检索器实际依赖 evidence — :
- `W3-BR-02` [w3_bridge] export_yolo_dataset 不是事务性的：中途失败留下非空输出目录，重试永远被 FileExistsError 挡住 — src/continuous_learning.py:
- `W3-BR-03` [w3_bridge] CorrectionRecord.from_dict 对缺失 correction_id 不补默认 ID，多条旧记录共享空 ID，approve('') 静默改第一条 — src/continuous_learning.py:
- `W3-BR-04` [w3_bridge] ImageCropper.crop 直接把区域存成 JPEG，RGBA/P 等带透明通道的 PNG 会让裁剪工具必然失败 — src/tools.py:
- `W3-BR-05` [w3_bridge] CaseMemory.retrieve(limit=0) 返回全部匹配：matched[-0:] 等于 matched[:] — src/tools.py:
- `W3-BR-06` [w3_bridge] focused_review 的 _hit 对 explicit reagent/packaging/bulging/spill 不校验 MIN_FACT_CONFIDENCE 或逐项证据，低置信答案也进人审队列 — src/focused_review.py:
- `W3-BR-07` [w3_bridge] crop_ocr_reentry 同时给 bbox_xyxy 与 bbox_norm_xyxy 且没写 bbox_space 时，按归一化坐标解释像素框，合法请求被判越界 — src/crop_ocr_reentry.py:
- `W3-BR-08` [w3_bridge] OCR placeholder 过滤用整行子串匹配：标签 'Nonene' 因包含 'none' 被判占位符，真实 OCR 文本被丢弃 — src/crop_ocr_reentry.py:
- `W3-BR-09` [w3_bridge] independence_note 只在同名字段间比较：credential 与 credential_ref（或 host 与 base_url）写在不同字段的同一凭据被当成独立证据 — src/claim_disagreement.py:
- `W3-BR-10` [w3_bridge] independence_note 对非 Mapping 或只有 provider 的稀疏元数据也返回 independent=True，违背独立性的 fail-closed — src/claim_disagreement.py:
- `W3-BR-11` [w3_bridge] pipeline_gate 用 bool(cfg['enabled'])：字符串 'false'/'0' 反被当成开启 A4 对比 — src/claim_disagreement.py:
- `W3-BR-12` [w3_bridge] AnalysisReport.summary().high_risk 把 rejected/simulated 的高 severity 也计入，和 UI 的 high_risk 口径矛盾 — src/models.py:
- `W3-BR-13` [w3_bridge] apply_rule_reentry 采纳规则候选时，规则候选的默认 location='unknown' 会覆盖原 finding 的具体位置 — src/second_opinion_facts_bridge.py:
- `W3-BR-14` [w3_bridge] storage_sidecar._bbox_number 对超大整数调用 math.isfinite 抛 OverflowError，不是 SidecarError，evaluate_storage_shadow 直崩 — src/storage_sidecar.py:
- `W3-BR-15` [w3_bridge] storage_sidecar.load_sidecar 没捕获 UnicodeDecodeError：非 UTF-8 的坏 sidecar 逃出 SidecarError 契约 — src/storage_sidecar.py:
- `W3-BR-16` [w3_bridge] needs_human_review 被无条件计数为 hit，绕过 trigger_policy 先烧一次 Tier2 再进 Tier3；doc 说 Tier2 仅命中 trigger 口径 — src/selective_escalation.py:

## audit-model — 16 条

**写范围**：src/model_dispatcher_r880.py, src/model_roles.py

- `R896-MD-02` [model] bytes 图片一律写 .jpg 临时文件，PNG/WebP bytes 被标成 image/jpeg — src/model_dispatcher_r880.py:221-225, 522-524, 576-579
- `R896-MD-03` [model] 台账坏行不健壮：合法 JSON 非对象/非 UTF-8 让 read/verify/append 抛异常 — src/model_dispatcher_r880.py:659, 686-692, 700-704
- `R896-MD-04` [model] Dispatcher.describe() 含后端对象，JSON 序列化抛 TypeError — src/model_dispatcher_r880.py:994-1007
- `R896-MD-05` [model] 自定义后端返回残缺 dict 时 dispatch_vision 抛 KeyError，违背永不抛 — src/model_dispatcher_r880.py:860-892; 契约 16-17, 340-343
- `R896-MD-06` [model] 调度失败不回写 health、无短熔断：坏候选在整批任务里每次都被先撞 — src/model_dispatcher_r880.py:860-898, 812-820
- `R896-MD-07` [model] registry 的 last_health 被丢弃，构造出的后端全是 health='unknown'，健康排除/排序实际失效 — src/model_dispatcher_r880.py:1159, 1167, 1172, 812-820
- `R896-MD-08` [model] 单候选没有同后端重试/退避，429 或超时一次即 human_review；注释却说重试策略归调度器 — src/model_dispatcher_r880.py:131, 482-483, 860-898
- `R896-MD-09` [model] 缓存 client 被并发共享，每调在对象上改 max_tokens/reasoning_effort 导致串限 — src/model_dispatcher_r880.py:380, 492-518, 534-537, 803
- `R896-MD-10` [model] require_key=True 只作用于 registry 分支，include_llm_settings=True 会塞入无 key 的 settings 后端 — src/model_dispatcher_r880.py:1113-1128, 1150-1153
- `R896-MD-11` [model] 台账哈希链无密钥、无外部锚点：删尾/整链重算后 verify_ledger 仍报 ok — src/model_dispatcher_r880.py:157-160, 669, 696-714
- `R896-MD-12` [model] r883 仍存在：默认 ledger 在 QA 目录且未 gitignore，落 text_preview 与绝对路径；账本异常错误未擦 key — src/model_dispatcher_r880.py:121, 982, 985-989, 1006
- `R896-MD-13` [model] _is_local_url 用 host.startswith('127.')：127.evil.example 被判本机 -> backend_from_llm_settings 造 LocalBackend -> local_only 选中 — src/model_dispatcher_r880.py:1015-1020, 1063-1067, 808-810
- `R896-MR-02` [model] CallBudget.begin_call 不预留预估 token、无锁：并发/流水两次 begin 就能批过 120/100 — src/model_roles.py:1469-1505
- `R896-MR-03` [model] 失败回执里 per_call_token_cap_exceeded=True，但统计计数器不增加 — src/model_roles.py:1461-1463, 1524-1532
- `R896-MR-04` [model] 熔断没有冷却/半开：打开后只能手动 reset_circuit()；实现报告称有冷却 — src/model_roles.py:1421-1429, 1611-1617
- `R896-MR-05` [model] record_success/failure/timeout 不校验是否经过 begin_call，可 0 准入成功、同一准入回执两次 — src/model_roles.py:1509-1518, 1583-1587, 1595-1609

## audit-fusion — 13 条

**写范围**：src/bbox_fusion.py, src/tracking.py, src/twin.py

- `TW-03` [fusion] UTF-8 BOM 报告先按 utf-8 解码成功，json.loads 再拒绝，utf-8-sig 分支永远到不了 — src/twin.py:
- `TW-04` [fusion] 用 round(duration/dt) 取步数，实际仿真结束时刻可早于或晚于声明的 duration_s — src/twin.py:
- `TW-05` [fusion] 绕行被场地边界缩到 0.65m 后，对照表/twin.json 仍只标「偏移 1.30m」，实际偏移没有导出 — src/twin.py:
- `BF-01` [fusion] WBF count_norm 用簇内框数而非不同来源数；同一来源的重复框被当作跨来源一致性奖励 — src/bbox_fusion.py:
- `BF-02` [fusion] expand_boxes 裁剪到图像后不检查宽高，完全在画外的框会变成 x2<x1 的负宽/负高框 — src/bbox_fusion.py:
- `BF-03` [fusion] fuse_sources 对拼错的 method 不报错，静默落到 WBF，和 fuse() 的行为不一致 — src/bbox_fusion.py:
- `BF-04` [fusion] add_user_model 读写配置共用固定 .tmp 名且无锁，并发添加会丢失更新 — src/bbox_fusion.py:
- `BF-05` [fusion] 字符串 "false" 被 bool() 当 True：enabled/tested/count_norm 等开关反向生效 — src/bbox_fusion.py:
- `BF-06` [fusion] expand_boxes 接受 bbox 别名输入却只更新 xyxy，旧 bbox 值原样保留成过期坐标 — src/bbox_fusion.py:
- `TR-02` [fusion] PPE 区的 bbox 重叠被塞进 center_inside，使同区其他中心点规则（含 restricted_area_entry）被非中心重叠误触发 — src/tracking.py:
- `TR-03` [fusion] 全局 min_confidence 在 tracker/规则前先过滤，规则级低于全局的 min_confidence 永远不可达 — src/tracking.py:
- `TR-04` [fusion] 超范围时间戳的 OverflowError/OSError 没被 update 捕获，破坏『不可用返回 TrackingResult』约定 — src/tracking.py:
- `TR-05` [fusion] load_tracking_config 固定 utf-8 读文件，带 BOM 的合法配置直接 JSONDecodeError — src/tracking.py:

## audit-evidence — 12 条

**写范围**：src/fact_candidate_gateway.py, src/active_evidence.py, src/extended_hazard_policy.py, src/facts_v2_guard.py, src/facts_v2_rule_adapter.py

- `R896-EV-02` [evidence] 扩展危害 gate：候选里的 null 占位会压掉 context 已给的事实（setdefault 把 None 当已给） — :
- `R896-EV-03` [evidence] save_policy 直接 write_text 覆盖可编辑 policy 文件：崩溃/磁盘满/并发保存会留下截断的 JSON — :
- `R896-EV-05` [evidence] facts_v2_guard：confidence 用裸 float() 转换，NaN/Inf/越界值原样进入 normalized inventory，guard 仍 status=ok/accepted — :
- `R896-EV-06` [evidence] fact_candidate_gateway：主 guard 的 class_checks cell 不是 Mapping 时 _stub 抛 AttributeError，违背 fail-closed 且直接崩调用方 — :
- `R896-EV-07` [evidence] fact_candidate_gateway：未知或大小写不一致的 primary risk_type 会跳过语义依据/类别一致性检查，直接 rule_reentry_required — :
- `R896-EV-08` [evidence] fact_candidate_gateway._triage：human_triage 异常降级 fallback 完全忽略 max_items，队列可无上限膨胀 — :
- `R896-EV-10` [evidence] facts_v2_rule_adapter 无视 guard 的 conclusion_field_leak / needs_human_review：仍构建 patch 并调用 rule evaluator（与 gateway 的 D_BLOCKED 隔离不一致） — :
- `R896-EV-11` [evidence] active_evidence 的 token 预算重复计 prompt：charge_call(prompt_tokens) 之后又把 usage.total_tokens（已含 prompt）整笔加进来 — :
- `R896-EV-12` [evidence] active_evidence._call_with_timeout 超时后线程继续跑：daemon 线程不取消、晚到的 LLM 请求继续执行并随重试累积 — :
- `R896-EV-13` [evidence] active_evidence 的「每样本硬预算」只活在单次 run_active_evidence 内：同 sample 再调一次即重置，budget_key 只是标签 — :
- `R896-EV-14` [evidence] gateway 的语义依据门把「必要条件」当「充分条件」：ppe 只要 category=person，food 只要 category=food_drink，包装/鼓胀只要 category=container — :
- `R896-EV-15` [evidence] active_evidence.apply_rule_reentry 不校验 rule_id/risk_type/只升不降：任意 rule_authoritative=True 的 evaluator 都能把 finding 降级为 rejected/uncertain 或跨规则 — :

## audit-prefs — 12 条

**写范围**：src/preferences_r885.py, src/events.py, src/alert_escalation.py, src/incidents.py, src/risk_ledger.py, src/main.py

- `FB-10` [feedback] preferences 无 feedback_tuning_optin 默认项/白名单，update() 抛 KeyError，设置页无开关 — src/preferences_r885.py:67-81,357-363,344
- `PREFS-03` [prefs] 同一 track 的告警 resolved 后再触发：旧 alert 被覆盖丢失，_order 追加同 key → alerts 列表重复且与 summary 计数矛盾 — :
- `PREFS-04` [prefs] 默认告警通路没有升级/复诵：AlertEscalationManager 只在不可达的 replay orchestrator 里构造，tick 无人调用，状态纯内存 — :
- `PREFS-06` [prefs] preferences.update/set 的读-改-写无锁：并发保存会静默丢掉彼此字段 — :
- `PREFS-07` [prefs] 偏好校验对坏输入抛 ValueError/KeyError（非 PreferenceError），/api/preferences 只 catch PreferenceError → 用户输入变 500 — :
- `PREFS-08` [prefs] 事件 resolve 后还能再 confirm/reject：status 被改写但旧『处置记录』清不掉，详情页同时展示矛盾信息 — :
- `PREFS-09` [prefs] import_report/sync_reports 的 imported 计数把被复核保护跳过的行也算成导入成功 — :
- `PREFS-10` [prefs] IncidentService 与 RiskLedger 两套带 SQLite 的持久状态机全仓零生产调用（只在 tests），无 API/UI 入口 — :
- `PREFS-11` [prefs] RiskLedger 连接默认 check_same_thread=True 且 put 无锁无事务：换线程就崩，并发 put 会版本冲突 — :
- `PREFS-12` [prefs] review-queue 遇到合法 JSON 的非对象行（123、[]、null）直接 AttributeError，整条命令崩 — :
- `PREFS-13` [prefs] human_review gate 有两份实现：preferences 的 apply_human_review_gate / effective_debounce_frames 无生产调用，mainpath 另写一份 → 测试绿但生产走另一条 — :
- `PREFS-14` [prefs] model_policy 偏好没有任何消费者/UI 输入：文档称由调度层解释，实际全仓无人读 — :

## audit-w3-shadow — 12 条

**写范围**：src/risk_forecast.py, src/shadow_evidence_store.py, src/autonomous_risk_shadow.py

- `W3-SH-07` [w3_shadow] evaluate_forecast 对 0 报告不报错：逐类 Brier/ECE 变 NaN，risk_coverage=[]，CLI 仍 exit 0 并写非标准 JSON — :
- `W3-SH-08` [w3_shadow] 训练/评估保存的 thresholds 在 RiskForecaster.forecast 中完全没用：上线预测恒用 0.9/0.85 而评估 F1 用 thresholds — :
- `W3-SH-09` [w3_shadow] RiskForecaster.from_dict 不校验 weights 长度与 feature_names 一致，坏模型能加载，直到 forecast 才 ValueError matmul — :
- `W3-SH-10` [w3_shadow] 训练/评估把 labels 缺失的报告当『全正常』负样本，没有覆盖率告警或跳过 — :
- `W3-SH-11` [w3_shadow] shadow 证据的 source.gate_auto_confirm_allowed 取的是 gate 的 confirmed_emitted 不变量，名实不符 — :
- `W3-SH-12` [w3_shadow] 帧级 auto_candidate 分支不校验 gate_frame==rule_reentry_required，与 docstring『其余不一致状态 fail-closed』矛盾 — :
- `W3-SH-13` [w3_shadow] _lock 只是实例级 RLock，跨实例/进程无文件锁，并发追加会各自算同一个 next index（r883 仍存在） — :
- `W3-SH-14` [w3_shadow] orchestrator 导入失败时的降级哈希口径互相矛盾：append 用 sha(prev+record)，verify 用 sha(prev+{index,record})，所有条目必然验链失败 — :
- `W3-SH-15` [w3_shadow] verify_review_bindings 吞掉 audit 读取异常：损害触发后 ever_appended 变空，缺失 mirror 被当成 legacy 不再报错 — :
- `W3-SH-16` [w3_shadow] withdraw mirror 在必填字段校验前 continue，缺 event_id/review_id 的撤回记录不会被发现 — :
- `W3-SH-17` [w3_shadow] 模型阈值在训练集上按 F1 择优、无验证集/留出，之后又在测试集报告，指标有系统性乐观偏差 — :
- `W3-SH-18` [w3_shadow] 注释/demo 断言『混合阈值 ∪ 规则 confirmed 后 F1 不低于规则基线』不成立：并集可能只加 FP 从而降低 F1 — :

## audit-pipeline — 11 条

**写范围**：src/pipeline.py, src/mainpath_wiring_r884.py, src/mainpath_orchestrator_r788.py, src/risk_judge_mainpath.py, src/runtime.py

- `A-09` [agents] legacy 的 PPE 预检查被包在 tools 开关里：关工具就连 ppe_check 一起静默跳过 — :
- `PIPE-04` [pipeline] _temporal_fuse 把「2 个不同画面里出现 1 个」当「多数帧持续」加置信度，方向与去重降噪相反 — src/pipeline.py:770,794-831（794、819-822）
- `PIPE-05` [pipeline] AlertDebouncer 只按 camera 累计、不按 risk_type：跨风险一次性的 auto 候选也能凑成告警；触发记录只存当帧 risk_types — src/mainpath_wiring_r884.py; src/mainpath_orchestrator_r788.py:wiring 618-649（619、622、631-632、871-872）; orchestrator 212-21
- `PIPE-06` [pipeline] risk_judge_mainpath 对 auto_decision_allowed 不是 fail-closed：spill/packaging_damage 分支无视 False 仍 auto；0/None/'false' 被当允许 — src/risk_judge_mainpath.py:93,198,241-249,250-262
- `PIPE-07` [pipeline] 登记表更新后，池复用的 Pipeline 仍用 __init__ 时的 inventory_block 提示词（最长约 5 分钟陈旧） — src/pipeline.py; src/runtime.py; src/lab_memory.py:pipeline.py:88,322（对比 133）; runtime.py:168-176,108; lab_memo
- `PIPE-08` [pipeline] 关闭人审产生的 record_only 线索在重新打开人审后全部回流 /api/events/review-queue — src/mainpath_wiring_r884.py; src/human_review_loop.py; app/server.py:wiring 395-400,427-441; human_review_loop 56-59,177-206,208-
- `PIPE-09` [pipeline] _decision_counts 把 analysis_failed 同时计进 human_review_required，counts 合计大于 findings 数 — src/mainpath_wiring_r884.py:453-461（关联 851-854）
- `PIPE-10` [pipeline] _temporal_fuse 按 (risk_type, location, rule_id) 聚合，同帧同类型同位置多实例被并成 1 条（r883 P3-3） — src/pipeline.py:749-761（752、757-758）
- `PIPE-11` [pipeline] rule_counts / ppe_zoom_hits / goggles_veto 只在 self 上累加，不重置不落报告（r883 P3-2） — src/pipeline.py:400-405,487,508
- `PIPE-12` [pipeline] _save_report 的 JSON/MD 直接 write_text 非原子（r883 P3-14） — src/pipeline.py:862-868
- `PREFS-05` [prefs] 排队等同项目并发名额时仍占着全局许可 → 其他项目被『全局并发上限』假超时 — :

## audit-review — 11 条

**写范围**：src/human_review_loop.py, src/autonomous_risk_orchestrator.py, src/second_opinion_review.py

- `ORCH-02` [review] evidence_reused 的 bool() 把字符串 "false" 当 True，连续风险帧永不累计、告警链静默失效 — src/autonomous_risk_orchestrator.py:
- `ORCH-03` [review] 同一 frame_id/同一 timestamp 的重放被计成连续两帧，单次观察可凑满 debounce 出告警候选 — src/autonomous_risk_orchestrator.py:
- `ORCH-04` [review] 损坏 ledger 头时 head_hash 返回全零 GENESIS 而 verify() 返回 None，外部锚点得到合法空账本假象 — src/autonomous_risk_orchestrator.py:
- `ORCH-05` [review] camera_id/track_id 用 :: 裸拼 key，跨相机轨道可碰撞共享 heat/debounce — src/autonomous_risk_orchestrator.py:
- `SO-02` [review] 独立性口径冲突：裸 True 可当独立验证，与文件顶部“必须显式 dict 声明”相反 — src/second_opinion_review.py:
- `SO-03` [review] 第二意见引擎无任何生产调用方/开关入口：默认关闭实际无处可开 — src/second_opinion_review.py:
- `HR-01` [review] 一次 undo 写入的 undo 行成为 latest，阻止对仍生效的先前复核继续 undo — src/human_review_loop.py:
- `HR-02` [review] auto_evolve=False 时 submit/resolve 仍关闭 shadow queue，undo 却被 if self.auto_evolve 跳过队列恢复 — src/human_review_loop.py:
- `R883-P2-6` [review] 「待复核」三套口径仍不一致（list_pending、/api/events queue_count、summary.pending_review） — src/human_review_loop.py:
- `R883-P3-11` [review] _next_ledger_index() 仍在锁外预测 review mirror 的 index 并写入 shadow queue，并发 review 会偏 — src/human_review_loop.py:
- `R883-P2-12` [review] 自动 case/草案写路径无锁非原子；并发复核或反馈可丢 case 或撞版本号 — src/human_review_loop.py:

## audit-rules — 11 条

**写范围**：src/risk_rules.py, src/risk_policy_profile.py

- `R896-RULES-03` [rules] OCR 已读到可读标签文本，label_precheck 说 missing 时仍 confirmed，OCR 反证被覆盖丢弃 — :
- `R896-RULES-04` [rules] 显式 distance_verified=False 被可信 source 覆盖，距离未验证仍确认 high — :
- `R896-RULES-05` [rules] 自相矛盾的事实被判 rejected（排除）而非 uncertain，踩自己声明的契约 — :
- `R896-RULES-06` [rules] 孤立预检升格只取 group[0]，同容器后续行丢失；与正常挂接路径结论不一致 — :
- `R896-RULES-07` [rules] RULE_CARDS 的触发/排除文案与实现及测试相反（实验服缺失豁免、仅护目镜缺失降级） — :
- `R896-RULES-08` [rules] 障碍物候选对象只查 id/kind/evidence，忽略 name/observation，通用 kind 时被直接 rejected — :
- `R896-RULES-09` [rules] arbitrate_findings 在默认主流程没有输入：perception 从不带 arbitration，双源裁决代码实际不执行 — :
- `R896-RULES-10` [rules] ppe_checks 与 ppe_precheck.people 同时出现时同一人被评估两次，重复 finding 且位置编号错 — :
- `R896-POLICY-03` [rules] 用户确认的 7 类风险口径 profile 没有产品入口，也不进入默认 pipeline：改了主分析完全不变 — :
- `R896-POLICY-04` [rules] save_policy / CLI --out 直接 write_text 非原子覆盖，崩溃可留下半截 profile，也没有覆盖保护 — :
- `R896-POLICY-05` [rules] 用户覆盖参数后 param_sources/default_assumption_notes 不更新，溯源仍称“default_assumption” — :

## audit-runtime — 11 条

**写范围**：src/job_runtime_r882.py, src/streaming.py

- `R896-RT-04` [runtime] _latencies deque 在锁外迭代 → RuntimeError，worker 线程可无声死亡 — src/job_runtime_r882.py:916,671-678,848,858,917-930
- `R896-RT-05` [runtime] max_frames 会先多取一帧：实时 iterator 到限后仍阻塞等下一帧 — src/job_runtime_r882.py:1218-1227
- `R896-RT-06` [runtime] FrameJob.from_any 的两元组 (t, path) 全部 frame_no=0，后续帧被当重复丢弃 — src/job_runtime_r882.py:141-154,1235-1264
- `R896-RT-07` [runtime] summary.dropped 只算 buffer，stop 清掉的 queue 丢帧不计入；对账缺 9 帧却显示 dropped=0 — src/job_runtime_r882.py:1324-1342,953-955
- `R896-RT-08` [runtime] 同一 JobRuntime 二次 run() 静默返回上一轮 frames，账目混在一起 — src/job_runtime_r882.py:1198-1210,750-777
- `R896-RT-09` [runtime] 连续流内存无界：_emitted、_result_times、_seen 全量保留 — src/job_runtime_r882.py:330,444,1080-1082,1274,1285,1321,1349
- `R896-RT-10` [runtime] on_progress 里调 stop() → close() join 当前线程抛 RuntimeError，被吞掉 — src/job_runtime_r882.py:955-963,1104-1116,853-857,1306-1309
- `R896-RT-11` [runtime] on_progress 可在多个 worker 线程并发调用，回调无串行化；快照可乱序 — src/job_runtime_r882.py:1282,1299-1309,853-857
- `R896-ST-02` [runtime] event_sink 队列 queue.Queue() 无上限：sink 慢时内存无界增长，仅有深度统计 — src/streaming.py:401,1021-1023,1067,505-519
- `R896-ST-03` [runtime] 异步慢任务乱序到达时，去重事件的 last_seen_at 可倒退 — src/streaming.py:996,1000-1004,877-897,963-968
- `R896-ST-04` [runtime] 源 URL 打不开时把含 user:password@ 的 RTSP URL 原样写入 source_error/degradations，stats() 可读 — src/streaming.py:534-538,601-603,1048-1050,1072

## audit-llm — 9 条

**写范围**：src/llm.py, src/dispatcher_llm_r884.py, src/prompt_templates.py

- `LLM-05` [llm] complete_json / 多图直连不擦除异常中的密钥，且 llm.py 错文仍原样回显 — src/dispatcher_llm_r884.py:
- `LLM-06` [llm] 跨源 302 重定向仍把 x-api-key / Authorization 转发给新 host — src/llm.py:
- `LLM-07` [llm] 失败/解析失败尝试的 token usage 丢失，花费只记成功的那次 — src/dispatcher_llm_r884.py:
- `LLM-08` [llm] build_vision_llm(settings=...) 只看传入 settings 选协议，构造时却重读全局配置 — src/llm.py:
- `LLM-09` [llm] 显式 Anthropic 覆盖/位置参数仍走错协议地址 — src/llm.py:
- `LLM-10` [llm] get_llm 的 dispatcher 构造异常直接回 Mock，注释承诺的旧直连兜底未执行 — src/llm.py:
- `PT-02` [llm] 容错读取跳过坏条目，下一次任意保存会把它从磁盘静默删除 — src/prompt_templates.py:
- `PT-03` [llm] 模板写入锁仅进程内 RLock，跨进程读改写会丢更新 — src/prompt_templates.py:
- `PT-04` [llm] 用户模板保存/复制后永远不进入分析流水线，模板库是孤岛 — src/prompt_templates.py:

## audit-w3-lab — 9 条

**写范围**：src/chemical_phase.py, src/ppe_zoom.py, src/risk_registry.py, src/knowledge_base.py, src/ppe_exemption_policy.py, src/prelabel_clean.py

- `W3-LAB-11` [w3_lab] merge_frame_states 只按 phase 聚合：同帧两个 Homo 容器被并成一个，frames_seen=2 但 source_images 只有 1 个 — src/chemical_phase.py:
- `W3-LAB-12` [w3_lab] KnowledgeBase.ensure_built 只监控 6 个来源中的 3 个，规则/dev 标注/视觉模型更新后继续读旧库 — src/knowledge_base.py:
- `W3-LAB-13` [w3_lab] ppe_zoom 模块文档写「默认 true」，enabled() 实际默认关闭：操作者放任配置时头部复核根本不跑 — src/ppe_zoom.py:
- `W3-LAB-14` [w3_lab] chemical_phase 的 available 只看权重文件是否存在；加载/推理错误被吞成 []，报告仍写 chemical_phase_recognition=true — src/chemical_phase.py:
- `W3-LAB-15` [w3_lab] PPE 豁免函数接受 policy 参数但从不读取：传入自定义 policy 或改 JSON 都不影响豁免行为 — src/ppe_exemption_policy.py:
- `W3-LAB-16` [w3_lab] visual_risk_types 对空列表/全非法配置静默回退到全部 7 个视觉类型：想关掉反而全开 — src/risk_registry.py:
- `W3-LAB-17` [w3_lab] 跟踪事件「进入限制区域/区域停留」被统一映射成 spill_or_obstruction，用户看到的风险名会是「洒漏或通道阻塞」 — src/risk_registry.py:
- `W3-LAB-18` [w3_lab] 头部裁剪图落在共享固定临时目录且从不清理：人脸图长期残留、同名 stem 互相覆盖 — src/ppe_zoom.py:
- `W3-LAB-19` [w3_lab] prelabel_clean 只对 person 放宽，不按文档放宽 lab coat；满框白大褂仍被 0.55 面积上限丢掉 — src/prelabel_clean.py:

## audit-feedback — 7 条

**写范围**：src/feedback_tuning_r891.py, src/self_evolution.py

- `FB-04` [feedback] 时间戳字符串混用两种格式，「最新复核优先」会选错（旧 reject 压过新 confirm） — src/feedback_tuning_r891.py:1112（另 863）
- `FB-05` [feedback] cases 加载只读 correct_risk_type，多标签 correct_risk_types 被丢弃 — src/feedback_tuning_r891.py:753-768；对照 257-292
- `FB-06` [feedback] record_review_case 把原始 events 行当成已解析 finding，复核案例丢失 original_status/confidence/input_path/original_findings — src/self_evolution.py:252-253,288-298; src/human_review_loop.py:378-380,536-538
- `FB-07` [feedback] CLI 无子命令直接 AttributeError（Namespace 无 prefs） — src/feedback_tuning_r891.py:2154-2162
- `FB-08` [feedback] withdraw_review_feedback 未加 _locked，undo 与 promote 可交错 — src/self_evolution.py:411-424（对比 317,357,427）
- `FB-11` [feedback] LLM 产出的 proposed_rules 未做字段校验就入库；keywords 类型不对让规则检索 AttributeError — src/self_evolution.py:594-606,791-795,1163-1179; src/tools.py:64-66
- `FB-12` [feedback] 正常否定句（未修改系统提示）被注入检测误报，一次命中就永久阻断整次 AI 草案、无隔离恢复 — src/feedback_tuning_r891.py:1221-1227,1801-1821

## audit-profiles — 7 条

**写范围**：src/model_gateway.py, src/model_profiles_r888.py

- `R896-PF-04` [profiles] 仅补写默认端口 :443 被误判为换源站：旧 Key 被清空并停用，.bak 中旧 Key 也被抹掉 — src/model_profiles_r888.py:166-175, 962, 982-986, 1029-1030, 1044-1046
- `R896-PF-05` [profiles] 首次迁移失败也写空档案文件，修好旧配置后永不自动重试 — src/model_profiles_r888.py:686-690, 699-720
- `R896-PF-06` [profiles] 统筹调度 AI / orchestrator 用途只存不用，全生产代码无消费者（UI 已明示暂无消费端） — src/model_profiles_r888.py:5-7, 59；ui/index.html:1404；src/feedback_tuning_r891.py:1773-
- `R896-PF-07` [profiles] add_user_model(registry=[...]) 不修改调用方列表也不落盘，返回成功却静默丢注册 — src/model_gateway.py:216-225, 796-816
- `R896-PF-08` [profiles] check_health 只擦 detail，恶意 /models 把 Key 回显成模型 id 时进入 endpoint_models / last_health — src/model_gateway.py:347-357, 440-452
- `R896-PF-09` [profiles] r883 仍存在：save_registry 固定 .tmp 且无锁；并发 add_user_model 丢注册/报 PermissionError — src/model_gateway.py:189-199, 796-815
- `R896-PF-10` [profiles] r883 仍存在：_models_url 不处理 query/fragment，带参数 baseURL 拼出错误健康检查 URL — src/model_gateway.py:255-275

## audit-w3-exp — 7 条

**写范围**：src/experience_eval.py, src/experience_dataset.py, src/evolution_v2.py, src/experiment_fewshot.py

- `W3-EXP-06` [w3_exp] record_correction 不更新 manifest.json：每次纠错后 manifest 的 sha256/条数/built_at 全部过期，summary() 仍显示旧数据 — :
- `W3-EXP-07` [w3_exp] stratified_limit 不保证数量：--limit 1~5 实际返回 6 条，limit=16/20 返回 15/19 条 — :
- `W3-EXP-08` [w3_exp] experience_eval.render_markdown 写死「分母恒为 43」「全部 6 类」「43 张图里多对 2 张」：--limit 报告的分母和统计说明是错的 — :
- `W3-EXP-09` [w3_exp] evolution_v2._macro_f1 把 RISK_TYPES 写死成 5 类（漏掉白名单里的 packaging_damage/container_bulging）且不排除失败报告：与 evaluate_run 的 Macro-F1 口径不同 — :
- `W3-EXP-10` [w3_exp] few-shot 的配对 bootstrap 先丢掉所有失败行再算 CI/verdict，和表格 accuracy（失败算错）不是同一个统计量 — :
- `W3-EXP-11` [w3_exp] experience_eval._verdict 的显著性闸门只看 accuracy CI：McNemar 显著仍写「噪声内」，且漏报恶化在 CI 跨 0 时根本走不到安全优先分支 — :
- `W3-EXP-12` [w3_exp] build_correction_records 文档承诺的 image_available 字段从未输出，纠错集也没有图片路径，下游无法筛掉无图旧记录 — :

## audit-agents — 3 条

**写范围**：src/agents.py, src/risk_policy_gate.py

- `A-08` [agents] 障碍物不确定占位只写进 facts 不写进 result，后续任意补漏合并即丢失 — :
- `A-10` [agents] risk_policy_gate --show-policy-hash 只声明未实现，单独使用还报缺 --candidate-json — :
- `A-11` [agents] 主动关闭 analysis LLM 被 legacy 报告成“模型调用失败”，制造假故障审计 — :
