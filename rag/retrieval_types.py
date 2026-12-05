"""Shared result type for page-aware retrieval implementations."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RetrievedChunk:
    text: str
    document_id: str
    filename: str
    page_number: int
    score: float
