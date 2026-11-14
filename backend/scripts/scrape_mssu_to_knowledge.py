"""MSSU Website Scraper and Knowledge Base Generator for RAG Pipeline.

Crawls the entire mssu.ac.in domain via sitemaps and BFS spidering,
cleans Elementor/WordPress HTML boilerplate (stripping popup modals, nav, headers, footers),
converts core content to high-fidelity Markdown, and saves each page as a .md file
in the `knowledge/` directory with YAML frontmatter, tables, and document links.
"""

import os
import re
import sys
import json
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Set, Tuple, Optional, Any
from urllib.parse import urlparse, urljoin, urldefrag
import xml.etree.ElementTree as ET

# Ensure UTF-8 output on Windows console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import httpx
from bs4 import BeautifulSoup

TARGET_HOST = "mssu.ac.in"
START_URL = "https://mssu.ac.in/"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"

IGNORED_EXTENSIONS = (
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico",
    ".mp4", ".mp3", ".avi", ".mov", ".wav",
    ".zip", ".rar", ".7z", ".tar", ".gz",
    ".docx", ".xlsx", ".pptx", ".doc", ".xls", ".ppt",
    ".css", ".js", ".xml", ".json", ".txt"
)

IGNORED_PATH_PATTERNS = (
    "/wp-admin", "/wp-login", "/wp-json", "/feed", "/xmlrpc",
    "/author/", "/page/", "/comments/", "/category/"
)

def normalize_url(raw_url: str) -> Optional[str]:
    """Clean and normalize URL to canonical https://mssu.ac.in form."""
    if not raw_url:
        return None
    cleaned = urldefrag(raw_url.strip())[0]
    parsed = urlparse(cleaned)
    netloc = parsed.netloc.lower()
    if netloc not in ("mssu.ac.in", "www.mssu.ac.in"):
        return None
    
    path = parsed.path
    if not path:
        path = "/"
    while "//" in path:
        path = path.replace("//", "/")
        
    path_lower = path.lower()
    for ext in IGNORED_EXTENSIONS:
        if path_lower.endswith(ext):
            return None
            
    for pat in IGNORED_PATH_PATTERNS:
        if pat in path_lower:
            return None
            
    if not path.endswith("/") and "." not in path.split("/")[-1]:
        path += "/"
        
    return f"https://mssu.ac.in{path}"

def url_to_slug(url: str) -> str:
    """Generate safe, clean Windows filename from URL."""
    parsed = urlparse(url)
    path = parsed.path.strip("/")
    if not path:
        return "homepage"
    
    slug = path.replace("/", "-")
    slug = re.sub(r'[^a-zA-Z0-9\-_]', '-', slug)
    slug = re.sub(r'-+', '-', slug).strip("-").lower()
    return slug or "page"

def infer_category(url: str, title: str) -> str:
    """Classify the page into a topical category for RAG retrieval."""
    u = url.lower()
    t = title.lower()
    if u == "https://mssu.ac.in/":
        return "homepage"
    if "faculty" in u or "faculty" in t:
        return "faculty-profiles"
    if any(k in u or k in t for k in ["b-tech", "m-tech", "bba", "mba", "b-des", "b-sc", "course", "program", "diploma", "certificate", "phd", "ug-", "pg-"]):
        return "academic-programs"
    if any(k in u or k in t for k in ["admission", "merit-list", "cuet", "mpet", "enquiry"]):
        return "admissions"
    if any(k in u or k in t for k in ["exam", "timetable", "calendar", "circular", "order"]):
        return "examinations-and-schedules"
    if any(k in u or k in t for k in ["campus", "centre", "pune", "nagpur", "navi-mumbai", "thane", "lonavala"]):
        return "campuses-and-centres"
    if any(k in u or k in t for k in ["about", "chancellor", "vice-chancellor", "officer", "council", "rti", "governing"]):
        return "governance-and-leadership"
    if any(k in u or k in t for k in ["rtmssu", "press-release", "news", "hiring", "career", "mou", "placement", "library", "notices", "tender"]):
        return "campus-news-and-facilities"
    return "general-information"

