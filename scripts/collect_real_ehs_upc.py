import csv
import json
from pathlib import Path
import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
OUT = ROOT / "data" / "real_ehs_upc_2025"
REPORT = ROOT / "reports" / "real_ehs_upc_2025"
BASE = "https://cj.upc.edu.cn"
items = [
("01_chem_not_classified","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/05d5b8c7-7449-4800-b225-b7e0eb57d902.png","reagent_management","部分化学品未分类存放"),
("02_power_strip","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/e87a26ba-eb3a-4ed8-a98c-24b0dc58e521.png","other","电源插座未固定，多个接线板串接供电"),
("03_clutter","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/a8b3960a-1eeb-4032-8ca9-bb61d2f6299e.png","other","实验用品堆放凌乱"),
("04_open_reagent","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/8fb82cb7-5020-4af8-935a-9f80adbac663.png","reagent_management","试剂瓶开口放置"),
("05_power_strip","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/546b3180-905b-46b0-815a-7cd0ab9ba8ca.png","other","电源插座未固定，多个接线板串接供电"),
("06_food","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/64dc49e5-5329-4edf-bcf0-a212dcd2e718.png","food_or_drink","实验室存放和烧煮食物、饮食"),
("07_waste_reagent","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/dbdec1ef-0a64-4f50-abe1-b2b4527983c6.png","reagent_management","废旧试剂积累多，开口存放，无标签"),
("08_power_strip","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/1dc0eed1-112a-4db6-ba3f-5640f1be179e.png","other","电源插座未固定，多个接线板串接供电"),
("09_liquid_no_label","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/e3eeb64c-f55d-4618-a49c-ad4e643dd7d4.png","reagent_management","液体无标签"),
("10_bottle_no_name","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/2f484f0a-abfb-4c3e-a9c8-b241816b53b4.png","reagent_management","瓶装液体未标注名称"),
("11_gas_cylinder","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/18255030-8ee0-4692-8bff-4f0a604b86ab.png","other","气瓶缺状态卡"),
("12_passage_blocked","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/04b39026-3992-494a-b972-6f7c6b9f38b8.png","spill_or_obstruction","通道有障碍"),
("13_power_strip","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/404237f4-42c1-4895-a0dc-b006a22babb2.png","other","插排串联"),
("14_messy_desk","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/e8f5e264-7554-48d8-bcec-c8101573c724.png","other","桌面乱"),
("15_too_much_oil","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/87824eaa-50ed-4436-bf1e-f140501c6535.png","other","油品太多"),
("16_clutter","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/65f06517-6780-4b19-aad0-d1af2fad4727.png","other","有杂物"),
("17_no_inventory","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/983cb901-89fd-4b22-959c-e6712c9a31db.png","reagent_management","化学试剂没有目录"),
("18_dirty_floor","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/7b2c6264-fdd3-4287-81ea-5086bb0db263.png","other","地面脏、插排串联"),
("19_bottle_no_label","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/b4933791-5fce-4a8e-bec6-e44c92058154.png","reagent_management","瓶装液体无标签"),
("20_strip_desk","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/e1966b12-595f-4c73-9d57-251476d7fcc7.png","other","插排串联、插排放在地上、桌面乱"),
("21_bottle_no_label","/_upload/article/images/e0/35/3556c60045feb6230dd00103d592/1b48f44c-be28-46f9-bfb9-4dde5e6c7b53.png","reagent_management","瓶装液体无标签"),
]
OUT.mkdir(parents=True, exist_ok=True)
REPORT.mkdir(parents=True, exist_ok=True)
rows=[]
for sid,rel,risk,desc in items:
    url=BASE+rel
    ext=Path(rel).suffix
    path=OUT/f"{sid}{ext}"
    res=requests.get(url,headers={"User-Agent":"Mozilla/5.0 LabSafetyResearch/1.0"},timeout=60)
    res.raise_for_status(); path.write_bytes(res.content)
    rows.append({"sample_id":sid,"file_path":str(path.relative_to(ROOT)),"source_url":url,"source_page":"https://cj.upc.edu.cn/2025/0702/c21468a465424/page.htm","risk_type":risk,"evidence":desc,"license":"学校通报公开页面；未明确开放许可，仅作研究评测候选，发布前需确认授权","adjudication":"source_label_pending_human_review"})
with (REPORT/"metadata.csv").open("w",encoding="utf-8-sig",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
font=ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc",15)
tw,th,lh=300,220,50
for batch,start in enumerate(range(0,len(rows),20),1):
    subset=rows[start:start+20]; sheet=Image.new("RGB",(tw*5,(th+lh)*4),"white"); draw=ImageDraw.Draw(sheet)
    for i,row in enumerate(subset):
        im=Image.open(ROOT/row["file_path"]).convert("RGB"); im.thumbnail((tw,th)); x=(i%5)*tw; y=(i//5)*(th+lh); sheet.paste(im,(x+(tw-im.width)//2,y+(th-im.height)//2)); draw.rectangle((x,y+th,x+tw,y+th+lh),fill="#111827"); draw.text((x+5,y+th+4),f"{row['sample_id']} {row['risk_type']}",font=font,fill="white"); draw.text((x+5,y+th+26),row["evidence"][:24],font=font,fill="#cbd5e1")
    sheet.save(REPORT/f"contact_{batch:02d}.jpg",quality=90)
print(len(rows))
