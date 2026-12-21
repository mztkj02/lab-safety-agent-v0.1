# LabScope 双击启动指南（r885）

> 一句话：**双击桌面上的 LabScope 图标 → 等几秒 → 浏览器自动打开界面**。
> 停：回到那个黑色窗口按 `Ctrl+C`（或直接关窗口）。日志在 `reports\logs\gui_<日期>.log`。

本文中的「项目根」= 本文件所在仓库的根目录（即 `LabScope.bat` 所在目录）。本文只讲「怎么双击、怎么关、出问题看哪里」；实测证据见
[`reports/fusion/qa/LAUNCHER_r885.md`](../reports/fusion/qa/LAUNCHER_r885.md)。

---

## 0. 现在就能用

| 入口 | 位置 | 说明 |
| --- | --- | --- |
| 桌面快捷方式 | `%USERPROFILE%\Desktop\LabScope.lnk`（已创建） | 日常双击，推荐；实际指向 `LabScope.bat` |
| 批处理 | 项目根 `LabScope.bat` | 快捷方式被删/换机器时的入口 |
| 单文件 exe | 项目根 `LabScope.exe`（8.1 MB） | 可选，和 bat 等价：先调 `start_gui.ps1 -Open`，失败回退 Python |

双击后：弹出黑色窗口 → 自动挑 `8000–8049` 里第一个空闲端口 → 等 `/api/status` 返回 200 →
打印 `✔ 服务已就绪：http://127.0.0.1:<端口>` → 用默认浏览器打开。实测本机 3–5 秒就绪，最多等 60 秒（首次加载依赖/模型可能慢些）。

前提：项目目录完整（`.venv`、`src`、`configs`、`ui` 等都在原处）。启动器**不会**安装依赖或拉权重；
缺依赖先 `python scripts\bootstrap.py`，体检用 `python scripts\doctor.py`。

---

## 1. 怎么双击

- 推荐：桌面双击 **LabScope**（图标是蓝色火焰的圆角图标）。
- 不想用快捷方式：进项目根，双击 `LabScope.bat` 或 `LabScope.exe`。
- 黑色控制台窗口**别关**，它就是服务本体；浏览器会自动打开。没弹的话，把窗口里横幅的地址复制到浏览器。

等价的命令行用法（可选参数）：

| 命令 | 作用 |
| --- | --- |
| `LabScope.bat` | 自动端口 + 开浏览器（双击就是它） |
| `LabScope.bat 8100`（或 `-Port 8100`） | 固定端口 8100，开浏览器 |
| `LabScope.bat 8100 -NoBrowser` | 固定端口，不自动开浏览器 |
| `LabScope.bat -CheckOnly` | 只做环境检查，不启动服务 |
| `LabScope.bat -WaitSeconds 180` | 首次加载慢时多等一会（默认 60 秒） |
| `LabScope.exe ...` | 参数同上；另有 `--help`、`--root <项目根>` |

> 想固定端口又不想每次敲命令：`make_shortcut_r885.ps1 -Port 8100` 重建快捷方式即可。

---

## 2. 怎么关

- 在**那个黑色窗口**里按 `Ctrl+C`；出现「终止批处理操作吗(Y/N)?」就选 `Y`；或直接点窗口右上角 ×。
- 关掉窗口 = 停掉本机服务（服务是它的子进程）。浏览器标签页不用管。
- 确认是否还开着：`Get-NetTCPConnection -State Listen | ? LocalPort -ge 8000`，
  或 `netstat -ano | findstr :8001`（把 8001 换成横幅里的端口）。
- 极少见残留时：`Get-NetTCPConnection -LocalPort 8001 -State Listen | % { Stop-Process -Id $_.OwningProcess -Force }`
  （先确认 PID 是自己刚启动的 LabScope 的 python 再杀）。

---

## 3. 成功长什么样 / 日志在哪

成功横幅：

```text
✔ 服务已就绪：http://127.0.0.1:8001 （Ctrl+C 停止）
   Ready: http://127.0.0.1:8001/api/status  (HTTP 200)
```

日志（默认写）：