def convert_html_to_clean_markdown(html_content: str, base_url: str) -> Tuple[str, str, List[Dict[str, str]]]:
    """Parse HTML, eliminate Elementor/WordPress boilerplate, and convert to clean Markdown."""
    soup = BeautifulSoup(html_content, "html.parser")

    # Check for meta refresh or empty redirect pages
    meta_refresh = soup.find("meta", attrs={"http-equiv": lambda x: x and x.lower() == "refresh"})
    if meta_refresh:
        return "Redirect", "", []

    # 1. Eliminate popup modals, header, footer, toolbars, and scripts
    unwanted_selectors = [
        "header", "footer", "nav", "script", "style", "noscript", "iframe",
        ".modal-window", "#modal-window-1", "#modal-window-2", ".unicamp-popup",
        ".acwp-toolbar", "#popup-pre-loader", ".page-mobile-main-menu",
        "#fb-pxl-ajax-code", ".rich-snippet", ".screen-reader-text",
        ".custom-footer", "#page-header", ".page-header", ".breadcrumbs",
        ".widget_nav_menu", "#cookie-law-info-bar", "#cookie-law-info-again",
        ".elementor-nav-menu", ".elementor-element-overlay", ".site-branding",
        ".post-navigation", ".comments-area"
    ]
    for sel in unwanted_selectors:
        for el in soup.select(sel):
            el.decompose()

    # 2. Extract Document Title
    doc_title = None
    title_el = soup.select_one("#page-title-bar .page-title, .entry-title, h1")
    if title_el:
        doc_title = title_el.get_text(" ", strip=True)
    if not doc_title:
        title_tag = soup.find("title")
        if title_tag:
            doc_title = title_tag.get_text(strip=True).split(" - ")[0].split(" | ")[0]
    doc_title = (doc_title or "MSSU Information").strip()

    # 3. Locate Main Content Container
    main_container = (
        soup.select_one("#page-content") or
        soup.select_one("article") or
        soup.select_one(".page-main-content") or
        soup.select_one(".entry-content") or
        soup.select_one("#content") or
        soup.body
    )

    if not main_container:
        return doc_title, "", []

    # 4. Collect all PDF and document links for dedicated resource section
    document_links: List[Dict[str, str]] = []
    seen_doc_urls = set()
    for a in main_container.find_all("a", href=True):
        href = a["href"].strip()
        full_href = urljoin(base_url, href)
        clean_href = urldefrag(full_href)[0]
        ext = os.path.splitext(urlparse(clean_href).path.lower())[1]
        if ext in (".pdf", ".docx", ".xlsx", ".zip", ".doc"):
            if clean_href not in seen_doc_urls:
                seen_doc_urls.add(clean_href)
                text = a.get_text(" ", strip=True) or Path(clean_href).name
                document_links.append({"title": text, "url": clean_href})

    # 5. Convert HTML Tables to Markdown Tables
    for table in main_container.find_all("table"):
        rows = []
        for tr in table.find_all("tr"):
            cells = [re.sub(r"\s+", " ", c.get_text(" ", strip=True)).replace("|", "\\|") for c in tr.find_all(["th", "td"])]
            if any(cells):
                rows.append(cells)
        if rows:
            max_cols = max(len(r) for r in rows)
            padded = [r + [""] * (max_cols - len(r)) for r in rows]
            header = padded[0]
            separator = ["---"] * max_cols
            table_md = ["| " + " | ".join(header) + " |", "| " + " | ".join(separator) + " |"]
            for r in padded[1:]:
                table_md.append("| " + " | ".join(r) + " |")
            table.replace_with("\n\n" + "\n".join(table_md) + "\n\n")
        else:
            table.decompose()

    # 6. Convert Links
    for a in main_container.find_all("a"):
        href = a.get("href", "").strip()
        text = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
        if href and text and not href.startswith(("javascript:", "#", "mailto:", "tel:")):
            full_url = urljoin(base_url, href)
            a.replace_with(f"[{text}]({full_url})")
        elif text:
            a.replace_with(text)
        else:
            a.decompose()

    # 7. Convert Headings
    for h in main_container.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        level = int(h.name[1])
        h_text = re.sub(r"\s+", " ", h.get_text(" ", strip=True))
        if h_text:
            h.replace_with(f"\n\n{'#' * level} {h_text}\n\n")
        else:
            h.decompose()

    # 8. Convert Lists
    for li in main_container.find_all("li"):
        li_text = re.sub(r"\s+", " ", li.get_text(" ", strip=True))
        if li_text:
            li.replace_with(f"\n- {li_text}")
        else:
            li.decompose()

    # 9. Convert Paragraphs
    for p in main_container.find_all(["p", "blockquote"]):
        p_text = re.sub(r"\s+", " ", p.get_text(" ", strip=True))
        if p_text:
            p.replace_with(f"\n\n{p_text}\n\n")
        else:
            p.decompose()

    # 10. Extract Text and Clean Whitespace
    raw_text = main_container.get_text("\n", strip=True)
    raw_text = raw_text.replace("\ufffd", " ").replace("\u00a0", " ")
    
    lines = [line.strip() for line in raw_text.splitlines()]
    clean_lines = []
    prev_blank = False
    for line in lines:
        if not line:
            if not prev_blank:
                clean_lines.append("")
                prev_blank = True
        else:
            clean_lines.append(line)
            prev_blank = False

    markdown_body = "\n".join(clean_lines).strip()
    return doc_title, markdown_body, document_links

