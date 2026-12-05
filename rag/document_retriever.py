"""Index a student's PDFs and retrieve their most relevant text chunks."""

import json
import os
import re
import tempfile
from pathlib import Path

from backend.pdf_service import PDFUploadError, extract_pdf_text
from rag.chunking import chunk_pages
from rag.embeddings import SentenceTransformerEmbedder
from rag.exceptions import RAGServiceError
from rag.retrieval_types import RetrievedChunk
from rag.vector_store import FaissVectorStore

_DOCUMENT_ID = re.compile(r"[a-f0-9]{32}\Z")


class DocumentRetriever:
    def __init__(
        self,
        upload_root: str | Path,
        embedder: SentenceTransformerEmbedder,
        minimum_similarity: float = 0.3,
        chunk_size: int = 1000,
        chunk_overlap: int = 150,
    ) -> None:
        if not -1 <= minimum_similarity <= 1:
            raise ValueError("minimum_similarity must be between -1 and 1.")
        self.upload_root = Path(upload_root)
        self.embedder = embedder
        self.minimum_similarity = minimum_similarity
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def index_document(
        self,
        student_id: str,
        document_id: str,
        filename: str,
        page_texts: tuple[tuple[int, str], ...],
    ) -> int:
        """Create and persist a FAISS index and its page-aware chunk metadata."""
        self._validate_ids(student_id, document_id)
        chunks = chunk_pages(
            page_texts,
            document_id=document_id,
            filename=filename,
            chunk_size=self.chunk_size,
            overlap=self.chunk_overlap,
        )
        if not chunks:
            return 0

        vectors = self.embedder.encode([chunk.text for chunk in chunks])
        if vectors.shape[0] != len(chunks):
            raise RAGServiceError(
                "The embedding count did not match the document chunks.",
                "embedding_shape_invalid",
            )
        vector_store = FaissVectorStore.from_vectors(vectors)
        index_directory = self._index_directory(student_id)
        index_path = index_directory / f"{document_id}.faiss"
        metadata_path = index_directory / f"{document_id}.json"

        vector_store.save(index_path)
        self._write_metadata(
            metadata_path,
            {
                "document_id": document_id,
                "filename": filename,
                "embedding_model": self.embedder.model_name,
                "chunks": [
                    {
                        "text": chunk.text,
                        "page_number": chunk.page_number,
                    }
                    for chunk in chunks
                ],
            },
        )
        return len(chunks)

    def retrieve(
        self,
        student_id: str,
        question: str,
        top_k: int = 5,
    ) -> list[RetrievedChunk]:
        """Search only the PDFs belonging to this student's session."""
        self._validate_ids(student_id)
        if top_k < 1:
            raise ValueError("top_k must be greater than zero.")
        self._ensure_student_indexes(student_id)

        index_directory = self._index_directory(student_id)
        if not index_directory.is_dir():
            return []

        index_paths = sorted(index_directory.glob("*.faiss"))
        if not index_paths:
            return []

        query_vector = self.embedder.encode([question])[0]
        results: list[RetrievedChunk] = []
        for index_path in index_paths:
            document_id = index_path.stem
            if not _DOCUMENT_ID.fullmatch(document_id):
                continue
            metadata_path = index_directory / f"{document_id}.json"
            if not metadata_path.is_file():
                raise RAGServiceError(
                    "A saved document index is missing its metadata. Re-upload the PDF.",
                    "index_metadata_missing",
                )
            vector_store, chunks, filename = self._load_document_index(
                index_path, metadata_path, document_id
            )
            for chunk_index, score in vector_store.search(query_vector, top_k):
                if score < self.minimum_similarity:
                    continue
                chunk = chunks[chunk_index]
                results.append(
                    RetrievedChunk(
                        text=chunk["text"],
                        document_id=document_id,
                        filename=filename,
                        page_number=chunk["page_number"],
                        score=score,
                    )
                )

        results.sort(key=lambda result: result.score, reverse=True)
        return results[:top_k]

    def _ensure_student_indexes(self, student_id: str) -> None:
        student_directory = self.upload_root / student_id
        if not student_directory.is_dir():
            return

        index_directory = self._index_directory(student_id)
        for pdf_path in sorted(student_directory.glob("*.pdf")):
            document_id = pdf_path.stem
            if not _DOCUMENT_ID.fullmatch(document_id):
                continue
            index_path = index_directory / f"{document_id}.faiss"
            metadata_path = index_directory / f"{document_id}.json"
            if index_path.is_file() and metadata_path.is_file():
                try:
                    saved_metadata = json.loads(
                        metadata_path.read_text(encoding="utf-8")
                    )
                except (OSError, ValueError):
                    saved_metadata = None
                if (
                    isinstance(saved_metadata, dict)
                    and saved_metadata.get("embedding_model")
                    == self.embedder.model_name
                ):
                    continue

            try:
                content = pdf_path.read_bytes()
                extracted = extract_pdf_text(pdf_path.name, content)
                filename = self._get_stored_filename(
                    student_directory, document_id, pdf_path.name
                )
            except OSError as error:
                raise RAGServiceError(
                    "A saved PDF could not be read while preparing search.",
                    "document_read_error",
                ) from error
            except PDFUploadError as error:
                raise RAGServiceError(
                    "A saved PDF could not be processed. Upload it again.",
                    "document_pdf_invalid",
                    422,
                ) from error

            if not extracted.text:
                continue
            self.index_document(
                student_id=student_id,
                document_id=document_id,
                filename=filename,
                page_texts=extracted.page_texts,
            )

    @staticmethod
    def _get_stored_filename(
        student_directory: Path, document_id: str, fallback: str
    ) -> str:
        metadata_path = student_directory / f"{document_id}.json"
        if not metadata_path.is_file():
            return fallback
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise RAGServiceError(
                "A saved PDF's filename metadata could not be read.",
                "document_metadata_invalid",
            ) from error
        if (
            not isinstance(metadata, dict)
            or metadata.get("document_id") != document_id
            or not isinstance(metadata.get("filename"), str)
        ):
            raise RAGServiceError(
                "A saved PDF's filename metadata is invalid.",
                "document_metadata_invalid",
            )
        return metadata["filename"]

    def _index_directory(self, student_id: str) -> Path:
        return self.upload_root / student_id / "rag"

    @staticmethod
    def _validate_ids(student_id: str, document_id: str | None = None) -> None:
        if not _DOCUMENT_ID.fullmatch(student_id):
            raise ValueError("student_id must be a server-generated session ID.")
        if document_id is not None and not _DOCUMENT_ID.fullmatch(document_id):
            raise ValueError("document_id must be a server-generated document ID.")

    @staticmethod
    def _write_metadata(path: Path, metadata: dict) -> None:
        descriptor, temporary_name = tempfile.mkstemp(
            dir=path.parent, prefix=".metadata-", suffix=".tmp"
        )
        os.close(descriptor)
        temporary_path = Path(temporary_name)
        try:
            with temporary_path.open("w", encoding="utf-8") as file:
                json.dump(metadata, file, ensure_ascii=False)
            os.replace(temporary_path, path)
        except (OSError, ValueError) as error:
            temporary_path.unlink(missing_ok=True)
            raise RAGServiceError(
                "Document chunk metadata could not be saved.",
                "metadata_storage_error",
            ) from error

    def _load_document_index(
        self, index_path: Path, metadata_path: Path, document_id: str
    ) -> tuple[FaissVectorStore, list[dict], str]:
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            vector_store = FaissVectorStore.load(index_path)
        except RAGServiceError:
            raise
        except (OSError, RuntimeError, ValueError) as error:
            raise RAGServiceError(
                "A saved document index could not be read. Re-upload the PDF.",
                "index_read_error",
            ) from error

        if not isinstance(metadata, dict):
            raise RAGServiceError(
                "A saved document index has invalid metadata. Re-upload the PDF.",
                "index_metadata_invalid",
            )
        chunks = metadata.get("chunks")
        filename = metadata.get("filename")
        if (
            metadata.get("document_id") != document_id
            or metadata.get("embedding_model") != self.embedder.model_name
            or not isinstance(filename, str)
            or not isinstance(chunks, list)
            or len(chunks) != vector_store.size
            or any(
                not isinstance(chunk, dict)
                or not isinstance(chunk.get("text"), str)
                or not isinstance(chunk.get("page_number"), int)
                for chunk in chunks
            )
        ):
            raise RAGServiceError(
                "A saved document index is incomplete. Re-upload the PDF.",
                "index_metadata_invalid",
            )
        return vector_store, chunks, filename
