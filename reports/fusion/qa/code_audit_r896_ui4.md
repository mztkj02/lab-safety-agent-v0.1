# code_audit_r896_ui4 — ui/index.html 4576–6098（r892 函数族）

- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 审查员：audit-ui-4（独立只读）
- 快照：`ui/index.html` 共 **6098 行**，sha256 `67B1D5D27F3E6A63B8DB3F829C3599B0AF0DA1E0D8DC06F73B1E690A3C485ED2`，mtime 2026-12-21 20:42:24 +08:00
- 覆盖：**4576–6098 连续 1523 行，逐行通读**（6 段：4576-4835 / 4836-5115 / 5116-5415 / 5416-5715 / 5716-6015 / 6016-6098）
- 方式：只读静态审查；未联网、未开浏览器、未跑 pytest、未改任何应用代码、未读 .env/key、未 commit、未删数据。
- 产出：本 md + `code_audit_r896_ui4.json`（同目录）

## 0. 结论与计数

| 分组 | 条数 | P0 | P1 | P2 |
|---|---:|---:|---:|---:|
| 本轮新发现 | 16 | 0 | 3 | 13 |
| 既有审计在范围内仍存在（r894×6、r883×1） | 7 | 0 | 3 | 4 |
| **合计（去重前）** | **23** | **0** | **6** | **17** |

**最重 3 条（本轮新发现 P1）：**

1. **UI4-01（P1）**：`analysis_failed=true` 时结果页同时显示「分析已完成」与「分析未完成」，进度徽标为「已完成」——失败≠安全的主承诺被自相矛盾文案撕开（`ui/index.html:5604`、`2136`）。
2. **UI4-02（P1）**：视频结果把「有风险帧数」写进「需要复核」指标（`ui/index.html:5211` ↔ HTML 1065），视频又不入复核队列，数字没有队列含义。
3. **UI4-03（P1）**：三个轮询的 `catch` 都以丢弃 job 句柄结束（bench 置 null、video 置 null、stream 禁用 Stop 但保留旧对象）；后台线程继续跑，可重复发起付费评测/视频，stream 无法停止。

未发现新的 **P0 / XSS / Key 回显**：范围内动态 innerHTML 的字符串字段基本都经 `esc()`；`api_key` 只读服务端 mask（`p.api_key_masked`），没有明文。旧 `r883 P0-1`（GUI 不读 analysis_errors）已修；同根 `r883 P2-14` 仍在（UI4-23）。

## 1. 总表（全部 23 条）

| ID | 级别 | 类别 | 状态 | 标题 | 位置 | 信心 |
|---|---|---|---|---|---|---|
| UI4-01 | P1 | BUG | 本轮新发现 | analysis_failed 时仍显示「分析已完成」/状态「已完成」，与红色「分析未完成」并存 | `ui/index.html:5604（并 5601-5605、2136）` | 确认 |
| UI4-02 | P1 | BUG | 本轮新发现 | 视频结果把「有风险帧数」写进「需要复核」指标，口径错位 | `ui/index.html:5211（并 5203、1065）` | 确认 |
| UI4-03 | P1 | BUG | 本轮新发现 | 轮询一次失败就丢弃仍在运行的任务句柄：无法恢复/停止，可重复发起付费任务 | `ui/index.html:5036-5041、5177-5183、5323-5327（对照 app/server.py 5170-5262、5364-5384、5556-5643）` | 确认 |
| UI4-04 | P2 | BUG | 本轮新发现 | setInterval 轮询没有在途/代次保护，慢响应可把已完成界面回退或覆盖任务指针 | `ui/index.html:5006/5022、5176、5315（并 5310-5322）` | 疑点 |
| UI4-05 | P2 | BUG | 本轮新发现 | 编辑一个已停用的模型档案并保存，会静默重新启用它 | `ui/index.html:4677-4678（对照 src/model_profiles_r888.py:1019-1027、1084）` | 确认 |
| UI4-06 | P2 | BUG | 本轮新发现 | 编辑档案时把 protocol 选回「auto」保存不会生效（该选项是死控件） | `ui/index.html:4679-4680、4649（对照 app/server.py:4799、src/model_profiles_r888.py:988-1000）` | 确认 |
| UI4-07 | P2 | MISSING | 本轮新发现 | 「我的分析记录」固定只取 50 条且无分页/加载更多，却把返回条数写成「共 N 条」 | `ui/index.html:5335、5339（对照 app/server.py:5703-5721、src/report_pdf_r875.py:1401-1402）` | 确认 |
| UI4-08 | P2 | BUG | 本轮新发现 | 视频分析失败后，等待区仍停在「正在分析素材 / 分析结束后会自动显示结果」 | `ui/index.html:5142-5147、5177-5183（并 2123）` | 确认 |
| UI4-09 | P2 | BUG | 本轮新发现 | 离线演示的「下载 PDF」仍可点，但打开的是不存在的后端 API | `ui/index.html:5375-5379、2130（并 6044、2296）` | 确认 |
| UI4-10 | P2 | BUG | 本轮新发现 | 离线模式下面板 loader 的离线分支成了死代码：档案/评测/监控流/记录一直显示「正在读取…」 | `ui/index.html:3193-3198（并 4590、4871、5237、5332、2274-2278）` | 确认 |
| UI4-11 | P2 | DESIGN | 本轮新发现 | 点了「停止采集」后，进度标题变成「—」：没有处理 server 的 stopping 状态 | `ui/index.html:5301（对照 app/server.py:5669-5678）` | 确认 |
| UI4-12 | P2 | BUG | 本轮新发现 | refreshVersions 吞掉错误/不查 res.ok，失败时版本页把「未过闸门·不可晋升」当成事实显示 | `ui/index.html:5875-5886、5889-5899` | 确认 |
| UI4-13 | P2 | DESIGN | 本轮新发现 | 服务端 Markdown 下载失败时静默退化为前端简化版，用户不知道报告少了执行过程/工具证据 | `ui/index.html:6007-6028` | 确认 |
| UI4-14 | P2 | BUG | 本轮新发现 | 花费汇总失败被完全吞掉，顶栏花费药丸长期停留在旧值或「—」，15 秒轮询永不报错 | `ui/index.html:4852-4859（并 905、2278-2279）` | 确认 |
| UI4-15 | P2 | BUG | 本轮新发现 | 评测基准配置读取失败后仍可勾确认并开跑：modelsLoaded=false 被当作「可用」 | `ui/index.html:4887、4978-4980（并 4870-4875）` | 确认 |
| UI4-16 | P2 | BUG | 本轮新发现 | 「保存并测试连接」分支把保存警告（含旧 Key 被清除/档案被停用）丢掉了 | `ui/index.html:4692-4699（并 4705-4712）` | 确认 |
| UI4-17 | P1 | DESIGN | 既有 · r894 UX-04 仍存在（非本轮新发现） | 从「分析记录」点打开后桌面端停在场景分析页首，看不到已打开的结果 | `ui/index.html:5362-5367（并 2070-2073、2091-2093）` | 确认 |
| UI4-18 | P1 | DESIGN | 既有 · r894 UX-05 仍存在（非本轮新发现；根因在 src/agents.py:1526） | mock 分析：「未降级·尝试 0 次」的思考块与时间线「模型调用失败，已回退为规则默认等级」互相矛盾 | `ui/index.html:5437-5441（对照 src/agents.py:1526-1526）` | 确认 |
| UI4-19 | P1 | DESIGN | 既有 · r894 UX-06 仍存在（非本轮新发现） | 「最终判定：需人工复核」与单条原始 guard「auto_decision_allowed 是 · needs_human_review 否」并排，未说明哪个生效 | `ui/index.html:5405-5431` | 确认 |
| UI4-20 | P2 | DESIGN | 既有 · r894 UX-07 仍存在（非本轮新发现） | 花费药丸把 0 和小钱显示成六位小数（本次 est. $0.000000） | `ui/index.html:4563-4567、4860-4866` | 确认 |
| UI4-21 | P2 | BUG | 既有 · r894 UX-08 仍存在（非本轮新发现） | 评测完成（done）后标题仍写「评测运行中」，只有小字进度加「（完成）」 | `ui/index.html:5004、5014-5028` | 确认 |
| UI4-22 | P2 | DESIGN | 既有 · r894 UX-09 仍存在（非本轮新发现） | 新档案表单：预设不填名称；校验红条「请填写名称。」出现在卡片顶部、离名称框很远且换预设后不消失 | `ui/index.html:4672-4676、4664-4671（并 HTML 1405、1411）` | 确认 |
| UI4-23 | P2 | BUG | 既有 · r883 P2-14 仍存在（非本轮新发现） | analyze 响应中的 event_error / markdown_warning 从未在 UI 显示：事件入库失败变成「成功报告」 | `ui/index.html:5512-5521、5586-5606（全文件无 event_error 字样；对照 app/server.py:3825-3836）` | 确认 |