| 文件 | 内容 |
| --- | --- |
| `reports\logs\gui_<yyyyMMdd>.log` | 服务启动输出（今天：`reports\logs\gui_20261221.log`） |
| `reports\logs\gui_<yyyyMMdd>.log.err` | stderr：Flask 启动、访问日志、报错栈 |

- **每次启动会重写当天这两个文件**（不是追加）；要留证据先拷走。
- 看尾部：`Get-Content reports\logs\gui_20261221.log.err -Tail 20`
- 启动失败时 `start_gui.ps1` 会把两个文件最后 15 行直接贴在窗口里，不用自己翻。
- 只有 fallback 路径（§5）不写日志文件，报错直接打在黑窗口里。

---

## 4. 端口冲突怎么办

- **不指定端口**：从 8000 起逐个试到 8049，用第一个空闲的。**本机 8000 已有别的服务**，所以实测自动选了 8001。
- **指定端口**（`LabScope.bat 8100`）：被占用会直接报错退出，不会偷偷换端口 —— 换一个，或去掉端口让它自动挑。
- 看谁占着：`netstat -ano | findstr :8001`（最后一列 PID），`Get-Process -Id <PID>`。
- 8000–8049 全被占（少见）：`LabScope.bat 9000`。
- 旧服务残留：`netstat -ano | findstr :8001` → `taskkill /PID <PID> /F`（确认是自己之前启动的 LabScope 再杀）。

---

## 5. `start_gui.ps1` 失败时的兜底（fallback）

`LabScope.bat` 的流程：

1. 先跑 `powershell -NoProfile -ExecutionPolicy Bypass -File start_gui.ps1 ... -Open`
   （自动端口、就绪轮询、写日志、开浏览器）。
2. 若 `start_gui.ps1` **不存在**，或它**非 0 退出**（Ctrl+C 的正常停止除外），回退到
   `scripts\fallback_launch_r885.py`：
   - 用同一个 `.venv\Scripts\python.exe` 直接跑 `src\main.py serve`；
   - 自动挑一个空闲端口，打印 `Address: http://127.0.0.1:<端口>`；
   - 约 4 秒后用默认浏览器打开；
   - **不写 `reports\logs`**、不轮询就绪（页面开早了刷新一下），报错直接显示在窗口。
3. 兜底也失败 → 窗口打印原因、日志位置并 `pause` 停住，看完错误再按键关。

实测（临时沙箱，不动真实文件）：假 `start_gui.ps1` 返回 3 → 回退成功（8041）；删掉 ps1 → 回退成功（自动端口 53716）。

---

## 6. exe：成了（结论 + 边界）

- **结果：成功**。`LabScope.exe` 在项目根，**8,518,175 字节（8.1 MB）**，双击即用。哈希见 QA 报告。
- **是什么**：`PyInstaller --onefile` 只打包 `scripts\launcher_r885.py`（纯标准库最小启动器）。
  **没有**把 app、Flask、模型、依赖打进去。exe 运行时会找项目根（自身所在目录或上级里的 `src\main.py`），
  然后走和 bat 相同的流程：`start_gui.ps1 -Open` → 失败则回退 `python src\main.py serve`。
- **所以它必须留在项目根**（或 `set LABSCOPE_ROOT=<项目根>` / `LabScope.exe --root <项目根>`）。
  单独拷 exe 去别的机器**不能**独立运行 —— 它不是绿色独立安装包，要的是这个 checkout + `.venv`。
- 重新构建：`powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_exe_r885.ps1`
  （独立构建 venv 在 `reports\fusion\qa\launcher_r885_work\build_venv`，不污染项目 `.venv`；首次装 pyinstaller 需联网。
  本机实测重建 15.6 秒；构建产物已清理，脚本会重建。）
- 限制：exe **未签名**；若从网上拷贝回来，SmartScreen/杀软可能提示。本次未做代码签名。
- 桌面快捷方式默认指向 `LabScope.bat`（改脚本立即生效、最稳）。想让快捷方式指 exe：
  `...\make_shortcut_r885.ps1 -UseExe`。

---

## 7. 桌面快捷方式：成了 / 重建 / 删除

已创建：`%USERPROFILE%\Desktop\LabScope.lnk`（1065 字节，2026-12-21 18:11:37；实际目录由 `[Environment]::GetFolderPath('Desktop')` 解析）