async def fetch_with_retry(client: httpx.AsyncClient, url: str, max_retries: int = 4) -> Optional[httpx.Response]:
    """Fetch URL with exponential backoff retry on transient network/DNS issues."""
    delays = [1.0, 2.0, 4.0, 8.0]
    for attempt in range(max_retries):
        try:
            resp = await client.get(url, timeout=25.0)
            return resp
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = delays[attempt]
                await asyncio.sleep(wait_time)
            else:
                return None
    return None

async def fetch_sitemap_urls(client: httpx.AsyncClient, sitemap_url: str) -> Set[str]:
    """Recursively discover all locs in sitemap indexes and urlsets."""
    urls = set()
    try:
        r = await fetch_with_retry(client, sitemap_url)
        if not r or r.status_code != 200:
            return urls
        root = ET.fromstring(r.content)
        for elem in root.iter():
            if "}" in elem.tag:
                elem.tag = elem.tag.split("}", 1)[1]
        for loc in root.findall(".//sitemap/loc"):
            if loc.text:
                sub = urljoin(sitemap_url, loc.text.strip())
                urls.update(await fetch_sitemap_urls(client, sub))
        for loc in root.findall(".//url/loc"):
            if loc.text:
                full = urljoin(sitemap_url, loc.text.strip())
                norm = normalize_url(full)
                if norm:
                    urls.add(norm)
    except Exception as e:
        print(f"  [Sitemap Warning] {sitemap_url}: {e}")
    return urls

