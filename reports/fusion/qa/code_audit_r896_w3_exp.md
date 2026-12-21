# 第三波补漏代码审计：实验 / 经验 / 自进化模块（W3-EXP）

- 审计员：audit-w3-exp（独立代码审查，只读）
- 日期：2026-12-21
- 范围：`src/experiment_fewshot.py`、`src/experience_dataset.py`、`src/experience_eval.py`、`src/experience_ablation.py`、`src/evolution_v2.py`
- 覆盖：5 个文件共 **3684 行**，全部逐行 read（分段见文末）；未覆盖 0 行
- 方法：按行号顺序 read → 可疑处用 `.venv\Scripts\python.exe` 跑只读最小复现（脚本在 `D:\XHHinfo\tmp\w3_exp_probe*.py`）→ 结果写入本报告。未改 app/src/ui/tests，未联网调模型，未 commit，未删数据
- 旧审计关系：`AUDIT_CODE_r883.md` 没有这 5 个文件的具体条目（只在其它文件条目里出现 self_evolution 等字样），因此 12 条全部是**新发现**，不标「r883 仍存在」

## 总表

| ID | 级别 | 类别 | 标题 | 位置 |
|---|---|---|---|---|
| W3-EXP-01 | P0 | SECURITY | record_correction 写入路径绕过 check_no_leakage：人工纠错一条 test 图即可把 test 样本 id/标签关系写进 experience.json | `src/experience_dataset.py:808-840（对照 build():718-719；唯一调用 check_no_leakage 处）` |
| W3-EXP-02 | P1 | BUG | few-shot 报告把主结果的样本量、token 数与整段结论写死：--limit/换模型/换 modes 后报告正文与自己的表矛盾 | `src/experiment_fewshot.py:540-542、620、759-762、795-798、805-813、820-823；写死常量 N_TOTAL=43/N_NORMAL=25 在 73-74` |
| W3-EXP-03 | P1 | BUG | score() 的 miss_rate 不把「失败的风险样本」算漏报，与它自己写的“失败算答错”及 per_class recall 口径相反 | `src/experience_eval.py:188-199、221-227（missed 定义 226）` |
| W3-EXP-04 | P1 | BUG | 消融的 full 其实只是 compact 截断包：16 条教训只有 8 条（6 条 misclassification 只留 1 条），meta 却记 16 条“全部纠错教训” | `src/experience_ablation.py:119、145、288-330；src/experience_dataset.py:410-415（compact 截断）` |
| W3-EXP-05 | P1 | BUG | evolution_v2._read_reports 不递归、用文件名而非 report.sample_id、不剥时间戳：传给它的“评测目录”常返回 0 份报告，闸门静默 hold | `src/evolution_v2.py:59-80（glob 73、文件名取 id 78）；对照 src/evaluate.py:57-116、105-116` |
| W3-EXP-06 | P2 | BUG | record_correction 不更新 manifest.json：每次纠错后 manifest 的 sha256/条数/built_at 全部过期，summary() 仍显示旧数据 | `src/experience_dataset.py:808-840（对照 build() 的 manifest 写入 748-795、summary() 843-863）` |
| W3-EXP-07 | P2 | BUG | stratified_limit 不保证数量：--limit 1~5 实际返回 6 条，limit=16/20 返回 15/19 条 | `src/experience_eval.py:76-103（配额 92-99、切片 100-103）` |
| W3-EXP-08 | P2 | BUG | experience_eval.render_markdown 写死「分母恒为 43」「全部 6 类」「43 张图里多对 2 张」：--limit 报告的分母和统计说明是错的 | `src/experience_eval.py:342-346、401-402` |
| W3-EXP-09 | P2 | BUG | evolution_v2._macro_f1 把 RISK_TYPES 写死成 5 类（漏掉白名单里的 packaging_damage/container_bulging）且不排除失败报告：与 evaluate_run 的 Macro-F1 口径不同 | `src/evolution_v2.py:36-43、226-244、265-276；对照 src/evaluate.py:41、293-303、344-346` |
| W3-EXP-10 | P2 | BUG | few-shot 的配对 bootstrap 先丢掉所有失败行再算 CI/verdict，和表格 accuracy（失败算错）不是同一个统计量 | `src/experiment_fewshot.py:847-891（860-868 过滤 ok、取交集）；对照 score()（experience_eval.py:195-198）` |
| W3-EXP-11 | P2 | DESIGN | experience_eval._verdict 的显著性闸门只看 accuracy CI：McNemar 显著仍写「噪声内」，且漏报恶化在 CI 跨 0 时根本走不到安全优先分支 | `src/experience_eval.py:525-537（对照 401 的说明、389-390 的调用）` |
| W3-EXP-12 | P2 | MISSING | build_correction_records 文档承诺的 image_available 字段从未输出，纠错集也没有图片路径，下游无法筛掉无图旧记录 | `src/experience_dataset.py:638-664（docstring 642-643）` |

