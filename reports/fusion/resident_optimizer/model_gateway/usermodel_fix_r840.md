# 用户模型接入断点修复 + 融合测试回归 r840

- 时间：2026-12-21（Asia/Shanghai）；负责人：`usermodel-fix-r840`；**未 commit**。
- 写范围：`src/bbox_fusion.py`、`src/model_gateway.py`（仅 `add_user_model` 的 `**extra`，lead 单独授权）、
  `scripts/fusion_eval_r816.py`、`tests/test_bbox_fusion_r816.py`、`tests/test_usermodel_flow_r839.py`、本报告 +
  同目录 `usermodel_fix_r840_config_check.json` / `usermodel_fix_r840_pytest.txt`。
- **未改** `app/server.py` 与 `ui/index.html`。G4/G6 的 API 侧修复由 `gui-refresh-r838` 并发完成（server 落盘 08:42:59）；
  本文件只同步了测试期望并复跑，不冒领 server 改动。
- 真 config 未改：`configs/fusion_sources.json`（07:56:03）、`configs/model_registry.json`（01:53:23）mtime 不变；
  `user_models=[]` 仍为空。

## 0. 结论（TL;DR）

| 项 | 状态 | 修在哪 | 回归 |
|---|---|---|---|
| config 默认复算 .6858→**.8451** | ✅ 修好 | `scripts/fusion_eval_r816.py`（`load_source_files`/`load_predictions` 动态读 config） | 19 passed（bbox） |
| G1 仅 vision 的 registry 模型被 bbox_fusion 拒绝 | ✅ 修好 | `src/bbox_fusion.py::_registry_entries` 接受 `vision` 或 `bbox` | 原 xfail → pass |
| G2 停用 registry 模型后预测键仍以 .3 进 WBF | ✅ 修好 | `_registry_entries` 不再丢 disabled 条目；`fuse_sources` 按 `enabled=false` 跳过 | 原 xfail → pass |
| G4 config user_models 被标 builtin | ✅ 修好 | `bbox_fusion.add_user_model` 落盘 `source_type="user"`；server 另有 `user_added` 兜底 | 原 xfail → pass |
| G6 registry 名 `user_registry:<id>` 与运行时 `<id>` 不一致/重复 | ✅ 修好（gui-refresh） | `app/server.py`：name=`<id>`、前缀归一后去重 | 原 xfail → pass |
| G7 `add_user_model(**discovered)` TypeError | ✅ 修好 | `src/model_gateway.py::add_user_model(..., **extra)` 吞掉展示字段 | 原 xfail → pass |
| G3 「模型设置」保存的视觉模型不进融合 | ❌ 仍未修 | 需 server 设置保存路径写 registry/config（不在本任务范围） | 保留 1 个 strict xfail |
| G5 GUI 只读、无在线开关 | ❌ 未变 | `weights_editable=false`、无在线编辑端点（gui-refresh/后续） | 无 xfail，见 r839 报告 |

**四文件合并结果：71 passed, 1 xfailed**（G3）；另 GUI/gateway 关联子集 **86 passed**。

## 1. config 默认复算：动态加载 enabled sources（含 vlm_v3、kimi_vlm）

### 根因
`scripts/fusion_eval_r816.py` 原来只认静态 `SOURCE_FILES` 的 6 个 r816 源（deepseek_vlm / coco_yolo_ens /
grounding_dino / owlv2 / yolo_world / ctg2_yolo11s）。config 已切到 r836 四源配方后，`load_predictions()`
没有加载 `vlm_v3` 与 `kimi_vlm`，`fuse_sources(preds)` 里这两个源没有预测 → 只剩 deepseek_vlm+owlv2 参与，
实得 AP50=.6858，而 config 写的是 .8451。

