"""LabScope F-01/F-02 回归：键盘焦点可见、无自动跳滚、触控热区。

静态断言锁住 CSS 修复；可运行 DOM 断言用本机 Edge headless（CDP，不联网、不写仓库）
在 1440×1000 与 390×844 两个视口真实按 Tab、量计算样式/焦点环/滚动量/热区矩形与命中。
缺少 Edge 或 Node 时 DOM 用例自动 skip。
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "ui" / "index.html"
HTML = UI.read_text(encoding="utf-8")


def _css_rule(selector: str) -> str:
    """取 HTML 内联 <style> 中第一个精确选择器的声明块。"""
    match = re.search(re.escape(selector) + r"\{([^}]*)\}", HTML)
    assert match, f"缺少 CSS 规则 {selector}"
    return match.group(1)


def _css_at_block(marker: str) -> str:
    """取从 marker 开始的第一个花括号块（支持嵌套 @media）。"""
    start = HTML.index(marker)
    opening = HTML.index("{", start)
    depth = 0
    for index in range(opening, len(HTML)):
        if HTML[index] == "{":
            depth += 1
        elif HTML[index] == "}":
            depth -= 1
            if depth == 0:
                return HTML[opening + 1:index]
    raise AssertionError(f"未闭合的 CSS 块 {marker}")


# ---------------------------------------------------------------- 静态回归


def test_panel_focus_ring_is_visible_and_legacy_outline_kill_removed():
    # 全局键盘焦点环仍在。
    assert ":focus-visible{outline:3px solid #3bafac;outline-offset:3px}" in HTML
    # 旧的“无条件清掉面板 outline”规则不再存在；只允许对非键盘焦点隐藏。
    assert ".panel:focus{outline:none}" not in HTML
    assert ".panel:focus:not(:focus-visible){outline:none}" in HTML
    # 大面板键盘聚焦时：可见 3px 青色实线外框 + 柔和外晕。
    panel_focus = _css_rule("#panel-result:focus-visible")
    assert "outline:3px solid #3bafac" in panel_focus
    assert "outline-offset:3px" in panel_focus
    assert "box-shadow:" in panel_focus
    # 保留面板为 Tab 停靠点时，scroll-margin-top 必须大于面板文档起始偏移
    # （实测桌面≈197px、手机≈161px），这样浏览器不会为露出整块长面板自动下滚。
    margin = re.search(r"scroll-margin-top:\s*([\d.]+)px", _css_rule("#panel-result"))
    assert margin, "缺少 #panel-result 的 scroll-margin-top"
    assert float(margin.group(1)) >= 200


def test_touch_targets_expand_hit_boxes_without_changing_layout():
    swap = _css_rule("#swapSamples")
    # 10px 垂直内边距 + 等量负外边距：点击框由 55×19.2 长到 71×39.2，视觉位置/行高不变。
    assert "padding:10px 8px" in swap
    assert "margin:-10px -8px" in swap
    # 文案、图标与点击处理保持不变。
    assert 'id="swapSamples"><svg aria-hidden="true" class="ico"><use href="#ic-refresh"/></svg> 换一组</button>' in HTML
    assert "$('swapSamples').addEventListener('click'" in HTML

    mobile = _css_at_block("@media (max-width: 640px){")
    help = re.search(r"(?m)^\s*#help\{([^}]*)\}", mobile)
    assert help, "缺少 ≤640px 的 #help 移动端热区规则"
    decl = help.group(1)
    # 手机上只剩图标：44×44 热区；负 margin-left 吸收新增宽度，模式药丸/图标右缘位置不变。
    assert "min-width:44px" in decl
    assert "min-height:44px" in decl
    assert "justify-content:flex-end" in decl
    assert "margin:-10px 0 -10px -27px" in decl
    # 窄屏仍然隐藏文字、保留 aria-label；文案与图标不裁切。
    assert ".topbar .crumb,.crumb-chevron,#help span{display:none}" in mobile
    assert 'id="help" class="text-btn" aria-label="使用帮助"' in HTML


# ---------------------------------------------------------------- 可运行 DOM 断言

_NODE_SCRIPT = r"""
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const [edge, uiUrl, outFile] = process.argv.slice(2);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const result = { ok: false, viewports: {} };
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'labscope-a11y-test-'));
let proc;
let ws;