**汇总：共 12 条 — P0 1 / P1 4 / P2 7；类别 SECURITY 1 / BUG 9 / DESIGN 1 / MISSING 1。**

最重的三条：
- **W3-EXP-01（P0）** record_correction 写入路径绕过 check_no_leakage：人工纠错一条 test 图即可把 test 样本 id/标签关系写进 experience.json
- **W3-EXP-02（P1）** few-shot 报告把主结果的样本量、token 数与整段结论写死：--limit/换模型/换 modes 后报告正文与自己的表矛盾
- **W3-EXP-03（P1）** score() 的 miss_rate 不把「失败的风险样本」算漏报，与它自己写的“失败算答错”及 per_class recall 口径相反

---

## W3-EXP-01 · P0 · SECURITY — record_correction 写入路径绕过 check_no_leakage：人工纠错一条 test 图即可把 test 样本 id/标签关系写进 experience.json

- **位置**：`src/experience_dataset.py:808-840（对照 build():718-719；唯一调用 check_no_leakage 处）`
- **证据原文**：build() 里是 `experience = build_experience(root)` 后紧跟 `check_no_leakage(experience, test_ids)`（718-719）；而 record_correction() 只有 `experience = build_experience(root)` → 直接 `(out_dir / "experience.json").write_text(json.dumps(experience...))`（818-824），全函数没有 check_no_leakage，也没有任何 test_ids 过滤。build_confusion_lessons 对任意 case 的 report_sample_id 都写入 `samples`/`sample_ids`（233-234、283）。
- **触发条件**：对一张 test 集图片（如 sample_id=synth_confuse_04）生成报告并提交人工纠错 → human_review_loop.py:411 在 auto_dataset 为真时自动调 `_ds.record_correction(root)`（main.py 的 dataset --sync 同样）→ 新 case 进入 confusion_lessons 的 support 与 sample_ids。
- **最小复现**：临时根 D:\XHHinfo\tmp\w3_exp_tmpcopy（复制 data/memory/rules/configs/dataset）中给 memory/cases.json 追加 report_sample_id='synth_confuse_04'、original='spill_or_obstruction'、correct='normal' 的 case，调 ds.record_correction(tmp)：`test id in experience after record_correction: True`，该 lesson 的 sample_ids 末位为 synth_confuse_04；再 ds.check_no_leakage(experience, {'synth_confuse_04'}) 抛 RuntimeError「经验包泄漏了 1 个 test 样本」。脚本 D:\XHHinfo\tmp\w3_exp_probe2.py。
- **影响**：「test 集绝不进经验包」这条数据/核心结论底线只在 build() 上强制。日常反馈路径（每次复核自动同步）可把 test 样本 id 及 original→correct 的标签关系写进经验包；之后若再用这份经验包做 with_exp 评测，C 组看到的是泄漏后的包，经验继承结论不再可信，且 build() 的 no_leakage_check 仍写着 passed（manifest 也不更新，见 W3-EXP-06）。
- **修法**：在 record_correction() 构建 experience 后、写盘前同样计算 test_ids（`{i['sample_id'] for i in _load_labels(root,'test')}`）并调用 check_no_leakage；更根本的是在 build_confusion_lessons 入口过滤/拒绝 report_sample_id 属于 test 的 case。可提取 `_write_experience(root, experience)` 统一做泄漏检查，build 与 record_correction 共用，避免两条路径再次分叉。
- **测试建议**：在 tests 建 tmp 根（dev/test CSV + 一条 test 样本 case），调 record_correction 断言抛 RuntimeError 或该 case 被跳过；再断言 experience.json 写入前未被污染。补一条 build() 同样输入抛错的对照，防回归。
- **信心**：确认（临时根最小复现，前后对照）
- **r883**：新发现（AUDIT_CODE_r883.md 未审这 5 个文件）

## W3-EXP-02 · P1 · BUG — few-shot 报告把主结果的样本量、token 数与整段结论写死：--limit/换模型/换 modes 后报告正文与自己的表矛盾

