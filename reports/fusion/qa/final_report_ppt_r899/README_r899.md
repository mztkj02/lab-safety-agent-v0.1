# LabScope 工科导论结题报告 · r899 交付说明

## 交付文件

| 文件 | 说明 |
|---|---|
| `LabScope_结题报告_r899.pptx` | 24 页，16:9，6 个部分（3 的倍数）；每页带演讲者备注 |
| `LabScope_结题报告_演讲稿_r899.docx` | 逐页讲稿 + 3 人时间分配表（组员 A/B/C 各 2 个部分） |
| `LabScope_结题报告_r899.pdf` | PowerPoint 导出的预览（24 页） |
| `build_deck_r899.py` / `build_script_docx_r899.py` | 可重跑的生成脚本 |

## 时间与分工（约 18:05）

| 组员 | 负责部分 | 页码 | 预计 |
|---|---|---|---:|
| 组员 A | 01 项目全貌 + 05 我们付出的努力 | P01–P06、P19–P21 | 6:20 |
| 组员 B | 02 功能全景 + 03 真机演示 | P07–P14 | 6:10 |
| 组员 C | 04 架构与关键设计 + 06 成果·局限·展望 | P15–P18、P22–P24 | 5:35 |

- 讲稿 3,360 字（24 页备注同文）。姓名处 `______` 待填（P01 封面、P24 结语）。
- 全部 6 个部分编号为 01–06；目录页写明了三位组员的分工。

## 视觉（对齐软件 UI）

- 取自 LabScope 界面：深青绿 `#0A3433` / 墨青字 `#0B3B3C` / 主青 `#18A999` / 浅薄荷 `#E3F4EF` / 背景 `#F6FAF8`；
  风险提示沿用界面的琥珀色 `#B47B0E` + `#FFF3D6`。
- 字体：微软雅黑（数字用 Segoe UI）；标题 36–40pt（封面 92pt），正文 20–26pt，脚注 14–18pt。
- 深底白字 / 浅底墨青字，高对比；所有截图都带 1px 浅青描边。
- 章节页用深青底 + 大号 01–06 + 同心圆「镜头/眼睛」母题；与软件的绿色呼吸感一致。

## 截图来源（全部真实、已内嵌）

- `../gui_human_e2e_r897_shots/`：空白 Edge 配置 + CDP 模拟鼠标键盘 + 真实 CommandCode Key 的 12 张
  （39/39 断言、3 次模型调用、23,314 tokens、101.0 s、11 findings / 2 high）。
  PPT 用了：06（保存并测试成功）、10（结果）、11（模型调用轨迹）。
- `../ppt_shots_r899/`：同一隔离副本补截的 9 张（settings_after_fix、benchmark、events、records、
  stream、report、inventory、versions、settings_profiles）。PPT 用了 events 与 benchmark 两张小图。

## 数据口径

- 4,397 passed / 2 skipped：`../full_pytest_r19_after_fixes.txt`
- 18 轮复审（R1–R18）、末两轮零新编号发现：`../reaudit11`–`../reaudit18` 的 CLOSURE
- 19.1B tokens、76,242 条 assistant 消息、980 个子智能体、992 个相关会话：
  `../LAB_SAFETY_AGENT_FULL_RETROSPECTIVE_20261222.md` §15.8（20:57 快照，19,165,361,413）
- 28 路复审 / 约 7.38 万行、首轮 430 条：同上 §0
- 1.042 FPS（视频 8 并发 24 帧）、1.000 FPS（流 24 并发 90 帧）：同上 §0 第 8 条

## 重新生成

```powershell
cd reports\fusion\qa\final_report_ppt_r899
..\..\..\..\.venv\Scripts\python.exe -X utf8 build_deck_r899.py
..\..\..\..\.venv\Scripts\python.exe -X utf8 build_script_docx_r899.py
# PDF：用 PowerPoint COM 打开 pptx → SaveAs(pdf, 32)
```
