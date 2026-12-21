# DEMO_r856 · 功能演示视频（一页速览）

- **成片**：`lab_safety_demo_r856.mp4` —— **92.8 s** · **1440×900** · 30 fps · H.264 High / yuv420p · 7.38 MB（7,380,743 bytes）· 无音轨 · faststart
- **SHA-256**：`E8A78F01E12B9B3EACB3E0551FB7ECF9CCB58C32C01EB12ADB487D76A89EB992`
- **结构**：片头 1 + 真实界面 20 + 结尾卡 1 = 22 个画面（20 个内容场景，3.2–4.6 s/幕）
- **采集**：本机真实 GUI server `http://127.0.0.1:8000`，Edge headless CDP 1440×900；只读操作，未改 config / 未提交复核。
- **覆盖**：首屏视觉引导 → AI 透明总览 → 识别准确率（23 行/4 组：84.51% / 46.74% / 6.45%）→ 本地多路融合 / 我的模型 → 模型网关 / 本地发现 / 路由预览 → 模型设置 → 事件复核 → 策略版本（v0.9-rules-fast + 回滚）→ trace / report / bbox / feedback / inventory → 「真实成绩与边界」结尾卡（85 / 47 / 44 / 6.45% / 1.02 FPS / ≈62% / **NO-GO**）。
- **边界**：准确率一律「仅供参考·非验收」；trace / report / bbox 三幕是 `GET /api/latest` 恢复的 **mock 模拟报告（2026-12-11）** 并在字幕里明确标注；全片不 claim 完成。
- **QA**：`qa/contact_sheet_22.png`（成片每幕中点抽帧 4×6）、`qa/frame_00..21.png`；细节与脚本见 `DEMO_SCRIPT_r856.md`，机器可读时间轴见 `scenes_r856.json`。
