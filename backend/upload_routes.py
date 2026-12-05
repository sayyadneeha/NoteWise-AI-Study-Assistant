"""Routes for uploading and extracting student PDF documents."""

import logging
from uuid import uuid4

from flask import Blueprint, current_app, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge

from backend.document_store import save_student_document
from backend.pdf_service import PDFUploadError, extract_pdf_text, read_pdf_upload
from backend.student_session import get_or_create_student_id

upload_blueprint = Blueprint("uploads", __name__)
logger = logging.getLogger(__name__)


def _error_response(message: str, code: str, status_code: int):
    return jsonify({"error": message, "code": code}), status_code


@upload_blueprint.post("/api/documents")
def upload_document():
    """Validate, save, and extract text from one uploaded PDF."""
    try:
        if "file" not in request.files:
            return _error_response(
                "Choose a PDF file to upload.", "missing_file", 400
            )
        upload = request.files["file"]
        filename, content = read_pdf_upload(
            upload, current_app.config["MAX_PDF_SIZE"]
        )
        extracted = extract_pdf_text(filename, content)
    except PDFUploadError as error:
        return _error_response(error.message, error.code, error.status_code)
    except RequestEntityTooLarge:
        return _error_response(
            "The request is too large. Choose a smaller PDF.", "request_too_large", 413
        )

    student_id = get_or_create_student_id()
    document_id = uuid4().hex
    try:
        save_student_document(
            current_app.config["UPLOAD_FOLDER"],
            student_id,
            document_id,
            content,
            filename,
        )
    except OSError:
        logger.exception("Could not save an uploaded student PDF.")
        return _error_response(
            "The PDF was validated but could not be saved. Please try again.",
            "storage_error",
            500,
        )

    return jsonify(
        {
            "document_id": document_id,
            "filename": extracted.filename,
            "page_count": extracted.page_count,
            "text": extracted.text,
            "processing_status": extracted.processing_status,
            "requires_ocr": extracted.requires_ocr,
            "pages_without_text": list(extracted.pages_without_text),
            "pages_requiring_ocr": list(extracted.pages_requiring_ocr),
            "warning": " ".join(extracted.warnings) or None,
        }
    ), 201
