# GT 质量审计 r818 — 56 张 AI GT（merged_boxes_r786）模型评估/共识

> **状态：模型评估/共识（GLM-4V-Flash + MiniMax），不是人工验收、不是 gold、不是用户确认。**
> GLM（智谱）与 MiniMax（CommandCode）在本任务中**只用于评估/审计**，未用于生成训练数据或作为生产模型。
> 2026-12-21 02:35 CST · 未 commit · 只写 `reports/fusion/resident_optimizer/eval_panel/`。

## 0. 结论（先看）

1. **GLM-4V-Flash：能识图，但不能胜任叠图框审计。** 8/8 收图、8/8 返回合法 JSON，但**全部判 `ok`**；其中 5 张给出模板化、可证伪的 `"#N 把铁架台当容器"`（N 实际是瓶/罐/烧杯）。它自测 commons_245 红框只覆盖约 **20%–25%** 的瓶子，审计 JSON 却写 `missed: []`。**GLM 的 `ok` 不能作为 GT 合格证据**（与队友 `alt_vlm/glm56/glm56_bbox_r819` 的 GLM-4V-flash AP50=0.0000 一致）。
2. **MiniMax（minimax/minimax-m3.1-flash）：能识图、可作独立评估票。** 有效复核 5 张：**major 3**（commons_293、commons_245、risk_164）、**ok 2**（risk_111、labshield_164_head）。注意是 reasoning 模型：`max_tokens=6000` 时 reasoning 5999 用尽、content 为空；`24000` 才稳定返回（reasoning 4.8k–11.7k tokens，单张 1–3 分钟）。
3. **Panel（8 张 / 251 框，占全部 443 框的 56.7%）裁决：major 4 / minor 3 / ok 1。**
   - major：**commons_293、commons_245、commons_095、risk_164**
   - minor：**risk_057、risk_111、commons_356**
   - ok：**labshield_164_head**
   主要问题：**dense 货架系统性漏框（首要）> 框偏松/一框多瓶 > 框过高/下移 > 少数器械、管架、装置圈进容器框**。
4. **对“56 张 AI GT 可信度”的结论：不能整体当作参考 GT。** 它只是 AI 预标草稿，需复核/重标。若一定要用于 bbox 定位评测：**建议先剔除 4 张 major（155 框 = 35.0% of 443）**；3 张 minor 只能带 caveat 作参考；本次抽样里只有 **labshield_164_head** 可直接当“AI 共识下的参考”。14 张 0 框图与 4 个 heat_source 框**未被本轮审计**，不能假设它们没问题。

## 1. 审计对象与抽样

- 对象：`reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json`（schema `independent-bbox-expand-r786-merged-v1`，created 2026-12-20T21:55+08:00，`status=AI_preannotation_pending_user_confirmation`，`not_gold=true`）。
- 规模：**56 张 / 443 框 = 439 container + 4 heat_source**；40 条 uncertain 分属 31 张；14 张 0 框图；13 张 ≥10 框（325 框），29 张 1–9 框（118 框）。
- 抽样 **8 张 = 251 框**（**56.7%** 全部框、**57.2%** container 框；8/56 图 = 14.3%）。这是**有意偏向 dense 图**的样本：含 6 张 lead 指定 dense（commons_293/245/095、risk_057/111/164）+ 2 张对照（commons_356、labshield_164_head）；8 张均为 ≥10 框图（13 张 dense 图里取了 8 张，覆盖其 251/325 = 77.2% 的框）。
- **commons_311 不在 `merged_boxes_r786` 中**（holdout manifest 有该图，但 r786 没有它的任何框），由 **commons_356（10 框）** 替代。
- **覆盖缺口**：本轮 8 张全是 container，**4 个 heat_source 框（在 risk_074、commons_115、commons_331、commons_177）一张都没抽到**；14 张 0 框图、29 张 1–9 框的小图也没审。

## 2. 方法

