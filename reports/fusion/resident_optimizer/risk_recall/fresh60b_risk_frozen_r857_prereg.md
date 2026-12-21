# r857 预注册：在全新未用池 fresh60b（r853）上冻结应用 risk 流水线（v3.1 + v3.2 → union → gated zoom）

- 日期：2026-12-21 12:17（Asia/Shanghai）；作者：risk-recall 常驻轮。
- 池子：`data/real_ehs_fresh_test_r853/`（fresh60b；60 张 freshb_001..060；manifest sha256 `7692d220f6d44e931af75209f5f4fbd25d26a74387330aac38341abf6b40a8ee`）。
  由 data-license r853 12:00 采集：CC0/PD/CC BY/CC BY-SA 干净许可；与 r785/r786/r801 SHA 交集 0；**当时未标注、无预测、未被任何模型碰过**（data-license `fresh60b_r853.md`）。
  注：data-license r848 更正 r801 fresh60 已被用于模型探索、不再是 blind；本流水线**改用新的 r853**，不碰 r801，也不改 r853 任何文件。
- 本轮**只在冻结协议后调用模型**；不调参、不看 gold（也没有 gold）；结果为「冻结预测文件」，**不是分数、不是验收**。

## 冻结协议（全部与 r785 的 v3.1/v3.2 盲评相同；先写死再看结果）
1. Prompt 正文 = `prompt_v31_blind_only_r816.md`（sha256 前缀 62afdc19af041723）与 `prompt_v32_blind_only_r822.md`（3c253bdfa134cd57）**逐字**，只作请求 text 的首段。
   紧接固定 wrapper（每图一句，无样本特判）：
   `\n\n【本次输入】下面这张图的 sample_id 是 {sample_id}。只输出该图的 JSON（一个 JSON 对象，不要 markdown 围栏，不要别的文字）。`
2. 模型：CommandCode `deepseek/deepseek-v4.1-flash`（latest），直连 `https://api.commandcode.ai/provider/v1/chat/completions`；
   `reasoning_effort=off`、`temperature=0`、`max_tokens=4096`；一张图一次请求（image_url data URI，原 jpg 字节原样，不缩放不裁剪）。
3. 分片：按 r853 manifest 顺序 3 片 **20/20/20**（freshb_001–020 / 021–040 / 041–060），对 v3.1、v3.2 各跑一遍 → 60×2=120 次调用；并发 8 workers；增量落盘 `fresh60b_risk_r857/risk_{v31,v32}_part{1,2,3}.json`。
4. 解析：取响应第一个 `{` 到最后一个 `}` 做 `json.loads`；要求字段 `predicted_risk_types`(list) / `prediction_status` / `auto_decision_allowed` / `sample_id`；失败最多重试 4 次，仍失败如实记 error 不静默。
5. 聚合（冻结规则同 r833/r834）：
   - union = v3.1∪v3.2 类型并集；status：任一 yes→yes，否则有类型→partial，否则 no（r785 statusfilled 复算 0 mismatch 的同一规则）。
   - gated zoom：`zoom_recheck_r833.py --outdir fresh60b_zoom_r858 --manifest data/real_ehs_fresh_test_r853/manifest.json`（同 r833 prompt 逐字/3×3 切片 0.4W×0.4H/最长边 1024/q90/temp0/max_tokens700/10 workers，60×9=540 次）；
     union 非空 → `final = union ∪ zoom_flags(any-tile spill/packaging suspect)`；union 为空 → 不并回，仅 `zoom_review_note`。
6. 不设任何「成功判据」：无 gold。产出只报描述统计（union 阳性数/类型计数/status、zoom flag 数、并回/仅 review 的样本）与预测 CSV。
   未来若拿到独立 GT，直接用 `scripts/evaluate_holdout_r777.py` 的 `score()` 评分；那之前不得写成「r853 漏报 x%」。
7. 铁律：r853 这一跑之后就是「已用预测池」；不得在此池上做任何阈值/措辞选择。要调，只能在 r785 回溯或新池。

## 产物
- 本文件；`fresh60b_risk_r853run.py`（v3.1/v3.2 盲评 runner）；`fresh60b_risk_r857/`（parts+run log）；
- `fresh60b_zoom_r858/`（zoom slices/results）；`fresh60b_union_gatedzoom_r859_score.py`；`fresh60b_r859/report_r859.md`、`summary_r859.json`、`predictions_final_fresh60b_r859.csv`。