- **位置**：`src/experiment_fewshot.py:540-542、620、759-762、795-798、805-813、820-823；写死常量 N_TOTAL=43/N_NORMAL=25 在 73-74`
- **证据原文**：render_markdown 的输出不是从 payload 取：`add("- **对 Qwen3.8-27B，少样本（C）是本实验里唯一四项指标同时最优的方式**：" "acc 0.930 / F1 0.943 / fpr 0.120 / miss 0.000，且比经验包（B）高 4.6 个点...")`、`add("- **对 GLM-5.3-Flash，经验包（B）仍然最好**（acc 0.907 ...）")`（805-813）；`add(f"> 噪声尺子：测试集 {N_TOTAL} 张里 normal 占 {N_NORMAL} 张...")`（540-542）；`注意表里 **A 零样本 acc 在三个批次之间自己就在变**（GLM 出现 0.814 / 0.837 / 0.861）`（795）；`prompt_tokens 是两次模型 × 43 张的实测均值`（620）。`--modes` 可只跑一部分、`--limit` 可只跑 16 条、`--fewshot-set` 可换 S2/S3，但结论仍按 GLM+Qwen 全量主批次写死。
- **触发条件**：任何非主批次的运行（`--limit 16` 冒烟、`--modes zero_shot,few_shot`、单一模型、或重跑后指标变化）调用 render_markdown；--rerender 也一样。
- **最小复现**：既有产物 reports/fewshot/fewshot_raw_smoke.json 的 meta.total_records=15，而 fewshot_report_smoke.md 第 11 行仍写「测试集 43 张里 normal 占 25 张」，第 50 行写「两次模型 × 43 张的实测均值」。当前代码还会把 9.1 结论整段写进任何冒烟报告（该份旧 smoke 产物早于 9.1 节，但代码 805-813 现仍为字面量）。
- **影响**：小样本/单模式/换模型运行生成的正式报告，表格数字与结论段落互相打脸：可能把 15 张冒烟说成 43 张、把某模型的成绩套到另一个模型上。任何用 --limit 或消融 tag 生成的报告都不能当作可信结论； --rerender 重算统计后结论也不会跟着变。
- **修法**：把样本量（total_records、normal 数）从 payload/meta 或 rows 现算；结论段全部由结果派生（或仅当 payload 确为主批次时输出，否则不出结论只列表）；token/批次漂移的叙述也按实际 payload 计算或删除。N_TOTAL/N_NORMAL 改为函数内常量或删掉。
- **测试建议**：用合成 payload（total_records=15、4 个 mode、任意 acc）调 render_markdown，断言输出不含「43 张」「0.930」，且结论文本随指标变化；为主批次做一个快照回归。
- **信心**：确认（纯函数 + 既有 smoke 产物印证）
- **r883**：新发现

## W3-EXP-03 · P1 · BUG — score() 的 miss_rate 不把「失败的风险样本」算漏报，与它自己写的“失败算答错”及 per_class recall 口径相反

- **位置**：`src/experience_eval.py:188-199、221-227（missed 定义 226）`
- **证据原文**：docstring：`关键决定：**调用失败的样本算「答错」，不算「没参加考试」**。`；accuracy 用 `r.get("ok") and r["pred"] == r["gold"]`（197），但 `risk_rows = [r for r in rows if r["gold"] != "normal"]; missed = [r for r in risk_rows if r["pred"] == "normal"]; miss_rate = len(missed) / len(risk_rows)`（225-227）。失败行的 pred 是空串，既不是 normal，也不进入 missed；而 per_class 的 fn 用 `pred != label` 把失败计入（206），fpr 又用 `pred != "normal"` 把失败 normal 当误报（222）。
- **触发条件**：任一条件有 API 失败/缺 risk_type 且失败样本金标是风险类（当前产物已真实发生：Qwen3.8-Flash-Next zero_shot）。
- **最小复现**：对 reports/experience_eval/eval_20261204_144822_recomputed.json 的 Qwen3.8-Flash-Next zero_shot 复算（probe）：gold normal=25、risk=18；failed=1 且 failed risk=1 为 eval_test_zs_029(flammable_near_heat)，pred=''；risk pred==normal 只有 1 条 eval_test_zs_023；metrics.miss_rate=0.0556、missed_ids=['eval_test_zs_023']，但 per_class.flammable_near_heat recall=0.6667，实际错的风险样本是 2/18。
- **影响**：API 失败越多，miss_rate 反而越好看：失败被 accuracy/macro-F1/per_class recall 算错，却从漏报率里消失。经验包的“漏报不升”、_verdict 的 d_miss 安全闸门、跨模型对比都读这个 miss_rate，可把「失败导致的漏报增加」误判成安全。当前重算报告同一行内 accuracy=0.814 说错 8 张、miss_rate=0.056 却说漏 1/18，自相矛盾。
- **修法**：missed 定义改为 `(not r.get("ok")) or r["pred"] == "normal"`（或显式把 failed 风险样本加入 missed_ids 与 miss_rate 分子），与 per_class recall/accuracy 统一；若坚持 fpr 不含失败，也应收窄成 `r.get("ok") and pred != normal`，并在报告中单列失败率。
- **测试建议**：合成 rows：一条 gold=ppe_missing、ok=False、pred=''；断言 miss_rate=1/1、missed_ids 含该 id、per_class recall=0；再放一条正常样本失败，按选定口径断言 fpr；对现有 recompute 的 Qwen3.8-Flash-Next 断言 miss_rate=0.1111。
- **信心**：确认（现有产物数值复算）
- **r883**：新发现

## W3-EXP-04 · P1 · BUG — 消融的 full 其实只是 compact 截断包：16 条教训只有 8 条（6 条 misclassification 只留 1 条），meta 却记 16 条“全部纠错教训”

