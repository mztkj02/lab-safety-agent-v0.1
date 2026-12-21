# code-audit r896 第三波补漏 — bridge 11 文件逐行审计（W3-BR）

- 审计：唯读逐行，不联网、不调模型、不改 app/src/ui/tests、不 commit、未打印 .env/key。
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`；Python：`.venv\Scripts\python.exe`。
- 日期：2026-12-21（Asia/Shanghai）
- 范围：11 个文件共 **2926/2926 行**，全部按行号顺序通读（见 §4 覆盖表）。

## 1. 总表

**共 16 条：P0=0 / P1=1 / P2=15；** 类别：BUG=13、DESIGN=1、SECURITY=2。全部有源码原文依据；除设计与测试固化项外均有最小复现。

**跨波次去重**：`W3-BR-04` 与 `code_audit_r896_w3_eval.md` 的 `W3-EV-15` 同根（RGBA crop 直接 save JPEG），建议合并按 `W3-EV-15` 计；本案去重后唯一 **15 条（P0=0 / P1=1 / P2=14）**。

| ID | 级别 | 类别 | 标题 | 位置 | 信心 |
| --- | --- | --- | --- | --- | --- |
| W3-BR-01 | P1 | BUG | 导出 YOLO 数据集的 data.yaml 写 path: .：换个工作目录训练就找不到 images/train | `src/continuous_learning.py:298-304（生成 data.yaml）` | 确认（最小复现） |
| W3-BR-02 | P2 | BUG | export_yolo_dataset 不是事务性的：中途失败留下非空输出目录，重试永远被 FileExistsError 挡住 | `src/continuous_learning.py:244-246, 270-286` | 确认（最小复现） |
| W3-BR-03 | P2 | BUG | CorrectionRecord.from_dict 对缺失 correction_id 不补默认 ID，多条旧记录共享空 ID，approve('') 静默改第一条 | `src/continuous_learning.py:99（from_dict）与 :161-168（_set_status 按 id 查找）` | 确认（最小复现） |
| W3-BR-04 | P2 | BUG | ImageCropper.crop 直接把区域存成 JPEG，RGBA/P 等带透明通道的 PNG 会让裁剪工具必然失败 | `src/tools.py:280-285（ImageCropper.crop）` | 确认（最小复现） |
| W3-BR-05 | P2 | BUG | CaseMemory.retrieve(limit=0) 返回全部匹配：matched[-0:] 等于 matched[:] | `src/tools.py:131-136（CaseMemory.retrieve）` | 确认（代码级/可复现） |
| W3-BR-06 | P2 | BUG | focused_review 的 _hit 对 explicit reagent/packaging/bulging/spill 不校验 MIN_FACT_CONFIDENCE 或逐项证据，低置信答案也进人审队列 | `src/focused_review.py:173-187（_hit 的 4 个早返回）对比 :140-142, 163-165` | 确认（函数级复现） |
| W3-BR-07 | P2 | BUG | crop_ocr_reentry 同时给 bbox_xyxy 与 bbox_norm_xyxy 且没写 bbox_space 时，按归一化坐标解释像素框，合法请求被判越界 | `src/crop_ocr_reentry.py:81-84（_normalize_pixel_bbox）` | 确认（最小复现） |
| W3-BR-08 | P2 | BUG | OCR placeholder 过滤用整行子串匹配：标签 'Nonene' 因包含 'none' 被判占位符，真实 OCR 文本被丢弃 | `src/crop_ocr_reentry.py:37-40（_PLACEHOLDER_TOKENS）与 :144-145` | 确认（最小复现） |
| W3-BR-09 | P2 | SECURITY | independence_note 只在同名字段间比较：credential 与 credential_ref（或 host 与 base_url）写在不同字段的同一凭据被当成独立证据 | `src/claim_disagreement.py:201-203（_IDENTITY_AXES）与 :214-224（逐 raw_key 比较）` | 确认（最小复现） |
| W3-BR-10 | P2 | SECURITY | independence_note 对非 Mapping 或只有 provider 的稀疏元数据也返回 independent=True，违背独立性的 fail-closed | `src/claim_disagreement.py:225-229` | 确认（最小复现） |
| W3-BR-11 | P2 | BUG | pipeline_gate 用 bool(cfg['enabled'])：字符串 'false'/'0' 反被当成开启 A4 对比 | `src/claim_disagreement.py:231-235` | 确认（最小复现） |
| W3-BR-12 | P2 | BUG | AnalysisReport.summary().high_risk 把 rejected/simulated 的高 severity 也计入，和 UI 的 high_risk 口径矛盾 | `src/models.py:174（summary high_risk）` | 确认（最小复现） |
| W3-BR-13 | P2 | BUG | apply_rule_reentry 采纳规则候选时，规则候选的默认 location='unknown' 会覆盖原 finding 的具体位置 | `src/second_opinion_facts_bridge.py:233（new.location 赋值）；对照 src/risk_rules.py:1055` | 确认（最小复现） |
| W3-BR-14 | P2 | BUG | storage_sidecar._bbox_number 对超大整数调用 math.isfinite 抛 OverflowError，不是 SidecarError，evaluate_storage_shadow 直崩 | `src/storage_sidecar.py:57-61（_bbox_number）` | 确认（最小复现） |
| W3-BR-15 | P2 | BUG | storage_sidecar.load_sidecar 没捕获 UnicodeDecodeError：非 UTF-8 的坏 sidecar 逃出 SidecarError 契约 | `src/storage_sidecar.py:211-214（load_sidecar 读文件）` | 确认（最小复现） |
| W3-BR-16 | P2 | DESIGN | needs_human_review 被无条件计数为 hit，绕过 trigger_policy 先烧一次 Tier2 再进 Tier3；doc 说 Tier2 仅命中 trigger 口径 | `src/selective_escalation.py:127-149（rc 追加 needs_human_review、hits += 1）与 :148-164` | 确认（现有单测已固化当前行为） |

**最重 3 条**：
1. **W3-BR-01（P1）** `data.yaml` 的 `path: .` 让默认导出的 YOLO 数据集在项目根运行 Ultralytics 时找不到 `images/train` —— 纠错→导出→增量训练主流程断。
2. **W3-BR-02（P2）** 导出中途失败留下非空半成品目录，之后哪怕输入正确也被 `FileExistsError` 永久挡住。
3. **W3-BR-06（P2）** focused_review 对 reagent explicit/packaging/bulging/spill 不做置信度门槛，低置信第二意见提高为人审队列（并标 0.85 confidence）。

## 2. 详情

### W3-BR-01 [P1][BUG] 导出 YOLO 数据集的 data.yaml 写 path: .：换个工作目录训练就找不到 images/train

- **位置**：`src/continuous_learning.py:298-304（生成 data.yaml）`
- **证据原文**：

```python
data_yaml.write_text(
    "path: .\n"
    "train: images/train\n"
    "val: images/train\n"
    f"names:\n{names}\n",
    encoding="utf-8",
)
```

- **触发条件**：按 scripts/export_yolo_corrections.py 默认参数导出（默认 cwd=项目根，--out=data/yolo_corrections），然后在项目根执行 Ultralytics 训练/校验；即任何 cwd ≠ 输出目录的调用。Ultralytics 8.x 的 check_det_dataset 先取 data['path']='.'；Path('.').exists() 为 True，于是数据集根被解析成当前 cwd，而不是 data.yaml 所在目录（.venv/Lib/site-packages/ultralytics/data/utils.py:793-795）。
- **影响**：导出的增量数据集默认不可训练：从项目根调用 check_det_dataset 报 FileNotFoundError，missing path 为 <项目根>/images/train；只有 cd 到 --out 目录才碰巧可用。纠错→导出→增量训练的主流程被切断，且报错指向错误目录，用户很难看出是 yaml 的 path 写错。对照组：cd 到 out2 后 check_det_dataset 成功。
- **修法**：不要在 data.yaml 写相对的 "path: ."。最稳妥是删掉 path 行（Ultralytics 回退到 yaml_file 的父目录），或在导出时写绝对路径 Path(output_dir).resolve().as_posix()；也可以写相对 yaml 的路径，但需确认训练器按 yaml 目录解析。改动后应保持 output_dir 可整体搬移的约束。
- **测试建议**：导出后用子进程 cwd=项目根/另一个临时目录调用 ultralytics.data.utils.check_det_dataset(str(out/'data.yaml'))，断言成功且 train/val 都指向 out/images/train；同时保留 cwd=out 的用例。也可静态断言 data.yaml 不含 "path: ."。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro.py（continuous_learning 段：从项目根 check_det_dataset 报 images not found；cd out2 成功）
- **信心**：确认（最小复现）　**r883**：新发现（r883 未覆盖 data.yaml 路径）

### W3-BR-02 [P2][BUG] export_yolo_dataset 不是事务性的：中途失败留下非空输出目录，重试永远被 FileExistsError 挡住

- **位置**：`src/continuous_learning.py:244-246, 270-286`
- **证据原文**：

```python
if output_dir.exists() and any(output_dir.iterdir()):
    raise FileExistsError(f"输出目录必须为空：{output_dir}")
