"""Question answering using retrieved passages from a student's PDF notes."""

import re
from dataclasses import dataclass
from typing import Protocol

from rag.answering import NO_ANSWER
from rag.retrieval_types import RetrievedChunk


class NoteRetriever(Protocol):
    def retrieve(
        self, student_id: str, question: str, top_k: int = 5
    ) -> list[RetrievedChunk]: ...


class NoteAnswerGenerator(Protocol):
    def generate(
        self,
        question: str,
        contexts: list[dict],
        conversation_history: list[dict] | None = None,
    ) -> str: ...


@dataclass(frozen=True)
class RAGAnswer:
    answer: str
    sources: list[dict]
    grounded: bool


class RAGQuestionAnswerer:
    def __init__(
        self,
        retriever: NoteRetriever,
        answer_generator: NoteAnswerGenerator,
        top_k: int = 5,
    ) -> None:
        if top_k < 1:
            raise ValueError("top_k must be greater than zero.")
        self.retriever = retriever
        self.answer_generator = answer_generator
        self.top_k = top_k

    def answer(
        self,
        student_id: str,
        question: str,
        conversation_history: list[dict] | None = None,
    ) -> RAGAnswer:
        """Answer from a student's retrieved notes or return a clear no-answer."""
        conversation_history = conversation_history or []
        chunks = self.retriever.retrieve(
            student_id=student_id,
            question=self._retrieval_query(question, conversation_history),
            top_k=self.top_k,
        )
        if not chunks:
            return RAGAnswer(NO_ANSWER, [], False)

        contexts, sources = self._group_sources(chunks)
        answer = self.answer_generator.generate(
            question, contexts, conversation_history
        )
        if answer.casefold() == NO_ANSWER.casefold():
            return RAGAnswer(NO_ANSWER, [], False)
        cited_sources = set(re.findall(r"\[(S\d+)\]", answer))
        valid_sources = {context["source_id"] for context in contexts}
        if not cited_sources or not cited_sources.issubset(valid_sources):
            return RAGAnswer(NO_ANSWER, [], False)
        cited_references = [
            source for source in sources if source["source_id"] in cited_sources
        ]
        return RAGAnswer(answer, cited_references, True)

    @staticmethod
    def _retrieval_query(question: str, conversation_history: list[dict]) -> str:
        recent_context = conversation_history[-4:]
        if not recent_context:
            return question
        earlier_messages = "\n".join(
            f"{message['role']}: {message['content'][:500]}"
            for message in recent_context
        )
        return f"{question}\nEarlier conversation for context:\n{earlier_messages}"

    @staticmethod
    def _group_sources(chunks: list[RetrievedChunk]) -> tuple[list[dict], list[dict]]:
        contexts_by_page: dict[tuple[str, int], dict] = {}
        for chunk in chunks:
            key = (chunk.document_id, chunk.page_number)
            source = contexts_by_page.get(key)
            if source is None:
                source = {
                    "source_id": f"S{len(contexts_by_page) + 1}",
                    "document_id": chunk.document_id,
                    "filename": chunk.filename,
                    "page_number": chunk.page_number,
                    "score": chunk.score,
                    "text_parts": [],
                }
                contexts_by_page[key] = source
            source["score"] = max(source["score"], chunk.score)
            if chunk.text not in source["text_parts"]:
                source["text_parts"].append(chunk.text)

        contexts = []
        sources = []
        for source in contexts_by_page.values():
            contexts.append(
                {
                    **source,
                    "text": "\n\n".join(source.pop("text_parts")),
                }
            )
            sources.append(
                {
                    key: source[key]
                    for key in ("source_id", "document_id", "filename", "page_number", "score")
                }
            )
        return contexts, sources