## 2. 本轮新发现详情（16 条）

### UI4-01 · P1 · BUG · analysis_failed 时仍显示「分析已完成」/状态「已完成」，与红色「分析未完成」并存

- **位置**：`ui/index.html:5604（并 5601-5605、2136）`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
ui/index.html:5604  banner.innerHTML = `<div class="banner info" role="status">分析已完成，处理 ${data.frame_count || 1} 帧。<b>结果仍需人工复核。</b></div>` + conflictNote + errorsHtml + routeNote;
ui/index.html:2136  setStatus(data.mode === 'mock' ? '模拟结果' : '已完成',data.mode === 'mock' ? 'mock' : 'done');
ui/index.html:5515-5519  if (data.analysis_failed || data.summary?.analysis_failed) { return `<div class="banner err" role="alert"><b>分析未完成（…）</b>…`; }
（app/server.py 返回 payload["analysis_failed"]=true，由 src/mainpath_wiring_r884.py:903 设置；非 mock 失败时两份横幅同时进 DOM）
```

- **触发条件**：非 mock 的 /api/analyze 返回 analysis_failed=true 或 summary.analysis_failed=true：模型超时/429/解析失败/分析接线异常。
- **影响**：最需要谨慎的失败路径出现同屏自相矛盾：蓝色信息条说「分析已完成」、进度徽标说「已完成」，下方红条才说「分析未完成」。用户或值班人可能据此认为分析成功并接受空 findings，削弱「失败≠安全」的防误读设计。
- **修法**：renderReport 非 mock 分支先判 failed：analysis_failed 时不写「分析已完成」，改写入中性「已结束但无可靠结论」或只保留 errorsHtml；finishReport/setStatus 在 failed 时写「分析未完成/失败」而非「已完成」。
- **测试建议**：构造 analysis_failed=true 的非 mock 报告 fixture 调 renderReport；断言 DOM 不含「分析已完成」、#progress 不含「已完成」、#resultHeadline 为「分析未完成」。最好用模拟超时/429 跑一遍 /api/analyze → 页面断言。

### UI4-02 · P1 · BUG · 视频结果把「有风险帧数」写进「需要复核」指标，口径错位

- **位置**：`ui/index.html:5211（并 5203、1065）`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
ui/index.html:5211  $('mRisk').textContent = tl.length; $('mCalls').textContent = riskFrames;
ui/index.html:5203  const riskFrames = frames.filter(f => (f.risk_types || []).length).length;
ui/index.html:1065  <div class="metric">…<span>需要复核</span><b id="mCalls">—</b></div>
（图片报告在 5574 把同一 #mCalls 写成 reviewCount=进入复核队列的线索数；视频结果从不入队，也没有复核字段）
```

- **触发条件**：任意视频分析（含 mock）只要存在 risk_types 非空的帧；例如 8 个风险帧合并成 2 个事件时，「需要复核」显示 8。
- **影响**：把「风险帧数」当「需要复核数」展示，夸大了待人工处理的事项；更糟的是视频结果根本不进复核队列，这个数没有任何队列含义，与图片报告同一位置的数字不可比。
- **修法**：视频路径不要复用 #mCalls 的「需要复核」标签：改为把指标标签切到「风险帧」（可在 resultSummary 里按结果类型改 label），或置 '—'；如视频有 needs_human_review 字段才可计数，并说明是否已入队。
- **测试建议**：用 mock 视频 fixture（多帧同风险→合并一个事件）渲染；断言「需要复核」不会等于 frames 风险计数，或该位置显示 '—'/「风险帧」。

### UI4-03 · P1 · BUG · 轮询一次失败就丢弃仍在运行的任务句柄：无法恢复/停止，可重复发起付费任务

