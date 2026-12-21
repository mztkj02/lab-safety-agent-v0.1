# r835 · spill / packaging 缺口替换候选侦察（Wikimedia Commons）

> 生成：2026-12-21T08:04:17+08:00（+08:00）· data-license 常驻 r835。只写本目录；未改 fresh60 manifest/图片、r785/r786/r788/r830 等主线产物或代码；未 commit。
> **状态：未标注候选，不是测试集、不是 GT、不是 fresh60 的扩充或替换；没有模型输出，没有调参。**

## 结论先行
- 23 个查询只找到 **1 张**视觉上确实相关的明确开放许可候选：**`Mercury escaped.jpg`（CC BY 4.0，Tavo Romann）**：破损玻璃温度计+橙黄色台面上的汞珠。可作 spill 阳性/破损温度计候选，仍需预注册标注+用户确认；不能自动继承 r785 原样本标签。
- 下载 7 张里其余 **6 张人工看图判为无关**（木刻插图、油画、历史手艺人、室外工业溢撒×2、消防防化训练），不是实验室场景。**净得 1 张，缺口 8 个阳性→最多补 1 个，仍至少缺 7 个**（另 3 个阴性 cleanup 场景也没找到）。
- Commons 搜索 08:00–08:05 一直间歇性 `cirrussearch-too-busy-error`/HTTP 429：24 个页请求中仅 19 个成功（其中 5 个 0 结果）、5 个失败；**这是不完整搜索，不能下“Commons 没有”的结论**。后续可隔时段重试失败查询，或考虑其他明确开放来源；最省事仍是 EPA/CDC 书面确认原图。

## 做法
- r832 结论：r785 待清 15 张里 8 阳性（spill 5 + packaging 3）fresh60 没有同类可替。本轮按 spill / 汞珠 / 破损温度计 / 破损玻璃器皿 / 化学品溢撒 23 个查询另起小池（不是 fresh60）。
- 许可白名单沿用 r801：只收 CC0 / CC BY / CC BY-SA / Public domain，NC/ND 拒。每张保留 license 原文、license_url、artist、page。**只是 Commons 元数据，未逐页重新法律核验，不是法律意见。**
- 排除：重建 data/+reports/ 图片 SHA256 + JSON sha256/title/page 索引（不含本轮目录）；搜索结果 title/page 命中已有语料也剔除；下载后按实际字节 SHA256 再查。**EPA 的几张 mercury spill 清理照（如 EPA workers clean up residential mercury spill 3986684199，2048×1536，PD）已经在已有语料里，被正确排除，不是新候选。**
- 查询 01/02/11/12/21 成功但 0 结果；04/13/19/22 及 23 的第 2 页重试后仍失败。标题提示词首轮太宽（Mercury 车、完整古董温度计）已收紧重筛；最终 7 张均实际下载+人工看 sheet。

## 数字
- 索引：图片 9483，JSON 5413（坏 20），唯一 SHA 11744，唯一标题 3061，唯一页 2928。
- 检索：23 查询 / 24 页记录 → 14 页有结果、5 页 0 结果、5 页失败；去重后唯一标题 278；标题级筛后 eligible 7；被拒 255（{"off_topic_title": 15, "original_too_small": 26, "title_no_spill_packaging_cue": 144, "license_not_allowed": 57, "mime_not_bitmap_jpeg_png_webp": 8, "extreme_aspect": 1, "title_illustration_or_artifact": 4}）；title/page 已在已有语料 16。
- 下载入库 7（查询组：spill 4 / packaging 3）；下载阶段拒 0、失败 0；人工视觉后保留 1。

## 逐张候选 · 人工看图结论（sheet：`sheets/sheet_01.jpg`，2080×1350）

