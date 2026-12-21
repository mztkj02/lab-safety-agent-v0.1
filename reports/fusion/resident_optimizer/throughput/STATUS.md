# throughput STATUS（最后更新 2026-12-21 13:52 Asia/Shanghai，r834）

- **本轮（13:45–13:52，r834）**：把 CPU 门控（纯黑跳过 / 近重复合并 / 每 10 s 强制审计）前置到真实 v3.1 协议的 1 FPS paced 90 帧流（16 workers、max_tokens 2600、1024 px、off-peak），并接真 `MainpathOrchestrator`。脚本 `paced_gated_r834.py`，报告 `throughput_v31_gated_r834.md`。
- **r834 关键数字**：同 90 帧到达，VLM 调用 **90 → 36（−60%，0.405 次/s）**：changed_vlm 30 + audit_vlm 6 + neardup_coalesce 27 + blank_skip 27；**36/36 HTTP 200、stop、严格有效**（最大 completion 1764）。在飞 max 6 / 均 3.56，queue wait 0；门控开销 **均 1.472 ms / p95 2.129 ms**，到达滞后 max 0.6 ms。
- **延迟没变快**：36 次调用延迟均 **10.09 s**、p50 10.88 / p95 13.55 / max 17.12；changed 帧到达→结果均 **10.50 s** / p95 15.09 / max 17.12；排空尾 13.12 s。送审的都是长输出帧（completion 均 953.6，288–1764）。成本 **$0.000109/到达帧 → $0.398/h @1 FPS offered**（36 次共 $0.009845），较同流 ungated off-peak $0.781/h 约 −49%。
- **⚠️ 发现缓存/合并被防抖放大**：90 帧 ledger 90、audit_ok、confirmed 0；routes auto 14 / human 37 / abstain 3 / none 36；`alert_triggered_this_frame` **7 次全部发生在 neardup_coalesce 帧**（1 次独立 VLM AUTO 结果被继承成连续 2 帧 → streak=2 触发；alert_manager 去重后 6 个 candidate；ungated 同流仅 1 个）。**上线缓存前须在 orchestrator 让缓存命中帧不计 debounce streak / 标 evidence_independent=false；本轮不改主线，留 evidence-audit/fp-gate/flow 线。** 另：黑帧 skip 在 orchestrator 是 no_candidate，语义应与真 no-risk 区分并计运维告警（可能摄像头断线）。
- **门控结论边界**：省 60% 调用来自这批拼接式视频 1/3 纯黑转场 + 1/3 近重复（diff 0.1–0.2）——同一 36 帧上定的阈值（in-sample），真实连续画面/病灶缓慢变化是否漏报未验；未 claim 达标。门控买到的是调用量/费用/并发余量，不是低延迟。
- **仍有效的旧结论**：r833 v3.1 真实协议单帧延迟 6–10 s、p95 12–15 s、max 27 s；1 FPS paced 在飞 5–9 为 Little 定律所限 → 单摄 8–16 workers 足够，24–32 不增吞吐（撤回 r832 的 24–32 建议）；r832 压缩无加速且改判定；`max_tokens=2600` 消除截断（r832/r833/r834 累计 92+150+36 全 stop）。
- **用量**：r834 36 次 / $0.009845（off-peak）。r831–r834 保留数据 487 次 / ≈$0.138（含 r832 作废预试 ≈$0.143）。key 未泄漏。
- **下一步**：① 让 orchestrator 修 debounce 缓存计数（跨线建议）并在 gated 下复跑；② 多摄/更高到达率的 paced（门控让 VLM 0.405/s，可按 2–3 摄 offered 1 FPS 测，但需真实不同画面）；③ 更严格门控（运动/变化区域）+ 漏报验证（需金标/risk 线）；④ 黑帧→运维事件语义；⑤ 真实 RTSP/连续变化画面、缩短输出对延迟/召回影响。
- 产物：本目录 r831–r834 报告/脚本/JSON/JSONL/log；只写本目录，未改 `src/`/`configs/`/主线，未 commit；无阻塞。
