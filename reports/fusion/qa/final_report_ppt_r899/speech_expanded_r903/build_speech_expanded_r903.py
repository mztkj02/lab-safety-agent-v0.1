# -*- coding: utf-8 -*-
"""R903：把上传的《R899 建议分工》六页缩略稿扩写成 34 页逐页发言稿。

输入基准：用户上传的 6 页 PDF（34 个编号、6 个段落标题、A/B/C 分工）。
扩写依据：同次汇报的 PPT 备注（r899）与 TECH_GEMS_r902.md 的项目公开口径。
输出：Word；再由 Word COM 转 PDF。
"""
from __future__ import annotations

import os
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_DOCX = os.path.join(BASE, 'LabScope_结题报告_发言稿_扩写版_r906.docx')

# (组别, 讲者, [(小标题, 正文), ...])
GROUPS = [
    ('A　项目背景与操作流程', 'A', [
        ('LabScope',
         '各位老师、同学好。我是 ______，我们这组汇报的项目叫 LabScope，实验室安全智能识别系统。假设我们刚刚走进一间实验室：台面上有几十个瓶子，旁边还有人在操作。短短几分钟里，怎样把最值得关注的地方找出来，并且说清楚依据？这是我们做 LabScope 的起点，也是今天想和大家一起回答的问题。'),
        ('今天的汇报路线',
         '今天的汇报先按使用者的视角走一遍系统，再打开外壳看背后的设计。路线分六段：项目全貌、功能全景、真机演示、架构与关键设计、我们付出的努力、成果局限与展望。中间穿插两个特别篇：一个讲操作体验，一个讲我们自己踩过的坑。如果时间不够，请重点听真机演示和走过的弯路，这两段最具体。'),
        ('项目全貌',
         '先从巡查这件小事说起。我们想做的不是又一个只会说「有风险」的黑盒，而是一个能让人查得回去的助手：它指出哪里可能有问题，同时把看到的事实和判断依据摆出来；最后要不要采取措施，仍然由人来决定。我们把它定位为辅助复核的课程原型，而不是自动判罚的工具。'),
        ('一次巡查，三个难点',
         '假如同学只发来一句「台面有问题」，老师至少还得追问三次：在哪张图？哪个位置？凭什么？换成安全员的一趟巡查，就是三件难事：看不过来，一间实验室几十个工位、上百件试剂，人眼总有盲区；说不清楚，一句「有问题」不够，要说清是什么、在哪里、凭什么；留不下痕，记录散落各处，想复查也难。我们希望把这三次追问，提前变成报告里能直接查到的信息。'),
        ('从现场素材到风险报告',
         '先给大家看一个真实结果。原报告里的真机案例，对一张现场照片返回 11 条线索，其中 2 条被标为高风险。它们决定人工先看哪里：哪一条、在画面什么位置、依据是什么。比如图里能看出有人没戴手套、个人防护没穿齐——这些不是写死的答案。最终是否违规，还要结合现场情况判断，它们不是已经生效的判决。'),
        ('第一次使用，只需三步',
         '为了验证新用户能否顺利完成，我们从空白的浏览器环境开始走流程：没有登录态，也没有历史设置。三步是接模型、传素材、看结果。这里有个重要区别：连接成功只能证明接口可用；还要真正上传一张图跑完分析，才算验证了流程。整条操作路径我们做了 39 项自动化检查，全部通过；这 39 项是检查项，不是识别出 39 个风险。演示环节会把这 39 项逐项过一遍。现在普通启动默认有账号门禁：全新安装没有账号时，登录页会直接显示创建第一个 OP（群主）的向导；创建后自动登录，再由 OP 在账号管理里添加管理员和成员。'),
    ]),
    ('A　功能与告警体验', 'A', [
        ('功能全景',
         '接下来看看这个工作台能处理哪些素材、能给出什么。它接住图片、视频和监控流，输出风险类型、等级、位置、证据、建议和不确定性；还提供事件复核、模型设置、模型评测和分析记录。对使用者来说，拿到的不只是一条结论，而是一条可以往下查的证据链：点一条发现，能看到它在哪、依据是什么、哪一步还不确定。'),
        ('三种输入，各自解决什么问题？',
         '照片、视频和监控流，三种输入各自解决不同问题。照片适合逐条追溯：每条发现都带位置、等级、证据、建议和不确定性。视频适合找出需要回看的片段：系统自动抽帧、逐帧分析。监控流侧重持续观察。我们用 24 并发、90 帧做过监控流的 in-stream 测试，跑到 1.000 FPS；视频 8 并发、24 帧是 1.042 FPS。但这是特定条件下的处理速度，不能直接理解成每次告警只要一秒；换成别的并发或更长的视频，数字会变。视频和监控也还没有完全接入图片那一套报告流程，这是目前还在补的地方。'),
        ('给不同任务选择模型',
         '一个模型擅长看图，另一个可能更适合整理风险依据。我们允许把它们分别放进不同任务的候选列表：模型设置里可以建多个档案，每份勾选「识别」「风险」「统筹调度AI」等用途，系统按用途路由。接入一家服务商，可以选预设，也可以完全自定义，填 API 地址、协议、模型名和 Key。现在预设覆盖国内外常见的服务商，选一下会自动填好地址和模型名。不过预设只是少填几格；服务商是否接受这个模型名、它能不能看图，仍要「测试连接」和实际样例说了算。Key 只存本机，保存后不回显。现在模型等全局配置写只限 OP（群主），管理员和成员会被后端 403 拦住。'),
        ('一次复核，如何改变后续判断？',
         '例如模型把一个普通容器认成了试剂瓶，复核人可以把框和类别一起改正。原始报告会保留，修正会进入纠错经验；下一版策略还要接受评测，效果变差时能退回旧版本。也就是说，一次复核不只是一次打勾：它进入经验数据集，会影响下一版策略，而且每一步都留痕，哪一版策略给出的结论也查得到。'),
        ('人性化设计',
         '接下来是第一个特别篇：人性化设计。前面讲的是它能做什么；这一篇讲我们为了让它「好用一点、诚实一点」额外做的小事：上传前先告诉用户照片会去哪里；不确定的时候把话说明白；出了错，也要让用户看得见。我们拿 61 张截图逐条排查过，找出 14 个反人性的地方，其中 6 个 P1 全部修了。r906 之后，手机端创建账号的校验提示也放到了按钮正下方，会直接告诉你密码还差几位。'),
        ('怎样减少重复告警？',
         '如果网络卡顿，导致同一张照片提交了两次，它仍然只是一份证据，不能因为送审两次就凑成「连续两帧」。所以连续帧模式会排除重复帧、缓存帧和合并画面；同一个风险要连续两帧确认，才往告警走，默认阈值是两帧，可由用户调，高危可以一帧立即告警。证据不足或规则冲突，就交给人工。通知渠道出故障也不影响结果：值班人员仍然能在系统里看到分析。下面交给第二位同学继续介绍。'),
    ]),
    ('B　界面细节与真机演示', 'B', [
        ('三个操作细节，影响用户看到的结果',
         '我重点讲第二条，因为最容易被忽略：用户以为自己分析的是新照片，屏幕上却还是旧照片的结果。这个问题即使模型完全正确，也会造成误解。所以我们选到不支持的文件时，先清空旧状态，再提示用户重新选文件，而不是拿上一张图偷偷跑。还有很多小地方：打开历史记录会直接滚到结果；没有 Key 时明确说这是模拟结果；「保留多久」这种做不到的事，我们写清楚了它需要手动执行，不写成自动清理的承诺。'),
        ('让用户知道系统在做什么',
         '用户上传之前，应该知道照片会发到哪里：是发给配置的云端模型，还是只在本机处理。上传区会写清楚目标域名和模型名；选择本机 Ollama 时图片不出这台电脑。处理结束之后，也应该看得出是真实结果还是模拟结果、用了多少 token 和多少时间、哪一步还需要自己判断。我们不想让用户猜系统做了什么；该说的话，写在操作发生之前。'),
        ('真机演示',
         '下面进入最直观的部分——真机演示。这三页来自原报告记录的同一次真机演示，用的是 CommandCode 服务：第一页验证模型连接，第二页上传真实照片看结果，第三页核对用量和开销。它不是摆拍：全新的 Edge 用户环境、真实的鼠标和键盘，没有预置密钥，也没有 mock。'),
        ('第一步，验证模型连接',
         '第一步，从空白 Edge 用户环境开始：选择 CommandCode 的 DeepSeek V4.1 Flash 预设，保存并测试。这里的一点九三七秒是「测连接」的时间：页面返回连接成功，就说明地址、模型名和 Key 能通。三十九项自动化检查覆盖的是整次操作，不能说成识别了三十九个风险；连接成功也不等于能分析，后面还要真的传一张图。整条链路里，页面和控制台都没有报错。'),
        ('第二步，分析一张现场照片',
         '第二步，上传一张真实的实验室照片，点运行。连接测试很快，但这次完整分析用了一百零一秒：三次模型调用、两万三千三百一十四个 token，返回十一条线索，其中两条被标为高风险。复核人员可以先看两条高风险项，再回到图上逐条核实依据。这里的高风险是「优先级」：告诉人先看哪里，不是自动定罪。'),
    ]),
    ('B　用量、架构与证据规则', 'B', [
        ('第三步，核对模型与开销',
         '第三步，把账对上。输入和输出加起来，正好是两万三千三百一十四个 token；三次用量记录、三条计费记录都指向 deepseek/deepseek-v4.1-flash。每一次调用都有记录，所以当某次分析耗时异常或费用升高，可以定位到具体是哪一次调用。这里展示的是当时的估算价格，不是服务商最终账单；est. 是估算，真正的账单以服务商为准。模型、耗时、token 都摊开给用户看。'),
        ('架构与关键设计',
         '现在把前面三个操作放回系统内部，看看各层分别负责什么。从上到下：浏览器界面、Flask 接口层、分析主链（VLM、YOLO、OCR 感知，然后是规则、证据、三态结论）、多模型调度与预算记账，最后落成报告、事件库、策略版本和纠错经验。如果只能记一句话：我们把不确定的模型输出，关进了确定性的安全边界。'),
        ('一张照片经过哪些环节？',
         '浏览器负责收集场景信息，接口层检查文件和大小；分析主链提取可见事实，比如容器、热源、防护用品；规则层再判断证据够不够，最后给出结论和人工复核入口。最终的报告保留判断依据，复核人可以沿着这条路径往回查。某一层缺权重或调用失败时，系统会降级或转人审，而不是假装一切正常。顺便说一句，本地权重现在都跟着仓库走：lab_items_yolo、heinsight_chemical，加上这次补进来的 COCO yolo26m。'),
        ('调用模型之前，先控制成本',
         '这也解释了为什么有时模型测试成功，正式分析却无法开始：测试只验证接口，正式分析还要查预算。每次调用前先看上限，预估超限就在请求发出前停下；先用小样本试一下，再让用户确认要不要跑全量。如果模型没有可用的价格信息，也没有保守上限，系统会在请求发出前停下来，不把「不知道多少钱」当成免费。每次调用先占额度，成功还是失败都有回执，不会重复扣。所有候选都失败时，系统会直说「分析失败」，不会偷偷塞一个 mock 结果。'),
        ('结论必须能回到证据',
         '我们有一条原则：结论可以错，证据不能编。每条发现带位置、时间、证据、建议和不确定性；证据不足、互相矛盾，就标成不确定，转人工复核。人工可以覆盖，改判留痕，原始报告保留。还要区分两种结果：一种是检查后没有找到风险，另一种是检查根本没有完成。后一种必须让人看见失败原因，绝不能伪装成「未发现风险」。安全上，Key 加密保存、界面脱敏、不进日志；接口只允许 https 或者本机回环。r906 又加了一层「谁做谁负责」：每条写操作都绑定真实登录人；侧栏的操作日志 5 秒刷新，账号变更、改密、强制下线也留记录。下面请第三位同学介绍，我们如何验证这些设计。'),
    ]),
    ('C　开发统计与质量复审', 'C', [
        ('开发与验证',
         '接下来我会分别说明开发规模和验证结果。这一部分可能有点枯燥，但它回答的是我们到底做了多少次检查、花了多少功夫，以及这些数字能说明什么、不能说明什么。'),
        ('开发规模与验证记录',
         '我们做了 4,490 项测试通过、2 项跳过；跑了 18 轮独立复审；累计约 19.89B 的开发 token；留下了 1,007 个会话，其中 995 个是子智能体会话。最忙的时候一天之内复跑好几次全量测试，就为了确认一次修改没有碰坏别的东西。测试和复审反映我们做过哪些检查；token 是开发过程的资源统计，不是一次分析的消耗，也不能代表准确率。最新的 r906 又新增 98 项定向测试全过、全新下载态 53 项检查全过；全量还有 6 个旧基线失败和 1 个负载偶发，单独重跑通过，我们不把它说成全绿。'),
        ('8 家服务商，22 组模型配置',
         '这张表保留原稿的 22 组服务商×模型配置，大家不必逐行看。同名模型可能通过不同服务商调用，所以把服务商和模型名放在一起统计。用量最多的是 CommandCode 的 deepseek-v4.1-flash，约 78.3 亿 token；第二是 stepfun 的 step-5，约 50.6 亿；第三是 deepseek-account 的 deepseek-flash，约 41.8 亿；后面还有通义、Kimi、GLM、MiniMax，一共 8 家服务商、22 组。这一轮新增用量主要来自 CommandCode 的 deepseek-v4.1-flash-fast，约 8.1 亿 token，排到第五。按 message id 去重后，七万九千零一十条消息带有用量记录。'),
        ('前三组配置占约 87% 的用量',
         '前三组加起来约一百七十点七亿个 token，占总量的 85.8%；前五组占 96.5%。里面包含开发会话的缓存读取，cacheRead 占 97.57%——绝大部分是缓存命中，真正新读的输入和输出都很小。所以不能直接按某一个模型的价格换算成实际支出。按来源看，主会话约 95.64 亿，子智能体约 103.25 亿，差不多一半一半。'),
        ('复审发现的问题如何变化？',
         '复审每轮都是同一套流程：独立审计、逐条复现、修、全量回归、再复审。第十一轮新增二十二个问题，第十二轮十条，第十三轮降到两条，下一轮又回到六条，之后是四、四，最后两轮零新增。问题数量会反弹，所以我们不敢因为某一轮数字变好就停工，每一轮都要复现、修复、全量回归。全量测试 4,490 项通过、2 项跳过，这个环节一次都没跳过。最后两轮没有新增编号问题，只能说明这两轮没发现新问题，不等于系统没有缺陷。r906 的多轮 Kimi 复核和独立安全复审又抓出了 P1，修完才说可以上线；旧的两轮零新增，不是永久的通行证。'),
        ('走过的弯路',
         '下面是我们在评估中付出代价最大的一课：数据泄漏。这一段可能比成绩更值钱，也是我们后来所有口径的转折点。'),
    ]),
    ('C　评估反思与结题展望', 'C', [
        ('换一组样本，高分还能保留吗？',
         '我们曾在十五张图上反复挑权重、挑阈值，把 AP50 做到 0.845，相当于一边看答案一边调试。把这套权重搬到五十六张图上，分数只剩 0.398。左上是当时的迁移实验记录，左下是更新参考框后的汇总；两者实验条件不同，不能混成一条进步曲线。还有一次，所谓「经验包涨了 4 到 7 个点」，其实 59% 的收益来自 3 张图，换一组对照就没了。GT 从一版换到另一版，旧的 0.467 也变成 0.398——尺子变了，分数就不能比。后来我们只报 in-sample 上界，带样本数、带置信区间；没有独立干净的人工 gold，就不说达标。'),
        ('三个让系统误判的细节',
         '还有三个听起来很小、实际很要命的细节。第一是否定词：「无明火」曾被规则当成了有热源。第二是名称边界：「无水硫酸铜」被匹配成「硫酸」。第三是证据来源：视觉模型自己说「这是乙醇」，曾被当成确认结果，后来规定 VLM 自报只能是未确认线索。还有一个很好笑的：同一帧重复两次，被当成了「连续两帧」触发告警。修复时，我们把出错的句子和反例一起加入测试，避免改对了一句话，又让另一句话出现误判。'),
        ('多人和 AI 怎样并行排查？',
         '这个项目是三位同学和多个 AI 助手一起做的。最忙的一晚，28 个子智能体并行，把七万三千八百多行代码审了一遍，报出四百三十条问题，其中 5 条 P0、91 条 P1。并行检查能扩大覆盖，但如果同时修改同一处代码，结果会互相覆盖。所以我们限制写入范围：先在群聊里说清楚谁改哪个文件，再把能否复现作为判断问题是否成立的依据。子智能体不直接提交，最后 lead 复验、跑全量。当然也翻过车：12 个没交清单、4 组重复发现、群聊里 92% 都是播报噪音。所以这不只是叫一堆 AI 来干活，更是一套被我们跑通、也被我们踩过的协作制度。到 r906 这一轮，又新增了 13 个子智能体会话，累计 995 个；账号、审计、角色、通道和安全复核并行推进。'),
        ('成果、局限与展望',
         '最后回到老师最关心的问题：系统现在可以用到什么程度？我们做成了什么，又还差什么，下一步往哪里走？'),
        ('原型已经实现什么，还缺什么？',
         '目前可以确认的是，从选图到复核的流程已经跑通：真机端到端 39/39 通过，全量测试 4,490 项通过、2 项跳过，连续两轮复审零新增；最新的 r906 又补上三层账号权限、多端会话和实时操作审计，r906 定向 98 项也全过。多模型档案、预算护栏、复核纠错和模型评测都在。也说实话还差什么：AP50 是在给定重叠阈值下衡量定位表现的指标，不等于安全识别准确率；现有参考标注还需要独立人工验证；bbox 的 0.3984 是 in-sample 上界，离 90% 的硬线很远；监控流的真实长测也还没展开。所以我们把它定位为辅助复核的课程原型。下一步，我们最想把它带进真实的实验室，让老师和同学真正用起来。'),
        ('谢谢大家',
         '回到开头的问题，我们希望巡查人员能更快找到值得核实的地方，也能说清楚依据。最后的判断仍然交给现场人员。感谢祝澜耘老师的指导，谢谢大家，欢迎提问。'),
    ]),
]

