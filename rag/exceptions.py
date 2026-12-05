"""Errors that can be reported safely by the RAG API."""


class RAGServiceError(RuntimeError):
    """A configuration, model, or index error that prevents RAG processing."""

    def __init__(
        self, message: str, code: str = "rag_unavailable", status_code: int = 503
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
