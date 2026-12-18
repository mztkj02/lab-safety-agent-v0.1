# LabScope 键盘焦点与触控热区修复（F-01 / F-02）

日期：2026-12-19  
分支：`1218noon`；任务基线 HEAD `8aaca00`（工作区未提交；实施期间其他并行任务另有未提交改动，本任务只改下列 3 个文件）  
任务：`task-21`（`gui-a11y-focus`）

## 结论

真实截图复核的两项非阻塞问题已修复：

- **F-01 已修**：`#panel-result` 仍是 Tab 停靠点，但键盘聚焦时出现 3px 青色实线焦点环 + 柔和外晕；桌面 `scrollY` 保持 0，手机第 4 次 Tab 不再从 0 自动跳到 161px，`scrollY` 保持 0、标题仍在首屏可见。
- **F-02 已修**：`换一组` 点击框由 55×19.2 扩到 71×39.2（桌面/手机），手机 `#help` 由 17×25 扩到 44×44；图标/文字视觉位置、模式药丸、示例网格、整页高度均未变，默认首屏截图与修复前逐字节同哈希。
- 回归：`tests/test_gui_a11y.py`（2 条静态 + 1 条真实 Edge DOM 断言）3 passed；`tests/test_gui.py` 37 passed；两者合计 **40 passed in 8.03s**；全量 `pytest -q` **1036 passed, 2 skipped, 2 xfailed, 3 warnings in 27.99s**；内联脚本 `node --check` exit 0；`git diff --check` 通过。

## 实际修改

只改 `ui/index.html`、新增 `tests/test_gui_a11y.py`、新增本报告；未提交 Git，未改 finding 判定、API、设置脚本、`tests/test_gui.py` 或其他已有测试（`tests/test_gui.py` 的 37 条来自并行任务 settings-security-hardening，本任务未触碰）。

### 1. F-01：焦点可见 + 消除手机自动跳滚（`ui/index.html:39-43`）

原实现：全局 `:focus-visible` 有青色环，但 `.panel:focus{outline:none}` 无条件把面板焦点环清掉；`#panel-result` 初始 `tabindex="0"`，`selectTab()` 又把活动面板 `p.tabIndex` 设为 0，于是它成为停靠点却无任何可见焦点；手机上 Chrome 为露出整块 1013px 高的面板，把页面滚到面板顶（`scrollY 0→161`）。

本次选择复核建议中的**“保留停靠点但必须有可见环 + scroll-margin”**方案，而不是移除 `tabindex=0`：已有 `tests/test_gui.py::test_tabpanels_synchronize_visibility_and_focusability` 明确断言初始 `tabindex="0"` 与 `p.tabIndex = active ? 0 : -1`；本任务不允许改既有测试，因此保留该契约。新 DOM 测试对两种方案都兼容（若后续移除停靠点，只要不再出现“不可见/跳滚”的停靠点即通过）。

```css
:focus-visible{outline:3px solid #3bafac;outline-offset:3px}
.panel:focus:not(:focus-visible){outline:none}
#panel-result{scroll-margin-top:240px}
#panel-result:focus-visible{outline:3px solid #3bafac;outline-offset:3px;box-shadow:0 0 0 4px #3bafac2e}
```

- 仅非键盘焦点隐藏面板 outline；键盘聚焦走 `:focus-visible`，得到可见环。
- `#panel-result` 另给 `box-shadow` 外晕，大面板边界在桌面/手机都清楚可见（截图见下）。
- `scroll-margin-top:240px` **大于**面板的文档起始偏移：实测桌面面板顶 `y=197.2`、手机面板顶 `y=161.1`。Chrome 聚焦超大元素时会把“元素顶 − scroll-margin-top”对齐视口顶，`197.2−240 < 0`、`161.1−240 < 0`，目标滚动量被钳到 0，所以 Tab 到面板不再发生任何自动滚动，标题/顶栏留在原位。
- 其他活动面板同样继承全局 `:focus-visible` 环（不再被裸 `.panel:focus` 清掉）；本任务仅对 `#panel-result` 定义 scroll-margin。

### 2. F-02：触控热区（`ui/index.html:128-129`、`ui/index.html:371-372`）

```css
/* 换一组：全局桌面/手机 */
#swapSamples{font-size:12px;gap:5px;padding:10px 8px;margin:-10px -8px}
/* ≤640px 手机帮助（原 #help span{display:none} 只留图标） */
#help{min-width:44px;min-height:44px;justify-content:flex-end;padding:0;margin:-10px 0 -10px -27px}
```

