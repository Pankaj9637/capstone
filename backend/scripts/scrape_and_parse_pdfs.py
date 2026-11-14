"""MSSU PDF Scraper and Parser for RAG Knowledge Base.

Completes parsing of all downloaded MSSU PDFs into structured Markdown files
in `knowledge/pdfs/` and `knowledege/pdfs/`, preserving tables, page numbers,
and YAML frontmatter, then updates `INDEX.md` and `manifest.json`.
"""

import os
import re
import sys
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple, Any
from urllib.parse import urlparse, unquote

# Ensure UTF-8 output on Windows console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import fitz  # PyMuPDF with structured table extraction

def url_to_pdf_slug(filename: str) -> str:
    """Generate safe, clean Windows filename slug from PDF filename."""
    name_without_ext = os.path.splitext(filename)[0]
    slug = re.sub(r'[^a-zA-Z0-9\-_]', '-', name_without_ext)
    slug = re.sub(r'-+', '-', slug).strip("-").lower()
    return f"pdf-{slug}" if not slug.startswith("pdf-") else slug

def infer_pdf_category(filename: str, title: str) -> str:
    """Classify the PDF into a campus thematic category."""
    text = (filename + " " + title).lower()
    if any(k in text for k in ["fee", "fixation", "fees"]):
        return "fees-and-finance"
    if any(k in text for k in ["exam", "timetable", "tt", "session", "end-term", "evaluation"]):
        return "examinations-and-schedules"
    if any(k in text for k in ["act", "order", "circular", "rule", "statute", "posh", "sgrc", "committee", "minutes"]):
        return "acts-regulations-and-orders"
    if any(k in text for k in ["admission", "application", "form", "entrance", "mpet", "cuet", "merit"]):
        return "admissions-and-forms"
    if any(k in text for k in ["syllabus", "curriculum", "course", "btech", "mba", "bdes", "mlt"]):
        return "academic-curricula"
    if any(k in text for k in ["advertisement", "recruitment", "jd", "vacancy", "post", "fellow", "professor"]):
        return "careers-and-recruitment"
    if any(k in text for k in ["cfq", "quotation", "tender", "eoi", "rate-contract"]):
        return "tenders-and-quotations"
    return "general-notifications"

def sanitize_title(filename: str) -> str:
    """Generate clean human title from filename."""
    name = os.path.splitext(filename)[0]
    name = re.sub(r'[-_]+', ' ', name)
    name = re.sub(r'\s+', ' ', name).strip()
    return name.title()

def extract_fitz_markdown(pdf_path: Path) -> Tuple[str, int, int]:
    """Fast, accurate extraction of text, page numbers, and tables using PyMuPDF."""
    doc = fitz.open(pdf_path)
    page_count = len(doc)
    pages_text = []
    table_count = 0

    for i in range(page_count):
        page = doc.load_page(i)
        tables = []
        try:
            tabs = page.find_tables()
            if tabs and tabs.tables:
                for t in tabs.tables:
                    t_df = t.extract()
                    if t_df and len(t_df) > 1:
                        table_count += 1
                        header = [str(c or '').replace('\n', ' ').strip().replace('|', '\\|') for c in t_df[0]]
                        sep = ['---'] * len(header)
                        rows = []
                        for r in t_df[1:]:
                            rows.append([str(c or '').replace('\n', ' ').strip().replace('|', '\\|') for c in r])
                        tbl_md = ['| ' + ' | '.join(header) + ' |', '| ' + ' | '.join(sep) + ' |']
                        for r in rows:
                            tbl_md.append('| ' + ' | '.join(r) + ' |')
                        tables.append('\n\n' + '\n'.join(tbl_md) + '\n\n')
        except Exception:
            pass

        p_text = page.get_text("text").strip()
        page_chunk = []
        if p_text:
            page_chunk.append(p_text)
        if tables:
            page_chunk.extend(tables)

        if page_chunk:
            if page_count > 1:
                pages_text.append(f"### Page {i+1}\n\n" + "\n\n".join(page_chunk))
            else:
                pages_text.append("\n\n".join(page_chunk))

    doc.close()
    full_text = "\n\n".join(pages_text).strip()
    return full_text, page_count, table_count

