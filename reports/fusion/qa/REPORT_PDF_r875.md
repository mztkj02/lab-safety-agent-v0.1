# r875 一页纸 PDF 报告 + 「我的分析记录」数据层

**状态**：完成（只新增文件，未改 `app/server.py` / `ui/index.html`，未 commit）
**范围**：`src/report_pdf_r875.py`（模块）+ `scripts/make_report_pdf_r875.py`（CLI）+ `tests/test_report_pdf_r875.py`（测试）
**结论**：能从现有 report JSON 直接生成 A4 一页纸 PDF（含原图/bbox、发现清单、整改建议、边界声明、签字栏、页脚页码），并能在磁盘上列出/读回全部已有分析结果，作为「我的分析记录」的数据层；**尚未接 server/ui**，接线是下一步。

---

## 1. 交付物

| 文件 | 行数/大小 | 作用 |
| --- | --- | --- |
| `src/report_pdf_r875.py` | 1437 行 / 61 KB | `build_report_html` / `generate_pdf` / `list_analysis_records` / `load_analysis_record` |
| `scripts/make_report_pdf_r875.py` | 184 行 / 7.8 KB | CLI：`--latest` / `--id` / `--report` / `--list` / `--no-pdf` |
| `tests/test_report_pdf_r875.py` | 425 行 / 16.6 KB | 22 个测试（含真打 PDF） |
| `reports/fusion/qa/demo_report_r875.pdf` | 1 页 / 425 KB | 样例（有原图，mock 报告） |
| `reports/fusion/qa/demo_report_r875_bbox.pdf` | 1 页 / 312 KB | 样例（有原图 + bbox 叠加 + 编号） |
| `configs/ux_copy_r875.json` | 只读 | ux-content-r875 产出的文案包；本模块只读、不写 |

没有新增依赖：`Pillow`（已在 requirements.txt）做原图缩放，`pypdf`/`PyMuPDF`（venv 已有）只用于 PDF 体检与页码，**缺了也只是降级，不影响出 HTML**。

## 2. 数据来源（三种已存在的报告形状都吃得下）

1. `reports/sessions/<报告目录>/<sample_id>_report.json`（`/api/latest`、`/api/report/<sample_id>` 返回的结构）
2. `reports/fusion/*/…/run_artifacts/sessions/*/…_report.json`（fusion 跑批快照）
3. 其它历史 run 出来的同构 json（`final_risk_eval*`、r839 ablation 等），只要给 `--report` 路径

读取的字段：`sample_id / input_path / source_image / scenario / mode / analysis_mode / strategy_version / generated_at / frame_count / duration_ms / model_calls / summary{total,effective,high_risk,needs_human_review,conflict_count} / findings[] / conflicts / disclaimer / pending_review`。全部按「有就取、没有就降级」处理，缺字段不会崩：

- `findings[].severity` 缺失时回落到 `status`（`uncertain` → 「待复核」），排序用 `high > medium > low > uncertain`；
- `status == "rejected"` 的条目**不进清单**，只在表下写一行「另有 N 条模型候选已被复核驳回」；
- `summary` 缺失时从 `findings` 现算。

## 3. 报告版面（A4，严格一页为目标）

`build_report_html(result)` 输出的是**自包含 HTML**（原图以 data URI 内嵌，不依赖 Edge 读本地文件），用 Edge 打印即成一页 PDF：

