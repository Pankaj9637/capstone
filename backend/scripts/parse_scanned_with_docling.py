"""Docling OCR Parser for Scanned University Documents.

Parses scanned PDFs (fee notices, exam timetables, academic calendars, orders)
using IBM Docling, converting them into structured Markdown tables and headings.
"""

import os
import re
import sys
import json
import time
from datetime import datetime, timezone
from pathlib import Path

# Ensure UTF-8 output on Windows console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.pipeline_options import PdfPipelineOptions, TableFormerMode
from docling.datamodel.base_models import InputFormat

workspace_dir = Path(__file__).resolve().parent.parent.parent
knowledge_dir = workspace_dir / "knowledge"
knowledege_dir = workspace_dir / "knowledege"
storage_pdfs_dir = workspace_dir / "storage" / "scraped_pdfs"
knowledge_pdfs_dir = knowledge_dir / "pdfs"
knowledege_pdfs_dir = knowledege_dir / "pdfs"


def get_stubs_to_parse():
    stubs = []
    for f in sorted(knowledge_pdfs_dir.glob("*.md")):
        text = f.read_text(encoding="utf-8", errors="ignore")
        if "Total pages:" in text or len(text.strip().split()) < 30:
            orig_name = None
            for line in text.splitlines():
                if "File name:" in line and "`" in line:
                    orig_name = line.split("`")[1]
                    break
                if line.startswith("url:"):
                    orig_name = line.split("/")[-1].strip('"').strip("'")
                    break
            if orig_name and (storage_pdfs_dir / orig_name).exists():
                pdf_path = storage_pdfs_dir / orig_name
                import fitz
                doc = fitz.open(pdf_path)
                pgs = len(doc)
                doc.close()
                stubs.append((pdf_path, pgs, f))
    
    # Sort by page count ascending so short documents finish first
    stubs.sort(key=lambda x: x[1])
    return stubs


def main(max_docs: int = 15):
    print("=" * 70)
    print("DOCLING OCR PARSER FOR SCANNED UNIVERSITY DOCUMENTS")
    print("=" * 70)

    stubs = get_stubs_to_parse()
    print(f"Total stub documents needing Docling parsing: {len(stubs)}")
    target_stubs = stubs[:max_docs]
    print(f"Processing this batch: {len(target_stubs)} documents")

    # Configure optimized pipeline with TableFormer and 8 threads
    opts = PdfPipelineOptions()
    opts.accelerator_options.num_threads = 8
    opts.table_structure_options.mode = TableFormerMode.FAST
    opts.do_picture_classification = False
    opts.do_picture_description = False

    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=opts)
        }
    )

    now_iso = datetime.now(timezone.utc).isoformat()
    parsed_count = 0

    for idx, (pdf_path, pgs, md_file) in enumerate(target_stubs, 1):
        filename = pdf_path.name
        t0 = time.time()
        print(f"\n[{idx}/{len(target_stubs)}] Parsing '{filename}' ({pgs} pgs)...")

        try:
            conv_res = converter.convert(pdf_path)
            extracted_md = conv_res.document.export_to_markdown()
            dt = time.time() - t0

            if not extracted_md or len(extracted_md.strip()) < 20:
                print(f"  [!] Extracted minimal content ({len(extracted_md)} chars), skipping.")
                continue

            words = len(extracted_md.split())
            chars = len(extracted_md)
            print(f"  [+] Success in {dt:.1f}s: {words} words, {chars} characters extracted!")

            # Read existing frontmatter
            old_content = md_file.read_text(encoding="utf-8", errors="ignore")
            title = filename.replace(".pdf", "").replace("-", " ").title()
            for line in old_content.splitlines()[:15]:
                if line.startswith("title:"):
                    title = line.replace("title:", "").strip(' "\'')
                    break

            frontmatter = [
                "---",
                f'title: "{title}"',
                f'url: "https://mssu.ac.in/wp-content/uploads/{filename}"',
                f'slug: "{md_file.stem}"',
                f'category: "acts-regulations-and-orders"',
                'doc_type: "pdf"',
                'parser: "ibm_docling_ocr"',
                f'page_count: {pgs}',
                f'word_count: {words}',
                f'character_count: {chars}',
                f'scraped_at: "{now_iso}"',
                'source: "Maharashtra State Skills University (MSSU)"',
                "---",
                "",
                f"# {title}",
                "",
                f"> **Source URL:** [https://mssu.ac.in/wp-content/uploads/{filename}](https://mssu.ac.in/wp-content/uploads/{filename})  ",
                f"> **Pages:** {pgs} | **Parser:** IBM Docling Vision OCR Engine  ",
                f"> **Extracted:** {now_iso[:10]}",
                "",
                "---",
                "",
                extracted_md.strip(),
                ""
            ]

            new_md_text = "\n".join(frontmatter)
            md_file.write_text(new_md_text, encoding="utf-8")
            (knowledege_pdfs_dir / md_file.name).write_text(new_md_text, encoding="utf-8")
            parsed_count += 1

        except Exception as e:
            print(f"  [!] Failed to parse '{filename}': {e}")

    print(f"\nBatch complete: {parsed_count}/{len(target_stubs)} documents successfully parsed with Docling!")


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    main(max_docs=count)