- **位置**：`ui/index.html:5036-5041、5177-5183、5323-5327（对照 app/server.py 5170-5262、5364-5384、5556-5643）`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
ui/index.html:5036-5040  } catch (err) { clearInterval(r892.bench.timer); r892.bench.timer = null; r892.bench.job = null; syncBenchStart(); $('benchMsg').innerHTML = `<span class="r892-badge err">${esc(err.message)}</span>`; }
ui/index.html:5177-5182  } catch (err) { clearInterval(r892.videoTimer); r892.videoTimer = null; r892.videoJob = null; … btn.disabled = false; … }
ui/index.html:5323-5326  } catch (err) { clearInterval(r892.stream.timer); r892.stream.timer = null; $('streamStartBtn').disabled = false; $('streamStopBtn').disabled = true; … }
（server 的后台线程不跟 HTTP 轮询绑定，继续跑；stream 的停止需要 job_id，而 catch 只保留旧 job 对象并把停止按钮禁用了）
```

- **触发条件**：任务运行中任意一次轮询抛错：网络瞬断、fetch 超时、服务重启/503、api() 把任何非 2xx 当 throw。
- **影响**：① benchmark：句柄置 null、开始按钮重新可用，真任务还在后台烧 token，用户重试即并发出两次付费评测；结果只能靠报告目录找回。② video：任务已无人跟踪，继续占 CPU/模型调用。③ stream：stop 按钮被禁用，采集/分析线程一直跑到 max_frames；再点「开始采集」又起一个，旧任务无法停止。
- **修法**：轮询 catch 不要清 job id：保留句柄，连续失败 N 次（如3次）后再提示，并提供「重试查询/仍在后台运行」；期间开始按钮保持禁用（或加二次确认）；stream 的停止按钮在未知状态仍可使用 job_id 发起 stop。后端最好补取消接口与同资源单活动任务约束。
- **测试建议**：mock fetch：第 1 次 GET job 成功 running，第 2 次 reject，第 3 次起成功 done → 断言轮询未终止且最终渲染结果。stream：poll 失败后断言 Stop 按钮仍可点、POST stop 带原 job_id；start 不处于可再次提交状态。

### UI4-04 · P2 · BUG · setInterval 轮询没有在途/代次保护，慢响应可把已完成界面回退或覆盖任务指针

- **位置**：`ui/index.html:5006/5022、5176、5315（并 5310-5322）`
- **状态**：本轮新发现　**信心**：疑点
- **证据原文**：

```
ui/index.html:5006  r892.bench.timer = setInterval(pollBenchJob, 1000);
ui/index.html:5022  const pt = $('benchProgressText'); if (pt) pt.textContent = `已跑 ${done} / ${total}…${job.status === 'done' ? '（完成）' : ''}`;
ui/index.html:5315  r892.stream.job = job; renderStreamJob(job);
ui/index.html:5176  renderVideoProgress(job);
（三个 poll 都是 async，setInterval 不等上次返回；stream 对每个响应无条件赋值 r892.stream.job）
```

- **触发条件**：某次 GET /jobs 延迟 >1s（服务忙/事件循环阻塞/代理慢），下一拍请求先返回终态 done，较旧的 running 响应随后到达。
- **影响**：benchmark：done 后进度文字被旧响应改回「已跑 x/y…」不再显示（完成）；video：完成后的进度卡被旧响应重画成「1FPS 视频分析进行中…」；stream：旧 running 响应把已 done 的 r892.stream.job 覆盖为 running，timer 已被 done 分支清掉，界面永久停在「分析中…」且停止按钮禁用；若用户已在 done 后开了新任务，旧响应还会把新 job_id 覆盖掉，新任务失联。
- **修法**：轮询串行化（await 后再 setTimeout 下一拍）或用 job_id+generation token：响应回来先确认 token 仍匹配、当前未到终态；终态后丢弃任何迟到响应。stream 无论（非）终态都应校验 data.job.job_id === 当前 job 的 id 再赋值。
- **测试建议**：用可手动 resolve 的 fetch 桩并发两次 poll：先 resolve(done) 再 resolve(running)，断言结果区仍为 done、按钮状态正确、r892.stream.job.job_id 未回退。

### UI4-05 · P2 · BUG · 编辑一个已停用的模型档案并保存，会静默重新启用它

- **位置**：`ui/index.html:4677-4678（对照 src/model_profiles_r888.py:1019-1027、1084）`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
ui/index.html:4677-4678  const tasks = { recognition: $('profileTaskRec').checked, risk: $('profileTaskRisk').checked, orchestrator: $('profileTaskOrch').checked };
  const body = { name, provider: …, base_url: …, model, tasks, enabled: (tasks.recognition || tasks.risk || tasks.orchestrator) };
（停用档案的 tasks 仍保留、编辑表单按 p.tasks 勾回 => enabled 必为 true；server update_profile 在 tasks_given 且任一 true 时也会把 cur_enabled 置 True）
```

- **触发条件**：某档案三项用途原本有勾选、已点「停用」→「编辑」→ 只改名称/模型 →「仅保存」或「保存并测试连接」。
- **影响**：用户以为只是改名，实际把已停用的付费模型重新放回调度候选：risk 用途会进入在线分析的调度候选顺序，recognition 用途可被模型评测选用，产生非预期调用/费用，且没有提示。
- **修法**：编辑时保留原 enabled：`enabled: editing ? (r892ProfileById(editing)?.enabled !== false) : anyTask`；更好是仅当 tasks 真的变化时才让 server 自动启用（server 端对照旧 tasks 再决定）。若保存会改变启用状态，在保存成功文案里明确提示。
- **测试建议**：建档案 tasks.risk=true → 停用（确认 enabled=false）→ 模拟编辑保存 body → 断言 PATCH 后 enabled 仍 false；新建档案三项全勾 + 保存仍 enabled=true。

### UI4-06 · P2 · BUG · 编辑档案时把 protocol 选回「auto」保存不会生效（该选项是死控件）

- **位置**：`ui/index.html:4679-4680、4649（对照 app/server.py:4799、src/model_profiles_r888.py:988-1000）`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
ui/index.html:4679-4680  const protocol = $('profileProtocol').value;
  if (protocol) body.protocol = protocol;
