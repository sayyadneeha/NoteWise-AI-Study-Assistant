"""Tests for chapter-based MCQ generation from uploaded PDF notes."""

import io
import json
import tempfile
import unittest
from pathlib import Path

import pymupdf

from backend.app import create_app
from database.quiz_attempt_store import QuizAttemptStoreError
from backend.quiz_service import ChapterQuizService


def make_pdf(pages: list[str]) -> bytes:
    document = pymupdf.open()
    for text in pages:
        page = document.new_page()
        if text:
            page.insert_text((72, 72), text)
    content = document.tobytes()
    document.close()
    return content


class FakeQuizGenerator:
    def __init__(self) -> None:
        self.prompt = ""
        self.system_instruction = ""
        self.response_mime_type = ""
        self.response = json.dumps(
            {
                "questions": [
                    {
                        "question": f"Question {index + 1} from the selected notes?",
                        "options": [
                            f"Question {index + 1}, option {option}"
                            for option in ("A", "B", "C", "D")
                        ],
                        "correct_option": index % 4,
                        "explanation": f"The notes support answer {index + 1}.",
                    }
                    for index in range(5)
                ]
            }
        )

    def generate_text(
        self,
        prompt: str,
        system_instruction: str,
        *,
        max_output_tokens: int,
        response_mime_type: str | None = None,
    ) -> str:
        self.prompt = prompt
        self.system_instruction = system_instruction
        self.response_mime_type = response_mime_type
        return self.response


class FakeQuizAttemptStore:
    def __init__(self) -> None:
        self.attempts = []

    def save_attempt(self, attempt):
        saved = {**attempt, "created_at": "2026-12-05T00:00:00+00:00"}
        self.attempts.append(saved)
        return saved

    def list_for_student(self, student_id):
        return [
            attempt
            for attempt in self.attempts
            if attempt["student_id"] == student_id
        ]


class QuizTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.upload_root = Path(self.temporary_directory.name) / "uploads"
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret",
                "UPLOAD_FOLDER": str(self.upload_root),
            }
        )
        self.generator = FakeQuizGenerator()
        self.app.extensions["chapter_quiz_service"] = ChapterQuizService(
            upload_root=self.upload_root,
            generator=self.generator,
        )
        self.attempt_store = FakeQuizAttemptStore()
        self.app.extensions["quiz_attempt_store"] = self.attempt_store
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def upload(self, filename: str, pages: list[str]):
        return self.client.post(
            "/api/documents",
            data={"file": (io.BytesIO(make_pdf(pages)), filename)},
            content_type="multipart/form-data",
        )

    def test_quiz_uses_only_the_selected_chapter_and_has_four_options(self) -> None:
        upload = self.upload(
            "biology.pdf",
            [
                "Chapter 1: Cells\nA cell is the basic unit of life.",
                "Chapter 2: Photosynthesis\nPhotosynthesis converts light into chemical energy.",
            ],
        )
        self.assertEqual(upload.status_code, 201)
        document_id = upload.get_json()["document_id"]

        response = self.client.post(
            "/api/quizzes",
            json={"document_id": document_id, "chapter_id": "chapter-2"},
        )

        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual(result["chapter_title"], "Chapter 2: Photosynthesis")
        self.assertEqual(result["page_start"], 2)
        self.assertEqual(len(result["questions"]), 5)
        for question in result["questions"]:
            self.assertEqual(len(question["options"]), 4)
            self.assertNotIn("correct_option", question)
            self.assertTrue(question["explanation"])
        self.assertRegex(result["quiz_id"], r"^[a-f0-9]{32}$")
        with self.client.session_transaction() as browser_session:
            answer_record = browser_session["quiz_answer_digests"][result["quiz_id"]]
            self.assertNotIn("correct_options", answer_record)
            self.assertEqual(len(answer_record["answer_digests"]), 5)
            self.assertTrue(
                all(len(digest) == 64 for digest in answer_record["answer_digests"])
            )
        self.assertIn("Photosynthesis converts light into chemical energy.", self.generator.prompt)
        self.assertNotIn("basic unit of life", self.generator.prompt)
        self.assertIn("only the supplied PDF notes", self.generator.system_instruction)
        self.assertIn("unrelated to the notes", self.generator.system_instruction)
        self.assertEqual(self.generator.response_mime_type, "application/json")

    def test_invalid_quiz_questions_are_not_returned(self) -> None:
        self.generator.response = json.dumps(
            {
                "questions": [
                    {
                        "question": f"Question {index}?",
                        "options": ["A", "B", "C"] if index == 0 else ["A", "B", "C", "D"],
                        "correct_option": 0,
                        "explanation": "Supported by the notes.",
                    }
                    for index in range(5)
                ]
            }
        )
        upload = self.upload("biology.pdf", ["Chapter 1: Cells\nCells are living units."])

        response = self.client.post(
            "/api/quizzes",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-1",
            },
        )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.get_json()["code"], "invalid_quiz_question")

    def test_local_quiz_works_without_external_configuration(self) -> None:
        self.app.extensions.pop("chapter_quiz_service")
        source_statements = [
            "The cell membrane controls what enters and leaves the cell.",
            "The nucleus stores genetic information and directs cell activities.",
            "Cytoplasm is the fluid where chemical reactions take place.",
            "Mitochondria release energy from food.",
            "Ribosomes build proteins.",
            "Chloroplasts contain chlorophyll.",
        ]
        upload = self.upload(
            "biology.pdf",
            ["Chapter 1: Cells\n" + "\n".join(source_statements)],
        )

        response = self.client.post(
            "/api/quizzes",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-1",
            },
        )

        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual(result["generation_mode"], "local")
        self.assertIn("Local mode", result["generation_notice"])
        self.assertGreaterEqual(len(result["questions"]), 1)
        self.assertLessEqual(len(result["questions"]), 5)
        for question in result["questions"]:
            self.assertEqual(len(question["options"]), 4)
            self.assertNotIn("correct_option", question)
            self.assertTrue(set(question["options"]).issubset(source_statements))
        self.assertEqual(self.generator.prompt, "")

        attempt = self.client.post(
            "/api/quizzes/attempts",
            json={
                "quiz_id": result["quiz_id"],
                "selected_options": [0] * len(result["questions"]),
            },
        )
        self.assertEqual(attempt.status_code, 201)
        self.assertEqual(
            attempt.get_json()["question_count"], len(result["questions"])
        )

    def test_local_quiz_explains_when_notes_cannot_support_four_options(self) -> None:
        self.app.extensions.pop("chapter_quiz_service")
        upload = self.upload(
            "short.pdf",
            ["Chapter 1: Cells\nA cell is the basic unit of life."],
        )

        response = self.client.post(
            "/api/quizzes",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-1",
            },
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.get_json()["code"], "fallback_insufficient_notes")

    def test_scanned_or_blank_pdf_explains_ocr_requirement(self) -> None:
        upload = self.upload("scan.pdf", [""])

        response = self.client.post(
            "/api/quizzes",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "all",
            },
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.get_json()["code"], "no_extractable_text")
        self.assertIn("OCR", response.get_json()["error"])
        self.assertEqual(self.generator.prompt, "")

    def test_other_student_cannot_generate_quiz_from_document(self) -> None:
        upload = self.upload("biology.pdf", ["Chapter 1: Cells\nCells are living units."])
        other_student = self.app.test_client()

        response = other_student.post(
            "/api/quizzes",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-1",
            },
        )

        self.assertEqual(response.status_code, 404)

    def test_invalid_chapter_selection_is_rejected(self) -> None:
        upload = self.upload("biology.pdf", ["Chapter 1: Cells\nCells are living units."])

        response = self.client.post(
            "/api/quizzes",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-99",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["code"], "chapter_not_found")
        self.assertEqual(self.generator.prompt, "")

    def test_quiz_attempt_is_scored_server_side_and_saved(self) -> None:
        upload = self.upload("biology.pdf", ["Chapter 1: Cells\nCells are living units."])
        quiz_response = self.client.post(
            "/api/quizzes",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-1",
            },
        )
        quiz = quiz_response.get_json()

        response = self.client.post(
            "/api/quizzes/attempts",
            json={
                "quiz_id": quiz["quiz_id"],
                "selected_options": [0, 1, 2, 3, 0],
            },
        )

        self.assertEqual(response.status_code, 201)
        result = response.get_json()
        self.assertEqual(result["correct_count"], 5)
        self.assertEqual(result["score_percent"], 100)
        self.assertEqual(result["correct_options"], [0, 1, 2, 3, 0])
        self.assertEqual(len(self.attempt_store.attempts), 1)
        attempt = self.attempt_store.attempts[0]
        self.assertEqual(attempt["document_id"], upload.get_json()["document_id"])
        self.assertEqual(attempt["chapter_title"], "Chapter 1: Cells")
        self.assertEqual(attempt["question_count"], 5)
        self.assertEqual(attempt["correct_answers"], 5)

        repeated = self.client.post(
            "/api/quizzes/attempts",
            json={
                "quiz_id": quiz["quiz_id"],
                "selected_options": [0, 1, 2, 3, 0],
            },
        )
        self.assertEqual(repeated.status_code, 404)

    def test_quiz_attempt_calculates_partial_score(self) -> None:
        upload = self.upload("biology.pdf", ["Chapter 1: Cells\nCells are living units."])
        quiz_response = self.client.post(
            "/api/quizzes",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-1",
            },
        )

        response = self.client.post(
            "/api/quizzes/attempts",
            json={
                "quiz_id": quiz_response.get_json()["quiz_id"],
                "selected_options": [1, 1, 3, 2, 1],
            },
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["correct_count"], 1)
        self.assertEqual(response.get_json()["score_percent"], 20)
        self.assertEqual(self.attempt_store.attempts[0]["score_percent"], 20)

    def test_quiz_attempt_rejects_missing_or_invalid_answers(self) -> None:
        upload = self.upload("biology.pdf", ["Chapter 1: Cells\nCells are living units."])
        quiz_response = self.client.post(
            "/api/quizzes",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-1",
            },
        )

        response = self.client.post(
            "/api/quizzes/attempts",
            json={
                "quiz_id": quiz_response.get_json()["quiz_id"],
                "selected_options": [0, 1, 2, 3, True],
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["code"], "invalid_quiz_answers")
        self.assertEqual(self.attempt_store.attempts, [])

    def test_quiz_attempts_are_bound_to_the_generating_session(self) -> None:
        upload = self.upload("biology.pdf", ["Chapter 1: Cells\nCells are living units."])
        quiz_response = self.client.post(
            "/api/quizzes",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-1",
            },
        )

        response = self.app.test_client().post(
            "/api/quizzes/attempts",
            json={
                "quiz_id": quiz_response.get_json()["quiz_id"],
                "selected_options": [0, 1, 2, 3, 0],
            },
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.attempt_store.attempts, [])

    def test_supabase_save_failure_is_reported_without_consuming_quiz(self) -> None:
        upload = self.upload("biology.pdf", ["Chapter 1: Cells\nCells are living units."])
        quiz_response = self.client.post(
            "/api/quizzes",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-1",
            },
        )
        quiz_id = quiz_response.get_json()["quiz_id"]

        class FailingStore:
            def save_attempt(self, attempt):
                raise QuizAttemptStoreError("Supabase is unavailable.", "save_failed", 502)

        self.app.extensions["quiz_attempt_store"] = FailingStore()
        response = self.client.post(
            "/api/quizzes/attempts",
            json={"quiz_id": quiz_id, "selected_options": [0, 1, 2, 3, 0]},
        )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.get_json()["error"], "Supabase is unavailable.")
        self.app.extensions["quiz_attempt_store"] = self.attempt_store
        retry = self.client.post(
            "/api/quizzes/attempts",
            json={"quiz_id": quiz_id, "selected_options": [0, 1, 2, 3, 0]},
        )
        self.assertEqual(retry.status_code, 201)


if __name__ == "__main__":
    unittest.main()