- **位置**：`src/experience_ablation.py:119、145、288-330；src/experience_dataset.py:410-415（compact 截断）`
- **证据原文**：experience_dataset.render_prompt_block：`limit = 8 if compact else len(lessons)`、`for lesson in lessons[:limit]:`，默认 compact=True。ablation 里 `"full": experience["prompt_block"]`（145）就是这个 compact 块；文档却写 `- full：+ 16 条纠错教训（完整经验包）`（119），meta 写 `"full": {"lessons": len(lessons), ...}` 并在 desc 说「全部纠错教训 = 完整经验包」（310-313）；no_misclass 也是 `_render_with_lessons(..., compact=True)`（146-148）再截 8。
- **触发条件**：直接运行 experience_ablation.main() 的任意一天（当前 dataset/experience.json 即为 16 条 lessons）。
- **最小复现**：probe：len(experience['prompt_block'])=4568、prompt_block_full=6159；full == experience['prompt_block'] 为 True；prompt_block 中实际 8 条 lesson（按 lessons 排序取前 8：5 条 false_positive + 2 条 confirmed + 1 条 misclassification），另有 5 条 anchor 标题；no_misclass 长度 4415，与 full 只差 153 字符 = 那 1 条被截进来的 misclassification；meta 声称 full 16 条、no_misclass 10 条。
- **影响**：「full=完整经验包」与「no_misclass=去掉全部 misclassification」两个切法都不是名字/文档说的那个：前者漏掉 8 条教训（含 5/6 条 misclassification），后者只删 1 条。把 full 当基线、拿 no_misclass 去验证「低支持度 misclassification 教训导致过度泛化」的假设（文件头 14-16 行）在结构上就测不出来；报告“保留的教训”列（16/10）是假的，任何由其差异得出的“哪类教训在捣乱”的结论都无效。
- **修法**：full 改用 experience['prompt_block_full']（或 _render_with_lessons(experience, lessons, compact=False)）；各变体统一 compact=False 以真正表达“全部教训”；meta 的 lessons 数从实际渲染文本里统计（或单独标注 compact 实际嵌入条数），并加断言 `embedded == meta.lessons`。
- **测试建议**：断言 len(build_variants(exp)['full']) == len(exp['prompt_block_full'])、full 含 16 个 lesson 标题、no_misclass 含 10 个、meta.lessons 等于实际标题数；对 no_misclass 断言与 full 的差距等于 6 条 misclassification 文本之和。
- **信心**：确认（对当前 experience.json 实测计数）
- **r883**：新发现

## W3-EXP-05 · P1 · BUG — evolution_v2._read_reports 不递归、用文件名而非 report.sample_id、不剥时间戳：传给它的“评测目录”常返回 0 份报告，闸门静默 hold

- **位置**：`src/evolution_v2.py:59-80（glob 73、文件名取 id 78）；对照 src/evaluate.py:57-116、105-116`
- **证据原文**：evolution_v2: `for p in sorted(reports_dir.glob("*_report.json")): ... sid = _normalize_sample_id(p.name.replace("_report.json", ""))`，_normalize 只去 `_report` 后缀和 `web_` 前缀；evaluate.load_predictions 走 `reports_dir.rglob("*_report.json")`、优先 `data.get("sample_id") or path.stem...`，normalize_sample_id 还会剥 `^\d{8}_\d{6}_` 时间戳（evaluate.py:75-76）。
- **触发条件**：把 snapshot/总目录（含 multi/、sessions/<id>/ 等子目录，或带时间戳前缀的报告文件）传给 evolution_v2 evolve/mine 的 --a/--b/--reports；现行迭代脚本只是恰好手写了 `...\multi` 子目录才躲过。
- **最小复现**：probe：e2._read_reports(ROOT/'reports/iter_baseline_1218') → 0，而 evaluate.load_predictions(同一路径) → 43（报告在 multi/ 下）；e2._read_reports('.../iter_baseline_1218/multi') → 43。仓库存在 reports/fusion/clean_room_r862/userkey_r869/downloads/20261221_140426_812753_flammable_01_report.json，其 sample_id 字段为 flammable_01，但 evolution_v2 会从文件名归一成带时间戳的 id，与 labels 对不上。
- **影响**：传入自然意义上的「当前策略评测目录」时 _read_reports 返回 {}：sample_count=0、hard_case_count=0、delta_macro_f1=0、McNemar n=0、passed=False，报告仍写「统计闸门未通过，保持现状」——看起来像一次正常评测，实际什么都没比较。若只有部分子目录被漏读，则缺报告被判错/漏报。与 evaluate.load_predictions 对同一目录给出的 43 个样本并存，口径分裂（未知 status/invalid risk_type 也不会像 evaluate 那样报错）。
- **修法**：直接复用 evaluate.load_predictions / evaluate._iter_report_data（或其 _iter_report_files + normalize_sample_id）来读报告和归一 id，不再自写 glob/文件名解析；保留 failed 标记。给 CLI help 注明接受目录层级。
- **测试建议**：在 tmp 建 a/multi/n1_report.json 或 a/s1/20261221_140426_812753_n1_report.json，断言 evolution_v2.mine_hard_cases 与 evaluate.load_predictions 的 sample_count 一致（不为 0）；再加一个 sample_id 字段与文件名不一致的 case 断言按字段取。
- **信心**：确认（对真实 reports 目录实测 0 vs 43）
- **r883**：新发现

