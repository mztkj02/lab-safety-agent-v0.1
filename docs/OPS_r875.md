# 运行与运维手册（r875）

> 一句话版本：**装** → `python scripts/bootstrap.py`；**跑** → `start_gui.bat`（端口自动挑，等「✔ 服务已就绪」再开浏览器）；
> **出问题** → `python scripts/doctor.py` 看一眼，**占地方** → `python scripts/cleanup_reports.py` 看预览。

本文覆盖 r875 新增/改造的三件东西：启动器（`start_gui.bat` / `start_gui.ps1`）、体检（`scripts/doctor.py`）、
清理（`scripts/cleanup_reports.py`）。模型接入**以 `docs/MODEL_ACCESS_r873.md` 为准**；旧文档（`docs/REPRODUCIBILITY.md`、`docs/模型接入说明.md`）仅作历史参考，若与新文档冲突以新文档为准。

---

## 1. 装（只做一次）

| 步骤 | 命令 | 说明 |
| --- | --- | --- |
| 1. 确认 Python | `python --version` | 需要 **3.9+**（本机用 3.12 验证） |
| 2. 一键初始化 | `python scripts/bootstrap.py` | 建 `.venv`、装 `requirements.txt`、从 `.env.example` 复制 `.env`、跑测试、报状态 |
| 3. 填 Key（可选） | 编辑 `.env`，只填 `SAFETY_LLM_API_KEY=` | 不填也能跑（**模拟模式**），只是不出真实结论 |
| 4. 拉权重（可选） | `git lfs install && git lfs pull` | 缺权重时本地 YOLO 会跳过/回退，界面照样能开 |
| 5. 体检 | `python scripts/doctor.py` | 全绿或只剩「可选」项就可以起 |

> `.env` 和 `configs/llm_config.json` 都**不入库**（含明文 Key）。文档、日志、截图里都不要贴 Key。

---

## 2. 跑（日常）

| 想要的样子 | 命令 |
| --- | --- |
| 最省事（自动挑端口） | `start_gui.bat`（或双击） |
| 指定端口 | `start_gui.bat 8001` |
| 启动后自动开浏览器 | `powershell -NoProfile -ExecutionPolicy Bypass -File .\start_gui.ps1 -Open` |
| 只做环境检查，不起服务 | `start_gui.bat -CheckOnly` |
| 绑定到局域网（同事能访问） | `.\start_gui.ps1 -Port 8001 -Host 0.0.0.0` |
| 让服务输出直接打在控制台 | `.\start_gui.ps1 -NoLog`（默认是写日志文件） |
| 停止 | 在同一个窗口按 **Ctrl+C** |

`start_gui.bat` 只是薄壳：它把参数转给 `start_gui.ps1`（自动挑端口 + 就绪检测都在 ps1 里）。
**只有**在 ps1 不存在时（比如你只拷了 .bat）才走内置的最小兜底实现（固定/环境变量端口、无就绪轮询）。

默认会把服务输出写进 `reports/logs/gui_<yyyyMMdd>.log`（stderr 在 `.err`）：挂了的时候脚本会把日志尾部
直接贴出来，不用再猜。`-LogPath <路径>` 可以指定别的位置。

执行策略拦 `.ps1` 时，统一用这个写法：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start_gui.ps1 -Open
```

---

## 3. 端口与「就绪」

**选端口**

1. 你给了 `-Port N` → 就用 N；被占用直接报错退出（不会偷偷换端口）。
2. 没给 → 读环境变量 `SAFETY_GUI_PORT`（r864 的行为，仍然有效）。
3. 都没有 → **从 8000 起逐个试，占用就 +1**，最多试到 8049；全被占用才报错。

**就绪判定**：脚本后台拉起 `src/main.py serve`，然后每 400ms 请求一次
`http://127.0.0.1:<port>/api/status`，拿到 **HTTP 200** 才算就绪（不是「进程起来了」就算）。
默认最多等 60 秒（`-WaitSeconds N` 可调）。

就绪后打印：

```
✔ 服务已就绪：http://127.0.0.1:8001 （Ctrl+C 停止）
   Ready: http://127.0.0.1:8001/api/status  (HTTP 200)
```

三种失败都会给可读原因：

- 端口被占用 → 提示换端口 / 省略 `-Port` 让脚本自动挑；
- 进程在就绪前退出 → 给出常见原因（依赖、端口、配置），默认贴出日志尾部（`-NoLog` 时后端报错直接打在控制台）；
- 等到超时但进程还活着 → 提示可能只是首次加载模型慢，可以加大 `-WaitSeconds`。

---

## 4. 体检：`scripts/doctor.py`

