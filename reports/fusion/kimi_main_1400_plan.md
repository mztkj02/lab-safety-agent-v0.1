1. **先固定可复现基线与漏报清单（0–15 min）**：在干净 `1218noon@68725f6` 重跑全量测试及 `blind_v1`，导出全部漏报样本 ID、原图/帧、预测与 GT，按遮挡、小目标、化学式解析、时序漏检分桶。验收：仍为 `844 passed/2 xfailed`，得到可校验的 `failure_manifest`；禁止用调阈值直接宣称修复。

2. **打通 DSH 的 Kimi Code 仲裁通道，但隔离默认链路（15–35 min）**：用可用的 Kimi Code 直连完成 `kimicode` provider 最小注册，在独立配置/分支跑 20 条盲样冒烟。验收：`provider list` 可见、20/20 返回符合 schema、含 request/response/耗时/重试审计日志；不得切换生产默认 provider，也不得改写既有仲裁标签。

3. **处理授权阻断并限定 blind_v2 用途（并行推进）**：向授权人提交具体请求：确认 105 条争议仲裁范围、临时 `yes89/partial36/no22` 的使用权限及冻结条件。验收：拿到带时间戳的书面授权/ticket；若仍未授权，则只输出 **candidate/unfrozen** 报告，不冻结数据集、不发布新通过率。

4. **针对最大漏报分桶做一个最小修复并设硬门禁（35–60 min）**：只改最大根因对应的一处逻辑，随后重跑漏报子集、全量测试、ChemEq25 独立 test 和流式基准。验收：全量仍 `844 passed/2 xfailed`，`mAP50 ≥0.9859`、FPS 无明显回退，并报告 `blind_v1` 漏报率的绝对下降及逐样本消除清单；未达门禁即回滚，保留诊断结果。
> Lead note: item 1's request to rerun blind_v1 is rejected — blind_v1 is frozen and must not be rerun/tuned. Use only the already-saved failure manifest/metrics. Do not change DSH live provider config; keep Kimi Code via direct API for now.
