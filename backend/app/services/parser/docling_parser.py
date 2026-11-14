import os
import re
from pathlib import Path
from typing import Optional, List
from docling.datamodel.base_models import InputFormat
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.pipeline_options import PdfPipelineOptions

from app.services.parser.base import DocumentParser
from app.services.parser.models import ParsedDocument, ParsedSection, ParsedTable
from app.core.logging import logger


class DoclingParser(DocumentParser):
    """
    Mandatory primary document parser using IBM Docling 2.x.
    Supports PDF, DOCX, TXT, and Markdown files with structural table extraction.
    """
    SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".md", ".txt"}

    def __init__(self):
        # Configure lightweight CPU PDF pipeline without expensive OCR by default
        pdf_opts = PdfPipelineOptions(do_ocr=False)
        self._converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_opts)
            }
        )

    def can_parse(self, file_format: str) -> bool:
        ext = file_format.lower()
        if not ext.startswith("."):
            ext = f".{ext}"
        return ext in self.SUPPORTED_EXTENSIONS

    def parse(self, file_path: str, title: Optional[str] = None) -> ParsedDocument:
        path_obj = Path(file_path)
        if not path_obj.exists():
            raise FileNotFoundError(f"Document file not found at: {file_path}")

        file_size = path_obj.stat().st_size
        if file_size == 0:
            raise ValueError(f"Document file is empty (0 bytes): {file_path}")

        ext = path_obj.suffix.lower()
        doc_title = title or path_obj.stem.replace("_", " ").title()

        logger.info(f"Parsing document with Docling: {path_obj.name} (format: {ext}, size: {file_size} bytes)")
        
        warnings: List[str] = []
        try:
            conv_res = self._converter.convert(path_obj)
        except Exception as e:
            logger.error(f"Docling conversion failed for {file_path}: {e}")
            raise RuntimeError(f"Docling parsing error: {str(e)}")

        doc = conv_res.document
        markdown_text = doc.export_to_markdown()

        if not markdown_text or not markdown_text.strip():
            raise ValueError("Docling extracted no readable text from document")

        # 1. Extract Parsed Tables
        parsed_tables: List[ParsedTable] = []
        if hasattr(doc, "tables"):
            for idx, table_item in enumerate(doc.tables):
                try:
                    table_md = table_item.export_to_markdown(doc=doc)
                    headers: List[str] = []
                    rows: List[List[str]] = []
                    
                    # Extract structured headers & rows from table_item
                    try:
                        df = table_item.export_to_dataframe(doc=doc)
                        headers = [str(c) for c in df.columns]
                        rows = [[str(cell) for cell in row] for row in df.values]
                    except Exception as df_err:
                        warnings.append(f"Table {idx+1}: Structured dataframe export failed ({df_err}), using markdown representation")

                    page_no = None
                    if hasattr(table_item, "prov") and table_item.prov:
                        for p in table_item.prov:
                            if hasattr(p, "page_no"):
                                page_no = p.page_no
                                break

                    parsed_tables.append(ParsedTable(
                        headers=headers,
                        rows=rows,
                        page_number=page_no,
                        caption=f"Table {idx+1}",
                        markdown_repr=table_md
                    ))
                except Exception as table_err:
                    warnings.append(f"Could not extract table {idx+1}: {str(table_err)}")

        # 2. Extract Parsed Sections using heading hierarchy
        parsed_sections: List[ParsedSection] = []
        heading_regex = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)
        matches = list(heading_regex.finditer(markdown_text))

        if matches:
            for i, match in enumerate(matches):
                hashes, sec_title = match.groups()
                level = len(hashes)
                start_pos = match.end()
                end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(markdown_text)
                sec_content = markdown_text[start_pos:end_pos].strip()

                parsed_sections.append(ParsedSection(
                    title=sec_title.strip(),
                    level=level,
                    content=sec_content
                ))
        else:
            parsed_sections.append(ParsedSection(
                title=doc_title,
                level=1,
                content=markdown_text.strip()
            ))

        page_count = 1
        if hasattr(doc, "pages") and doc.pages:
            page_count = len(doc.pages)

        return ParsedDocument(
            title=doc_title,
            file_format=ext.lstrip("."),
            page_count=max(1, page_count),
            table_count=len(parsed_tables),
            sections=parsed_sections,
            tables=parsed_tables,
            markdown_text=markdown_text,
            warnings=warnings,
            parser_name="docling",
            parser_version="2.144.0"
        )
