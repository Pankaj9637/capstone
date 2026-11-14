from pathlib import Path
import fitz

storage_dir = Path("storage/scraped_pdfs")
k_dir = Path("knowledge/pdfs")

stubs = []
for f in k_dir.glob("*.md"):
    text = f.read_text(encoding="utf-8", errors="ignore")
    if "Total pages:" in text or len(text.strip().split()) < 30:
        stubs.append(f)

print(f"Total stubs: {len(stubs)}")
stub_pages = 0
single_or_short = []
for s in stubs:
    orig_name = None
    for line in s.read_text(encoding="utf-8", errors="ignore").splitlines():
        if "File name:" in line and "`" in line:
            orig_name = line.split("`")[1]
            break
        if line.startswith("url:"):
            orig_name = line.split("/")[-1].strip('"').strip("'")
            break
    if orig_name and (storage_dir / orig_name).exists():
        pdf = storage_dir / orig_name
        doc = fitz.open(pdf)
        pgs = len(doc)
        stub_pages += pgs
        if pgs <= 3:
            single_or_short.append((orig_name, pgs, s))
        print(f"  {pgs:2d} pgs: {orig_name}")
        doc.close()
    else:
        print(f"  [?] {s.name}")

print(f"Total pages across all 50 stubs: {stub_pages}")
print(f"Short documents (1-3 pages): {len(single_or_short)}")
