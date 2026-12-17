from pathlib import Path
import pymupdf

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\real_ehs_pdfs")
for folder in ROOT.iterdir():
    if not folder.is_dir():
        continue
    pdf = folder / "source.pdf"
    if not pdf.exists():
        continue
    out = folder / "embedded"
    out.mkdir(exist_ok=True)
    doc = pymupdf.open(pdf)
    count = 0
    for page_no, page in enumerate(doc, 1):
        for img in page.get_images(full=True):
            xref = img[0]
            try:
                data = doc.extract_image(xref)
            except Exception:
                continue
            ext = data.get("ext", "png")
            path = out / f"p{page_no:02d}_{count:03d}.{ext}"
            path.write_bytes(data["image"])
            count += 1
    print(folder.name, count)