1. **叠图**（`gt_audit_overlay_r818.py`）：原图上 `container` 画红框 + 框序号（1..N，按 y→x 排序）；`heat_source` 画蓝框 + H1..Hn；500px 原图放大 2.6×（长边约 1300），1280px 图 1.17×（长边 1500）；顶部加 46px 图例条。序号 → `box_id` 映射在 `results/overlay_map.json`。
2. **同一份 prompt** 分别问 GLM / MiniMax（`gt_audit_api_r818.py`）：逐框判断是否真实容器/热源、有无错框/漏框/错位；输出严格 JSON：`{"verdict":"ok|minor_issues|major_issues","fp_comments":[...],"missed":[...],"notes":"..."}`。判定门槛写进 prompt：ok=无明显问题；minor=少量明显问题（约≤10% 框）；major=问题较多/严重、系统性错位或大量错漏。
3. **GLM**：`https://open.bigmodel.cn/api/paas/v4/chat/completions`，`glm-4v-flash`，temp 0.1，`max_tokens=1024`（1400 时 HTTP 400: 限制 [1,1024]）。8 张各 1 次有效调用。
4. **MiniMax**：`https://api.commandcode.ai/provider/v1/chat/completions`（浏览器 UA），`minimax/minimax-m3.1-flash`，temp 0.1，`max_tokens=24000`（6000 会截断为空 content）。有效 5 张；commons_095/risk_057/commons_356 未跑 MiniMax。
5. **Panel 复核**：逐张看叠图 + 对可疑区域做 4–8× 放大（`gt_audit_zoom_r818.py`，`diag/`）；并用 `bbox_detect/highres_r809` 的**独立高分辨率重标**做方向性互证（`gt_audit_crosscheck_r818.py`）——那是另一条 Kimi 视觉流程的 AI 重标，**不是人工 gold**，只用来看“是否漏了一大片”。
6. **质量事件（必须说明）**：第一版叠图有 **+46px header 偏移 bug**（框在 canvas 和 out 上各画一次，第二次漏加 header 偏移，整组框上移 46px）。首轮 MiniMax 在 labshield 上返回“框整体上移约 40 余像素”，据此定位并修复。v1 的图与结果已归档到 `overlays_bad_shift46_v1/`、`results_bad_shift46_v1/`，**不参与任何计数**；下文全部基于修复后的 v2 叠图。教训：模型反馈可以暴露叠图 bug；每次叠图必须先肉眼验 1–2 个框的贴合度。

## 3. 模型识图验证

### 3.1 GLM-4V-Flash — 收图 OK，审计输出不可用

| 项目 | 结果 |
|---|---|
| HTTP / 解析 | 8/8 成功，8/8 合法 JSON（content 48–67 tokens；prompt_tokens 2084–2767，含图像 token） |
| verdict | **ok 8 / minor 0 / major 0** |
| fp_comments | 5 张有，均为 `"#N 把铁架台当容器"` 模板（见下表）；missed 全空（commons_293 给 `[""]`） |

GLM 点名的 5 个“铁架台”实际是什么（对照 `overlay_map.json`）：

| 图 | GLM 断言 | 该序号实际框 |
|---|---|---|
| commons_293 | #14 把铁架台当容器 | c005，`bottle` [112,74,125,98]，柜内层板上的小瓶 |
| commons_245 | #38 把铁架台当容器 | c02，`storage_canister` [99,249,134,321]，底层大储罐 |
| commons_095 | #22 把铁架台当容器 | c010，`bottle` [78,179,92,221]，左侧台面瓶 |
| risk_111 | #19 把铁架台当容器 | c017，`beaker` [170,278,197,323]，布后小烧杯 |
| labshield_164_head | #24 把铁架台当容器 | c21，`jar` [466,562,518,616]，橙色盖小瓶 |

补充 sanity probe（`results/glm_vision_sanity_probe.json`，不参与 8 张计数）：

| 问 | GLM 答 | 解读 |
|---|---|---|
| 干净 commons_245 有多少瓶罐？ | `1000-1200` | 极度高估（实际约几百）；但知道“非常多” |
| commons_245 叠图红框覆盖约百分之多少瓶子？ | `20% - 25%` | **与它自己审计的 `missed: []` 直接矛盾** |
| 干净 commons_293 有多少瓶罐？ | `100-150` | 与 highres 重标 151 接近，粗粒度数量感有 |
| risk_164 手里拿的是什么？ | “一支试管” | 与 GT `test_tube` 一致；但该物更接近注射器/移液器（见 §5） |

**判断**：GLM-4V-Flash 能接收图像并做粗粒度语义/数量判断，但作为“叠图逐框审计员”不成立：all-ok、模板化 fp、漏报与自查矛盾。**其 `ok` 不计为证据。** 旁证：同队 `alt_vlm/glm56/glm56_bbox_r819` 的 GLM-4V-flash bbox 评估 AP50=0.0000、140 框 77.9% best IoU<0.1。

