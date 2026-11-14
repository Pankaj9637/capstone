# Docling Parser Integration & Content Normalization

## 1. Overview & Verification

**IBM Docling** (`docling==2.144.0`) is the mandatory primary document parser for the College RAG platform. Unlike raw text extractors (`pypdf`, `pdfminer`) which strip layout structures and destroy tabular data, Docling parses documents into rich hierarchical representations, preserving:
1. Document order and reading hierarchy (`DoclingDocument` with document items).
2. Deep heading trees (`level 1` down to `level 6`).
3. Multi-row, multi-column tables with intact header associations.
4. Physical page provenance and source coordinates.

---

## 2. Supported Formats & Conversion Pipeline

| Format | Parser Engine | Processing Capabilities & Guarantees |
|---|---|---|
| **PDF** (`.pdf`) | Docling (`DocumentConverter`) | Full layout analysis, paragraph reconstruction, table extraction with row/column spans, page numbering. |
| **DOCX** (`.docx`) | Docling (`DocumentConverter`) | Headings hierarchy, body paragraphs, bullet/numbered lists, embedded tables with headers. |
| **Markdown** (`.md`) | Docling / CommonMark Adapter | Preserves GitHub-flavored markdown tables, heading levels, and code/quote blocks. |
| **Text** (`.txt`) | Docling / Standard Normalizer | UTF-8 normalization, paragraph segmenting, line boundary resolution. |
| **Web HTML** (`.html`) | Trafilatura Fallback Adapter | Controlled fallback specifically for crawled college web pages; strips navigation/boilerplate and yields clean article markdown. |

---

## 3. Table Structure Preservation & Chunking Strategy

College documents (fee structures, exam schedules, eligibility tables, scholarship criteria) require strict cell-to-header association. If a 100-row table is split naively, rows 50–100 become orphaned numbers without knowing which column is "Tuition Fee" vs "Hostel Fee" or which row corresponds to "B.Tech CSE" vs "B.Sc Physics".

### Table Chunking Rules
1. **Small Tables (< 400 tokens)**: Retained intact within a single chunk, converted to Markdown table format with full headers.
2. **Large Tables (> 400 tokens)**: Split into row clusters (e.g., 5–10 rows per chunk). The table's column headers and parent section headings are prepended to *every* split chunk:
   ```markdown
   [Context: Fee Schedule 2026-2027 > Undergraduate Programs]
   | Program | Category | Tuition Fee | Security Deposit | Total |
   |---|---|---|---|---|
   | B.Tech Computer Science | General | $4,500 | $500 | $5,000 |
   | B.Tech Mechanical | General | $4,200 | $500 | $4,700 |
   ```
3. **Warnings**: If table cells cannot be reliably resolved or row spans are malformed, an extraction warning is recorded in `document_versions.extraction_warnings`.

---

## 4. Resource Bounding & Security Guarantees

- **Max File Size**: Default 25 MB per uploaded document.
- **Max Page Count**: Default 200 pages per document.
- **Parser Timeout**: 180 seconds per file execution.
- **Resource Limits**: Concurrency bounded via an async worker semaphore to prevent worker CPU/memory thrashing.
- **Security Quarantine**: Uploads are written to an isolated temporary directory with randomized filenames; untrusted documents are processed with restricted permissions; macros and embedded scripts are strictly disregarded.
- **OCR Settings**: Expensive OCR is **disabled by default** to guarantee predictable, lightweight CPU execution, unless explicitly enabled for scanned image-only PDFs in administrative settings.
