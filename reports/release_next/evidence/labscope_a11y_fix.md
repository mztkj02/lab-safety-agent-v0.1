# LabScope 键盘 / 鼠标交互修复

日期：2026-12-18  
分支：`1218noon`  
任务基线：`4229046`（修改期间 lead 将分支推进到 `62a32b9`；本次未提交 Git）

## 实际修改

仅修改 `ui/index.html`、`tests/test_gui.py`，并新增本报告；未改 `app/`、`src/`。

### 1. 拖放区域统一

- `.dropzone` 改为 `position:absolute; inset:0`，持续覆盖整个 `.stage`，选择文件后不再切换 `hidden`。
- 拖放只由 `.stage` 的一组 `dragover` / `dragleave` / `drop` 监听处理，删除 `dz` 上重复的 drag/drop 监听。
- 删除 stage drop 中的 `!e.target.closest('#dropzone')` 排除条件；保留 `preventDefault`、输入禁用检查和空文件列表检查，每次 drop 仅调用一次 `setFile`。
- 预览层 `z-index:1`、文件操作条 `z-index:2` 位于 dropzone 上方；视频控制、移除和更换文件仍直接接收鼠标事件。
- 有素材时 dropzone 仅退出 Tab 顺序并设 `aria-hidden`；重置后恢复，不改变上传调用链。

### 2. Tabpanel 焦点与隐藏状态

- `selectTab` 对活动面板同步：`active`、`hidden=false`、`aria-hidden=false`、`tabIndex=0`。
- 非活动面板同步：`hidden=true`、`aria-hidden=true`、`tabIndex=-1`。
- 初始 HTML 与上述状态一致。
- 原有 tab 的 roving `tabIndex`、方向键循环及切换后的 `tabs[next].focus()` 未改。

### 3. 事件详情焦点

- `#eventDetail` 增加 `tabindex="-1"`，支持编程聚焦。
- `openEvent` 在原详情按钮上记录 opener；异步加载及渲染完成后执行 `eventDetail.focus({preventScroll:true})`，再保留原有平滑滚动。
- `closeEventDetail(false)` 供打开新详情时清理旧状态，避免误回焦；正常关闭时优先聚焦仍连接的原按钮，若列表刷新已替换按钮，则按 event id 找到新“详情”按钮回焦。
- `loadEvents` 仍未调用 `closeEventDetail()`，保存复核后刷新事件列表不会关闭详情；原回归断言保留。

## 静态回归

`tests/test_gui.py` 新增 3 项：

1. stage 是唯一 drop 处理器、dropzone 持久挂载、层级与禁用校验存在。
2. tabpanel 的 hidden / aria-hidden / tabindex 同步及初始状态正确。
3. eventDetail 可聚焦、打开后聚焦、关闭时回焦原按钮或同 id 替代按钮。

## 交叉兼容确认

`server-compat-review` 复核了当前实际 diff，并确认：

- `sampleGrid → useSample → fetch(img.src) → Blob/File → setFile` 未改。
- 文件选择仍走 `input.change → setFile`，拖放汇入同一个 `setFile`。
- `runAnalysis` 仍以 FormData 的 `file` 字段 POST `/api/analyze`，服务端仍保存到 `reports/uploads`。
- 示例图、文件选择及拖放不受媒体安全边界影响；无 blocker。
- 特别指出的风险——dropzone 全覆盖后若保留 target 排除条件会导致 drop 被忽略——已在实际 diff 中删除该条件并复核通过。

## 验证结果

- `.\.venv\Scripts\python.exe -m pytest tests/test_gui.py -q`：**12 passed in 0.44s**。
- 提取 `<script>` 后执行 bundled Node `node --check`：**通过，exit 0**。
- `.\.venv\Scripts\python.exe -m pytest -q`：**864 passed, 2 xfailed, 3 warnings in 21.86s**。
- `git diff --check -- ui/index.html tests/test_gui.py`：**通过**。
- lead 用真实浏览器运行 `scripts/labscope_behavior_smoke.mjs`：**validAccepted=true、invalidKeepsPrior=true、invalidVisible=true；390px 无横向溢出；tabPanels 的 hidden / aria / tabIndex 全部正确**。
- lead 补充实测事件页：**detailFocused=true、openerFocusRestored=true**（先切到事件页，隐藏面板不可聚焦的前提已校验）；`reports/fusion/labscope_behavior_smoke.json` 保存完整输出。
- lead 最终复跑全量：**864 passed / 2 xfailed / 3 warnings in 19.36s**。
- round644 追加真实 `DragEvent` 行为测试：向预览区 drop 一次 `previewDropCalls=[preview-drop.png]`，再向 `replaceFile` 操作按钮 drop 一次，累计 `[preview-drop.png,filebar-drop.png]`；两次均只调用一次 `setFile`，最终文件为 `filebar-drop.png`，`dropExactlyOnce=true`。结果保存在 `labscope_behavior_smoke.json`。

未做人工读屏演示；真实浏览器行为 smoke 由 lead 执行并回传上述结果。