### 3.2 MiniMax — 可识图、可作独立评估，但需大 token 预算

- 图像输入正常（prompt_tokens ≈ 2.2–2.5k），能读框号、位置并给具体漏框区域。
- `max_tokens=6000`：commons_293 `finish=length`、reasoning 5999、**content 为空**；`24000` 稳定成功（reasoning 4835–11180，completion 4956–11896）。
- 调用波折：commons_293 首调 6000 截断 → 24000 重试成功；risk_111 两次上游 `server_error` / HTTP 524 → 之后重试成功（1 次）；其余一次成功。共 **5 张有效**。
- 结论：**可作独立评估票**（与它 bbox 评分 AP50 0.3226 的“中档可用”定位一致）；但仍是模型判断，会漏（如把 risk_111 的管架框 #17 判成 ok），需 panel 复核。

## 4. 逐图审计（8 张，251 框）

| sample | GT 框 | MiniMax | Panel | 主要问题 | 建议 |
|---|---:|---|---|---|---|
| commons_293 | 81 | major | **major** | 下半部 2+ 层系统性漏框；顶排框偏低 10–20px；框偏大；#80 疑耗材盒 | **剔除** |
| commons_245 | 39 | major | **major** | 大面积漏框；框偏松（宽/高 1.75×/1.81× 一框多瓶） | **剔除** |
| commons_095 | 24 | — | **major** | 24 vs 独立重标 106；装置/过松框；背景/台面漏框 | **剔除** |
| risk_164 | 11 | major | **major** | #2–#10 框过长含管架；#1 疑注射器；漏托盘小瓶 + 2 高试管 | **剔除** |
| risk_057 | 40 | — | **minor** | #1 一框两瓶；若干框偏松；底层/柜边少量漏框 | 带 caveat 参考 |
| risk_111 | 21 | ok | **minor** | #17 管架+多支竖管一框；少量深色瓶漏 | 带 caveat 参考 |
| commons_356 | 10 | — | **minor** | 试管框近似、重叠（#5/#7）；可能漏 1–2 管 | 带 caveat 参考 |
| labshield_164_head | 25 | ok | **ok** | 总体贴合；#25 疑为白色标签/条状物 | 可参考（AI 共识） |

### 4.1 commons_293 — **major_issues**（81 框；建议剔除）
![commons_293](overlays/overlay_commons_293.png)
- **漏框（首要）**：只框到上/中层；左侧柜体 #73–#69 下方两层、底层，右侧柜体 #76–#75 下方两层、底部左侧，至少 20+ 显眼瓶罐未框（MiniMax 列出 3 组）。独立 highres_r809 重标 **151 框 vs GT 81 框**，仅 **10/81** GT 与其 IoU≥0.5；71/81 GT best IoU<0.5。
- **错位/偏大**：顶排 GT 框整体**偏低约 10–20px**（框落在瓶底/层板间，未套住上层瓶身，见 `diag/diag_293_topleft_gt_red_hr_green.png`，红=GT、绿=highres）；单框高/宽中位是 highres 单瓶框的 **1.38×/1.08×**。
- MiniMax 另指 **#80** 疑为彩色印刷盒（耗材盒）而非容器，待核。
- uncertain 4 组都集中在底层密瓶（实际都是容器）→ 未入框。

### 4.2 commons_245 — **major_issues**（39 框；建议剔除）
![commons_245](overlays/overlay_commons_245.png)
- **漏框**：39 框只覆盖左上、右上、上中三小块 + 底柜 2 罐；中/右/左中货架几乎全漏。MiniMax 列 4 个漏框区域（右侧顶部红框行以下各层多排大瓶、中央货架数十瓶、左侧靠墙中部多排细颈瓶、中央台面数个瓶/烧瓶）。独立重标 **275 框**；仅 **2/39** GT 与其 IoU≥0.5。
- **框偏松**：GT 框中位宽 **1.75×**、高 **1.81×** 于 highres 单瓶框（一框包 2–3 个瓶）。目视与 `diag/diag_commons_245_gt_red_hr_green.png` 一致。
- 好的一面：39 框基本都对应真实瓶罐（MiniMax 未报错框；panel 同意），无热源误框。