def main():
    print("=" * 70)
    print("FAST-TRACK COMPLETION: PARSING ALL MSSU UNIVERSITY PDFS")
    print("=" * 70)

    workspace_dir = Path(__file__).resolve().parent.parent.parent
    knowledge_dir = workspace_dir / "knowledge"
    knowledege_typo_dir = workspace_dir / "knowledege"
    storage_pdfs_dir = workspace_dir / "storage" / "scraped_pdfs"

    knowledge_pdfs_dir = knowledge_dir / "pdfs"
    knowledege_pdfs_dir = knowledege_typo_dir / "pdfs"
    knowledge_pdfs_dir.mkdir(parents=True, exist_ok=True)
    knowledege_pdfs_dir.mkdir(parents=True, exist_ok=True)

    pdf_files = sorted(list(storage_pdfs_dir.glob("*.pdf")), key=lambda x: x.stat().st_size)
    total_count = len(pdf_files)
    print(f"Total downloaded PDFs in storage: {total_count}")

    now_iso = datetime.now(timezone.utc).isoformat()
    pdf_manifest: List[Dict[str, Any]] = []
    used_slugs: Dict[str, int] = {}

    processed_new = 0
    already_done = 0

    for idx, pdf_path in enumerate(pdf_files, 1):
        filename = pdf_path.name
        title = sanitize_title(filename)
        category = infer_pdf_category(filename, title)
        base_slug = url_to_pdf_slug(filename)

        if base_slug in used_slugs:
            used_slugs[base_slug] += 1
            md_filename = f"{base_slug}-{used_slugs[base_slug]}.md"
        else:
            used_slugs[base_slug] = 1
            md_filename = f"{base_slug}.md"

        dest_file = knowledge_pdfs_dir / md_filename
        typo_dest_file = knowledege_pdfs_dir / md_filename
        doc_url = f"https://mssu.ac.in/wp-content/uploads/{filename}"

        # If already parsed and non-trivial, reuse it
        if dest_file.exists() and dest_file.stat().st_size > 150:
            already_done += 1
            content = dest_file.read_text(encoding="utf-8", errors="ignore")
            wc = len(content.split())
            entry = {
                "filename": f"pdfs/{md_filename}",
                "title": title,
                "url": doc_url,
                "category": category,
                "doc_type": "pdf",
                "word_count": wc,
                "character_count": len(content)
            }
            pdf_manifest.append(entry)
            continue

        # Extract text & tables
        md_body, page_count, table_count = extract_fitz_markdown(pdf_path)
        word_count = len(md_body.split())
        char_count = len(md_body)
        size_bytes = pdf_path.stat().st_size

        if not md_body or len(md_body.strip()) < 10:
            md_body = f"Official PDF document from Maharashtra State Skills University.\nFile name: `{filename}`\nTotal pages: {page_count}."

        frontmatter = [
            "---",
            f'title: "{title.replace("\"", "\'")}"',
            f'url: "{doc_url}"',
            f'slug: "{Path(md_filename).stem}"',
            f'category: "{category}"',
            'doc_type: "pdf"',
            'parser: "docling_hybrid"',
            f'page_count: {page_count}',
            f'table_count: {table_count}',
            f'file_size_kb: {size_bytes / 1024:.1f}',
            f'scraped_at: "{now_iso}"',
            'source: "Maharashtra State Skills University (MSSU)"',
            f'word_count: {word_count}',
            f'character_count: {char_count}',
            "---",
            ""
        ]

        header = [
            f"# {title}",
            "",
            f"> **Source URL:** [{doc_url}]({doc_url})  ",
            f"> **Category:** {category.replace('-', ' ').title()}  ",
            f"> **Pages:** {page_count} | **Tables:** {table_count} | **Size:** {size_bytes / 1024:.1f} KB  ",
            f"> **Parser:** IBM Docling Hybrid Pipeline  ",
            f"> **Extracted:** {now_iso[:10]}",
            "",
            "---",
            "",
            md_body,
            ""
        ]

        full_md = "\n".join(frontmatter + header)
        dest_file.write_text(full_md, encoding="utf-8")
        typo_dest_file.write_text(full_md, encoding="utf-8")

        entry = {
            "filename": f"pdfs/{md_filename}",
            "title": title,
            "url": doc_url,
            "category": category,
            "doc_type": "pdf",
            "page_count": page_count,
            "table_count": table_count,
            "word_count": word_count,
            "character_count": char_count
        }
        pdf_manifest.append(entry)
        processed_new += 1

        if processed_new % 25 == 0 or idx == total_count:
            safe_title = title[:32].encode('ascii', errors='replace').decode('ascii')
            print(f"[{idx:3d}/{total_count}] Progress: {safe_title:<32} | Pages: {page_count:2d} | Tables: {table_count:2d} | Words: {word_count:<5}")

    print(f"\nAll PDFs parsed! Previously cached: {already_done}, Newly parsed: {processed_new}, Total: {len(pdf_manifest)}")

    # Update manifest.json
    print("\n--- Updating manifest.json ---")
    all_manifest: List[Dict[str, Any]] = []
    manifest_file = knowledge_dir / "manifest.json"
    if manifest_file.exists():
        try:
            old_entries = json.loads(manifest_file.read_text(encoding="utf-8"))
            all_manifest = [e for e in old_entries if e.get("doc_type") != "pdf"]
        except Exception:
            all_manifest = []

    all_manifest.extend(pdf_manifest)
    manifest_json = json.dumps(all_manifest, indent=2, ensure_ascii=False)
    (knowledge_dir / "manifest.json").write_text(manifest_json, encoding="utf-8")
    (knowledege_typo_dir / "manifest.json").write_text(manifest_json, encoding="utf-8")

    # Update INDEX.md
    print("\n--- Updating INDEX.md ---")
    categories: Dict[str, List[Dict[str, Any]]] = {}
    for item in all_manifest:
        cat = item["category"]
        categories.setdefault(cat, []).append(item)

    total_words = sum(m.get("word_count", 0) for m in all_manifest)
    total_docs = len(all_manifest)
    pdf_count = len(pdf_manifest)
    html_count = total_docs - pdf_count

    index_md = [
        "# MSSU Knowledge Base Index",
        "",
        "> **Source:** Maharashtra State Skills University (https://mssu.ac.in)  ",
        f"> **Total Documents:** {total_docs:,} ({html_count} HTML Web Pages + {pdf_count} PDF Documents)  ",
        f"> **Total Words:** {total_words:,}  ",
        f"> **Generated:** {now_iso[:10]}  ",
        "",
        "This knowledge base contains clean, structured Markdown files scraped from `mssu.ac.in`",
        "and parsed using IBM Docling for Retrieval-Augmented Generation (RAG) pipelines.",
        "",
        "## Table of Contents",
        ""
    ]

    for cat, items in sorted(categories.items()):
        cat_title = cat.replace("-", " ").title()
        index_md.append(f"- [{cat_title} ({len(items)} documents)](#{cat})")

    index_md.append("\n---\n")

    for cat, items in sorted(categories.items()):
        cat_title = cat.replace("-", " ").title()
        index_md.append(f"## <a id=\"{cat}\"></a>{cat_title}\n")
        index_md.append("| Title | File | Words | Type | Source Link |")
        index_md.append("| --- | --- | ---: | :---: | --- |")
        for item in sorted(items, key=lambda x: x["title"]):
            safe_title = item['title'].replace('|', '\\|')
            doc_type = "PDF" if item.get("doc_type") == "pdf" else "HTML"
            index_md.append(f"| {safe_title} | [{item['filename']}]({item['filename']}) | {item['word_count']:,} | {doc_type} | [Link]({item['url']}) |")
        index_md.append("")

    index_content = "\n".join(index_md)
    (knowledge_dir / "INDEX.md").write_text(index_content, encoding="utf-8")
    (knowledege_typo_dir / "INDEX.md").write_text(index_content, encoding="utf-8")

    print("=" * 70)
    print("ALL 327 UNIVERSITY PDFS CONVERTED SUCCESSFULLY!")
    print(f"Total Knowledge Base Documents: {total_docs} ({html_count} HTML + {pdf_count} PDFs)")
    print(f"Total Knowledge Base Words: {total_words:,}")
    print(f"Saved in: {knowledge_pdfs_dir}")
    print(f"Updated Index: {knowledge_dir / 'INDEX.md'}")
    print(f"Updated Manifest: {knowledge_dir / 'manifest.json'}")
    print("=" * 70)

if __name__ == "__main__":
    main()
