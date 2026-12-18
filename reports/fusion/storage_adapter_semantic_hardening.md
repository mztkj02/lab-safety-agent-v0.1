# storage adapter 语义残留修复（task-18）

- 日期：2026-12-18
- 分支：`1218noon`
- 范围：`src/storage_sidecar.py`、`tests/test_storage_sidecar.py`；纯函数、shadow/off，不接主流程，不跑 blind_v1

## 修复

1. `zone.location`：除精确 unknown 黑名单外，拒绝 `unknown area`、`N/A`、`未知区域`、`看不清` 等不可定位区域；`unknown` 前缀和含“未知”的 location 不进入可信 storage。
2. `source_image`：统一 `strip()` 后校验非空并用于 observation/facts/上下文绑定；纯空白 source_image 拒绝，带首尾空白的合法路径归一化。
3. bbox 数值归一：120 与 120.0 生成相同 observation_id；同一观察不会因 int/float 写法不同而被重复计数。
4. observation 字段白名单：仅允许 schema 字段，拒绝 `spill_or_obstruction`、`status`、`unexpected_flag` 等未声明字段透传。

## 验证

- sidecar：**64 passed**（原 53 + 新 11 项语义/重复 ID/未知字段测试）。
- 轻量复核指出的 R1 旁路已关闭；无生产 storage hook、无 shelf 退役、无真实 sidecar 验收宣称。

## 后续可接活清单

1. 按同一白名单复核 nested `per_container_labels` 与 produced_by 元数据边界。
2. 用 task-17 的 provenance 设计实现受控 runner 与验签/release registry，之后才允许真实 sidecar 进入。
3. 真实 sidecar 到位后重跑 189 份 additive diff 和人审正负例；当前真实 observation=0，不能宣称通过。
