"""Aggregate persisted quiz attempts for the performance dashboard."""

from collections import defaultdict
from typing import Any

_CHART_ATTEMPTS = 12
_HISTORY_ATTEMPTS = 20


def build_performance_summary(attempts: list[dict[str, Any]]) -> dict[str, Any]:
    """Build dashboard totals, chapter averages, chart data, and recent history."""
    normalized = []
    for attempt in attempts:
        score_percent = float(attempt["score_percent"])
        question_count = int(attempt["question_count"])
        correct_answers = int(attempt["correct_answers"])
        if (
            not 0 <= score_percent <= 100
            or question_count < 1
            or not 0 <= correct_answers <= question_count
        ):
            raise ValueError("A saved quiz result contains an invalid score.")
        normalized.append(
            {
                "quiz_id": attempt["quiz_id"],
                "document_id": attempt["document_id"],
                "filename": attempt["filename"],
                "chapter_id": attempt["chapter_id"],
                "chapter_title": attempt["chapter_title"],
                "question_count": question_count,
                "correct_answers": correct_answers,
                "score_percent": score_percent,
                "created_at": attempt["created_at"],
            }
        )

    recent = sorted(
        normalized,
        key=lambda attempt: attempt["created_at"],
        reverse=True,
    )
    chapter_scores: dict[tuple[str, str], list[float]] = defaultdict(list)
    for attempt in normalized:
        chapter_key = (attempt["document_id"], attempt["chapter_id"])
        chapter_scores[chapter_key].append(attempt["score_percent"])

    chapter_lookup = {
        (attempt["document_id"], attempt["chapter_id"]): attempt
        for attempt in normalized
    }
    chapters = []
    for key, scores in chapter_scores.items():
        attempt = chapter_lookup[key]
        chapters.append(
            {
                "document_id": attempt["document_id"],
                "filename": attempt["filename"],
                "chapter_id": attempt["chapter_id"],
                "chapter_title": attempt["chapter_title"],
                "quiz_count": len(scores),
                "average_score": round(sum(scores) / len(scores), 1),
            }
        )
    chapters.sort(key=lambda chapter: chapter["average_score"], reverse=True)
    average_score = (
        round(
            sum(attempt["score_percent"] for attempt in normalized) / len(normalized),
            1,
        )
        if normalized
        else None
    )

    return {
        "total_quizzes": len(normalized),
        "total_questions": sum(attempt["question_count"] for attempt in normalized),
        "average_score": average_score,
        "chapters": chapters,
        "chart": list(reversed(recent[:_CHART_ATTEMPTS])),
        "history": recent[:_HISTORY_ATTEMPTS],
    }