```
标题栏  LabScope 实验室安全分析报告｜报告编号 R875-<时间戳>｜生成时间｜样例｜记录编号
元信息  场景 / 运行模式 / 策略版本 / 分析方式 / 帧数 / 耗时 / 模型调用
一、风险概览   4 个数字卡：有效条目 / 高风险 / 待人工复核 / 分歧(已驳回)
二、现场画面   原图 + bbox 叠加（有才画）+ 图注
三、发现清单   序号 | 风险类型(中文) | 级别(色块) | 一句话证据(含置信度) | 位置 | 状态
四、整改建议   按 risk_type 去重，优先 ux_copy 的 advice，其次 finding.recommendation，最后内置简版
五、边界声明   研究原型 / NO-GO / 仅供参考 / 不替代正式评估 / 未识别≠安全 + 系统原始 disclaimer
六、签字确认   检查人 / 复核人 / 整改确认 × 签字 + 日期
页脚（每页重复）  LabScope · 研究原型 · 仅供内部复核 · 报告编号 ｜ NO-GO · 不替代正式安全评估
页面下边距        PyMuPDF 盖「第 i 页 / 共 n 页」
```

- **中文字体**：`Microsoft YaHei / 微软雅黑 / PingFang SC / Noto Sans CJK SC` 回退链，不打包字体。
- **一页保证**：图片 `max-height:44mm`，表格 8.6pt，签字栏 8.6mm/行，`@page margin 11/11/14/11mm`。已用 5 份真实报告（含 1 条/3 条发现、有图/无图）验证全部 1 页；发现条数过多时会自然溢到第 2 页（`max_findings` 默认 8）。
- **mock 报告照实标注**：`mode=mock` 时元信息写「模拟模式（mock，不构成真实识别结论）」，不会伪装成真实识别。

## 4. bbox 叠加规则

- 只画**未被驳回**的条目，框上编号 = 发现清单序号（`1,2,3…`），读者可对照；
- 坐标兼容 `bbox` / `bbox_xyxy` / `box` / `boxes[]`（像素 xyxy，字典式也行）、`bbox_norm_xyxy`（0–1）；
- 像素坐标用原图宽高（Pillow 读）换算成百分比，CSS 绝对定位到图片框上，**缩放不影响对齐**；
- 颜色按级别：高 `#c0392b`、中/预警 `#d68910`、低 `#1f618d`、待复核 `#7b2d8e`；外圈加白色描边，深色照片上也看得见；
- 一条 finding 只画一个框（多框会糊），没有图或没有坐标就整段不出。

## 5. UX 文案包（只读 `configs/ux_copy_r875.json`）

按 ux-content-r875 的双写口径读取，schema 容错（`risk_types[*].name/.advice/.fixes`、`risk_type_names`、`advice`/`recommendations`、顶层扁平都能吃）：

- 风险类型中文名 → `risk_types[*].name`
- 整改建议 → `risk_types[*].advice`（没有则用 `fixes` 拼成一句）
- 级别名 → `severity_labels` 只采纳 `high/medium/low`；`uncertain:"看不准"` 这类口语**不进正式报告**，仍用「待复核」
- `coverage == "coverage_gap"` 的类型（food_or_drink / container_bulging）在建议后追加橙色标签，文案**照抄团队口径**：`必须人工确认（系统不自动判定，只提示）`——不会写成「不必复核」
- 文件缺失/解析失败 → 用模块内置简版（`DEFAULT_ADVICE`，覆盖 risk_registry 的 7 类视觉风险 + 5 类传感器风险），不抛异常

## 6. PDF 生成（Edge headless）

```python
generate_pdf(html_path, pdf_path, edge=None, timeout=120, stamp_pages=True)
# → {"ok": True, "path", "bytes", "pages", "header_ok", "edge", "stamp": {...}}
```

- 浏览器：`C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`（也认 `Program Files`、`EDGE_PATH`、`--edge`）；
- 参数：`--headless=new --disable-gpu --no-pdf-header-footer --run-all-compositor-stages-before-draw --virtual-time-budget=4000 --print-to-pdf=<out> file:///<html>`，并用临时 `--user-data-dir`，**不会和用户正在开的 Edge 抢 profile**；
- 校验三件套：文件存在 + `%PDF` 头 + 大小 > 1 KB；`inspect_pdf()` 再报页数（pypdf 优先，PyMuPDF 兜底）；
- 页码：PyMuPDF 在页边距居中盖「第 i 页 / 共 n 页」（`china-s` 内置字库），不压正文与页脚条；无 PyMuPDF 时跳过，页脚仍有品牌+编号，版面不会破；
- 失败不抛异常，返回 `ok=False + error`，CLI 退出码 3，并提示 `--no-pdf --html-out` 兜底（浏览器 Ctrl+P 也能存 PDF）。

