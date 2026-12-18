from pathlib import Path
import requests
import fitz

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
OUT = ROOT / "reports" / "real_ehs_pdfs"
SOURCES = {
    "nefu_20251203": "https://elab.nefu.edu.cn/lx20251203.pdf",
    "nefu_20250708": "https://elab.nefu.edu.cn/lx20250708.pdf",
    "nefu_20250929": "https://elab.nefu.edu.cn/lx20250929.pdf",
    "nefu_20240914": "https://elab.nefu.edu.cn/lx20240914.pdf",
    "nefu_20250429": "https://elab.nefu.edu.cn/hz20250429.pdf",
    "nefu_2021": "https://elab.nefu.edu.cn/hzc.pdf",
    "bucea_2025": "https://gzc.bucea.edu.cn/docs/2025-12/9fc38291b64945ba84b25c9668393ebe.pdf",
    "upc_202510": "https://cj.upc.edu.cn/_upload/article/files/38/95/3667107c404fb77096a0333cb460/b7b83f85-3a56-40bf-9fc7-882ce63290b4.pdf",
    "nefu_sm_20240914": "https://elab.nefu.edu.cn/sm20240914.pdf",
    "nefu_sm_20250929": "https://elab.nefu.edu.cn/sm20250929.pdf",
    "nefu_mat_20240619": "https://elab.nefu.edu.cn/cl6190705pdf.pdf",
    "shu_2023_06": "https://sbc.shu.edu.cn/616.pdf",
    "upc_mechatronic_2025": "https://cmee.upc.edu.cn/_upload/article/files/75/f2/4cb842624a9ebf3921f5650a580a/65ef88a6-9d9d-43dc-ac74-70b5bc7fd15c.pdf",
}
for name, url in SOURCES.items():
    folder = OUT / name
    folder.mkdir(parents=True, exist_ok=True)
    pdf_path = folder / "source.pdf"
    try:
        res = requests.get(url, headers={"User-Agent": "Mozilla/5.0 LabSafetyResearch/1.0"}, timeout=120)
        res.raise_for_status()
        pdf_path.write_bytes(res.content)
    except Exception as exc:
        print(name, "SKIP", exc)
        continue
    doc = fitz.open(pdf_path)
    for i, page in enumerate(doc, 1):
        pix = page.get_pixmap(matrix=fitz.Matrix(1.6, 1.6), alpha=False)
        pix.save(folder / f"page_{i:02d}.png")
    print(name, len(doc))
