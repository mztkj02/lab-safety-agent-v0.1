# observation_to_fact 未验证观察旁路负例

- 日期：2026-12-18
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 分支 / HEAD：`1218noon` / `2d8b833`
- 范围：仅直接调用 `src/storage_sidecar.py` 的纯函数；未修改 `src/`、`tests/`，未运行 `blind_v1`，未调用模型或网络。

## 结论

**负例成立。当前可以绕过 `load_sidecar`，把未验证观察写入 `facts["storage_observations"]`。**

对一条同时具有 `source="vlm"`、`observation_id="obs_arbitrary"`、`check_type="label"` 且无 `zone` 的记录：

| 调用 | 实测结果 |
| --- | --- |
| `observation_to_fact({}, obs)` | **接受**；返回含一条记录的 `storage_observations` |
| `observation_to_fact(facts, [obs])` | **接受**；保留原 facts，并加入同一条 `storage_observations` |
| `load_sidecar(..., observations=[obs])` | **拒绝**；`SidecarError: observations[0]: source must be 'storage_precheck'` |

两种 `observation_to_fact` 形式都保留了非法的 `source`、`check_type`、任意 ID 和缺失 zone，只补充了三态字段的 `"unknown"` 默认值及 `subject_instance_ids=[]`。这些默认值不是来源、图像、区域或 ID 验证。

## 可复现探针

以下代码可在项目根目录直接运行；临时 sidecar 在系统临时目录创建并自动删除，不依赖测试套件：

```python
import copy
import json
import tempfile
from pathlib import Path

from src.storage_sidecar import load_sidecar, observation_id, observation_to_fact

image_sha = "a" * 64
obs = {
    "source": "vlm",
    "observation_id": "obs_arbitrary",
    "check_type": "label",
    "source_image": "probe.jpg",
    "confidence": 0.99,
    "chemical_reagent_present": True,
    "evidence": "unverified probe observation",
}
facts = {"case_id": "negative_probe", "nested": {"kept": True}}

single = observation_to_fact({}, obs)
listed = observation_to_fact(facts, [obs])
assert single["storage_observations"][0]["observation_id"] == "obs_arbitrary"
assert listed["storage_observations"][0]["source"] == "vlm"
assert listed["case_id"] == "negative_probe"
assert listed["nested"] == {"kept": True}

def load_one(raw):
    sidecar = {
        "schema_version": "storage-sidecar-v1",
        "image_sha256": image_sha,
        "sidecar_id": "ssc_" + image_sha[:16],
        "source_image": "probe.jpg",
        "image_width": 100,
        "image_height": 100,
        "observations": [raw],
    }
    with tempfile.TemporaryDirectory(prefix="storage-negative-probe-") as tmp:
        path = Path(tmp) / "sidecar.json"
        path.write_text(json.dumps(sidecar), encoding="utf-8")
        return load_sidecar(path, image_sha, (100, 100))

try:
    load_one(obs)
    raise AssertionError("invalid raw observation was unexpectedly accepted")
except Exception as exc:
    assert type(exc).__name__ == "SidecarError"
    assert str(exc) == "observations[0]: source must be 'storage_precheck'"

print("NEGATIVE_PROBE: PASS")
```

本次实跑输出为 `PROBE_ASSERTIONS: PASS`。返回的单条形式核心内容为：

```json
{
  "storage_observations": [
    {
      "source": "vlm",
      "observation_id": "obs_arbitrary",
      "check_type": "label",
      "source_image": "probe.jpg",
      "confidence": 0.99,
      "chemical_reagent_present": true,
      "evidence": "unverified probe observation",
      "co_storage_observed": "unknown",
      "same_storage_zone": "unknown",
      "mixed_storage_observed": "unknown",
      "segregation_visible": "unknown",
      "disordered_accumulation_observed": "unknown",
      "bagged_containers_mixed": "unknown",
      "zone_visibility_sufficient": "unknown",
      "subject_instance_ids": []
    }
  ]
}
```

返回中**没有 `zone` 字段**，非法来源、类型和任意 ID 均原样保留。

## load_sidecar 逐步对照

为排除“仅因第一项 source 失败而掩盖后续条件”的解释，本次从同一 payload 逐步修正字段并直调 `load_sidecar`。实跑输出为 `STEPWISE_ASSERTIONS: PASS`：

| 变体 | 结果 |
| --- | --- |
| 原始负例 | 拒绝：`observations[0]: source must be 'storage_precheck'` |
| 仅将 source 改为 `storage_precheck` | 拒绝：`observations[0]: check_type must be 'storage'` |
| 再将 check_type 改为 `storage` | 拒绝：`observations[0]: zone must be an object` |
| 再加入有效 zone/bbox，保留 `obs_arbitrary` | 拒绝：`observations[0]: observation_id must be deterministic (obs_68b63e9f7b5bd645)` |
| 全部修正并使用上述确定性 ID | **接受**，作为探针有效对照 |

有效对照使用 `zone={"location":"lower shelf","bbox_xyxy":[1,2,30,40]}`，图像尺寸 `100x100`，ID 由 `observation_id(image_sha, zone, [])` 生成。

