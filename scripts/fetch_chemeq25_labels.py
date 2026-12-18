import concurrent.futures
import json
from pathlib import Path
import requests

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
DATA = ROOT / "data/chemeq25_clean"
REPORT = ROOT / "reports/chemeq25"
FOLDERS = {
    "train": "692f55bb-f16f-40a7-a32c-78ab84b3c760",
    "valid": "50fea4ee-aa1b-45bc-b481-4e1a1c179225",
    "test": "9245d70f-da77-4ffd-b0e6-f704f1228691",
}
meta = requests.get("https://data.mendeley.com/public-api/datasets/zptphkynt6", timeout=60).json()
jobs = []
for split, folder in FOLDERS.items():
    existing = {p.stem.lower() for p in (DATA / split / "images").glob("*.jpg")}
    for file in meta["files"]:
        if file["folder_id"] != folder:
            continue
        stem = Path(file["filename"]).stem.lower()
        if stem in existing:
            jobs.append((split, file))

def download(job):
    split, file = job
    url = file["content_details"]["download_url"]
    res = requests.get(url, timeout=60)
    res.raise_for_status()
    dest = DATA / split / "labels" / f"{Path(file['filename']).stem}.txt"
    dest.write_bytes(res.content)
    return split, dest.name, len(res.content)

counts = {s: 0 for s in FOLDERS}
bytes_count = 0
with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
    for split, name, size in pool.map(download, jobs):
        counts[split] += 1
        bytes_count += size
print(counts, bytes_count)
