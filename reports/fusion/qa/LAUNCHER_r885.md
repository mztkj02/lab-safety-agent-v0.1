# 启动器 QA 报告（r885）：LabScope.bat / 桌面快捷方式 / 最小 exe

- 日期：2026-12-21（Asia/Shanghai）
- 执行：`launcher-r885`
- 结论：**bat 成了；桌面快捷方式成了（真实桌面已建）；exe 也成了**（PyInstaller onefile 的**最小启动器**，不是把 app 打进去的整包）。
- 本文路径统一相对项目根；不写本机用户名/绝对桌面路径（沿用 r883 安全审计的脱敏口径）。
  机器可读结果与哈希：`reports/fusion/qa/launcher_r885_work/QA_RESULTS_r885.json`。

---

## 0. 结论速览

| 项 | 结果 | 实测 |
| --- | --- | --- |
| `LabScope.bat` 主路径（双击等价：自动端口 → 就绪 → 开浏览器） | **通过** | T1：8000 被占 → 自动 8001；`/api/status` 200；首页 200；停服务后 job 退出码 0、打印「服务已退出。」 |
| bat 的 `-NoBrowser` / `-CheckOnly` / 数字端口参数 | **通过** | T1 / T6；`-NoBrowser` 特别验证过不弹浏览器 |
| bat 回退：`start_gui.ps1` 非 0 退出 | **通过** | T2：假 ps1 exit 3 → `scripts\fallback_launch_r885.py` → 8041 就绪、首页 200 |
| bat 回退：`start_gui.ps1` 缺失 | **通过** | T3：自动端口 53716 → 就绪、首页 200 |
| 失败停留 `pause` | **通过** | T2/T3 强杀后窗口打印 `Startup failed` 并 `pause`；T11 失败信息可读 |
| `scripts/make_shortcut_r885.ps1`（建/读回/WhatIf/删/幂等/-UseExe） | **通过** | T7/T9 |
| 真实桌面 `LabScope.lnk` | **已创建** | T8：文件存在 + WScript.Shell 回读 target / cwd / icon 全对；未双击（避免弹用户浏览器） |
| 最小 `LabScope.exe`（PyInstaller onefile） | **成功** | T4：项目根 exe 起 8043 → 就绪 → 首页 200 → 退出码 0；T5/T10 |
| 图标 `ui\labscope_r885.ico` | **已生成** | T11：从 `ui\examples\flammable_01.png` 裁圆角，16–256 多尺寸 |

**一句话**：用户要的「双击就起」已可用 —— 桌面 `LabScope` 图标（→ `LabScope.bat`）是主交付；`LabScope.exe` 作为可选的等价入口也构建并实测通过。

---

## 1. 范围与约束