# 附录：省 token / 省钱的巧思（答辩备查，与上传 PDF 的 34 项分开）
APPENDIX_TITLE = '附　省 token 与几个机智的巧思'
APPENDIX_LEAD = '以下只列项目默认主链里真实存在的机制，括号里是来源条目（TECH_GEMS_r902.md）。'
APPENDIX = [
    ('一次感知，其余交给确定性代码',
     '默认只有 1 次 VLM 结构化感知调用（combined_precheck）；风险分析、证据复核、仲裁都是规则代码（analysis.use_llm=false、review.use_llm=false）。不是让三个模型互相投票——既省 token，也可复现。'),
    ('候选去重，失败换下一路',
     '候选按「当前模型设置 → 风险档案 → 注册表」排，同一个 (base_url, model) 只留最靠前的一个；这一路 429/超时就换下一路，不原地重试烧钱；没 Key 或本机不可用的提前剔除。'),
    ('先过预算闸门，再发请求',
     '正式分析先检查预算，预估超限直接拒跑；价格未知又没有设保守上限时 fail-closed，不把未知当免费；每次调用先占额度、成功失败都有回执；先 pilot 小样本，再确认全量。'),
    ('重复帧沿用旧判定，不再问模型',
     '同一 content_hash、缓存帧或 near-dup 合并帧沿用上一份判定：既不算新证据、也不涨连续帧计数。同一张图提交两次，不会重复计成「连续两帧」。'),
    ('只在关键处加分辨率：头部裁剪 2×',
     '整图问 VLM 看护目镜 5/5 漏；把头部裁出来放大 2 倍再问，同样模型 5/5 判对。不是把整张图无限放大、反复重问。'),
    ('非法输出不做多轮修补',
     '模型返回非法 JSON → 记 invalid_json → 转人工；不硬解析，也不让模型反复自纠再烧 token。'),
    ('缺权重就降级，不空转',
     '缺本地 YOLO/OCR 权重时写 note 继续，只剩 VLM；不是 500。本机 Ollama 还可全程不出网。'),
    ('token 账本按 message id 去重',
     '去掉 160 条 isSeeded 副本；22 组 provider×model 按天、按主/子会话统计；没有 usage 就记 null，不当 0。'),
    ('通知默认关，只发必要摘要',
     '只有用户主动开启通知且真的触发告警才发，只发摘要白名单，不带图片、证据和任何凭据。不是 token 账，但同样是「只做必要的事」。'),
    ('诚实提醒',
     '开发统计里的 cacheRead 占 97.57%，那是 19.89B 开发用量的结构，不是单次分析的成本；不要拿它当省 token 的效果承诺。'),
]


