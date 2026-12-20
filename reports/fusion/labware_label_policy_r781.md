# 实验器皿无标签人道豁免政策 r781

- 用户原话：实验中的试管不贴标签很正常；锥形瓶、烧杯等不会贴标签；“裁决可加入人道想法”。
- 规则：
  - 实验进行中的玻璃器皿（锥形瓶/烧杯/试管/小瓶/圆底烧瓶/量筒等）无标签 → **正常/豁免，不算 reagent_management**。
  - 试剂储存瓶/柜存/货架库存：missing/illegible + clearly_visible → 可算 reagent label risk；readable→无问题；看不清→人审。
  - wash bottle/储液瓶/仪器瓶/FPLC/HPLC瓶/带塞瓶/废液瓶/unknown → 人审（人道默认不自动flag）。
- 实现：`config/labware_label_policy_r781.json` + `src/labware_label_policy.py`（classify_labware / apply_labware_policy_to_claim，纯函数）；`tests/test_labware_label_policy.py` 33 passed。**仅落policy+标签审计；server后处理尚未接此规则（待审）**。
- 对已有金标审计（holdout r777 reagent20）：
  - 豁免→no（2）：risk_052（小瓶蓝液未盖无标，partial→no）、risk_068（小瓶黄液未盖、前有已标Sodium ethoxide，yes→no）。
  - 待重审 gold不变（8）：risk_044、risk_049、commons_092、commons_323、commons_345、commons_357、commons_317、commons_321（混合/in-use储液瓶/仪器瓶）。
  - 储存瓶/柜存缺标保留（10）：risk_057、commons_245、commons_108、commons_311、commons_326、commons_324、commons_335、commons_141、commons_353、commons_293。
- 影响：holdout r781 reagent 20→18；reagent yes3→2、partial17→16；blind_v2 reagent标签暂未改，标记待审；并非所有旧reagent标签都按新口径重审完。
- 边界：Lead按证据分类；review_needed需人审；非独立/非验收。