## W3-EXP-06 · P2 · BUG — record_correction 不更新 manifest.json：每次纠错后 manifest 的 sha256/条数/built_at 全部过期，summary() 仍显示旧数据

- **位置**：`src/experience_dataset.py:808-840（对照 build() 的 manifest 写入 748-795、summary() 843-863）`
- **证据原文**：build() 无条件重写 experience.json / experience_prompt.md / sft_dev.jsonl / corrections.jsonl 的 sha256、bytes、records、built_at 与 `"no_leakage_check": "passed"` 到 dataset/manifest.json（739-795）。record_correction() 只重写这四个数据文件并返回 dict（822-840），完全没有动 manifest.json。summary() 读的正是 manifest（846-863）。
- **触发条件**：任何一次人工纠错后的自动同步（human_review_loop.py:411）、main.py dataset --sync（main.py:303）、或直接调用 record_correction()。
- **最小复现**：tmp 根复现（D:\XHHinfo\tmp\w3_exp_probe2.py）：刚复制时 manifest 的 experience.json sha256=6d3675ab7f7dd462 与实际一致；调一次 ds.record_correction(tmp) 后，manifest 仍是 6d3675ab7f7dd462 / built_at 2026-12-16 02:25:23，而实际文件 sha256=641a20659a069131、experience.meta.built_at=2026-12-21 22:50:29。manifest 的 corrections.jsonl records 仍 55（实际已 56 的那次与文件计数 55 的对照见 probe 输出）。
- **影响**：manifest 的完整性承诺（每文件 hash、records 条数、no_leakage_check）在第一次反馈后即失效：下游用 manifest 校验会得到 mismatch，summary() 显示旧条数/旧日期；no_leakage_check「passed」也没再跑过（结合 W3-EXP-01）。
- **修法**：把 build() 里 manifest 组装/落盘抽成 _write_manifest(root, experience, counts) 并让 record_correction 在写完数据后调用（同时重算四个文件+eval_test 的 sha/bytes、counts、built_at、no_leakage_check 字段）；或 record_correction 干脆调用同一构建路径但要避免重复耗时的非必要步骤。
- **测试建议**：tmp 根调 record_correction 后断言 manifest.files['experience.json'].sha256 == 新文件 sha、counts.correction_cases == 新 cases 数、built_at == experience.meta.built_at、no_leakage_check 与检查结果一致；对照现在应失败。
- **信心**：确认（tmp 根实测 sha 不一致）
- **r883**：新发现

## W3-EXP-07 · P2 · BUG — stratified_limit 不保证数量：--limit 1~5 实际返回 6 条，limit=16/20 返回 15/19 条

- **位置**：`src/experience_eval.py:76-103（配额 92-99、切片 100-103）`
- **证据原文**：`quotas = {label: max(1, round(limit * len(items) / total)) ...}`，然后 `while sum(quotas.values()) > limit: label=max(quotas...); if quotas[label] <= 1: break; quotas[label] -= 1`。当 limit < 类别数（6）时每类至少 1 → 配额和恒为 6，削减循环到 max==1 就 break，直接返回 6 条；round 舍入又会让总和小于 limit 时不会补齐（无向上调整）。
- **触发条件**：`python src/experience_eval.py --limit N`（N=1..5 或 16/20 等），同样被 experience_ablation 和 experiment_fewshot 的 --limit 共用。
- **最小复现**：probe（当前 eval_test.jsonl 43 条）：limit 1→6，2→6，3→6，4→6，5→6，6→6，10→10，15→15，16→15，20→19。
- **影响**：--limit 是冒烟测试参数，用户以为只花 N 次调用，结果 N=3 会跑 6 条；limit=16 实际 15 条，报告 meta.total_records 与预期不符。跨模型/跨条件比数时如果误以为都是同一 limit，样本量对不上；属边角但会让成本和“跑 N 条”的承诺失真。
- **修法**：先确定实际目标数 k=min(limit, len(records))；若 k < 类别数，按类别取前 k 类各 1 条（或按支持度最大 k 类）；否则用最大余数法/逐条分配精确得到总和 k（先按 floor 分配再把余数给小数部分最大者），削多/补少都做到 sum==k；最终 assert len(picked)==k。
- **测试建议**：对 limits 1..len(records) 参数化断言 len(stratified_limit(records, L)) == min(L, len(records))，并断言结果覆盖的类别数 == min(L, 类别数)；用有/无类别不平衡的小 fixture 验证。
- **信心**：确认（probe 实测）
- **r883**：新发现

## W3-EXP-08 · P2 · BUG — experience_eval.render_markdown 写死「分母恒为 43」「全部 6 类」「43 张图里多对 2 张」：--limit 报告的分母和统计说明是错的

