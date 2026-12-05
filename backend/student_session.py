"""Helpers for identifying the current anonymous student workspace."""

from uuid import uuid4

from flask import session


def get_or_create_student_id() -> str:
    """Return the server-generated student ID stored in the signed session."""
    student_id = session.get("student_id")
    if not student_id:
        student_id = uuid4().hex
        session["student_id"] = student_id
    return student_id