ui/index.html:4649  $('profileProtocol').value = p ? (p.protocol || '') : '';
（server PATCH 只在 body 带 protocol 且非 None 时才接受 openai/anthropic；前端 '' 直接不传，provider/base_url 未变时 server 不会重新推断，旧 protocol 保留）
```

- **触发条件**：编辑已有档案（protocol 已落为 openai 或 anthropic）→ protocol 下拉选「auto（按 provider/地址推断）」→ 保存。
- **影响**：界面认为用户已选自动推断，重新打开该档案仍显示原 protocol；用户反复尝试也无法清除显式协议，如果 base_url 需要按 auto 推断成另一种协议，会一直用错协议。
- **修法**：让「auto」成为可表达的值：前端对空值发 `protocol: null` 或 `protocol:''`；server update_profile 把显式空值解释为重新推断并落盘（否则严格拒绝）。或编辑时干脆不提供 auto 选项。
- **测试建议**：PATCH 带 protocol=''（或 null）且 provider/base_url 不变 → GET 后 protocol 应等于 _infer_protocol(...)；下拉回显 auto。

### UI4-07 · P2 · MISSING · 「我的分析记录」固定只取 50 条且无分页/加载更多，却把返回条数写成「共 N 条」

- **位置**：`ui/index.html:5335、5339（对照 app/server.py:5703-5721、src/report_pdf_r875.py:1401-1402）`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
ui/index.html:5335  const data = await api('/api/analysis_records?limit=50');
ui/index.html:5339  $('recordsMsg').textContent = `共 ${data.count ?? r892.records.length} 条`;
app/server.py:5721  return jsonify({"ok": True, "records": safe, "count": len(safe)})
（list_analysis_records 先 records[:limit]，server count=len(safe)，不存在 total；也没有 offset 参数）
```

- **触发条件**：reports/sessions 下被索引的 *_report.json 超过 50 份（持续使用后必然达到）。
- **影响**：第 51 条及更早记录永久不可见且用户被「共 50 条」告知这就是全部；想找旧报告只能去磁盘翻目录。
- **修法**：server 返回 total（截断前计数）并支持 offset/limit（或 cursor）；UI 显示「共 total 条，已显示前 50」+「加载更多」。至少把显示文案改为「最近 50 条」并在满 50 时提示可能还有更多。
- **测试建议**：造 51 条记录 → /api/analysis_records 应返回 total=51 / has_more=true；浏览器加载更多后能看到第 51 条。

### UI4-08 · P2 · BUG · 视频分析失败后，等待区仍停在「正在分析素材 / 分析结束后会自动显示结果」

- **位置**：`ui/index.html:5142-5147、5177-5183（并 2123）`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
ui/index.html:2123  setWaiting('正在分析素材','分析结束后会自动显示结果');
ui/index.html:5142-5146  } catch (err) { $('videoBox').hidden = false; $('videoBox').innerHTML = `<div class="banner err" role="alert">视频分析失败：…`; setStatus('分析失败', 'failed'); lockInput(false); … }
ui/index.html:5177-5183  （pollVideoJob 的 error/异常分支同样只改 videoBox/status，无 $('waiting') 处理）
（对照图片分析 finally：4535-4538 在无 report 时会 setWaiting('还没有生成结果','请看上方红框…')）
```

- **触发条件**：视频 job 返回 status=error（编解码失败/模型错误）或 pollVideoJob 抛错。
- **影响**：红色失败横幅下方仍是大号「正在分析素材」等待动画与「分析结束后会自动显示结果」，两套状态相反；用户会继续等，或以为它还会自己恢复。
- **修法**：视频失败分支里 `$('waiting').hidden=true` 或调用 setWaiting('视频分析失败','请查看上方原因后重试')，并清掉结果区残留；与图片失败分支行为一致。
- **测试建议**：用 mock job status=error 触发 pollVideoJob；断言 #waiting 不再显示「正在分析素材」。

### UI4-09 · P2 · BUG · 离线演示的「下载 PDF」仍可点，但打开的是不存在的后端 API

- **位置**：`ui/index.html:5375-5379、2130（并 6044、2296）`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
ui/index.html:2130  for(const id of ['dlMd','dlJson','twinBtn','fbBtn','dlPdf']) $(id).disabled=false;
ui/index.html:5375-5379  function downloadCurrentPdf() { const rep = state.report || {}; const rid = rep.report_id || rep.sample_id || ''; if (!rid) {...} openRecordPdf(rid); }
ui/index.html:6044  report_id: 'offline_demo_' + Date.now(),
（离线时 dlPdf 被 finishReport/demo 流程启用，downloadCurrentPdf 没有 state.live 判定；也没有 offline_demo_* 的 PDF 记录）
```

- **触发条件**：离线模式启动 → 点「运行分析」走 runOfflineDemo → 点报告页或结果页的「下载 PDF（一页纸）」。
- **影响**：按钮看起来可用，点后新开标签访问 /api/report/offline_demo_…/pdf：离线时页面没有后端，得到网络错误或 JSON 404；无页内提示，用户反复点击。
- **修法**：离线/无真实 report_id 时禁用或隐藏 dlPdf（finishReport 中 `$('dlPdf').disabled = !state.live || ...`），并给出「离线演示不生成 PDF」的可访问说明。
- **测试建议**：state.live=false runOfflineDemo 后断言 #dlPdf.disabled===true；下载 Markdown/JSON 的本地降级仍可用。

### UI4-10 · P2 · BUG · 离线模式下面板 loader 的离线分支成了死代码：档案/评测/监控流/记录一直显示「正在读取…」

- **位置**：`ui/index.html:3193-3198（并 4590、4871、5237、5332、2274-2278）`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
ui/index.html:3193-3198  if (tab.dataset.panel === 'settings' && state.live) { loadSettings(); loadAiOverview(); loadProfiles(); loadPreferences(); loadCostSummary(); }
  … if (tab.dataset.panel === 'benchmark' && state.live) initBenchmark();
  … if (tab.dataset.panel === 'stream' && state.live) initStreamPage();
  … if (tab.dataset.panel === 'records' && state.live) loadAnalysisRecords();