- **位置**：`src/experience_eval.py:342-346、401-402`
- **证据原文**：`lines.append("**macro_f1** 对全部 6 类求平均（本测试集 6 类均有样本，无类别被排除）。")`（344）；`lines.append("> 失败调用按**答错**计入分母，分母恒为 43，因此各行 acc 可直接比较。")`（346）；`lines.append("> \`✱\` 表示统计上站得住（CI 不含 0，或 McNemar p<0.05）。" "43 张图里多对 2 张就是 +0.046...")`（401-402）。main 的 --limit（781-783）会换成 stratified_limit 的子集，meta.total_records 也随之变小，但上述句子是字面量。
- **触发条件**：带 `--limit` 跑 experience_eval（或 recompute 一份 limit 产生的 JSON）；子集也必然可能缺类（stratified_limit 只取样前 N，某类一条都没有时 per_class 少类）。
- **最小复现**：probe：ev.stratified_limit(records,16) 返回 15 条，因此该次 main 会写 meta.total_records=15；而 render_markdown 的第 344/346/402 行仍是字面量「全部 6 类」「分母恒为 43」「43 张图里多对 2 张」。reports/experience_eval 现有 JSON 全是 total_records=43（probe 扫描无 --limit 产物），所以这条未在既有产物里触发，属代码路径静态确认（未调模型）。
- **影响**：冒烟报告在头部写「total_records=16 张」的同时又说「分母恒为 43」；读者会拿 0.046/0.023 的噪声尺子和 25/18 的 naive 分母去解读 16 条的结果，显著性口径被带偏。与 W3-EXP-02 同类：报告的可读性段落未随数据更新。
- **修法**：用 metrics['total'] / per_class support 现算 n_total、n_normal、n_risk 和实际类别数，替换三处字面量；`✱` 说明里「或 McNemar p<0.05」若实际 verdict 不采用则改成与 _verdict 一致的措辞（见 W3-EXP-11）。
- **测试建议**：构造 meta.total_records=16、per_class 缺一类的 payload 调 render_markdown，断言输出含 16 与「共 N 类」/不含「恒为 43」「全部 6 类」；对 43 条主报告做快照。
- **信心**：确认（代码字面量；--limit 路径静态核对，未调用模型）
- **r883**：新发现

## W3-EXP-09 · P2 · BUG — evolution_v2._macro_f1 把 RISK_TYPES 写死成 5 类（漏掉白名单里的 packaging_damage/container_bulging）且不排除失败报告：与 evaluate_run 的 Macro-F1 口径不同

- **位置**：`src/evolution_v2.py:36-43、226-244、265-276；对照 src/evaluate.py:41、293-303、344-346`
- **证据原文**：evolution_v2.py:36-43 本地 RISK_TYPES 只有 5 个（flammable_near_heat/food_or_drink/ppe_missing/reagent_management/spill_or_obstruction）；而 src/evaluate.py:41 的 RISK_TYPES = VISUAL_RISK_TYPES，实测是 7 元组，另含 packaging_damage、container_bulging（experience_dataset.RISK_LABELS 54-55 也有这两类）。_macro_f1 `for rt in RISK_TYPES:`（229）固定平均 5 类、不区分 support；paired_gate 的 a_preds/b_preds 直接是 `_report_positive(report)`（267-272），不排除 failed。evaluate_run 对 failed 样本 `continue`（293-303；风险失败只计 FN、正常失败不算 FP），且 `classes = sorted((set(tp) | set(fn)) & RISK_TYPE_WHITELIST)` 只平均有金标准支持的类（evaluate.py:343-344）。
- **触发条件**：标签集含 packaging_damage 或 container_bulging（evaluate 的 7 类白名单与 experience_dataset.RISK_LABELS 均支持；仅当前 web_labels 没出现）→ _macro_f1 完全不计这两类的 TP/FP/FN；或存在 analysis_errors 非空但仍带 confirmed findings 的失败报告；或标签集缺当前 5 类之一。
- **最小复现**：probe：`from src.evaluate import RISK_TYPES` 得 7 元组（尾部 'packaging_damage','container_bulging'），`from src.evolution_v2 import RISK_TYPES` 只有 5 个；当前 reports/iter_baseline_1218/multi、iter_v13_1218/multi 的 _macro_f1 与 evaluate_run.macro.f1 同为 0.3213/0.8910，failed=0、labels 只含那 5 类，故当前未触发。
- **影响**：一份标签若包含包装破损/容器鼓胀，evaluate_run 的 metrics.macro_f1 会平均有支持的全部类，而 gate 的 delta_macro_f1/CI/晋升闸门由只算 5 类的 _macro_f1 决定——这两类风险无论好坏完全不影响闸门，可能把在新增风险上退步的候选判成 promote。失败报告带 findings 时（evaluate_run 跳过 failed，_macro_f1 照算）同一 report.json 的 metrics.a.macro_f1 与 gate.a_macro_f1 还会出现两个数字。
- **修法**：删掉本地写死的 RISK_TYPES，直接复用 evaluate.RISK_TYPES / RISK_TYPE_WHITELIST；paired_gate 复用 evaluate_run（带 failed 标记）的 macro.f1，或抽 evaluate 的 _macro_f1_from_counts+classes 逻辑，按有金标准支持的类平均。
- **测试建议**：标签加一条 packaging_damage 真值并造一条对应错判，断言 gate 的 a/b_macro_f1 与 evaluate_run.macro.f1 一致且会随该类变化；再构造 failed+confirmed finding 报告断言 gate 与 metrics 的 macro 一致。
- **信心**：确认（代码；7 vs 5 类实测，当前数据未触发）
- **r883**：新发现