...
if source not in copied:
    dest = images_dir / f"{idx:04d}_{source.name}"
    shutil.copy2(source, dest)
    copied[source] = dest
dest = copied[source]
class_id = _class_index(classes, record.corrected_label)  # 在 copy 之后才校验类别
```

- **触发条件**：任何在写盘阶段才失败的输入：class_names 里没有 corrected_label、后续记录的 bbox 越界/图片缺失/无法打开、Pillow 读取失败、磁盘写失败等。最小复现：一条 approved 记录 corrected_label='not_in_classes'，class_names=['bottle']。
- **影响**：第一次调用抛 ValueError 后 out 目录已含 images/、labels/ 和已复制图片；下一次即使改用完全正确的记录也被 "输出目录必须为空" 的 FileExistsError 拒绝。用户只能手删半成品目录（且不知道它是半成品），导出流程卡死；半成品目录还可能被误当训练集。
- **修法**：先做全量预校验（记录、类名映射、bbox、源图可读）再写；或写到同级临时目录（tempfile.mkdtemp(dir=output_dir.parent)），全部成功后再原子 rename 到 output_dir，异常时 shutil.rmtree 临时目录。输出目录已存在但为空时也应在成功后复用，不要留下半成品。
- **测试建议**：构造 class_names 缺类、第二条记录 bbox 越界两组输入，断言异常后 out 不存在或为空；随后用合法记录重试应成功。再用 monkeypatch 模拟写 yaml 失败，断言无残留目录。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro.py（export error 后 files=['0000_img.png','images','labels','train','train']；retry 报 FileExistsError）
- **信心**：确认（最小复现）　**r883**：新发现（r883 只提固定 .tmp 并发写，未提导出半成品）

### W3-BR-03 [P2][BUG] CorrectionRecord.from_dict 对缺失 correction_id 不补默认 ID，多条旧记录共享空 ID，approve('') 静默改第一条

- **位置**：`src/continuous_learning.py:99（from_dict）与 :161-168（_set_status 按 id 查找）`
- **证据原文**：

```python
correction_id=row.get("correction_id", ""),  # 显式传空串，dataclass 的 default_factory 不再生效
# __post_init__ 没有 if not self.correction_id: 重新生成
for record in records:
    if record.correction_id == correction_id:
        ...
        return record
