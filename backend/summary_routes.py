"""API routes for selecting student PDFs and generating chapter summaries."""

import logging
import re

from flask import Blueprint, current_app, jsonify, request
from werkzeug.exceptions import BadRequest

from backend.pdf_service import PDFUploadError
from backend.student_session import get_or_create_student_id
from backend.summary_service import SummaryServiceError
from backend.summary_services import get_chapter_summary_service
from rag.exceptions import RAGServiceError

summary_blueprint = Blueprint("summaries", __name__)
logger = logging.getLogger(__name__)
_SAFE_DOCUMENT_ID = re.compile(r"[a-f0-9]{32}\Z")
_SAFE_CHAPTER_ID = re.compile(r"(?:all|chapter-[1-9][0-9]*)\Z")


@summary_blueprint.get("/api/summaries/documents")
def list_summary_documents():
    try:
        documents = get_chapter_summary_service().list_documents(
            get_or_create_student_id()
        )
    except (OSError, ValueError):
        logger.exception("Could not list documents for chapter summaries.")
        return _error_response(
            "Your uploaded documents could not be loaded. Please try again.",
            "document_storage_error",
            500,
        )
    return jsonify({"documents": documents})


@summary_blueprint.get("/api/summaries/chapters")
def list_document_chapters():
    document_id = request.args.get("document_id", "")
    if not _SAFE_DOCUMENT_ID.fullmatch(document_id):
        return _error_response(
            "Select a valid uploaded PDF.", "invalid_document_id", 400
        )
    try:
        result = get_chapter_summary_service().get_chapters(
            get_or_create_student_id(), document_id
        )
    except FileNotFoundError:
        return _error_response(
            "That PDF was not found in your study workspace.",
            "document_not_found",
            404,
        )
    except PDFUploadError as error:
        return _error_response(error.message, error.code, error.status_code)
    except SummaryServiceError as error:
        return _error_response(error.message, error.code, error.status_code)
    except (OSError, ValueError):
        logger.exception("Could not read the selected PDF's chapter list.")
        return _error_response(
            "The selected PDF could not be read. Please upload it again.",
            "document_read_error",
            500,
        )
    return jsonify(result)


@summary_blueprint.post("/api/summaries")
def create_chapter_summary():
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
        result = get_chapter_summary_service().summarize(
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
    except SummaryServiceError as error:
        return _error_response(error.message, error.code, error.status_code)
    except RAGServiceError as error:
        logger.warning("Chapter summary failed (%s): %s", error.code, error.message)
        return _error_response(error.message, error.code, error.status_code)
    except (OSError, ValueError):
        logger.exception("Could not generate a summary from the selected PDF.")
        return _error_response(
            "The selected PDF could not be processed. Please try again.",
            "summary_processing_error",
            500,
        )
    return jsonify(result)


def _error_response(message: str, code: str, status_code: int):
    return jsonify({"error": message, "code": code}), status_code