ui/index.html:4590  if (!state.live) { $('profilesList').innerHTML = '<p class="r892-empty">离线演示：连不上本机服务。</p>'; return; }
ui/index.html:5237  if (!state.live) { $('streamMsg').textContent = '离线演示：连不上本机服务。'; return; }
（boot 的 2274-2278 同样只在 state.live 时调用这些函数；离线时 4978 `modelsLoaded` 为 false、benchStart 初始 disabled 但 benchEstimate 永远「正在估算…」）
```

- **触发条件**：打开页面时后端不可达（state.live=false），再点「模型设置」「模型评测」「监控流」「分析记录」。
- **影响**：离线时 4 个面板的离线提示从未执行：档案区「正在读取模型档案…」、评测「正在估算费用与耗时…」、记录「正在读取分析记录…」永远转圈；监控流没有任何离线提示，其测试连接/抓帧/开始采集按钮仍可点，点了才报无法连接。
- **修法**：selectTab 不要用 state.live 门控这些 loader：让函数自己走 `if (!state.live) {离线提示; return;}`；或在 renderEnv(live=false) 里统一设离线占位并把 stream 按钮 bundle 禁用。
- **测试建议**：以 state.live=false 打开四个面板；断言出现「离线演示」文案、无「正在读取」残留、stream 的 probe/start 按钮 disabled。

### UI4-11 · P2 · DESIGN · 点了「停止采集」后，进度标题变成「—」：没有处理 server 的 stopping 状态

- **位置**：`ui/index.html:5301（对照 app/server.py:5669-5678）`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
app/server.py:5676-5677  if job.get("status") == "running": job["status"] = "stopping"
ui/index.html:5301  … : (job.status === 'running' ? (job.phase === 'capturing' ? '采集中…' : '分析中…') : (job.status === 'done' ? '采集分析完成' : (job.status === 'stopped' ? '已停止' : (job.status === 'error' ? '失败' : '—'))))
（stopping 落到最后一个 else，进度条标题渲染为 '—'；pollStreamJob 只在 done/error/stopped 才恢复按钮）
```

- **触发条件**：分析进行中（或采集阶段的抓帧尚未返回）点「停止采集」，server 将 status 置为 stopping，直到当前帧分析完或采集阶段结束。
- **影响**：用户明确点了停止，却看到标题从「分析中…」变成「—」、按钮仍灰，几秒到几十秒内无法判断请求有没有生效（提示文字说已请求停止，但进度区只显示破折号）。
- **修法**：renderStreamJob 增加 stopping 分支：显示「正在停止…（当前帧分析完/本轮采集结束后停止）」并渲染 progress；同时在 streamStop 后即时在进度区显示同一状态。
- **测试建议**：stub GET job 返回 status=stopping 后调 renderStreamJob；断言 #streamProgress 文本含「正在停止」而不是 '—'。

### UI4-12 · P2 · BUG · refreshVersions 吞掉错误/不查 res.ok，失败时版本页把「未过闸门·不可晋升」当成事实显示

- **位置**：`ui/index.html:5875-5886、5889-5899`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
ui/index.html:5878-5885  const res = await fetch('/api/versions'); const data = await res.json(); state.versions = data.versions || []; state.versionDetails = data.details || []; … renderVersions(); } catch (e) { /* ignore */ }
ui/index.html:5894  const d = byVersion.get(v) || {}; … const gate = versionGateLabel(d);
ui/index.html:5898-5899  if (d.can_promote) actions.push(…); else if (!d.withdrawn) actions.push('<span class="hint">不可晋升（未过闸门）</span>');
（boot 只设 state.versions（2251），versionDetails 在成功拉 /api/versions 前为 undefined；失败或 data.ok=false 时会用 {} 作 detail）
```

- **触发条件**：首次进入「版本」页时 /api/versions 网络失败/500，返回 {ok:false,error}（未查 res.ok 时仍把它当数据），或任何非 JSON 异常。
- **影响**：每个非当前版本显示「未评测 / 不可晋升（未过闸门）」，可晋升/回滚/撤回按钮全部消失；或 state.versions=[] 显示「暂无版本记录」。用户会以为策略没有可回退版本，与真实版本状态相反。
- **修法**：先检查 res.ok 与 data.ok；失败时保留上次 state 并显示「版本列表读取失败，重试」而不是用空 details 渲染判定；渲染前若 details 尚未加载成功，不要输出「不可晋升」这种闸门结论。
- **测试建议**：stub fetch('/api/versions') 返回 500 + {ok:false,error:'x'} → 断言出现失败提示，版本列表不显示「不可晋升（未过闸门）」、不显示「暂无版本记录」。

### UI4-13 · P2 · DESIGN · 服务端 Markdown 下载失败时静默退化为前端简化版，用户不知道报告少了执行过程/工具证据

- **位置**：`ui/index.html:6007-6028`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
ui/index.html:6007-6008  注释：Markdown 优先下载“服务端生成的那一份”：它含 Agent 执行过程、工具调用理由与跨帧时间维度；前端 buildMarkdown 只是简化版，两者内容曾经不一致。
ui/index.html:6012-6021  const res = await fetch(`/api/report/${encodeURIComponent(sampleId)}?${params.toString()}`); if (res.ok) { … return; } } catch (err) { /* 退回本地拼装 */ }
ui/index.html:6025-6027  if (kind === 'md') { content = buildMarkdown(state.report); … }
（路径/服务端 MD 缺失、500、网络失败都会静默走本地简化版）
```

- **触发条件**：/api/report/<sample>?format=md 返回非 2xx（如 .md 不存在 404、服务端生成失败）或网络异常时点「下载 Markdown 报告」。
- **影响**：下载成功但内容明显缩水（无 Agent 执行过程、工具调用理由、跨帧时间维度、登记表/传感器融合等），文件外观一样，用户无从发现；拿去当正式报告会有证据缺失。
- **修法**：捕获分支不要静默：页内提示「服务端 Markdown 不可用（原因），已下载简化版/是否继续由本地生成」；或失败时直接报错并提供重试。至少给下载完成的横幅写明来源。
- **测试建议**：stub fetch 返回 404 后点 dlMd；断言出现可见提示/告警，或未自动下载；正常 200 时仍下载服务端 blob。

### UI4-14 · P2 · BUG · 花费汇总失败被完全吞掉，顶栏花费药丸长期停留在旧值或「—」，15 秒轮询永不报错

