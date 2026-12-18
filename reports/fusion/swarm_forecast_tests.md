# RISK_FORECAST_ENABLED 可选接线测试报告

- 日期：2026-12-18
- 分支：`1218noon`（HEAD `3dd9d0b`）
- 范围：只新增测试与报告，**未改生产源码，未提交**。
- 被测接线：`src/pipeline.py:254-262`（`analyze()` 报告落盘前的可选后处理）。

## 新增测试

`tests/test_risk_forecast_integration.py`（5 个用例，含异常路径参数化）

| 用例 | 覆盖点 | 关键断言 |
| --- | --- | --- |
| `test_forecast_is_skipped_when_env_unset` (L96) | 1) 默认无 env 不写预测 | 使用 `is_simulated=False` 的离线 LLM 隔离出“仅 env 开关”这一条件；spy 证实 `RiskForecaster.load/forecast` 均未被调用；`report.risk_forecast == {}`、`report.config` 无 `risk_forecast` / `risk_forecast_error`；落盘 JSON 同上 |
| `test_simulated_llm_skips_forecast_even_when_env_enabled` (L116) | 2) mock/simulated 即使 env=1 也不运行 | `force_mock=True`、`RISK_FORECAST_ENABLED=1`；确认真实 `MockLLM` 的 `is_simulated is True`；spy 证实 load/forecast 调用次数均为 0；顶层为空且 config 无预测键 |
| `test_enabled_forecast_populates_report_and_config_without_changing_findings` (L135) | 3) 可选成功同时写顶层与 config，且不改 findings | 先跑无 env 对照，再开 env 跑同一输入；spy 捕获真实 `RiskForecaster.load(...).forecast(...)` 的入参与结果；`report.risk_forecast == report.config["risk_forecast"] == spy结果`，`risk_forecast_error` 不存在；传给预测器的 findings、最终 `report.findings`、落盘 JSON 的 findings 与对照报告完全一致；落盘 JSON 顶层与 config 的预测值也一致 |
| `test_forecast_failure_records_error_and_still_saves_report` (L172)，参数 `load` / `forecast` 各一次 | 4) 异常时写 `config.risk_forecast_error` 且原报告仍保存 | 分别让 `RiskForecaster.load` 与 `.forecast` 抛 `RuntimeError`；`analyze()` 不抛出；`report.config["risk_forecast_error"] == "RuntimeError: ..."`，顶层为空且 config 无 `risk_forecast`；落盘 JSON 保留同样错误与和对照一致的 findings，`config.risk_forecast_error` 也在 JSON 中；`.md` 报告文件仍生成 |

### 测试实现说明

- 全部离线：`tests/test_risk_forecast_integration.py:27` 的 `OfflineApiLLM(MockLLM)` 只把 `mode` 声明为 `api`（使 `is_simulated=False` 以进入可选分支），响应仍来自 MockLLM；无网络请求。
- spy 打在 `risk_forecast.RiskForecaster.load/forecast` 类方法上，因为 `analyze()` 内是 `from risk_forecast import RiskForecaster`。
- autouse fixture 每个用例前清除 `RISK_FORECAST_ENABLED`，并用 `monkeypatch` 控制，避免本机环境或 `.env` 干扰默认分支。
- 每个用例把 `pipeline.project_root` 指向 tmp_path（与现有传感器集成测试一致），避免读取仓库里可能存在的传感器事件文件。

## 结论

发现一处语义细节：`AnalysisReport.risk_forecast` 的 dataclass 默认值就是 `{}`，且 `models.to_dict()` 始终序列化 `"risk_forecast": self.risk_forecast`。因此“默认无 env 不写 report.risk_forecast”在落盘 JSON 中表现为：

- `json["risk_forecast"] == {}`（键仍存在）；
- `json["config"]` 中没有 `risk_forecast` 键。

