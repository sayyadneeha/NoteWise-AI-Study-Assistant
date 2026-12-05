"""Create and cache RAG services for the current Flask application."""

from flask import current_app

from rag.local_qa import LocalNotesAnswerGenerator, LocalTextRetriever
from rag.qa_chain import RAGQuestionAnswerer


def get_question_answerer() -> RAGQuestionAnswerer:
    answerer = current_app.extensions.get("rag_question_answerer")
    if answerer is None:
        retriever = current_app.extensions.get("local_text_retriever")
        if retriever is None:
            retriever = LocalTextRetriever(
                upload_root=current_app.config["UPLOAD_FOLDER"],
                chunk_size=current_app.config["RAG_CHUNK_SIZE"],
                chunk_overlap=current_app.config["RAG_CHUNK_OVERLAP"],
            )
            current_app.extensions["local_text_retriever"] = retriever
        answerer = RAGQuestionAnswerer(
            retriever=retriever,
            answer_generator=LocalNotesAnswerGenerator(),
            top_k=current_app.config["RAG_TOP_K"],
        )
        current_app.extensions["rag_question_answerer"] = answerer
    return answerer
