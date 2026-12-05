"""Split page text into overlapping chunks that retain their source location."""

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class TextChunk:
    text: str
    document_id: str
    filename: str
    page_number: int


def _split_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    chunks: list[str] = []
    start = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            boundary = max(text.rfind("\n", start, end), text.rfind(" ", start, end))
            if boundary > start + int(chunk_size * 0.65):
                end = boundary + 1

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end == len(text):
            break
        start = max(start + 1, end - overlap)

    return chunks


def chunk_pages(
    pages: Iterable[tuple[int, str]],
    document_id: str,
    filename: str,
    chunk_size: int = 1000,
    overlap: int = 150,
) -> list[TextChunk]:
    """Chunk each PDF page separately so every result keeps its page number."""
    if chunk_size < 1:
        raise ValueError("chunk_size must be greater than zero.")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be at least zero and smaller than chunk_size.")

    chunks: list[TextChunk] = []
    for page_number, text in pages:
        if page_number < 1:
            raise ValueError("PDF page numbers start at one.")
        for piece in _split_text(text.strip(), chunk_size, overlap):
            chunks.append(
                TextChunk(
                    text=piece,
                    document_id=document_id,
                    filename=filename,
                    page_number=page_number,
                )
            )
    return chunks