## 7. 「我的分析记录」数据层

```python
list_analysis_records(root=None, dirs=None, limit=None) -> list[dict]
load_analysis_record(record_id, root=None) -> {"record": ..., "report": {...}}
```

- 默认扫描：`reports/sessions/**` + `reports/fusion/*/run_artifacts/sessions/**`（跳过 frames/tools/crops/uploads），解析失败的单个文件跳过，不影响整表；
- 返回字段：`id / time / title / summary / top_risk / top_risk_cn / high_risk / finding_count / needs_human_review / mode / scenario / severity / path / report_path / has_md / has_image`，按 mtime→time 倒序；
- **id 口径复用 `events.report_id_for_path`**：新报告 = 报告目录名（如 `20261221_140426_812753_flammable_01`），旧报告 = `legacy_<hash16>`，与 `/api/report/<sample_id>?report_id=…` 一致，接线时不用二次映射；
- `load_analysis_record` 支持 id / 报告目录名 / sample_id / 直接给 `*_report.json` 路径，找不到抛 `KeyError`。

当前仓库实测可索引 **7 条**（`python scripts/make_report_pdf_r875.py --list`）：

```
2026-12-21 14:05:37  20261221_140426_812753_flammable_01      flammable_01          待复核  风险 3 条（高 0，待复核 1）
2026-12-11 11:00:59  20261211_110058_348889_synth_ppe_missing_02  synth_ppe_missing_02  中      风险 1 条（高 0，待复核 0）
2026-12-11 10:30:52  20261211_103051_synth_ppe_missing_01      synth_ppe_missing_01  中      风险 1 条（高 0，待复核 0）
2026-11-29 15:40:08  20261129_154008_acetone potassium …     acetone potassium …   低      风险 1 条（高 0，待复核 0）
2026-11-29 15:34:32  20261129_153432_acetone potassium …     acetone potassium …   低      风险 1 条（高 0，待复核 0）
2026-11-29 15:34:26  20261129_153426_acetone_potassium_…     acetone_potassium_…   —      未识别到明确风险
2026-11-29 15:33:26  20261129_153326_台面丙酮_高锰酸钾        台面丙酮_高锰酸钾        —      未识别到明确风险
```

## 8. 用法（CLI）

```bash
# 最近一次分析 → 一页 PDF
python scripts/make_report_pdf_r875.py --latest --out out.pdf

# 按「我的分析记录」id
python scripts/make_report_pdf_r875.py --id 20261221_140426_812753_flammable_01 --out out.pdf

# 直接给报告 JSON（验证/归档用）
python scripts/make_report_pdf_r875.py --report "reports/sessions/20261129_153326_台面丙酮_高锰酸钾/台面丙酮_高锰酸钾_report.json" --out out.pdf

# 只列记录 / 只出 HTML（不依赖 Edge）
python scripts/make_report_pdf_r875.py --list --limit 20
python scripts/make_report_pdf_r875.py --latest --no-pdf --html-out report.html
```

实测输出：

```
[ok] PDF: …\reports\fusion\qa\demo_report_r875.pdf
     大小：约 425 KB（Edge 每次输出字节数会差几百字节，属正常）｜页数：1｜Edge：msedge.exe
     记录：20261211_110058_348889_synth_ppe_missing_02｜2026-12-11 11:00:59｜风险 1 条（高 0，待复核 0）
```

Python 里直接用：

```python
from report_pdf_r875 import build_report_html, render_report_pdf, list_analysis_records

html = build_report_html(result)                      # 只要一份 report dict
render_report_pdf(result, "out.pdf")                  # 一步出 PDF
records = list_analysis_records()                     # 我给「我的分析记录」列表用
```

