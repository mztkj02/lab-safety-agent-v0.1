import csv
import hashlib
import json
import shutil
from pathlib import Path
from PIL import Image
import numpy as np

ROOT=Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
SRC=ROOT/"reports/real_ehs_pdfs"
OUT=ROOT/"data/real_ehs_blind_v1"
REPORT=ROOT/"reports/real_ehs_blind_v1"
SOURCES={
 "nefu_sm_20240914":"https://elab.nefu.edu.cn/sm20240914.pdf",
 "nefu_sm_20250929":"https://elab.nefu.edu.cn/sm20250929.pdf",
 "nefu_mat_20240619":"https://elab.nefu.edu.cn/cl6190705pdf.pdf",
}
items=[
 ("nefu_sm_20240914","p03_000.jpeg","reagent_management","化学品标签腐蚀/脱落"),
 ("nefu_sm_20240914","p03_002.jpeg","reagent_management","化学品存放/标签问题"),
 ("nefu_sm_20240914","p03_006.jpeg","flammable_near_heat","加热设备上放置物品、堵塞通风口"),
 ("nefu_sm_20240914","p03_007.jpeg","flammable_near_heat","加热设备上放置物品、堵塞通风口"),
 ("nefu_sm_20240914","p03_008.jpeg","reagent_management","液体容器随地存放"),
 ("nefu_sm_20240914","p04_015.jpeg","reagent_management","化学品存储不规范"),
 ("nefu_sm_20240914","p04_016.jpeg","reagent_management","试剂瓶标签问题"),
 ("nefu_sm_20240914","p04_021.jpeg","reagent_management","液体容器无标签"),
 ("nefu_sm_20250929","p04_005.jpeg","reagent_management","试剂柜/化学品存放问题"),
 ("nefu_sm_20250929","p04_007.jpeg","reagent_management","化学品叠放/存储不规范"),
 ("nefu_sm_20250929","p05_008.jpeg","reagent_management","试剂柜存放问题"),
 ("nefu_sm_20250929","p05_009.jpeg","reagent_management","实验台试剂/样品容器问题"),
 ("nefu_sm_20250929","p05_010.jpeg","reagent_management","化学品存储不规范"),
 ("nefu_sm_20250929","p05_014.jpeg","flammable_near_heat","烘箱周围堆放物品"),
 ("nefu_sm_20250929","p06_023.jpeg","reagent_management","试剂柜/化学品问题"),
 ("nefu_sm_20250929","p06_027.jpeg","reagent_management","试剂柜/化学品问题"),
 ("nefu_sm_20250929","p07_033.jpeg","reagent_management","试剂柜/化学品问题"),
 ("nefu_mat_20240619","p04_003.jpeg","flammable_near_heat","烘箱内堆放物品/堵塞通风口"),
 ("nefu_mat_20240619","p04_005.jpeg","flammable_near_heat","高温设备周围堆放可燃物"),
]

def dhash(path):
 im=Image.open(path).convert("L").resize((17,16),Image.Resampling.LANCZOS)
 a=np.asarray(im,dtype=np.uint8)
 return (a[:,1:]>a[:,:-1]).flatten()

previous=[]
for folder in [ROOT/"data/real_ehs_curated",ROOT/"data/real_ehs_upc_2025"]:
 for p in folder.glob("*"):
  if p.suffix.lower() in {".jpg",".jpeg",".png"}: previous.append((p,dhash(p)))
if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True,exist_ok=True); REPORT.mkdir(parents=True,exist_ok=True)
rows=[]; excluded=[]
for i,(source,name,risk,evidence) in enumerate(items,1):
 src=SRC/source/"embedded"/name
 if not src.exists(): continue
 h=dhash(src)
 if any(np.sum(h!=old)<=2 for _,old in previous):
  excluded.append({"image":str(src),"reason":"near-duplicate of previously used EHS image"}); continue
 dest=OUT/f"blind_{i:03d}_{source}_{src.stem}{src.suffix}"
 shutil.copy2(src,dest)
 rows.append({"sample_id":dest.stem,"file_path":str(dest.relative_to(ROOT)),"split":"blind_v1","risk_type":risk,"severity":"medium","evidence":evidence,"location":"实验室","source_url":SOURCES[source],"sha256":hashlib.sha256(dest.read_bytes()).hexdigest(),"notes":"全新来源；冻结后只跑一次"})
labels=ROOT/"reports/risk_parallel/real_ehs_blind_v1_labels.csv"
with labels.open("w",encoding="utf-8-sig",newline="") as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
(REPORT/"manifest.json").write_text(json.dumps({"frozen_at":"2026-12-18","images":rows,"excluded":excluded,"protocol":"source-labeled, visually screened, run once after code freeze"},ensure_ascii=False,indent=2),encoding="utf-8")
print(len(rows),len(excluded))
