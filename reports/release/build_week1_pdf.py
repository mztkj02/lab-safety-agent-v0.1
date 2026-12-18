import base64
import subprocess
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
OUT = ROOT / "reports" / "release"
OUT.mkdir(parents=True, exist_ok=True)
PDF = OUT / "实验室安全项目_一周调试与进步总结.pdf"
HTML = OUT / "_week1_report.html"

def data_uri(p):
    suffix = p.suffix.lower()
    mime = "image/png" if suffix == ".png" else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")

result_card = data_uri(ROOT / "reports/chemeq25_v3/result_card.png")
chat_shot = Path(r"C:\Users\25486\AppData\Local\Temp\windows-computer-use-b125259572d345c1b8b7d777fdf8c309.png")
chat_img = f'<img src="{data_uri(chat_shot)}" alt="科研团队聊天室截图">' if chat_shot.exists() else ""

html = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>实验室安全项目 一周调试与进步总结</title>
<style>
@page {{ size: A4; margin: 16mm 14mm 16mm 14mm; }}
* {{ box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ font-family: "Microsoft YaHei","Segoe UI",sans-serif; color:#172033; line-height:1.62; font-size:10.5pt; margin:0; }}
.cover {{ height: 262mm; display:flex; flex-direction:column; justify-content:center; padding: 8mm 4mm; }}
.eyebrow {{ color:#2563eb; letter-spacing:2px; font-size:12pt; font-weight:700; margin-bottom:10mm; }}
h1 {{ font-size:34pt; line-height:1.28; margin:0 0 10mm 0; color:#0f172a; }}
.subtitle {{ font-size:15pt; color:#475569; margin-bottom:24mm; }}
.meta {{ border-left:5px solid #2563eb; padding:6mm 8mm; background:#f1f5f9; border-radius:0 12px 12px 0; font-size:11pt; }}
.verdict {{ margin-top:18mm; padding:6mm 8mm; border-radius:12px; background:#fff7ed; border:1px solid #fdba74; color:#7c2d12; }}
.page {{ page-break-before: always; }}
h2 {{ font-size:22pt; margin:0 0 6mm 0; color:#0f172a; border-bottom:2px solid #dbeafe; padding-bottom:3mm; }}
h3 {{ font-size:14pt; margin:7mm 0 3mm 0; color:#1d4ed8; }}
p {{ margin:3mm 0; }}
.small {{ font-size:9pt; color:#64748b; }}
.cards {{ display:grid; grid-template-columns:1fr 1fr; gap:5mm; margin:5mm 0 7mm 0; }}
.card {{ background:#0f172a; color:#e2e8f0; border-radius:12px; padding:5mm 6mm; min-height:28mm; }}
.card b {{ display:block; font-size:22pt; color:#86efac; margin-top:2mm; }}
.card span {{ color:#94a3b8; font-size:9.5pt; }}
table {{ width:100%; border-collapse:collapse; margin:4mm 0 7mm 0; font-size:9.5pt; }}
th {{ background:#1e293b; color:#f8fafc; padding:3mm; text-align:left; }}
td {{ border-bottom:1px solid #e2e8f0; padding:2.6mm 3mm; vertical-align:top; }}
tr:nth-child(even) td {{ background:#f8fafc; }}
.callout {{ border-left:5px solid #ef4444; background:#fef2f2; padding:4mm 6mm; margin:5mm 0; border-radius:0 10px 10px 0; }}
.ok {{ border-left-color:#22c55e; background:#f0fdf4; }}
.warn {{ border-left-color:#f59e0b; background:#fffbeb; }}
ul {{ margin:2mm 0 5mm 5mm; padding-left:5mm; }}
li {{ margin:1.5mm 0; }}
img.hero {{ width:100%; border-radius:12px; border:1px solid #cbd5e1; margin:4mm 0; }}
.two {{ display:grid; grid-template-columns:1.05fr .95fr; gap:6mm; align-items:start; }}
.timeline td:first-child {{ font-weight:700; color:#1d4ed8; white-space:nowrap; width:24mm; }}
.tag {{ display:inline-block; border-radius:999px; padding:1mm 3mm; background:#dbeafe; color:#1e40af; font-size:8.8pt; margin-right:2mm; }}
footer {{ margin-top:8mm; border-top:1px solid #cbd5e1; padding-top:3mm; color:#64748b; font-size:8.8pt; }}
</style></head><body>
<section class="cover">
  <div class="eyebrow">工科导论 · 实验室风险识别与自进化 Agent</div>
  <h1>实验室安全项目<br>一周调试与进步总结</h1>
  <div class="subtitle">2026-12-11 → 2026-12-18<br>从“能演示”到“有证据、有边界、可回滚”</div>
  <div class="meta">
    <b>交付分支：</b>1218noon / 1211noon-opt　　<b>版本：</b>v0.1.0-week1-20261218<br>
    <b>最新提交：</b>6e26ab2（发布包）/ 7119c82（GUI/UX 排期）<br>
    <b>报告日期：</b>2026-12-18
  </div>
  <div class="verdict">
    <b>本周最终裁决：检测器子目标达成，整体安全验收仍是 NO-GO。</b><br>
    ChemEq25 独立 test mAP@50 = 0.9859；流式 PPE 事件链 PASS；
    但真实风险盲测 blind_v1 漏报 42.1%，需继续用真实独立数据验证，不能宣称整体通过。
  </div>
</section>

<section class="page">
<h2>01　一句话总结</h2>
<div class="cards">
  <div class="card"><span>独立 test · 25 类器材检测 mAP@50</span><b>0.9859</b></div>
  <div class="card"><span>实时流式链路 · analysis FPS</span><b>9.711</b></div>
  <div class="card"><span>全量回归 · passed</span><b>813</b></div>
  <div class="card"><span>真实盲测 blind_v1 · 漏报率</span><b style="color:#fca5a5">42.11%</b></div>
</div>
<div class="callout ok"><b>已经做成：</b>干净真实器材检测基线、流式 PPE 事件链、真实 EHS 数据审计、右侧栏团队聊天室、多 Agent 协作、可回滚发布包。</div>
<div class="callout"><b>仍然没做成：</b>真实风险独立盲测漏报 &lt;10%。blind_v1 只对了 11/19，漏掉 8 张；所有版本都如实保留 FAIL，不做“改标签/改阈值后重跑成 PASS”的动作。</div>
<img class="hero" src="{result_card}" alt="本周关键结果卡">
<h3>本周的关键词</h3>
<p><span class="tag">干净独立 test</span><span class="tag">真实 EHS 数据</span><span class="tag">盲测失败也留档</span><span class="tag">可回滚</span><span class="tag">团队聊天室</span><span class="tag">A/B 融合</span></p>
</section>

<section class="page">
<h2>02　这一周的调试流程</h2>
<table class="timeline">
<tr><th>阶段</th><th>我们做了什么</th><th>发现 / 修正</th></tr>
<tr><td>周一<br>基线审计</td><td>复查风险规则、评测统计、事件状态、预标入口。</td><td>发现旧 val/test 泄漏、warning 过滤缺失、未知状态/重复 sample_id 会静默污染指标；全部改为显式失败并补回归。</td></tr>
<tr><td>周二<br>门控收紧</td><td>focused 复核加结构化硬门控：明火热源/可燃物、食物实验区/非实验样本、试剂标签与存放。</td><td>旧布尔答案不再命中；正常加热、食品饮料、空玻璃器皿等误报路径被拆掉。</td></tr>
<tr><td>周三<br>真实数据</td><td>从高校/医院 EHS 通报抽真实检查图，保留来源、SHA256、争议。</td><td>45 张复核：29 张图内可验证、11 张依赖通报背景、5 张不可判断；27 条争议中 8 条高优。</td></tr>
<tr><td>周四<br>盲测暴露</td><td>冻结 19 张全新来源 blind_v1，只跑一次。</td><td>漏报 42.1%（8 FN），Macro F1 0.733。诚实记录 FAIL，从此禁止在盲集上调参或重跑。</td></tr>
<tr><td>周五<br>检测器</td><td>找干净公开器材数据，重建 YOLO 训练/验证/test。</td><td>ChemEq25 v5 标签名错配不可用；v3 真实图正确，转框去重后训练 YOLO11n，独立 test mAP@50 0.9859。</td></tr>
<tr><td>周六<br>流式与工程</td><td>修 tracker、PPE 区域重叠、PPE 事件校验，补 acceptance runner。</td><td>116 帧 9.711 FPS、p95 29.67ms、event_count=1、validation PASS；sensor 仍明确 unavailable。</td></tr>
<tr><td>周日<br>融合与发布</td><td>拉队友 v0.13、A/B 同集比、保留备选、打包发布。</td><td>直接替换队友核心会挂 123 项测试；改为只合新模块 + 开关，A 保默认；813 passed，发布包 86 项哈希 PASS。</td></tr>
</table>
</section>

<section class="page">
<h2>03　检测器：从“指标漂亮”到“干净可解释”</h2>
<p>之前的 YOLO26m/90 类在旧划分上报过很高，但后来发现数据泄漏，已经不敢再拿旧指标讲。这一周重新走了干净路线：</p>
<ol>
<li><b>换数据：</b>ChemEq25 v5 虽然有 4,599 张图，但图片/标签名错配，不能可靠配对；改用 v3。</li>
<li><b>转标注：</b>v3 同时有 bbox 和 polygon，统一转成 YOLO 检测框；校验 0 标签错误。</li>
<li><b>去重：</b>保留 train 3,179 / valid 893 / test 445；按 SHA256 去掉跨划分精确重复。</li>
<li><b>训练：</b>YOLO11n，25 类，640 输入；val mAP@50 0.977 即提前停训，保留最佳权重。</li>
<li><b>独立 test：</b>445 张，mAP@50 0.9859、mAP@50-95 0.6856、P 0.949、R 0.963。</li>
<li><b>近重复审计：</b>445 张中有 49 张与 train/val dHash≤5；剔除后 396 张上 mAP@50 仍 0.9863、P 0.949、R 0.962。结论：指标不是重复数据硬刷的。</li>
</ol>
<div class="callout warn"><b>边界：</b>0.9859 是“25 类实验器材检测”，不是端到端风险准确率。taxonomy 映射已做到 25/25，但规则消费只对少量类形成真实风险事实。</div>
<table><tr><th>子目标</th><th>结果</th><th>判定</th></tr>
<tr><td>独立 test YOLO mAP@50 ≥90%</td><td>0.9859；近重复剔除后 0.9863</td><td>✅ 达成（仅器材检测子目标）</td></tr>
<tr><td>运行时监控流 ≥1 FPS</td><td>实时 9.711 FPS，p95 29.67ms，drop 3.3%</td><td>✅ 达成（benchmark GT，非真实 PPE 精度）</td></tr>
<tr><td>端到端风险漏报 &lt;10%</td><td>blind_v1 漏报 42.11%</td><td>❌ 未达成</td></tr>
</table>
</section>

<section class="page">
<h2>04　验证：为什么 demo 好不算真的好</h2>
<div class="two">
<div>
<h3>我们最后保留的“诚实数字”</h3>
<table>
<tr><th>测试</th><th>结果</th></tr>
<tr><td>真实清晰 dev 19 张（A 核心）</td><td>漏报 0%，Recall 1.000，Macro F1 0.900</td></tr>
<tr><td>正常 dev 30 张（A 核心）</td><td>FPR 10.0%（alert 13.3%）</td></tr>
<tr><td>blind_v1 19 张</td><td>11 TP / 5 FP / 8 FN；漏报 42.11%；Macro P/R/F1 0.900/0.650/0.733</td></tr>
<tr><td>全量回归</td><td>813 passed / 2 xfailed</td></tr>
</table>
</div>
<div>
<h3>这周踩过的“假结论”</h3>
<ul>
<li>旧 val/test 有泄漏，指标虚高 → 已废。</li>
<li>ChemEq25 v5 标签名错配 → 不能当训练标签。</li>
<li>A/B 第一轮 B 是模拟模式，第二轮 endpoint 走错 → 都作废，第三轮真 API 才计数。</li>
<li>“盲测 42% 漏报”不是可以洗掉的数字，它说明模型还不敢上岗。</li>
</ul>
</div>
</div>
<h3>队友 v0.13 融合 A/B（同一批 dev 图、同一个模型）</h3>
<table>
<tr><th>核心</th><th>真实清晰 19 张</th><th>正常 30 张</th></tr>
<tr><td><b>A = 当前默认核心</b></td><td>19/19；漏报 0；Macro F1 0.900</td><td>30/30；FPR 10.0%</td></tr>
<tr><td>B = 队友 v0.13 核心</td><td>18/19（1 失败）；漏报 83.3%；Macro F1 0.173</td><td>27/30（3 失败）；FPR 3.7%</td></tr>
</table>
<p class="small">结论：B 在自己 43 条旧 benchmark 上报 Macro F1 0.891，但换到真实 EHS 图召回崩了。A 保持默认；B 仅冻结为候选分支 <code>backup/teammate-v0.13-core</code>、tag <code>candidate-v0.13</code> 和 <code>candidates/v0.13/</code>。</p>
</section>

<section class="page">
<h2>05　团队聊天室与多 Agent：不是摆设</h2>
<div class="two">
<div>
<ul>
<li>DSH 右侧栏插件：看消息、输入 <code>@</code> 弹候选、点击/方向键/Enter/Tab 选择。</li>
<li>未 @ 任何人的消息也会作为“最新上下文/广播”注入所有子智能体会话。</li>
<li>成员可手动添加；接活前必须 <code>team_chat read</code>，用 <code>[接活] 任务名</code> 声明，禁止重复劳动。</li>
<li>实时广播已实际触发：agents 收到上下文后回到各自任务，聊天记录可核对。</li>
<li>插件单测：@ 列表 20/20，通过；广播 mock 测试通过。</li>
</ul>
</div>
<div>{chat_img}<p class="small">右侧科研团队聊天室（DSH 桌面截图）</p></div>
</div>
<h3>本周协作产出</h3>
<ul>
<li>ChemEq25 数据与检测器、真实 EHS 数据、规则门控、流式验收、GUI、发布包、A/B 审计。</li>
<li>多名成员并行：有的做检测器，有的做规则，有的做真实数据复核，有的做发布审计。</li>
<li>Kimi Code 独立评审：发现“整文件替换”不可取，改为小块移植/开关/影子 A/B。</li>
</ul>
<div class="callout ok"><b>最重要的团队变化：</b>不是“聊得热闹”，而是所有结论都有证据路径、哈希或测试日志；失败结论也不藏。</div>
</section>

<section class="page">
<h2>06　发布包与下一步</h2>
<h3>本周发布物</h3>
<ul>
<li>分支：<code>1211noon-opt</code>；交付分支：<code>1218noon</code>。</li>
<li>Tag：<code>v0.1.0-week1-20261218</code>；发布包：<code>lab-safety-agent-week1-release-20261218.zip</code>。</li>
<li>发布校验：86 个文件哈希 PASS，39 个 zip 条目，含 10 个聊天室插件文件。</li>
<li>候选核心：<code>candidate-v0.13</code> / <code>backup/teammate-v0.13-core</code>，不默认启用。</li>
</ul>
<h3>下一步（继续跑，不封死）</h3>
<ol>
<li><b>真实盲测：</b>blind_v2 双人盲标、仲裁、冻结后再测；目标真实漏报 &lt;10%，先别吹。</li>
<li><b>规则融合：</b>从 v0.13 只 cherry-pick 经测试的小块（热源 active 线索、容器/标签门控），每块带开关与回滚。</li>
<li><b>GUI/UX：</b>移动端无横向溢出、错误可见、上传键盘可用、模型设置脱敏、报告证据可读。</li>
<li><b>检测器：</b>保持 25 类高 mAP，继续补弱类（conical_flask、test_tube_holder）与真实框标注。</li>
<li><b>诚实验收：</b>blind_v1 FAIL 保留；整体 NO-GO 直到真实独立测试达标。</li>
</ol>
<div class="callout"><b>一句话给一周后的自己：</b>能把 demo 做得好看不稀奇，能把“哪里不可靠”讲清楚，才是这个项目真正的进步。</div>
<footer>实验室安全项目 · 一周调试与进步总结 · 2026-12-18 · 生成基于当前仓库 HEAD 与发布证据</footer>
</section>
</body></html>"""

HTML.write_text(html, encoding="utf-8")
edge = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
cmd = [str(edge), "--headless", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer", f"--print-to-pdf={PDF}", HTML.as_uri()]
subprocess.run(cmd, check=True, timeout=180)
print(PDF, PDF.stat().st_size)