- `换一组`：上下各 10px、左右各 8px 内边距把边框盒从 55×19.2 扩到 71×39.2；等量负外边距吸收增量，margin-box 仍为原 55×19.2，行高、图标/文字位置、下方 10px 间距均不变。实测热区底 `494.9` 仍 ≤ 样例网格顶 `496.3`（无重叠误触），中心与四角 hit-test 均命中自身/子节点。
- 手机帮助：`min-width/min-height:44px` 把图标按钮由 17×25 扩到 44×44；`margin-left:-27px` 吸收新增的 27px 宽度，图标仍贴右缘（右缘保持 `x=373`），模式药丸仍为 `x=224,w=105`，热区 `x=329..373,y=5..49` 完全在 55px 顶栏内且不压药丸（左缘 329 = 药丸右缘 329）。桌面 `#help` 仍为 76×28.8，未改。
- 未改文案、DOM 结构、点击处理（`swapSamples` 原 click 监听保持）。

## 真实浏览器证据

用 bundled Node + Edge 159 headless（CDP，与复核 `capture.mjs/probe.mjs` 同路径）对**修复前 HEAD 副本**与**最终工作区 UI** 各跑一遍；全程 `file://` 离线演示态、未联网、未调模型/API、未写仓库资产（未覆盖 `reports/fusion/gui_screenshot_review_assets/` 原始证据）。证据保存在仓库外 `D:\XHHinfo\tmp\gui-a11y-evidence\`（`baseline_probe.json`、`final_probe.json` 与截图；探针 `D:\XHHinfo\tmp\gui-a11y-probe.mjs`）。

| 检查 | 修复前（HEAD `8aaca00` 副本） | 修复后（最终工作区） |
| --- | --- | --- |
| 桌面第 5 次 Tab → `DIV#panel-result` | `outline:none`，`boxShadow:none`，`scrollY=0`（与首屏同像素，无反馈） | `outline: solid 3px rgb(59,175,172)` offset 3px，`box-shadow: rgba(59,175,172,.18) 0 0 0 4px`，`scrollY=0`；截图可见整圈青色外框 |
| 手机第 4 次 Tab → `DIV#panel-result` | `outline:none`，**`scrollY=161`**，面板顶被滚到 `y=0.1`，顶栏/标题滚出视口 | `outline: solid 3px rgb(59,175,172)` offset 3px + 外晕，**`scrollY=0`**，面板仍 `y=161.1`，标题/顶栏完整在首屏；环在面板上缘/左右缘可见 |
| 手机第 3 次 Tab → `#help` | 17×25 @(356,14.5)（焦点环可见） | **44×44** @(329,5)，焦点环可见且不裁切 |
| 桌面 / 手机 `#swapSamples` | 55×19.2 | **71×39.2**（内容中心不变），焦点环可见且不压样例；四角 hit-test 命中按钮 |
| 其他位置（模式药丸/导航/高级设置/dropzone/面板矩形） | 105×28.8 @224,12.6 / 32×32 / 75×28.8 / 332×218 @29,232.1 / 364×1013.1 @13,161.1 | **逐项相同**；桌面首屏全部矩形与 baseline 相同 |
| 默认首屏截图（桌面 1440×1000） | 197577 B，SHA256 `5E134FB50672…` | 197577 B，SHA256 **`5E134FB50672…`**（逐字节相同；该哈希与复核报告的首屏基线 `5e134fb5…` 一致） |
| 默认首屏截图（手机 390×844） | 84829 B，SHA256 `111BBA387075…` | 84829 B，SHA256 **`111BBA387075…`**（逐字节相同） |
| 文档尺寸 | 桌面 1440×1000；手机 390×1253、`docScrollW=390` | 桌面 **1440×1000**；手机 **390×1253**、`docScrollW=390`（无新增溢出/撑高） |