- 目标：`<项目根>\LabScope.bat`
- 起始位置：项目根
- 图标：`ui\labscope_r885.ico`（由 `ui\examples\flammable_01.png` 裁的圆角多尺寸 ico）
- 备注：`LabScope - 实验室安全智能复核（本地）`

重建 / 修复：

```powershell
cd <项目根>
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\make_shortcut_r885.ps1
```

- 先看会做什么、不改文件：加 `-WhatIf`。
- 建到别处、不污染桌面：`-Destination "$env:TEMP\labscope_test"`（目录或 `.lnk` 完整路径都行）。
- 固定端口 / 不开浏览器：`-Port 8101 -NoBrowser`；指向 exe：`-UseExe`。
- **删除**：`powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\make_shortcut_r885.ps1 -Remove`
  （或桌面右键删除）；也支持 `-Remove -Destination <路径>`、`-Remove -WhatIf`。
- 桌面被 OneDrive 重定向也没关系：脚本用 `[Environment]::GetFolderPath('Desktop')`。
- 项目挪了位置：重跑一次上面的创建命令即可（脚本自动用新路径）。

---

## 8. 常见问题

| 现象 | 怎么办 |
| --- | --- |
| 窗口一闪而过 / 提示 `Startup failed` | 失败会 `pause`，别急着关；看 `[ERROR]` 和日志尾部。然后 `LabScope.bat -CheckOnly`、`python scripts\doctor.py` |
| 浏览器没自动弹 | 复制窗口里 `http://127.0.0.1:<端口>` 手动打开。`-Open` 是 r875 原有逻辑，本次自动化验证统一用 `-NoBrowser` 没有弹窗，这条分支未实测 |
| 端口被占 | 见 §4；去掉端口自动挑，或 `LabScope.bat 9000` |
| 控制台里 check_env 几行乱码 | r875 就有的 GBK/UTF-8 混排，不影响启动、网页和日志；`chcp 65001` 或 Windows Terminal 里更清楚 |
| 缺依赖 / 导入报错 | `python scripts\doctor.py`；`python scripts\bootstrap.py`；或 `.venv\Scripts\python.exe -m pip install -r requirements.txt` |
| 页面空白 / 连不上 | 看 `reports\logs\gui_<date>.log.err` 末尾；或 `LabScope.bat -CheckOnly` |
| 快捷方式双击没反应 | 确认项目还在原路径；挪了就重建快捷方式；exe 挪了别处需 `LABSCOPE_ROOT` 或 `--root` |
| 想让别人也能访问 | 本版只绑 `127.0.0.1`；多用户/登录不在 r885 范围，不要暴露公网 |

---

## 9. 文件清单（r885 新增）

| 文件 | 说明 |
| --- | --- |
| `LabScope.bat` | 主启动器：`start_gui.ps1 -Open` → 失败则 Python 兜底 → 失败 `pause` |
| `LabScope.exe` | PyInstaller onefile 最小启动器（8.1 MB，需留在项目根） |
| `scripts\launcher_r885.py` | exe 的源码（纯标准库；参数同 bat；`--help`） |
| `scripts\fallback_launch_r885.py` | bat 的 Python 兜底（选端口、开浏览器、`src\main.py serve`） |
| `scripts\build_exe_r885.ps1` | 重建 exe（独立构建 venv，不污染 `.venv`） |
| `scripts\make_shortcut_r885.ps1` | 建/删桌面快捷方式（`-WhatIf`/`-Destination`/`-Remove`/`-UseExe`/`-Port`/`-NoBrowser`） |
| `ui\labscope_r885.ico` | 快捷方式图标（16–256 多尺寸） |
| `docs\LAUNCH_r885.md` | 本文 |
| `reports\fusion\qa\LAUNCHER_r885.md` | QA 报告（实测记录、证据、限制） |
| `reports\fusion\qa\launcher_r885_work\QA_RESULTS_r885.json` | 测试结果与哈希（机器可读） |
| `reports\fusion\qa\launcher_r885_work\labscope_icon_preview.png` | 图标预览 |

未改 `app/server.py`、`ui/index.html`、`start_gui.ps1`、`start_gui.bat`；未 commit。旧的 `start_gui.bat` 仍可单独使用。
