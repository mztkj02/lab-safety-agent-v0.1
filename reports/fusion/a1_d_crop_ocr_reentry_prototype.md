# A1-D 原型：第二意见 crop → 本地 OCR → 受信 ocr_label 规则重入（shadow）

- 日期：2026-12-19；用户已批准 A1 信任口径 **B+D立即/A gated/C禁止**；本文件记录 D 的首版原型（不接主线、默认 off、零 API 测试；A4独立视觉已另测，见 `a4_independent_vision_dev_probe.md`）。
- 文件：`src/crop_ocr_reentry.py`、`tests/test_crop_ocr_reentry.py`（13 tests）。

## 链路/接口

`run_crop_ocr_reentry(base_finding, base_facts, crop_requests, *, image, ocr_reader, ocr_interpreter=None, evaluator=evaluate_risk, min_confidence=0.7, allow_rule_upgrade=False, max_crops=4)`

1. 第二意见/调用方对 base_facts 已有 item 提交 crop 请求 `{item_id, bbox_xyxy|bbox_norm_xyxy}`；模块校验 bbox 在**原图像素内**（越界、反向、非有限、过小直接拒绝，不 clamp）、item 必须存在；最多4个 crop/请求；拒绝的请求**不调用 OCR**。
2. 只从原图裁出 crop（PIL）→ 调用**本地 OCR reader**（真实接线可用 `RapidOCRCropReader`，RapidOCR 懒加载）；OCR异常/超时→无事实。
3. 只接受**可读文本**：非空、非占位词（无法辨认/看不清/unknown…）、≤160字/最多8行、confidence≥0.70；多行取最小置信度；拼接为 label_text。
4. 生成 append-only `ocr` 事实：`source=ocr_label`、`item_id`、`label_text`、confidence、crop bbox、engine；通过既有 `apply_rule_reentry` 喂给 `evaluate_risk`。
5. **化学名称/危害不猜**：默认只写 label_text；若调用方有严格白名单解释器，可传 `ocr_interpreter(text) -> {"name","hazard_class"}`（仅接受这两个字符串字段并记录 `caller_supplied`）；否则 `risk_rules` 没有通用名称→危害词表，保持 uncertain。
6. **默认 shadow**：`allow_rule_upgrade=False` → 即使规则重算出更强候选，只报告 `rule_finding` 而不采纳，`applied=False`、`blocked_reasons=['rule_upgrade_disabled']`，finding保持原 uncertain；测试里显式 `allow_rule_upgrade=True` 才看到规则权威 confirmed。
7. OCR为空**不推导标签缺失**：`no_ocr_facts` 返回 base finding 副本；不写 `label_status=missing`/不直接 confirmed。

## 已验证（合成 facts + 注入 fake OCR；非真实图像端到端）

- **默认 shadow**：heat/fuel合成 uncertain → OCR读“Ethanol 99.5%”，caller解读器给 `乙醇/flammable` → `evaluate_risk` 产出 `RR-FLAMMABLE-HEAT-001 confirmed/high/0.95`，但 **applied=False**，finding仍 `uncertain`，输入facts未变，OCR行 `source=ocr_label`/bbox/debug可审计。
- **显式 allow_rule_upgrade=True（测试专用）**：`applied=True`，规则权威 confirmed/high；finding.arbitration 留 `second_opinion_rule_reentry` 审计；仍只由规则引擎判定，OCR只提供结构化事实。
- **无 interpreter**：仅 OCR label_text → 规则保持 uncertain（不凭空确认易燃），applied=False。
- **Fail-closed（参数化覆盖）**：空OCR/None/低置信.5/占位“无法辨认” → `no_readable_ocr_text`；非list→`ocr_result_not_list`；dict格式异常→`ocr_result_unrecognized`；OCR超时→`ocr_timeout`；异常→`ocr_error:*`；越界/归一化负值→`bbox_out_of_bounds`（不调用OCR）；未知item→`unknown_item_id`；反向框→`bbox_empty_or_inverted`；max_crops超限→`max_crops_exceeded`；图像缺失→`image_unavailable`；reader不可调用→`ocr_reader_not_callable`。全部 `ocr_facts=[]`, `applied=False`, 原finding副本。
- 另外核验 crop 尺寸：100×100图 bbox[10,10,60,60] 传给reader的确实是 `(50,50)` 原图 crop；归一化 `[.1,.1,.5,.5]`→像素 `[10,10,50,50]`。

## 边界/未做

- **只验证了原型逻辑/单元测试**；尚未用真实 `RapidOCRCropReader` 在真实EHS/合成图 crop 上端到端跑，也未证明真实风险召回/FPR改善。RapidOCR在A3整图10张上试剂关键词0/10，crop是否可读需下一步小dev实测。
- `ocr_interpreter` 的化学名→hazard若由调用方映射，需严格白名单/版本/审计；不能交给自由文本模型或随意猜。
- 仍默认 off/未接 pipeline/未改任何配置/规则/权重；不碰blind_v1；不把“OCR无字”当标签缺失证据。
- 下一步（受用户已批准 D）：在少量非盲dev上，把 A4独立模型/主动证据给出的候选区域裁出→本地RapidOCR→该桥回放；对比是否把 uncertain→rule-confirmed（shadow）且无误确认；无收益就停。

## 测试/回归

- `pytest tests/test_crop_ocr_reentry.py -q`：**13 passed**。
- 全量回归见 `POST_RELEASE_1218NOON.md`（应 1540→1553 passed）。


## 追补（round704）：真实 RapidOCR crop 可行性首测

- 用A4独立模型8张非盲dev的44个risk-bound对象裁图跑真实 RapidOCR：**仅1/44可读**（ehs003 o6，75×119px：碳酸 0.987 / CaC 0.839），其余43/44无通过≥0.70的可读行；总55s（~1.25s/crop）。
- 唯一可读对象VLM本来就标 `label=readable`（手写碳酸钙CaCO3可读），**无“VLM不可读→OCR可读”的新反证**；43无字中也没有产生新事实。→ D当前在A4候选框上**没有真实OCR原料/收益证据**；如继续需标签专用高倍zoom crop/更高清图；不扩不接默认。详见 `a1_d_real_ocr_crop_probe.md`。
