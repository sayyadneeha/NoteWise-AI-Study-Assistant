"""Flask application and HTML page routes for the AI Study Assistant."""

import logging
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

from backend.flashcard_routes import flashcard_blueprint
from backend.rag_routes import rag_blueprint
from backend.quiz_routes import quiz_blueprint
from backend.summary_routes import summary_blueprint
from backend.upload_routes import upload_blueprint

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MAX_PDF_SIZE = 25 * 1024 * 1024

load_dotenv(PROJECT_ROOT / ".env")


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static",
    )
    app.config.from_mapping(
        SECRET_KEY=os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32),
        MAX_PDF_SIZE=MAX_PDF_SIZE,
        MAX_CONTENT_LENGTH=MAX_PDF_SIZE + 128 * 1024,
        UPLOAD_FOLDER=str(PROJECT_ROOT / "uploads"),
        SUPABASE_URL=os.getenv("SUPABASE_URL"),
        SUPABASE_SERVICE_ROLE_KEY=(
            os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")
        ),
        RAG_TOP_K=int(os.getenv("RAG_TOP_K", "5")),
        RAG_CHUNK_SIZE=int(os.getenv("RAG_CHUNK_SIZE", "1000")),
        RAG_CHUNK_OVERLAP=int(os.getenv("RAG_CHUNK_OVERLAP", "150")),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("FLASK_COOKIE_SECURE") == "1",
    )
    if test_config:
        app.config.update(test_config)
    if not os.getenv("FLASK_SECRET_KEY") and not app.testing:
        app.logger.warning(
            "FLASK_SECRET_KEY is unset; anonymous student sessions will reset when the app restarts."
        )

    app.register_blueprint(upload_blueprint)
    app.register_blueprint(flashcard_blueprint)
    app.register_blueprint(rag_blueprint)
    app.register_blueprint(quiz_blueprint)
    app.register_blueprint(summary_blueprint)

    @app.errorhandler(RequestEntityTooLarge)
    def handle_large_request(error):
        if request.path.startswith("/api/"):
            return jsonify(
                {
                    "error": "The request is too large. Choose a smaller PDF.",
                    "code": "request_too_large",
                }
            ), 413
        return "The request is too large.", 413

    @app.get("/")
    def home():
        return render_template(
            "index.html", page_title="Learn from your notes", active_page="home"
        )

    @app.get("/dashboard")
    def dashboard():
        return render_template(
            "dashboard.html", page_title="Dashboard", active_page="dashboard"
        )

    @app.get("/upload")
    def upload():
        return render_template(
            "upload.html", page_title="Upload notes", active_page="upload"
        )

    @app.get("/summary")
    def summary():
        return render_template(
            "summary.html", page_title="Notes summary", active_page="summary"
        )

    @app.get("/quiz")
    def quiz():
        return render_template(
            "quiz.html", page_title="MCQ quiz", active_page="quiz"
        )

    @app.get("/flashcards")
    def flashcards():
        return render_template(
            "flashcards.html", page_title="Flashcards", active_page="flashcards"
        )

    @app.get("/chat")
    def chat():
        return render_template(
            "chat.html", page_title="AI study chat", active_page="chat"
        )

    @app.get("/performance")
    def performance():
        return render_template(
            "performance.html",
            page_title="Quiz performance",
            active_page="performance",
        )

    return app


app = create_app()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")