- **位置**：`ui/index.html:4852-4859（并 905、2278-2279）`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
ui/index.html:4852-4859  async function loadCostSummary() { if (!state.live) return; try { const data = await api('/api/cost/summary'); r892.cost = data; renderCostPill(data); } catch (err) { /* 花费只是提示，失败不打断页面 */ } }
ui/index.html:905  <button … id="costPill" …>花费 est. —</button>
ui/index.html:2278-2279  clearInterval(r892.costTimer); r892.costTimer = setInterval(loadCostSummary, 15000);
```

- **触发条件**：/api/cost/summary 返回 500/网络失败（如台账损坏），页内其他功能仍可用。
- **影响**：花费药丸保持启动时的「花费 est. —」或上一次成功值；用户继续跑分析/评测却看不到新花费，也没有任何「花费读取失败」标识，无法把它与「最近没花钱」区分。
- **修法**：失败时把 pill 文本改为「花费未知（读取失败）」并加 title 指向原因/重试提示（不清掉旧值可加『上次更新 xx:xx』）；不要空 catch。
- **测试建议**：stub /api/cost/summary 返回 500 → 调 loadCostSummary → 断言 #costPill 含「读取失败/未知」；恢复后下一次轮询回到正常数字。

### UI4-15 · P2 · BUG · 评测基准配置读取失败后仍可勾确认并开跑：modelsLoaded=false 被当作「可用」

- **位置**：`ui/index.html:4887、4978-4980（并 4870-4875）`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
ui/index.html:4887  } catch (err) { $('benchMsg').textContent = '读取评测基准失败：' + err.message; }
ui/index.html:4978-4980  const selOk = !r892.bench.modelsLoaded || !!(selOpt && selOpt.selectable !== false);
  const usableOk = mockOn || !selOpt || selOpt.usable !== false;
  $('benchStart').disabled = !state.live || running || !okConfirm || !selOk || !usableOk;
（/api/benchmark/datasets 失败时 loaded=false、modelsLoaded=false、selOpt=null → selOk/usableOk 均 true；benchEstimate 仍停「正在估算费用与耗时…」）
```

- **触发条件**：首次进「模型评测」时 /api/benchmark/datasets 返回 500/网络失败；用户随后勾「我确认…」并点开始评测。
- **影响**：在模型选项、用途校验信息和费用估算都没加载成功时，仍能发起真实评测（默认 bbox56/n=16/workers=8 + 当前模型），扣费却不展示预估；并发/模型档案选择也被绕过，用户以为评测未加载完不会跑。
- **修法**：增加 bench.loadError 状态：datasets 未成功加载时始终 `benchStart.disabled=true`；syncBenchStart 的 selOk 改为 `r892.bench.modelsLoaded && ...`；失败后提供重试加载按钮。
- **测试建议**：stub /api/benchmark/datasets 500 → 勾 benchConfirm → 断言 #benchStart.disabled===true；成功后按钮才可能可用。

### UI4-16 · P2 · BUG · 「保存并测试连接」分支把保存警告（含旧 Key 被清除/档案被停用）丢掉了

- **位置**：`ui/index.html:4692-4699（并 4705-4712）`
- **状态**：本轮新发现　**信心**：确认
- **证据原文**：

```
ui/index.html:4693  const warns = (saved.warnings || []).length ? ` 提示：${saved.warnings.map(esc).join('；')}` : '';
ui/index.html:4694-4699  if (withTest) { $('profileFormTitle').textContent = …; await testProfileById(saved.id, true); }
  else { r892SetMsg('profilesMsg', `<div class="r892-infobox">已保存「…」。${warns}</div>`); closeProfileForm(); }
（withTest 分支完全没有使用 warns；testProfileById 会覆盖 #profilesMsg 的连接结果）
```

- **触发条件**：编辑档案把 base_url 换到新源站但未填新 Key（server 会清旧 Key、停用并回 warnings），或三项用途全不勾选保存，随后走「保存并测试连接」。
- **影响**：用户只看到「连接失败」，看不到「源站变化已清掉旧 Key 并停用」的关键警告，不知道 Key 已丢、档案被停用；其他 warning 也一并丢失。
- **修法**：withTest 分支先保留/展示 warns（可放在 #profilesMsg 顶部并在测试结果后追加），并在测试前提醒；不要用测试结果覆盖保存警告。
- **测试建议**：stub /api/profiles PATCH 返回 warnings 后点「保存并测试连接」；断言页面文本仍包含该 warning（如「旧 Key 已清除并停用」）。

## 3. 既有审计在范围内仍存在（7 条，非本轮新增，不重复计入新发现）

### UI4-17 · P1 · DESIGN · 从「分析记录」点打开后桌面端停在场景分析页首，看不到已打开的结果

- **来源**：既有 · r894 UX-04 仍存在（非本轮新发现）
- **位置**：`ui/index.html:5362-5367（并 2070-2073、2091-2093）`
- **信心**：确认
- **证据原文**：

```
ui/index.html:5366-5367  if (data.report && data.report.sample_id) { openReport(data.report); selectTab($('tab-result')); focusResult(); … }
ui/index.html:2091-2093  function focusResult(){ if(mobile.matches) $('results').scrollIntoView({block:'start'}); }
ui/index.html:2072  if (document.body.dataset.page !== page) window.scrollTo(0,0);
（reports/fusion/qa/UX_REAUDIT_r894.md UX-04 的 1440×900 实拍显示打开后停在与首页同哈希的页首）
```

- **触发条件**：桌面端（>760px）：分析记录 → 点某条「打开」。
- **影响**：点击「打开」后窗口滚回页首（场景分析欢迎区），真正的结果摘要在整屏引导下面；用户以为没反应，会重复点。r894 已有截图证据。
- **修法**：openAnalysisRecord 成功后，桌面端也滚动到 #resultSummary/#results 并设置焦点（focusResult 不要只在 mobile 时滚动）；把已打开记录的标题/摘要作为滚动目标。
- **测试建议**：1440×900 打开记录后 500ms 断言 #resultSummary 或 #results 在视口内（top<视口高）且焦点的可访问名称包含记录标题；用 UX-04 的流程做浏览器回归。

### UI4-18 · P1 · DESIGN · mock 分析：「未降级·尝试 0 次」的思考块与时间线「模型调用失败，已回退为规则默认等级」互相矛盾

- **来源**：既有 · r894 UX-05 仍存在（非本轮新发现；根因在 src/agents.py:1526）
- **位置**：`ui/index.html:5437-5441（对照 src/agents.py:1526-1526）`
- **信心**：确认
- **证据原文**：

