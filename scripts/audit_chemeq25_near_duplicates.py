import json
from pathlib import Path
import numpy as np
from PIL import Image

ROOT=Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
DATA=ROOT/"data/chemeq25_v3_clean"
OUT=ROOT/"reports/chemeq25_v3/near_duplicate_audit.json"

def dhash(path):
 im=Image.open(path).convert("L").resize((17,16),Image.Resampling.LANCZOS)
 a=np.asarray(im,dtype=np.uint8)
 return (a[:,1:]>a[:,:-1]).flatten()

splits={}
for split in ["train","valid","test"]:
 rows=[]
 for p in (DATA/split/"images").glob("*.jpg"):
  rows.append((p,dhash(p)))
 splits[split]=rows
 print(split,len(rows))

def packed(rows):
 return np.packbits(np.stack([r[1] for r in rows]),axis=1)

train_val=packed(splits["train"]+splits["valid"])
test=packed(splits["test"])
# xor + popcount via lookup
lut=np.array([bin(i).count("1") for i in range(256)],dtype=np.uint8)
counts={2:0,5:0,8:0,16:0}
examples=[]
for i,(p,h) in enumerate(splits["test"]):
 dist=np.sum(lut[np.bitwise_xor(test[i:i+1],train_val)],axis=1)
 md=int(dist.min())
 for t in counts:
  if md<=t: counts[t]+=1
 if md<=5:
  j=int(dist.argmin()); examples.append({"test":p.name,"nearest":str((splits["train"]+splits["valid"])[j][0]),"dhash_distance":md})
report={"test_images":len(splits["test"]),"near_duplicate_counts":counts,"examples":examples[:50]}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report["near_duplicate_counts"],ensure_ascii=False))
