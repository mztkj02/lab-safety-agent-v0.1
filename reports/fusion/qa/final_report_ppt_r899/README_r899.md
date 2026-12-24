# LabScope 工科导论结题报告 · r899 交付说明（r900 增补版）

> **r906 最新增补（2026-12-24）**：请使用 `LabScope_结题报告_r906.pptx` / `.pdf`。它在原第 33 页后、致谢前插入
> 第 34–35 页「r906 最新增补」（多账号/三层权限/多端会话/操作审计/公网通道/安全 P1 修复），原致谢页移到第 36 页作为最后一页，
> 并刷新第 24–26 页的 12-24 04:15 token 与子智能体统计（19.89B / 79,010 条 / 1,007 会话，其中 995 子智能体）。
> 旧 `LabScope_结题报告_r899.pptx` / r899 PDF 原样保留；`build_deck_r899.py` 现在输出 r906 文件名。
> 数据依据同目录 `../TOKEN_SNAPSHOT_r906.md`。

## 交付文件

| 文件 | 说明 |
|---|---|
| `LabScope_结题报告_r899.pptx` | 34 页，16:9，6 个部分 + 2 个特别篇；每页带演讲者备注 |
| `LabScope_结题报告_演讲稿_r899.docx` | 逐页讲稿 + 3 人时间分配表 |
| `LabScope_结题报告_r899.pdf` | PowerPoint 导出的预览（34 页） |
| `preview_sheet_r899.png` | 34 页拼图预览 |
| `build_deck_r899.py` / `build_script_docx_r899.py` | 可重跑的生成脚本 |

## 比第一版加了什么（r900 增补）

- **字号整体降一档**（FONT_SCALE 0.88）：标题 32–35pt，正文 17–23pt，脚标 11–13pt；仍高对比、深底白字 / 浅底墨青字。
- **开发模型明细表**（第 25 页）：22 组 provider × model，含条数、totalTokens；8 家 provider。
- **Token 柱状图**（第 26 页）：前 10 名 + 其他 12 组合并，右侧给 input / cacheRead / output、主会话 vs 子智能体、消息与会话数。
- **特别篇 A · 人性化设计**（P11–P14）：告警与通知（去抖 / opt-in / 白名单摘要）、6 条「小别扭 → 已修」UX 对照、
  四件特色（本地 Ollama、全过程透明、证据五件套 + 回滚、文档与测试）。
- **特别篇 B · 走过的弯路**（P28–P31）：训练集当测试集的教训、6 个踩过的坑、Swarm / Teamwork 的做法与翻车。

## 时间与分工（约 19 分钟；讲稿 5,258 字）

| 组员 | 负责部分 | 页码 | 字数 | 预计 |
|---|---|---|---:|---:|
| 组员 A | 01 项目全貌 + 04 架构与关键设计 + 06 成果·局限·展望 | P01–P06、P19–P22、P32–P34 | 1,887 | 6:50 |
| 组员 B | 02 功能全景 + 特别篇 A 人性化设计 + 03 真机演示 | P07–P18 | 1,800 | 6:40 |
| 组员 C | 05 我们付出的努力 + 特别篇 B 走过的弯路 | P23–P31 | 1,571 | 5:55 |

- 6 个编号部分仍是 3 的倍数：`01 项目全貌 / 02 功能全景 / 03 真机演示 / 04 架构与关键设计 /
  05 我们付出的努力 / 06 成果 · 局限 · 展望`；两个特别篇为额外加更（SPECIAL A / B，用 UX、OOPS 大字版式）。
- 姓名处 `______` 待填（P01 封面、P36 致谢）。

## 视觉（对齐软件 UI）

- 深青绿 `#0A3433` / 墨青字 `#0B3B3C` / 主青 `#18A999` / 浅薄荷 `#E3F4EF` / 背景 `#F6FAF8`；
  风险提示沿用界面的琥珀 `#B47B0E` + `#FFF3D6`。
- 字体：微软雅黑（数字用 Segoe UI）。章节页用深青底 + 01–06 大号 + 同心圆「镜头 / 眼睛」母题。
- 全部截图都带 1px 浅青描边。

## 截图来源（全部真实、已内嵌）

- `../gui_human_e2e_r897_shots/`：空白 Edge 配置 + CDP 模拟鼠标键盘 + 真实 CommandCode Key 的 12 张
  （39/39 断言、3 次模型调用、23,314 tokens、101.0 s、11 findings / 2 high）。PPT 用了 06 / 10 / 11。
- `../ppt_shots_r899/`：同一隔离副本补截的 9 张（settings_after_fix、benchmark、events、records、
  stream、report、inventory、versions、settings_profiles）；PPT 用了 events、benchmark 小图。

## 数据口径

- 4,397 passed / 2 skipped：`../full_pytest_r19_after_fixes.txt`
- 18 轮复审（R1–R18）、末两轮零新编号发现：`../reaudit11`–`../reaudit18` 的 CLOSURE
- 19.26B tokens 总消耗（19,255,820,228）、76,618 条 assistant 消息、982 个子智能体、994 个相关会话：
  `../LAB_SAFETY_AGENT_FULL_RETROSPECTIVE_20261222.md` §16.3（00:45 快照）
- 模型明细 / token 分布（第 25–26 页）：同快照的 `by_model`（22 组，合计 19,255,820,228）
  - 前三：commandcode deepseek-v4.1-flash 7.546B · stepfun step-5 5.056B · deepseek-account deepseek-flash 4.182B
  - cacheRead 18,785,127,473（97.56%）；主会话 9.10B / 子智能体 10.15B
- 28 路复审 / 约 7.38 万行、首轮 430 条（P0 5 / P1 91 / P2 334）：同上 §0
- 1.042 FPS（视频 8 并发 24 帧）、1.000 FPS（流 24 并发 90 帧）：同上 §0 第 8 条
- UX 复审 61 张截图 / 14 条 / P1 6 条全修：同上 §10.1；数据泄漏与「经验包」数字见 §6.1 C1–C4
- Swarm：28 路 / 430 条 / 91 P1 / 12 缺完成 / 4 组重复 / 92% 广播噪音：同上 §7

## 重新生成

```powershell
cd reports\fusion\qa\final_report_ppt_r899
..\..\..\..\.venv\Scripts\python.exe -X utf8 build_deck_r899.py
..\..\..\..\.venv\Scripts\python.exe -X utf8 build_script_docx_r899.py
# PDF：PowerPoint COM 打开 pptx → SaveAs(pdf, 32)
```

## r901 补记（12-23）
- 体积 44MB 的 COCO yolo26m 已内置为 models/ppe_zoom_yolo26m.pt（sha256 401CEA9A…D0B7）；src/ppe_zoom.py 的 DEFAULT_WEIGHTS 改为仓库相对路径；tests/test_ppe_zoom.py 6 passed；commit 70636d0。
- 第 20 页底部加「内置权重」一行、该页讲稿补一句；共 34 页。
- 复盘 §16 补记：全仓扫描结论 + 剩余缺口（expert_router 的 7 个权重缺、仅 env 显式开启才用）。