```bash
python scripts/doctor.py              # 中文可读，一行一项 ✔/⚠/✘
python scripts/doctor.py --json       # 机器可读（CI / 脚本）
python scripts/doctor.py --strict     # ⚠ 也算失败
python scripts/doctor.py --no-network # 跳过 Ollama 探测（离线/CI 用）
```

14 项：Python 版本、`.venv`、关键依赖、`configs/`、`.env`、API Key（.env）、API Key（llm_config.json）、
端口（8000 是否空闲 + 会自动选哪个）、GPU/显存（可选）、模型权重（含 Git LFS 指针检测）、
`reports/` 占用、`tests/` 与 pytest、启动脚本、Ollama（可选）。

- **退出码**：`0` = 没有 ✘；`1` = 至少一个 ✘（`--strict` 时 ⚠ 也算）；`2` = `--root` 目录不存在。
- **隐私**：Key 只报「有 / 无 / 生效来源」，**永不打印值**。

---

## 5. 清理：`scripts/cleanup_reports.py`

```bash
python scripts/cleanup_reports.py              # 默认 dry-run：只列清单，不删任何文件
python scripts/cleanup_reports.py --apply      # 确认后才真删
python scripts/cleanup_reports.py --days 30    # 报告/临时目录/备份保留最近 30 天（默认 7）
python scripts/cleanup_reports.py --json       # 机器可读
```

**只碰白名单**

| 类别 | 范围 | 年龄规则 |
| --- | --- | --- |
| `__pycache__/`、`.pytest_cache/` | 仓库内任意深度（`.venv`、`.git` 内不动） | 不看年龄，删了会自动重建 |
| 顶层 `tmp*` 临时目录/文件 | 仓库根目录 | 超过保留天数 |
| `reports/` 下的产物 | 报告、上传、抽帧、实验目录 | 超过保留天数 |
| `*.bak*` 备份 | 只在 `reports/` 和 `tmp*/` 下 | 超过保留天数 |

**绝不删**：`src/ app/ ui/ scripts/ tests/`（代码）、`configs/**` 与 `.env`（配置）、
`models/** weights/**`（权重）、`data/** dataset/** knowledge/**`（数据）、`reports/logs/`（日志）、
以及 **git 跟踪的文件**（删了会让工作区变脏）。

建议节奏：本地开发每周跑一次预览，月低跑一次 `--apply`；`reports/` 变了 1GB 以上时 `doctor.py` 会主动提醒。

---

## 6. 日志、报告、备份都在哪

| 东西 | 位置 | 备注 |
| --- | --- | --- |
| GUI 服务日志 | `reports/logs/gui_<yyyyMMdd>.log`（`.err` 是 stderr） | **默认写**；`-NoLog` 改为直接打在控制台 |
| 分析报告 | `reports/<实验名>/…`（`*_report.json` / `.md`） | 默认 7 天后可清理 |
| 运行态数据 | `reports/events.sqlite3`、`reports/tool_calls.jsonl` | 清理脚本永远保留 |
| 轮转/备份文件 | `reports/`、`tmp*/` 下的 `*.bak*` | 超期会被清理；`configs/*.bak` 一律不动 |
| 本机密钥 | `.env`、`configs/llm_config.json` | **不入库**；换机要重新填 |
| 模型权重 | `models/*.pt`（Git LFS）、`weights/` | 不入库，`git lfs pull` 重新拉 |

**建议备份**（换机器/重装前）：拷 `configs/*.json`（不含 `llm_config.json` 也行，但那是你填的 Key）、`.env`、
`reports/` 里还想留的报告目录。`reports/` 很大时**不要整目录拷**，按 `cleanup_reports.py` 的清单挑。

---

## 7. 常见故障

### 7.1 端口被占用
现象：`[ERROR] 端口 8000 已被占用（来源：-Port）`；或旧版 Flask 直接抛 `OSError: Only one usage of each socket address`。

```powershell
netstat -ano | findstr :8000     # 看是谁占着（最后一列是 PID）
.\start_gui.ps1                  # 最省事：省略 -Port，自动挑空闲端口
.\start_gui.ps1 -Port 8100       # 或自己挑一个
```

> 本机 8000 常年有别的服务在跑，这不是故障——新的启动脚本会自动选 8001。