async function cleanup() {
  try { if (ws) ws.close(); } catch {}
  try { if (proc) proc.kill(); } catch {}
  await sleep(300);
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch {}
}

try {
  proc = spawn(edge, [
    '--headless=new', '--disable-gpu', '--no-sandbox', '--disable-extensions',
    '--no-first-run', '--no-default-browser-check', '--disable-background-networking',
    '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank',
  ], { stdio: 'ignore', windowsHide: true });

  // 让 Edge 自己选空闲调试端口，避免 pytest/并行测试时固定端口冲突。
  let port = 0;
  for (let i = 0; i < 120 && !port; i++) {
    try {
      const first = fs.readFileSync(path.join(profile, 'DevToolsActivePort'), 'utf8').split(/\r?\n/)[0];
      if (first) port = Number(first);
    } catch {}
    if (!port) await sleep(150);
  }
  if (!port) throw new Error('DevToolsActivePort not ready');

  let version;
  for (let i = 0; i < 60; i++) {
    try { const r = await fetch(`http://127.0.0.1:${port}/json/version`); if (r.ok) { version = await r.json(); break; } } catch {}
    await sleep(150);
  }
  if (!version) throw new Error('CDP endpoint not ready');
  result.browser = version.Browser;

  const target = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json();
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.onopen = resolve;
    ws.onerror = () => reject(new Error('CDP websocket error'));
  });
  let seq = 0;
  const pending = new Map();
  ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.id && pending.has(msg.id)) { pending.get(msg.id)(msg); pending.delete(msg.id); }
  };
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++seq;
    const timer = setTimeout(() => { pending.delete(id); reject(new Error(`timeout ${method}`)); }, 20000);
    pending.set(id, (msg) => {
      clearTimeout(timer);
      if (msg.error) reject(new Error(`${method}: ${JSON.stringify(msg.error)}`)); else resolve(msg);
    });
    ws.send(JSON.stringify({ id, method, params }));
  });
  await send('Page.enable');
  await send('Runtime.enable');

  async function ev(expression) {
    const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (r.result && r.result.exceptionDetails) throw new Error('page JS: ' + JSON.stringify(r.result.exceptionDetails).slice(0, 500));
    return r.result && r.result.result ? r.result.result.value : undefined;
  }

  async function pressTab(modifiers = 0) {
    const base = { key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9, nativeVirtualKeyCode: 9, modifiers };
    await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', ...base });
    await send('Input.dispatchKeyEvent', { type: 'keyUp', ...base });
    await sleep(220);
  }

  async function readActive() {
    return JSON.parse(await ev(`JSON.stringify((() => {
      const el = document.activeElement;
      if (!el || el === document.body) return { tag: 'BODY', id: '' };
      const r = el.getBoundingClientRect();
      const cs = getComputedStyle(el);
      const dlg = el.closest && el.closest('dialog');
      return {
        tag: el.tagName, id: el.id || '',
        dialog: dlg ? dlg.id : '',
        rect: { x: +r.x.toFixed(2), y: +r.y.toFixed(2), w: +r.width.toFixed(2), h: +r.height.toFixed(2) },
        outlineStyle: cs.outlineStyle, outlineWidth: cs.outlineWidth, outlineColor: cs.outlineColor,
        outlineOffset: cs.outlineOffset, boxShadow: cs.boxShadow,
        focusVisible: el.matches(':focus-visible'), scrollY: Math.round(window.scrollY),
      };
    })())`));
  }

  async function readGeometry() {
    return JSON.parse(await ev(`JSON.stringify((() => {
      const ids = ['help', 'swapSamples', 'modePill', 'navToggle', 'dropzone', 'panel-result'];
      const rectOf = (el) => {
        const r = el.getBoundingClientRect();
        return { left: +r.left.toFixed(2), top: +r.top.toFixed(2), right: +r.right.toFixed(2), bottom: +r.bottom.toFixed(2),
                 x: +r.x.toFixed(2), y: +r.y.toFixed(2), w: +r.width.toFixed(2), h: +r.height.toFixed(2) };
      };
      const hitAt = (el, x, y) => {
        const hit = document.elementFromPoint(x, y);
        return { x: Math.round(x), y: Math.round(y), hitTag: hit ? hit.tagName : null, hitId: hit ? (hit.id || '') : '',
                 inside: !!hit && (hit === el || el.contains(hit)) };
      };
      const boxes = {};
      for (const id of ids) {
        const el = document.getElementById(id);
        if (!el) continue;
        const r = el.getBoundingClientRect();
        boxes[id] = {
          rect: rectOf(el),
          hits: [
            hitAt(el, r.left + r.width / 2, r.top + r.height / 2),
            hitAt(el, r.left + 2, r.top + 2), hitAt(el, r.right - 2, r.top + 2),
            hitAt(el, r.left + 2, r.bottom - 2), hitAt(el, r.right - 2, r.bottom - 2),
          ],
        };
      }
      const extra = {};
      for (const sel of ['#sampleGrid', '.topbar']) {
        const el = document.querySelector(sel);
        if (el) extra[sel] = rectOf(el);
      }
      const scrollBefore = Math.round(window.scrollY);
      // r877：首屏新增「三步开始 / 诚实边界」后，样例区的「换一组」在 1440×1000 视口下落到折叠线以下，
      // elementFromPoint 在视口外恒为 null。触控热区断言要验的是「命中自身/子节点」，不是「必须首屏可见」：
      // 把它滚进视口中央再量一次 rect + 命中；布局断言用同一滚动坐标系下的 rect（与 #sampleGrid 一起平移）。
      const swapEl = document.getElementById('swapSamples');
      if (swapEl) {
        swapEl.scrollIntoView({ block: 'center' });
        const r = swapEl.getBoundingClientRect();
        boxes.swapSamples = {
          rect: rectOf(swapEl),
          hits: [
            hitAt(swapEl, r.left + r.width / 2, r.top + r.height / 2),
            hitAt(swapEl, r.left + 2, r.top + 2), hitAt(swapEl, r.right - 2, r.top + 2),
            hitAt(swapEl, r.left + 2, r.bottom - 2), hitAt(swapEl, r.right - 2, r.bottom - 2),
          ],
        };
        const grid = document.querySelector('#sampleGrid');
        if (grid) extra['#sampleGrid'] = rectOf(grid);
        window.scrollTo(0, scrollBefore);
      }
      return {
        boxes, extra, scrollY: scrollBefore, innerWidth, innerHeight,
        docScrollWidth: document.documentElement.scrollWidth, docScrollHeight: document.documentElement.scrollHeight,
        bodyScrollWidth: document.body.scrollWidth,
      };
    })())`));
  }

  async function probeViewport(name, width, height, mobile) {
    await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile });
    await send('Page.bringToFront');
    await send('Page.navigate', { url: uiUrl });
    for (let i = 0; i < 60; i++) {
      await sleep(200);
      try {
        const s = JSON.parse(await ev(`JSON.stringify({ rs: document.readyState, sg: document.querySelectorAll('#sampleGrid > *').length })`));
        if (s.rs === 'complete' && s.sg > 0) break;
      } catch {}
    }
    await sleep(700);
    const geometry = await readGeometry();
    await ev(`(() => { if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); window.scrollTo(0, 0); return true; })()`);
    await sleep(150);
    const tabs = [];
    for (let i = 1; i <= 8; i++) {
      await pressTab();
      tabs.push({ step: i, ...(await readActive()) });
    }
    // 弹窗键盘闭环：焦点只能在弹窗内循环，Esc 关闭后回到帮助按钮。
    await ev(`document.getElementById('help').focus(); document.getElementById('help').click(); true`);
    await sleep(250);
    const modal = {
      open: await ev(`document.getElementById('guide').open`),
      initial: await readActive(),
      tabs: [],
      buttons: JSON.parse(await ev(`JSON.stringify([...document.querySelectorAll('#guide button')]
        .filter(b => b.getClientRects().length)
        .map(b => ({ text: b.getAttribute('aria-label') || b.textContent.trim(),
          w: +b.getBoundingClientRect().width.toFixed(1), h: +b.getBoundingClientRect().height.toFixed(1) })))`)),
    };
    for (let i = 1; i <= 5; i++) {
      await pressTab();
      modal.tabs.push({ step: i, ...(await readActive()) });
    }
    const esc = { key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27, nativeVirtualKeyCode: 27 };
    await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', ...esc });
    await send('Input.dispatchKeyEvent', { type: 'keyUp', ...esc });
    await sleep(250);
    modal.openAfterEscape = await ev(`document.getElementById('guide').open`);
    modal.afterEscape = await readActive();
    // 从面板内按钮跳到另一面板后，焦点落到新面板而不是 BODY。
    await ev(`document.getElementById('dutyReviewBtn').focus(); document.getElementById('dutyReviewBtn').click(); true`);
    await sleep(250);
    const tabSwitchFocus = JSON.parse(await ev(`JSON.stringify({ page: document.body.dataset.page,
      activeId: document.activeElement && document.activeElement.id || '',
      activeTag: document.activeElement && document.activeElement.tagName || '' })`));
    result.viewports[name] = { width, height, mobile, geometry, tabs, modal, tabSwitchFocus };
  }

  await probeViewport('desktop', 1440, 1000, false);
  await probeViewport('mobile', 390, 844, true);
  result.ok = true;
} catch (err) {
  result.error = String(err && err.stack ? err.stack : err);
  process.exitCode = 1;
} finally {
  await cleanup();
  fs.writeFileSync(outFile, JSON.stringify(result, null, 2));
}
"""


def _find_node() -> str | None:
    explicit = os.environ.get("LABSCOPE_TEST_NODE")
    if explicit and Path(explicit).is_file():
        return explicit
    found = shutil.which("node")
    if found:
        return found
    bundled = (Path.home() / ".dsh" / "dsh-runtimes" / "dsh-primary-runtime"
               / "dependencies" / "node" / "bin" / "node.exe")
    return str(bundled) if bundled.is_file() else None


def _find_edge() -> str | None:
    explicit = os.environ.get("LABSCOPE_TEST_EDGE")
    if explicit and Path(explicit).is_file():
        return explicit
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return shutil.which("msedge") or shutil.which("microsoft-edge")


def test_dom_keyboard_focus_and_touch_targets(tmp_path):
    node, edge = _find_node(), _find_edge()
    if not node or not edge:
        pytest.skip("需要 Node.js 与本机 Microsoft Edge 才能运行真实 DOM 断言")

    script = tmp_path / "a11y_dom_probe.mjs"
    out_file = tmp_path / "a11y_dom_result.json"
    script.write_text(_NODE_SCRIPT, encoding="utf-8")
    try:
        proc = subprocess.run(
            [node, str(script), edge, UI.resolve().as_uri(), str(out_file)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        )
    except subprocess.TimeoutExpired:
        pytest.fail("Edge headless DOM 断言超时（120s）")

    if proc.returncode != 0 or not out_file.exists():
        pytest.fail(f"DOM 探针失败 rc={proc.returncode}: {(proc.stderr or '')[-1500:]}")
    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data.get("ok") is True, data.get("error", "DOM 探针未完成")

    # 两视口都真实按了 8 次 Tab；逐停靠点检查可见焦点环 + 不被自动滚动。
    for name, size in (("desktop", (1440, 1000)), ("mobile", (390, 844))):
        vp = data["viewports"][name]
        assert (vp["width"], vp["height"]) == size
        tabs = vp["tabs"]
        assert len(tabs) == 8
        for step in tabs:
            assert step["tag"] != "BODY", f"{name} 第 {step['step']} 次 Tab 落到 BODY，没有真实焦点停靠点"
            width = float(step["outlineWidth"].replace("px", ""))
            assert step["outlineStyle"] != "none" and width >= 2, (
                f"{name} 第 {step['step']} 次 Tab 到 {step['tag']}#{step['id']} 没有可见焦点环："
                f"{step['outlineStyle']} {step['outlineWidth']} / shadow={step['boxShadow']}"
            )
            assert step["focusVisible"] is True, f"{name} {step['tag']}#{step['id']} 未命中 :focus-visible"
            assert step["scrollY"] == 0, (
                f"{name} 第 {step['step']} 次 Tab 到 {step['tag']}#{step['id']} 后页面自动滚到 scrollY={step['scrollY']}"
            )

        panel_steps = [step for step in tabs if step["id"] == "panel-result"]
        if panel_steps:
            # 保留面板停靠点时：必须有实线可见环 + 外晕，且不滚屏（scrollY==0 已在上面逐项校验）。
            ring = panel_steps[0]
            assert ring["outlineColor"] == "rgb(59, 175, 172)", ring["outlineColor"]
            assert ring["outlineOffset"] == "3px"
            assert ring["boxShadow"] != "none"
        else:
            # 备选修复（移除面板 tabindex）也应继续通过：没有不可见停靠点、无滚动即可。
            assert all(step["id"] != "panel-result" for step in tabs)

        # 若存在旧的“无环面板停靠点”，上面可见环/scrollY 断言会直接失败；
        # 这里再显式确认没有“聚焦了 panel-result 却无 outline”的步骤。
        for step in panel_steps:
            assert step["outlineStyle"] == "solid"

    # 两视口默认态无横向溢出；r773 新增“此时为高危实验”开关后文档高度可增加（>=旧基线），
    # 宽度仍不得溢出视口（旧基线 1000/1253 仅作最小高度参考）。
    desk = data["viewports"]["desktop"]["geometry"]
    mob = data["viewports"]["mobile"]["geometry"]
    assert desk["innerWidth"] == 1440 and desk["docScrollWidth"] <= desk["innerWidth"] and desk["docScrollHeight"] >= 1000
    assert mob["innerWidth"] == 390 and mob["docScrollWidth"] <= mob["innerWidth"] and mob["docScrollHeight"] >= 1253
    assert mob["bodyScrollWidth"] <= 390
    assert desk["scrollY"] == 0 and mob["scrollY"] == 0

    # F-02 触控热区：桌面/手机“换一组” ≥44×32；手机“帮助”≥44×44；中心与四角都命中自身/子节点。
    for name in ("desktop", "mobile"):
        geo = data["viewports"][name]["geometry"]
        swap = geo["boxes"]["swapSamples"]
        assert swap["rect"]["w"] >= 44 and swap["rect"]["h"] >= 32, f"{name} 换一组热区 {swap['rect']}"
        assert all(hit["inside"] for hit in swap["hits"]), f"{name} 换一组热区命中失败 {swap['hits']}"
        # 扩大后的热区不得压到样例网格上，避免误触样例。
        sample_top = geo["extra"]["#sampleGrid"]["top"]
        assert swap["rect"]["bottom"] <= sample_top + 0.05, (
            f"{name} 换一组热区底部 {swap['rect']['bottom']} 压到样例网格顶部 {sample_top}"
        )
        # 图标/文字视觉位置不变：按钮内容中心与旧 55×19.2 中心一致（原中心=新中心，内边距对称外扩）。
        help_box = geo["boxes"]["help"]
        if name == "mobile":
            assert help_box["rect"]["w"] >= 44 and help_box["rect"]["h"] >= 44, f"手机帮助热区 {help_box['rect']}"
            assert help_box["rect"]["right"] <= 390.05 and help_box["rect"]["top"] >= -0.05
            # 帮助热区留在顶栏内，且不侵占模式药丸（药丸位置保持 x=224,w=105）。
            topbar = geo["extra"][".topbar"]
            assert help_box["rect"]["bottom"] <= topbar["bottom"] + 0.05
            pill = geo["boxes"]["modePill"]["rect"]
            assert abs(pill["x"] - 224) < 1 and abs(pill["w"] - 105) < 1, f"模式药丸被移动：{pill}"
            assert help_box["rect"]["left"] >= pill["right"] - 0.05, (
                f"帮助热区左缘 {help_box['rect']['left']} 压到模式药丸右缘 {pill['right']}"
            )
        else:
            assert help_box["rect"]["w"] >= 24 and help_box["rect"]["h"] >= 24
        assert all(hit["inside"] for hit in help_box["hits"]), f"{name} 帮助热区命中失败 {help_box['hits']}"

    # 手机第 3 次 Tab 聚焦帮助时，热区确为 44×44 且有可见环；桌面第 8 次 Tab 聚焦“换一组”时同样有环。
    mob_tabs = data["viewports"]["mobile"]["tabs"]
    help_step = next((s for s in mob_tabs if s["id"] == "help"), None)
    if help_step is not None:
        assert help_step["rect"]["w"] >= 44 and help_step["rect"]["h"] >= 44
        assert help_step["outlineStyle"] == "solid"
    desk_tabs = data["viewports"]["desktop"]["tabs"]
    swap_step = next((s for s in desk_tabs if s["id"] == "swapSamples"), None)
    if swap_step is not None:
        assert swap_step["rect"]["w"] >= 44 and swap_step["rect"]["h"] >= 32
        assert swap_step["outlineStyle"] == "solid"

    # r906 followup：手机顶栏图标按钮（导航）也是 ≥44×44，中心命中自身（圆角外角不要求命中）。
    mob_nav = mob["boxes"]["navToggle"]
    assert mob_nav["rect"]["w"] >= 44 and mob_nav["rect"]["h"] >= 44, f"手机导航热区 {mob_nav['rect']}"
    assert mob_nav["hits"][0]["inside"], f"手机导航热区命中失败 {mob_nav['hits']}"

    # 两种视口：Tab 在 <dialog> 内闭环，Esc 关闭后焦点回触发按钮；跨面板跳转不把焦点丢给 BODY。
    for name in ("desktop", "mobile"):
        vp = data["viewports"][name]
        modal = vp["modal"]
        assert modal["open"] is True, f"{name} 帮助弹窗未打开"
        assert modal["initial"]["dialog"] == "guide", f"{name} 初始焦点不在弹窗内：{modal['initial']}"
        assert len(modal["tabs"]) == 5
        assert all(step["dialog"] == "guide" and step["tag"] != "BODY" for step in modal["tabs"]), (
            f"{name} Tab 逃出弹窗：{modal['tabs']}"
        )
        assert modal["openAfterEscape"] is False
        assert modal["afterEscape"]["id"] == "help", f"{name} 弹窗关闭后焦点未回到帮助按钮"
        assert vp["tabSwitchFocus"] == {"page": "events", "activeId": "panel-events", "activeTag": "DIV"}, (
            f"{name} 跳转面板后焦点丢失：{vp['tabSwitchFocus']}"
        )
        if name == "mobile":
            assert all(b["w"] >= 44 and b["h"] >= 44 for b in modal["buttons"]), (
                f"手机弹窗按钮热区不足 44px：{modal['buttons']}"
            )
