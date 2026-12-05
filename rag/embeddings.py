"""Sentence Transformers embedding generation."""

from httpx import HTTPError
import numpy as np

from rag.exceptions import RAGServiceError


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str, model=None) -> None:
        self.model_name = model_name
        self._model = model

    def _load_model(self):
        if self._model is not None:
            return self._model
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as error:
            raise RAGServiceError(
                "Sentence Transformers is not installed. Run pip install -r requirements.txt.",
                "embedding_dependency_missing",
            ) from error

        try:
            self._model = SentenceTransformer(self.model_name)
        except (HTTPError, ImportError, OSError, RuntimeError, ValueError) as error:
            raise RAGServiceError(
                "The embedding model could not be loaded. Check your internet connection and model settings.",
                "embedding_model_unavailable",
            ) from error
        return self._model

    def encode(self, texts: list[str]) -> np.ndarray:
        """Return normalized float32 vectors in the same order as the input."""
        if not texts:
            return np.empty((0, 0), dtype=np.float32)
        if any(not text.strip() for text in texts):
            raise ValueError("Embedding input must not contain blank text.")

        try:
            encoded = self._load_model().encode(
                texts,
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        except RAGServiceError:
            raise
        except (HTTPError, OSError, RuntimeError, ValueError) as error:
            raise RAGServiceError(
                "The embedding model could not encode the supplied text.",
                "embedding_failed",
            ) from error

        vectors = np.asarray(encoded, dtype=np.float32)
        if vectors.ndim == 1:
            vectors = vectors.reshape(1, -1)
        if vectors.ndim != 2 or vectors.shape[0] != len(texts):
            raise RAGServiceError(
                "The embedding model returned an unexpected vector shape.",
                "embedding_shape_invalid",
            )
        if not np.isfinite(vectors).all():
            raise RAGServiceError(
                "The embedding model returned invalid numeric values.",
                "embedding_values_invalid",
            )

        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        if np.any(norms == 0):
            raise RAGServiceError(
                "The embedding model returned a zero-length vector.",
                "embedding_values_invalid",
            )
        return np.ascontiguousarray(vectors / norms, dtype=np.float32)
