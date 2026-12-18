# GUI mobile overflow 复跑（最新 UI，1218noon）

- 时间：2026-12-18 14:44（Asia/Shanghai）
- 分支：`1218noon`；项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 被测页面：`ui/index.html`（LastWriteTime 2026-12-18 13:50:56，length 94133，SHA256 `954BC8B9CB928518C732108A49239544603B14F4F77FB9805F7FD93E0894185B`）
- HEAD：`b46981631d9bc5ffb18841301a03fbfcc24855f7`（`b469816`，1218noon）。复跑发生在该提交生成前数秒，但当前 `git diff HEAD -- ui/index.html` 为空、文件 SHA256 与 HEAD 内 `ui/index.html` 一致；`b469816` 只新增了本报告，未改 UI 或脚本。
- 方式：只读运行 `scripts/gui_mobile_smoke.mjs`；脚本自启无头 Edge + CDP，`Emulation.setDeviceMetricsOverride` 设为 **390x844**（deviceScaleFactor=1, mobile=true），reload 后 `Runtime.evaluate` 采样。
- 脚本是否修改：**否**（路径/端口均正常，第一次运行即 exit 0；未改 UI、未改脚本）。
- 是否跑 API/全量 pytest：**否**。

## 结果（原始输出）

```
{"iw":390,"innerHeight":844,"sw":390,"bsw":390,"over":[],"inner":[]}
```

| 指标 | 值 | 判定 |
| --- | --- | --- |
| `innerWidth` (`iw`) | 390 | — |
| `innerHeight` | 844 | — |
| `document.documentElement.scrollWidth` (`sw`) | 390 | = innerWidth，无横向溢出 |
| `document.body.scrollWidth` (`bsw`) | 390 | = innerWidth，无横向溢出 |
| 超出视口元素 `over` | `[]` | 无元素 `getBoundingClientRect().right > innerWidth + 1` |
| 自身横向溢出元素 `inner` | `[]` | 无元素 `scrollWidth > clientWidth + 1` |

## 结论

**最新 UI 在 390x844 手机视口下无横向溢出**：文档与 body 的 scrollWidth 均为 390，与 innerWidth 390 一致，`over` 与 `inner` 两个检查列表均为空。

## 复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
& 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe' scripts/gui_mobile_smoke.mjs
```

说明：脚本硬编码本机 Edge 路径 `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`，CDP 端口 9333；本次两者可用，未做任何修复。此结果仅覆盖 390x844 单视口、file:// 加载的 `ui/index.html`。

## 与 swarm-gui-regression 的协作回执（2026-12-18 14:46，Asia/Shanghai）

- 已直接向 `swarm-gui-regression` 发送上述 390x844 CDP 结果（脚本/方式、原始输出、SHA256/时间/HEAD），并询问其 GUI 回归 review 是否存在 UI 相关阻塞（尤其移动端/横向溢出）。
- 对方先要求核对细节，我已回执确认：`HEAD=b469816` 与 `ui/index.html` SHA256 均吻合；并说明我的探针只覆盖 390x844 `Page.reload` 后**默认初始状态**的横向溢出，未做 AX 树或文件选择/MIME 状态验证。
- 对方回执（原文要点）：**"我的 GUI 回归审查没有 UI 相关阻塞，也没有移动端/横向溢出问题——与你的 CDP 结果一致"**，并明确 **"no UI blocker"**；会把本次原始输出写入 `reports/fusion/swarm_gui_review.md` 的"与 swarm-mobile-cdp 对照"一节。
- 对方另外说明其独立无头 Edge 行为/AX 探针结论（由对方执行，本代理未独立复测）：change 后 `input.files` 被清空但 `state.file` 保留、FormData 仍带原文件；无效类型/超限会 reset 并显示 alert；busy 与 aria-busy 清理正常。唯一问题是 `#resultBanner` 外层 `aria-live=polite` 与内层 `role=alert/status` 嵌套（AX 树实测 live=polite 包 live=assertive/polite）；另有 MIME/后缀不一致等低优先项。对方判定这些**非功能性/非移动端阻塞**。
- 我的确认：这些发现与我的 390x844 默认状态 CDP 数字**不冲突**；我的 `over=[]`/`inner=[]` 不能外推到 banner 可见等其它状态，但也不反驳对方。双方结论一致：**无 UI 相关阻塞，390px 默认状态无横向溢出**。我的范围仍限于 390x844 单视口、file:// 加载的 `ui/index.html` 初始加载状态。
- 2026-12-18 14:47 后续：对方报告 `reports/fusion/swarm_gui_review.md` 写好后，已按约定**仅在该文件末尾追加**“mobile-cdp 回执”小节（确认引用准确、同意 no UI blocker、注明默认状态边界；未改其正文或任何源码/测试）。
