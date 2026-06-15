"""Document chunking engine for RAG.

Supports multiple strategies:
- Fixed-size with overlap (default)
- Paragraph-based
- Sentence-based
"""

import re
from typing import List, Optional
from dataclasses import dataclass


@dataclass
class Chunk:
    content: str
    index: int
    page_number: Optional[int] = None
    section_title: Optional[str] = None


def chunk_text(
    text: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    strategy: str = "fixed",
) -> List[Chunk]:
    """
    Split text into chunks using the specified strategy.
    
    Args:
        text: The full text to chunk
        chunk_size: Maximum characters per chunk
        chunk_overlap: Overlap between adjacent chunks
        strategy: 'fixed', 'paragraph', or 'sentence'
    
    Returns:
        List of Chunk objects
    """
    if not text or not text.strip():
        return []

    if strategy == "paragraph":
        return _chunk_by_paragraph(text, chunk_size, chunk_overlap)
    elif strategy == "sentence":
        return _chunk_by_sentence(text, chunk_size, chunk_overlap)
    else:
        return _chunk_fixed_size(text, chunk_size, chunk_overlap)


def _chunk_fixed_size(text: str, chunk_size: int, overlap: int) -> List[Chunk]:
    """Split text into fixed-size chunks with overlap."""
    chunks: List[Chunk] = []
    start = 0
    idx = 0

    while start < len(text):
        end = start + chunk_size

        # Try to break at a sentence or word boundary
        if end < len(text):
            # Look for sentence end within last 20% of chunk
            search_start = end - int(chunk_size * 0.2)
            segment = text[search_start:end]
            
            # Try sentence boundary first
            sentence_end = max(
                segment.rfind(". "),
                segment.rfind(".\n"),
                segment.rfind("? "),
                segment.rfind("! "),
            )
            if sentence_end != -1:
                end = search_start + sentence_end + 1
            else:
                # Fall back to word boundary
                space_pos = text[start:end].rfind(" ")
                if space_pos > chunk_size * 0.5:
                    end = start + space_pos

        chunk_text_content = text[start:end].strip()
        if chunk_text_content:
            chunks.append(Chunk(content=chunk_text_content, index=idx))
            idx += 1

        start = end - overlap
        if start >= len(text):
            break

    return chunks


def _chunk_by_paragraph(text: str, chunk_size: int, overlap: int) -> List[Chunk]:
    """Split text by paragraphs, merging small ones."""
    paragraphs = re.split(r"\n\s*\n", text)
    chunks: List[Chunk] = []
    current = ""
    idx = 0

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        if len(current) + len(para) + 1 > chunk_size and current:
            chunks.append(Chunk(content=current.strip(), index=idx))
            idx += 1
            # Keep overlap from end of current chunk
            if overlap > 0:
                current = current[-overlap:] + "\n\n" + para
            else:
                current = para
        else:
            current = current + "\n\n" + para if current else para

    if current.strip():
        chunks.append(Chunk(content=current.strip(), index=idx))

    return chunks


def _chunk_by_sentence(text: str, chunk_size: int, overlap: int) -> List[Chunk]:
    """Split text by sentences, merging into chunks."""
    # Split on sentence boundaries
    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks: List[Chunk] = []
    current = ""
    idx = 0

    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue

        if len(current) + len(sentence) + 1 > chunk_size and current:
            chunks.append(Chunk(content=current.strip(), index=idx))
            idx += 1
            if overlap > 0:
                current = current[-overlap:] + " " + sentence
            else:
                current = sentence
        else:
            current = current + " " + sentence if current else sentence

    if current.strip():
        chunks.append(Chunk(content=current.strip(), index=idx))

    return chunks


def chunk_with_pages(
    pages: List[str],
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> List[Chunk]:
    """Chunk text from multiple pages, preserving page numbers."""
    chunks: List[Chunk] = []
    global_idx = 0

    for page_num, page_text in enumerate(pages, start=1):
        if not page_text.strip():
            continue
        page_chunks = chunk_text(page_text, chunk_size, chunk_overlap)
        for c in page_chunks:
            c.index = global_idx
            c.page_number = page_num
            chunks.append(c)
            global_idx += 1

    return chunks