```

- **触发条件**：旧版本/手工整理的 memory/yolo_corrections.json 记录缺少 correction_id（或该字段为空串）；load() 之后两条记录 correction_id 都是 ''。调用 store.approve('', 'reviewer') 或 reject('', 'reviewer')。
- **影响**：approve('') 只改第一条 pending，第二条仍 pending 且再无法用空 ID 单独命中（永远命中第一条）；批量把空 ID 当占位符提交会静默批准错误记录。纠错审批直接进入硬覆盖/训练集，属于数据完整性问题，而不是崩溃。
- **修法**：在 CorrectionRecord.__post_init__ 末尾补 `if not self.correction_id: self.correction_id = f"corr_{uuid.uuid4().hex[:12]}"`；from_dict 显式用 `row.get("correction_id") or ""` 后再走 __post_init__。load 后可一次性给旧记录补 ID 并原子保存；_set_status 拒绝空 correction_id。
- **测试建议**：from_dict 缺 correction_id 后 assert 以 corr_ 开头且非空；两条缺 ID 记录加载后 ID 不同；approve('') 抛 KeyError 或 ValueError，不得改任何记录。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro.py（from_dict -> ''；两条 legacy ids ['', '']；approve('') 更新 a.jpg，b.jpg 仍 pending）
- **信心**：确认（最小复现）　**r883**：新发现

> 注：与 `W3-EV-15` 同根重复，建议按 `W3-EV-15` 合并计数。

### W3-BR-04 [P2][BUG] ImageCropper.crop 直接把区域存成 JPEG，RGBA/P 等带透明通道的 PNG 会让裁剪工具必然失败

- **位置**：`src/tools.py:280-285（ImageCropper.crop）`
- **证据原文**：

```python
with Image.open(image_path) as img:
    w, h = img.size
    left, top, right, bottom = box
    region = img.crop((int(left * w), int(top * h), int(right * w), int(bottom * h)))
    out = self.output_dir / f"{image_path.stem}_{tag}.jpg"
    region.save(out, "JPEG", quality=90)
```

- **触发条件**：分析链路里的原图是带 alpha 的 PNG（常见截图 RGBA）、调色板 PNG（P）或 L/LA 图；toolkit._crop_region 调 self.cropper.crop。toolkit.execute 会捕获异常，但只返回“裁剪失败”。
- **影响**：模型申请 crop_region 复核可疑区域时永远得到失败观测，无法获得放大图；对透明截图类样本，局部复核能力静默缺失，模型只能靠原图猜。OSError: cannot write mode RGBA as JPEG 已在最小复现中确认。
- **修法**：保存前统一 `region = region.convert("RGB")`（可处理 P/RGBA/LA；透明区域按白底/黑底显式合成更清楚），或按原图格式/改为 PNG 输出并保持扩展名与内容一致。若保留 JPEG，需在 convert 前对透明通道做底图合成。
- **测试建议**：用 mode='RGBA'、mode='P' 的临时 PNG 调 ImageCropper.crop，断言返回存在的 JPEG 且可打开；toolkit.execute crop_region 对此类原图返回 ok=True。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro.py（crop RGBA error: OSError cannot write mode RGBA as JPEG）
- **信心**：确认（最小复现）　**r883**：新发现

### W3-BR-05 [P2][BUG] CaseMemory.retrieve(limit=0) 返回全部匹配：matched[-0:] 等于 matched[:]

- **位置**：`src/tools.py:131-136（CaseMemory.retrieve）`
- **证据原文**：

```python
def retrieve(self, risk_type: str, limit: int = 3) -> List[Dict[str, Any]]:
    matched = [
        c for c in self.load()
        if c.get("correct_risk_type") == risk_type or c.get("original_risk_type") == risk_type
    ]
    return matched[-limit:]
```

- **触发条件**：调用 retrieve(risk_type, limit=0)（调用方想“不要案例”/配额为 0），或负 limit。当前 src 内调用是 agents.py:1580 limit=2、toolkit.py:510 limit=3，故主链路未触发。
- **影响**：API 语义反转：limit=0 时应返回 0 条，实际返回全部匹配案例；若未来预算/配额算成 0（或由配置透传），提示词会被塞入本应没有的纠错案例，甚至大量案例。属于边角接口 bug。
- **修法**：函数开头 `if limit <= 0: return []`；或明确只接受非负 int 并在 limit==0 返回空列表。同时检查 SafetyRuleRetriever.retrieve_for_finding(top_k=0) 的同类早返回（它仍会返回 exact）。
- **测试建议**：构造含 3 条匹配案例的 CaseMemory，assert retrieve('x', 0)==[]、retrieve('x', -1)==[]、retrieve('x', 2) 返回末 2 条（保持现有语义）。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro3.py（CaseMemory(retrieve limit=0) 段）
- **信心**：确认（代码级/可复现）　**r883**：新发现

### W3-BR-06 [P2][BUG] focused_review 的 _hit 对 explicit reagent/packaging/bulging/spill 不校验 MIN_FACT_CONFIDENCE 或逐项证据，低置信答案也进人审队列

- **位置**：`src/focused_review.py:173-187（_hit 的 4 个早返回）对比 :140-142, 163-165`
- **证据原文**：

```python
if risk_type == "reagent_management":
    explicit = any(
        row.get("is_chemical_reagent") is True
        and (row.get("label_status") in {"missing", "illegible"} or row.get("storage_issue") is True)
        for row in (answer.get("containers") or []) if isinstance(row, dict)
    )