测试按这一实际约定断言。若要求落盘 JSON **完全省略**顶层 `risk_forecast` 键，需要改 `models.py` 的生产序列化逻辑，超出本次“只写测试、不改生产源码”的范围。其余三个要求均按字面覆盖并通过。

## 运行结果

工作目录：`D:\XHHinfo\projects\lab-safety-agent-v0.1`

```text
> .\.venv\Scripts\python.exe -m pytest tests/test_risk_forecast_integration.py -q
.....                                                                    [100%]
5 passed in 0.82s
```

```text
> .\.venv\Scripts\python.exe -m pytest tests/test_gui.py tests/test_env_config.py -q
..............                                                           [100%]
14 passed in 0.35s
```

- 新测试：5 passed（4 个测试函数，异常路径参数化 2 次）。
- 相关回归：`tests/test_gui.py` 8 passed，`tests/test_env_config.py` 6 passed，合计 14 passed。
- 生产源码校验：`git diff --stat -- src` 输出为空；本次新增仅 `tests/test_risk_forecast_integration.py` 与本报告。
- 未执行 git commit。

## 未覆盖 / 边界

- 未覆盖 env 的其它真值写法（`true/on/yes`、大小写/空白）与假值写法（`0/off/空串`）；本次只按任务覆盖“无 env”和 `1`。
- 未调用真实视觉模型 API；成功/异常分支用声明为非模拟的离线测试替身进入，预测本身使用的是仓库现有 `models/risk_forecast.json` 与真实 `RiskForecaster`。

## 交叉检查回执（swarm-gui-regression）

2026-12-18 直接请 `swarm-gui-regression` 做只读交叉检查，回执：**通过（无 GUI 行为/隔离问题）**。回执时仓库 HEAD 为 `b469816`，其未改任何文件。

- 同进程复跑：`.\.venv\Scripts\python.exe -m pytest tests/test_risk_forecast_integration.py tests/test_gui.py -q` → `13 passed in 0.59s`（5 新 + 8 GUI，顺序同进程，隔离正常）。
- 更早单独复跑：`tests/test_gui.py -q` → `8 passed in 0.29s`。未独立复跑 `tests/test_env_config.py`（本报告中的 6 passed 仍来自本 agent 的运行）。
- 跑后校验：`git diff --stat -- src` 为空；`git status --short -- src tests/test_gui.py ui/index.html` 为空；新测试只在 `tmp_path` 下写报告。
- 隔离确认：新文件未动 `ui/index.html` / `tests/test_gui.py`，不 import 前端；env 用 autouse `monkeypatch.delenv`（新测试 L33-36）+ 用例内 `setenv`，类方法 patch 在 `RiskForecaster.load/forecast` 上由 monkeypatch 自动还原；`pipeline.llm = OfflineApiLLM()`、`pipeline.project_root = tmp_path` 只改局部实例；无模块级可变状态被写出。不会破坏 GUI 测试。
- 默认 off 语义确认（读代码 + 测试通过）：`src/pipeline.py:254` 的门是 `env 真值 AND not getattr(self.llm, "is_simulated", False)`；env 未设直接跳过，不 `from risk_forecast import RiskForecaster`，不 load/forecast。`src/models.py:142` 的 `risk_forecast: Dict = field(default_factory=dict)` 与 `:201` 的 `to_dict()` 永远带 `"risk_forecast"`，因此落盘 JSON 顶层是 `{}`（键存在），`config` 无 `risk_forecast` / `risk_forecast_error` 键；本报告前述“语义细节”与生产代码一致。新测试 `test_forecast_is_skipped_when_env_unset` 用 `is_simulated=False` 的 `OfflineApiLLM` 隔离 env 闸门，L104-106、111-113 断言完整。
- 无阻塞问题，无需改生产源码；本报告自述边界（只测 env 未设 / `"1"`）准确。
- 非阻塞补充：`tests/test_gui.py` 的 8 个用例在其审查范围内属于静态/配置回归，不是浏览器行为测试；新测试与 GUI 的相关性已确认在“同进程不污染”层面。