## W3-EXP-10 · P2 · BUG — few-shot 的配对 bootstrap 先丢掉所有失败行再算 CI/verdict，和表格 accuracy（失败算错）不是同一个统计量

- **位置**：`src/experiment_fewshot.py:847-891（860-868 过滤 ok、取交集）；对照 score()（experience_eval.py:195-198）`
- **证据原文**：build_comparisons：`rows_a = {r["id"]: r for r in base["rows"] if r["ok"]}`、`rows_b = {r["id"]: r for r in block["rows"] if r["ok"]}`、`ids_m = sorted(set(rows_a) & set(rows_b))`、`paired_bootstrap(rows_a, rows_b, ids_m, ...)`（860-868）。而 score() 的 accuracy 分母是所有 rows、只有 ok 且 pred==gold 才算对（195-198）；同时 run_model 里 `accuracy_strict` 与 `accuracy` 事实上恒等（440 的 strict_correct/len(rows) == score 的 correct/total）。
- **触发条件**：某条件出现单条调用失败（当前 fewshot 主结果四个 mode 的 n_failed 都是 0，未触发）；或某条失败只在 C 组出现。
- **最小复现**：probe：reports/fewshot/fewshot_raw.json 中 8 个 (model,mode) 的 n_failed 都是 0、accuracy==accuracy_strict（如 0.8605/0.8605）。代码静态核对：若 C 组 43 条中 1 条失败，表中 accuracy 仍以 43 为分母、该条按答错计，而 CI 的配对 domain 只剩 42 条、该条被完全丢弃。
- **影响**：有失败时，报告第 2 节 CI/verdict 是对「两边都成功的共同子集」的结论，第 1 节的 acc 是对全测试集（失败算错）的结论，两者分母/样本不同却并排呈现；failure 正好只发生在 C 组时，可能把真实的退步洗成「无显著差异」。注释“score 只在 ok 行上算 acc”本身也已过时。
- **修法**：不要按 ok 过滤 rows_a/rows_b：保留全部 id 的并集/交集，让 metric_value 内部按 score 口径处理失败（fewshot 的 metric_value accuracy 现在是 pred==gold 对失败行自然为 False，可保留；只是别丢样本）；或让 ci 明确只针对 ok 子集并在表格里注明 n。Strict/accuracy 两列去重。
- **测试建议**：在 build_comparisons 的输入 rows 里注入一条 ok=False 的 C 组行，断言 bootstrap 的 common ids 数仍为 43，且 observed 差 == 表内 accuracy 差；用 simple stub 验证 CI 下界变化。
- **信心**：确认（代码；当前数据 0 失败未触发）
- **r883**：新发现

## W3-EXP-11 · P2 · DESIGN — experience_eval._verdict 的显著性闸门只看 accuracy CI：McNemar 显著仍写「噪声内」，且漏报恶化在 CI 跨 0 时根本走不到安全优先分支

- **位置**：`src/experience_eval.py:525-537（对照 401 的说明、389-390 的调用）`
- **证据原文**：`significant = (ci_lo is not None and ci_hi is not None and (ci_lo > 0 or ci_hi < 0))`；`if not significant: ... return "— 差异在噪声内（CI 跨 0）"` 在最前面，之后才是 `if d_miss is not None and d_miss > miss_noise: return "⚠ 漏报变多..."`（529-537）。而 render_markdown 的图例写「✱ 表示统计上站得住（CI 不含 0，或 McNemar p<0.05）」，并且同表已列 McNemar p 与 Δmacro-F1/Δmiss_rate。
- **触发条件**：McNemar p<0.05 但 accuracy bootstrap CI 下界恰好为 0/跨 0（例如 Qwen3.8-Flash-Next 当前 acc CI 为 (0.0698, 0.0, 0.1628) 贴边），或 accuracy 无显著变化但 miss_rate/fpr 明显恶化。
- **最小复现**：probe：当前 7 个模型的 recomputed JSON 全部 acc CI 跨 0（如 DeepSeek (0.0465,-0.0465,0.1395)）且 McNemar 不显著，所以现数据未出现真正的矛盾行；Qwen3.8-Flash-Next 的 CI 下界恰为 0.0 属贴边，若重采样种子/数据稍变即翻转而 McNemar p=0.25 仍未帮上忙。
- **影响**：报告自己的 ✱ 图例（或 McNemar 列）说「统计上站得住」，同一行的结论列却可能写「差异在噪声内（CI 跨 0）」；更重要的是 _verdict 的注释把「漏报恶化直接判差」列为第二关安全优先，但 CI 跨 0 时该关永不可达。评审对漏报改善/恶化的判读不一致。
- **修法**：统一判定口径：要么只用 accuracy CI 并在图例里去掉 McNemar 的「站得住」说法；要么在 significant 判定里并入 McNemar（`significant = ci 显著 or mcnemar p<alpha`），且把 d_miss/d_fpr 的实质恶化检查放到 CI 之前（安全优先），再决定文案。给 _verdict 补显式 mc 参数。
- **测试建议**：对 _verdict 表驱动：CI 跨 0 + McNemar sig → 不得返回「差异在噪声内」；d_miss=+2/18 且 CI 跨 0 → 应返回漏报警告；普通正/负例快照。
- **信心**：确认（代码；当前数据未触发矛盾）
- **r883**：新发现

