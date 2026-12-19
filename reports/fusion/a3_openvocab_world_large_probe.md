# YOLO-World v2 medium/large 开放词表 43图 post-hoc扩试（Lead本地跑，零API）

- 说明：post-hoc后续试验；prompt sets由s-model诊断后选定，**非预注册/非验收**；conf0.25/imgsz640/CPU/跨类IoU0.5 NMS；43数值图（37容器/43热源；7≈）；不碰blind/默认/训练。

## m:lab_terms — **NO-GO**
- 容器 TP71/FP6/FN170 GT241 → P0.9221 **R29.46%** F1 0.4465；anyhit 18/26；零GT 0图/0框
- 热源 TP0/FN10 GT10 → R0.00% anyhit 0/8
- 桶：0-0 n/a；1-3 10/26=38.46%；4-10 17/56=30.36%；11-+ 44/159=27.67%
- raw：{"storage bottle": 35, "bottle": 84}

## m:broad_bottle — **NO-GO**
- 容器 TP64/FP4/FN177 GT241 → P0.9412 **R26.56%** F1 0.4142；anyhit 18/26；零GT 0图/0框
- 热源 TP1/FN9 GT10 → R10.00% anyhit 1/8
- 桶：0-0 n/a；1-3 11/26=42.31%；4-10 16/56=28.57%；11-+ 37/159=23.27%
- raw：{"bottle": 93, "hot plate": 1, "flask": 1}

## l:lab_terms — **NO-GO**
- 容器 TP85/FP4/FN156 GT241 → P0.9551 **R35.27%** F1 0.5152；anyhit 22/26；零GT 0图/0框
- 热源 TP1/FN9 GT10 → R10.00% anyhit 1/8
- 桶：0-0 n/a；1-3 12/26=46.15%；4-10 22/56=39.29%；11-+ 51/159=32.08%
- raw：{"storage bottle": 47, "bottle": 86, "hot plate": 1}

## l:broad_bottle — **NO-GO**
- 容器 TP72/FP1/FN169 GT241 → P0.9863 **R29.88%** F1 0.4586；anyhit 18/26；零GT 0图/0框
- 热源 TP1/FN9 GT10 → R10.00% anyhit 1/8
- 桶：0-0 n/a；1-3 11/26=42.31%；4-10 17/56=30.36%；11-+ 44/159=27.67%
- raw：{"bottle": 97, "hot plate": 1}

- 边界：dev标签选prompt的post-hoc；n43非盲单标；场景计数粗评非bbox mAP；即使GO也只开下一轮独立验证，不直接改默认/不宣称收益。

## Post-hoc联合诊断（无跨模型框去重；不替换NO-GO）

```json
{
  "note": "post-hoc union of COCO proxy + lab_items + YW large model per-image preds; no cross-model bbox dedupe (lab/COCO boxes not saved here), optimistic=sum capped at gt, conservative=max. Not acceptance.",
  "summary": {
    "l:lab_terms": {
      "optimistic_tp": 140,
      "conservative_tp": 99,
      "gt": 241,
      "optimistic_recall": 0.5809,
      "conservative_recall": 0.4108,
      "anyhit_conservative_images": 22
    },
    "m:lab_terms": {
      "optimistic_tp": 129,
      "conservative_tp": 93,
      "gt": 241,
      "optimistic_recall": 0.5353,
      "conservative_recall": 0.3859,
      "anyhit_conservative_images": 19
    },
    "l:broad_bottle": {
      "optimistic_tp": 132,
      "conservative_tp": 94,
      "gt": 241,
      "optimistic_recall": 0.5477,
      "conservative_recall": 0.39,
      "anyhit_conservative_images": 20
    }
  }
}
```