### 改动（`scripts/fusion_eval_r816.py`）
- 新增 `load_source_files()`（:184）：读 `configs/fusion_sources.json`（经 `bf.load_config()`），按 config 顺序收
  `enabled != false and not excluded and preds_path 存在` 的源，相对路径按仓库根解析；`accept_any_label` /
  `label_filter in (any, *)` 映射到 `any_label`。**legacy `SOURCE_FILES` 仍作兜底**（保留 r813 anchors 与
  disabled 探索源的可复现性），同名 config 条目覆盖 legacy。
  - 本次实载 8 源：legacy 6 + `vlm_v3`（`reports/fusion/vlm_bbox_pilot15_r798/boxes_v3_container.json`，69 框）+
    `kimi_vlm`（`reports/fusion/resident_optimizer/fusion/results_kimi_r836/kimi_boxes_pilot15_r836.json`，164 框）。
  - 格式适配：原 `load_pred_file` 已兼容 `{items:[{sample_id, boxes:[{xyxy,confidence,label}]}]}`（VLM/v3）、
    `{xyxy,conf,label}`（Kimi 转换版）、`[x1,y1,x2,y2,conf,label]`（OWLv2/GDINO 列表）与 COCO 原生标签。
- `load_predictions(names=None)`（:218）：默认加载 `load_source_files()` 全部（= legacy 6 + config enabled 新源）；
  `names` 显式传入仍可按名强载（探索 disabled 源）。**不再只认 `SOURCE_FILES`**。
- `EXPECTED_SINGLES` 增加新源（均为 runtime 实算）：`vlm_v3` AP50 .6480 / TP48 / 69 框；`kimi_vlm` .6497 / TP57 / 164 框。
- `main()`：`source_files = load_source_files()` 驱动数据打印、singles、`result["sources"]`；config default 改用
  `bf.fuse_sources(preds, ...)`（全部已载 preds，disabled/excluded 由 `fuse_sources` 跳过）；`ok` 除 AP50 外
  同时核对 `exploratory_pilot15.config_default.tp=63` 与 `.preds=252`；打印 expected AP50/TP/preds。
- 顶部 docstring 由「No Kimi」改为 r836 口径（含 Kimi、搜索仍为 r816 no-Kimi 基线搜索；r836 搜索在
  `results_kimi_r836/`）。

### 实测（`python scripts/fusion_eval_r816.py --skip-search --out .../usermodel_fix_r840_config_check.json`）
```
[config] enabled=['deepseek_vlm', 'owlv2', 'vlm_v3', 'kimi_vlm']
         AP50=0.8451 TP=63 preds=252 (expected AP50=0.8451 TP=63 preds=252) ok=True
[verify] singles_ok=True anchors_ok=True config_default_ok=True total_ok=True
```
- `config_default`：AP50 **.8451**，TP **63**/71，preds **252**，FP 189，recall .8873，precision .25；
  与 `exploratory_pilot15.config_default` 完全一致。
- 5 个 r813 anchors 仍全对：.7229(TP61/preds942)、.7411(61/980)、.7229(60/995)、.7272(60/980)、.7246(61/977)；
  singles 8/8 对（含新源）。
- 性质不变：pilot15 in-sample exploratory，**不是独立验收**。

## 2. G1：registry 仅 `vision` 能力的用户模型进入 bbox_fusion

- 根因：`model_gateway` 对 `{"vision","bbox"}` 任一即置 `fusion_source`（`add_user_model` / `fusion_sources_from_registry`），
  真实发现到的 Ollama `qwen2.5vl:3b` caps=`["vision","risk"]`；`bbox_fusion._registry_entries` 却硬性 `if "bbox" not in caps_l: continue`。
- 修法（`src/bbox_fusion.py:703-719`）：`if not ({"bbox","vision"} & set(caps_l)): continue`。
  同时把 `fusion_source` 过滤改成「**显式 `False` 才排除**，缺省视为可入」——与 `fusion_sources_from_registry`
  （`fs is False` 才 skip）口径一致，避免手写 registry 漏写 `fusion_source` 时 gateway 收、runtime 拒。
- 结果：`load_sources` 含该源（weight .3、enabled、untested、origin=registry）；`fuse_sources` 中真实参与 WBF（count_norm 按 K 计入）。
  `bbox_fusion` 单测新增：`vision_only` 进入 `load_sources`/`active_sources`，并与 builtin 融合成 1 框、conf=(.9×1.0+.6×.3)/1.3、K=2。

## 3. G2：停用 registry 用户模型的预测键不再以 .3 重新进入 WBF