def save_page_markdown(
    knowledge_dir: Path,
    knowledege_typo_dir: Path,
    page: Dict[str, Any],
    used_slugs: Dict[str, int],
    now_iso: str
) -> Dict[str, Any]:
    """Write markdown file immediately to disk with frontmatter and downloads."""
    url = page["url"]
    title = page["title"]
    body = page["markdown"]
    doc_links = page["document_links"]
    category = infer_category(url, title)

    base_slug = url_to_slug(url)
    if base_slug in used_slugs:
        used_slugs[base_slug] += 1
        filename = f"{base_slug}-{used_slugs[base_slug]}.md"
    else:
        used_slugs[base_slug] = 1
        filename = f"{base_slug}.md"

    word_count = len(body.split())
    char_count = len(body)

    frontmatter_lines = [
        "---",
        f'title: "{title.replace("\"", "\'")}"',
        f'url: "{url}"',
        f'slug: "{Path(filename).stem}"',
        f'category: "{category}"',
        f'scraped_at: "{now_iso}"',
        'source: "Maharashtra State Skills University (MSSU)"',
        f'word_count: {word_count}',
        f'character_count: {char_count}',
        "---",
        ""
    ]

    header_section = [
        f"# {title}",
        "",
        f"> **Source:** [{url}]({url})  ",
        f"> **Category:** {category.replace('-', ' ').title()}  ",
        f"> **Extracted:** {now_iso[:10]}",
        "",
        "---",
        "",
        body,
        ""
    ]

    if doc_links:
        header_section.extend([
            "",
            "## Related Documents & Downloads",
            ""
        ])
        for doc in doc_links:
            header_section.append(f"- [{doc['title']}]({doc['url']})")
        header_section.append("")

    full_content = "\n".join(frontmatter_lines + header_section)

    dest_file = knowledge_dir / filename
    dest_file.write_text(full_content, encoding="utf-8")

    typo_file = knowledege_typo_dir / filename
    typo_file.write_text(full_content, encoding="utf-8")

    return {
        "filename": filename,
        "title": title,
        "url": url,
        "category": category,
        "word_count": word_count,
        "character_count": char_count,
        "related_docs_count": len(doc_links)
    }

