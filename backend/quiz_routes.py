"""API route for generating multiple-choice quizzes from uploaded PDF notes."""

import hashlib
import hmac
import logging
import re
from uuid import uuid4

from flask import Blueprint, current_app, jsonify, request, session
from werkzeug.exceptions import BadRequest

from backend.quiz_performance_service import build_performance_summary
from backend.pdf_service import PDFUploadError
from backend.quiz_service import QuizServiceError
from backend.quiz_services import get_chapter_quiz_service
from backend.student_session import get_or_create_student_id
from database.quiz_attempt_store import (
    QuizAttemptStoreError,
    get_quiz_attempt_store,
)
from database.supabase_client import SupabaseConfigurationError
from rag.exceptions import RAGServiceError

quiz_blueprint = Blueprint("quizzes", __name__)
logger = logging.getLogger(__name__)
_SAFE_DOCUMENT_ID = re.compile(r"[a-f0-9]{32}\Z")
_SAFE_CHAPTER_ID = re.compile(r"(?:all|chapter-[1-9][0-9]*)\Z")
_SAFE_QUIZ_ID = re.compile(r"[a-f0-9]{32}\Z")
_SAFE_ANSWER_DIGEST = re.compile(r"[a-f0-9]{64}\Z")


@quiz_blueprint.post("/api/quizzes")
def generate_quiz():
    if not request.is_json:
        return _error_response(
            "Send document_id and chapter_id as JSON.",
            "json_required",
            415,
        )
    try:
        payload = request.get_json()
    except BadRequest:
        return _error_response("The request body must be valid JSON.", "invalid_json", 400)
    if not isinstance(payload, dict):
        return _error_response(
            "The request body must be a JSON object.", "invalid_json", 400
        )

    document_id = payload.get("document_id")
    chapter_id = payload.get("chapter_id")
    if not isinstance(document_id, str) or not _SAFE_DOCUMENT_ID.fullmatch(document_id):
        return _error_response(
            "Select a valid uploaded PDF.", "invalid_document_id", 400
        )
    if not isinstance(chapter_id, str) or not _SAFE_CHAPTER_ID.fullmatch(chapter_id):
        return _error_response(
            "Select a valid chapter or the entire document.", "invalid_chapter_id", 400
        )

    try:
        result = get_chapter_quiz_service().generate(
            student_id=get_or_create_student_id(),
            document_id=document_id,
            chapter_id=chapter_id,
        )
    except FileNotFoundError:
        return _error_response(
            "That PDF was not found in your study workspace.",
            "document_not_found",
            404,
        )
    except PDFUploadError as error:
        return _error_response(error.message, error.code, error.status_code)
    except QuizServiceError as error:
        return _error_response(error.message, error.code, error.status_code)
    except RAGServiceError as error:
        logger.warning("Quiz generation failed (%s): %s", error.code, error.message)
        return _error_response(error.message, error.code, error.status_code)
    except (OSError, ValueError):
        logger.exception("Could not generate a quiz from the selected PDF.")
        return _error_response(
            "The selected PDF could not be processed. Please try again.",
            "quiz_processing_error",
            500,
        )
    quiz_id = uuid4().hex
    answer_digests = [
        _quiz_answer_digest(quiz_id, index, question["correct_option"])
        for index, question in enumerate(result["questions"])
    ]
    answer_sessions = session.get("quiz_answer_digests", {})
    if not isinstance(answer_sessions, dict):
        answer_sessions = {}
    answer_sessions[quiz_id] = {
        "answer_digests": answer_digests,
        "document_id": result["document_id"],
        "filename": result["filename"],
        "chapter_id": chapter_id,
        "chapter_title": result["chapter_title"],
    }
    if len(answer_sessions) > 3:
        answer_sessions = dict(list(answer_sessions.items())[-3:])
    session["quiz_answer_digests"] = answer_sessions

    public_result = {
        **result,
        "quiz_id": quiz_id,
        "questions": [
            {
                key: value
                for key, value in question.items()
                if key != "correct_option"
            }
            for question in result["questions"]
        ],
    }
    return jsonify(public_result)


