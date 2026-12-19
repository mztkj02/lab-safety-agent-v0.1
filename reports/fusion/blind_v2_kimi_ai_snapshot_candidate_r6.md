# blind_v2 AI视觉复核内部候选快照 r6（非gold）

- 新目录：`reports/real_ehs_blind_v2_snapshots/v20261220_kimi_ai_review_candidate_r6/`；基于canonical r5（147行），**r5/r4未改**。
- **AI复核内部候选，不是人工金标/不是gold/不是验收/不是新授权**；source authorization仍147/147 pending。

## 1. 构成与计数

- 147行 × 44列（原r5 28列全部保留且值不变；追加16列：human_reviewed、kimi_ai_*、merged_*_v6、冲突标记）。
- human 43行：原human标签/证据/来源不变；`human_reviewed=True`。
- Kimi AI 104行：`human_reviewed=False`；**yes 12 / partial 43 / no 49**；risk_type yes-only：{'food_or_drink': 2, 'flammable_near_heat': 1, 'spill_or_obstruction': 1, 'reagent_management': 8}；active_heat：{'no': 100, 'yes': 1, 'unclear': 3}。
- merged_v6：**yes 21 / partial 51 / no 75**；origin：{'human_wechat': 43, 'kimi_ai_visual_review': 104}。
- provisional vs Kimi AI 状态一致 19/104，**冲突 85/104**（原provisional列保留、冲突未人工仲裁）。

## 2. 关键flags（全部未升级）

- `is_gold=False`（147/147）；`evaluation_eligible=False`；`freeze_eligible=False`；`blind_metric_eligible=False`；`public_release_allowed=False`；`protocol_frozen_labels=False`；`model_run_count=0`。
- `source_authorization_status`仍147/147 `public_official_page_no_open_license_pending_permission`；未产生frozen_labels/freeze_manifest；双标/仲裁/独立holdout/人工复核104未完成。

## 3. 用途/限制

- 可用于内部工程测试、人审优先队列（partial43 + 冲突85）、AI证据审计、AI-review与provisional差异分析；**禁止**作为盲测指标/验收/人工gold对外。
- 104条仍缺人工复核；45?（85条provisional-Kimi冲突）需人审/仲裁；Kimi与provisional同属模型信号，不是独立人工真相。
- 文件全LF；SHA256SUMS覆盖除自身外6文件；主工作树验证6/6（详见JSON artifacts）。

## 4. 文件
- `.gitattributes`, `README.md`, `ERRATA.md`, `AUTHORIZATION_DECISION.md`, `snapshot_labels.csv`, `snapshot_manifest.json`, `SHA256SUMS.txt`。