...
if risk_type == "packaging_damage":
    return any(row.get("is_packaging") is True and row.get("sterile_barrier_damaged") is True ...)
if risk_type == "container_bulging":
    return answer.get("has_container_bulging") is True
return answer.get("has_spill_or_obstruction") is True
# 对照：flammable/food 逐行要求 confidence >= MIN_FACT_CONFIDENCE；liquid 还要求逐项 evidence
```

- **触发条件**：_hit('reagent_management', {'containers':[{'is_chemical_reagent':True,'label_status':'missing','confidence':0.01,'evidence':''}]}) -> True；packaging/bulging/spill 的纯布尔答案也 True（对应 prompt 根本没请求 confidence）。review_image 随后只要顶层有 evidence 就会产出 status='uncertain'、confidence=0.85 的 candidate（:324, :282-284）。
- **影响**：这些全无置信度/逐项证据门控的 focused 第二意见仍会写成“Focused DeepSeek 复核：…”并进入 human_triage（status uncertain 必入候选，且 confidence 反被抬到 0.85），污染人工队列；同一模块里 flammable/food/liquid 却遵守 MIN_FACT_CONFIDENCE=0.7，口径不一致会让人误以为所有 focused 候选都经过同一门槛。由于结果永不 confirmed，未按 P1 计。
- **修法**：把置信度/证据作为 common gate 再按类型校验：为 REAGENT、PACKAGING、BULGING、SPILL 的 prompt 增加逐项 confidence 与 evidence 字段并在 _hit 统一 `confidence >= MIN_FACT_CONFIDENCE and evidence.strip()`；旧 schema 缺 confidence 时按不满足处理（fail-closed），而非默认通过。container_bulging 还应校验 items 中至少一项满足；不可只信顶层 bool。
- **测试建议**：对上述 4 类分别构造 confidence=0.01/缺 confidence/缺逐项 evidence 的答案，断言 _hit False；合法高置信正例仍 True。再断言 review_image 不会为这些答案产出 finding。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro4.py（MIN_FACT_CONFIDENCE 0.7；reagent explicit no-conf True；packaging no-conf True；bulging no items True；spill no conf True）
- **信心**：确认（函数级复现）　**r883**：新发现

### W3-BR-07 [P2][BUG] crop_ocr_reentry 同时给 bbox_xyxy 与 bbox_norm_xyxy 且没写 bbox_space 时，按归一化坐标解释像素框，合法请求被判越界

- **位置**：`src/crop_ocr_reentry.py:81-84（_normalize_pixel_bbox）`
- **证据原文**：

```python
raw = req.get("bbox_xyxy") if req.get("bbox_xyxy") is not None else req.get("bbox")
space = str(req.get("bbox_space") or ("norm_xyxy" if req.get("bbox_norm_xyxy") is not None else "pixel_xyxy")).strip().lower()
if raw is None and req.get("bbox_norm_xyxy") is not None:
    raw = req.get("bbox_norm_xyxy"); space = "norm_xyxy"
```

- **触发条件**：请求同时带 bbox_xyxy（像素）和 bbox_norm_xyxy（归一化），但没有 bbox_space。最小复现：image 100×100，req={'item_id':'c1','bbox_xyxy':[10,10,50,50],'bbox_norm_xyxy':[0.1,0.1,0.5,0.5]} -> _normalize_pixel_bbox 返回 (None,'bbox_out_of_bounds')。
- **影响**：合法的像素框被当成归一化框（10×100=1000 > 宽 100）而拒绝；如果像素数值小于 1 则会被悄悄变成错误的极小裁剪，OCR 文本来自错区域；evaluation 的 request 本身可能由上游同时填两种表示，整个 crop→OCR→rule reentry 静默无事实。
- **修法**：先决定 raw 和 space 再一起设：有 bbox_space 就用它；没有时，选中的是 bbox_xyxy/bbox 就默认 pixel_xyxy，只有选中 bbox_norm_xyxy 才默认 norm_xyxy。或者明确优先级并忽略另一种表示，同时在 audit 中记录选了哪种。
- **测试建议**：增加“同时给两种表示”用例断言返回像素 (10,10,50,50) 且 accepted；再覆盖 bbox_space 显式优先、两者冲突（不一致）时 fail-closed 的行为。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro2.py（dual representation -> (None,'bbox_out_of_bounds')）
- **信心**：确认（最小复现）　**r883**：新发现

### W3-BR-08 [P2][BUG] OCR placeholder 过滤用整行子串匹配：标签 'Nonene' 因包含 'none' 被判占位符，真实 OCR 文本被丢弃

- **位置**：`src/crop_ocr_reentry.py:37-40（_PLACEHOLDER_TOKENS）与 :144-145`
- **证据原文**：

```python
_PLACEHOLDER_TOKENS = (
    "无法辨认", ... "unknown", "n/a", "none", "null",
    "无法识别", ... "空白", "未识别",
)
...
if any(tok in clean.lower() for tok in _PLACEHOLDER_TOKENS):
    rejected["placeholder"] += 1; continue
