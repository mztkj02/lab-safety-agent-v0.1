别整替 B 的 `pipeline.py`：以 A 为基线，只改一处接入。

1. 先确认 A 测试全绿并保存 golden；补 streaming/sensor/focused/timestamp 契约测试，锁定字段、顺序、时间戳单位/时区、chunk 边界。
2. 加开关 `RISK_FORECAST_ENABLED=false`；在原结果生成后、序列化前调用新 `risk_forecast/calibration`，仅追加新字段，不改旧字段、输入和状态；独立 `try/except`＋超时，失败降级返回 A 原结果并记日志。
3. 单提交合入，跑 A 回归＋B 新测试；灰度确认仅多附加字段后再开开关。

回滚：先关开关即恢复 A；代码异常则 revert 该提交，新模块保留不用。