def mmss(sec):
    return '%d:%02d' % (sec // 60, sec % 60)


def count_chars(text):
    return sum(1 for c in text if not c.isspace())


doc = Document()
sec = doc.sections[0]
sec.top_margin = Cm(2.0)
sec.bottom_margin = Cm(2.0)
sec.left_margin = Cm(2.4)
sec.right_margin = Cm(2.0)

st = doc.styles['Normal']
st.font.name = 'Microsoft YaHei'
st.font.size = Pt(12.5)
st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
st.paragraph_format.line_spacing = 1.35
st.paragraph_format.space_after = Pt(4)

TEAL = RGBColor(0x0F, 0x6B, 0x62)
INK = RGBColor(0x0B, 0x3B, 0x3C)
GREY = RGBColor(0x56, 0x75, 0x73)


def para(t='', size=12.5, bold=False, color=INK, align=None, after=4, before=0, italic=False):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(before)
    r = p.add_run(t)
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    r.font.name = 'Microsoft YaHei'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    return p


def rule():
    p = doc.add_paragraph()
    pPr = p._p.get_or_add_pPr()
    pbdr = OxmlElement('w:pBdr')
    bottom = OxmlElement('w:bottom')
    bottom.set(qn('w:val'), 'single')
    bottom.set(qn('w:sz'), '8')
    bottom.set(qn('w:color'), '18A999')
    bottom.set(qn('w:space'), '4')
    pbdr.append(bottom)
    pPr.append(pbdr)
    p.paragraph_format.space_after = Pt(8)


def bullet(text, size=11.5):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.font.name = 'Microsoft YaHei'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    return p


# ---------------- 统计
flat = []
for gi, (gtitle, speaker, items) in enumerate(GROUPS):
    for title, body in items:
        flat.append((gi, gtitle, speaker, title, body))
assert len(flat) == 34, len(flat)
TOTAL = sum(count_chars(b) for *_, b in flat)
TARGET_RATE = 230  # 字/分钟，中文演讲常用估算
total_sec = round(TOTAL / TARGET_RATE * 60 / 15) * 15

SPEAKER_NAMES = {'A': '组员 A', 'B': '组员 B', 'C': '组员 C'}
speaker_chars = {k: 0 for k in 'ABC'}
speaker_secs = {k: 0 for k in 'ABC'}
for gi, gtitle, speaker, title, body in flat:
    speaker_chars[speaker] += count_chars(body)
for k in 'ABC':
    speaker_secs[k] = round(speaker_chars[k] / TOTAL * total_sec / 5) * 5

# ---------------- 封面
para('LabScope · 工科导论结题报告 R899', 14, True, TEAL, after=2)
para('发 言 稿 · 扩 写 版', 38, True, INK, after=6)
para('实验室安全智能识别系统', 22, True, INK, after=2)
para('A 项目背景与操作流程　·　B 界面细节与真机演示　·　C 开发统计与质量复审', 13, False, GREY, after=18)
para('组员：____________　____________　____________', 14, False, INK, after=2)
para('指导教师：祝澜耘　｜　2026 年 12 月', 14, False, INK, after=2)
para('34 页 · 6 个段落 · 3 位组员 · 全文约 %d 字 · 约 %d 分钟' % (TOTAL, round(total_sec / 60)), 13, True, TEAL, after=14)
para('按用户上传的《R899 建议分工》六页缩略稿扩写：34 个编号、六个段落标题、A/B/C 分工均与原稿一致。', 10.5, False, GREY, after=4)

doc.add_page_break()

# ---------------- 使用说明
para('怎么用这份扩写稿', 20, True, TEAL, after=6)
for t in [
    '与原上传 PDF 一一对应：01–34 的编号和小标题没有改，讲者也不改——A 讲 01–12，B 讲 13–22，C 讲 23–34。',
    '每一节都写了「讲者｜预计时长｜字数」；照着念即可。「全稿约 %d 字、约 %d 分钟」按每分钟 %d 字估算，含停顿通常再多 2–3 分钟。' % (TOTAL, round(total_sec / 60), TARGET_RATE),
    '时间不够先删每节里的举例和解释，保留这一节的第一句；16–18 项真机演示、29 项的样本教训建议不要删。',
    '16–18 项的数字来自原报告同一次真机演示：CommandCode 的 DeepSeek V4.1 Flash、空白 Edge、真实鼠标键盘。39 项是整次操作的自动化检查项，不是 39 个风险；1.937 秒是测连接耗时。',
    '口径提醒：19.89B token 是两个月开发累计，不是单次分析消耗；AP50 0.3984 是 in-sample 上界，非验收；现有参考标注是 AI 预标注，不是人工 gold。',
    '文末附「省 token 与几个机智的巧思」，可直接用于答辩问答；它不属于 34 页正文。',
]:
    bullet(t, 11.5)

doc.add_page_break()
para('分工与时间（按字数比例）', 17, True, TEAL, after=4, before=12)
rows = [('讲者', '负责段落', '编号', '字数', '预计')]
group_ranges = {'A': '01–12', 'B': '13–22', 'C': '23–34'}
group_cover = {'A': '项目背景与操作流程 + 功能与告警体验', 'B': '界面细节与真机演示 + 用量、架构与证据规则', 'C': '开发统计与质量复审 + 评估反思与结题展望'}
for k in 'ABC':
    rows.append((SPEAKER_NAMES[k], group_cover[k], group_ranges[k], str(speaker_chars[k]), mmss(speaker_secs[k])))
rows.append(('合计', '六个段落', '01–34', str(TOTAL), mmss(total_sec)))
tb = doc.add_table(rows=len(rows), cols=5)
tb.style = 'Table Grid'
tb.alignment = WD_TABLE_ALIGNMENT.CENTER
tb.autofit = False
widths = [Cm(1.7), Cm(8.2), Cm(1.6), Cm(1.4), Cm(1.6)]
for row in tb.rows:
    for j, cell in enumerate(row.cells):
        cell.width = widths[j]
for i, row in enumerate(rows):
    for j, val in enumerate(row):
        cell = tb.cell(i, j)
        cell.text = ''
        p = cell.paragraphs[0]
        r = p.add_run(val)
        r.font.size = Pt(10.5 if i else 11)
        r.font.bold = (i == 0 or i == len(rows) - 1)
        r.font.name = 'Microsoft YaHei'
        r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

doc.add_page_break()

# ---------------- 正文
para('逐页发言稿（扩写版）', 22, True, TEAL, after=2)
rule()

cur_group = None
for idx, (gi, gtitle, speaker, title, body) in enumerate(flat, 1):
    if gtitle != cur_group:
        cur_group = gtitle
        para(gtitle, 16, True, TEAL, after=4, before=14)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run('%02d　%s' % (idx, title))
    r.font.size = Pt(14)
    r.font.bold = True
    r.font.color.rgb = TEAL
    r.font.name = 'Microsoft YaHei'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

    est = max(10, round(count_chars(body) / TOTAL * total_sec / 5) * 5)
    p2 = doc.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    r2 = p2.add_run('%s　｜　约 %s　｜　%d 字' % (SPEAKER_NAMES[speaker], mmss(est), count_chars(body)))
    r2.font.size = Pt(9.5)
    r2.font.color.rgb = GREY
    r2.font.name = 'Microsoft YaHei'
    r2._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

    p3 = doc.add_paragraph()
    p3.paragraph_format.space_after = Pt(2)
    p3.paragraph_format.line_spacing = 1.5
    r3 = p3.add_run(body)
    r3.font.size = Pt(12.5)
    r3.font.color.rgb = INK
    r3.font.name = 'Microsoft YaHei'
    r3._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

# ---------------- 附录
doc.add_page_break()
para(APPENDIX_TITLE, 22, True, TEAL, after=2)
rule()
para(APPENDIX_LEAD, 11, False, GREY, after=6)
for i, (head, body) in enumerate(APPENDIX, 1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(1)
    r = p.add_run('%d. %s' % (i, head))
    r.font.size = Pt(12.5)
    r.font.bold = True
    r.font.color.rgb = INK
    r.font.name = 'Microsoft YaHei'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    p2 = doc.add_paragraph()
    p2.paragraph_format.space_after = Pt(2)
    r2 = p2.add_run(body)
    r2.font.size = Pt(11.5)
    r2.font.color.rgb = INK
    r2.font.name = 'Microsoft YaHei'
    r2._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

para('—— 以上为答辩备查附录，不属于 34 页正文 ——', 10, False, GREY, align=WD_ALIGN_PARAGRAPH.CENTER, before=14)

doc.save(OUT_DOCX)
print('saved', OUT_DOCX)
print('total chars', TOTAL, 'total_sec', total_sec, 'min', total_sec / 60)
print('by speaker', speaker_chars, speaker_secs)
print('section chars min/max', min(count_chars(b) for *_, b in flat), max(count_chars(b) for *_, b in flat))
