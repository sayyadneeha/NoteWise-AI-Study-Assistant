"""Tests for chapter-based flashcard generation from uploaded PDF notes."""

import io
import json
import tempfile
import unittest
from pathlib import Path

import pymupdf

from backend.app import create_app
from backend.flashcard_service import ChapterFlashcardService


def make_pdf(pages: list[str]) -> bytes:
    document = pymupdf.open()
    for text in pages:
        page = document.new_page()
        if text:
            page.insert_text((72, 72), text)
    content = document.tobytes()
    document.close()
    return content


class FakeFlashcardGenerator:
    def __init__(self) -> None:
        self.prompt = ""
        self.system_instruction = ""
        self.response_mime_type = ""
        self.response = json.dumps(
            {
                "cards": [
                    {
                        "front": f"Question {index + 1} from the selected notes?",
                        "back": f"Answer {index + 1}, explained simply.",
                    }
                    for index in range(10)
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


class FlashcardTests(unittest.TestCase):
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
        self.generator = FakeFlashcardGenerator()
        self.app.extensions["chapter_flashcard_service"] = ChapterFlashcardService(
            upload_root=self.upload_root,
            generator=self.generator,
        )
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def upload(self, filename: str, pages: list[str]):
        return self.client.post(
            "/api/documents",
            data={"file": (io.BytesIO(make_pdf(pages)), filename)},
            content_type="multipart/form-data",
        )

    def test_flashcards_use_only_the_selected_chapter(self) -> None:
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
            "/api/flashcards",
            json={"document_id": document_id, "chapter_id": "chapter-2"},
        )

        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual(result["chapter_title"], "Chapter 2: Photosynthesis")
        self.assertEqual(result["page_start"], 2)
        self.assertEqual(len(result["cards"]), 10)
        self.assertTrue(all(card["front"] and card["back"] for card in result["cards"]))
        self.assertIn("Photosynthesis converts light into chemical energy.", self.generator.prompt)
        self.assertNotIn("basic unit of life", self.generator.prompt)
        self.assertIn("only the supplied PDF notes", self.generator.system_instruction)
        self.assertEqual(self.generator.response_mime_type, "application/json")

    def test_repeated_or_incomplete_flashcards_are_not_returned(self) -> None:
        self.generator.response = json.dumps(
            {
                "cards": [
                    {"front": "Repeated term", "back": f"Answer {index}."}
                    for index in range(10)
                ]
            }
        )
        upload = self.upload("biology.pdf", ["Chapter 1: Cells\nCells are living units."])

        response = self.client.post(
            "/api/flashcards",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-1",
            },
        )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.get_json()["code"], "invalid_flashcard")

    def test_local_cards_work_without_external_configuration(self) -> None:
        self.app.extensions.pop("chapter_flashcard_service")
        source_statements = [
            "A cell is the basic unit of life.",
            "The nucleus stores genetic information.",
            "Mitochondria release energy from food.",
        ]
        upload = self.upload(
            "biology.pdf",
            ["Chapter 1: Cells\n" + "\n".join(source_statements)],
        )

        response = self.client.post(
            "/api/flashcards",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-1",
            },
        )

        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual(result["generation_mode"], "local")
        self.assertIn("Local mode", result["generation_notice"])
        self.assertEqual(len(result["cards"]), len(source_statements))
        self.assertTrue(
            all(card["back"] in source_statements for card in result["cards"])
        )
        self.assertEqual(self.generator.prompt, "")

    def test_scanned_or_blank_pdf_explains_ocr_requirement(self) -> None:
        upload = self.upload("scan.pdf", [""])

        response = self.client.post(
            "/api/flashcards",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "all",
            },
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.get_json()["code"], "no_extractable_text")
        self.assertIn("OCR", response.get_json()["error"])
        self.assertEqual(self.generator.prompt, "")

    def test_other_student_cannot_generate_flashcards_from_document(self) -> None:
        upload = self.upload("biology.pdf", ["Chapter 1: Cells\nCells are living units."])
        other_student = self.app.test_client()

        response = other_student.post(
            "/api/flashcards",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-1",
            },
        )

        self.assertEqual(response.status_code, 404)

    def test_invalid_chapter_selection_is_rejected(self) -> None:
        upload = self.upload("biology.pdf", ["Chapter 1: Cells\nCells are living units."])

        response = self.client.post(
            "/api/flashcards",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-99",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["code"], "chapter_not_found")
        self.assertEqual(self.generator.prompt, "")


if __name__ == "__main__":
    unittest.main()
