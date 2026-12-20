# holdout r777 预注册评分协议 r779

- 数据：`data/real_ehs_independent_holdout_r777`（53条；25阳性=yes5/partial20；28 no；42 AI共识+11用户裁决；非人工双标、内部研究）。
- manifest SHA256：`283c59d854bb03c4cb7109de3cc5b3cc00f33d59cad3d87ef598820e2cf41959`；评分脚本 `scripts/evaluate_holdout_r777.py` SHA256：`62c0b092882d25417db7a5ad645c14a37adcd5cf051af71ba96fbaf89cbed050`。
- 预测输入CSV列：`sample_id, predicted_risk_types, auto_decision_allowed, prediction_status, notes`；模板 `predictions_template.csv`（空，未填任何预测）。
  - predicted_risk_types：分号分隔core7类型；空=无风险；`ABSTAIN`=弃权/人审；auto_decision_allowed=false 也强制按abstain处理。
- **指标定义（先定后看）**：
  - per-type：gold阳性类型集合（yes/partial）；tp=双方都有；fn=gold有pred无；fp=pred有gold无；报告broad recall/precision；support<5标`insufficient_support`（spill1/packaging2/heat3→仅探索）。
  - 端到端conservative miss：25个gold阳性中，abstain或预测类型与gold类型无交集=漏报；primary。另报auto-only miss（剔abstain）。
  - gap guard：food_or_drink/container_bulging若被自动预测(auto=true非abstain)→violation；必须abstain/人审；不计入验收。
  - mAP@50 **不在此评分器计算**（holdout无bbox标签）。
- **纪律**：holdout不用于训练/调参；任何模型在r777上跑之前先冻结本协议+脚本hash；不得用partial/小样本宣称单类recall；不得用AI共识/用户裁决冒充人工双标或验收。
- 当前状态：**尚无任何模型预测/盲测结果**；只有标签/支持度；整体NO-GO。


## r781 update (2026-12-20 18:50)
- **holdout r781=61 supersedes r777**（53+8 heat8 no；其中risk_052/risk_068按器皿无标签policy改no）。
- 用同一评分器：`python scripts/evaluate_holdout_r781.py`不存在——直接 `python scripts/evaluate_holdout_r777.py --predictions <csv> --manifest data/real_ehs_independent_holdout_r781/manifest.json`（指标定义不变；脚本默认manifest仍指r777以保留回归fixture）。
- r781支持度：**23阳性（yes4/partial19）+38 no**；类型：**热源3、试剂18、spill1、packaging2**（另1 partial无类型）；food/bulging=0→abstain。
- 空模板：`data/real_ehs_independent_holdout_r781/predictions_template.csv`。
