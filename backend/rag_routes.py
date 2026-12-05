"""Chat API routes for grounded answers from a student's uploaded PDFs."""

from flask import Blueprint, current_app, jsonify, request
from werkzeug.exceptions import BadRequest

from backend.rag_services import get_question_answerer
from backend.student_session import get_or_create_student_id
from rag.exceptions import RAGServiceError

rag_blueprint = Blueprint("rag", __name__)
MAX_CONVERSATION_MESSAGES = 12
MAX_CONVERSATION_MESSAGE_LENGTH = 4000


@rag_blueprint.post("/api/chat")
def answer_question():
    if not request.is_json:
        return jsonify(
            {
                "error": "Send the question as JSON with a question field.",
                "code": "json_required",
            }
        ), 415
    try:
        payload = request.get_json()
    except BadRequest:
        return jsonify(
            {"error": "The request body must be valid JSON.", "code": "invalid_json"}
        ), 400
    if not isinstance(payload, dict):
        return jsonify(
            {"error": "The request body must be a JSON object.", "code": "invalid_json"}
        ), 400

    question = payload.get("question")
    if not isinstance(question, str) or not question.strip():
        return jsonify(
            {"error": "Enter a question about your notes.", "code": "question_required"}
        ), 400
    question = question.strip()
    if len(question) > 2000:
        return jsonify(
            {
                "error": "Questions must be 2,000 characters or fewer.",
                "code": "question_too_long",
            }
        ), 400

    history_payload = payload.get("history", [])
    if not isinstance(history_payload, list) or len(history_payload) > MAX_CONVERSATION_MESSAGES:
        return jsonify(
            {
                "error": "Chat history must contain no more than 12 recent messages.",
                "code": "invalid_history",
            }
        ), 400
    conversation_history = []
    for message in history_payload:
        if not isinstance(message, dict):
            return jsonify(
                {"error": "Each history item must be a message object.", "code": "invalid_history"}
            ), 400
        role = message.get("role")
        content = message.get("content")
        if (
            not isinstance(role, str)
            or role not in {"user", "assistant"}
            or not isinstance(content, str)
            or not content.strip()
            or len(content) > MAX_CONVERSATION_MESSAGE_LENGTH
        ):
            return jsonify(
                {
                    "error": "Chat history contains an invalid role or message.",
                    "code": "invalid_history",
                }
            ), 400
        conversation_history.append({"role": role, "content": content.strip()})

    try:
        result = get_question_answerer().answer(
            student_id=get_or_create_student_id(),
            question=question,
            conversation_history=conversation_history,
        )
    except RAGServiceError as error:
        current_app.logger.warning("RAG request failed (%s): %s", error.code, error.message)
        return jsonify({"error": error.message, "code": error.code}), error.status_code

    return jsonify(
        {
            "answer": result.answer,
            "sources": result.sources,
            "grounded": result.grounded,
        }
    )