## W3-EXP-12 · P2 · MISSING — build_correction_records 文档承诺的 image_available 字段从未输出，纠错集也没有图片路径，下游无法筛掉无图旧记录

- **位置**：`src/experience_dataset.py:638-664（docstring 642-643）`
- **证据原文**：docstring：`缺原始画面的老记录仍然保留 gold，但标 \`image_available=false\`，训练时可以选择跳过，避免喂进空图。`；实际每个 record 的键只有 id/task/case_id/sample_id/system_prediction/human_correction/note/reviewer/created_at/strategy_version/kind（647-663），没有 image_available，也没有 input_path/image。
- **触发条件**：任何按文档消费 dataset/corrections.jsonl 做纠错微调/偏好数据集的代码；当前 55 条记录全部无该字段。
- **最小复现**：probe：读取 dataset/corrections.jsonl 55 条，`image_available present: 0`、`input_path present: 0`，键为 case_id,created_at,human_correction,id,kind,note,reviewer,sample_id,strategy_version,system_prediction,task。
- **影响**：文档让下游以为可以靠 image_available 过滤掉无原图的老纠错（这些记录无法做多模态训练），实际字段不存在只能默认全有图或全无图；纠错 micro-training 会拿到无图样本或静默跳过全部。manifest 却称该文件「可做偏好/纠错微调」。
- **修法**：构建时查 input_path 是否存在（cases.json 有 input_path；_load_cases 目前把它丢了，可在 _load_cases 保留），输出 image_available（bool，文件存在或 input_path 非空）以及 image/input_path；或在文档中明确不含图并删除该承诺。
- **测试建议**：构造带/不带 input_path 且文件存在/不存在的 case，断言 record 有 image_available 且值正确；对当前 corrections.jsonl 断言至少存在该键。
- **信心**：确认（当前产物字段实测）
- **r883**：新发现

---

## 已读行号范围 / 覆盖

| 文件 | 行数 | 已读范围 |
|---|---:|---|
| `src/experiment_fewshot.py` | 1135 | 1-1135（分段 1-300 / 301-600 / 601-900 / 901-1135） |
| `src/experience_dataset.py` | 867 | 1-867（分段 1-300 / 301-600 / 601-867） |
| `src/experience_eval.py` | 831 | 1-831（分段 1-300 / 301-600 / 601-831） |
| `src/experience_ablation.py` | 373 | 1-373（一次） |
| `src/evolution_v2.py` | 478 | 1-478（分段 1-250 / 251-478） |
| **合计** | **3684** | **未覆盖行：0** |

工具跑了 3 个只读 probe + 1 个写报告脚本（均在 `D:\XHHinfo\tmp\`）：
- `w3_exp_probe.py`：stratified_limit 计数；score miss_rate 复算；ablation 变体长度/教训数；_read_reports 递归对比；_macro_f1 对比；时间戳报告文件定位。
- `w3_exp_probe2.py`：在 `D:\XHHinfo\tmp\w3_exp_tmpcopy` 副本调用 record_correction，验证 manifest 过期与 test id 泄漏。
- `w3_exp_probe3.py`：McNemar/CI 矛盾扫描；不同 total_records 的 eval 报告扫描（无 --limit 产物）。

## 未覆盖 / 限制

- 只在接口层面抽查的依赖（未逐行审）：src/evaluate.py:28-167,238-486（load_labels/load_predictions/evaluate_run 的口径）；src/llm.py 未读（未验证 OpenAICompatibleVisionLLM 线程安全）；src/human_review_loop.py:395-420、src/main.py 调用点只看了 record_correction 的调用；src/self_evolution.py 仅 grep 了 report_sample_id 写入。
- 未联网、未调用任何模型：--limit 冒烟的实际 API 调用未执行；W3-EXP-08/10/11 依据代码与现有产物静态/离线复算。
- 未验证：真实 GUI/服务端是否会让 test 图进入人工复核（只确认 record_correction 入口没有防线）；W3-EXP-01 的触发需要该条件，复现是在 tmp 副本直接追加 case。

本报告只写了两份交付物：`reports/fusion/qa/code_audit_r896_w3_exp.md` 与 `code_audit_r896_w3_exp.json`；未改动项目其它文件。
