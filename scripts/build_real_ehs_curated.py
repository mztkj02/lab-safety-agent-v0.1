import csv
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
SRC = ROOT / "reports" / "real_ehs_pdfs"
OUT = ROOT / "data" / "real_ehs_curated"
REPORT = ROOT / "reports" / "real_ehs_curated"
SOURCES = {
    "nefu_20240914": "https://elab.nefu.edu.cn/lx20240914.pdf",
    "nefu_20250708": "https://elab.nefu.edu.cn/lx20250708.pdf",
    "nefu_20250929": "https://elab.nefu.edu.cn/lx20250929.pdf",
    "shu_2023_06": "https://sbc.shu.edu.cn/616.pdf",
    "upc_mechatronic_2025": "https://cmee.upc.edu.cn/_upload/article/files/75/f2/4cb842624a9ebf3921f5650a580a/65ef88a6-9d9d-43dc-ac74-70b5bc7fd15c.pdf",
    "nefu_20250429": "https://elab.nefu.edu.cn/hz20250429.pdf",
    "nefu_2021": "https://elab.nefu.edu.cn/hzc.pdf",
    "bucea_2025": "https://gzc.bucea.edu.cn/docs/2025-12/9fc38291b64945ba84b25c9668393ebe.pdf",
    "upc_202510": "https://cj.upc.edu.cn/_upload/article/files/38/95/3667107c404fb77096a0333cb460/b7b83f85-3a56-40bf-9fc7-882ce63290b4.pdf",
}
items = [
("nefu_20240914", "p03_000.jpeg", "reagent_management", "易制毒化学品未按规定储存于专用储存柜"),
("nefu_20240914", "p03_003.jpeg", "reagent_management", "化学品混放/未按配伍禁忌分类存储"),
("nefu_20240914", "p03_004.jpeg", "reagent_management", "化学品混放/未按配伍禁忌分类存储"),
("nefu_20240914", "p03_006.jpeg", "flammable_near_heat", "高温设备粘纸且纸张破损"),
("nefu_20240914", "p03_007.jpeg", "ppe_missing", "实验人员未按规定穿着实验服"),
("nefu_20240914", "p03_009.jpeg", "reagent_management", "使用过的试剂随意敞口放置"),
("nefu_20240914", "p03_010.jpeg", "reagent_management", "危化品存储不规范"),
("nefu_20240914", "p04_012.jpeg", "flammable_near_heat", "高温设备上放置纸张/可燃物"),
("nefu_20240914", "p04_013.jpeg", "other", "插排/电气使用不规范"),
("nefu_20240914", "p04_014.jpeg", "reagent_management", "化学试剂存储不规范"),
("nefu_20240914", "p04_015.jpeg", "other", "插排/电气使用不规范"),
("nefu_20240914", "p04_016.jpeg", "reagent_management", "化学试剂存储不规范"),
("nefu_20240914", "p04_017.jpeg", "reagent_management", "化学试剂存储不规范"),
("nefu_20240914", "p04_018.jpeg", "food_or_drink", "实验室内有饮食行为"),
("nefu_20240914", "p04_019.jpeg", "ppe_missing", "学生进入实验室未按规定穿着实验服"),
("nefu_20240914", "p04_020.jpeg", "reagent_management", "化学品混放/标签脱落"),
("nefu_20250708", "p03_001.jpeg", "food_or_drink", "实验台上放置食物/饮料"),
("nefu_20250708", "p03_002.jpeg", "food_or_drink", "实验台上放置食品包装"),
("nefu_20250708", "p03_004.jpeg", "food_or_drink", "实验台上放置食物"),
("nefu_20250708", "p04_011.jpeg", "flammable_near_heat", "高温设备上放置纸张/可燃物"),
("nefu_20250708", "p04_014.jpeg", "other", "实验用品/纸箱堆放凌乱"),
("nefu_20250708", "p04_015.jpeg", "reagent_management", "化学品未分类存放"),
("nefu_20250708", "p04_016.jpeg", "reagent_management", "化学品未分类存放"),
("nefu_20250708", "p04_018.jpeg", "reagent_management", "化学品存储不规范"),
("nefu_20250708", "p04_022.jpeg", "reagent_management", "化学品存储不规范"),
("nefu_20250708", "p04_023.jpeg", "other", "实验用品堆放凌乱"),
("nefu_20250929", "p03_002.jpeg", "flammable_near_heat", "加热设备周边堆放纸箱等易燃物"),
("nefu_20250929", "p03_003.jpeg", "flammable_near_heat", "加热设备周边堆放纸箱等易燃物"),
("nefu_20250929", "p04_011.jpeg", "flammable_near_heat", "加热设备周边堆放纸箱等易燃物"),
("nefu_20250929", "p04_013.jpeg", "other", "实验用品/纸箱堆放凌乱"),
("nefu_20250929", "p05_018.jpeg", "other", "实验用品/纸箱堆放凌乱"),
("nefu_20250929", "p05_019.jpeg", "other", "气瓶未固定"),
("shu_2023_06", "p02_002.jpeg", "other", "气瓶未固定/化学品混放"),
("shu_2023_06", "p03_003.jpeg", "other", "气瓶未固定/化学品混放"),
("shu_2023_06", "p04_005.jpeg", "reagent_management", "化学品混放、标签脱落"),
("shu_2023_06", "p04_006.jpeg", "reagent_management", "化学品混放、标签脱落"),
("upc_mechatronic_2025", "p02_008.jpeg", "food_or_drink", "实验台上有食物/饮料"),
("upc_mechatronic_2025", "p03_014.jpeg", "other", "插排放在地上/电气不规范"),
("nefu_20250429", "p03_001.jpeg", "food_or_drink", "实验台上放置饮品"),
("nefu_20250429", "p04_009.jpeg", "food_or_drink", "实验台上放置食品"),
("nefu_20250429", "p05_017.jpeg", "food_or_drink", "实验台上放置水果和饮品"),
("nefu_20250429", "p05_020.jpeg", "food_or_drink", "实验台上放置奶茶等饮品"),
("nefu_2021", "p08_011.jpeg", "flammable_near_heat", "高温设备上粘贴纸质标识"),
("bucea_2025", "p06_022.jpeg", "spill_or_obstruction", "纸箱堆放阻塞门口/通道"),
("upc_202510", "p02_003.jpeg", "reagent_management", "试剂/洗瓶无标签"),
]
OUT.mkdir(parents=True, exist_ok=True)
REPORT.mkdir(parents=True, exist_ok=True)
rows = []
for idx, (source, filename, risk_type, evidence) in enumerate(items, 1):
    src = SRC / source / "embedded" / filename
    if not src.exists():
        print("MISSING", src)
        continue
    ext = src.suffix
    dest = OUT / f"ehs_{idx:03d}_{source}_{src.stem}{ext}"
    shutil.copy2(src, dest)
    rows.append({
        "sample_id": f"ehs_{idx:03d}",
        "file_path": str(dest.relative_to(ROOT)),
        "source": source,
        "source_url": SOURCES[source],
        "risk_type": risk_type,
        "evidence": evidence,
        "license": "学校/机构公开通报；未明确开放许可，仅作研究评测候选，发布前需确认授权",
        "adjudication": "source_label_pending_human_review",
    })
with (REPORT / "metadata.csv").open("w", encoding="utf-8-sig", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 14)
tw, th, lh = 280, 210, 48
for batch, start in enumerate(range(0, len(rows), 20), 1):
    subset = rows[start:start + 20]
    sheet = Image.new("RGB", (tw * 5, (th + lh) * 4), "white")
    draw = ImageDraw.Draw(sheet)
    for pos, row in enumerate(subset):
        image = Image.open(ROOT / row["file_path"]).convert("RGB")
        image.thumbnail((tw, th))
        x = (pos % 5) * tw
        y = (pos // 5) * (th + lh)
        sheet.paste(image, (x + (tw - image.width) // 2, y + (th - image.height) // 2))
        draw.rectangle((x, y + th, x + tw, y + th + lh), fill="#111827")
        draw.text((x + 5, y + th + 4), f"{row['sample_id']} {row['risk_type']}", font=font, fill="white")
        draw.text((x + 5, y + th + 26), row["evidence"][:22], font=font, fill="#cbd5e1")
    sheet.save(REPORT / f"contact_{batch:02d}.jpg", quality=90)
print(len(rows))
