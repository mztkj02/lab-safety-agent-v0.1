# v2 标签改判核查（4 张 normal → ppe_missing）

> 来源：`data/web_labels_test_v2.csv`、`data/web_labels_test.csv`、`D:/XHHinfo/tmp/ppe_zoom/verdicts.json` 与对应原图/头部裁剪。本文只披露冲突，不修改任何标签。

| 样本 | v1 | v2 | 原图/头部裁剪核查 | 结论 |
| --- | --- | --- | --- | --- |
| [14829613](<../../data/web_raw/14829613.jpg>) | normal；证据“超净工作台内戴手套操作，防护服齐全” | ppe_missing；note“有人员未佩戴护目镜” | [ppe_zoom 裁剪](<D:/XHHinfo/tmp/ppe_zoom/web_14829613_p0.jpg>) 主要显示戴手套的手部/试剂瓶，未清晰显示完整面部；verdict 却记 `goggles=false`。 | **冲突**：不能把该裁剪当作“可见面部未戴护目镜”的可靠证据。 |
| [4031319](<../../data/web_raw/4031319.jpg>) | normal；证据“多人同时操作，白大褂与手套齐全” | ppe_missing；note“有人员未佩戴护目镜” | 原图左侧人员戴安全护目镜；[右侧人员裁剪](<D:/XHHinfo/tmp/ppe_zoom/web_4031319_p1.jpg>) 可见透明防护眼镜，verdict 却记 `goggles=false`。 | **冲突**：安全眼镜被裁剪复核误判为未防护。 |
| [7230876](<../../data/web_raw/7230876.jpg>) | normal；证据“两名人员穿防护服并佩戴面罩，防护完整” | ppe_missing；note“有人员未佩戴护目镜” | 原图两人均戴透明防护眼镜；[右侧人员裁剪](<D:/XHHinfo/tmp/ppe_zoom/web_7230876_p1.jpg>) 仍可见防护眼镜，verdict 却记 `goggles=false`。 | **冲突**：v2 改判与可见眼部防护相反。 |
| [8531365](<../../data/web_raw/8531365.jpg>) | normal；证据“实验员在白大褂状态下于台前记录数据” | ppe_missing；note“有人员未佩戴护目镜” | [头部裁剪](<D:/XHHinfo/tmp/ppe_zoom/web_8531365_p0.jpg>) 清晰显示面部未戴护目镜；verdict `goggles=false` 与图像一致。 | **改判有图像支持，但 v2 的 severity 仍为 normal、evidence 未同步**，需人工确认口径。 |

## 影响

- v1 共 18 个风险条件；v2 改为 22 个。条件漏报率 `<10%` 在 v2 下意味着最多 2 个 FN。
- 现有两次全量报告按 v1 复算为 33.3% / 44.4%；按 v2 复算为 45.5% / 50.0%。
- 因为 3/4 张改判存在图像或 ppe_zoom 证据冲突，最终报告必须同时给出 v1/v2 指标，不能把 v2 的改判当作无争议真值。
