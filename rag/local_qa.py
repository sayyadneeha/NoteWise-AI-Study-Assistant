"""Offline text retrieval and extractive answers grounded in uploaded PDFs."""

import re
from pathlib import Path

from backend.document_store import list_student_documents, read_student_document
from backend.pdf_service import PDFUploadError, extract_pdf_text
from rag.answering import NO_ANSWER
from rag.chunking import chunk_pages
from rag.exceptions import RAGServiceError
from rag.retrieval_types import RetrievedChunk

_WORD = re.compile(r"[a-z0-9]+", re.IGNORECASE)
_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+|\n+")
_STOP_WORDS = {
    "a", "about", "after", "again", "all", "also", "am", "an", "and", "any",
    "are", "as", "at", "be", "because", "been", "before", "being", "between",
    "both", "but", "by", "can", "could", "did", "do", "does", "doing", "down",
    "during", "each", "explain", "for", "from", "further", "give", "had", "has",
    "have", "having", "he", "her", "here", "him", "his", "how", "i", "if", "in",
    "into", "is", "it", "its", "just", "me", "more", "most", "my", "no", "nor",
    "not", "of", "off", "on", "once", "only", "or", "other", "our", "out", "over",
    "own", "please", "same", "she", "should", "so", "some", "such", "tell", "than",
    "that", "the", "their", "them", "then", "there", "these", "they", "this",
    "those", "through", "to", "too", "under", "until", "up", "very", "was", "we",
    "were", "what", "when", "where", "which", "while", "who", "whom", "why",
    "will", "with", "would", "you", "your",
}


def _terms(text: str) -> set[str]:
    terms = set()
    for word in _WORD.findall(text.casefold()):
        if word in _STOP_WORDS or len(word) < 2:
            continue
        if len(word) > 5 and word.endswith("ies"):
            word = word[:-3] + "y"
        elif len(word) > 5 and word.endswith("ing"):
            word = word[:-3]
        elif len(word) > 4 and word.endswith("ed"):
            word = word[:-2]
        elif len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        terms.add(word)
    return terms


class LocalTextRetriever:
    """Rank source chunks using local word overlap without model downloads."""

    def __init__(
        self,
        upload_root: str | Path,
        chunk_size: int = 1000,
        chunk_overlap: int = 150,
    ) -> None:
        if chunk_size < 1:
            raise ValueError("chunk_size must be greater than zero.")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size.")
        self.upload_root = Path(upload_root)
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def retrieve(
        self, student_id: str, question: str, top_k: int = 5
    ) -> list[RetrievedChunk]:
        """Return the most lexically relevant chunks from one student's PDFs."""
        if top_k < 1:
            raise ValueError("top_k must be greater than zero.")
        query_terms = _terms(question)
        if not query_terms:
            return []

        try:
            documents = list_student_documents(self.upload_root, student_id)
            results: list[RetrievedChunk] = []
            for listed_document in documents:
                document = read_student_document(
                    self.upload_root, student_id, listed_document["document_id"]
                )
                extracted = extract_pdf_text(document.filename, document.content)
                for chunk in chunk_pages(
                    extracted.page_texts,
                    document_id=document.document_id,
                    filename=document.filename,
                    chunk_size=self.chunk_size,
                    overlap=self.chunk_overlap,
                ):
                    matched_terms = query_terms.intersection(_terms(chunk.text))
                    if not matched_terms:
                        continue
                    results.append(
                        RetrievedChunk(
                            text=chunk.text,
                            document_id=chunk.document_id,
                            filename=chunk.filename,
                            page_number=chunk.page_number,
                            score=len(matched_terms) / len(query_terms),
                        )
                    )
        except PDFUploadError as error:
            raise RAGServiceError(
                error.message, error.code, error.status_code
            ) from error
        except (OSError, ValueError) as error:
            raise RAGServiceError(
                "An uploaded PDF could not be searched. Try uploading it again.",
                "document_read_error",
                500,
            ) from error

        results.sort(
            key=lambda result: (
                result.score,
                result.filename.casefold(),
                -result.page_number,
            ),
            reverse=True,
        )
        return results[:top_k]


class LocalNotesAnswerGenerator:
    """Return matching sentences verbatim rather than inventing a response."""

    def generate(
        self,
        question: str,
        contexts: list[dict],
        conversation_history: list[dict] | None = None,
    ) -> str:
        query_terms = _terms(question)
        matches: list[tuple[int, str, str]] = []
        seen_sentences: set[str] = set()
        for context in contexts:
            for sentence in _SENTENCE_BOUNDARY.split(context["text"]):
                sentence = " ".join(sentence.split()).strip()
                key = sentence.casefold()
                overlap = len(query_terms.intersection(_terms(sentence)))
                if sentence and overlap and key not in seen_sentences:
                    seen_sentences.add(key)
                    matches.append(
                        (overlap, context["source_id"], sentence)
                    )

        matches.sort(key=lambda item: item[0], reverse=True)
        if not matches:
            return NO_ANSWER

        heading = "Your notes describe it this way:"
        passages = [
            f"[{source_id}] {sentence}"
            for _, source_id, sentence in matches[:3]
        ]
        return (
            f"{heading}\n\n"
            + "\n\n".join(passages)
            + "\n\nThis local answer quotes matching note text; it does not add facts."
        )