- 仅新增（未 commit）：
  - `LabScope.bat`、`LabScope.exe`、`ui\labscope_r885.ico`
  - `scripts\launcher_r885.py`、`scripts\fallback_launch_r885.py`、`scripts\make_shortcut_r885.ps1`、`scripts\build_exe_r885.ps1`
  - `docs\LAUNCH_r885.md`、`reports\fusion\qa\LAUNCHER_r885.md`
  - `reports\fusion\qa\launcher_r885_work\`（`QA_RESULTS_r885.json`、`labscope_icon_preview.png`）
  - 用户桌面 `%USERPROFILE%\Desktop\LabScope.lnk`
- **未改**：`app/server.py`、`ui/index.html`、`start_gui.ps1`、`start_gui.bat`（`git diff` 里那两个文件的改动来自本轮其他 agent，不是本任务）。
- 不 commit；未在文档/日志里写任何 API Key；未读取 `.env` 的值（只看到 `check_env.py` 自己打的「已读取/已配置」掩码行）。

---

## 2. 交付物与哈希

| 文件 | 字节 | SHA256 |
| --- | ---: | --- |
| `LabScope.bat` | 4,462 | `3D24D76D72B00C60B73052B5B9145662494B3A97BA35A7627AC064D2C17FAD9B` |
| `LabScope.exe` | 8,518,175 | `B9D439D266B801CACB1F565784A8010F2EFA09732453BB869E67017BE9A9EAEF` |
| `ui\labscope_r885.ico` | 149,713 | `04B1CECB833C0CD5A667F4A062ADCF74E7BEA26FF908509E2C140DE54C5AE0FA` |
| `scripts\launcher_r885.py` | 9,668 | `823BC831E2654849AF554CD81FBFBEBB3AA1BC1A2848DB5674D0E208AB1BDD06` |
| `scripts\fallback_launch_r885.py` | 3,338 | `BC90EAEF6DD93F6BB90D1FED1893EBC1F4C0AF0B1DCDA06C7B0C023D7F22880A` |
| `scripts\make_shortcut_r885.ps1` | 6,241 | `3C6E59CB2E3B0DE2F4E2E0FF445B190926AF67387E729FF854191F10C222A312` |
| `scripts\build_exe_r885.ps1` | 2,994 | `2B660569B619E6199487FF30AFCB9D143259E31B85DB80FCB89E8BFD8194CE69` |
| `%USERPROFILE%\Desktop\LabScope.lnk` | 1,065 | `3BF0AE21AC8BCC7F42B95AD5786089031376296E8D0936190402127000434A6A` |

- `LabScope.lnk` 写入时间：2026-12-21 18:11:37；`LabScope.exe` 写入时间：2026-12-21 18:11 左右（`build_exe_r885.ps1` 重建后复制到根）。
- `LabScope.spec`、`build\`、`build_venv\`、`dist\`、沙箱、旧测试输出等中间产物已删除（脚本可重建）；工作目录只留 `QA_RESULTS_r885.json` 与图标预览。
- `LabScope.exe`（8.1 MB）是**未跟踪的构建产物**：入库会增大仓库；不想入库可只保留 `scripts\build_exe_r885.ps1` 随时重建，或把根 `LabScope.exe` 加进 `.gitignore`（本轮未改 `.gitignore`）。`LabScope.bat` 不依赖 exe。

---

## 3. 实现要点

### 3.1 `LabScope.bat`（项目根）

流程：`cd /d "%~dp0"` → 规范化参数（首个纯数字参数 → `-Port N`；`-NoBrowser`/`-CheckOnly` 会去掉自动 `-Open`）→
`powershell -NoProfile -ExecutionPolicy Bypass -File start_gui.ps1 ...` →
成功 `exit 0`；失败（非 Ctrl+C 退出码）→ `scripts\fallback_launch_r885.py` → 仍失败则打印日志/诊断/换端口提示并 `pause`。

- 自动开浏览器 = 给 `start_gui.ps1` 追加 `-Open`（沿用 r875 逻辑；`-NoBrowser` 优先）。
- Ctrl+C / 关窗口的常见退出码（`-1073741510`、`3221225786`）视为正常停止，不触发回退、不 `pause`。
- 失败信息（ASCII，避免 GBK 乱码）：日志路径、`python scripts\doctor.py`、端口占用建议。
- 全部参数原样透传给 `start_gui.ps1`，所以 `-WaitSeconds`、`-LogPath`、`-Log`、`-Host` 等 r875 选项仍可用。

### 3.2 回退路径：`scripts\fallback_launch_r885.py`

只用标准库：解析 `[8001]` / `-Port N` / `SAFETY_GUI_PORT` / `-NoBrowser` / `-CheckOnly`；无端口时 `bind(("127.0.0.1", 0))`
取一个空闲端口；`-NoBrowser` 不开浏览器，否则 4 秒后 `webbrowser.open`；然后
`[sys.executable, src\main.py, serve, --host 127.0.0.1, --port N]` 前台运行；`KeyboardInterrupt` 返回 0。

- 用**同一个** `.venv\Scripts\python.exe`（bat 选解释器的顺序不变：`.venv` → `PATH` 的 `python`）。
- 不写 `reports\logs`（与 r875 ps1 的默认不同），不轮询就绪 —— 文档已写明；页面开早了刷新即可。

**QA 中真抓到的坑（已修）**：最初把「选端口」写成 bat 里的 `for /f ... in (\`"%PY%" -c "import socket; s=socket.socket(); ..."\`)`。
`python -c` 代码里的 `)` 提前闭合了 `for /f` 的 `in (...)`，报
`'...python.exe" -c "import' 不是内部或外部命令`，于是 `FPORT` 落回 8000 —— 而本机 8000 已被别的服务占用（实测：回退服务
反而被起在 8000、日志自相矛盾）。先抽成 `fallback_port_r885.py`，最后**整体**改成 `fallback_launch_r885.py`（选端口、开浏览器、
起服务都进 Python），bat 只留一行调用；旧 helper 已删除。重测 T2/T3 通过。

### 3.3 `LabScope.exe`（PyInstaller onefile 最小启动器）

- 依赖：先 `pip install --dry-run pyinstaller` 确认可装（本机 29.6 s 返回 6.22.3 候选）；在**独立构建 venv**
  `reports\fusion\qa\launcher_r885_work\build_venv` 安装 `pyinstaller 6.22.3` 成功（未污染项目 `.venv`）。
- 构建：`pyinstaller --noconfirm --clean --onefile --name LabScope --icon ui\labscope_r885.ico ... scripts\launcher_r885.py`；
  首次构建 8.8 s，`build_exe_r885.ps1` 重建 15.6 s；产物 8.5 MB。**没有**打包 app / Flask / 模型 / 依赖。
- 运行时：`scripts\launcher_r885.py` → 从 exe 所在目录向上找 `src\main.py`（最多 10 层；或环境变量 `LABSCOPE_ROOT`、`--root DIR`）→
  先 `powershell -NoProfile -ExecutionPolicy Bypass -File start_gui.ps1 ... -Open`（与 bat 同一套：自动端口、就绪、日志、浏览器）→
  非 0 退出（非 Ctrl+C）则用 `.venv` 的 python 直接 `src\main.py serve`（同样的参数解析/选端口/4 s 开浏览器/`KeyboardInterrupt` 返回 0）。
- `--help` 打印用法；`-CheckOnly` 透传；失败时才 `pause`（仅当 stdin 是真控制台 `isatty()`，测试重定向时不会卡住）。
- 因为不打包 app，exe **必须留在项目根**（或 `LABSCOPE_ROOT`/`--root`）；不是可单拷的绿色包。未签名（可能触发 SmartScreen）。
- 桌面快捷方式默认仍指 `LabScope.bat`；`make_shortcut_r885.ps1 -UseExe` 可改指 exe（T9 已验证读回）。

### 3.4 `scripts\make_shortcut_r885.ps1`

- `WScript.Shell.CreateShortcut`；默认 `[Environment]::GetFolderPath('Desktop')` + `LabScope.lnk`；`-Destination` 可给目录或 `.lnk` 全路径。
- 字段：`TargetPath=<项目根>\LabScope.bat`（`-UseExe` 时 `<项目根>\LabScope.exe`）、`WorkingDirectory=<项目根>`、
  `IconLocation=<项目根>\ui\labscope_r885.ico,0`（无 ico 时退回 PowerShell 系统图标）、`Description=LabScope - 实验室安全智能复核（本地）`、`WindowStyle=1`。
- 支持 `-WhatIf`（`SupportsShouldProcess`，不落盘）、`-Remove`（不存在也算成功，幂等）、`-Port N`、`-NoBrowser`、`-UseExe`、`-Name`、`-IconPath`。
- 写完立即用 `Test-Path` + 重新 `CreateShortcut` 回读校验并打印；脚本 UTF-8 BOM（Windows PowerShell 5.1 下中文备注正确）。

### 3.5 图标

`ui\examples\flammable_01.png`（1024²）围绕蓝色火焰裁 `(60,215)-(720,875)` → 512² 圆角蒙版 → 保存多尺寸
`ui\labscope_r885.ico`（16/24/32/48/64/128/256）；预览见工作目录 `labscope_icon_preview.png`（人眼看过：蓝焰+燃烧器+圆角，可辨认）。

---

## 4. 实测矩阵

测试方式：真实起服务，等 `http://127.0.0.1:<port>/api/status` 返回 **HTTP 200** 并且 `GET /` 200（不是只看进程在）；
然后**只停本次测试的 python 子进程**（按端口/命令行确认 PID），确认 bat/exe 退出。全部用 `-NoBrowser`（不弹用户浏览器）。
本任务用过的端口：8037、8039、8041、8043、53716、自动 8001；收尾检查这些端口均无监听。

| # | 测试 | 命令 / 设置 | 观测 | 结果 |
| --- | --- | --- | --- | --- |
| T1 | **bat 主路径 + 自动端口**（双击等价） | `cmd /c LabScope.bat -NoBrowser`，cwd=项目根；8000 被别的进程占 | 自动选 **8001**；横幅 `✔ 服务已就绪：http://127.0.0.1:8001`；`/api/status` **200**（3589 B）；`/` **200**（311311 B）；停子进程后 **job 退出码 0**、输出「服务已退出。」 | PASS |
| T2 | **bat 回退：ps1 非 0** | 沙箱根（junction 到真实各目录 + 假 `start_gui.ps1` 打一行 `exit 3`）+ 最终 bat；`LabScope.bat 8041 -NoBrowser` | `[LabScope-test] simulated start_gui.ps1 failure` → `start_gui.ps1 exited with code 3. Trying the direct Python fallback...` → `Address: http://127.0.0.1:8041` → `/api/status` **200**；`/` **200**（311311 B） | PASS |
| T3 | **bat 回退：ps1 缺失 + 自动端口** | 同沙箱，删除 `start_gui.ps1`；`LabScope.bat -NoBrowser` | `start_gui.ps1 not found - using the direct Python fallback.` → 自动 **53716** → `/api/status` **200**（3589 B）；`/` **200**（311311 B） | PASS |
| T4 | **根目录 exe 起服务** | `.\LabScope.exe 8043 -NoBrowser`，cwd=项目根 | `[LabScope] Project: ...` → `start_gui.ps1 -Port 8043 -NoBrowser` → 就绪；`/api/status` **200**；`/` **200**（311311 B）；停子进程后 **exe 退出码 0**、输出「服务已退出。」 | PASS |
| T5 | exe `--help` / `-CheckOnly` | `.\LabScope.exe --help`；`.\LabScope.exe -CheckOnly` | `--help` 退出 0、14 行用法；`-CheckOnly` 退出 0、输出「将使用地址…/api/status」、未起监听 | PASS |
| T6 | bat `-CheckOnly`（最终版） | `cmd /c LabScope.bat -CheckOnly` | 退出 0；环境自检 + 自动端口 8001 的「将使用地址」；未起监听 | PASS |
| T7 | 快捷方式生命周期（临时目录） | `make_shortcut_r885.ps1 -Destination <work>\shortcut_test`；`-WhatIf`；`-Remove -WhatIf`；`-Remove`；再 `-Remove` | 建成功（退出 0、文件在）→ COM 回读 TargetPath/Arguments/WorkingDirectory/IconLocation/Description 全对 → `-WhatIf` 只打印「What if…」未改文件/未删 → `-Remove` 删掉 → 再删输出 `Shortcut not found (nothing to remove)`、退出 0 | PASS |
| T8 | **真实桌面快捷方式** | `make_shortcut_r885.ps1`（无参数，默认桌面） | `%USERPROFILE%\Desktop\LabScope.lnk` 存在（1065 B，18:11:37）；COM 回读：Target=`<项目根>\LabScope.bat`、Argument 空、WorkingDirectory=`<项目根>`、Icon=`<项目根>\ui\labscope_r885.ico,0`。未双击（会弹浏览器；其目标行为已由 T1 覆盖） | PASS |
| T9 | `-UseExe` 快捷方式（临时） | `... -Destination <work>\shortcut_test_exe -UseExe` | 回读 Target=`<项目根>\LabScope.exe`、cwd/icon 正确；随后 `-Remove` 删除 | PASS |
| T10 | 重建 exe | `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_exe_r885.ps1` | 退出 0、15.6 s；PyInstaller 6.22.3；`dist` 产物复制到根 `LabScope.exe`（8.1 MB）；更早一次直建 8.8 s | PASS |
| T11 | 失败信息 + `pause` | T2/T3 强杀后 | 打印 `[LabScope] Startup failed (exit code -1).` + 日志/诊断/端口三行 + `Press any key to continue . . .`。**说明**：`exit -1` 是测试用 `Stop-Process -Force` 强杀子进程所致，不是真实 Ctrl+C 的结果 | 预期行为 |
| T12 | bat 的 `-Port N` 写法（而非裸数字） | `cmd /c LabScope.bat -Port 8044 -NoBrowser` | 输出 `[LabScope] start_gui.ps1 -Port 8044 -NoBrowser`；`端口来源：-Port`；就绪；`/api/status` 200（3589 B）；停子进程后 job 退出码 0、「服务已退出。」 | PASS |

**T1 关键原始输出（节选）**

```text
[LabScope] start_gui.ps1 -NoBrowser
[1/2] 环境自检：scripts\check_env.py
...
[2/2] 启动 GUI：
      地址：http://127.0.0.1:8001
      端口来源：自动挑选；解释器：.venv\Scripts\python.exe
      日志：<项目根>\reports\logs\gui_20261221.log（-NoLog 可改为直接显示在控制台）
      等待就绪（最多 60 秒）…
✔ 服务已就绪：http://127.0.0.1:8001 （Ctrl+C 停止）
   Ready: http://127.0.0.1:8001/api/status  (HTTP 200)
...
服务已退出。                         ← job 退出码 0
```

**T2/T3 关键原始输出（节选）**

```text
# T2
[LabScope] start_gui.ps1 -Port 8041 -NoBrowser
[LabScope-test] simulated start_gui.ps1 failure
[LabScope] start_gui.ps1 exited with code 3. Trying the direct Python fallback...
[LabScope] Fallback: <sandbox>\.venv\Scripts\python.exe src\main.py serve --host 127.0.0.1 --port 8041
[LabScope] Address: http://127.0.0.1:8041   (Ctrl+C stops the service)
[LabScope] Fallback does not write reports\logs; errors show in this window.
...
# T3
[LabScope] start_gui.ps1 not found - using the direct Python fallback.
[LabScope] Fallback: ... --port 53716
[LabScope] Address: http://127.0.0.1:53716   (Ctrl+C stops the service)
```

**关于「测试时强杀」**：T2/T3 为了收尾用 `Stop-Process -Force` 结束了监听子进程，fallback 的 python 因此返回非 0，bat 按设计打印
`Startup failed` 并 `pause`（job 退出码 1）。真实用户按 Ctrl+C 时：`fallback_launch_r885.py` 捕获 `KeyboardInterrupt` 返回 0，bat 对
`-1073741510` / `3221225786` 也直接 `exit 0`，不会走失败提示（该交互路径未在自动化里模拟，属未实测项）。
主路径（T1/T4）下停服务后 job 退出码确认为 **0**。

**其他观测**

- 测试期间别的 agent 在改 `ui\index.html`：首页字节数从早先的 302050 变为 311311；与启动器无关，两种都返回 200。
- 最终收尾：`LabScope.bat -CheckOnly`、`LabScope.exe -CheckOnly` 均退出 0；桌面 lnk 仍在；本任务端口 8001/8037/8039/8041/8043/53716 均无监听。
- `reports\logs\gui_20261221.log`（4 行，124 B）+ `.err` 实测存在（每次启动会重写；收尾最后一次是 8044 的测试，.err 395 B）；`.err` 末尾可见本次的 `GET /api/status ... 200` 访问记录。

---

## 5. 未验证 / 限制（如实）

1. **没测「自动弹浏览器」**：所有自动化运行统一 `-NoBrowser`，没有在用户桌面弹浏览器窗口。`-Open` 是 r875 既有逻辑、未改；
   首次双击若浏览器没弹，按文档手动打开横幅地址即可。
2. **没双击真实桌面 lnk**：双击等价于 `LabScope.bat`（无参数、带 `-Open`）；bat 的无参数路径已用 `-NoBrowser` 实测（T1），
   lnk 的 target/cwd/icon 用 COM 回读校验（T8）。为免弹窗没有启动它。`-UseExe` 快捷方式同样只回读、未启动。
3. **fallback 的 Ctrl+C 优雅退出没自动化**（见上）；强杀路径已测。
4. `-WaitSeconds`、`-LogPath`、`-Log`、`-Host` 等 r875 透传参数未单独重测（代码只是原样透传）。
5. fallback：不写日志、不轮询就绪、固定 4 秒后开浏览器（后端若首发很慢，页面需刷新）；不写日志是设计取舍（ps1 挂了时最小可用）。
6. `LabScope.exe` 未签名；需留在项目根或 `LABSCOPE_ROOT`/`--root`；未做独立安装包/自动更新/开机自启（不在本轮范围）。
7. 控制台里 `check_env.py` 的中文行可能乱码（r875 已有的 GBK/UTF-8 混排；`start_gui.ps1` 自己的行正常）——不影响启动/页面/日志。
8. 三入口都依赖现有 `.venv`、`src`、`configs`、`ui` 与权重；不安装依赖、不拉权重。

---

## 6. 安全 / 隐私

- 无新增网络外联（构建时 `pip install pyinstaller` 除外，属开发工具）；启动器/服务只绑 `127.0.0.1`。
- 未打印、未写盘任何 Key；exe **不包含** `.env`、`configs`、日志或 `app/`；不走 shell 拼接用户输入（exe 用参数数组）。
- bat 的 `echo(%*` 只用于识别 `-NoBrowser`/`-CheckOnly` 两个自家开关，不把参数写进日志。
- 文档/报告不含本机用户名与桌面绝对路径；`QA_RESULTS_r885.json` 同样用 `<Desktop>` 占位。
- 沙箱测试：junction 只建在 `reports\fusion\qa\launcher_r885_work\fallback_root`，未改真实 `start_gui.ps1`；收尾已删除沙箱（28 个 junction 逐个 `rmdir` 解除 + 文件删除），并复核 `src\main.py`、`start_gui.ps1`（15087 B）、`.venv`、`app\server.py`、`ui\index.html`、权重仍在。

---

## 7. 复现命令

```powershell
cd <项目根>

# 1) 重建 exe（会重建 build_venv；首次需联网装 pyinstaller）
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_exe_r885.ps1

# 2) 建/重建桌面快捷方式；先看效果用 -WhatIf；测试用 -Destination
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\make_shortcut_r885.ps1 -WhatIf
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\make_shortcut_r885.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\make_shortcut_r885.ps1 -Destination "$env:TEMP\labscope_lnk_test"

# 3) 启动（自动端口、不开浏览器；Ctrl+C 停）
cmd /c LabScope.bat -NoBrowser
.\LabScope.exe -NoBrowser

# 4) 体检（不起服务）
cmd /c LabScope.bat -CheckOnly
.\LabScope.exe -CheckOnly

# 5) 删除快捷方式
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\make_shortcut_r885.ps1 -Remove
```

（`LabScope.bat -NoBrowser` 会前台运行；手动测时开另一个终端访问 `http://127.0.0.1:<横幅端口>/api/status`，然后 Ctrl+C。）

---

## 8. 清理 / 回滚

- 删除桌面快捷方式：`make_shortcut_r885.ps1 -Remove`（或桌面右键删除）。
- 删除交付物：`LabScope.bat`、`LabScope.exe`、`ui\labscope_r885.ico`、`scripts\launcher_r885.py`、`scripts\fallback_launch_r885.py`、
  `scripts\make_shortcut_r885.ps1`、`scripts\build_exe_r885.ps1`、`docs\LAUNCH_r885.md`、`reports\fusion\qa\LAUNCHER_r885.md`、
  `reports\fusion\qa\launcher_r885_work\`（均为新增；不影响 r875 的 `start_gui.ps1`/`start_gui.bat`）。
- QA 中间产物：沙箱、build/build_venv/dist、spec、旧测试输出已删；`reports\logs\gui_20261221.log(.err)` 是 r875 的默认日志位置（保留，属运行日志）。

---

## 9. 结论

- **bat：成**。双击等价路径、固定端口、自动端口、`-NoBrowser`、`-CheckOnly`、失败回退（ps1 非 0 / 缺失）、失败 `pause` 均实测。
- **桌面快捷方式：成**。真实桌面 `LabScope.lnk` 已建并回读（target=bat、cwd=项目根、icon=ui\labscope_r885.ico）；`-Remove` 可删、`-WhatIf`/`-Destination` 可用。
- **exe：成**。`LabScope.exe`（8.1 MB，onefile 最小启动器）在项目根实测起服务、就绪、退出 0；重建脚本可用；不含 app 本体、未签名、需在项目根。
- 主交付建议：**桌面 `LabScope` 图标**（指向 `LabScope.bat`）；exe 作可选等价入口。
