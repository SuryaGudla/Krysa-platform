"""Document parsers for different file types."""

import csv
import io
from typing import List, Tuple


async def parse_pdf(content: bytes) -> Tuple[str, int]:
    """Extract text from PDF. Returns (full_text, page_count)."""
    import pdfplumber

    pages: List[str] = []
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                pages.append(text)

    return "\n\n".join(pages), len(pages) if pages else 0


async def parse_pdf_pages(content: bytes) -> List[str]:
    """Extract text from PDF page by page."""
    import pdfplumber

    pages: List[str] = []
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            pages.append(text)
    return pages


async def parse_docx(content: bytes) -> str:
    """Extract text from DOCX."""
    from docx import Document

    doc = Document(io.BytesIO(content))
    paragraphs: List[str] = []

    for para in doc.paragraphs:
        if para.text.strip():
            paragraphs.append(para.text)

    # Also extract text from tables
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                paragraphs.append(row_text)

    return "\n\n".join(paragraphs)


async def parse_txt(content: bytes) -> str:
    """Extract text from TXT file with encoding detection."""
    # Try UTF-8 first
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        pass

    # Try common encodings
    for encoding in ["utf-8-sig", "latin-1", "cp1252", "iso-8859-1"]:
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue

    # Last resort: ignore errors
    return content.decode("utf-8", errors="ignore")


async def parse_csv(content: bytes) -> str:
    """Parse CSV and convert to searchable text with headers."""
    text = await parse_txt(content)
    reader = csv.reader(io.StringIO(text))
    
    rows = list(reader)
    if not rows:
        return ""

    headers = rows[0] if rows else []
    result_parts: List[str] = []

    for row in rows[1:]:
        if not any(cell.strip() for cell in row):
            continue
        # Combine header: value pairs
        parts = []
        for i, cell in enumerate(row):
            if cell.strip():
                header = headers[i] if i < len(headers) else f"Column {i+1}"
                parts.append(f"{header}: {cell.strip()}")
        if parts:
            result_parts.append(" | ".join(parts))

    return "\n".join(result_parts)


async def parse_url(url: str, timeout: float = 30.0) -> str:
    """Fetch URL and extract text content."""
    import httpx
    import re

    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        response = await client.get(url, headers={
            "User-Agent": "Mozilla/5.0 (compatible; KrysaAI/1.0)"
        })
        response.raise_for_status()
        html = response.text

    # Simple HTML to text extraction
    # Remove script and style tags
    html = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r"<style[^>]*>.*?</style>", "", html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r"<nav[^>]*>.*?</nav>", "", html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r"<footer[^>]*>.*?</footer>", "", html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r"<header[^>]*>.*?</header>", "", html, flags=re.DOTALL | re.IGNORECASE)

    # Convert block elements to newlines
    html = re.sub(r"<(?:p|div|h[1-6]|li|tr|br)[^>]*>", "\n", html, flags=re.IGNORECASE)
    # Remove remaining tags
    text = re.sub(r"<[^>]+>", " ", html)
    # Decode HTML entities
    text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    # Clean whitespace
    text = re.sub(r"\n\s*\n", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)

    return text.strip()


async def crawl_website(base_url: str, max_pages: int = 10, delay: float = 1.0) -> List[Tuple[str, str]]:
    """
    Crawl a website starting from base_url.
    Returns list of (url, text_content) tuples.
    """
    import httpx
    import re
    from urllib.parse import urljoin, urlparse
    import asyncio

    base_domain = urlparse(base_url).netloc
    visited: set = set()
    to_visit: List[str] = [base_url]
    results: List[Tuple[str, str]] = []

    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        while to_visit and len(results) < max_pages:
            url = to_visit.pop(0)
            if url in visited:
                continue
            visited.add(url)

            try:
                response = await client.get(url, headers={
                    "User-Agent": "Mozilla/5.0 (compatible; KrysaAI/1.0)"
                })
                if response.status_code != 200:
                    continue
                
                html = response.text
                
                # Extract links for crawling
                links = re.findall(r'href=["\']([^"\']+)["\']', html)
                for link in links:
                    absolute = urljoin(url, link)
                    parsed = urlparse(absolute)
                    # Stay within same domain, skip fragments/queries
                    if (parsed.netloc == base_domain and
                        absolute not in visited and
                        not parsed.fragment and
                        parsed.scheme in ("http", "https") and
                        not any(absolute.endswith(ext) for ext in (".pdf", ".png", ".jpg", ".css", ".js"))):
                        to_visit.append(absolute.split("#")[0].split("?")[0])

                # Extract text
                text = await parse_url(url)
                if text and len(text) > 50:
                    results.append((url, text))

                # Polite delay between requests
                if delay > 0:
                    await asyncio.sleep(delay)

            except Exception:
                continue

    return results
