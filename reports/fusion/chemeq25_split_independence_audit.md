# ChemEq25 独立 test 划分独立性审计（round691，只读 manifest/目录）

- 日期：2026-12-19 07:45；对象 `reports/chemeq25_v3/manifest.json` + `data/chemeq25_v3_clean/*`；**不碰 blind_v1/v2、不训练、不调参**。
- 目的：配合 round683 的独立复算（mAP@50 0.98585），核对“clean independent test”是否有明显的划分泄漏/数量不符。

## 结果

- manifest `source=ChemEq25 v3`；images **4517**，SHA256 **4517个唯一**，重复组 **0**；**跨split（train/valid/test）精确重复组 = 0**。
- split计数：**train 3179 / valid 893 / test 445**，与 `data/chemeq25_v3_clean/{train,valid,test}` 目录实际 images & labels 文件数一致（3179/3179、893/893、445/445）；errors=[]。
- test split 标注实例（manifest annotations求和）**690**；nodup test目录实际 **396** 张。
- 旧报告 `chemeq25_v3/SUMMARY.md` 说 dHash≤5近重复 49/445 test图（对train/val），排除后396图 mAP@50 0.9863；本夜 round683 独立复算 nodup396得 **0.98625**（P .9491/R .9621），与旧报告一致 → 指标不是由精确或（据旧报告）近重复解释。

## 边界

- 本审计只验证**精确SHA跨split重复=0**与文件/标注数量一致；近重复 dHash计算沿用旧报告（未重算 dHash）；不审计标注正确性/类别定义，也不证明90类总体/端到端风险/证据链达标。
- 结论：**ChemEq25 25类检测子目标的“独立test mAP@50 0.9859”证据在划分独立性与可复算性上成立；仍只是子目标，整体 NO-GO。**

## 复现命令（只读）

```powershell
python -c "import json,collections; d=json.load(open('reports/chemeq25_v3/manifest.json',encoding='utf-8')); ..."
Get-ChildItem data/chemeq25_v3_clean/test/images | Measure-Object
```


## 追加（round692）：dHash近重复独立复算与 nodup目录一致性

- 按 tracked `scripts/audit_chemeq25_near_duplicates.py` 同算法（PIL LANCZOS灰度17×16水平梯度位；对train+valid全量算Hamming，脚本 `scripts/chemeq25_dhash_recheck.py`，结果 `reports/fusion/chemeq25_dhash_recheck.json`；不覆盖旧审计）：**test 445张**中 min dHash ≤2=12、≤5=**49**、≤8=86、≤16=162；**排除≤5后保留396张；396个文件名集合与 `data/chemeq25_v3_clean_test_nodup/images` 目录完全相等（nodup_equals_keep_gt5=true）**。
- 与旧 `reports/chemeq25_v3/near_duplicate_audit.json` 计数一致（{2:12,5:49,8:86,16:162}；旧test_images445/examples49）；耗时约7-9s。
- 结合 round683 nodup396独立复算 mAP@50 **0.98625**、round691 跨split精确重复0/目录3179-893-445一致 → **ChemEq25 25类检测子目标的“独立test + 近重复排除后仍高”证据链完整（manifest+精确SHA+dHash+独立复算）**；仍只是子目标，不是90类总体/端到端验收，整体NO-GO。