- 根因链：`_registry_entries` 把 `enabled=false` 条目丢掉 → `load_sources` 无此名 → `fuse_sources` `by_name.get(name)` 为 None →
  走「未知预测键按默认 `user_model_weight=.3` 加入」分支。config `user_models` 路径没这问题，是因为禁用条目仍在 `load_sources`。
- 修法（`src/bbox_fusion.py:710-719`）：**`_registry_entries` 不再按 enabled 过滤**，disabled（且 vision/bbox、未显式 fusion_source=false）
  条目保留在 `load_sources`，`enabled=False`；`fuse_sources` 原有 `if not spec.enabled or spec.excluded: continue` 即跳过其预测键。
  `active_sources()` 仍只返回 enabled 且未 excluded 的源；`available_sources()` 仍按权重/预测路径判可用。
- 行为变化（有意）：`load_sources()` 现在会列出 disabled 的 registry 条目（带 `enabled=false`），消费者要「生效源」请用
  `active_sources()`。`test_registry_auto_discovers_user_bbox_models` 与 `test_usermodel_flow_r839` 的旧断言（期望 disabled
  不在 load_sources）已按新语义更新为：仍在 load_sources 且 `enabled=False`，不在 active；且实测传该源 preds 时 fuse 输出不含它。
- 未覆盖边界（诚实记录）：显式 `fusion_source=false` 或 caps 既无 bbox 也无 vision 的 registry 条目仍不会进 `load_sources`，
  若调用方硬传其预测键，仍按「未知源 .3」加入——这是既有「未知键不静默丢」策略；真实链路 `fusion_sources_from_registry`
  不会为它们产预测，暂无影响。如要彻底封死，后续可在 `fuse_sources` 建「registry 已知但不可用名」集合统一剔除。

## 4. G4：config `user_models` 不再被 API 误标 builtin

- 根因：`bbox_fusion.add_user_model` 落盘条目 `kind` 仍是 `local_weights`、只有 `user_added=true`；server 旧 `is_user` 只看
  `source_type=="user" || kind=="user"`。
- 修法（生产者侧，`src/bbox_fusion.py:931-934`）：`add_user_model` 写 `user_models[]` 时落盘 `"source_type": "user"`。
  `load_sources`/`_normalise_entry` 原样保留；`kind` 语义不动（仍是 local_weights/api，`_is_available` 行为不变）。
- server 侧（gui-refresh，`app/server.py:610-614`）：`_fusion_source_view` 的 `is_user` 增加 `user_added is True` 兜底，
  `origin` 缺省 `user_config`。两边一致，任一侧单独也能让 G4 通过。
- 实测：config 新增行现在 `source_type="user"`、`can_toggle=True`、`origin="config_user_models"`、`default_weight=.3`；原 xfail 转 pass。

## 5. G6：registry 名统一 + 同名覆盖去重（gui-refresh 修，本任务同步测试）

- gui-refresh 在 `app/server.py` 落盘（08:42:59）：`_load_registry_user_models` 的 `name` 直接用 `<id>`（无 id 才兜底旧式）；
  合并前对 `user_registry:` 前缀归一后再比 name/model（config 同名覆盖 registry，只留 config 行）；`user_added` 也认 user。
- 本任务在 `tests/test_usermodel_flow_r839.py`：3 处 `_gui_user(payload, f"user_registry:{MOCK_ID}")` → `MOCK_ID`；G6 xfail 移除。
- 实测：registry 新增行 GUI 名 `mock_vision_r839` == 运行时源名；config 同名覆盖后 `user_models` 仅 1 行、weight .7、
  `counts.user` 不虚增；`"user_registry:" not in json.dumps(payload)`（gui-refresh r838 测试亦覆盖）。
- 说明：`load_sources` 内部始终按 `<id>`/`name` 去重，运行时行为未变；本次只统一了 GUI 展示名。

## 6. G7：`discover_local_endpoints` 条目可直接 `add_user_model(**entry)`

- 修法（`src/model_gateway.py:682,699-701`）：`add_user_model` 末尾加 `**extra: Any`，吞掉发现条目的展示字段
  （`provider` / `port` / `endpoint` / `vision` / `source` 等），不落盘、不改其他逻辑；docstring 说明。