```
ui/index.html:5438-5441  if (errors.length) { … } else { h += `<p class="r892-empty">本次没有 analysis_errors（…）。${r.fallback_used ? '但发生了模型降级 → ' : ''}</p>`; }
src/agents.py:1526  conflicts.append("风险分析 Agent 的模型调用失败，已回退为规则默认等级。")
（r894 UX-05 已用 24/25/26 三张截图指出现象；当前两段代码仍在，mock 时无 analysis_errors 但 conflicts 有失败文案）
```

- **触发条件**：未配置 Key 的 mock 分析（或规则回退）走 agents._ask_llm 返回 None 的路径。
- **影响**：同一份 mock 结果里「未降级·尝试 0 次」与「模型调用失败」并存，读者无法判断有没有调用、失败没失败、结论是否降级得来，直接损害透明页的可信度。
- **修法**：不要把 mock/策略未启用 LLM 复用「模型调用失败」文案；在 agents 层区分「未启用 LLM」与「真实调用异常」；思考块第 4 节最好同时汇总 conflicts 来源，说明 mock 不会调用真实模型。
- **测试建议**：mock 分析（无 Key）逐条断言：思考块不含「模型调用失败」与「尝试 0 次」同时出现；时间线与 traces 的 conflicts 文案为「演示：未调用真实模型」。

### UI4-19 · P1 · DESIGN · 「最终判定：需人工复核」与单条原始 guard「auto_decision_allowed 是 · needs_human_review 否」并排，未说明哪个生效

- **来源**：既有 · r894 UX-06 仍存在（非本轮新发现）
- **位置**：`ui/index.html:5405-5431`
- **信心**：确认
- **证据原文**：

```
ui/index.html:5409  if (d) h += `<p><b>最终判定：</b><span class="r892-badge …">${esc(r892DecisionLabel(d))}</span> …</p>`;
ui/index.html:5431  <dt>guard 判定</dt><dd>auto_decision_allowed <b>${f.auto_decision_allowed === true ? '是' : '否/未给'}</b> · needs_human_review ${f.needs_human_review ? '是' : '否'} · status ${esc(f.status || '—')}…
（该行无条件打印 finding 原始字段，没有按 data.decision / gate 是否覆盖来标灰或说明）
```

- **触发条件**：mock 或命中 coverage_gap / gate 覆盖的真实分析：最终决定是 human_review_required 而 finding.auto_decision_allowed=true。
- **影响**：同一张「模型思考」页给出相反指令：「都允许自动了为何还让我复核」；用户可能照原始的 auto_decision_allowed 放行，或对最终判定失去信任。
- **修法**：拆两栏并写明「闸门前原始 guard → 最终有效判决」；若 data.decision != auto_candidate，把该条 guard 标为「已被闸门覆盖，不生效」；首选 UI 直接用 effective decision 字段，不把原始只读值当结论。
- **测试建议**：用 r894 的 39_trace_risk 同构 fixture（decision=human_review_required，finding.auto_decision_allowed=true）渲染；断言页面有「已被最终判决覆盖」的显式说明，且不出现未标注的「auto_decision_allowed 是」。

### UI4-20 · P2 · DESIGN · 花费药丸把 0 和小钱显示成六位小数（本次 est. $0.000000）

- **来源**：既有 · r894 UX-07 仍存在（非本轮新发现）
- **位置**：`ui/index.html:4563-4567、4860-4866`
- **信心**：确认
- **证据原文**：

```
ui/index.html:4566  return '$' + (Math.abs(n) >= 0.01 ? n.toFixed(4) : n.toFixed(6));
ui/index.html:4863  let txt = `本次 est. ${r892Usd(ex.est_cost_usd)} · 累计 est. ${r892Usd(all.est_cost_usd)}`;
（r894 UX-07 截图里为 本次 est. $0.000000 · 累计 est. $0.000000）
```

- **触发条件**：花费为 0 或 < $0.01 的任意分析（截图全部样本都命中）。
- **影响**：顶栏小字像未格式化的调试输出，零花费和极小额都显示 6 个 0；还加长 pill，加剧 390px 顶栏挤压。
- **修法**：0 → `$0`；>0 且 <0.01 → `<$0.01`；其余 ≤4 位小数。
- **测试建议**：对 r892Usd(0)/r892Usd(0.00003)/r892Usd(0.0123) 做单测分别得到 `$0`/`<$0.01`/`$0.0123`。

### UI4-21 · P2 · BUG · 评测完成（done）后标题仍写「评测运行中」，只有小字进度加「（完成）」

- **来源**：既有 · r894 UX-08 仍存在（非本轮新发现）
- **位置**：`ui/index.html:5004、5014-5028`
- **信心**：确认
- **证据原文**：

```
ui/index.html:5004  … `<div class="r892-infobox">评测运行中：${esc(data.dataset)} · …<span id="benchProgressText">已跑 0 / ${n}…</span></div>`
ui/index.html:5022-5026  const pt = $('benchProgressText'); if (pt) pt.textContent = `已跑 ${done} / ${total}…${job.status === 'done' ? '（完成）' : ''}`;
  if (job.status === 'done') { … renderBenchResult(job.result || {}, job); … }
（done 分支从不更新 #benchProgress 的「评测运行中」标题，进度条也不停）
```

- **触发条件**：mock 或真实评测跑到 status=done。
- **影响**：结果卡显示完了，上方还写「评测运行中」；用户不敢走/怀疑没跑完，或重复点开始（按钮已重新可用）。
- **修法**：done 时把 #benchProgress 的标题重写为「评测已完成 · n=N · 用时 X 秒」（或整块换成完成态），停掉进度条动画；error 分支同样改写。
- **测试建议**：以 mock 跑 8 张评测完成后断言 #benchProgress 文本不含「运行中」且包含「完成」；再启动的按钮状态正确。

### UI4-22 · P2 · DESIGN · 新档案表单：预设不填名称；校验红条「请填写名称。」出现在卡片顶部、离名称框很远且换预设后不消失

- **来源**：既有 · r894 UX-09 仍存在（非本轮新发现）
- **位置**：`ui/index.html:4672-4676、4664-4671（并 HTML 1405、1411）`
- **信心**：确认
- **证据原文**：

```
ui/index.html:4675  if (!name) { r892SetMsg('profilesMsg', '<div class="banner err">请填写名称。</div>'); $('profileName').focus(); return; }
ui/index.html:4664-4670  function applyProfilePreset() { … $('profileProvider').value = …; $('profileBaseUrl').value = …; $('profileModel').value = …; $('profileProtocol').value = …; }  // 不设 profileName
HTML:1405  <div id="profilesMsg" aria-live="polite"></div>（在 profileFormWrap 之外、档案卡顶部）
```

