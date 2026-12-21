# bbox/0097 人工落盘一致性只读审计（task-67 · r741）

- 审计者：`bbox-audit-r741`（只读；零 API；只写本报告；未改任何 CSV/JSON/快照/默认；未 git commit/push）
- 审计时间：2026-12-19 17:30 +08:00（Asia/Shanghai）；以 Lead 17:29 终局更新后的工作树/`HEAD 8f4bfc4` 为准
- 范围：A3 bbox 8 图最终记录（含 17:22 #19 终局）、`a3_labeling_filled.csv`、blind_v2 人工表与 0097、7 条可选 human detail、快照 v2.0 / v2.1(保留) / v2.2(r3)、`a3_bbox_human_eval_first8.json/.md`
- 重要时点：#19 在任务下发时“框号待定”；用户 17:22 微信终局“只有一个塑料罐是2号，对，是2号”已把 #19 定为 **confirmed[2] / rejected[1] / GT=1**。本报告按最新终局审计，旧“pending #19”不再是当前状态。

## 0. 结论摘要

**数据值、人工确认记录、7 条 detail、只读列、r3 计数与哈希全部 PASS；文档/元数据文案有 FAIL 项。**

- A3 8 图人工框：26 提案框 → **accepted 23 / rejected 3 / unclear 0 / missing 1**；precision **23/26 = 88.46%**（无 unclear，故 clear-only 与全框同值）；8 图新 GT 合计 **24**（含 #41 missing 1）；proposal 框 recall **23/24 = 95.83%**（#41 漏 1 计 FN）。
- A3 计数 CSV：45 行、37 个数字行、**sum = 240**（旧 241）；#14/#19/#28/#42/#18/#41/#45 七行按预期改为 3/1/2/4/2/4/5，#34 保持 3；7 个 unknown + 1 个空值（#15），其余数值列未改。
- blind_v2：`bv2_0097` 人工终局 = **partial / spill_or_obstruction / 取 no_label 人工字段**；人工表 `first/second/kimi` 只读列与 first/second/kimi 源、provisional 表逐项一致；7 条可选 detail 已补齐并进入 r3；`human_detail_missing=0`、`conflicts=0`。
- 快照 r3（Lead 称 v2.2，目录 `..._r3`，manifest version `2026-12-19.3`）：147 行；human no26/partial8/yes9；merged no26/yes96/partial25；SHA256SUMS、manifest 9 个 input、snapshot_labels 输出的 bytes+sha256 全匹配；r2→r3 仅 7 行 detail 相关字段变化；只读列零变化；v2.0、v2.1 目录及其 SHA 未动。
- **FAIL（仅文档）**：r3 的 `snapshot_manifest.json` limitations、`README.md`、`AUTHORIZATION_DECISION.md` 仍写“7 条缺 detail / 0097 conflict_pending”，与 r3 实际数据相反（r2 同样旧文案；历史目录保留可接受，r3 是新建版本不应照抄旧结论）。
- **FAIL（仅 A3 元数据/追溯，不改数值）**：`a3_bbox_human_confirmations.json` 的 `note`、#19 的 `assumption`/`raw_reply_segment`/`reviewed_at`/`source`/`plastic_jar_note` 仍是 17:22 前旧值；`a3_labeling_filled.csv` 第 20 行 #19 仍写“具体1号还是2号待确认”；`a3_labeling_user_replies.md` 未追加 17:22 终局。`a3_bbox_human_first_pass.*` 及 JSON 内嵌 `first_pass_summary` 是已过时的首轮统计，应只当历史。

## 1. 检查结论表

