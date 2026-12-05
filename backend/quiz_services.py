"""Create and cache the chapter quiz service for the Flask application."""

from flask import current_app

from backend.quiz_service import ChapterQuizService


def get_chapter_quiz_service() -> ChapterQuizService:
    service = current_app.extensions.get("chapter_quiz_service")
    if service is None:
        service = ChapterQuizService(
            upload_root=current_app.config["UPLOAD_FOLDER"],
            generator=None,
        )
        current_app.extensions["chapter_quiz_service"] = service
    return service
