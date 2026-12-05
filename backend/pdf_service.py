"""PDF upload validation and text extraction."""

from dataclasses import dataclass
from pathlib import Path

import pymupdf
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


class PDFUploadError(ValueError):
    """An expected upload or PDF processing problem safe to show to a user."""

    def __init__(self, message: str, code: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


@dataclass(frozen=True)
class PDFText:
    filename: str
    text: str
    page_count: int
    page_texts: tuple[tuple[int, str], ...]
    pages_without_text: tuple[int, ...]
    pages_with_images: tuple[int, ...]

    @property
    def pages_requiring_ocr(self) -> tuple[int, ...]:
        image_pages = set(self.pages_with_images)
        return tuple(
            page_number
            for page_number in self.pages_without_text
            if page_number in image_pages
        )

    @property
    def requires_ocr(self) -> bool:
        return bool(self.pages_requiring_ocr)

    @property
    def warnings(self) -> list[str]:
        if self.pages_requiring_ocr:
            pages = ", ".join(str(page) for page in self.pages_requiring_ocr)
            return [
                f"Pages {pages} appear to be scans. OCR is required to extract their text."
            ]
        if self.text:
            if self.pages_without_text:
                pages = ", ".join(str(page) for page in self.pages_without_text)
                return [f"Pages {pages} contain no selectable text."]
            return []
        return [
            "No selectable text was found. If these pages are scans, OCR is required to read them."
        ]

    @property
    def processing_status(self) -> str:
        if self.text and self.requires_ocr:
            return "partial_ocr_required"
        if self.text:
            return "ready"
        if self.requires_ocr:
            return "ocr_required"
        return "no_extractable_text"


def read_pdf_upload(upload: FileStorage, max_bytes: int) -> tuple[str, bytes]:
    """Validate the submitted filename, size, and PDF signature, then read it."""
    original_name = upload.filename or ""
    filename = secure_filename(original_name)
    if not filename or Path(filename).suffix.lower() != ".pdf":
        raise PDFUploadError("Choose a file with a .pdf extension.", "invalid_file_type")

    content = upload.stream.read(max_bytes + 1)
    if not content:
        raise PDFUploadError("The selected PDF is empty.", "empty_file")
    if len(content) > max_bytes:
        raise PDFUploadError(
            f"The PDF is larger than the {max_bytes // (1024 * 1024)} MB upload limit.",
            "file_too_large",
            413,
        )
    if b"%PDF-" not in content[:1024]:
        raise PDFUploadError(
            "This file does not have a valid PDF header.", "invalid_pdf", 422
        )
    return filename, content


def extract_pdf_text(filename: str, content: bytes) -> PDFText:
    """Extract selectable text and report pages that may need OCR."""
    try:
        document = pymupdf.open(stream=content, filetype="pdf")
    except (
        pymupdf.FileDataError,
        pymupdf.EmptyFileError,
        RuntimeError,
        ValueError,
    ) as error:
        raise PDFUploadError(
            "This PDF could not be opened. It may be damaged or invalid.",
            "invalid_pdf",
            422,
        ) from error

    try:
        if document.needs_pass:
            raise PDFUploadError(
                "This PDF is password-protected. Remove its password before uploading.",
                "password_protected_pdf",
                422,
            )
        if document.page_count == 0:
            raise PDFUploadError("This PDF has no pages.", "empty_pdf", 422)

        page_texts: list[tuple[int, str]] = []
        pages_without_text: list[int] = []
        pages_with_images: list[int] = []
        for page_number, page in enumerate(document, start=1):
            text = page.get_text("text").strip()
            page_texts.append((page_number, text))
            if not text:
                pages_without_text.append(page_number)
            if page.get_images(full=True):
                pages_with_images.append(page_number)

        return PDFText(
            filename=filename,
            text="\n\n".join(text for _, text in page_texts if text),
            page_count=document.page_count,
            page_texts=tuple(page_texts),
            pages_without_text=tuple(pages_without_text),
            pages_with_images=tuple(pages_with_images),
        )
    except PDFUploadError:
        raise
    except (RuntimeError, ValueError) as error:
        raise PDFUploadError(
            "Text could not be read from this PDF.", "pdf_read_error", 422
        ) from error
    finally:
        document.close()
