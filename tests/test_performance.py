"""Tests for Supabase-backed quiz performance and dashboard aggregation."""

import unittest
from types import SimpleNamespace

from httpx import ConnectError

from backend.app import create_app
from backend.quiz_performance_service import build_performance_summary
from database.quiz_attempt_store import QuizAttemptStoreError, SupabaseQuizAttemptStore


def make_attempt(
    quiz_id: str,
    student_id: str,
    document_id: str,
    chapter_id: str,
    chapter_title: str,
    score_percent: float,
    created_at: str,
) -> dict:
    return {
        "quiz_id": quiz_id,
        "student_id": student_id,
        "document_id": document_id,
        "filename": "biology.pdf",
        "chapter_id": chapter_id,
        "chapter_title": chapter_title,
        "question_count": 5,
        "correct_answers": round(score_percent / 20),
        "score_percent": score_percent,
        "created_at": created_at,
    }


class FakeQuizAttemptStore:
    def __init__(self, attempts: list[dict]) -> None:
        self.attempts = attempts
        self.requested_student_id = None

    def list_for_student(self, student_id: str) -> list[dict]:
        self.requested_student_id = student_id
        return [
            attempt
            for attempt in self.attempts
            if attempt["student_id"] == student_id
        ]


class FakeSupabaseTable:
    def __init__(self, data: list[dict]) -> None:
        self.data = data
        self.inserted = None
        self.selected = None
        self.filters = []
        self.ordering = None
        self.range_values = None

    def insert(self, payload: dict):
        self.inserted = payload
        return self

    def select(self, columns: str):
        self.selected = columns
        return self

    def eq(self, column: str, value: str):
        self.filters.append((column, value))
        return self

    def order(self, column: str, desc: bool = False):
        self.ordering = (column, desc)
        return self

    def range(self, start: int, end: int):
        self.range_values = (start, end)
        return self

    def execute(self):
        return SimpleNamespace(data=self.data)


class FakeSupabaseClient:
    def __init__(self, table: FakeSupabaseTable) -> None:
        self.table_query = table
        self.table_name = None

    def table(self, name: str):
        self.table_name = name
        return self.table_query