```

- **触发条件**：OCR 行文本包含任一占位符 token 作为子串（非整行）。最小复现：_normalize_ocr_result([[ 'box', 'Nonene', 0.95]], 0.7) -> accepted=[], rejected={'placeholder':1}；'2-None'、'N/A reagent' 同样被丢。
- **影响**：化学标签可能含 None/Null/N/A 这类子串的英文名或描述，整行被当作模型占位词丢弃，导致 accepted_rows 空→no_readable_ocr_text→不生成 OCR 事实→规则无法重入，丢掉本可用的标签证据（fail-closed 方向但不是预期的 fail-closed）。
- **修法**：占位判断改为整行精确匹配（先 casefold + 压缩空白/标点），对英文简短占位词用边界正则；不要用 "none"/"null" 的裸子串。可区分“整行只有占位词”与“行内出现占位词”，后者仅在行很短或高占比时拒绝。
- **测试建议**：断言 'Nonene'、'2-Nonanol' 被接受；整行 'None'、'N/A'、'unknown'、'无法辨认' 仍被拒；中文真标签 '空白对照' 是否保留需产品决定并写成测试。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro2.py（Nonene/N/A reagent -> placeholder；乙醇 accepted）
- **信心**：确认（最小复现）　**r883**：新发现

### W3-BR-09 [P2][SECURITY] independence_note 只在同名字段间比较：credential 与 credential_ref（或 host 与 base_url）写在不同字段的同一凭据被当成独立证据

- **位置**：`src/claim_disagreement.py:201-203（_IDENTITY_AXES）与 :214-224（逐 raw_key 比较）`
- **证据原文**：

```python
_IDENTITY_AXES = (("provider", "provider"), ("host", "host"), ("base_url", "host"),
                  ("family", "family"), ("model_family", "family"),
                  ("credential", "credential"), ("credential_ref", "credential"))
...
for raw_key, axis in _IDENTITY_AXES:
    ... va = str(meta_a.get(raw_key) or "").strip().lower()
    vb = str(meta_b.get(raw_key) or "").strip().lower()
    if va and vb and va == vb: shared.append(axis); seen.add(axis)
```

- **触发条件**：两侧元数据用不同别名表达同一身份因子。最小复现：independence_note({'credential':'k1'}, {'credential_ref':'k1'}) -> {'independent': True, 'shared_factors': []}；同理一侧写 host、另一侧写 base_url 时不会比较。
- **影响**：冒名“独立第二意见”的核心结论错：同一凭据/同一主机只是换了字段名，返回 independent=True，下游若据此把分歧当独立不确定证据会高估验证强度。当前是原型 helper（生产 grep 无调用，仅测试），所以 P2；但这是安全性结论而非展示细节。注意 model_roles.assess_independence（use_model_roles=True）本身按 canonical factor 取值且缺字段 fail-closed，普通调用默认不走它。
- **修法**：按 canonical axis 聚合别名：每个 axis 从该侧所有别名原始字段收集非空值（host 用 URL host 归一化），同一 axis 任一侧交叠/相同即 shared；或默认委托 model_roles.assess_independence 并仅保留它的返回结构。不要对同名字段逐一比较。
- **测试建议**：credential vs credential_ref 同值 -> independent False 且 shared_factors 含 credential；host 'x.com' vs base_url 'https://x.com/v1' -> shared；不同值和不同别名组合 -> independent True（仅在字段齐备时）。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro4.py（cross-field credential -> independent True, shared_factors []）
- **信心**：确认（最小复现）　**r883**：新发现

### W3-BR-10 [P2][SECURITY] independence_note 对非 Mapping 或只有 provider 的稀疏元数据也返回 independent=True，违背独立性的 fail-closed

- **位置**：`src/claim_disagreement.py:225-229`
- **证据原文**：

```python
independent = bool(meta_a and meta_b) and not shared
return {"independent": independent, "shared_factors": sorted(shared),
        "note": ("divergence is uncertainty evidence" if independent else ...)}
