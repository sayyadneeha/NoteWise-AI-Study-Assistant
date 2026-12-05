"""Supabase persistence for quiz attempts."""

from typing import Any

from flask import current_app
from httpx import HTTPError
from postgrest.exceptions import APIError
from supabase import Client

from database.supabase_client import get_supabase_client

_ATTEMPT_COLUMNS = (
    "quiz_id,student_id,document_id,filename,chapter_id,chapter_title,"
    "question_count,correct_answers,score_percent,created_at"
)
_PAGE_SIZE = 500


class QuizAttemptStoreError(RuntimeError):
    """A reportable database failure while saving or loading quiz attempts."""

    def __init__(
        self,
        message: str,
        code: str = "quiz_attempt_storage_error",
        status_code: int = 502,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


class SupabaseQuizAttemptStore:
    def __init__(self, client: Client) -> None:
        self.client = client

    def save_attempt(self, attempt: dict[str, Any]) -> dict[str, Any]:
        try:
            response = (
                self.client.table("quiz_attempts")
                .insert(attempt)
                .select(_ATTEMPT_COLUMNS)
                .execute()
            )
        except (APIError, HTTPError) as error:
            if isinstance(error, APIError) and getattr(error, "code", None) == "23505":
                raise QuizAttemptStoreError(
                    "This quiz result was already saved. Check your performance history.",
                    "attempt_already_saved",
                    409,
                ) from error
            raise QuizAttemptStoreError(
                "Supabase could not save this quiz result. Check the quiz_attempts "
                "table and try again.",
                "quiz_attempt_save_failed",
            ) from error
        if not response.data or not isinstance(response.data[0], dict):
            raise QuizAttemptStoreError(
                "Supabase did not confirm that the quiz result was saved.",
                "quiz_attempt_save_unconfirmed",
            )
        return response.data[0]

    def list_for_student(self, student_id: str) -> list[dict[str, Any]]:
        attempts = []
        offset = 0
        while True:
            try:
                response = (
                    self.client.table("quiz_attempts")
                    .select(_ATTEMPT_COLUMNS)
                    .eq("student_id", student_id)
                    .order("created_at", desc=True)
                    .range(offset, offset + _PAGE_SIZE - 1)
                    .execute()
                )
            except (APIError, HTTPError) as error:
                raise QuizAttemptStoreError(
                    "Supabase could not load your quiz history. Check the "
                    "quiz_attempts table and try again.",
                    "quiz_history_load_failed",
                ) from error
            if not isinstance(response.data, list):
                raise QuizAttemptStoreError(
                    "Supabase returned an invalid quiz history response.",
                    "invalid_quiz_history_response",
                )
            attempts.extend(response.data)
            if len(response.data) < _PAGE_SIZE:
                return attempts
            offset += len(response.data)


def get_quiz_attempt_store() -> SupabaseQuizAttemptStore:
    """Get the injected or configured attempt store for the current app."""
    store = current_app.extensions.get("quiz_attempt_store")
    if store is None:
        store = SupabaseQuizAttemptStore(get_supabase_client())
        current_app.extensions["quiz_attempt_store"] = store
    return store