### 4.3 commons_095 — **major_issues**（24 框；建议剔除）
![commons_095](overlays/overlay_commons_095.png)
- 独立 highres 重标 **106 框 vs 24**；仅 7/24 IoU≥0.5；17/24 best IoU<0.5、11/24 <0.3（`diag/diag_commons_095_gt_red_hr_green.png`）。
- 左上多处红框套在**立管/冷凝管类装置**或过松罩住整组器皿（#7–#11、#17–#24 一带），不是单支容器；#19 覆盖到人手/布。历史实验室背景的**中部货架大量小瓶、右侧台面瓶罐、前景瓶**未框；uncertain 的 3 处也指向右侧拥挤玻璃器。
- 24 框里还有若干“整组一框/偏大”的框，IoU 低不只是漏标。

### 4.4 risk_164 — **major_issues**（11 框；建议剔除）
![risk_164](overlays/overlay_risk_164.png)
- **框过高/下移**：#2–#10（9 框）从管口一直画到管架底部（y≈190–290，框高 80–100px；试管可见高度约 40–90px），混入大量管架；`diag/diag_risk_164_gt_red_hr_green.png` 红框明显压在绿框下方并向下延伸。highres 重标 19 框 vs 11；仅 2/11 IoU≥0.5、5/11 best IoU<0.3。
- **#1 疑似注射器/移液器**（器械/耗材，GT 标 `test_tube`），只套住局部且含手套背景（MiniMax 同判）。
- **漏**：管架后 2 支高试管；右下浅色小架约 6 个带盖小瓶/离心管（GT 自己的 uncertain 也提到该区域）；GT 把该区域留成 uncertain 没画框。MiniMax 同判。

### 4.5 risk_057 — **minor_issues**（40 框；带 caveat 参考）
![risk_057](overlays/overlay_risk_057.png)
- 40 框覆盖柜内多数瓶罐，整体对位尚可（多数瓶的帽/身都在框内）。
- **#1 一框包 2 瓶**（前方白瓶 + 后方深色瓶，`diag/zoom_risk_057_60_25_260_130.png`）；若干框偏松/跨层。
- 底层货架、柜边仍有若干明显瓶未框（`diag/zoom_risk_057_280_140_500_375.png`）；无独立 highres 注解、未跑 MiniMax，不能说“无漏框”。

### 4.6 risk_111 — **minor_issues**（21 框；带 caveat 参考）
![risk_111](overlays/overlay_risk_111.png)
- 多数瓶罐框对位合理：顶部 9 个深色瓶、中层 5 小瓶、下层 2 大瓶、台面烧瓶/小瓶/烧杯。
- **#17** 套住白色圆盘管架 + 多支竖管（多物体/装置）却标成 `flask`（`diag/clean_risk_111_right_325_225.png`），不合“单容器一框”，应拆管或排除。
- #19 是布后小烧杯（容器，`diag/zoom_risk_111_150_230_400_365.png`）；GLM 的“#19 铁架台”错误。左侧/中层货架仍有少量深色瓶未框。MiniMax 判 ok，panel 因 #17 降为 minor。

### 4.7 commons_356 — **minor_issues**（10 框；带 caveat 参考）
![commons_356](overlays/overlay_commons_356.png)
- 手持锥形瓶、台面 2 个锥形瓶、烧杯对位可；色谱柱/夹具/软管按协议排除（正确）。
- **#2–#8 试管框近似、互相重叠**：`#7`（`glass_vessel` [388,413,415,462]）与 `#5`（`test_tube` [393,414,406,482]）高度重叠，疑似重复/边界不清（`diag/zoom_commons_356_330_400_430_510.png`）；细管被遮挡，可能漏 1–2 支。未跑 MiniMax、无 highres 注解。

### 4.8 labshield_164_head — **ok**（25 框；可参考）
![labshield_164_head](overlays/overlay_labshield_164_head.png)
- 25 框总体贴合：1 量筒、2/3/5 深色瓶、4/7 两只白瓶（`diag/zoom_labshield_164_head_820_220_1020_490.png`）、6 锥形瓶、8 烧杯、9–24 小瓶阵列（`diag/zoom_labshield_164_head_390_360_630_630.png`）均对应可见容器；右托盘注射器/黑色铁架台未框（正确）。
- 小瑕疵：#25 [620,598,668,620] 是白色标签/条状物，是否独立小瓶存疑；#17/#19/#21 蓝盖瓶与下层深色瓶略有重叠但可接受。MiniMax 同判 ok。

