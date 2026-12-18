# storage precheck pilot artifacts

本目录只保存 task-29 的小批量 storage 预检 **pilot** 产物（candidate-only / shadow-only）。
完整说明与结论见 [storage_pilot_report.md](../storage_pilot_report.md)；runner 见 [storage_precheck_pilot.py](../../../scripts/storage_precheck_pilot.py)。

> 非 189 additive 验收、非 provenance_verified、非 release、非 cutover；shelf 保留且继续 HOLD。
> 未运行 blind_v1；未提交 git；未打印或保存 API Key。

## runs

| run_id | 状态 | 说明 |
|---|---|---|
| `sp-20261218T182125Z-d8409488` | `completed_no_valid_sidecar` | 首轮 runner 参数错误：3 张图均在 provider 调用阶段被 HTTP 400（GLM code 1210，`max_tokens` 超出 `[1,1024]`）拒绝；0 valid sidecar/obs；rejection 证据保留。 |
| `sp-20261218T182234Z-2d663adf` | `completed_all_valid` | 正式轮：3 张真实 EHS 试剂柜照片 → 3 个有效 `storage-sidecar-v1` / 3 条真实 observation → 现有 `load_sidecar` / `evaluate_storage_shadow` 复核通过；字段完整率 24/24=100%；shadow candidates=0（3 条均 `not_confirmed`）。 |

正式 run 目录内：

- `manifest.json`（`storage-pilot-run-manifest-v1`，未签名 pilot 清单）、`summary.json`、`output-schema.json`
- `raw/`：provider 原始响应及 content 原文
- `payload/`：严格解析后的 `storage-precheck-output-v1` 结构化 payload
- `prompts/`：模板与逐图 rendered prompt
- `sidecars/`：经现有 adapter 校验的 `storage-sidecar-v1`
- `shadow/`：`evaluate_storage_shadow` 输出
- `rejections/`：非 valid 项的拒收记录（正式轮为空）

## 复跑

在项目根目录执行：

```powershell
.venv\Scripts\python.exe scripts\storage_precheck_pilot.py --dry-run
.venv\Scripts\python.exe scripts\storage_precheck_pilot.py --max-retries 2 --rate-limit-retries 2 --sleep-between 2.0
```

每次真实运行生成新的 `run_id` 与 `runs/<run_id>/`，不覆盖旧产物；最多 3 张图；按真实图片字节 SHA 与路径双重拒绝 `blind_v1`。