## 代码证据

- `src/storage_sidecar.py:123-137`：`load_sidecar` 使用的 `_normalize_observation` 强制 `source=storage_precheck`、`check_type=storage`、有效 zone/bbox 和确定性 ID。
- `src/storage_sidecar.py:193-195`：`load_sidecar` 对每条记录调用上述完整校验。
- `src/storage_sidecar.py:202-238`：`observation_to_fact` 是另一个公开入口，但只调用 `normalize_tri_state` 与 `_subject_ids`，随后直接写入 `result["storage_observations"]`；没有调用 `_normalize_observation`。
- `tests/test_storage_sidecar.py:258-272`：已有测试证明 `load_sidecar` 拒绝任意 ID、`source=vlm`、`check_type=label`；但 `observation_to_fact` 的现有正例测试没有经过同样的负例矩阵。

## 是否冲突设计

**是，若 `observation_to_fact` 可作为进入 reasoning facts 的公开 adapter，它与设计的安全边界直接冲突。**

- `reports/fusion/storage_sidecar_design.md:11` 要求 sidecar 只由专用视觉 storage 预检产出；`:75-80` 限定可信来源、固定 check_type 和有效 zone/bbox；`:96-112` 要求确定性 ID；`:131-142` 将来源、类型、ID、bbox 和图像绑定列为 confirmed 的必要条件。
- `reports/fusion/ehs_023_storage_rule_proposal.md:68-73` 要求专用可信来源、storage/label 分轴和可定位区域；`:129-140` 明确禁止孤立记录及通用来源直接升格。
- `reports/fusion/storage_sidecar_adapter_impl.md:10-13` 描述了完整加载校验和 facts 转换两个功能，但没有说明后者会跳过前者；因此调用者很容易把 `observation_to_fact` 当成同一 adapter 的合法入口。

当前负例只有 `chemical_reagent_present=true`，其余必要关系字段为 unknown，所以在严格实现全部 AND 条件的未来规则下，**这一条特定记录本身不应直接形成 confirmed storage**。但这不能消除旁路：同一入口也会接受把其余三态字段填成攻击者/未验证 VLM 所需布尔值的记录；准入边界应在事实进入 `storage_observations` 前成立，而不能依赖每个下游消费者重新验证。

## 最小修法建议（本次未改代码）

让 `observation_to_fact` **复用 `_normalize_observation`，不要另维护一套较弱校验**。由于确定性 ID、bbox 边界和源图绑定无法仅凭当前 observation 验证，需给转换函数增加必要的上下文参数：

```python
observation_to_fact(
    facts,
    observations,
    *,
    image_sha256,
    source_image,
    image_size,
)
```

逐条以与 `load_sidecar` 相同的 `image_sha256 / source_image / width / height / index` 调用 `_normalize_observation`，再将结果写入 facts。单条简写形式同样必须传这些关键字参数。这样可以保持现有“深拷贝、只增 storage_observations、不覆盖旧 facts”的行为，并拉齐两个入口的**单条字段校验**；完整关闭列表与生产链边界还需下节的补充措施。

仅补 `if source != ...` 或 `if "zone" not in obs` 不是完整修复：当前函数没有图像 SHA、尺寸和期望源图，仍无法验证确定性 ID、bbox 越界及图像错挂。若短期不能改签名，应先把该函数限制为内部、仅接收已经验证且不可伪造类型的 observation；不能继续把普通 dict 当作已验证输入。

建议随后补与本报告同构的单条/列表负例测试，并保留一个全字段有效对照；本任务按要求未修改测试。

## 交叉确认

`storage-schema-review` 已交叉确认：**负例成立，定级为 blocker**。其确认两种调用形式都绕过了 `load_sidecar` 的 source/check_type/source_image/zone/deterministic ID 校验，且现有 `tests/test_storage_sidecar.py:258-272` 只覆盖 load 入口、未覆盖 adapter 旁路。

评审认为“复用 `_normalize_observation` + 图像上下文”是必要且方向正确的核心修复，但完整关闭边界还必须考虑：

1. 列表级拒绝重复 `observation_id`，与 `load_sidecar` 的整份拒收语义一致。
2. 用独立 sentinel 区分“省略第二参数的单条简写”与“显式传入 `None`”，避免将第一个 facts 参数重解释为 observation。
3. 将 observation 与 `facts.source_image`、当前图像哈希绑定，不能只接受调用者另传且彼此可能不一致的上下文。
4. confirmed 路径拒绝 `zone.location="unknown"`；生产可信度不能仅凭可自声明的 `produced_by` 字段。
5. 规则端仍做 defense-in-depth 的全部 AND 校验，并在 `identity_verified is not True` 时禁止配伍禁忌推断。

因此，本报告给出的签名调整是**针对本次未验证 dict 旁路的最小核心修法**，不是对完整可信生产链的充分性声明。完整交叉评审见 `reports/fusion/storage_schema_review.md`：其 §3.1 引用本 probe 与逐步门控证据，§3.2 补全布尔命中但仍有任意 ID、非法 bbox、错误源图的可复现输入，结论为 BLOCKER。
