"""Create and cache the chapter-summary service for the Flask application."""

from flask import current_app

from backend.summary_service import ChapterSummaryService


def get_chapter_summary_service() -> ChapterSummaryService:
    service = current_app.extensions.get("chapter_summary_service")
    if service is None:
        service = ChapterSummaryService(
            upload_root=current_app.config["UPLOAD_FOLDER"],
            generator=None,
        )
        current_app.extensions["chapter_summary_service"] = service
    return service
