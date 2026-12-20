# lab-yolo 178GB 旧训练集清理 r786（用户授权“小心别误删”）

- 路径：`D:\XHHinfo\datasets\lab-yolo`；清理前178.04GB（逻辑）→ 删除目录逻辑合计161.35GB；**D盘实际空闲 53.5→172.6GB，实际释放约119.1GB**（旧unified很多硬链接共享块）；保留约16.8GB。
- 引用检查：src/tests/app/ui/config **零引用**；只有旧scripts引用；无junction。
- 删除：unified_v4_clean_aug236 39.3GB、v6_targeted_ds_review 29.4GB、v5_targeted_pseudo 29.3GB、runs 20.2GB、unified_v4_clean 12.5GB、v2/v3/v7–v12旧版本、rfdetr_ab、旧expert eval等共23个目录（详见json）。
- 保留：`raw`9.67GB原始源数据、`unified_v13_clean_weak2`2.69GB、`unified_v12_clean_lowap`2.69GB、`external`0.36GB、`weights`0.33GB、`glassware_expert_v2`0.625GB、`bottle_expert_v1`0.06GB、notes/scripts、顶层预训练yolo权重。
- 用途边界：只当可选辅助预训练/源数据；旧标签弱，不是GT/独立test；旧模型在用户确认pilot上.03–.16，不抱指望。
- 加上仓库内清理的722.9MB，本轮**实际释放约119.8GB**（逻辑删除~162.1GB）。