class PerformanceTests(unittest.TestCase):
    def test_summary_computes_totals_chapter_averages_and_recent_order(self) -> None:
        attempts = [
            make_attempt("1", "student", "doc-a", "chapter-1", "Cells", 80, "2026-12-01T10:00:00Z"),
            make_attempt("2", "student", "doc-a", "chapter-1", "Cells", 60, "2026-12-02T10:00:00Z"),
            make_attempt("3", "student", "doc-b", "chapter-1", "Energy", 100, "2026-12-03T10:00:00Z"),
        ]

        result = build_performance_summary(attempts)

        self.assertEqual(result["total_quizzes"], 3)
        self.assertEqual(result["total_questions"], 15)
        self.assertEqual(result["average_score"], 80)
        self.assertEqual(len(result["chapters"]), 2)
        self.assertEqual(result["chapters"][0]["chapter_title"], "Energy")
        self.assertEqual(result["chapters"][0]["average_score"], 100)
        self.assertEqual(
            [attempt["quiz_id"] for attempt in result["chart"]],
            ["1", "2", "3"],
        )
        self.assertEqual(
            [attempt["quiz_id"] for attempt in result["history"]],
            ["3", "2", "1"],
        )

    def test_empty_summary_has_no_average_or_chart_points(self) -> None:
        result = build_performance_summary([])

        self.assertEqual(result["total_quizzes"], 0)
        self.assertEqual(result["total_questions"], 0)
        self.assertIsNone(result["average_score"])
        self.assertEqual(result["chapters"], [])
        self.assertEqual(result["chart"], [])
        self.assertEqual(result["history"], [])

    def test_summary_caps_chart_and_history_to_recent_attempts(self) -> None:
        attempts = [
            make_attempt(
                str(index),
                "student",
                "doc-a",
                "chapter-1",
                "Cells",
                80,
                f"2026-12-{index:02}T10:00:00Z",
            )
            for index in range(1, 26)
        ]

        result = build_performance_summary(attempts)

        self.assertEqual(len(result["chart"]), 12)
        self.assertEqual(
            [attempt["quiz_id"] for attempt in result["chart"]],
            [str(index) for index in range(14, 26)],
        )
        self.assertEqual(len(result["history"]), 20)
        self.assertEqual(result["history"][0]["quiz_id"], "25")
        self.assertEqual(result["history"][-1]["quiz_id"], "6")

    def test_performance_endpoint_limits_results_to_current_student(self) -> None:
        current_student = "a" * 32
        attempts = [
            make_attempt(
                "1",
                current_student,
                "d" * 32,
                "chapter-1",
                "Cells",
                80,
                "2026-12-01T10:00:00Z",
            ),
            make_attempt(
                "2",
                "b" * 32,
                "e" * 32,
                "chapter-1",
                "Cells",
                100,
                "2026-12-02T10:00:00Z",
            ),
        ]
        app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret",
                "SUPABASE_URL": None,
                "SUPABASE_SERVICE_ROLE_KEY": None,
            }
        )
        store = FakeQuizAttemptStore(attempts)
        app.extensions["quiz_attempt_store"] = store
        client = app.test_client()
        with client.session_transaction() as browser_session:
            browser_session["student_id"] = current_student

        response = client.get("/api/performance")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["total_quizzes"], 1)
        self.assertEqual(response.get_json()["average_score"], 80)
        self.assertEqual(store.requested_student_id, current_student)

    def test_performance_endpoint_reports_missing_supabase_configuration(self) -> None:
        app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret",
                "SUPABASE_URL": "",
                "SUPABASE_SERVICE_ROLE_KEY": "",
            }
        )

        response = app.test_client().get("/api/performance")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["code"], "supabase_not_configured")

    def test_store_uses_quiz_attempts_table_and_student_filter(self) -> None:
        row = make_attempt(
            "1",
            "a" * 32,
            "d" * 32,
            "chapter-1",
            "Cells",
            80,
            "2026-12-01T10:00:00Z",
        )
        table = FakeSupabaseTable([row])
        client = FakeSupabaseClient(table)
        store = SupabaseQuizAttemptStore(client)

        saved = store.save_attempt(row)
        results = store.list_for_student("a" * 32)

        self.assertEqual(saved, row)
        self.assertEqual(results, [row])
        self.assertEqual(client.table_name, "quiz_attempts")
        self.assertEqual(table.inserted, row)
        self.assertEqual(table.filters, [("student_id", "a" * 32)])
        self.assertEqual(table.ordering, ("created_at", True))
        self.assertEqual(table.range_values, (0, 499))

    def test_store_reports_network_failures_for_save_and_history(self) -> None:
        class FailingTable:
            def insert(self, payload):
                return self

            def select(self, columns):
                return self

            def eq(self, column, value):
                return self

            def order(self, column, desc=False):
                return self

            def range(self, start, end):
                return self

            def execute(self):
                raise ConnectError("connection refused")

        store = SupabaseQuizAttemptStore(
            FakeSupabaseClient(FailingTable())
        )
        attempt = make_attempt(
            "1",
            "a" * 32,
            "d" * 32,
            "chapter-1",
            "Cells",
            80,
            "2026-12-01T10:00:00Z",
        )

        with self.assertRaises(QuizAttemptStoreError) as save_error:
            store.save_attempt(attempt)
        self.assertEqual(save_error.exception.code, "quiz_attempt_save_failed")

        with self.assertRaises(QuizAttemptStoreError) as history_error:
            store.list_for_student("a" * 32)
        self.assertEqual(history_error.exception.code, "quiz_history_load_failed")

    def test_store_reads_all_pages_of_quiz_history(self) -> None:
        class PagedTable:
            def __init__(self, rows):
                self.rows = rows
                self.ranges = []

            def select(self, columns):
                return self

            def eq(self, column, value):
                return self

            def order(self, column, desc=False):
                return self

            def range(self, start, end):
                self.ranges.append((start, end))
                self.current_range = (start, end)
                return self

            def execute(self):
                start, end = self.current_range
                return SimpleNamespace(data=self.rows[start : end + 1])

        rows = [{"quiz_id": str(index)} for index in range(1001)]
        table = PagedTable(rows)
        store = SupabaseQuizAttemptStore(FakeSupabaseClient(table))

        result = store.list_for_student("a" * 32)

        self.assertEqual(len(result), 1001)
        self.assertEqual(table.ranges, [(0, 499), (500, 999), (1000, 1499)])


if __name__ == "__main__":
    unittest.main()
