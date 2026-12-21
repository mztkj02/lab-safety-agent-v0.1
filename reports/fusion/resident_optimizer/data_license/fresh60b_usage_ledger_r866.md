# fresh60b (r853) 使用台账 / EXIF 清洗状态 · r866（2026-12-21T13:37:59+08:00）

> data-license 常驻 r866。只读复核 + 只写本目录；未改 r853、r785、r786、r801 或主线代码；未 commit。

## 结论
- **fresh60b = `data/real_ehs_fresh_test_r853`（60 张，`freshb_001..060`）也已不是 untouched**：12:00 采集时是真的；但 12:17 risk 预注册预测、12:25 fp-gate 影子检验并改 gate v3 之后，它已是「已用模型探索池」。
- **仍无 gold。** 60 张没有任何人工确认框/风险标签；DS v3.1/v3.2 union 阳性 40/60 等只是模型预测，不能当准确率/漏报/验收。
- **文件状态**：EXIF 剥离 r863 后 manifest sha `a4c0ecc3a8d72154a7e1c9e08871098b852e1ee9efd51a313d1a6be918e3d687`（与 r863 记录一致）；60/60 SHA/bytes/尺寸通过；60/60 无 EXIF；20 张因无损剥 EXIF 字节已改（`original_sha256` 保留，解码像素逐位一致），40 张字节未动。

## 1. 冻结身份 & EXIF 状态（r866 实际重算）
- n=60，jpg 文件 60；错误 0；PIL 读到非空 EXIF 的图片 **0**。
- 许可族：{"CC BY-SA": 32, "CC BY": 11, "Public domain": 10, "CC0": 7}；query_group：{"container": 52, "heat_source": 8}。
- manifest 前 sha（r853 采集时 / r857 预注册引用）`7692d220…40a8ee` → EXIF scrub 后 `a4c0ecc3…e3d687`；旧 manifest 备份 `_work/exif_scrub_r863/manifest.before.json`。
- SHA 交集：与 r785 = 0，与 r801 = 0（r853 报告另称与 r786/全库 exclusion=0；本轮只复算这两个 manifest）。
- 20 张被 r863 重写的 id：freshb_001、freshb_002、freshb_007、freshb_008、freshb_010、freshb_011、freshb_012、freshb_014、freshb_016、freshb_026、freshb_027、freshb_029、freshb_035、freshb_038、freshb_040、freshb_041、freshb_043、freshb_046、freshb_054、freshb_057。
- r863 是隐私修复：r860 查得 freshb_001/002 EXIF 含个人邮箱+手机号、007 描述含个人姓名；r863 用 JPEG 段级无损剥离、不重编码、像素 60/60 逐位一致，剥离前有备份。元数据已清不改变未经标注/许可的事实。

## 2. 已发生的使用（artifact-backed）

| 用途 | 产物 | 实际数字 | GT? |
|---|---|---|---|
| risk DS v3.1（预注册 r857） | `risk_recall/fresh60b_risk_r857/risk_v31_part*.json` | 60/60，status {"partial": 24, "no": 35, "yes": 1}，有类型 25 | 否 |
| risk DS v3.2（预注册 r857） | `risk_recall/fresh60b_risk_r857/risk_v32_part*.json` | 60/60，status {"partial": 38, "no": 20, "yes": 2}，有类型 39 | 否 |
| gated zoom（预注册 r857） | `risk_recall/fresh60b_zoom_r858/` | 解析 540 片/错 0；flags spill 3、packaging 2 | 否 |
| risk union+zoom 冻结预测 | `risk_recall/fresh60b_r859/` | union/final 阳性 40/60；类型 {"reagent_management": 22, "flammable_near_heat": 2, "spill_or_obstruction": 14, "packaging_damage": 35}；has_gold=False；NOT_acceptance=True | 否 |
| fp-gate 影子（v2 → v3） | `fp_gate/fresh60b_shadow_gate_r860.json` | v2 replay auto 2/human 38/none 20；v3 后 auto 1（freshb_059）/human 39/none 20 | 否 |

- risk r859 具体：union 阳性 **40/60**，类型 reagent 22 / heat 2 / spill 14 / packaging 35；status partial 38 / no 20 / yes 2；zoom flag spill 3、packaging 2，并回 0，仅 review_note 2（freshb_004、freshb_047）。**无 gold → 无漏报/召回/FP 数字。**
- fp-gate r860 具体：v2 把 fresh60b 的两个 heat auto（freshb_053、freshb_059）都 H1 降级；读原文后把 14 个锚点词（手套/布质/木质台面…）加入 v3 并新增 H2 self-reported-insufficient-evidence；freshb_059 改 pass、freshb_053 由 H1+H2 demote → auto 1/human 39/none 20。**这就是用 fresh60b 选规则；gate v3 对 fresh60b 不再盲。**
- r857 预注册声明本身写得对：『r853 这一跑之后就是已用预测池；不得在此池上做阈值/措辞选择』。但 r860 gate 已经基于 fresh60b 修改 v3 → 与承诺冲突，须如实按已用记录。

## 3. 文本提及扫描（追溯用，不等于都已使用）
- 除 r853 池、本 data_license 目录外，含 `fresh60b`/`freshb_0xx`/`real_ehs_fresh_test_r853` 的文本文件 **87** 个；分组：reports/fusion/resident_optimizer/risk_recall=74, reports/fusion/resident_optimizer/fp_gate=11, reports/fusion/qa=2。
- 完整清单见 JSON `text_mentions.files`。

## 4. 建议 / 红线
- 所有引用 fresh60b 的分数/阳性率/auto 数量必须标『无 gold、模型探索、非盲测、非验收』；gate v3 不能再拿 fresh60b 报验证通过。
- 把 r853 采集报告与 README 中的 UNTOUCHED 用本 ledger 覆盖说明；不要把它继续宣传成 clean blind（r853 报告不改也可，须让读者看到 r866 的更正）。
- 后续仅作冻结预测存档；若拿它调阈值/措辞/锚点词再报分 → in-sample exploratory。
- 需要验收集：新采（明确开放许可、排除全库 sha、可用 Commons 分类页即便 search busy）+ 预注册后一次性使用，中间不要再让其他 lane 拿来调规则。
- EXIF 已清；但若复用需继续保留 artist/license_url/page 署名（CC BY-SA 32 / CC BY 11 / PD 10 / CC0 7；ShareAlike 32 张）。
