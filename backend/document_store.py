"""Store uploaded PDFs in per-student folders using generated document IDs."""

import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from werkzeug.utils import secure_filename


_SAFE_ID = re.compile(r"[a-f0-9]{32}\Z")


@dataclass(frozen=True)
class StoredDocument:
    document_id: str
    filename: str
    content: bytes


def list_student_documents(
    upload_root: str | Path, student_id: str
) -> list[dict[str, str]]:
    """List saved PDFs belonging only to the specified student session."""
    if not _SAFE_ID.fullmatch(student_id):
        raise ValueError("Student ID must be a generated UUID hex value.")

    student_directory = Path(upload_root) / student_id
    if not student_directory.is_dir():
        return []

    documents = []
    for metadata_path in student_directory.glob("*.json"):
        document_id = metadata_path.stem
        if not _SAFE_ID.fullmatch(document_id):
            continue
        pdf_path = student_directory / f"{document_id}.pdf"
        if not pdf_path.is_file():
            continue
        metadata = _read_metadata(metadata_path, document_id)
        documents.append(
            {"document_id": document_id, "filename": metadata["filename"]}
        )
    return sorted(documents, key=lambda document: document["filename"].casefold())


def read_student_document(
    upload_root: str | Path, student_id: str, document_id: str
) -> StoredDocument:
    """Read one PDF after verifying it belongs to the current student."""
    if not _SAFE_ID.fullmatch(student_id) or not _SAFE_ID.fullmatch(document_id):
        raise ValueError("Student and document IDs must be generated UUID hex values.")

    student_directory = Path(upload_root) / student_id
    pdf_path = student_directory / f"{document_id}.pdf"
    metadata_path = student_directory / f"{document_id}.json"
    if not pdf_path.is_file() or not metadata_path.is_file():
        raise FileNotFoundError("The selected PDF was not found in this workspace.")

    metadata = _read_metadata(metadata_path, document_id)
    return StoredDocument(
        document_id=document_id,
        filename=metadata["filename"],
        content=pdf_path.read_bytes(),
    )


def _read_metadata(metadata_path: Path, document_id: str) -> dict[str, str]:
    with metadata_path.open(encoding="utf-8") as metadata_file:
        metadata = json.load(metadata_file)
    if (
        not isinstance(metadata, dict)
        or metadata.get("document_id") != document_id
        or not isinstance(metadata.get("filename"), str)
        or not metadata["filename"]
        or secure_filename(metadata["filename"]) != metadata["filename"]
    ):
        raise ValueError("The saved PDF metadata is invalid.")
    return metadata


def save_student_document(
    upload_root: str | Path,
    student_id: str,
    document_id: str,
    content: bytes,
    filename: str,
) -> Path:
    """Atomically save a PDF at uploads/<student_id>/<document_id>.pdf."""
    if not _SAFE_ID.fullmatch(student_id) or not _SAFE_ID.fullmatch(document_id):
        raise ValueError("Student and document IDs must be generated UUID hex values.")

    student_directory = Path(upload_root) / student_id
    student_directory.mkdir(parents=True, exist_ok=True)
    destination = student_directory / f"{document_id}.pdf"
    metadata_path = student_directory / f"{document_id}.json"
    pdf_temporary_path: Path | None = None
    metadata_temporary_path: Path | None = None
    pdf_committed = False

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=student_directory,
            prefix=".upload-",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            pdf_temporary_path = Path(temporary_file.name)
            temporary_file.write(content)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=student_directory,
            prefix=".metadata-",
            suffix=".tmp",
            delete=False,
        ) as metadata_file:
            metadata_temporary_path = Path(metadata_file.name)
            json.dump(
                {"document_id": document_id, "filename": filename},
                metadata_file,
                ensure_ascii=False,
            )
        os.replace(pdf_temporary_path, destination)
        pdf_committed = True
        os.replace(metadata_temporary_path, metadata_path)
    except OSError:
        if pdf_temporary_path is not None:
            pdf_temporary_path.unlink(missing_ok=True)
        if metadata_temporary_path is not None:
            metadata_temporary_path.unlink(missing_ok=True)
        if pdf_committed:
            destination.unlink(missing_ok=True)
        raise

    return destination
