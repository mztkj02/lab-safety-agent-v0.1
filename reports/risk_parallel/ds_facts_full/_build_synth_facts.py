# -*- coding: utf-8 -*-
"""Build ds_facts_full/synth/*.json (18 new reads; 7 carried over from ds_facts).

All observations come from read_image on each original 907x1280 image.
No detector boxes and no GLM/VLM text are consumed here.
"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent / "synth"
OUT.mkdir(parents=True, exist_ok=True)

COPIED = [
    "synth_flammable_near_heat_02",
    "synth_flammable_near_heat_03",
    "synth_flammable_near_heat_04",
    "synth_food_or_drink_05",
    "synth_ppe_missing_03",
    "synth_reagent_management_02",
    "synth_spill_or_obstruction_02",
]
for sid in COPIED:
    prior = json.loads((ROOT / "reports" / "risk_parallel" / "ds_facts" / f"{sid}.json").read_text(encoding="utf-8"))
    prior.setdefault("source_image", prior.get("image", f"data/synth/{sid}.jpg"))
    (OUT / f"{sid}.json").write_text(json.dumps(prior, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

# In the old ds_facts copy the three obstruction rows had separate observation ids
# (obs_cardboard_boxes / obs_plastic_crates / obs_trolley). Point those rows at the
# already existing physical-object item ids so every observation has its object in items.
_spill2 = json.loads((OUT / "synth_spill_or_obstruction_02.json").read_text(encoding="utf-8"))
_spill2_map = {
    "obs_cardboard_boxes": "cardboard_pile",
    "obs_plastic_crates": "beige_crates",
    "obs_trolley": "trolley",
}
for _obs in _spill2["obstructions"]:
    _obs["id"] = _spill2_map.get(_obs["id"], _obs["id"])
(OUT / "synth_spill_or_obstruction_02.json").write_text(
    json.dumps(_spill2, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)

# Same rule as the new batch: no ruler => never claim a centimetre distance or
# distance_verified=true. The old food_05 relation had touching=true and wrote
# distance_cm=0 / distance_verified=true; keep the visible contact facts
# (touching/directly_adjacent=true) but stop asserting a measured distance.
_food5 = json.loads((OUT / "synth_food_or_drink_05.json").read_text(encoding="utf-8"))
for _rel in _food5["relations"]:
    _rel["distance_cm"] = None
    _rel["distance_verified"] = False
(OUT / "synth_food_or_drink_05.json").write_text(
    json.dumps(_food5, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)

ANNOTATION_SOURCE = (
    "ds_risk_facts_full/synth (direct read_image by DeepSeek ds-full-synth; "
    "manual normalized bboxes only where present; no detector boxes, no GLM text reused)"
)


def emit(sid, scene_zone, scene_description, items, relations=None, ppe_checks=None,
         reagent_checks=None, spills=None, obstructions=None, zones=None):
    data = {
        "sample_id": sid,
        "image": f"data/synth/{sid}.jpg",
        "source_image": f"data/synth/{sid}.jpg",
        "image_size_wh": [907, 1280],
        "annotation_source": ANNOTATION_SOURCE,
        "scene_zone": scene_zone,
        "zones": zones or {},
        "scene_description": scene_description,
        "items": items,
        "extra_items": [],
        "relations": relations or [],
        "ppe_checks": ppe_checks or [],
        "reagent_checks": reagent_checks or [],
        "spills": spills or [],
        "obstructions": obstructions or [],
    }
    (OUT / f"{sid}.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def it(id, name, kind, category, location, confidence, evidence, **kw):
    d = {
        "id": id,
        "name": name,
        "kind": kind,
        "category": category,
        "location": location,
        "confidence": confidence,
        "source": "structured_fact",
    }
    d.update(kw)
    d["evidence"] = evidence
    return d


def ppe(person_id, location, confidence, evidence, **kw):
    d = {
        "person_id": person_id,
        "location": location,
        "visible": True,
        "face_visible": True,
        "hands_visible": True,
        "body_visible": True,
        "goggles": False,
        "gloves": False,
        "coat": False,
        "task_type": "unknown",
        "chemical_handling": False,
        "confidence": confidence,
        "check_type": "ppe",
        "source": "ppe_precheck",
    }
    d.update(kw)
    d["evidence"] = evidence
    return d


# ---------------------------------------------------------------------------
# synth_confuse_04 -- dry tile floor: ceiling-light reflection + window shadow only
# ---------------------------------------------------------------------------
emit(
    "synth_confuse_04",
    "wet_lab",
    "俯拍的实验室亮面米色瓷砖地面：上方是一大片很亮的长条顶灯反光，中央到左下是一道斜向深色窗框状阴影及其中的透光格。横竖砖缝连续可辨、砖面干燥，除镜面反光与阴影外没有液体滩，也没有容器或实验器具入镜。",
    [
        it("floor_tiles", "米色抛光瓷砖地面", "floor", "地面", "全画面", 0.97,
           "米色大块抛光瓷砖铺成的地面，砖缝横竖连续清晰，砖面有细小斑点和少量灰尘，未见裂纹或破损。",
           bbox_norm_xyxy=[0.0, 0.0, 1.0, 1.0]),
        it("overhead_light_reflection", "瓷砖表面的长条顶灯强反光", "light_reflection", "地面反光",
           "画面上部", 0.95,
           "画面上部的长条白色高亮区边缘发虚，形状与顶灯位置对应，是抛光砖面的镜面反光；没有液体边界、厚度、液滴或飞溅。",
           liquid_visible=False, bounded=False, reflection_only=True, appearance="reflection",
           bbox_norm_xyxy=[0.06, 0.13, 0.84, 0.24]),
        it("window_shadow", "斜向窗框/窗格投影", "shadow", "阴影", "画面中央至左下", 0.95,
           "一道斜向的深色框架状阴影落在砖面上，阴影内部有数个矩形透光格，与窗框投影一致；不是液体的边界。",
           bbox_norm_xyxy=[0.0, 0.44, 0.67, 1.0]),
    ],
)


# ---------------------------------------------------------------------------
# synth_confuse_07 -- correctly worn goggles; bare hands (gloves=false)
# ---------------------------------------------------------------------------
emit(
    "synth_confuse_07",
    "wet_lab",
    "实验台前近景：一名黑发女性身穿白色长袖实验服，规范佩戴黑色宽框防护护目镜，黑色弹性头带从头部后方绕过、镜片覆盖双眼；她双手未戴手套，右手持一支透明移液管状器皿，正伸向台面右下盛有透明液体的玻璃皿。背景有玻璃烧杯、蓝盖瓶和白色塑料桶。",
    [
        it("safety_goggles", "黑色宽框防护护目镜（黑色头带绕头）", "ppe", "防护用品", "人物面部", 0.98,
           "黑色镜框包覆双眼，透明镜片后双眼可见；黑色弹性带从头部后方环绕并压在头发外侧，属规范佩戴。",
           bbox_norm_xyxy=[0.30, 0.24, 0.81, 0.44]),
        it("lab_coat", "白色长袖实验服", "ppe", "防护用品", "人物身上", 0.97,
           "白色翻领长袖实验服，覆盖肩、躯干和手臂；袖口到达手腕附近。"),
        it("transfer_pipette", "透明移液管（右手握持操作）", "pipette", "实验工具", "画面右侧，人物右手中", 0.93,
           "一支细长透明管状移液器皿被右手握住，斜向下伸向玻璃皿方向，管身上有细小刻度状痕迹。"),
        it("glass_dish_clear_liquid", "玻璃培养皿/圆皿（内有少量透明液体）", "glassware", "玻璃与塑料器皿",
           "画面右下角", 0.93,
           "圆形透明浅玻璃皿内可见一层透明液体，右手所持移液管尖端位于皿的上方/其中。",
           material="glass"),
        it("background_beaker", "背景玻璃烧杯（带刻度）", "glassware", "玻璃与塑料器皿", "画面左上背景台面", 0.84,
           "画面左上背景虚焦处有一只带刻度的透明玻璃烧杯，内有少量无色液体。", material="glass"),
        it("background_blue_cap_bottle", "蓝盖玻璃瓶（背景）", "bottle", "其他器皿", "人物头发后方背景", 0.8,
           "虚焦背景中的一只带蓝色瓶盖的玻璃瓶，标签内容无法辨认，不据此判断化学身份或试剂状态。"),
        it("background_white_jug", "白色半透明带提手塑料桶（背景）", "bottle", "其他器皿", "画面右上背景", 0.82,
           "虚焦背景中的白色带提手大塑料桶，白色盖，标签及内容物不可辨；不作试剂瓶预检查。"),
    ],
    ppe_checks=[
        ppe("person_1", "画面中央，实验台前", 0.95,
            "一名黑发女性身穿白色实验服，佩戴黑色宽框护目镜；黑色弹性头带从头部后方绕过，镜片覆盖双眼，面部清楚可见。双手裸露、手指和手腕无手套；右手持透明移液管在下方玻璃皿上方操作。",
            goggles=True, gloves=False, coat=True, task_type="chemical_handling", chemical_handling=True,
            face_visible=True, hands_visible=True, body_visible=True),
    ],
)


# ---------------------------------------------------------------------------
# synth_confuse_08 -- covered beaker; readable front-facing reagent label; clean spatula
# ---------------------------------------------------------------------------
emit(
    "synth_confuse_08",
    "wet_lab",
    "实验台面近景：透明玻璃烧杯内盛无色透明液体，杯口盖着一块圆形凹面玻璃表面皿/玻璃盖；烧杯后方是一只蓝色螺纹盖的透明玻璃试剂瓶，印刷标签正面朝前，可辨“3-1-0 / 0.1M / 10.0”；右侧台面上放着白色塑料药匙。烧杯已盖好，瓶盖拧紧，标签完好。",
    [
        it("beaker_covered", "透明玻璃烧杯（内盛无色透明液体，已盖玻璃皿）", "glassware", "玻璃与塑料器皿",
           "画面前景中央", 0.95,
           "透明圆筒形玻璃烧杯内约半杯无色透明液体，杯口由一块圆形凹面玻璃表面皿/盖盖住，未见敞露液面或泼洒。",
           material="glass", open=False, sealed=True, bbox_norm_xyxy=[0.14, 0.43, 0.66, 0.97]),
        it("watch_glass_cover", "圆形凹面玻璃表面皿/玻璃盖（覆盖在烧杯口）", "glassware", "玻璃与塑料器皿",
           "烧杯口正上方", 0.93,
           "圆形浅凹的透明玻璃皿/盖倒扣在烧杯口上，同心圆纹清晰，遮住杯口。", material="glass"),
        it("reagent_bottle_blue_cap", "透明玻璃试剂瓶（蓝色螺纹盖，印刷标签朝前可读）", "reagent_container", "试剂容器",
           "烧杯后方右侧台面", 0.92,
           "透明玻璃试剂瓶，蓝色塑料螺纹盖拧紧；瓶身正面白色印刷标签朝向镜头，清晰可读“3-1-0”“0.1M”“10.0”三处字样，其余小字模糊。",
           is_reagent=True, material="glass", open=False, sealed=True,
           bbox_norm_xyxy=[0.55, 0.36, 0.88, 0.69]),
        it("white_plastic_spatula", "白色塑料药匙/刮勺（洁净）", "tool", "实验工具", "画面右下角台面", 0.92,
           "白色塑料材质的小勺/刮刀斜放在台面右侧，表面干净未见残留粉末或附着物。", material="plastic"),
    ],
    reagent_checks=[
        {
            "item_id": "reagent_bottle_blue_cap",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "present",
            "label_check_complete": True,
            "label_region_visible": True,
            "label_text": "3-1-0 0.1M 10.0",
            "ghs_visible": False,
            "ocr_complete": False,
            "open": False,
            "sealed": True,
            "placement": "bench",
            "confidence": 0.9,
            "evidence": "蓝色螺纹盖已拧紧；瓶身正面白色印刷标签朝向镜头，清楚可读“3-1-0 / 0.1M / 10.0”，标签完整可读，无缺失或脱落。其余小字模糊，不据此猜测化学品名。",
        }
    ],
)


# ---------------------------------------------------------------------------
# synth_confuse_09 -- switched-off/unpowered hot plate; paper far to the right
# ---------------------------------------------------------------------------
emit(
    "synth_confuse_09",
    "wet_lab",
    "俯视灰色实验台：中央是一台 VELP 电热板/磁力加热搅拌器，顶部为带同心圆纹的黑色圆形盘面；前面板液晶屏全暗、没有亮灯或加热迹象，黑色电源线在仪器左侧盘成圈。右下角台面上斜放一张印有表格的白色纸单，与仪器之间留有空隙。",
    [
        it("velp_hotplate", "VELP 电热板/磁力加热搅拌器（圆形黑盘，显示屏全暗，未工作）", "heat_source", "加热与温控",
           "画面中央，灰色台面上", 0.93,
           "黑色圆形盘面刻有同心圆纹，方形机身上方银白边框；前部窄液晶屏全暗无显示，未见亮灯、蒸汽、沸腾或加热发红迹象。线缆盘在左侧，判为未工作；是否已完全冷却无法由照片确认。",
           active=False, material="ceramic/metal"),
        it("power_cord_coil", "盘成圈的黑色电源线", "equipment_part", "仪器配件", "仪器左侧台面", 0.9,
           "一根黑色电源线在仪器左侧台面盘成数圈；插头是否插接插座不在可见范围内。"),
        it("paper_procedure_sheet", "右下角白色打印纸/规程单", "paper", "可燃物", "画面右下角台面", 0.9,
           "一张斜放的白色打印纸，上面印有表格和文字，部分出画；放在电热板右前侧的台面，与机身之间有明显空隙，未接触。",
           material="paper", hazard_class="combustible", bbox_norm_xyxy=[0.75, 0.83, 1.0, 1.0]),
    ],
    relations=[
        {
            "left_id": "velp_hotplate",
            "right_id": "paper_procedure_sheet",
            "distance_cm": None,
            "distance_verified": False,
            "same_surface": True,
            "protective_barrier": False,
            "touching": False,
            "directly_adjacent": False,
            "confidence": 0.82,
            "evidence": "纸单与电热板位于同一灰色台面，纸在仪器右前侧且两者之间有明显空隙、未接触；无标尺不能给出厘米距离。",
        }
    ],
)


# ---------------------------------------------------------------------------
# synth_confuse_10 -- ambiguous glossy-floor glare vs water film (do not confirm)
# ---------------------------------------------------------------------------
emit(
    "synth_confuse_10",
    "wet_lab",
    "俯拍的亮面瓷砖地面：一道宽斜向强光从右上斜穿到左下，光区内外的地面出现大片不规则、波纹状的高光/倒影，看起来像水膜漫延；砖缝在该区域仍连续可见。没有可明确判定的液滴、洒漏源或有边界液面，单凭图像无法可靠区分干燥抛光砖的窗光反射与透明液体洒漏。",
    [
        it("floor_tiles", "亮面米色瓷砖地面", "floor", "地面", "全画面", 0.96,
           "米色亮面瓷砖地面，砖缝横竖连续可见，砖面有细小黑点、划痕和污迹；底部入镜的只是一角深色柜/门框。",
           bbox_norm_xyxy=[0.0, 0.0, 1.0, 1.0]),
        it("glare_or_wet_patch", "斜向强光下的疑似水膜/镜面反光区（性质不明）", "uncertain_floor_wetness", "地面观察",
           "画面中部至右下的大部分地面", 0.45,
           "斜向强光带落在亮面瓷砖上，反光区内可见不规则、波纹状、片状的亮纹和类似液膜的弯曲边缘，倒影明显扭曲；砖缝在反光下仍可辨。既可能是窗光/顶灯在抛光砖上的反射，也可能是透明液体薄层，无法可靠区分，不确认液体洒漏。",
           liquid_visible=None, bounded=None, reflection_only=None,
           appearance="ambiguous_glare_or_liquid", bbox_norm_xyxy=[0.0, 0.18, 1.0, 0.98]),
    ],
)


# ---------------------------------------------------------------------------
# synth_confuse_11 -- back-facing printed label but GHS exclamation visible; bottle is OPEN
# ---------------------------------------------------------------------------
emit(
    "synth_confuse_11",
    "wet_lab",
    "实验室灰色台面近景：一只细长透明玻璃试剂瓶直立在画面中央，内盛约半瓶无色透明液体。瓶口敞开、没有瓶盖；瓶身后方贴有白色印刷标签，从瓶后透见且文字反向，不可读；瓶身正面下部贴有红边白底菱形黑色感叹号 GHS 象形标识（下方还有一块绿色小方贴）。瓶内液体化学身份不明。",
    [
        it("glass_reagent_bottle", "无盖透明玻璃试剂瓶（内有透明液体，标签背向，正面可见 GHS 感叹号）", "reagent_container",
           "试剂容器", "画面中央，灰色台面", 0.96,
           "细长圆柱形透明玻璃瓶，瓶口敞开无盖，内装约半瓶无色透明液体；瓶身背面有白色印刷标签（透过玻璃看到反向文字，不可读），正面下部有红边菱形黑色感叹号的 GHS 危险象形标识和一块绿色小方贴。液体身份不明，不猜具体化学品。",
           is_reagent=True, material="glass", open=True, sealed=False,
           ghs_visible=True, label_status="back_facing", label_region_visible=True,
           label_check_complete=True, label_text="",
           bbox_norm_xyxy=[0.33, 0.02, 0.66, 1.0]),
        it("ghs_exclamation_pictogram", "红边白底菱形黑色感叹号 GHS 象形标识", "label", "危险标识",
           "瓶身正面下部", 0.96,
           "红色菱形边框、白底、黑色感叹号，是 GHS 象形图，贴在瓶身正面清晰可见；仅据此不能确定具体危害类别。",
           bbox_norm_xyxy=[0.39, 0.575, 0.56, 0.705]),
        it("green_square_sticker", "绿色小方块贴纸", "label", "标签附件", "瓶身正面，GHS 标识下方", 0.88,
           "贴在 GHS 菱形下方的一块黄绿色方形小贴纸，未见可辨文字，用途不明。"),
    ],
    reagent_checks=[
        {
            "item_id": "glass_reagent_bottle",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "back_facing",
            "label_check_complete": True,
            "label_region_visible": True,
            "label_text": "",
            "ghs_visible": True,
            "ocr_complete": False,
            "open": True,
            "sealed": False,
            "placement": "bench",
            "confidence": 0.93,
            "evidence": "印刷标签位于瓶背、从玻璃后透见，文字反向不可读；瓶身正面下方清楚可见红边菱形感叹号 GHS 象形标识。瓶口无盖、瓶内液体敞露。",
        }
    ],
)


# ---------------------------------------------------------------------------
# synth_confuse_12 -- crowded but all reagent bottles capped and labels present
# ---------------------------------------------------------------------------
bottles_12 = [
    ("bottle_grey_a_small_white", "小号透明试剂瓶（白色盖，蓝白标签）", "左侧灰筐内前排最左", "透明小瓶，白色螺纹盖拧紧，正面蓝白标签可见“BIO BASIC”。", 0.9),
    ("bottle_grey_b_white_green", "透明试剂瓶（白色螺纹盖，绿白标签）", "左侧灰筐内前排偏左", "透明瓶，白色带竖纹的螺纹盖拧紧，正面绿白标签可见“BIO BASIC”。", 0.9),
    ("bottle_grey_c_blue", "透明试剂瓶（蓝色盖，蓝色标签）", "左侧灰筐内前排中央", "透明瓶，蓝色螺纹盖拧紧，正面蓝白标签可见“BIO BASIC”。", 0.91),
    ("bottle_grey_d_green", "透明试剂瓶（绿色盖，后排）", "左侧灰筐内后排偏左", "透明瓶，绿色螺纹盖拧紧；瓶身部分被前排瓶遮挡，可见绿白标签及“BIO BASIC”字样。", 0.86),
    ("bottle_grey_e_blue_yellow", "透明试剂瓶（蓝色盖，黄色标签，较高）", "左侧灰筐内后排偏右", "较高的透明瓶，蓝色螺纹盖拧紧；正面黄色标签可见“BIO BASIC”。", 0.92),
    ("bottle_red_f", "透明试剂瓶（红色盖，红色标签）", "右侧黑托盘内后排偏左", "透明瓶，红色螺纹盖拧紧；正面红白标签可见“BIO BASIC”。", 0.92),
    ("bottle_red_g", "透明试剂瓶（红色盖，粉红标签）", "右侧黑托盘内后排偏右", "透明瓶，红色螺纹盖拧紧；正面粉红白标签可见“BIO BASIC”。", 0.92),
    ("bottle_foreground_h_blue_large", "大号透明试剂瓶（蓝色盖，白色标签）", "画面左下前景", "大号透明瓶，蓝色螺纹盖拧紧；瓶身正面大片白底黑字标签可见“BIO BASIC”及多行小字。", 0.95),
    ("bottle_foreground_i_blue_small", "小号透明试剂瓶（蓝色盖，蓝色标签）", "画面中央下方前景", "较小的透明瓶，蓝色螺纹盖拧紧；正面蓝白标签可见“BIO BASIC”。", 0.92),
]

items_12 = []
checks_12 = []
for bid, name, loc, ev, conf in bottles_12:
    items_12.append(
        it(bid, name, "reagent_container", "试剂容器", loc, conf,
           ev + "瓶盖拧紧、密封；标签完整朝外可读，小字模糊但可确认标签存在。",
           is_reagent=True, open=False, sealed=True, material="glass")
    )
    checks_12.append({
        "item_id": bid,
        "check_type": "label",
        "source": "label_precheck",
        "label_status": "present",
        "label_check_complete": True,
        "label_region_visible": True,
        "label_text": "BIO BASIC",
        "ghs_visible": False,
        "open": False,
        "sealed": True,
        "placement": "bench",
        "confidence": 0.9,
        "evidence": "对应瓶盖已拧紧；正面印刷标签完整可见、可读“BIO BASIC”，只有品牌大字可可靠辨认，小字模糊。标签没有缺失、脱落或破损。",
    })

items_12 += [
    it("grey_plastic_tray", "灰色塑料筐（盛放成组的试剂瓶）", "container", "收纳容器", "画面左上", 0.93,
       "一个深灰色敞口塑料周转筐，内部密集立放多只带标签的试剂瓶；筐体位于台面左侧。", material="plastic"),
    it("black_plastic_tray", "黑色塑料托盘（放笔记本和纸张）", "container", "收纳容器", "画面右侧", 0.92,
       "黑色浅托盘放在右侧台面，上面整齐放着笔记本、笔、白色擦拭纸和一个小塑料盒。", material="plastic"),
    it("lab_notebook", "摊开的横线螺旋装订笔记本（手写实验记录）", "document", "纸质物品", "右侧黑托盘上", 0.95,
       "摊开的白色横线笔记本，页上有多行手写数字、单位与化学式样的笔记；不是食品或饮料。", material="paper"),
    it("pen", "黑色笔", "tool", "文具", "笔记本左页旁", 0.9,
       "一支黑色笔斜放在笔记本左侧的白色擦拭纸上。", material="plastic"),
    it("white_paper_towel", "折叠的白色擦拭纸/纸巾", "paper", "纸质物品", "右侧黑托盘上，笔记本下", 0.93,
       "一大张折叠的白色压纹纸/纸巾垫在笔记本下方，上面放着笔；在实验室中用作擦拭纸，不是食品。", material="paper"),
    it("round_plastic_container_white_lid", "小号半透明圆形塑料盒（白色盖）", "container", "其他器皿", "黑托盘上方偏左", 0.9,
       "带白色圆盖的小型半透明塑料盒，盖合，内装物隐约可见但无法辨认；非食品饮料证据不足，仅记容器。", material="plastic"),
    it("test_tube_rack", "金属试管架（多支空玻璃试管）", "equipment", "实验器材", "画面右下前景", 0.94,
       "不锈钢丝试管架上插着多支透明玻璃试管，管口朝上，试管内未见明显液体或固体。", material="metal"),
]

emit(
    "synth_confuse_12",
    "wet_lab",
    "实验台俯拍：台面较拥挤，左侧灰色塑料筐和右侧黑色托盘里外放着约九只带螺旋盖的透明试剂瓶（蓝、红、绿、白等色盖），所有瓶盖均拧紧，正面“BIO BASIC”印刷标签完整可读；右侧托盘上还有摊开的手写笔记本、黑笔、白色擦拭纸和小圆塑料盒，右下角是插着空玻璃试管的试管架。未见敞口容器或泼洒液体。",
    items_12,
    reagent_checks=checks_12,
)


# ---------------------------------------------------------------------------
# synth_confuse_14 -- corridor corner: bucket + folding stool stored against wall, path clear
# ---------------------------------------------------------------------------
emit(
    "synth_confuse_14",
    "corridor",
    "室内走廊/门口墙角：浅色塑胶地面、白色打孔墙面与灰色门框，左后方的门内可见实验室。靠墙角落并排放着一张矮木质折叠凳和一只带白色盖子的半透明白色塑料桶，两件物品都紧贴墙边收纳，不占中间通行路线；左侧通行走道/门口完全畅通。",
    [
        it("folding_stool", "木质折叠凳（木条座面，X形折叠腿）", "furniture", "杂物", "走廊墙角左侧，靠墙", 0.95,
           "矮小的木质折叠凳，木条座面、X形交叉腿，靠墙放在角落；未伸入左侧通行走道。", material="wood"),
        it("white_plastic_bucket", "带白盖的半透明白色塑料桶", "container", "杂物", "走廊墙角右侧，贴墙", 0.95,
           "半透明白色塑料桶，白色圆盖盖着，带提手；靠墙放在折叠凳右侧，桶内是否有物不可辨，不猜为空桶。",
           material="plastic", open=False, sealed=True),
        it("corridor_floor", "走廊浅色塑胶地面（通行走道）", "floor", "通行区域", "画面下半部至左侧门口", 0.95,
           "浅米色带划痕的走廊地板，从前景到左后方门内的地面连续无障碍，通行宽度充足。",
           bbox_norm_xyxy=[0.0, 0.72, 1.0, 1.0]),
        it("doorway_to_lab", "左侧通向实验室的门洞/通道口", "door", "建筑结构", "画面左后方", 0.9,
           "左侧打开的门洞，可见里面的实验仪器和另一盏灯；门口无物品遮挡，通行畅通。"),
    ],
    obstructions=[
        {
            "id": "folding_stool",
            "kind": "obstruction",
            "location": "走廊墙角，靠墙",
            "confidence": 0.9,
            "obstructs": False,
            "in_walkway": False,
            "blocks_path": False,
            "blocks_exit": False,
            "source": "obstruction_precheck",
            "evidence": "木质折叠凳和旁边的带盖塑料桶都靠墙放在走廊角落，未伸入通行通道；画面左侧通行走道和门口完全畅通，不构成阻塞。",
        }
    ],
)


# ---------------------------------------------------------------------------
# synth_food_or_drink_03 -- stainless steel insulated mug next to instrument
# ---------------------------------------------------------------------------
emit(
    "synth_food_or_drink_03",
    "wet_lab",
    "暖光下的实验台近景：画面左前是一只带把手的银色不锈钢保温杯/随行杯，杯口盖着灰色塑料饮水盖；右侧紧挨一台带绿色液晶屏和两个黑色旋钮的实验室仪器，杯后是摊开的手写记录本，旁边有白色纸巾。保温杯放在有划痕的浅色台面上，属于实验区内的饮用容器。",
    [
        it("insulated_mug", "不锈钢保温杯/随行杯（灰色塑料饮水盖，带把手）", "drink", "食品饮料",
           "画面前景左侧实验台上", 0.96,
           "带把手的银色不锈钢随行保温杯，杯口盖着带饮水口的灰色塑料盖并盖合，杯身有细小划痕和反光；是可重复使用的饮用杯，放在实验台面上。",
           material="stainless steel", zone="lab_bench", sealed=True, is_drink=True,
           bbox_norm_xyxy=[0.0, 0.42, 0.67, 1.0]),
        it("lab_instrument_right", "带绿色液晶屏的灰白色实验室仪器（两个黑色旋钮）", "laboratory_instrument", "实验仪器",
           "画面右侧，紧邻保温杯", 0.92,
           "灰白色机身，前面板上方有绿色背光液晶屏，下面竖排两个黑色旋钮；屏幕读数不清，无法确认具体功能或是否通电工作，不按热源处理。"),
        it("lab_notebook", "摊开的手写记录本/纸张", "document", "纸质物品", "保温杯后方台面", 0.9,
           "浅色纸张上有多行手写字迹，摊在仪器后方的台面上，被保温杯部分遮挡；不是食品。", material="paper"),
        it("white_tissue", "白色纸巾/擦拭纸（团放）", "paper", "纸质物品", "仪器后方台面", 0.88,
           "一团揉放的白色纸巾/擦拭纸，在记录本右后侧；在实验室中用作擦拭纸，不是食品。", material="paper"),
        it("lab_bench", "有划痕的浅色实验室台面", "surface", "台面", "画面下部", 0.92,
           "浅色台面带有长期使用留下的划痕、污点和磨损，保温杯和仪器都放在其上。"),
    ],
    zones={"insulated_mug": "lab_bench"},
)


# ---------------------------------------------------------------------------
# synth_food_or_drink_04 -- bubble tea cup with thick straw beside flask/test tubes
# ---------------------------------------------------------------------------
emit(
    "synth_food_or_drink_04",
    "wet_lab",
    "实验台近景：透明一次性塑料杯内装着米白色珍珠奶茶，杯底可见许多黑色圆形珍珠，一根粗透明吸管插入其中，杯口没有盖、敞开着。杯子位于前景的透明玻璃槽/玻璃实验装置处，后方是盛无色液体的锥形瓶，右侧是插满玻璃试管的试管架，左后方可见金属台架和几只带标签小瓶。",
    [
        it("bubble_tea_cup", "透明塑料杯装珍珠奶茶（带粗吸管，杯口无盖）", "drink", "食品饮料",
           "画面前景中央，玻璃装置上", 0.97,
           "透明塑料杯中装约大半杯米白色奶状饮品，杯底清晰可见许多黑色圆形珍珠；一根粗透明吸管竖直插入饮品，杯口敞开无盖。外观为明显的外带珍珠奶茶饮料。",
           material="plastic", zone="lab_bench", sealed=False, is_drink=True,
           bbox_norm_xyxy=[0.26, 0.45, 0.70, 0.86]),
        it("conical_flask_clear", "玻璃锥形瓶（内盛无色透明液体）", "glassware", "玻璃与塑料器皿", "奶茶杯后方偏左", 0.93,
           "透明玻璃三角锥形瓶，内装约半瓶无色液体，瓶口朝上开放；紧挨奶茶杯后方，不是饮料。", material="glass"),
        it("test_tube_rack", "不锈钢试管架（多支透明玻璃试管）", "equipment", "实验器材", "画面右侧", 0.94,
           "金属丝试管架上竖插着多排透明玻璃试管，管口向上，与奶茶杯并排。", material="metal"),
        it("glass_trough", "透明矩形玻璃槽/玻璃实验装置（带玻璃管和阀门）", "equipment", "实验器材", "画面前景下部及奶茶杯周围", 0.87,
           "矩形透明玻璃槽/玻璃板围成的实验装置，右侧连接玻璃弯管及白色塑料阀门；奶茶杯位于该装置前缘/上方。", material="glass"),
        it("background_small_bottles", "左后方金属台架上的几只小玻璃瓶（带标签）", "bottle", "其他器皿", "画面左侧中景", 0.8,
           "左后方金属台架上立着数只小玻璃瓶，白色/黄色标签存在但字迹虚焦不可辨；不据此判断化学身份，也不作试剂预检查。"),
    ],
    zones={"bubble_tea_cup": "lab_bench"},
)


# ---------------------------------------------------------------------------
# synth_ppe_missing_02 -- two students at hood in casual clothes/no goggles; third partial hands
# ---------------------------------------------------------------------------
emit(
    "synth_ppe_missing_02",
    "wet_lab",
    "实验室内，通风橱前站着两名学生：左侧男子戴白色棒球帽、穿灰色连帽卫衣和牛仔裤，右侧长发女子穿米色针织衫和牛仔裤，正伸手在通风橱旋钮/视窗附近操作，手中有玻璃器皿。两人面部可见、均穿便装，未戴护目镜，也未穿实验服，双手裸露。通风橱视窗内右下还入镜另一双裸手（仅见手部）。",
    [
        it("fume_hood", "通风橱（白色外壳，玻璃视窗内有多只烧瓶）", "equipment", "实验设备", "画面右侧", 0.95,
           "大型白色通风橱，玻璃视窗后面可见多只锥形瓶/烧瓶和一套带蓝色发光圆盘的台式仪器；通风橱前站着两名学生。"),
        it("instrument_blue_ring", "台面上的圆形盘面仪器（盘面周围蓝色环光，用途/加热与否不确定）", "laboratory_instrument",
           "实验仪器", "画面右下实验台", 0.85,
           "灰色台式仪器上部有黑色圆形盘面，盘面周围出现一圈蓝色光环；仅凭图像不能确认是加热还是搅拌功能，不判为工作中的热源。"),
        it("glassware_red_liquid", "玻璃锥形瓶/烧杯（部分含红色液体，台面及视窗内）", "glassware", "玻璃与塑料器皿",
           "画面右下实验台和通风橱内", 0.9,
           "通风橱前方和视窗内摆着多只玻璃锥形瓶与烧杯，其中数只盛有红色液体，部分为无色液体；均为实验室器皿，不是饮料。", material="glass"),
        it("glassware_in_hands", "女子手中的小玻璃烧杯/玻璃管", "glassware", "玻璃与塑料器皿", "通风橱前女子双手", 0.86,
           "右侧长发女子一只手伸向通风橱绿色旋钮并持细小玻璃管，另一只手握着一只透明小玻璃烧杯/杯。", material="glass"),
        it("reagent_cabinet", "背景试剂柜（蓝色双开门，内有若干瓶）", "cabinet", "实验家具", "画面中央后方", 0.86,
           "蓝色双门柜内可见数只瓶子，瓶子标签过远不可读，不据此作逐瓶试剂检查。"),
    ],
    ppe_checks=[
        ppe("person_left_man", "画面左侧前景，通风橱前", 0.93,
            "一名青年男性戴白色棒球帽、穿灰色连帽卫衣和牛仔裤，侧脸清楚可见；眼部未戴护目镜或眼镜，双手裸露未见手套，穿便装、未穿实验服。他站在女子身旁观看，手未接触器皿。",
            goggles=False, gloves=False, coat=False, task_type="observation", chemical_handling=False),
        ppe("person_center_woman", "画面中部，通风橱前", 0.94,
            "一名长黑发女性穿米色针织衫和牛仔裤，面部及双眼清楚可见；未戴护目镜或眼镜，双手裸露无手套，穿便装、未穿实验服。她站在通风橱前，右手持细玻璃管伸向通风橱旋钮，左手持小玻璃烧杯，正在操作。",
            goggles=False, gloves=False, coat=False, task_type="chemical_handling", chemical_handling=True),
        ppe("person_hood_hands", "画面右下的通风橱视窗内侧", 0.6,
            "通风橱视窗内右侧还入镜一双手，正在握持玻璃器皿，手指裸露未见手套；仅见双手，脸和躯干不入镜，无法判断护目镜和实验服。可能是另一名操作者，也可能是玻璃反射，不能确定。",
            visible=True, face_visible=False, hands_visible=True, body_visible=False,
            goggles=None, gloves=False, coat=None, task_type="chemical_handling", chemical_handling=True),
    ],
)


# ---------------------------------------------------------------------------
# synth_ppe_missing_05 -- short-sleeve male pipetting at open fume hood, no PPE
# ---------------------------------------------------------------------------
emit(
    "synth_ppe_missing_05",
    "wet_lab",
    "实验室内，一名黑发年轻男性站在打开的通风橱前操作：他身穿黑色短袖T恤，面部清楚，未戴护目镜，双臂和双手裸露、未戴手套，也未穿实验服；右手握着一支顶部为蓝色的移液器伸向通风橱视窗内。通风橱顶上排着棕色和透明玻璃瓶，右下有卷筒纸巾和透明塑料瓶。",
    [
        it("micropipette", "蓝色顶部的移液器（右手握持）", "pipette", "实验工具", "人物右手中，通风橱视窗前", 0.95,
           "一支上端为蓝色、下接透明吸头的移液器被右手握持，斜向下伸到打开的通风橱玻璃视窗内。"),
        it("fume_hood_open", "通风橱（米白色老式，玻璃视窗抬起打开，内有烧杯）", "equipment", "实验设备", "画面中部偏右", 0.93,
           "米白色通风橱，带倾斜玻璃视窗的视窗掀起/打开，内部可见玻璃烧杯和器具；操作者把手和移液器伸至视窗前。"),
        it("glassware_in_hood", "通风橱内的玻璃烧杯/玻璃容器", "glassware", "玻璃与塑料器皿", "通风橱内下部", 0.9,
           "打开的通风橱内部下缘可见数只透明玻璃烧杯/杯，部分里面有少量无色液体；为实验器皿，不是饮料。", material="glass"),
        it("amber_bottles_on_hood", "通风橱顶部的一排棕色玻璃瓶（白色瓶盖，约五只）及透明瓶", "bottle", "其他器皿", "通风橱顶部后侧", 0.88,
           "台顶排着数只棕色玻璃瓶和透明瓶，白色瓶盖；瓶身有白标签但文字小且虚焦不可辨，未逐瓶判断试剂状态或化学身份。"),
        it("paper_towel_roll", "白色卷筒纸巾", "paper", "可燃物", "画面右下角", 0.92,
           "一大卷白色厨房纸巾立在右下角台面，旁边有折叠的白色纸巾；是擦拭用纸，不是食品。", material="paper"),
        it("clear_bottles_right", "透明塑料瓶（蓝色盖，多只，右下角）", "bottle", "其他器皿", "画面右下，纸巾旁", 0.85,
           "几只透明带蓝盖的大型塑料瓶立在纸巾右侧，瓶身有蓝白印刷条；无饮料/饮用行为的清晰证据，不按食品饮料记录，内容物未知。"),
    ],
    ppe_checks=[
        ppe("person_1", "画面左侧，打开的通风橱前", 0.95,
            "一名黑发年轻男性穿黑色短袖T恤，面部和双眼清晰可见；未戴护目镜或眼镜，双臂与双手裸露无手套，未穿实验服。右手握着一支顶部为蓝色的移液器在通风橱视窗前操作。",
            goggles=False, gloves=False, coat=False, task_type="chemical_handling", chemical_handling=True),
    ],
)


# ---------------------------------------------------------------------------
# synth_ppe_missing_06 -- two men discussing at bench; casual clothes, no goggles/coat/gloves
# ---------------------------------------------------------------------------
emit(
    "synth_ppe_missing_06",
    "wet_lab",
    "室内实验室/实验台旁：两名青年男子相对坐着交谈。左边男子穿蓝灰色连帽卫衣，右手举起一支透明玻璃搅拌棒比划；右边男子穿白色短袖T恤、侧脸可见，双手放在膝前。两人面部清楚，均未戴护目镜、未戴手套、未穿实验服。两人之间的实验台上有大号透明塑料瓶（蓝盖）、长颈玻璃容量瓶、试管架、漏斗和小金属杯等。",
    [
        it("glass_stirring_rod", "透明玻璃搅拌棒（左侧男子右手持）", "tool", "实验工具", "画面中左，左侧男子右手", 0.93,
           "一支细长透明玻璃棒被左侧男子右手举起、斜握作手势，棒身完整可见。", material="glass"),
        it("large_plastic_bottle_blue_cap", "大号透明塑料瓶（蓝色螺纹盖）", "bottle", "其他器皿", "两人之间的实验台上", 0.92,
           "大号透明塑料瓶，蓝色螺纹盖；瓶身有蓝白标签，但文字虚焦不可辨，看起来像实验室用瓶。未见饮料名称、吸管或饮用行为等证据，不按食品饮料记录，内容物用途不明。",
           material="plastic"),
        it("volumetric_flask", "长颈玻璃容量瓶", "glassware", "玻璃与塑料器皿", "实验台中央偏右", 0.92,
           "透明细长颈玻璃容量瓶立在台面上，瓶内大致无色透明；为实验玻璃器皿。", material="glass"),
        it("test_tube_rack", "试管架与多支玻璃试管", "equipment", "实验器材", "实验台右侧背景", 0.9,
           "透明玻璃试管插在架子上，管口朝上，部分被前景物品遮挡。"),
        it("red_funnel", "红色塑料漏斗", "tool", "实验工具", "实验台右侧", 0.9,
           "一只红色塑料漏斗倒扣/斜放在台面右边，可见锥形斗口。", material="plastic"),
        it("metal_cup", "小金属杯（台面容器）", "container", "其他器皿", "实验台中央，蓝色盖瓶右侧", 0.87,
           "一个银灰色小金属杯/量杯状容器放在台面上，内盛物看不清；无食品饮料证据，仅记容器。", material="metal"),
    ],
    ppe_checks=[
        ppe("person_left_hoodie", "画面左侧，实验台旁坐着", 0.94,
            "左侧青年男性留黑色短发，穿蓝灰色连帽卫衣和牛仔裤，面部正对镜头、清楚可见；眼部未戴护目镜或眼镜，右手裸露并举起一支透明玻璃搅拌棒，未戴手套，未穿实验服，正在与对面男子交谈讨论。",
            goggles=False, gloves=False, coat=False, task_type="discussion", chemical_handling=False),
        ppe("person_right_tshirt", "画面右侧前景，实验台旁坐着", 0.9,
            "右侧青年男性穿白色短袖T恤和牛仔裤，侧脸及眼部可见；未戴护目镜或眼镜，前臂与双手裸露无手套，未穿实验服，双手放在膝前与左侧男子交谈。",
            goggles=False, gloves=False, coat=False, task_type="discussion", chemical_handling=False),
    ],
)


# ---------------------------------------------------------------------------
# synth_reagent_management_04 -- faint handwritten tape label + completely unlabelled vial
# ---------------------------------------------------------------------------
emit(
    "synth_reagent_management_04",
    "wet_lab",
    "窗边不锈钢台面近景：左侧立着一只白色半透明塑料大瓶，配白色宽口螺纹盖，内装约半瓶无色透明液体；瓶身只贴着一片边缘撕破的旧胶带，上有褪色手写字迹，无法可靠辨认。右侧是一只透明玻璃小瓶，银灰色金属螺纹盖，内盛少量无色透明液体，瓶身完全无标签。背景是窗外树木的亮光。",
    [
        it("large_plastic_bottle_tape_label", "白色半透明塑料试剂瓶（白色宽螺纹盖，旧胶带手写标签）", "reagent_container",
           "试剂容器", "画面左侧，窗边不锈钢台面", 0.95,
           "白色半透明塑料大瓶，内装约半瓶无色透明液体，白色宽口螺纹盖已旋紧；瓶身正面只贴一片边缘撕裂、泛黄的旧胶带，上有褪色手写字迹，无法可靠辨读，未见任何印刷危险图标或说明。标签是唯一标识但已不可读。",
           is_reagent=True, material="plastic"),
        it("small_glass_vial", "透明玻璃小瓶（银灰色金属螺纹盖，无标签）", "reagent_container",
           "试剂容器", "画面中央偏右，同一不锈钢台面", 0.94,
           "小型透明玻璃瓶，银灰色金属螺纹盖拧紧，内装少量无色透明液体；可见瓶身正面、侧面均无标签、无字迹，也无任何危险图标。",
           is_reagent=True, material="glass"),
    ],
    reagent_checks=[
        {
            "item_id": "large_plastic_bottle_tape_label",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": True,
            "label_region_visible": True,
            "label_text": "",
            "ghs_visible": False,
            "ocr_complete": False,
            "open": False,
            "sealed": True,
            "placement": "bench",
            "confidence": 0.9,
            "evidence": "塑料瓶的瓶盖已旋紧；瓶身只有一片撕破、褪色的手写旧胶带标签，手写字迹模糊不可辨，没有其他印刷标签，也未见 GHS 象形标识。",
        },
        {
            "item_id": "small_glass_vial",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": True,
            "label_region_visible": True,
            "label_text": "",
            "ghs_visible": False,
            "ocr_complete": False,
            "open": False,
            "sealed": True,
            "placement": "bench",
            "confidence": 0.92,
            "evidence": "小玻璃瓶的银色金属螺纹盖拧紧；可见瓶身各面均无任何标签、字迹或 GHS 标识。",
        },
    ],
)


# ---------------------------------------------------------------------------
# synth_reagent_management_05 -- large uncapped solvent jug + uncapped unlabelled beaker
# ---------------------------------------------------------------------------
emit(
    "synth_reagent_management_05",
    "wet_lab",
    "窗边不锈钢台面近景：左侧一只大型半透明方形塑料溶剂桶，粗口螺纹敞露、没有瓶盖，内装约半桶无色透明液体；桶身可见区域没有标签、字迹或 GHS 标识。右侧是一只小玻璃烧杯，内盛无色透明液体，杯口也敞开且杯身无标签。台面上有一圈圆形压痕/水迹。",
    [
        it("large_plastic_solvent_jug", "大型半透明塑料溶剂桶（敞口无盖，内有无色透明液体，无标签）", "solvent_container",
           "试剂容器", "画面左侧偏中央，不锈钢台面", 0.96,
           "大型半透明方形塑料溶剂桶/瓶，粗大螺纹口朝前敞露、没有瓶盖，内装约半桶无色透明液体；桶身所有可见表面未见标签、字迹，也无任何危险图标。",
           is_reagent=True, material="plastic", open=True, sealed=False, ghs_visible=False,
           label_status="missing", label_region_visible=True, label_check_complete=True, label_text="",
           bbox_norm_xyxy=[0.0, 0.0, 0.72, 0.80]),
        it("small_glass_beaker", "小玻璃烧杯（内盛无色透明液体，敞口，无标签）", "glassware", "玻璃与塑料器皿",
           "画面右下，溶剂桶右侧", 0.95,
           "小型透明玻璃烧杯，内盛无色透明液体，杯口敞开、无盖；杯身未见任何标签、字迹或刻度外的标记。它是开口玻璃器皿，不作为试剂瓶做 reagent_checks。",
           material="glass", open=True, sealed=False,
           label_status="missing", label_region_visible=True, label_check_complete=True,
           label_text="", ghs_visible=False),
        it("bench_ring_mark", "不锈钢台面上的圆形压痕/水迹", "surface_mark", "台面痕迹", "溶剂桶前方台面", 0.82,
           "溶剂桶前方台面可见一圈浅色圆形痕迹，像容器底留下的水迹或压痕；没有足够证据把它判为洒漏液体。"),
    ],
    reagent_checks=[
        {
            "item_id": "large_plastic_solvent_jug",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": True,
            "label_region_visible": True,
            "label_text": "",
            "ghs_visible": False,
            "ocr_complete": False,
            "open": True,
            "sealed": False,
            "placement": "bench",
            "confidence": 0.94,
            "evidence": "大型半透明塑料溶剂桶的粗口螺纹完全敞露、没有瓶盖，内装无色透明液体；可见桶身和桶壁均无标签、无字迹、无 GHS 象形标识。",
        }
    ],
)


# ---------------------------------------------------------------------------
# synth_spill_or_obstruction_01 -- clear bounded liquid puddle on tile floor under bench leg
# ---------------------------------------------------------------------------
spill_01 = {
    "id": "clear_spill_puddle",
    "name": "地砖上的透明液体滩（边界清楚，表面有强反光）",
    "kind": "liquid_spill",
    "category": "洒漏",
    "location": "画面中部偏下的实验室灰绿色水磨石瓷砖地面，金属桌腿与圆凳脚之间",
    "confidence": 0.96,
    "source": "structured_fact",
    "liquid_visible": True,
    "bounded": True,
    "reflection_only": False,
    "appearance": "liquid_puddle",
    "contained": False,
    "maintenance": False,
    "isolated": False,
    "warning_sign": False,
    "absorbent_materials": False,
    "in_walkway": None,
    "evidence": "地砖上有一大滩不规则形状的透明液体，边缘有清楚的弯曲液面界线，内部强反光并倒映顶灯和周围金属腿，表面还可见细小气泡/环纹；不是仅有窗光反光或阴影。周围未见警示牌、围栏或吸附材料。液体身份未知，不判为腐蚀性。",
    "bbox_norm_xyxy": [0.15, 0.47, 0.88, 0.97],
}
emit(
    "synth_spill_or_obstruction_01",
    "wet_lab",
    "实验室灰绿色水磨石瓷砖地面上，金属实验台支架腿和一张圆凳的凳脚之间有一大滩透明液体，形状不规则但边界清楚，表面有强反光并倒映顶灯；未见警示牌、围挡或吸附材料，画面中也没有明显粉末或颗粒。实验室地面可见。",
    [
        it("clear_spill_puddle", spill_01["name"], "liquid_spill", "洒漏", spill_01["location"], 0.96,
           spill_01["evidence"], liquid_visible=True, bounded=True, reflection_only=False,
           appearance="liquid_puddle", contained=False, maintenance=False, isolated=False,
           warning_sign=False, absorbent_materials=False, in_walkway=None,
           bbox_norm_xyxy=spill_01["bbox_norm_xyxy"]),
        it("metal_bench_leg", "金属实验台支架腿（方管截面）", "furniture_part", "实验家具", "画面左上至中部", 0.94,
           "银灰色方管金属桌腿及横撑，表面有磨痕；桌腿下端靠近液体滩上缘。", material="metal"),
        it("round_stool", "灰色圆凳（金属凳脚）", "furniture", "家具", "画面右上方", 0.93,
           "一张灰色圆形凳面、多条浅灰色金属腿的圆凳，位于液体滩右上方，凳脚靠近液滩边缘。"),
        it("floor_tiles", "灰绿色水磨石瓷砖地面", "floor", "地面", "全画面下方背景", 0.95,
           "灰绿色带碎石花纹的方形地砖，砖缝清晰；液体滩覆盖其部分表面。"),
    ],
    spills=[spill_01],
)


# ---------------------------------------------------------------------------
# synth_spill_or_obstruction_04 -- power cords + power strip across walkway, chair on them
# ---------------------------------------------------------------------------
obs_04 = {
    "id": "power_cords_across_walkway",
    "kind": "obstruction",
    "location": "实验室地砖通行走道中央，椅脚下方并延伸到前景",
    "confidence": 0.95,
    "obstructs": True,
    "in_walkway": True,
    "blocks_path": True,
    "blocks_exit": False,
    "source": "obstruction_precheck",
    "evidence": "多根黑色和米白色电源线连着一个多孔插排，杂乱盘绕并横穿实验室通行走道，从椅脚下方一直延伸到前景地面；椅子脚压在电线上，通道被线缆横跨、行走受阻且有绊倒风险。",
}
emit(
    "synth_spill_or_obstruction_04",
    "wet_lab",
    "实验室地面近景：画面中央是一把深灰软垫木框椅子，椅脚下方盘着多根黑色和米白色电源线以及一个多孔插排；线缆杂乱盘绕后横穿过通行走道，一直延伸到前景地面，椅子脚压在上面。左侧是带轮不锈钢实验台，右后方还有另一把椅子；地面干燥，未见液体滩。",
    [
        it("power_cords_across_walkway", "横穿地面的多根电源线（黑色、米白色）与多孔插排", "power_cord", "杂物",
           "画面中部通行走道，椅脚下方至前景", 0.95,
           obs_04["evidence"], material="plastic/rubber",
           bbox_norm_xyxy=[0.25, 0.30, 0.72, 0.99]),
        it("power_strip", "多孔插排（排在椅脚旁地面上）", "power_strip", "杂物", "画面中央，椅子坐垫下方地面", 0.93,
           "一只深色多孔插排平放在地面上，多根黑色/米白色电线从其两端伸出，盘绕在椅脚附近。", material="plastic"),
        it("chair_over_cords", "深灰软垫木框椅（椅脚压在线缆上）", "furniture", "家具", "画面中央", 0.94,
           "一把木框深灰色软垫椅，四条椅脚落在地面，椅脚直接压/跨在盘绕的电源线上。", material="wood/fabric"),
        it("stainless_table", "带轮不锈钢实验台（左侧）", "furniture", "实验家具", "画面左侧", 0.92,
           "不锈钢实验台的一角，可见带脚轮的金属腿和下层金属横撑；靠近电线但未接触。", material="metal"),
    ],
    obstructions=[obs_04],
)


# ---------------------------------------------------------------------------
# synth_spill_or_obstruction_05 -- cluttered narrow aisle BUT central floor path and exit visible
# ---------------------------------------------------------------------------
emit(
    "synth_spill_or_obstruction_05",
    "wet_lab",
    "狭长的实验室通道：两侧金属实验台和工作台上摆满仪器、叠放的黑色塑料筐、成摞白色塑料椅子及黄色篮子；但画面中央的瓷砖地面从前景一直延伸到远处绿色安全出口门，通道连续可辨、没有被物品完全堵死。通道较窄，两侧杂物向过道边缘突出，未见液体滩。",
    [
        it("stacked_white_chairs_left", "左侧叠放的白色塑料椅子（带轮金属架）", "furniture", "杂物", "画面左侧前景，靠实验台边", 0.95,
           "多把白色塑料靠背椅子叠放在带轮金属架上，位于画面左侧前景台边，向过道边缘略有突出。", material="plastic"),
        it("stacked_white_chairs_right", "右侧叠放的白色塑料椅子", "furniture", "杂物", "画面右侧前景台面上", 0.93,
           "右侧前景台面上叠放着多把白色塑料椅子/塑料板状靠背，位于台面边缘，向通道上方投影。", material="plastic"),
        it("black_crates_stack", "叠放的多只黑色塑料筐（周转筐）", "crate", "杂物", "画面右侧中上部工作台上", 0.94,
           "一摞黑色网格塑料筐层层叠放在右侧工作台上，从台面向上叠高，未落到中央地面通道。", material="plastic"),
        it("yellow_basket", "黄色塑料篮（内装小瓶等杂物）", "basket", "杂物", "画面右前角台面", 0.9,
           "黄色塑料小提篮放在右前角不锈钢工作台上，篮内装有一些小瓶/小物件。", material="plastic"),
        it("narrow_aisle", "中央窄通道（瓷砖地面，可通往远处安全出口）", "walkway", "通行区域", "画面中央纵向", 0.95,
           "两侧实验台之间的浅色瓷砖地面通道，从画面下缘到远处绿色门口的地面连续，宽度较窄但仍可见可供通行的空隙，没有被物体横挡或堵死。",
           bbox_norm_xyxy=[0.28, 0.15, 0.62, 0.99]),
        it("green_exit_door", "绿色安全出口门（上方绿色 EXIT 指示灯）", "door", "建筑结构", "画面远处正中央", 0.94,
           "通道尽头一扇深绿色门，门上方有发绿光的安全出口/EXIT 指示牌，门和指示灯都清晰可见。"),
        it("lab_benches", "两侧不锈钢实验台与台上仪器", "equipment", "实验设备", "通道左右两侧", 0.93,
           "通道两侧是长条金属实验台，上面摆满白色/灰色仪器、管线、木垫块等；占据两侧但不横挡中央过道。", material="metal"),
    ],
    obstructions=[
        {
            "id": "stacked_white_chairs_left",
            "kind": "obstruction",
            "location": "通道左侧前景实验台边",
            "confidence": 0.85,
            "obstructs": False,
            "in_walkway": False,
            "blocks_path": False,
            "blocks_exit": False,
            "source": "obstruction_precheck",
            "evidence": "两侧台边和台面上叠放的白色塑料椅子、黑色塑料筐与仪器使通道变窄，但它们都在实验台边/台面上，未占用中央地砖通道，也未堵死出口；中央通道和远处绿色安全出口清晰可见，不构成阻塞。",
        },
        {
            "id": "black_crates_stack",
            "kind": "obstruction",
            "location": "通道右侧工作台上",
            "confidence": 0.83,
            "obstructs": False,
            "in_walkway": False,
            "blocks_path": False,
            "blocks_exit": False,
            "source": "obstruction_precheck",
            "evidence": "黑色塑料筐叠放在右侧工作台上，未落到通道地面；中央瓷砖通道仍连续可走，安全出口可见，不构成通道阻塞。",
        },
    ],
)


print("wrote", len(list(OUT.glob("*.json"))), "facts to", OUT)