```

- **触发条件**：independence_note('x','y') -> independent True；independence_note({'provider':'ark'},{'provider':'gemini'}) -> independent True。shared 只在两侧都是 Mapping 时计算；非 Mapping 的真值直接进入 independent=True，缺 host/family/credential 也不影响。
- **影响**：只要两个非空对象且没撞上已知共享因子，就声称分歧是“independent uncertainty evidence”；空/缺失元数据、解析失败（例如传进字符串或只解析出 provider）全被当成独立。与 model_roles.assess_independence 的“任一项缺失 -> fail-closed False”明确相反（同文件注释 also says use_model_roles delegates）。
- **修法**：非 Mapping 直接返回 independent=False 并带 invalid_metadata；按权威 assess_independence 的五项（provider,endpoint_host,model_family,credential_ref,independence_group）逐项要求两侧非空，任一缺失则 independent=False、reason 列 missing_factors。或者删除这个宽松 helper，只暴露 use_model_roles=True。
- **测试建议**：independence_note('x','y')、({},{})、({provider:'ark'},{provider:'gemini'})、两侧仅 provider+host 的输入全部 independent=False；五项齐且互异才 True（参照 tests/test_model_roles.py 用例）。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro4.py（nonmapping -> True; sparse -> True）
- **信心**：确认（最小复现）　**r883**：新发现

### W3-BR-11 [P2][BUG] pipeline_gate 用 bool(cfg['enabled'])：字符串 'false'/'0' 反被当成开启 A4 对比

- **位置**：`src/claim_disagreement.py:231-235`
- **证据原文**：

```python
def pipeline_gate(cfg: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    enabled = bool(_merge_cfg(cfg)["enabled"])
    return {"enabled": enabled, "action": "compare" if enabled else "skip", ...}
```

- **触发条件**：配置来自 JSON/环境变量/表单时 enabled 是字符串 'false'、'0'、'off'（或任意非空字符串）。最小复现：pipeline_gate({'enabled':'false'}) -> {'enabled': True, 'action':'compare'}。
- **影响**：原型边界“默认关、只有显式开启才比较”被反转为默认开；调用方如果把 'false' 写进配置，管线会开始比较 claims，产生新的不确定结果/人审噪音。当前生产无调用点，P2 但属于安全开关的典型真值陷阱。
- **修法**：像 human_triage._flag 一样只接受明确真值：enabled is True 或（str 且 strip.lower() in {'1','true','on','yes'}）；其他（包括 'false'） false。数字 1/0 也明确处理。
- **测试建议**：pipeline_gate({'enabled':'false'})、{'enabled':0}、{'enabled':'0'} 均 enabled=False/action=skip；True、'true'、'1' 才 compare。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro4.py（enabled false string -> True）
- **信心**：确认（最小复现）　**r883**：新发现

### W3-BR-12 [P2][BUG] AnalysisReport.summary().high_risk 把 rejected/simulated 的高 severity 也计入，和 UI 的 high_risk 口径矛盾

- **位置**：`src/models.py:174（summary high_risk）`
- **证据原文**：

```python
"high_risk": sum(1 for f in self.findings if f.severity == "high"),
# ui/index.html:5646 同口径却过滤：
const high = findings.filter(f => f.severity === 'high' && f.status !== 'rejected' && f.risk_type !== 'analysis_failed');
```

- **触发条件**：findings 里含 status='rejected'（复核已判误报）或 status='simulated' 的 severity='high' 记录。最小复现：AnalysisReport(findings=[rejected high, simulated high]) -> summary() = {'total':2,'effective':1,'high_risk':2}。
- **影响**：服务端/报告把已被否定的高风险条目继续计为 high_risk（app/server.py:3709 同样直接按 severity 统计），PDF _summary_counts 优先读 summary['high_risk'] 而不走它自己已写好的 rejected 过滤 fallback（report_pdf_r875.py:627-630）；首页却显示过滤后的值，形成“报告高风险数>页面”的严重误导，也破坏审计口径一致性。
- **修法**：summary 与 UI 统一：high_risk 至少排除 status in {'rejected','resolved'}（以及 analysis_failed 占位）；明确 simulated 是否单列（推荐永远不计入真实 high_risk）。同步 app/server.py:3709 的覆盖统计。
- **测试建议**：构造 confirmed high、rejected high、uncertain high、simulated high 各一，断言 summary['high_risk'] 只计 confirmed+（视产品定义的 uncertain）；再断言 PDF _summary_counts 与 UI 过滤结果一致。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro2.py（AnalysisReport high_risk=2，含 rejected+simulated）
- **信心**：确认（最小复现）　**r883**：新发现

### W3-BR-13 [P2][BUG] apply_rule_reentry 采纳规则候选时，规则候选的默认 location='unknown' 会覆盖原 finding 的具体位置

- **位置**：`src/second_opinion_facts_bridge.py:233（new.location 赋值）；对照 src/risk_rules.py:1055`
- **证据原文**：

```python
new.location = str(row.get("location") or new.location or "unknown")
# risk_rules._finding: "location": location or "unknown",
```

- **触发条件**：base finding 有具体 location（如 'shelf left'），重入 evaluator 返回权威 confirmed 规则候选且该规则没有 location（evaluate_risk 一律写 'unknown'，不是空串）。最小复现：custom evaluator 返回 location='unknown' -> applied True 后 finding.location == 'unknown'（原 'shelf left' 丢失）。
- **影响**：规则升级后把给用户看的定位改成 unknown；人工复核找不到原始位置，和 evidence_chain 中的原位置相矛盾。source_image 采用 `new.source_image or row` 保留原值，location 的优先级却相反；正常 rules 路径的 'unknown' 会真实触发，不是纯理论。
- **修法**：只在新 location 是有效非占位值时覆盖：`loc = str(row.get('location') or '').strip(); if loc and loc.lower() not in {'unknown','未知',''}: new.location = loc`；否则保留 base.location。证据链已带原 item.location，也可用它回填。同步为升级逻辑补 location 断言。
- **测试建议**：base.location='台面左侧'、候选 location 分别为 '' / 'unknown' / 'unknown area' / '右侧柜'：前三者保留 base，最后一项覆盖成 '右侧柜'；断言 audit/after 的 location 与 finding 一致。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro2.py（bridge location -> 'unknown'，原 'shelf left' 丢失）
- **信心**：确认（最小复现）　**r883**：新发现

### W3-BR-14 [P2][BUG] storage_sidecar._bbox_number 对超大整数调用 math.isfinite 抛 OverflowError，不是 SidecarError，evaluate_storage_shadow 直崩

- **位置**：`src/storage_sidecar.py:57-61（_bbox_number）`
- **证据原文**：

```python
def _bbox_number(value: Any) -> Union[int, float]:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise SidecarError("zone.bbox_xyxy must contain only finite numbers")
    rounded = round(float(value), 6)
    return int(rounded) if rounded.is_integer() else rounded
```

- **触发条件**：sidecar 的 zone.bbox_xyxy 里出现 JSON 可解析的超大整数（如 10**400，或浮点溢出前的 309 位整数）。最小复现：_bbox_number(10**400) -> OverflowError: int too large to convert to float。
- **影响**：load_sidecar/observation_to_fact 承诺“任何错误整文件拒绝”并抛 SidecarError；evaluate_storage_shadow 只 except SidecarError（reagent_storage_rules.py:149）。畸形/恶意 sidecar 会逃出这个 except，shadow 评估直接 500/崩溃，而不是被记为 sidecar_valid=False。本地文件输入，P2。
- **修法**：_bbox_number 先做范围判断：int 用 bit_length 上限（如 abs(value) > 2**53）直接 SidecarError；或包 try/except (OverflowError, ValueError) 转为 SidecarError。对 float 仍先 isfinite。要保留 6 位小数归一化后的边界校验语义。
- **测试建议**：构造 observations 含 bbox=[0,0,10**400,10] 的最小 sidecar JSON，调用 load_sidecar 与 observation_to_fact 都应抛 SidecarError（消息含 finite numbers）；evaluate_storage_shadow 返回 sidecar_valid=False 而非异常。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro.py（_bbox_number(10**400): OverflowError）
- **信心**：确认（最小复现）　**r883**：新发现

### W3-BR-15 [P2][BUG] storage_sidecar.load_sidecar 没捕获 UnicodeDecodeError：非 UTF-8 的坏 sidecar 逃出 SidecarError 契约

- **位置**：`src/storage_sidecar.py:211-214（load_sidecar 读文件）`
- **证据原文**：

```python
try:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
except (OSError, json.JSONDecodeError) as exc:
    raise SidecarError(f"cannot read sidecar: {exc}") from exc
```

- **触发条件**：sidecar 文件存在但含非 UTF-8 字节（截断/二进制/GBK 写入）。最小复现：文件内容 b'\xff\xfe\x00'，load_sidecar(...) 抛 UnicodeDecodeError，isinstance(e, SidecarError) 为 False。
- **影响**：公开 API 的文档承诺“任何错误整文件拒绝”并有 SidecarError 类型；调用方按 SidecarError 捕获时会漏掉 UnicodeDecodeError 导致崩溃。目前 evaluate_storage_shadow 走 observation_to_fact 不读文件，所以影响限于 load_sidecar 调用方（P2）。
- **修法**：except 中加入 UnicodeDecodeError（UnicodeError 是 ValueError 子类，不是 JSONDecodeError）；也可用 errors='strict' 并在包装消息中注明编码错误，不要吞成空 observations。
- **测试建议**：写 0xff/0xfe 的坏 UTF-8 临时 sidecar，assert pytest.raises(SidecarError)；合法空 observations 文件仍正常返回 []。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro.py（load_sidecar invalid utf8: UnicodeDecodeError, is SidecarError False）
- **信心**：确认（最小复现）　**r883**：新发现

### W3-BR-16 [P2][DESIGN] needs_human_review 被无条件计数为 hit，绕过 trigger_policy 先烧一次 Tier2 再进 Tier3；doc 说 Tier2 仅命中 trigger 口径

- **位置**：`src/selective_escalation.py:127-149（rc 追加 needs_human_review、hits += 1）与 :148-164`
- **证据原文**：

```python
rc = [c for c in finding_reasons(f, cfg) if c in allow]
if bool(_g(f, "needs_human_review", False)):
    rc.append("needs_human_review")
hits += 1 if rc else 0
...
want_tier2 = hits > 0 and "tier2" not in reused
...
tiers += (["tier2"] if want_tier2 else []) + (["tier3"] if human else [])
```

- **触发条件**：trigger_policy='A'（仅 uncertain_status）且 finding 为 confirmed/high/confidence 0.95、needs_human_review=True（无 uncertain/conflict/boundary 等 code）。rc=['needs_human_review']，hits=1 -> want_tier2=True -> tiers=['tier0','tier2','tier3']，escalation_calls=1。tests/test_selective_escalation.py:118-121 当前断言正是 tier2+tier3（修时要同步改测试）。
- **影响**：已经标记“必须人审”的条目还要先花一次贵模型 Tier2；既烧 budget_calls 又占 max_escalation_rate 配额（run_cascade 按 'tier2' in tiers 计 esc_used），会把真正需要 Tier2 的其它样本挤成 abstain/人审。与模块头“Tier2 … 仅命中 trigger 口径：uncertain / 高风险低置信 / 证据边界 / Agent 冲突 / 低置信”不一致，属于反直觉路由而非崩溃。
- **修法**：把 needs_human_review 只用于 human=True / target_tier='tier3'，不要 append 到 rc 后计入 hits；或维护单独 human_hits，不进入 want_tier2 计算。tiers 仅当 coded hits>0 才加 tier2。同步调整 test_needs_human_review_flag_routes_to_tier3 为 ['tier0','tier3']（可另加“同时 uncertain 时才 tier2”的用例）。
- **测试建议**：policy A + confirmed 0.95 needs_human_review=True -> tiers ['tier0','tier3']、escalation_calls 0、est_calls 0；同上但 status=uncertain -> 保留 tier2+tier3（若策略允许）。再断言 run_cascade 的 esc_used 不因纯人审增长。
- **复现**：D:\XHHinfo\tmp\w3_bridge_repro3.py（selective_escalation 段：policy A 结果）
- **信心**：确认（现有单测已固化当前行为）　**r883**：新发现（设计与文档口径不一致；现有测试固化）

## 3. 验证、去重与边界

- **基线**：只读运行 11 个直接相关测试文件（`test_claim_disagreement.py`、`test_continuous_learning.py`、`test_continuous_learning_integration.py`、`test_crop_ocr_reentry.py`、`test_focused_review.py`、`test_heat_activity_state.py`、`test_human_triage.py`、`test_reagent_storage_rules.py`、`test_second_opinion_facts_bridge.py`、`test_selective_escalation.py`、`test_storage_sidecar.py`）：**280 passed in 3.23s**（修前基线；本轮未改任何源码/tests）。另对 `tests/test_selective_escalation.py`、`tests/test_claim_disagreement.py` 单独跑 41 passed。
- **最小复现**（只读临时脚本，均在 `D:\XHHinfo\tmp`，未改项目数据）：
  - `w3_bridge_repro.py`：W3-BR-01/02/03/04/14/15 + 额外（RGBA、非法 UTF-8）。
  - `w3_bridge_repro2.py`：W3-BR-07/08/12/13，以及 Ultralytics 第三方行为验证。
  - `w3_bridge_repro3.py`：W3-BR-05/16。
  - `w3_bridge_repro4.py`：W3-BR-06/09/10/11。
- **r883 关系**：`r883 P3-10` 的 `continuous_learning.py:130-132` 固定 `.tmp` 名 + 无锁读写仍存在；但它已被 `code_audit_r896_server3`（R896-S3-05）与 `code_audit_r896_fusion`（BF-04）覆盖并在本案之外复现，**本轮不重复列为新 finding，也不计入统计**。其余 10 个文件未被 r883 点名。
- **已由其它波次读过/提过**：`code_audit_r896_evidence` 读过 `second_opinion_facts_bridge.py` 全文与 `claim_disagreement.py:150-199`，但未列 W3-BR-09/10/11/13 的问题；`code_audit_r896_agents` 提过 `tools.py:92` 缓存键（A-07），不是本案 W3-BR-04/05；`code_audit_r896_review` 只读 `heat_activity_state.py:104-204`，未编号本案问题。
- **未覆盖/限制**：
  - 11 个目标文件的行号 1–末尾均已读，无未读行；结论只针对这些文件，其他文件只按调用关系读取必要片段（pipeline.py:310-354,500-528、toolkit.py:124-158,187-225、fact_candidate_gateway.py:190-299、autonomous_risk_orchestrator.py:745-814、risk_rules.py:588-608,1035-1062,1685-1744、reagent_storage_rules.py:110-165、report_pdf_r875.py:615-644、ultralytics/data/utils.py:786-807 等）和 grep 调用点，不是全仓逐行。
  - 未逐行读全部 tests/scripts/ui/app/server；未启动服务、未运行真实 LLM、未联网；未验证运营数据上的实际频率（严重度按代码路径与最小复现评估）。
  - `human_triage.py`、`heat_activity_state.py` 逐行读完（1–239、1–204），未发现达到报告门槛的新 bug，不凑数；`focused_review.py` 的 ppe 分支在 `:222-224` 被有意 discard（缺结构化 ppe_check），是按注释的已知边界，未报。

## 4. 已读行号范围（完全覆盖）

| 文件 | 已读行号 | 覆盖行数 | 本次登记 |
| --- | --- | ---: | --- |
| `src/focused_review.py` | 1–338 | 338 | W3-BR-06 |
| `src/continuous_learning.py` | 1–312 | 312 | W3-BR-01、W3-BR-02、W3-BR-03 |
| `src/storage_sidecar.py` | 1–309 | 309 | W3-BR-14、W3-BR-15 |
| `src/tools.py` | 1–286 | 286 | W3-BR-04、W3-BR-05 |
| `src/crop_ocr_reentry.py` | 1–282 | 282 | W3-BR-07、W3-BR-08 |
| `src/second_opinion_facts_bridge.py` | 1–259 | 259 | W3-BR-13 |
| `src/selective_escalation.py` | 1–248 | 248 | W3-BR-16 |
| `src/human_triage.py` | 1–239 | 239 | 0 条（无门槛以上新发现） |
| `src/claim_disagreement.py` | 1–235 | 235 | W3-BR-09、W3-BR-10、W3-BR-11 |
| `src/models.py` | 1–214 | 214 | W3-BR-12 |
| `src/heat_activity_state.py` | 1–204 | 204 | 0 条（无门槛以上新发现） |
| **合计** | — | **2926** | **16 条** |

未覆盖：0 行。未改文件：除本报告 md/json 外无项目文件改动；临时脚本仅位于 `D:\XHHinfo\tmp`。

## 5. 建议修复顺序（给 lead）

1. W3-BR-01：改 `data.yaml`，补跨 cwd 的 Ultralytics 回归（P1，单点小改，最高收益）。
2. W3-BR-02/03：导出事务化与 legacy correction_id 回填，避免连续学习数据不可重试/错批。
3. W3-BR-04/07/08：裁剪/OCR 输入路径的 RGBA 与 bbox/schema 兼容，改善局部复核体验。
4. W3-BR-09/10/11：独立性判断与开关的 fail-closed 修复；W3-BR-12 高风险统计口径统一。
5. W3-BR-13/14/15：location 保留与 sidecar 异常边界；W3-BR-06/16 作为人审队列/路由噪音的 P2 设计项。