async def scrape_entire_site():
    print("=" * 70)
    print("STARTING FULL WEBSITE SCRAPER FOR MSSU (https://mssu.ac.in)")
    print("=" * 70)

    # Prepare output directories
    workspace_dir = Path(__file__).resolve().parent.parent.parent
    knowledge_dir = workspace_dir / "knowledge"
    knowledege_typo_dir = workspace_dir / "knowledege"
    
    knowledge_dir.mkdir(parents=True, exist_ok=True)
    knowledege_typo_dir.mkdir(parents=True, exist_ok=True)
    print(f"Destination folder: {knowledge_dir}")

    # Respectful connection limits
    limits = httpx.Limits(max_keepalive_connections=5, max_connections=5)
    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT},
        limits=limits,
        verify=False,
        follow_redirects=True,
        timeout=25.0
    ) as client:
        # Step 1: Discover URLs via Sitemaps
        print("\n--- Phase 1: Discovering URLs from Sitemaps ---")
        sitemap_seeds = [
            "https://mssu.ac.in/sitemap_index.xml",
            "https://mssu.ac.in/sitemap.xml",
            "https://mssu.ac.in/page-sitemap.xml",
            "https://mssu.ac.in/post-sitemap.xml"
        ]
        discovered_urls: Set[str] = set([START_URL])
        for sm in sitemap_seeds:
            found = await fetch_sitemap_urls(client, sm)
            print(f"  Fetched {len(found)} candidate URLs from {sm}")
            discovered_urls.update(found)

        print(f"Total candidate URLs from sitemaps: {len(discovered_urls)}")

        # Step 2: Spidering MSSU Pages and Saving Incrementally
        print("\n--- Phase 2: Spidering & Writing Pages to knowledge/ ---")
        queue: List[str] = sorted(list(discovered_urls))
        visited: Set[str] = set()
        manifest: List[Dict[str, Any]] = []
        used_slugs: Dict[str, int] = {}
        now_iso = datetime.now(timezone.utc).isoformat()

        semaphore = asyncio.Semaphore(3)

        async def process_page(url: str):
            async with semaphore:
                await asyncio.sleep(0.15)
                resp = await fetch_with_retry(client, url)
                if not resp or resp.status_code != 200:
                    return None, []
                content_type = resp.headers.get("content-type", "").lower()
                if "text/html" not in content_type:
                    return None, []

                title, md_body, doc_links = convert_html_to_clean_markdown(resp.text, url)
                if not md_body or len(md_body.split()) < 20 or title == "Redirect":
                    return None, []

                soup = BeautifulSoup(resp.text, "html.parser")
                new_links = []
                for a in soup.find_all("a", href=True):
                    raw_href = a["href"].strip()
                    full_href = urljoin(url, raw_href)
                    norm_href = normalize_url(full_href)
                    if norm_href:
                        new_links.append(norm_href)

                return {
                    "url": url,
                    "title": title,
                    "markdown": md_body,
                    "document_links": doc_links,
                    "status_code": resp.status_code
                }, new_links

        page_index = 0
        while queue:
            batch = queue[:10]
            queue = queue[10:]
            current_tasks = []
            for u in batch:
                if u not in visited:
                    visited.add(u)
                    current_tasks.append(process_page(u))

            if not current_tasks:
                continue

            results = await asyncio.gather(*current_tasks)
            for page_res, new_links in results:
                if page_res and page_res["markdown"]:
                    entry = save_page_markdown(knowledge_dir, knowledege_typo_dir, page_res, used_slugs, now_iso)
                    manifest.append(entry)
                    page_index += 1
                    
                    # Safe console log title
                    safe_title = page_res['title'][:36].encode('ascii', errors='replace').decode('ascii')
                    print(f"[{page_index:3d}] Saved: {safe_title:<36} | Words: {entry['word_count']:<5} | File: {entry['filename']}")

                for nl in new_links:
                    if nl not in visited and nl not in queue:
                        queue.append(nl)

        print(f"\nCrawling & writing complete! Successfully scraped and wrote {len(manifest)} pages.")

        # Step 3: Write INDEX.md and manifest.json
        print("\n--- Phase 3: Generating Master INDEX.md & manifest.json ---")
        
        categories: Dict[str, List[Dict[str, Any]]] = {}
        for item in manifest:
            cat = item["category"]
            categories.setdefault(cat, []).append(item)

        index_md = [
            "# MSSU Knowledge Base Index",
            "",
            "> **Source:** Maharashtra State Skills University (https://mssu.ac.in)  ",
            f"> **Total Pages Scraped:** {len(manifest)}  ",
            f"> **Total Words:** {sum(m['word_count'] for m in manifest):,}  ",
            f"> **Generated:** {now_iso[:10]}  ",
            "",
            "This knowledge base contains clean, structured Markdown files scraped from `mssu.ac.in`",
            "optimized for Retrieval-Augmented Generation (RAG) pipelines, semantic embeddings, and LLM question-answering.",
            "",
            "## Table of Contents",
            ""
        ]

        for cat, items in sorted(categories.items()):
            cat_title = cat.replace("-", " ").title()
            index_md.append(f"- [{cat_title} ({len(items)} pages)](#{cat})")

        index_md.append("\n---\n")

        for cat, items in sorted(categories.items()):
            cat_title = cat.replace("-", " ").title()
            index_md.append(f"## <a id=\"{cat}\"></a>{cat_title}\n")
            index_md.append("| Title | File | Words | Source Link |")
            index_md.append("| --- | --- | ---: | --- |")
            for item in sorted(items, key=lambda x: x["title"]):
                safe_title = item['title'].replace('|', '\\|')
                index_md.append(f"| {safe_title} | [{item['filename']}]({item['filename']}) | {item['word_count']:,} | [Link]({item['url']}) |")
            index_md.append("")

        index_content = "\n".join(index_md)
        (knowledge_dir / "INDEX.md").write_text(index_content, encoding="utf-8")
        (knowledege_typo_dir / "INDEX.md").write_text(index_content, encoding="utf-8")

        manifest_json = json.dumps(manifest, indent=2, ensure_ascii=False)
        (knowledge_dir / "manifest.json").write_text(manifest_json, encoding="utf-8")
        (knowledege_typo_dir / "manifest.json").write_text(manifest_json, encoding="utf-8")

        print("=" * 70)
        print("ALL DONE SUCCESSFULLY!")
        print(f"Total Pages: {len(manifest)}")
        print(f"Files saved in: {knowledge_dir}")
        print(f"Index created at: {knowledge_dir / 'INDEX.md'}")
        print(f"Manifest created at: {knowledge_dir / 'manifest.json'}")
        print("=" * 70)

if __name__ == "__main__":
    asyncio.run(scrape_entire_site())
