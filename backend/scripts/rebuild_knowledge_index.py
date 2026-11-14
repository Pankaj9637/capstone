"""Rebuild manifest.json and INDEX.md for the refined MSSU Knowledge Base."""

import os
import re
import sys
import json
from datetime import datetime, timezone
from pathlib import Path

# Ensure UTF-8 output on Windows console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

workspace_dir = Path(__file__).resolve().parent.parent.parent
knowledge_dir = workspace_dir / "knowledge"
knowledege_dir = workspace_dir / "knowledege"
now_iso = datetime.now(timezone.utc).isoformat()

def build_manifest():
    manifest = []
    
    # 1. HTML pages in knowledge/
    for md_file in sorted(knowledge_dir.glob("*.md")):
        if md_file.name in ("INDEX.md", "README.md"):
            continue
        content = md_file.read_text(encoding="utf-8", errors="ignore")
        title = md_file.stem.replace("-", " ").title()
        url = f"https://mssu.ac.in/{md_file.stem}"
        category = "general-notifications"
        for line in content.splitlines()[:20]:
            if line.startswith("title:"):
                title = line.replace("title:", "").strip(' "\'')
            elif line.startswith("url:"):
                url = line.replace("url:", "").strip(' "\'')
            elif line.startswith("category:"):
                category = line.replace("category:", "").strip(' "\'')
        
        words = len(content.split())
        chars = len(content)
        manifest.append({
            "filename": md_file.name,
            "title": title,
            "url": url,
            "category": category,
            "doc_type": "html",
            "word_count": words,
            "character_count": chars
        })

    # 2. PDF documents in knowledge/pdfs/
    pdfs_dir = knowledge_dir / "pdfs"
    for md_file in sorted(pdfs_dir.glob("*.md")):
        content = md_file.read_text(encoding="utf-8", errors="ignore")
        title = md_file.stem.replace("pdf-", "").replace("-", " ").title()
        url = f"https://mssu.ac.in/wp-content/uploads/{md_file.name}"
        category = "acts-regulations-and-orders"
        doc_type = "pdf"
        page_count = 1
        for line in content.splitlines()[:20]:
            if line.startswith("title:"):
                title = line.replace("title:", "").strip(' "\'')
            elif line.startswith("url:"):
                url = line.replace("url:", "").strip(' "\'')
            elif line.startswith("category:"):
                category = line.replace("category:", "").strip(' "\'')
            elif line.startswith("page_count:"):
                try:
                    page_count = int(line.replace("page_count:", "").strip())
                except Exception:
                    pass

        words = len(content.split())
        chars = len(content)
        manifest.append({
            "filename": f"pdfs/{md_file.name}",
            "title": title,
            "url": url,
            "category": category,
            "doc_type": "pdf",
            "page_count": page_count,
            "word_count": words,
            "character_count": chars
        })

    print(f"Total manifest entries: {len(manifest)} ({sum(1 for m in manifest if m['doc_type'] == 'html')} HTML + {sum(1 for m in manifest if m['doc_type'] == 'pdf')} PDFs)")
    
    # Save manifest.json
    manifest_json = json.dumps(manifest, indent=2, ensure_ascii=False)
    (knowledge_dir / "manifest.json").write_text(manifest_json, encoding="utf-8")
    (knowledege_dir / "manifest.json").write_text(manifest_json, encoding="utf-8")

    # Generate INDEX.md
    categories = {}
    for item in manifest:
        cat = item["category"]
        categories.setdefault(cat, []).append(item)

    total_words = sum(m.get("word_count", 0) for m in manifest)
    total_docs = len(manifest)
    pdf_count = sum(1 for m in manifest if m['doc_type'] == 'pdf')
    html_count = total_docs - pdf_count

    index_md = [
        "# MSSU Knowledge Base Index",
        "",
        "> **Source:** Maharashtra State Skills University (https://mssu.ac.in)  ",
        f"> **Total Documents:** {total_docs:,} ({html_count} HTML Web Pages + {pdf_count} Academic/Administrative PDF Documents)  ",
        f"> **Total Words:** {total_words:,}  ",
        f"> **Tenders & Commercial Quotations:** Completely excluded from Knowledge Base  ",
        f"> **Parsers:** PyMuPDF Fast Structured Parser (Digital PDFs) + IBM Docling Vision OCR (Scanned Notices)  ",
        f"> **Updated:** {now_iso[:10]}  ",
        "",
        "This knowledge base contains clean, structured Markdown files for Retrieval-Augmented Generation (RAG) pipelines.",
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
    (knowledege_dir / "INDEX.md").write_text(index_content, encoding="utf-8")
    print("INDEX.md and manifest.json synchronized successfully in knowledge/ and knowledege/!")

if __name__ == "__main__":
    build_manifest()
