"""Tests for PDF upload validation, text extraction, and student storage."""

import io
import tempfile
import unittest
from pathlib import Path

import pymupdf

from backend.app import create_app


def make_text_pdf(text: str) -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    content = document.tobytes()
    document.close()
    return content


def make_scanned_pdf() -> bytes:
    source = pymupdf.open()
    source.new_page()
    image = source[0].get_pixmap(matrix=pymupdf.Matrix(0.1, 0.1)).tobytes("png")
    source.close()

    document = pymupdf.open()
    page = document.new_page()
    page.insert_image(page.rect, stream=image)
    content = document.tobytes()
    document.close()
    return content


def make_blank_pdf() -> bytes:
    document = pymupdf.open()
    document.new_page()
    content = document.tobytes()
    document.close()
    return content


def make_zero_page_pdf() -> bytes:
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [] /Count 0 >>",
    ]
    content = "%PDF-1.4\n"
    offsets = []
    for object_number, body in enumerate(objects, start=1):
        offsets.append(len(content))
        content += f"{object_number} 0 obj\n{body}\nendobj\n"

    xref_offset = len(content)
    content += "xref\n0 3\n0000000000 65535 f \n"
    content += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    content += (
        "trailer\n<< /Size 3 /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    )
    return content.encode("ascii")


class PDFUploadTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.upload_root = Path(self.temporary_directory.name) / "uploads"
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret",
                "UPLOAD_FOLDER": str(self.upload_root),
                "MAX_PDF_SIZE": 32 * 1024,
                "MAX_CONTENT_LENGTH": 128 * 1024,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def upload(self, client, filename: str, content: bytes):
        return client.post(
            "/api/documents",
            data={"file": (io.BytesIO(content), filename)},
            content_type="multipart/form-data",
        )

    def test_extracts_text_and_saves_under_student_and_document_ids(self) -> None:
        content = make_text_pdf("Photosynthesis converts light into chemical energy.")
        response = self.upload(self.client, "biology notes.pdf", content)

        self.assertEqual(response.status_code, 201)
        result = response.get_json()
        self.assertIn("Photosynthesis", result["text"])
        self.assertEqual(result["processing_status"], "ready")
        self.assertFalse(result["requires_ocr"])
        student_folders = list(self.upload_root.iterdir())
        self.assertEqual(len(student_folders), 1)
        self.assertEqual(
            (student_folders[0] / f'{result["document_id"]}.pdf').read_bytes(),
            content,
        )

    def test_scanned_pdf_is_saved_and_reported_as_needing_ocr(self) -> None:
        response = self.upload(self.client, "scan.pdf", make_scanned_pdf())

        self.assertEqual(response.status_code, 201)
        result = response.get_json()
        self.assertTrue(result["requires_ocr"])
        self.assertEqual(result["processing_status"], "ocr_required")
        self.assertEqual(result["pages_requiring_ocr"], [1])
        self.assertIn("OCR is required", result["warning"])

    def test_blank_pdf_is_saved_with_an_explanation(self) -> None:
        response = self.upload(self.client, "blank.pdf", make_blank_pdf())

        self.assertEqual(response.status_code, 201)
        result = response.get_json()
        self.assertEqual(result["processing_status"], "no_extractable_text")
        self.assertFalse(result["requires_ocr"])
        self.assertIn("OCR is required", result["warning"])

    def test_zero_page_pdf_is_rejected_without_being_saved(self) -> None:
        response = self.upload(self.client, "empty.pdf", make_zero_page_pdf())

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.get_json()["code"], "empty_pdf")
        self.assertFalse(self.upload_root.exists())

    def test_rejects_non_pdf_and_invalid_pdf_content(self) -> None:
        wrong_extension = self.upload(self.client, "notes.txt", b"not a PDF")
        self.assertEqual(wrong_extension.status_code, 400)
        self.assertEqual(wrong_extension.get_json()["code"], "invalid_file_type")

        invalid_pdf = self.upload(self.client, "notes.pdf", b"%PDF-1.7\nnot a document")
        self.assertEqual(invalid_pdf.status_code, 422)
        self.assertEqual(invalid_pdf.get_json()["code"], "invalid_pdf")

    def test_rejects_files_over_the_configured_size_limit(self) -> None:
        oversized_pdf = b"%PDF-" + b"x" * (33 * 1024)
        response = self.upload(self.client, "large.pdf", oversized_pdf)

        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.get_json()["code"], "file_too_large")

    def test_rejects_requests_over_flask_content_limit_as_json(self) -> None:
        app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret",
                "UPLOAD_FOLDER": str(self.upload_root),
                "MAX_PDF_SIZE": 32 * 1024,
                "MAX_CONTENT_LENGTH": 256,
            }
        )

        response = self.upload(
            app.test_client(),
            "notes.pdf",
            make_text_pdf("A small PDF whose multipart request exceeds the limit."),
        )

        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.get_json()["code"], "request_too_large")

    def test_separate_browser_sessions_get_separate_student_folders(self) -> None:
        content = make_text_pdf("A short study note.")
        first = self.upload(self.client, "notes.pdf", content)
        second_client = self.app.test_client()
        second = self.upload(second_client, "notes.pdf", content)

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        student_folders = list(self.upload_root.iterdir())
        self.assertEqual(len(student_folders), 2)


if __name__ == "__main__":
    unittest.main()
