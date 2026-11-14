from pathlib import Path
from typing import Optional, List
import trafilatura
from bs4 import BeautifulSoup

from app.services.parser.base import DocumentParser
from app.services.parser.models import ParsedDocument, ParsedSection, ParsedTable
from app.core.logging import logger


class HTMLFallbackParser(DocumentParser):
    """
    Controlled fallback parser for crawled HTML college webpages using Trafilatura.
    Strips navigation, footers, and boilerplate to extract main article text.
    """
    SUPPORTED_EXTENSIONS = {".html", ".htm"}

    def can_parse(self, file_format: str) -> bool:
        ext = file_format.lower()
        if not ext.startswith("."):
            ext = f".{ext}"
        return ext in self.SUPPORTED_EXTENSIONS

    def parse(self, file_path: str, title: Optional[str] = None) -> ParsedDocument:
        path_obj = Path(file_path)
        if not path_obj.exists():
            raise FileNotFoundError(f"HTML file not found: {file_path}")

        raw_html = path_obj.read_text(encoding="utf-8", errors="ignore")
        if not raw_html.strip():
            raise ValueError("HTML file is empty")

        soup = BeautifulSoup(raw_html, "html.parser")
        doc_title = title
        if not doc_title:
            title_tag = soup.find("title")
            doc_title = title_tag.get_text().strip() if title_tag else path_obj.stem

        # Extract structured text using Trafilatura
        extracted_text = trafilatura.extract(
            raw_html,
            include_tables=True,
            include_links=True,
            include_formatting=True,
            output_format="txt"
        )
        if not extracted_text:
            extracted_text = soup.get_text(separator="\n\n", strip=True)

        if not extracted_text or not extracted_text.strip():
            raise ValueError("No readable content could be extracted from HTML")

        # Extract basic HTML tables if any
        tables: List[ParsedTable] = []
        html_tables = soup.find_all("table")
        for idx, tbl in enumerate(html_tables):
            headers = [th.get_text(strip=True) for th in tbl.find_all("th")]
            rows = []
            for tr in tbl.find_all("tr"):
                cells = [td.get_text(strip=True) for td in tr.find_all("td")]
                if cells:
                    rows.append(cells)
            if headers or rows:
                if not headers and rows:
                    headers = rows.pop(0)
                md_header = f"| {' | '.join(headers)} |\n| {' | '.join(['---'] * len(headers))} |" if headers else ""
                md_rows = "\n".join([f"| {' | '.join(r)} |" for r in rows]) if rows else ""
                md_table = f"{md_header}\n{md_rows}".strip()
                tables.append(ParsedTable(
                    headers=headers,
                    rows=rows,
                    caption=f"Web Table {idx+1}",
                    markdown_repr=md_table
                ))

        sections = [
            ParsedSection(
                title=doc_title,
                level=1,
                content=extracted_text.strip()
            )
        ]

        return ParsedDocument(
            title=doc_title,
            file_format="html",
            page_count=1,
            table_count=len(tables),
            sections=sections,
            tables=tables,
            markdown_text=extracted_text,
            warnings=["Parsed with HTML Fallback Adapter (Trafilatura)"],
            parser_name="trafilatura_fallback",
            parser_version="2.3.1"
        )

    def parse_string(self, raw_html: str, filename: str = "webpage.html", title: Optional[str] = None) -> ParsedDocument:
        """Parse raw HTML string directly."""
        soup = BeautifulSoup(raw_html, "html.parser")
        doc_title = title
        if not doc_title:
            title_tag = soup.find("title")
            doc_title = title_tag.get_text().strip() if title_tag else filename

        extracted_text = trafilatura.extract(
            raw_html,
            include_tables=True,
            include_links=True,
            include_formatting=True,
            output_format="txt"
        )
        if not extracted_text:
            extracted_text = soup.get_text(separator="\n\n", strip=True)

        if not extracted_text:
            extracted_text = "No readable text extracted from HTML."

        tables: List[ParsedTable] = []
        html_tables = soup.find_all("table")
        for idx, tbl in enumerate(html_tables):
            headers = [th.get_text(strip=True) for th in tbl.find_all("th")]
            rows = []
            for tr in tbl.find_all("tr"):
                cells = [td.get_text(strip=True) for td in tr.find_all("td")]
                if cells:
                    rows.append(cells)
            if headers or rows:
                if not headers and rows:
                    headers = rows.pop(0)
                md_header = f"| {' | '.join(headers)} |\n| {' | '.join(['---'] * len(headers))} |" if headers else ""
                md_rows = "\n".join([f"| {' | '.join(r)} |" for r in rows]) if rows else ""
                tables.append(ParsedTable(
                    headers=headers,
                    rows=rows,
                    caption=f"Web Table {idx+1}",
                    markdown_repr=f"{md_header}\n{md_rows}".strip()
                ))

        return ParsedDocument(
            title=doc_title,
            file_format="html",
            page_count=1,
            table_count=len(tables),
            sections=[ParsedSection(title=doc_title, level=1, content=extracted_text)],
            tables=tables,
            markdown_text=extracted_text,
            warnings=["Parsed with HTML Fallback Adapter (Trafilatura)"],
            parser_name="trafilatura_fallback",
            parser_version="2.3.1"
        )

    async def parse_bytes(self, content: bytes, filename: str = "webpage.html", mime_type: str = "text/html") -> ParsedDocument:
        """Asynchronously parse HTML bytes."""
        text = content.decode("utf-8", errors="ignore")
        return self.parse_string(text, filename=filename)


# Alias for backward-compatibility
FallbackHTMLParser = HTMLFallbackParser