退出码：`0` 成功 / `2` 找不到记录或报告 / `3` PDF 生成失败。

## 9. 测试

```bash
.venv\Scripts\python.exe -m pytest tests/test_report_pdf_r875.py -q
# 22 passed in 6.38s
```

覆盖点：

| 类别 | 断言 |
| --- | --- |
| 结构 | 标题/编号/样例/四张卡/六个小节/签字栏/页脚齐备；真实 session JSON 能渲染 |
| 排序与过滤 | 高风险在前；`rejected` 不进清单但计数提示保留 |
| 建议 | ux_copy 命中优先、口径覆盖；无配置时回落内置简版；`coverage_gap` 提示语原样保留且**不含「不必复核」** |
| 安全 | 证据里的 `<script>` 被转义；级别名不采纳口语「看不准」 |
| 图片/bbox | 像素→百分比换算（`left:50.00%`）、`bbox_norm_xyxy`、编号 chip、无图不出图区 |
| 记录索引 | 时间倒序、字段完整、坏 JSON 跳过、按 id / sample_id / 路径三种方式读回、缺记录抛 `KeyError` |
| PDF | 非 PDF 文件 `header_ok=False`；缺 HTML 时报错不抛；**真打一份 PDF** 校验 `%PDF`、页数、`第 1 页` 文案（Edge 不存在自动 skip，本机已实跑通过） |
| CLI | `--list --json`、`--no-pdf --html-out`、缺失记录返回 2 |

## 10. 局限（如实写）

1. **没接 server/ui**：没有 `/api/report/<id>/pdf` 路由，也没有「我的分析记录」页面按钮；目前只能命令行/脚本调用。分配给我的范围是「只写新文件、不改 server.py 与 index.html」，接线留给下一步。
2. **不写数据库**：记录索引每次实时扫盘（当前 7 条、单条 ~10 KB，毫秒级）；分析结果上万条时需要加缓存或落 sqlite（`reports/events.sqlite3` 的 `report_id` 已可复用）。
3. **页码依赖 PyMuPDF**：没有 PyMuPDF 时只有页脚品牌行、无「第 i 页」；正文排版不受影响。
4. **一页是「排得下就一页」**：发现条数多（>8 条会截断）+ 长证据 + 有图时可能到第 2 页；没有做「按内容自动缩放字号」的循环排版。
5. **依赖 Edge**：`find_edge()` 找不到就出不了 PDF（会报错并提示走 HTML）。Linux/无 Edge 环境需换 Chromium 内核浏览器（参数一致，改 `EDGE_CANDIDATES` 即可）。
6. **研究原型口径**：报告里写死 NO-GO / 不替代正式评估；mock 报告明确标「模拟模式」，不构成真实识别结论。领导看的版本若要对外，需要另走正式评估流程。
7. **图片只在能解析到路径时才嵌**：`input_path` 指向的临时目录被清掉后（`D:\XHHinfo\tmp\…`），报告会退化成纯文字版（不报错）；需要图文一致时请用 `reports/uploads/` 下的正式上传件。
8. 未做签名/防篡改、未做多语言、未做水印与二维码。

## 11. 下一步接线建议（不在 r875 范围）

1. `app/server.py` 加只读路由：`GET /api/report/<sample_id>/pdf?report_id=…` → `render_report_pdf(...)` 到 `reports/exports/` 后 `send_file`；
2. `GET /api/records` → 直接 `list_analysis_records()`，`GET /api/records/<id>` → `load_analysis_record()`，替代/补强 `/api/latest`；
3. `ui/index.html` 结果页加「下载 PDF」按钮、「我的分析记录」侧栏（`time/title/summary` 三列 + 时间倒序）；
4. 若要「历史里的每次分析都能回看」，把 `report_id` 落到 `reports/events.sqlite3` 并加 `created_at` 索引，索引函数改成先查库、miss 再扫盘。
