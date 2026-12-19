# A3 对象级bbox人工确认录入工具（待用户回复用）

- 日期：2026-12-19 round733；文件：`scripts/record_bbox_confirmations.py`；测试：`tests/test_record_bbox_confirmations.py`（**13 passed**）；样例dry-run见本节。
- 输入：与V2小表编号对应的微信式回复文本（`--text` 或 `--text-file`）；默认只读 `a3_bbox_proposals_v2.json`，**默认dry-run不写**；`--apply` 才写 `a3_bbox_human_confirmations.json`；已有同#记录默认拒绝覆盖，需`--overwrite`。绝不改提案/场景GT/训练/默认。

## 支持的回复格式（尽力解析，绝不猜）
- `#19：1、2是` → 确认框[1,2]；未提及的提案框列`unspecified_ids`，不会自动当非容器；无漏报声明→status=partial。
- `#14：1是、2是、3不是、4是` → 确认[1,2,4]/拒绝[3]。
- 范围/全称：`1-3是`、`全部是`、`全部不是`、`全部不确定`。
- 否定/重复：`不是`、`否`、`重复`、`非容器`、`无效`、`false/no`；不确定：`不确定`、`unclear`、`看不清`、`无法判断`。
- 漏报：`漏1个`/`少1个`/`缺1个`（只记数量，不编坐标）。

## 安全/一致性规则
- 未提及提案→`unspecified_ids`；非法编号→`invalid_refs`（如#19只有2框却写3是）→`needs_review`；同框冲突（“1是1不是”）→`conflicts`→`needs_review`；无法解析片段→`unparsed_segments`→`needs_review`；缺失/乱码全不代猜。
- 有漏报声明且无冲突/非法/未解析时：`confirmed数量 + missing_reported` 与**你之前人工GT容器数**比对：
  - 相等 → `complete`；
  - 不等 → `count_mismatch`（例如#42 4框GT5，若回“1,2,3是,4不是,漏1个”：3+1=4≠5 → needs_review/count_mismatch，提示你再核对，不修改GT）。
- `reviewer=user-wechat`、`reviewed_at`当前时间/`--now`；`raw_line`原话保留。
- 输出仅人工确认记录，**不是自动GT/训练集**；漏报对象未给框仍只记数量，训练/评估只能使用明确确认的框，missing另记。

## 用法
```
python scripts/record_bbox_confirmations.py --text "#14：1是、2是、3不是、4是；#19：1、2是"       # dry-run
python scripts/record_bbox_confirmations.py --text-file reply.txt --apply                         # 写入
python scripts/record_bbox_confirmations.py --text-file reply2.txt --apply --overwrite           # 显式覆盖同#记录
```
样例dry-run（示例文字非用户回答，未apply）：#14→confirmed[1,2,4]/rejected[3]/partial；#19→confirmed[1,2]/partial；#28（2框GT3）“1、2是，漏1个”→confirmed[1,2]/missing1/complete；#42（4框GT5）“1,2,3是,4不是,漏1个”→flat count_mismatch flagged needs_review。

## 测试覆盖（13）
基本列表、混合判断、漏报一致、漏报不一致、范围、全部是、越界非法、冲突、无法解析、重复/幂等、dry-run不写、apply合并+拒覆盖+显式覆盖、非回复文本忽略。