### 7.2 缺依赖
现象：`ModuleNotFoundError: No module named 'flask'`（或其他包）；`doctor.py` 的「关键依赖」是 ✘。

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
python scripts/bootstrap.py        # 或者整条走一遍
```

### 7.3 Key 没配（模拟模式）
现象：界面能开，但结论是模拟的；`doctor.py` 的两条 API Key 项是 ⚠；`check_env.py` 打印「API Key 为空，将使用模拟模式」。

两种填法（二选一）：
- `.env` 里填 `SAFETY_LLM_API_KEY=...`（推荐，注意已有环境变量优先）；
- 或 GUI「设置」里填一次，写进 `configs/llm_config.json`。

填完 `python scripts/doctor.py` 应该显示「已配置」，`python src/main.py status` 也会显示当前是 api 还是 mock。

### 7.4 权重是 Git LFS 指针
现象：`doctor.py` 说「Git LFS 指针未展开」；本地检测结果异常。

```powershell
git lfs install
git lfs pull
```

### 7.5 执行策略不让跑 .ps1
现象：`无法加载文件 …start_gui.ps1，因为在此系统上禁止运行脚本`。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start_gui.ps1 -Open
# 或者直接用 start_gui.bat，它内部已经带 -ExecutionPolicy Bypass
```

### 7.6 就绪超时（进程活着但 /api/status 没 200）
现象：`[WARN] 60 秒内没等到 …/api/status 返回 200`。

- 首次启动要加载 ultralytics / OCR，慢一点正常 → `.\start_gui.ps1 -WaitSeconds 180`
- 端口对了但页面 404/500 → 看 `reports/logs/gui_<date>.log`（默认就会写；也看 `.err`）
- 直接浏览器打开提示的那个地址，看 Flask 报错栈更快

### 7.11 启动进程在就绪前就退出
现象：`[ERROR] 服务启动失败：进程在就绪前就退出了`，下面跟着「日志尾部」。

脚本会把 `reports/logs/gui_<date>.log` / `.err` 的最后 15 行贴出来（例如 `ModuleNotFoundError: No module named 'flask'`），
按报错处理即可；`python scripts/doctor.py` 能定位大多数环境问题。

### 7.7 浏览器没自动打开
`-Open` 只是 `Start-Process <url>`（系统默认浏览器）。被组策略/默认浏览器设置拦住时脚本会打印提示，
手动复制横幅里的地址即可。加了 `-NoBrowser` 就不会开（`-NoBrowser` 优先于 `-Open`）。

### 7.8 没有 `.venv` / Python 太旧
```powershell
python --version                 # 3.9 以下先升级
python scripts/bootstrap.py      # 建 .venv 并装依赖
```
启动脚本找不到 `.venv` 时会退回 PATH 里的 `python`（并在 `doctor.py` 里显示 ⚠）。

### 7.9 Ollama 未运行
`doctor.py` 显示 `· Ollama（可选）：未运行`。**这不是故障**：Ollama 只是可选的本地模型加速，
不起也不影响规则路径和模拟模式；要启用就 `ollama serve`。

### 7.10 中文乱码 / 标记变 `[OK]`
控制台编码不是 UTF-8 时，`doctor.py` 会自动把 ✔/⚠/✘ 退成 `[OK]/[WARN]/[FAIL]`（不会崩）。
想看到符号：`chcp 65001`，或在 Windows Terminal 里跑。

---

## 8. 自测

```powershell
.venv\Scripts\python.exe -m pytest tests\test_ops_r875.py -q
```

覆盖：`doctor.py` 的 JSON 结构/退出码/不泄漏 Key；`cleanup_reports.py` 的 dry-run 不删、`--apply` 只删白名单、
`--days 0` 拒绝；`start_gui.ps1` 的契约（BOM、LF、`/api/status`、`-CheckOnly` 实跑不占端口、
用假服务实跑一次确认会打「✔ 服务已就绪」横幅）；`start_gui.bat` 的委派 + r864 老契约。

---

## 9. r875 改动清单

| 文件 | 改动 |
| --- | --- |
| `start_gui.ps1` | 自动挑空闲端口；`/api/status` 就绪轮询 + 醒目横幅；默认写日志（`-NoLog` 关）；`-Open` / `-NoBrowser` / `-CheckOnly` / `-WaitSeconds` / `-LogPath`；失败给可读原因 + 日志尾部 |
| `start_gui.bat` | 委派给 ps1（数字第一个参数仍当端口），ps1 缺失时保留最小兜底实现 |
| `scripts/doctor.py` | 新增：14 项一体检，`--json` / `--strict` / `--no-network` / `--root`，退出码语义 |
| `scripts/cleanup_reports.py` | 新增：默认 dry-run，`--apply` / `--days` / `--json`，白名单 + git 跟踪保护 |
| `tests/test_ops_r875.py` | 新增：上述能力的回归测试 |
| `docs/OPS_r875.md` | 本文 |