已逐张查看的最终截图（都在 `D:\XHHinfo\tmp\gui-a11y-evidence\`）：`final_desktop_focus_05_panel.png`（面板整圈焦点环，换一组/样例位置与首屏一致）、`final_mobile_focus_04_panel.png`（顶栏与标题未滚出、面板环可见、无 161px 跳动）、`final_mobile_focus_03_help.png`（44×44 环在右上）、`final_mobile_swap_focus.png`（换一组环外扩且不遮样例）。baseline 对照截图 `baseline_desktop_focus_05_panel.png`（与首屏同像素）、`baseline_mobile_focus_04_panel.png`（无环且已下滚）、`baseline_mobile_focus_03_help.png`、`baseline_mobile_swap_focus.png` 同目录可复核。

说明：手机上第 5/6 次 Tab（advancedBtn、dropzone）修复前因已滚到 161 而仍在 161；修复后全程 `scrollY=0`，前 8 个停靠点均可见并带环。

## 回归测试

新增 `tests/test_gui_a11y.py`：

1. `test_panel_focus_ring_is_visible_and_legacy_outline_kill_removed`（静态）：全局 `:focus-visible` 环仍在；`.panel:focus{outline:none}` 已不存在、仅非键盘焦点隐藏；`#panel-result:focus-visible` 含 3px 青色实线 + offset + box-shadow；`#panel-result` 的 `scroll-margin-top` ≥ 200px。
2. `test_touch_targets_expand_hit_boxes_without_changing_layout`（静态）：`#swapSamples` 内边距/等量负外边距、文案与点击监听未变；≤640px 块内 `#help` 的 44×44 与负 margin、文字仍隐藏、`aria-label` 保留。
3. `test_dom_keyboard_focus_and_touch_targets`（可运行 DOM 脚本）：用 bundled Node + Edge headless CDP，在 1440×1000 与 390×844 真实发送 8 次 Tab，逐停靠点断言：非 BODY、`:focus-visible` 命中、`outlineStyle!=none` 且宽度≥2px、`scrollY==0`；若面板仍是停靠点则断言其 3px 青色环/3px offset/外晕，若后续改为不聚焦面板也兼容通过。同时断言默认态文档尺寸（桌面 1440×1000、手机 390×1253、`docScrollW=390`）、`换一组` ≥44×32 且四角命中且不压样例网格、手机帮助 ≥44×44 且四角命中、帮助留在顶栏内不压模式药丸、药丸仍 `x=224,w=105`。缺少 Edge 或 Node 时该条自动 skip。
4. 未改 `tests/test_gui.py`，其 `test_tabpanels_synchronize_visibility_and_focusability` 等 37 条继续通过。

执行记录（项目 `.venv\Scripts\python.exe`）：

- `pytest tests/test_gui_a11y.py tests/test_gui.py -q` → **40 passed in 8.03s**（a11y 3 + test_gui 37；并行任务已把 test_gui 从 12 扩到 37，非本任务改动）。
- `pytest -q` → **1036 passed, 2 skipped, 2 xfailed, 3 warnings in 27.99s**（完整日志 `D:\XHHinfo\tmp\gui-a11y-evidence\pytest_full.txt`；2 个 skipped 来自环境门控既有用例，a11y DOM 用例本机实际运行通过）。
- 提取 `ui/index.html` 唯一内联 `<script>`（69903 字符）→ bundled `node --check` **exit 0**。
- `git diff --check -- ui/index.html tests/test_gui_a11y.py` **exit 0**；`ui/index.html` diff 仅 `+8/−2`。

## 边界与后续

- 只实测 Edge 159 headless (Chromium) `1440×1000` 与 `390×844`、dpr=1、`file://` 离线态；未测其他视口/缩放/Firefox/Safari/真实触屏手势，未做读屏（NVDA/JAWS/VoiceOver）；DOM 测试中的“触控”是矩形与 `elementFromPoint` 命中校验，不是物理触屏。
- 未测用户已在中途滚动时的 Shift+Tab 回焦行为；`scroll-margin-top:240px` 的“回到 0”依赖于面板文档起始偏移小于 240px（当前桌面 197px、手机 161px，已留约 43–79px 余量）。
- 保留 `tabindex=0` 是为兼容既有测试的折中；若后续愿意同步更新 `tests/test_gui.py` 的 `tabindex`/`p.tabIndex` 断言，仍可按复核首选方案移除大面板停靠点（此时本报告新增的 DOM 断言无需修改即可继续通过），由 lead 整合决定。
- 复核原先的两张证据 PNG 与 `probe_metrics.json` 未被覆盖，仍可在 `reports/fusion/gui_screenshot_review_assets/` 查看修复前状态；本报告最终态证据在仓库外 `D:\XHHinfo\tmp\gui-a11y-evidence\`。真实浏览器 smoke 最终以 lead 复跑为准。
