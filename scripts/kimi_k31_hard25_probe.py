import base64, csv, json, os, re, time
from pathlib import Path
import requests

ROOT=Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
OUT=ROOT/"reports/real_ehs_blind_v2_adjudication"
hard=list(csv.DictReader((OUT/"kimi_hard_disagreements.csv").open(encoding="utf-8-sig")))
first={r["sample_id"]:r for r in csv.DictReader((ROOT/"reports/real_ehs_blind_v2_candidates/first_pass_labels.csv").open(encoding="utf-8-sig"))}
out=OUT/"kimi_k31pro_hard25.jsonl"
key=os.environ["KIMI_CODE_API_KEY"]
prompt=("你是资深实验室安全专家，独立复核这张图。只能凭图内可见证据，"
        "判 yes=明确可见风险，partial=部分线索/需背景，no=图内看不出或只能猜。"
        "risk_type 只能取 flammable_near_heat/food_or_drink/ppe_missing/reagent_management/spill_or_obstruction/other（no留空）。"
        "输出一个JSON：{\"visual_status\":\"yes|partial|no\",\"risk_type\":\"...\",\"evidence\":\"...\",\"confidence\":\"high|medium|low\"}，不要其它文字。")
with out.open("w",encoding="utf-8") as f:
 for row in hard:
  sid=row["sample_id"]; p=ROOT/first[sid]["file_path"]
  b64=base64.b64encode(p.read_bytes()).decode()
  r=requests.post("https://api.kimi.com/coding/v1/chat/completions",headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},json={"model":"k3.1-pro","messages":[{"role":"user","content":[{"type":"text","text":prompt},{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+b64}}]}],"max_tokens":700,"reasoning_effort":"none","temperature":0.6,"stream":False},timeout=300)
  try:
   txt=r.json().get("choices",[{}])[0].get("message",{}).get("content","")
  except Exception: txt=""
  m=re.search(r"\{.*\}",txt,re.S); parsed=None
  if m:
   try: parsed=json.loads(m.group(0))
   except Exception: pass
  f.write(json.dumps({"sample_id":sid,"first":row["first"],"second":row["second"],"kimi_for_coding":row["kimi"],"k31pro":parsed,"raw":txt,"status":r.status_code},ensure_ascii=False)+"\n")
  print(sid,r.status_code,(parsed or {}).get("visual_status"),(parsed or {}).get("risk_type"))
