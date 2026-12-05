"""Create and cache the chapter flashcard service for the Flask application."""

from flask import current_app

from backend.flashcard_service import ChapterFlashcardService


def get_chapter_flashcard_service() -> ChapterFlashcardService:
    service = current_app.extensions.get("chapter_flashcard_service")
    if service is None:
        service = ChapterFlashcardService(
            upload_root=current_app.config["UPLOAD_FOLDER"],
            generator=None,
        )
        current_app.extensions["chapter_flashcard_service"] = service
    return service
