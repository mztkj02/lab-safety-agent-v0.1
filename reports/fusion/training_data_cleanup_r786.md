# 旧训练集清理 r786（用户授权）

## 删除（共722.9MB，绝对路径验证后Remove-Item）
- `data/chemeq25` 422.6MB/9202文件：原始v3/v5 zip+extracted，重复
- `data/chemeq25_clean` 138.6MB/9037：旧clean，已被v3_clean替代
- `data/chemeq25_v3_clean_test_nodup` 11.4MB/794：子集重复
- `data/augmentation_candidates` 80.6MB/1042：旧弱类增强候选
- `data/targeted_candidates` 69.7MB/1260：旧弱/无标targeted候选池

## 保留
- **`data/chemeq25_v3_clean` 139.4MB**：唯一旧辅助预训练集（25类器皿，弱/旧标签）；只能预训练/辅助，不能当GT/独立test；新pilot上旧模型.03–.16，不抱希望。
- gold/holdout/expansion资产全部保留。
- `synthetic_risk_round2`（合成演示，非gold，git tracked）保留。
- `commons_lab_candidates` 341张未标开放池保留，可作VLM初筛池。
- 旧权重保留（旧测试/src引用；不用于验收）；若确定弃用小模型快路可再删并改测试。

## 检查
- 在src/tests/scripts/app/ui/config/docs中搜引用：被删路径只在旧scripts出现，无tests引用。
- 删前确认绝对路径与大小，删后全部exists=False；chemeq25_v3_clean仍在。
