"""FAISS inner-product vector index for normalized embeddings."""

import os
import tempfile
from pathlib import Path

import numpy as np

from rag.exceptions import RAGServiceError


def _faiss_module():
    try:
        import faiss
    except ImportError as error:
        raise RAGServiceError(
            "FAISS is not installed. Run pip install -r requirements.txt.",
            "faiss_dependency_missing",
        ) from error
    return faiss


class FaissVectorStore:
    def __init__(self, index) -> None:
        self._index = index

    @classmethod
    def from_vectors(cls, vectors: np.ndarray) -> "FaissVectorStore":
        matrix = np.ascontiguousarray(vectors, dtype=np.float32)
        if matrix.ndim != 2 or matrix.shape[0] == 0 or matrix.shape[1] == 0:
            raise ValueError("FAISS requires a non-empty 2D embedding matrix.")
        if not np.isfinite(matrix).all():
            raise ValueError("FAISS embeddings must contain finite values.")

        faiss = _faiss_module()
        index = faiss.IndexFlatIP(matrix.shape[1])
        index.add(matrix)
        return cls(index)

    @classmethod
    def load(cls, path: str | Path) -> "FaissVectorStore":
        faiss = _faiss_module()
        return cls(faiss.read_index(str(path)))

    @property
    def size(self) -> int:
        return self._index.ntotal

    def search(self, query_vector: np.ndarray, limit: int) -> list[tuple[int, float]]:
        if limit < 1:
            raise ValueError("limit must be greater than zero.")
        if self.size == 0:
            return []

        query = np.ascontiguousarray(query_vector, dtype=np.float32)
        if query.ndim == 1:
            query = query.reshape(1, -1)
        if query.ndim != 2 or query.shape != (1, self._index.d):
            raise ValueError("The query vector dimension does not match the FAISS index.")
        if not np.isfinite(query).all():
            raise ValueError("The query vector must contain finite values.")

        scores, indices = self._index.search(query, min(limit, self.size))
        return [
            (int(index), float(score))
            for index, score in zip(indices[0], scores[0])
            if index >= 0
        ]

    def save(self, path: str | Path) -> None:
        faiss = _faiss_module()
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            dir=destination.parent, prefix=".faiss-", suffix=".tmp"
        )
        os.close(descriptor)
        temporary_path = Path(temporary_name)
        try:
            faiss.write_index(self._index, str(temporary_path))
            os.replace(temporary_path, destination)
        except (OSError, RuntimeError) as error:
            temporary_path.unlink(missing_ok=True)
            raise RAGServiceError(
                "The FAISS document index could not be saved.",
                "faiss_storage_error",
            ) from error