| # | 检查项 | 结果 | 关键证据 |
|---:|---|---|---|
| 1 | A3 CSV 结构/数值 | **PASS** | 45 行、45 个唯一 contact_index；37 个数字容器行 sum=240；unknown 7；空白 1(#15)；其他值 0 |
| 2 | 8 图 bbox 确认 vs 用户回复 | **PASS** | 23 confirmed / 3 rejected / 0 unclear / 1 missing；逐图见 §2；8 图 GT=24 与 CSV 8 行合计一致 |
| 3 | 确认记录内部不变量 | **PASS** | 8 条记录 proposal_ids 与 proposals_v2.json 的 box_id 完全一致；conf/rej/unclear/unspec 互斥且覆盖全部 26 框；confirmed+missing=implied=gt_updated=CSV count |
| 4 | `a3_bbox_human_eval_first8` 算术/逐图 | **PASS** | 26/23/3/0/1；0.8846=23/26；0.9583=23/24；by_image 与 confirmations 逐字段一致；8 图新 GT 24 |
| 5 | 0097 裁决与人工表 | **PASS** | hard25 `bv2_0097` = partial / spill_or_obstruction / 17:10；no_label 同状态同类型；r3 merged=partial/human_wechat，evidence 取 no_label；冲突清零 |
| 6 | 7 条可选 detail | **PASS** | `a3_optional7_filled.csv` = 人工表 = r3；17 条 yes/partial 全部有 human_risk_type+evidence；`human_detail_missing=0` |
| 7 | first/second/kimi 只读列 | **PASS** | hard25 25 行与 no_label 22 行逐项等于 first_pass/second_pass/kimi_third_pass/provisional；r2→r3 零变化；git diff 只改人工列/复核时间 |
| 8 | r3 计数与 manifest 数值 | **PASS** | manifest counts 与快照实际逐项一致（见 §6）；human_detail_missing=0、conflicts=0 |
| 9 | r3 哈希/输入/输出 | **PASS** | 4 个 SHA256SUMS 文件全匹配；9 个 input bytes+sha256+mtime 全匹配；output hash 匹配 |
| 10 | v2.0 / v2.1 只增不改 | **PASS** | 两目录各自 SHA256SUMS 全匹配；`git diff 33d7c17..HEAD` 对旧两目录为空；工作树对 snapshots 干净 |
| 11 | r3 文档与数据一致 | **FAIL** | manifest limitations L113–L114、README L5–L6、AUTHORIZATION L7–L8 仍写旧“7 缺 / 0097 pending”；数值本身正确（§6） |
| 12 | A3 落盘元数据最新性 | **FAIL（元数据）** | confirmations `note`、#19 旧字段；CSV L20 仍“待确认”；labeling 回复日志缺 17:22；#34 CSV 仍 approx 状态；首轮统计未标 superseded（§4/§7） |
| 13 | 交接文本“9图” | **CAVEAT** | Lead 17:29 消息写“9图人工bbox mini-eval”，实证与 eval 文件均为 **8 图/26 框**；“9图”应为笔误 |

## 2. A3 8 图 bbox 最终结果（2026-12-19 17:22+ 状态）

| # | 旧GT | 新GT | 提案框(proposal_ids) | confirmed | rejected | unclear | missing | 记录状态 | CSV |
|---|---:|---:|---|---|---|---:|---:|---|---:|
| #14 | 4 | 3 | 1,2,3,4 | 1,2,4（保温杯） | 3（袋子） | 0 | 0 | resolved_gt_updated | 3 |
| #19 | 2 | 1 | 1,2 | **2（唯一塑料罐）** | **1** | 0 | 0 | resolved_gt_updated | 1 |
| #28 | 3 | 2 | 1,2 | 1,2（两个罐子） | — | 0 | 0 | resolved_gt_updated | 2 |
| #42 | 5 | 4 | 1,2,3,4 | 1,2,3,4 | — | 0 | 0 | resolved_gt_updated | 4 |
| #18 | 3 | 2 | 1,2 | 1,2 | — | 0 | 0 | resolved_gt_updated | 2 |
| #34 | 3 | 3 | 1,2,3 | 1,2,3 | — | 0 | 0 | resolved_matches_gt | 3 |
| #41 | 3 | 4 | 1,2,3,4 | 1,2,4 | 3（窗户） | 0 | **1** | resolved_gt_updated_with_missing1 | 4 |
| #45 | 2 | 5 | 1,2,3,4,5 | 1,2,3,4,5 | — | 0 | 0 | resolved_gt_updated | 5 |
| **合计** | **25** | **24** | **26 框** | **23** | **3** | **0** | **1** | — | **24** |

- 逐图 GT：3+1+2+4+2+3+4+5 = **24**；提案框 4+2+2+4+2+3+4+5 = **26**；与 `a3_labeling_filled.csv` 对应 8 行合计 24、`a3_bbox_proposals_v2.json` box_id 数一致。
- 人工框 validity（本次小样本）：**23/26 = 88.46%**；无非容器误报 3/26=11.54%；无 unclear，因此“清晰可判分母”与“全框分母”同为 23/26。
- 相对新 GT：TP 23、FP 3、FN 1（#41 missing1，无坐标）；proposal 框 recall = **23/24 = 95.83%**。
- **不是** mAP/IoU 级验证；用户是“认可框/拒绝框”式确认，未逐像素重画；8 图是特选小样本（非随机）；不能据此宣称 Go/验收。
- 16:33 首轮统计（4 图/12 框；9/1/2；90%/75%）已被本表取代；`a3_bbox_human_first_pass.json`、`.md` 与 confirmations 内 `first_pass_summary` 仍保留首轮旧值，**只可当历史**。

## 3. 三轮语音 + 17:22 终局 → 记录映射

| # | 用户证据（原文要点） | 记录解释 |
|---|---|---|
| #14 | 16:33 “1、2、4是保温杯，3的话应该是一个袋子”；17:10 “保温杯应该算容器” | 1,2,4 算容器、3 不算；GT 4→3 |
| #19 | 16:33 “不确定这东西到底算不算容器”；17:10 “两个框只算一个…塑料罐子”；**17:22 “只有一个塑料罐是2号，对，是2号”** | 终局 **2号=容器、1号不算**；GT 2→1 |
| #28 | “确实是两个罐子”；“二八那个就对，就改二” | 1,2 都算；GT 3→2 |
| #42 | “第四张图你标的也是对的”；“那4个框都对…改GT的四” | 1–4 全算；GT 5→4 |
| #18 | “第18里面两个都是”；17:17 “18、2框都是改2” | 1,2 都算；GT 3→2 |
| #34 | 17:10 “34里面你标了123都是” | 1,2,3 都算；GT 3 不变 |
| #41 | 17:10 “3号不是袋子，3号是窗户…识别成容器”；17:17 “2号不是袋子，2号也是容器，3号是窗户，1号和4号都算容器，变成漏1吧” | 1,2,4 算；3 拒绝；漏 1；GT 4（3+1） |
| #45 | 17:10 “最后一张图，你标的全对…四五先发给我一下”；17:17 “45的话改GT=5” | 1–5 全算；GT 2→5 |

- 读取到的一致性：`a3_bbox_user_replies.md` 已含 17:22 终局（L35–L37）；confirmations `updated_at=17:22`、`last_user_message` 已存原文、`pending_user_clarifications=[]`；#19 `plastic_jar_box_id=2`。
- 前提/假设：#14/#19/#28/#42 首轮按小表阅读顺序映射（#14 左上、#19 右上、#28 左下、#42 右下），后续 17:10/17:17 的具名回复与各框数逐一吻合，未发现反证；#45 的“五框全对”依据 17:10 末句 + 17:17 看后改 GT=5；#41 missing1 仅为数量“漏1个”，无坐标，GT4 按 accepted 3 + 用户声明 missing 1 推算。

## 4. `a3_labeling_filled.csv` 计数审计

- 45 行、45 个唯一 `contact_index`；`container_count_gt`：**数字 37 行，sum = 240**（旧 `c08aa6e` 版本 241）；`unknown` 7 行（#02/#04/#05/#06/#07/#12/#13）；空 1 行（#15）；其他值 0 行。
- 相对 `c08aa6e` 改动的 7 行（仅 `container_count_gt` / `notes` / `annotated_at` / `annotation_status` 变化；`heat_source_count_gt` / `active_heat_visible` / `label_region_visible_for_containers` / `risk_types_gt` 零改动）：

| # | 旧 | 新 | Δ |
|---|---:|---:|---:|
| #14 | 4 | 3 | −1 |
| #18 | 3 | 2 | −1 |
| #19 | 2 | 1 | −1 |
| #28 | 3 | 2 | −1 |
| #41 | 3 | 4 | +1 |
| #42 | 5 | 4 | −1 |
| #45 | 2 | 5 | +3 |
| **净** | **241** | **240** | **−1** |

- `#34` 数值 3→3 未变，但**整行未纳入 bbox 对账**：`annotation_status` 仍为 `approx_user_wechat`、`annotated_at` 仍是 `2026-12-19T13:01:34+08:00`、notes 无 17:10 的 1,2,3 确认；confirmations 明说 `resolved_matches_gt`。数值正确，状态字段未更新（追溯小缺口）。
- 状态分布：`single_user_wechat` 23、`partial_user_wechat` 8、`bbox_reconciled_user_wechat` 7、`approx_user_wechat` 7 = 45（若 #34 也改对账应为 8/6）。
- `sum=240` 含 7 个近似值行（#17=10、#23=37、#26=5、#33=15、#34=3、#35=55、#39=12，合计 137）；沿用“≈N 录整数”的原约定，非全部精确计数。
- **CSV L20 #19**：notes 末尾仍为“…旧GT2改为1；具体1号还是2号待确认”，`annotated_at` 17:09；17:22 终局（2号）未回填。数值 1 不受影响，但当前文案已过时。
- 多数新对账行 `annotated_at` 记为 17:09（语音二轮在日志中记为 17:10）或 17:17（三轮）——分钟级元数据出入；#18/#41/#45 的备注以 17:17 终局为准，先前 17:09 的“待定”已被同单元格后文覆盖/更新。

## 5. confirmations JSON、7 条 detail 与人工表

### 5.1 结构/不变量

8 条记录全部满足：`proposal_ids`= proposals_v2 对应图的 box_id 列表；confirmed/rejected/unclear/unspecified 两两不相交且并集=全部提案框；`implied_container_count` = len(confirmed)+missing = `gt_container_updated` = CSV count；`gt_container_previous` = proposals.gtC；8 图 26 框合计 23/3/0/1。

### 5.2 7 条可选 human detail（17:27 用户微信）

| sample | 表 | 状态（未改） | human_risk_type | human_evidence_visual |
|---|---|---|---|---|
| bv2_0088 | no_label | partial | other | 看到一只灰色气瓶放在蓝色推车上，位于室内墙边。 |
| bv2_0033 | no_label | partial | reagent_management | 玻璃门柜内分层摆放着瓶罐、盒装物品和黄色安全帽。 |
| bv2_0012 | no_label | yes | other | 墙上贴有污水处理池有限空间作业安全告知牌及禁止擅入警示。 |
| bv2_0030 | no_label | yes | other | 墙上告示下方安装着一只关闭的灰色金属电气箱。 |
| bv2_0144 | no_label | yes | other | 墙上安装着智能水泵控制器，显示屏亮着数字和指示灯。 |
| bv2_0019 | hard25 | partial | other | 墙角处有两只气瓶，其中一只放在蓝色推车上，旁边可见纸箱和警示标识。 |
| bv2_0041 | hard25 | partial | reagent_management | 一名人员正打开黄色危险化学品安全柜，柜旁墙上贴有安全警示。 |

- `a3_optional7_filled.csv`（7 行）与两张人工表的对应行（human_visual_status/human_risk_type/human_evidence_visual/reviewer/reviewed_at）逐字段一致；`human_reply_log.md` 17:27 追加的微信原文与 `a3_optional7_review.csv` 序号映射一致。`a3_optional7_review.csv` 是模型候选/临时证据的“仅参考”表，不是人工结论。
- 复核后 17 条 yes/partial 的 human_risk_type 与 human_evidence_visual 全部非空；26 条 human=no 的 human_risk_type 空（设计如此），其中 7 条 no 行 evidence 空：bv2_0045、0071、0072、0078、0092、0114、0133。`human_detail_complete=True` 43/43；`human_detail_missing=0` 指 yes/partial 缺口清零，不是所有 no 行都写了 evidence。
- r3 中这 7 行 `merged_risk_type_origin=human_wechat`、`merged_evidence_origin=human_wechat`；r2 的 provisional_fallback risk/evidence 已被人工值替换（如 bv2_0041 r2 fallback `flammable_near_heat` → r3 `reagent_management`）。

### 5.3 人工表计数、只读列与重复行

- `human_review_hard25.csv` 25 行：yes 4 / no 15 / partial 6。`no_label_human_review.csv` 22 行：yes 5 / no 11 / partial 6。交集 4：bv2_0003、bv2_0025、bv2_0032、bv2_0097；并集 43：yes 9 / partial 8 / no 26（与 r3 一致）。
- 25+22 行的 `first_status/second_status/kimi*` 与 `first_pass_labels.csv`、`second_pass_labels.csv`、`kimi_third_pass.jsonl`、`provisional_labels_third_pass.csv` 逐项一致（0 mismatch）；no_label 的 sha256/file_path 也与 provisional/快照一致。git diff `33d7c17..HEAD` 仅见人工列/复核时间/note 改动。
- 重复行细节（低风险、预先存在的双表差异）：bv2_0003/0025/0032 在 hard25 与 no_label 的 status/risk_type 相同，但 hard25 evidence 无“（用户微信按二审）”后缀且 reviewed_at 02:26，no_label 为 02:34+带后缀；bv2_0097 hard25 evidence 写“（用户微信按no-label二审）”、no_label 写“（用户微信按二审）”，status/type/time 一致。快照（r2/r3）对交集 4 行统一取 no_label 版本并标 `human_wechat`，语义无冲突。

### 5.4 0097 裁决链（当前文件）

- hard25 L20：`partial,spill_or_obstruction,生物安全柜工作面有棕色残留和杂物（用户微信按no-label二审）,user-wechat,2026-12-19 17:10 +08:00`；no_label L8 同状态/类型，evidence 为 no_label 自己的“（用户微信按二审）”；只读列 first=yes/second=partial/kimi=no 未动。
- r3 `bv2_0097`：merged_visual_status=partial、merged_status_origin=human_wechat、merged_risk_type=spill_or_obstruction、merged_evidence=no_label 原文、human_detail_complete=True、notes 已去掉 CONFLICT 字样；`conflicts_pending=[]`、conflicts=0。
- 计数已含 0097：human partial 8、merged partial 25、yes 96、no 26（合计147）。

## 6. blind_v2 快照 v2.2 / r3 审计（含旧版保留）

### 6.1 计数

| 项目 | manifest 声明 | 实际重算 | 结果 |
|---|---:|---:|---|
| candidates / rows | 147 | 147 | OK |
| human_unique | 43 | 43（hard25 25 + no_label 22 − 交集4） | OK |
| provisional_only | 104 | 104 | OK |
| human_status | no26/partial8/yes9 | no26/partial8/yes9 | OK |
| merged_status | no26/yes96/partial25 | no26/yes96/partial25 | OK |
| human_detail_missing / detail_missing_ids | 0 / [] | 0 / [] | OK |
| conflicts / conflicts_pending | 0 / [] | 0 / [] | OK |
| provisional_status | no22/yes89/partial36 | no22/yes89/partial36 | OK |
| source_authorization | 147 pending_permission | 147 pending_permission | OK |
| model_run_count | 0 | 0 | OK |

`is_gold=false`、`blind_metric_eligible=false`、`freeze_eligible=false`、`public_release_allowed=false`、`protocol_frozen_labels=false` 147/147 均保持；非协议冻结、非金标。

### 6.2 r2 → r3 差异

- 147 行同 id、同 28 列；仅 **7 行**变化：bv2_0012、0019、0030、0033、0041、0088、0144；变化字段仅 human_risk_type / human_evidence_visual / human_reviewed_at / merged_risk_type / merged_risk_type_origin / merged_evidence / merged_evidence_origin / human_detail_complete（0019/0041 的 merged_risk_type 值分别维持 other / 改为 reagent_management）。
- `first_status`、`second_status`、`kimi_status`、`provisional_status`、`provisional_basis`、`provisional_risk_type`、`file_path`、`sha256`、`human_visual_status`、`human_reviewer`、`source_authorization_status`、`is_gold`、`blind_metric_eligible`、`freeze_eligible`：r2→r3 **零变化**。43 条 human 行均 `human_detail_complete=True`。

### 6.3 哈希与不变量（实测）

- r3 文件 SHA256 与 `SHA256SUMS.txt` 全部一致：
  - `AUTHORIZATION_DECISION.md` = `bef0265c035abd9d6e721b93d9216769a6651deb8399924c359d0970574c11cc`
  - `README.md` = `b4203eca583ea6b23c3ee424982e0bd9224d87c313859d7962d14f30e52a81ba`
  - `snapshot_labels.csv` = `11aafb0728a73666c8b56555b57af9fd9c87ccb854e264e93981f3055700e2c9`
  - `snapshot_manifest.json` = `948b3a7467d5d6f2a518ee6f46db76e5c7f7a37c2803160f820346356f41f872`
- r3 manifest 的 9 个 inputs：bytes、sha256、mtime 全部与当前文件匹配（其中 hard25 = 5609 bytes / `70b408b6…8205c`；no_label = 13890 / `9b8fc000…d77ff`；reply_log = 8113 / `f1e8431b…54cc6`；其余 6 个为未改的历史输入）；output `snapshot_labels.csv` = 86752 bytes / 上述 sha 匹配。
- 旧 v2.0 目录 4 文件与自身 `SHA256SUMS.txt` 全部匹配；v2.1(r2) 4 文件与自身 SHA 全部匹配；`git diff 33d7c17..HEAD`（新增 r3 的提交）对 v2.0、r2 目录为空；`git status --porcelain -- reports/real_ehs_blind_v2_snapshots/` 为空（工作树无改动）。即旧版确实**只增不改**。
- 当前 HEAD：`8f4bfc4 Record 7 human type/evidence details, #19 box2 final, snapshot v2.2 and 8-image bbox mini-eval`。审计对象（A3 文件、人工表、快照）tracked 工作树干净。

### 6.4 r3 文档矛盾（FAIL 项，必须勘误/新版本）

r3 的数据正确，但三个受哈希保护的说明文件仍是 r2 的旧文案：

- `snapshot_manifest.json` `limitations` L113：“human_risk_type/human_evidence_visual are missing for 7 yes/partial human rows…”——实际 17/17 yes/partial 已填、`human_detail_missing=0`。
- 同文件 L114：“bv2_0097 … conflict_pending; excluded from merged counts”——实际 conflicts 0，0097 已以 partial 计入 merged（partial 25 含它），无 conflict 行。
- `README.md` L5 写“0097 conflict_pending”、L6 写“缺失 human type/evidence 的 7 行见 human_detail_missing”——均与 r3 相反。
- `AUTHORIZATION_DECISION.md` L7–L8 写“7条yes/partial缺human type/evidence、0097冲突pending”并把“用户先确认0097；补7条detail”列为升级前置——这些已完成；仍成立的前置是 104 条 provisional 无人审、source authorization 147 pending 等。
- r2 同款旧文案属历史版本（只增不改保留），可接受；r3 是新建快照却照抄，形成**自相矛盾的说明文本**。若要修：因 r3 被 SHA256SUMS 固定，建议出勘误说明或新一轮 r4，勿静默改已发布哈希文件。
- 另：r3 `owner_instruction.user_quote` 仍是早先“nolabel再發給我一次，buildv2可以先凍結”，`recorded_at` 写成 r3 生成时间 17:27:49；它不能单独作为“用户批准7条detail/终局/新快照”的新授权证据，后者的原始记录是 `a3_optional7_filled.csv` + `human_reply_log.md` 17:27 追加。范围仍仅 internal snapshot，非版权/非 gold。

## 7. 未决清单 / 风险与建议处置

**数据层未决：无**（8 图 26 框、#19 终局、#41 missing1、0097、7 条 detail、r3 计数/哈希都可对账）。剩余是文档/元数据与口径限制：

1. **[需 Lead 决策] r3 说明文本勘误**：r3 manifest limitations / README / AUTHORIZATION 与数据相反（§6.4）。建议新增勘误段落或 r4（更新 limitations/README/AUTHORIZATION 后重算 SHA256SUMS、保留 r3 原样）；不要直接改 r3 文件后仍宣称原哈希不变。若采用 r4，manifest `version` 与目录命名保持映射清楚（当前 r3=Lead 口头 v2.2，manifest “2026-12-19.3”）。
2. **[需 Lead 回填/勘误] A3 #19 终局未传播完整**：`a3_bbox_human_confirmations.json` 的 `note`(L5)、#19 `assumption`(L70 仍“两框暂均unclear”)、`raw_reply_segment`(L74 仍首轮“不确定”)、`reviewed_at`(L76 16:33)、`source`(L78 16:30)、`plastic_jar_note`(L80 仍“1号还是2号待确认”)均旧；实际 confirmed[2]/rejected[1] 与 `plastic_jar_box_id=2` 正确。建议以 `last_user_message` 为原文补一条 17:22 终局字段/勘误，或至少在报告/交接说明该记录 metadata 旧、以确认数组为准。
3. **[需 Lead 回填/勘误] `a3_labeling_filled.csv` L20 #19 notes** 仍“具体1号还是2号待确认”，`a3_labeling_user_replies.md` 末尾仍 17:17“仍待定”、无 17:22 追加；`a3_bbox_user_replies.md` 17:22 已追加（L35–L37），但 labeling 日志未跟上。数值无影响；建议追加 17:22 终局到 labeling 日志或在 CSV notes 标记终局，避免后续误读“pending”。
4. **[口径] #34 CSV 状态**：数值=3 正确但 `annotation_status` 仍 `approx_user_wechat`、无 bbox 备注（§4）。若下游按 `bbox_reconciled_user_wechat` 筛 8 图/对账行会漏 #34；建议 Lead 明确是否补记（不改计数）。
5. **[口径] #41 missing1 无坐标**：GT4 = confirmed 1,2,4 + 用户声明漏 1；缺失对象无框、无法做 IoU/对象级训练框；recall 23/24 将其计 FN 合理但仅是数量级证据，不能当框级定位完成。
6. **[交接文字] “9图”笔误**：17:29 消息与既有 `a3_bbox_human_eval_first8.*` 的 8 图/26 框不一致；请以 8 图为准并在汇报中改口。
7. **[历史文件] `a3_bbox_human_first_pass.json/.md` + confirmations `first_pass_summary` 已过时**：首轮 12 框 9/1/2、90%/75%、4 条待问均被终局取代；`a3_bbox_user_replies.md` 16:33/17:10/17:17 段与 `a3_labeling_user_replies.md` 中的中途“待定”是历史日志。建议在引用处标 superseded，或另存勘误指针，避免被误当 current validity/Go。
8. **[低风险] 双表交集 4 行 evidence/reviewed_at 标注差异**：0003/0025/0032/0097（§5.3）；status/type 一致，快照统一取 no_label。可在 r4/后续备注“交集以 no_label 行作快照来源”，或补注 hard25 旧行。
9. **[非金标限制，仍成立]** r3 为 internal snapshot：104/147 仅 provisional 模型、无人审；43/147 有人工状态，其中 17 yes/partial 已补 detail；147/147 source auth 仍 pending_permission；非协议 `frozen_labels/freeze_manifest`、非 gold、非 blind metric eligible。8 图 bbox mini-eval 是特选、非随机、非独立 test、非 mAP/IoU、非 Go 验收；当前能说的是“人工框确认流程闭环 + 该 8 图小样本 precision 88.46% / proposal-recall 95.83% 的正向 pilot 证据”，不能扩为整体 validity≥80% Go/验收。

## 8. 复核入口

- A3：`reports/fusion/a3_bbox_human_confirmations.json`、`a3_bbox_user_replies.md`、`a3_labeling_filled.csv`、`a3_labeling_user_replies.md`、`a3_bbox_human_first_pass.*`、`a3_bbox_proposals_v2.json`、`a3_bbox_human_eval_first8.*`、`a3_optional7_filled.csv`、`a3_optional7_review.csv`
- blind_v2 人工：`reports/real_ehs_blind_v2_adjudication/human_review_hard25.csv`、`no_label_human_review.csv`、`human_reply_log.md`（+ 只读 first_pass_labels/second_pass_labels/kimi_third_pass/provisional_labels_third_pass）
- 快照：`reports/real_ehs_blind_v2_snapshots/v20261219_provisional_human_override{,_r2,_r3}/`（r3=v2.2；前两者保留）；本报告 `reports/fusion/bbox_reply_audit_r741.md`
