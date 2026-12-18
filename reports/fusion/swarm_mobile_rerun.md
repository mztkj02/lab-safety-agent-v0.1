# GUI mobile overflow 复跑（最新 UI，1218noon）

- 时间：2026-12-18 14:44（Asia/Shanghai）
- 分支：`1218noon`；项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 被测页面：`ui/index.html`（LastWriteTime 2026-12-18 13:50:56，length 94133）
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
