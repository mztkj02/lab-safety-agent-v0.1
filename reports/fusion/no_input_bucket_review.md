# 无输入 FN 桶复核

- blind_v1 的 3 个 no-input FN：004 flammable、005 reagent、015 reagent（仅冰箱/unknown checks）。
- `src/focused_review.py` 的 `review_image`：当 `SAFETY_FOCUSED_DS_REVIEW=all` 且 `SAFETY_FOCUSED_DS_INCLUDE_NEW=1` 时，`excluded` 被清空，triggers 包含 `flammable_near_heat` 和 `reagent_management`，与初始 findings/lab_items 是否有线索无关。
- 当前 A dev 运行正是该配置（见 `reports/fusion/AB_MEASUREMENTS` 相关运行记录 / fusion review）。
- 因此 no-input 3 不能靠“补触发入口”安全修复；需要改进上游 VLM/focused prompt 或补新数据。没有用 blind_v1 重跑或调参来验证。