## 5. 交叉印证：highres_r809 独立高分辨率重标（**AI 非人工，非 gold**）

来源：`reports/fusion/resident_optimizer/bbox_detect/highres_r809/{sample}/annotations.json`（另一条 Kimi 视觉流程，只看原图分块重标）。**只用于方向性互证**；与 r786 的标注约定/粒度不同（它逐瓶更细），不能当精确“召回率”。

| sample | GT 框 | highres 框 | GT 被 highres 匹配(IoU≥.5) | highres 被 GT 匹配 | GT best IoU<.5 | GT best IoU<.3 |
|---|---:|---:|---:|---:|---:|---:|
| commons_095 | 24 | 106 | 7 (29.2%) | 7 (6.6%) | 17 | 11 |
| commons_245 | 39 | 275 | 2 (5.1%) | 2 (0.7%) | 37 | 12 |
| commons_293 | 81 | 151 | 10 (12.4%) | 10 (6.6%) | 71 | 39 |
| risk_164 | 11 | 19 | 2 (18.2%) | 2 (10.5%) | 9 | 5 |
| **合计** | **155** | **551** | **21 (13.5%)** | **21 (3.8%)** | **134 (86.5%)** | **67 (43.2%)** |

- 匹配率低有两重原因：① GT 大量漏框；② GT 框偏大/一框多瓶/下移，导致即使该位置“有框”也 IoU<0.5（245 宽 1.75×、293 高 1.38×、164 高 1.35×）。
- 另一独立佐证：`bbox_detect/highres_pilot_r810.md` 里 commons_095 重标 102 框、risk_164 19 框（与 r809 同向）。**这些也都是 AI 重标，不是人工验收。**

## 6. 汇总

### 6.1 三个口径的判定数

| 口径 | ok | minor_issues | major_issues | 说明 |
|---|---:|---:|---:|---|
| GLM-4V-Flash（8 张，raw） | **8** | 0 | 0 | **不可用作证据**：模板化、自相矛盾 |
| MiniMax（5 张有效） | **2**（risk_111、labshield_164_head） | 0 | **3**（commons_293、commons_245、risk_164） | 可作独立评估票 |
| **Panel 裁决（8 张）** | **1**（labshield_164_head） | **3**（risk_057、risk_111、commons_356） | **4**（commons_293、commons_245、commons_095、risk_164） | 目视 + zoom + MiniMax + highres 互证 |

### 6.2 主要问题类型（按严重度）

1. **dense 货架系统性漏框（主导）**：commons_293 / commons_245 / commons_095 漏掉整层或大半货架；risk_164 漏托盘小瓶；其余 3 张轻度漏。抽样 8 张里 7 张有漏框。
2. **框偏松 / 一框多瓶**：commons_245（1.75×/1.81×）、commons_293、commons_095、risk_057 #1。
3. **框错位 / 过高 / 下移**：commons_293 顶排偏低 10–20px；risk_164 #2–#10 过长含管架。
4. **误框 / 类别边界**：risk_164 #1 疑注射器；commons_095 立管/冷凝管；risk_111 #17 管架多管；commons_293 #80 疑耗材盒。
5. **重叠/重复框**：commons_356 #5/#7；试管细框互相重叠。
6. **uncertain 未入框但多为真容器**：抽到 16 条 uncertain（40 条中），如 commons_293 的 4 组底层密瓶、risk_164 的托盘小瓶。

### 6.3 对“56 张 AI GT”的可信度结论

- **不能整体当参考 GT（非人确认）**：8 张抽样（251 框 = 57%）中 4 张 major、3 张 minor、仅 1 张 ok；4 张 major 全是 dense 图（且 13 张 dense 图贡献 325/443=73% 的框）。
- **定位类用法（AP/IoU/recall）**：r786 的漏框会**系统性压低 recall**、松框/错位会扭曲匹配，**不建议直接用它评估/排名检测器**；至少剔除 4 张 major（155 框 = 35.0% of 443）。
- **语义/风险口径**：本轮只审 container/heat 框，不涉及风险标签；不要把本结论外推成“风险 GT 可信”或“风险 GT 不可信”。
- **哪些图有问题建议剔除或标“存疑”**（仅限这 8 张；其余 48 张未审、状态未知）：
  - **建议剔除出定位评测 / 标“存疑（GT 漏框+错位）”**：`commons_293`、`commons_245`、`commons_095`、`risk_164`
  - **标“参考（有 caveat，需逐框复核）”**：`risk_057`、`risk_111`、`commons_356`
  - **可作“AI 共识下的参考”**：`labshield_164_head`（仅此 1 张；仍是 AI 评估，不是人工确认）
