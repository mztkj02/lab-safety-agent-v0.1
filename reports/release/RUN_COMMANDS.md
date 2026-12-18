# 运行与复跑命令

以下命令均在项目根目录执行。Release 包没有修改核心代码或验收口径。

## 1. Windows PowerShell

### 1.1 基础环境

干净机器没有 `.venv` 时，先执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
```

已有 `.venv` 时直接安装依赖：

```powershell
Set-Location 'D:\XHHinfo\projects\lab-safety-agent-v0.1'
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

如需流式基准依赖：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-streaming.txt
```

### 1.2 配置模型

```powershell
if (-not (Test-Path 'configs\llm_config.json')) {
  Copy-Item 'configs\llm_config.example.json' 'configs\llm_config.json'
}
notepad configs\llm_config.json
```

填写 `base_url`、`model`、`api_key`。环境变量 `SAFETY_LLM_*` 优先于 GUI/文件配置。不要把 Key 写入报告、截图或发布包。

### 1.3 自检与状态

```powershell
.\.venv\Scripts\python.exe scripts\check_env.py
.\.venv\Scripts\python.exe src\main.py status
```

`check_env.py` 只提供信息性 warning，不能作为严格门禁。安装流式依赖后还应执行：

```powershell
.\.venv\Scripts\python.exe -m pip check
```

### 1.4 模拟模式单图分析

```powershell
.\.venv\Scripts\python.exe src\main.py analyze `
  --input data\synth\synth_ppe_missing_01.jpg `
  --mock
```

模拟输出只用于流程演示，报告会标记 `simulated`，不构成真实识别结论。

### 1.5 启动 GUI

```powershell
.\.venv\Scripts\python.exe src\main.py serve --host 127.0.0.1 --port 8000
```

浏览器打开 `http://127.0.0.1:8000`。也可双击 `start_gui.bat`。

### 1.6 测试

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

这是当前工作树的工程检查，不代替 T11 冻结构建全量回归留档。

## 2. macOS / Linux

```bash
cd /path/to/lab-safety-agent-v0.1
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/check_env.py
.venv/bin/python src/main.py status
.venv/bin/python src/main.py analyze --input data/synth/synth_ppe_missing_01.jpg --mock
.venv/bin/python src/main.py serve --host 127.0.0.1 --port 8000
```

## 3. Streaming / acceptance 复跑

### 3.1 Acceptance runner

```powershell
.\.venv\Scripts\python.exe scripts\run_acceptance.py `
  --input data\web_video\video_ppe_persist.mp4 `
  --out reports\acceptance\release_rerun `
  --run-id ppe_realtime_release `
  --weights models\yolo11n.pt `
  --expect-event ppe_missing `
  --gt-ppe-start 3 `
  --realtime
```

该命令使用 benchmark GT PPE labels，只验证 person 检测 + tracking/rules/event gate，不验证真实 PPE 识别准确率。

### 3.2 Streaming benchmark

```powershell
.\.venv\Scripts\python.exe scripts\benchmark_streaming.py `
  --video data\web_video\video_ppe_persist.mp4 `
  --detector yolo `
  --weights models\yolo11n.pt `
  --out reports\streaming\release_rerun `
  --realtime
```

慢路径仍为 simulated sleeps；结果不能替代真实 VLM/OCR/化学相性能或准确率验收。

## 4. ChemEq25 opt-in（非默认）

仅当明确需要试验 combined router 时启用：

```powershell
$env:SAFETY_LAB_YOLO_EXPERT_ROUTER = '1'
$env:SAFETY_LAB_YOLO_EXPERT_CONFIG = 'models/lab_items_yolo.expert_router_chemeq25.json'
```

注意：

- 当前配置中的权重路径包含本机绝对路径；迁移到其他机器前必须改写并验证。
- 该配置实际是 base90 + ChemEq25 的并集 ensemble，不是互斥 router。
- blind_v1 FAIL 后保持 opt-in，不得晋升默认。

## 5. 禁止执行的复跑

- 不要对 `reports/risk_parallel/real_ehs_blind_v1/` 改标签、阈值、提示词或规则后重跑。
- 不要把 `test_nodup` 再当独立确认集；它已用于弱类选择。
- 不要用旧 90 类划分的 0.9161 mAP@50 作为当前独立结果。
- 不要在未授权/未裁决的 EHS 图像上对外发布或作为最终验收集。