| # | staging file | 原查询组 | 许可 / 作者 | 人工结论 | 说明 |
|---:|---|---|---|---|---|
| 01 | `q05_p64474679.jpg` | packaging_damage | CC BY 4.0 / Tavo Romann | **keep_as_candidate** | 真实彩色照片：破损玻璃温度计横躺，橙色台面上散布许多发亮的汞珠（大珠与小珠）。作者描述 mercury escaped from broken thermometer。可作 spill 阳性候选，也涉及破损温度计包装；不是实验室台面全景，是否纳入及归哪类由标注/用户决定。 |
| 02 | `q16_p11022187.jpg` | spill_or_obstruction | Public domain / Unknown author Unknown author | **reject_illustration** | 19 世纪 PSM 木刻插图（milk and mercury drops 的放射状花纹示意），不是照片。 |
| 03 | `q17_p64105877.jpg` | packaging_damage | Public domain / Hendrick Andriessen | **reject_painting** | Vanitas 静物油画（骷髅、书、破 Roemer 杯），艺术作品，不是实验场景。 |
| 04 | `q18_p36196558.jpg` | packaging_damage | CC BY 4.0 / https://wellcomeimages.org/indexplus/obf_images/3e/da/29e87ec5d41ef67b | **reject_historic_nonlab** | Wellcome 历史黑白照片，街头手艺人修玻璃器皿；非实验室、无风险对象。 |
| 05 | `q23_p16896082.jpg` | spill_or_obstruction | Public domain / Gene Daniels | **reject_nonlab_industrial** | 化学公司室外地面硫磺溢撒（NARA 档案）；工业外景，无实验容器/人员，不是实验安全场景。 |
| 06 | `q23_p24719027.jpg` | spill_or_obstruction | Public domain / US Army communications photo shoot | **reject_nonlab_industrial** | 冲绳室外五氯苯酚（PCP）泄漏现场，桶/工业区；非实验室。 |
| 07 | `q23_p27532357.jpg` | spill_or_obstruction | Public domain / LCPL Patrick McMahon | **reject_nonlab_hazmat** | 美军消防员穿防化服在训练池处置化学品泄漏；应急响应场景，非实验室内容器/热源风险对象。 |

### 保留候选 #01 的出处
- title: `File:Mercury escaped.jpg`（pageid 64474679）
- page: https://commons.wikimedia.org/wiki/File:Mercury_escaped.jpg
- license: CC BY 4.0；https://creativecommons.org/licenses/by/4.0；AttributionRequired=true；Copyrighted=True
- artist: Tavo Romann；Credit: Tavo Romann
- description: Mercury escaped from broken thermometer. Note that mercury droplet is a perfect wide angle lens and all lights used are reflected back at mercury surface. This image is taken from video "Mercury - an alien metal" at chemicum channel in Youtube.
- staged: `reports/fusion/resident_optimizer/data_license/spill_packaging_scout_r835/staging/q05_p64474679.jpg`（1280x853，152996 B，JPEG）SHA256 `6be6b4d5683b4c1d0319cc942de9f6bb33070921f7395912ad277100b7dc4f4e`；原图 3840x2560，source url https://upload.wikimedia.org/wikipedia/commons/2/2c/Mercury_escaped.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original
- 外部再分发该图需署名 Tavo Romann + CC BY 4.0 链接 + 标注改动（裁剪/缩放/重编码）；本目录仅本地缩略研究副本。作者自述来自其 YouTube «Mercury - an alien metal» 视频帧，非独立法律核验。

## 边界 / 下一步
- #01 是人眼看过认为相关的**未标注候选**：不是 GT，未画框/未定风险类别；若要补 r785 的缺口，需要独立预注册标注+用户确认，另起新版本 manifest；不得改 fresh60，不得改冻结 r785 标签或分母。
- 最多补 **1** 个阳性角色（spill 或 packaging 二者择一，不能同时算两个样本），原来 8 个阳性缺口仍至少 7；且这只是单图、无实验室全景/容器热源，代表性有限。
- 失败查询可隔时段再试；其它线索：明确开放学术/政府图片（逐项确认许可）、自己拍摄/有授权的汞泄漏教学现场、或向 EPA/CDC 申请书面复用确认（可保留原 15 张内部用量，不急着删）。
- 复现：`.venv\Scripts\python.exe -X utf8 reports/fusion/resident_optimizer/data_license/spill_packaging_scout_r835.py <index|search|screen|download|sheets|report>`；search 有缓存，`--refresh` 会重试全部（会再次遇 busy）。