- **未审计、不得默认没问题**：14 张 0 框图（`risk_124、risk_136、risk_154、risk_163、extkimi_001/003/004/005/009/010、epaextra_002/004/007/011`）在 dense 普遍漏框的背景下，**0 框不能当作“无容器”**；4 个 heat_source 框（risk_074、commons_115、commons_331、commons_177）同样未审。

## 7. 建议（给 lead / 后续 owner）

1. **暂停把 r786 当作 bbox 参考 GT 出分**；若必须用：剔除上述 4 张 major，且对其余 3 张 minor 的结果注明“AI 预标、有漏框/松框，数字仅诊断”。
2. **重标优先序**：dense（≥10 框）图用 highres_r809/r810 的 3× 分块 + 5× 细节流程重标；统一约定“一个独立容器一个框、不合并、不过松、不把管架/装置/器械算容器”。
3. **做叠图 QA**：每个框至少叠图肉眼抽验；本次 +46px 偏移 bug 说明叠图必须独立校验（可用“框内颜色/边缘与物体边缘重合度”检查）。
4. **补审**：14 张 0 框图做负例审计（防漏光）；4 个 heat_source 框单独审；40 条 uncertain 逐条落框/弃用。
5. 若需要“能用的参考 GT”：只把通过逐图复核的图（如 labshield_164_head）纳入，并始终标注“AI 预标 + 模型审计，非人工确认（not gold）”。

## 8. 文件与复现

脚本（均在 `eval_panel/`）：
- `gt_audit_overlay_r818.py` — 生成 8 张叠图 + `results/overlay_map.json`
- `gt_audit_api_r818.py` — GLM / MiniMax 调用（`glm|minimax|minimax_low`）
- `gt_audit_zoom_r818.py` — 可疑区域放大图
- `gt_audit_crosscheck_r818.py` — 与 highres_r809 的 IoU 互证
- `gt_audit_report_r818.py` — 汇总 JSON

产物：
- 叠图：`overlays/overlay_<sample>.png`（8 张）
- 逐图模型结果：`results/glm_<sample>.json`（8）、`results/minimax_<sample>.json`（5）
- 辅助：`results/overlay_map.json`、`results/crosscheck_highres_r809.json`、`results/glm_vision_sanity_probe.json`、`results/gt_audit_summary_r818.json`
- 诊断放大：`diag/*.png`（12 张：GT 同 highres 对比 ×4、zoom ×6、clean ×2）
- 作废归档：`overlays_bad_shift46_v1/`、`results_bad_shift46_v1/`（+46px 偏移 bug 的首轮，不参与计数）

复现（key 从 User env 读取，不写盘、不打印）：
```powershell
$env:ZHIPU_API_KEY=[Environment]::GetEnvironmentVariable('ZHIPU_API_KEY','User')
$env:COMMANDCODE_API_KEY=[Environment]::GetEnvironmentVariable('COMMANDCODE_API_KEY','User')
.venv\Scripts\python.exe reports\fusion\resident_optimizer\eval_panel\gt_audit_overlay_r818.py
.venv\Scripts\python.exe reports\fusion\resident_optimizer\eval_panel\gt_audit_api_r818.py glm
.venv\Scripts\python.exe reports\fusion\resident_optimizer\eval_panel\gt_audit_api_r818.py minimax commons_293 commons_245 risk_111 risk_164 labshield_164_head
.venv\Scripts\python.exe reports\fusion\resident_optimizer\eval_panel\gt_audit_crosscheck_r818.py
.venv\Scripts\python.exe reports\fusion\resident_optimizer\eval_panel\gt_audit_report_r818.py
```

**边界声明**：本文全部是模型评估/共识（GLM-4V-Flash、MiniMax、panel 目视、highres_r809 AI 重标），**不是人工验收、不是 gold、不是用户确认**；不能写成“GT 已通过人工确认”。GLM 与 MiniMax 仅用于评估审计，未用于生成训练数据或生产模型。
