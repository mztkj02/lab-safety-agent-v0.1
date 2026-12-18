# storage sidecar 纯函数 adapter 实现（task-13）

- 日期：2026-12-18
- 分支：`1218noon`
- 实现：`src/storage_sidecar.py`、`tests/test_storage_sidecar.py`
- 状态：**仅纯函数与单测；默认 shadow/off，未接入主流程，未修改任何既有规则输出，未调用模型，未重跑或调参 blind_v1**

## 实现

1. `load_sidecar(path, expected_image_sha, image_size)`：读取 JSON 并校验 `schema_version=storage-sidecar-v1`、sidecar_id、image_sha256、图片尺寸、observations 数组；每个 observation 必须 source/check_type 正确、图像一致、bbox 有效、确定性 observation_id 匹配。重复 observation_id、bbox 越界、SHA/尺寸不符、source 不可信、字段非法均整份拒收。
2. `normalize_tri_state`：仅保留 JSON `True` / `False` / `"unknown"`；`None` 或缺省为 unknown；字符串、数字、容器、自由文本不会被强转布尔。
3. `observation_id`：按 `storage-sidecar-v1 + image_sha256 + source/check_type + zone + 排序后的 subject_instance_ids` 计算稳定 ID；同一输入幂等，改 bbox 或实例集合会生成新 ID。
4. `observation_to_fact`：深拷贝输入 facts，只新增 `storage_observations`，不覆盖既有 items/reagent_checks/inventory 等；若已存在 `storage_observations` 则拒绝覆盖。支持单 observation 或列表形式；不会从自由文本或示例 inventory 补身份。
5. `sidecar_summary`：逐 tri-state 字段统计 total、complete、unknown、confirmed、complete_rate，给 additive shadow 提供字段完整率。

## 测试

- 43 项 sidecar 测试：有效 sidecar、schema/ID/SHA/尺寸/bbox/来源拒绝、ID 确定性及 subject 排序、unknown 保留、只增不改 facts、summary、袋装/密集混放、遮挡未知、非试剂、孤立/无效记录、示例 inventory 不连接。
- 与 GUI 联合：**57 passed**（43 sidecar + 14 GUI）。
- 全量：**943 passed / 2 skipped / 2 xfailed / 3 warnings**。
- `git diff --check` 通过。

## 边界

本实现没有 storage 规则、没有 `evaluate_risk` 接入、没有 sidecar 真实图片采集，也没有通过 additive/atomic-cutover shadow。结构化事实仍需由专用 storage 预检产生。`ehs_023` 不使用示例 sidecar，不得把本实现解释为已完成 shelf 退役或风险验收通过。

## 后续可接活清单

1. **storage schema/adapter 评审与正负例补全**：评审字段与拒绝边界，补人工正负例；不改规则。
2. **189 份 dev additive shadow**：依赖真实 sidecar/adapter 与 storage 规则评审，shelf 保持开启；输出字段完整率、逐样本/逐 observation diff，不宣称迁移成功。
3. **atomic-cutover shadow 与退役复评**：依赖 additive 全部通过；只在 storage-on/shelf-off 比较全部通过后再评审退役。
4. **task-7**：在具备文件 symlink 权限的环境复验 frame 边界。