- 未改：`_discovered_entry` 的字段形状、`_slug`/id 规则、其他函数。
- 实测：`gw.add_user_model(**discovered, registry_path=...)` 返回 `id="ollama_qwen2_5vl_3b"`；`test_model_gateway_r816.py` **35 passed** 未回归。

## 7. 测试与回归

### 改动
- `tests/test_bbox_fusion_r816.py`
  - 真实 config 断言更新到 r836：权重 deepseek_vlm 1.5 / owlv2 1.0 / vlm_v3 .6 / kimi_vlm 1.0（coco .4 / gdino .5 / world .15 / ctg2 .3 保留）；
    `active == [deepseek_vlm, owlv2, vlm_v3, kimi_vlm]`；defaults `conf_type=max`；`config_default_ap50 == search_best_ap50 == .8451`、
    `config_default.{tp,preds,gt} = 63/252/71`。
  - `test_runtime_reproduces_r813_anchors_and_config_default`：`load_predictions()` 断言含 vlm_v3(69 框) / kimi_vlm(164 框)；
    config default 走 `fuse_sources` 得 **.8451 / TP63 / preds252**；所有融合框 attribution ⊆ 四源，coco/gdino/world/ctg2 全不出现；
    search-best 四源配方复算 **.8451 / 63 / 252**。
  - registry 发现测试：新增 G1/G2 断言（vision_only 入 load_sources/active 且真参与 WBF；disabled_bbox 留 load_sources 但 active/fuse 均跳过）。
- `tests/test_usermodel_flow_r839.py`：G1/G2/G4/G6/G7 五个 `xfail(strict=True)` 移除（保留断言）；G3 保留 strict xfail；
  3 处 GUI 名改 `<id>`；`enabled=false` 的 registry 旧断言改为「在 load_sources 但 enabled=False，不在 active」；docstring 更新。

### 结果（`usermodel_fix_r840_pytest.txt`）
```
tests/test_bbox_fusion_r816.py        19 passed
tests/test_model_gateway_r816.py      35 passed
tests/test_gateway_wiring_r825.py      9 passed
tests/test_usermodel_flow_r839.py      8 passed, 1 xfailed   (G3)
combined: 71 passed, 1 xfailed in 3.97s
GUI/gateway 关联子集 (gui_model_accuracy_r816 / gui_refresh_r838 / gui_ai_transparency_r810 /
  gateway_wiring_r825 / model_gateway_r816 / router_fallback_r839): 86 passed in 4.95s
```
- r839 前：3 passed, 6 xfailed → 现：**8 passed, 1 xfailed**（仅 G3）。

## 8. 还剩什么

1. **G3（未修，仍 strict xfail）**：`POST /api/settings` 保存视觉模型只写 `llm_config.json` 并在 GUI 临时合成 `user_model:<provider>:<model>` 行；
   `bbox_fusion.load_sources` 不读 `llm_config.json`，所以它仍不进融合运行时。需要 server 在设置保存成功后登记 registry/config
   （与内置同源时避免重复计权），或改文案「仅登记，不入融合」。属 `app/server.py` 写范围，本任务未动。
2. **G5（未变）**：`weights_editable=false`、无在线开关/权重 PATCH 端点；本次所有开关/权重仍通过改临时/真实 JSON 后重读生效。
3. G2 的残余边界见 §3 末（显式 `fusion_source=false` 的预测键；真实链路不产生）。
4. 全部 pilot15 数字为 in-sample exploratory，不是独立验收；56 张含 Kimi 融合仍未计算（见 `fusion_kimi_r836.md`）。

## 9. 证据文件

| 文件 | 内容 |
|---|---|
| `usermodel_fix_r840_config_check.json` | `fusion_eval_r816.py --skip-search` 结果：singles 8/8、anchors 5/5、config default .8451/63/252、ok=true |
| `usermodel_fix_r840_pytest.txt` | 逐文件 + 合并 + GUI/gateway 子集 pytest 输出 |
| `usermodel_fix_r840.md` | 本报告 |
| `usermodel_flow_r839.md` | 断点原始证据（G1–G7）与报告基线 |