@quiz_blueprint.post("/api/quizzes/attempts")
def save_quiz_attempt():
    if not request.is_json:
        return _error_response(
            "Send quiz_id and selected_options as JSON.",
            "json_required",
            415,
        )
    try:
        payload = request.get_json()
    except BadRequest:
        return _error_response("The request body must be valid JSON.", "invalid_json", 400)
    if not isinstance(payload, dict):
        return _error_response(
            "The request body must be a JSON object.", "invalid_json", 400
        )

    quiz_id = payload.get("quiz_id")
    selected_options = payload.get("selected_options")
    if not isinstance(quiz_id, str) or not _SAFE_QUIZ_ID.fullmatch(quiz_id):
        return _error_response("A valid quiz ID is required.", "invalid_quiz_id", 400)
    answer_sessions = session.get("quiz_answer_digests", {})
    quiz = answer_sessions.get(quiz_id) if isinstance(answer_sessions, dict) else None
    if not isinstance(quiz, dict):
        return _error_response(
            "This quiz is no longer available to score. Generate a new quiz and try again.",
            "quiz_not_found",
            404,
        )

    answer_digests = quiz.get("answer_digests")
    if (
        not isinstance(answer_digests, list)
        or not answer_digests
        or any(
            not isinstance(digest, str)
            or not _SAFE_ANSWER_DIGEST.fullmatch(digest)
            for digest in answer_digests
        )
        or not isinstance(selected_options, list)
        or len(selected_options) != len(answer_digests)
        or any(
            type(option) is not int or not 0 <= option < 4
            for option in selected_options
        )
    ):
        return _error_response(
            "Select one answer for every question before saving your result.",
            "invalid_quiz_answers",
            400,
        )

    correct_options = []
    for question_index, answer_digest in enumerate(answer_digests):
        matching_options = [
            option
            for option in range(4)
            if hmac.compare_digest(
                answer_digest,
                _quiz_answer_digest(quiz_id, question_index, option),
            )
        ]
        if len(matching_options) != 1:
            return _error_response(
                "The saved answer key for this quiz is invalid. Generate a new quiz.",
                "invalid_quiz_key",
                400,
            )
        correct_options.append(matching_options[0])

    correct_count = sum(
        selected == correct
        for selected, correct in zip(selected_options, correct_options)
    )
    question_count = len(correct_options)
    score_percent = round(correct_count * 100 / question_count, 2)
    attempt = {
        "quiz_id": quiz_id,
        "student_id": get_or_create_student_id(),
        "document_id": quiz["document_id"],
        "filename": quiz["filename"],
        "chapter_id": quiz["chapter_id"],
        "chapter_title": quiz["chapter_title"],
        "question_count": question_count,
        "correct_answers": correct_count,
        "score_percent": score_percent,
    }

    try:
        saved_attempt = get_quiz_attempt_store().save_attempt(attempt)
    except SupabaseConfigurationError as error:
        current_app.logger.warning("Quiz result was not saved (%s).", error.code)
        return _error_response(error.message, error.code, error.status_code)
    except QuizAttemptStoreError as error:
        current_app.logger.warning("Quiz result was not saved (%s).", error.code)
        return _error_response(error.message, error.code, error.status_code)

    answer_sessions.pop(quiz_id, None)
    session["quiz_answer_digests"] = answer_sessions
    return jsonify(
        {
            "quiz_id": quiz_id,
            "correct_count": correct_count,
            "question_count": question_count,
            "score_percent": score_percent,
            "correct_options": correct_options,
            "created_at": saved_attempt["created_at"],
        }
    ), 201


@quiz_blueprint.get("/api/performance")
def get_quiz_performance():
    try:
        attempts = get_quiz_attempt_store().list_for_student(
            get_or_create_student_id()
        )
        summary = build_performance_summary(attempts)
    except SupabaseConfigurationError as error:
        current_app.logger.warning("Quiz history is unavailable (%s).", error.code)
        return _error_response(error.message, error.code, error.status_code)
    except QuizAttemptStoreError as error:
        current_app.logger.warning("Quiz history is unavailable (%s).", error.code)
        return _error_response(error.message, error.code, error.status_code)
    except (KeyError, TypeError, ValueError):
        current_app.logger.exception("Supabase returned invalid quiz history data.")
        return _error_response(
            "Quiz history contains invalid data and could not be displayed.",
            "invalid_quiz_history",
            502,
        )
    return jsonify(summary)


def _error_response(message: str, code: str, status_code: int):
    return jsonify({"error": message, "code": code}), status_code


def _quiz_answer_digest(quiz_id: str, question_index: int, option: int) -> str:
    secret_key = current_app.secret_key
    if secret_key is None:
        raise RuntimeError("Flask SECRET_KEY is required to score quiz attempts.")
    key = secret_key if isinstance(secret_key, bytes) else secret_key.encode("utf-8")
    answer = f"{quiz_id}:{question_index}:{option}".encode("utf-8")
    return hmac.new(key, answer, hashlib.sha256).hexdigest()