- **触发条件**：点「＋ 添加模型」→ 选任一预设（如智谱 GLM）→ 直接点「仅保存」/「保存并测试连接」。
- **影响**：预设看似填好了，保存被拒「请填写名称」；红条在屏幕上方约 150px 处，还要回头找空字段；选了预设名称仍为空，红条也不会自动清。
- **修法**：预设同时给一个默认可改的名称（如 GLM-4V-Flash（智谱））；错误就近放在 #profileName 下并设置 aria-invalid/aria-describedby，输入或换预设时清除。
- **测试建议**：选预设后直接点保存 → 断言无「请填写名称」错误且 name 有默认值；清空名称触发校验 → 断言错误元素紧随 name 输入框、输入后消失。

### UI4-23 · P2 · BUG · analyze 响应中的 event_error / markdown_warning 从未在 UI 显示：事件入库失败变成「成功报告」

- **来源**：既有 · r883 P2-14 仍存在（非本轮新发现）
- **位置**：`ui/index.html:5512-5521、5586-5606（全文件无 event_error 字样；对照 app/server.py:3825-3836）`
- **信心**：确认
- **证据原文**：

```
app/server.py:3833-3836  try: event_store.import_report(payload, report_id=payload["report_id"]) except Exception as err: payload["event_error"] = f"事件入库失败：{err}"
app/server.py:3825-3827  … payload["markdown_warning"] = f"Markdown 重渲染失败：{type(err).__name__}"
ui/index.html（grep event_error / markdown_warning = 0 命中）；renderReport 只读 analysis_errors、不读这两个字段。
```

- **触发条件**：/api/analyze 已生成报告、但 event_store.import_report（SQLite 锁/磁盘抖动等）或 Markdown 重渲染抛错——响应 event_error 非空。
- **影响**：页面照常显示「分析已完成」且无异常；但这条风险没有进事件库/值班复核队列，别人在队列里看不到，重启前不会自愈。用户以为已经有人接手。
- **修法**：在 renderReport 的横幅/警示区读取并展示 data.event_error 与 data.markdown_warning（esc），并给「重试入库」或明确提示去找原始报告；服务端也可在出错时重试一次。
- **测试建议**：用 fixture 给 /api/analyze 响应加 event_error='事件入库失败：x'，断言结果页出现醒目告警且不显示「已入库」；再验证 /api/events 未新增时 UI 的待复核数字不被误认为成功。

## 4. 已读行号范围、对照与未覆盖

- **逐行通读（我的范围）**：`ui/index.html:4576–6098` 连续 1523 行。分段：4576-4835（profiles/prefs/accuracy/cost）、4836-5115（accuracy render/cost/benchmark/video helpers）、5116-5415（video result/stream/records/thinking）、5416-5715（report/thinking end/render）、5716-6015（risk/report build/feedback/versions/download）、6016-6098（download/offline demo/boot 调用）。没有跳过行。
- **为核对接口/字段而读的上下文（未计入 1523，也不作为主范围）**：`ui/index.html` 1048-1177（指标标签/档案/偏好 markup）、1280-1519（benchmark/stream/records/settings/report markup）、1980-2319（api/esc/clearReport/beginAnalysis/finishReport/openReport/focusResult/boot）、3160-3229（selectTab 接线）、4500-4577（runAnalysis 视频入口、r892 状态）；`app/server.py` 4410-4469、4640-4740、4745-5300、5344-5783；`src/model_profiles_r888.py` 910-1059；`src/report_pdf_r875.py` 690-710、1276-1490；`src/stream_ingest_r876.py` 295-349；`src/agents.py` 1526；`src/preferences_r885.py`（校验范围 grep）；`src/accuracy_estimator_r890.py`（optin 字段 grep）；前序审计 `UX_REAUDIT_r894.md`、`AUDIT_CODE_r883.md`、`AUDIT_SECURITY_r883.md`。
- **未覆盖/局限**：① `ui/index.html` 1–4575 的逐行审查属于其他审查员，仅按调用点抽查；② `app/server.py` 其余段与其他 `src` 模块未逐行审（仅核对调用点/字段）；③ 没起服务、没开浏览器、没跑真实视频/监控流/评测/PDF，没做 HTTP 动态复现 —— 全部是静态证据；④ 按 21:57 改向，没有评估准确率分数；⑤ 没验证真实 RTSP、真实付费模型、Edge headless PDF 运行结果。
- **已排除（不计为新问题）**：① 视频/监控流结果不进「分析记录」是 r892 §8 的已知边界（r894 §1.1 已列）；② `r883 P0-1`（GUI 不读 analysis_errors）已修，本轮确认 `analysisErrorsHtml`/`renderThinking` 已读；③ 纯风格、文案重复度（r894 UX-13/14 类）未计入；④ 旧 `r883 P2-14` 未修，列入 UI4-23。
- **方法声明**：`确认` = 当前代码路径/字段/状态机可一一对上（部分有既有审计截图旁证）；`疑点` = 需要特定时序条件（目前只有 UI4-04：慢响应并发轮询）。`本轮新发现` 仅表示 audit-ui-4 首次提出，不保证其他 agent 未报同题；最终由 lead 去重。
- **与旧审计字段的一致性**：`r883` 指 `reports/fusion/qa/AUDIT_CODE_r883.md` / `AUDIT_SECURITY_r883.md`；`r894` 指 `reports/fusion/qa/UX_REAUDIT_r894.md`。范围内没有其他可直接确认「r883 仍存在」的条目（P0-1 已修，P2-14 在上）。

## 5. 给 lead 的 1–2 行可接活清单

1. **先修 UI4-01/02/03（P1）**：analysis_failed 统一失败态；视频 #mCalls 不要复用「需要复核」；轮询 catch 不要丢 job 句柄/保留 Stop。均有明确测试建议，可准确定位到行。
2. **接线/状态机 P2**：UI4-05/06（profiles 启用/自动协议）、UI4-07（记录分页 total）、UI4-10（离线 loader 门控）、UI4-12（versions 吞错）、UI4-15（评测加载失败仍可开跑）；另可接 r894 仍存在的 UX-04（记录打开滚动）与 UX-06（guard 与最终判定冲突）。
