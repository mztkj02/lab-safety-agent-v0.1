# storage sidecar 入口校验统一修复（task-15 后续）

- 日期：2026-12-18
- 分支：`1218noon`
- 输入：`reports/fusion/storage_schema_review.md`、`reports/fusion/storage_negative_probe.md`
- 范围：`src/storage_sidecar.py`、`tests/test_storage_sidecar.py`；不接主流程、不改规则/阈值、不跑 blind_v1

## 修复前 blocker

`observation_to_fact` 的单条/列表入口只做 tri-state 和 subject_instance_ids 归一化，未复用 `_normalize_observation`。实测可将 `source=vlm`、`check_type=label`、任意 observation_id、无 zone 的记录写入 `storage_observations`，而同类记录在 `load_sidecar` 中会被拒绝；列表还没有 duplicate ID 检查，显式 `observation_to_fact(facts, None)` 会把 facts 误当作 observation。

## 修复内容

1. `observation_to_fact` 现在要求关键字上下文：`image_sha256`、`source_image`、`image_size`，逐条复用与 `load_sidecar` 相同的 `_normalize_observation`。
2. 列表入口增加 `seen_ids`，重复 observation_id 整批拒绝；单条与列表走同一 source/check_type/zone/bbox/确定性 ID/图像绑定校验。
3. 单条省略形式只有首参确实像 observation（含 source/check_type/zone 字段）才接受；`observation_to_fact(facts, None)` 现在明确报 `observations is required`，不会静默重置 facts。
4. `facts.source_image` 若存在必须与 `source_image` 上下文一致；sidecar 的 `image_sha256` 仍要求为真实图像 SHA，纯函数不会凭空声称验证了图片字节。
5. `_zone` 拒绝 `unknown/unclear/unspecified/未知/不详/无法确定` 等不可定位 location；合法 bbox 仍必须在 image_size 范围内。
6. 深拷贝和只增 `storage_observations` 的行为保留；已有 `storage_observations` 仍拒绝覆盖。

`produced_by` 只是元数据，本修复没有把自声明的 model/agent 当作可信生产链证明；真实 source 仍需由受控生产链提供。

## 测试

- sidecar：**53 passed**（原 43 + 新 10 项负例/边界）。
- 全量：**953 passed / 2 skipped / 2 xfailed / 3 warnings**。
- 负例实测：`source=vlm`、`observation_id=obs_arbitrary`、`check_type=label` 现在返回 `SidecarError: observations[0]: source must be 'storage_precheck'`。
- `git diff --check` 通过。

## 后续可接活清单

1. 复核统一入口与 `load_sidecar` 的负例矩阵，确认 no bypass。
2. 受控 provenance/真实图绑定设计与 sidecar 版本冲突处理（不能把 produced_by 自声明当授权）。
3. storage rule 的 shadow-only 实现与人工正负例；之后才可做 189 份 dev additive shadow。
4. shelf 退役仍需 additive + atomic-cutover 全门通过，当前继续 HOLD。
