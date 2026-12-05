"""Tests for chapter selection and notes-grounded PDF summaries."""

import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import pymupdf

from backend.app import create_app
from backend.summary_service import ChapterSummaryService
from rag.gemini_client import GeminiAnswerGenerator


def make_pdf(pages: list[str]) -> bytes:
    document = pymupdf.open()
    for text in pages:
        page = document.new_page()
        if text:
            page.insert_text((72, 72), text)
    content = document.tobytes()
    document.close()
    return content


class FakeSummaryGenerator:
    def __init__(self) -> None:
        self.prompt = ""
        self.system_instruction = ""
        self.response_mime_type = ""
        self.response = json.dumps(
            {
                "short_summary": "Photosynthesis stores light energy.",
                "detailed_notes": "Plants use light to make chemical energy.",
                "important_points": ["Light is converted into chemical energy."],
                "key_definitions": [
                    {"term": "Photosynthesis", "definition": "The process of storing light energy."}
                ],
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


class SummaryTests(unittest.TestCase):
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
        self.generator = FakeSummaryGenerator()
        self.app.extensions["chapter_summary_service"] = ChapterSummaryService(
            upload_root=str(self.upload_root),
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

    def test_selecting_a_chapter_summarizes_only_its_notes(self) -> None:
        upload = self.upload(
            "biology.pdf",
            [
                "Chapter 1: Cell structure\nA cell is the basic unit of life.",
                "Chapter 2: Photosynthesis\nPhotosynthesis converts light into chemical energy.",
            ],
        )
        self.assertEqual(upload.status_code, 201)
        document_id = upload.get_json()["document_id"]

        documents = self.client.get("/api/summaries/documents").get_json()["documents"]
        self.assertEqual(documents[0]["document_id"], document_id)
        chapters_response = self.client.get(
            f"/api/summaries/chapters?document_id={document_id}"
        )
        self.assertEqual(chapters_response.status_code, 200)
        chapters = chapters_response.get_json()["chapters"]
        self.assertEqual(chapters[0]["chapter_id"], "all")
        self.assertEqual(chapters[2]["title"], "Chapter 2: Photosynthesis")
        self.assertEqual(chapters[2]["page_start"], 2)

        response = self.client.post(
            "/api/summaries",
            json={"document_id": document_id, "chapter_id": "chapter-2"},
        )

        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual(result["chapter_title"], "Chapter 2: Photosynthesis")
        self.assertEqual(result["filename"], "biology.pdf")
        self.assertEqual(result["page_start"], 2)
        self.assertEqual(result["short_summary"], "Photosynthesis stores light energy.")
        self.assertEqual(result["key_definitions"][0]["term"], "Photosynthesis")
        self.assertIn("Photosynthesis converts light into chemical energy.", self.generator.prompt)
        self.assertNotIn("basic unit of life", self.generator.prompt)
        self.assertIn("only the supplied PDF notes", self.generator.system_instruction)
        self.assertEqual(self.generator.response_mime_type, "application/json")

    def test_documents_are_not_visible_to_another_student_session(self) -> None:
        upload = self.upload("biology.pdf", ["Chapter 1: Cells\nCells are living units."])
        document_id = upload.get_json()["document_id"]
        another_student = self.app.test_client()

        response = another_student.get(
            f"/api/summaries/chapters?document_id={document_id}"
        )

        self.assertEqual(response.status_code, 404)

    def test_scanned_or_blank_pdf_explains_that_ocr_is_required(self) -> None:
        upload = self.upload("scan.pdf", [""])
        document_id = upload.get_json()["document_id"]

        response = self.client.get(
            f"/api/summaries/chapters?document_id={document_id}"
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.get_json()["code"], "no_extractable_text")
        self.assertIn("OCR", response.get_json()["error"])
        self.assertEqual(self.generator.prompt, "")

    def test_local_summary_works_without_external_configuration(self) -> None:
        self.app.extensions.pop("chapter_summary_service")
        upload = self.upload(
            "biology.pdf",
            [
                "Chapter 1: Cells\n"
                "A cell is the basic unit of life.\n"
                "The nucleus stores genetic information."
            ],
        )

        response = self.client.post(
            "/api/summaries",
            json={
                "document_id": upload.get_json()["document_id"],
                "chapter_id": "chapter-1",
            },
        )

        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual(result["generation_mode"], "local")
        self.assertIn("Local mode", result["generation_notice"])
        self.assertIn("A cell is the basic unit of life.", result["short_summary"])
        self.assertEqual(result["key_definitions"][0]["term"], "cell")
        self.assertEqual(self.generator.prompt, "")

    def test_invalid_chapter_selection_is_rejected(self) -> None:
        upload = self.upload("biology.pdf", ["Chapter 1: Cells\nCells are living units."])
        document_id = upload.get_json()["document_id"]

        response = self.client.post(
            "/api/summaries",
            json={"document_id": document_id, "chapter_id": "chapter-99"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["code"], "chapter_not_found")
        self.assertEqual(self.generator.prompt, "")

    def test_gemini_client_requests_a_json_response(self) -> None:
        class FakeGenerate:
            def __init__(self) -> None:
                self.kwargs = None

            def generate_content(self, **kwargs):
                self.kwargs = kwargs
                return SimpleNamespace(text='{"short_summary":"Notes only"}')

        fake_generate = FakeGenerate()
        generator = GeminiAnswerGenerator(
            api_key="test-key",
            model_name="test-model",
            client=SimpleNamespace(models=fake_generate),
        )

        result = generator.generate_text(
            "summarize the notes",
            "Use only the notes.",
            max_output_tokens=2000,
            response_mime_type="application/json",
        )

        self.assertEqual(result, '{"short_summary":"Notes only"}')
        self.assertEqual(
            fake_generate.kwargs["config"].response_mime_type, "application/json"
        )


if __name__ == "__main__":
    unittest.main()
