"""Tests for retrieval, grounding, citations, and the chat endpoint."""

import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import numpy as np
import pymupdf
from httpx import ConnectError

from backend.app import create_app
from backend.document_store import save_student_document
from rag.chunking import chunk_pages
from rag.document_retriever import DocumentRetriever, RetrievedChunk
from rag.embeddings import SentenceTransformerEmbedder
from rag.exceptions import RAGServiceError
from rag.gemini_client import GeminiAnswerGenerator, NO_ANSWER
from rag.qa_chain import RAGQuestionAnswerer


class KeywordEmbedder:
    model_name = "test-keyword-embeddings"

    def encode(self, texts: list[str]) -> np.ndarray:
        return np.asarray(
            [
                [1.0, 0.0]
                if "photosynthesis" in text.casefold()
                else [0.0, 1.0]
                for text in texts
            ],
            dtype=np.float32,
        )


class FakeRetriever:
    def __init__(self, chunks: list[RetrievedChunk]) -> None:
        self.chunks = chunks
        self.requested_student_id = None
        self.requested_question = None

    def retrieve(self, student_id: str, question: str, top_k: int):
        self.requested_student_id = student_id
        self.requested_question = question
        return self.chunks[:top_k]


class FakeAnswerGenerator:
    def __init__(self, answer: str) -> None:
        self.answer_text = answer
        self.received_contexts = []
        self.received_history = []

    def generate(
        self,
        question: str,
        contexts: list[dict],
        conversation_history: list[dict] | None = None,
    ) -> str:
        self.received_contexts = contexts
        self.received_history = conversation_history or []
        return self.answer_text


def make_pdf(pages: list[str]) -> bytes:
    document = pymupdf.open()
    for text in pages:
        page = document.new_page()
        if text:
            page.insert_text((72, 72), text)
    content = document.tobytes()
    document.close()
    return content


class RAGTests(unittest.TestCase):
    def test_embeddings_are_normalized_float32_vectors(self) -> None:
        class FakeModel:
            def encode(self, texts, **kwargs):
                return np.asarray([[3.0, 4.0] for _ in texts])

        embedder = SentenceTransformerEmbedder("test-model", model=FakeModel())
        vectors = embedder.encode(["first passage", "second passage"])

        self.assertEqual(vectors.dtype, np.float32)
        self.assertEqual(vectors.shape, (2, 2))
        np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), [1.0, 1.0])

    def test_embedding_model_download_network_failure_is_reported(self) -> None:
        def fail_to_download(model_name):
            raise ConnectError("connection refused")

        fake_sentence_transformers = SimpleNamespace(
            SentenceTransformer=fail_to_download
        )
        with patch.dict(
            sys.modules,
            {"sentence_transformers": fake_sentence_transformers},
        ):
            embedder = SentenceTransformerEmbedder("test-model")

            with self.assertRaises(RAGServiceError) as context:
                embedder.encode(["a study note"])

        self.assertEqual(context.exception.code, "embedding_model_unavailable")
        self.assertIn("internet connection", context.exception.message)

    def test_chunks_preserve_document_and_page_references(self) -> None:
        chunks = chunk_pages(
            [(2, "one two three four five six seven eight nine ten")],
            document_id="a" * 32,
            filename="biology.pdf",
            chunk_size=20,
            overlap=5,
        )

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(chunk.document_id == "a" * 32 for chunk in chunks))
        self.assertTrue(all(chunk.filename == "biology.pdf" for chunk in chunks))
        self.assertTrue(all(chunk.page_number == 2 for chunk in chunks))
        self.assertIn("five", " ".join(chunk.text for chunk in chunks))

    def test_retrieval_is_limited_to_student_and_returns_pdf_page(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            upload_root = Path(temporary_directory) / "uploads"
            student_id = uuid4().hex
            other_student_id = uuid4().hex
            document_id = uuid4().hex
            other_document_id = uuid4().hex
            save_student_document(
                upload_root,
                student_id,
                document_id,
                make_pdf(["General course overview.", "Photosynthesis uses light energy."]),
                "biology-notes.pdf",
            )
            save_student_document(
                upload_root,
                other_student_id,
                other_document_id,
                make_pdf(["Photosynthesis in another student's notes."]),
                "other-biology-notes.pdf",
            )
            retriever = DocumentRetriever(
                upload_root,
                KeywordEmbedder(),
                minimum_similarity=0.5,
                chunk_size=100,
                chunk_overlap=10,
            )

            results = retriever.retrieve(
                student_id, "How does photosynthesis use light?", top_k=3
            )

            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].document_id, document_id)
            self.assertEqual(results[0].page_number, 2)
            self.assertEqual(results[0].filename, "biology-notes.pdf")
            self.assertIn("Photosynthesis", results[0].text)

            reloaded_retriever = DocumentRetriever(
                upload_root, KeywordEmbedder(), minimum_similarity=0.5
            )
            persisted_results = reloaded_retriever.retrieve(
                student_id, "How does photosynthesis use light?", top_k=3
            )
            self.assertEqual(persisted_results[0].page_number, 2)

    def test_answer_uses_retrieved_context_and_returns_page_citations(self) -> None:
        chunk = RetrievedChunk(
            text="Photosynthesis converts light into chemical energy.",
            document_id="a" * 32,
            filename="biology.pdf",
            page_number=4,
            score=0.82,
        )
        other_chunk = RetrievedChunk(
            text="A separate note passage.",
            document_id="a" * 32,
            filename="biology.pdf",
            page_number=5,
            score=0.71,
        )
        retriever = FakeRetriever([chunk, other_chunk])
        generator = FakeAnswerGenerator("It stores light energy as chemical energy. [S1]")
        answerer = RAGQuestionAnswerer(retriever, generator)

        result = answerer.answer("b" * 32, "What does photosynthesis do?")

        self.assertTrue(result.grounded)
        self.assertEqual(result.sources[0]["page_number"], 4)
        self.assertEqual(result.sources[0]["filename"], "biology.pdf")
        self.assertEqual(generator.received_contexts[0]["text"], chunk.text)
        self.assertEqual(generator.received_contexts[0]["source_id"], "S1")
        self.assertEqual(len(result.sources), 1)
        self.assertEqual(retriever.requested_student_id, "b" * 32)

    def test_follow_up_questions_use_history_for_retrieval_and_generation(self) -> None:
        retriever = FakeRetriever(
            [
                RetrievedChunk(
                    text="Photosynthesis converts light into chemical energy.",
                    document_id="a" * 32,
                    filename="biology.pdf",
                    page_number=4,
                    score=0.82,
                )
            ]
        )
        history = [
            {"role": "user", "content": "What is photosynthesis?"},
            {"role": "assistant", "content": "It converts light into chemical energy. [S1]"},
        ]
        generator = FakeAnswerGenerator("The notes describe its stages. [S1]")
        answerer = RAGQuestionAnswerer(retriever, generator)

        result = answerer.answer("b" * 32, "What happens next?", history)

        self.assertTrue(result.grounded)
        self.assertIn("What happens next?", retriever.requested_question)
        self.assertIn("What is photosynthesis?", retriever.requested_question)
        self.assertEqual(generator.received_history, history)

    def test_no_retrieved_context_returns_refusal_without_calling_gemini(self) -> None:
        retriever = FakeRetriever([])
        generator = FakeAnswerGenerator("This must not be used.")
        answerer = RAGQuestionAnswerer(retriever, generator)

        result = answerer.answer("b" * 32, "What is in my notes?")

        self.assertEqual(result.answer, NO_ANSWER)
        self.assertFalse(result.grounded)
        self.assertEqual(result.sources, [])
        self.assertEqual(generator.received_contexts, [])

    def test_answer_without_a_valid_source_citation_is_not_shown_as_grounded(self) -> None:
        retriever = FakeRetriever(
            [
                RetrievedChunk(
                    text="An excerpt from the notes.",
                    document_id="a" * 32,
                    filename="notes.pdf",
                    page_number=1,
                    score=0.8,
                )
            ]
        )
        answerer = RAGQuestionAnswerer(
            retriever, FakeAnswerGenerator("The answer is not cited.")
        )

        result = answerer.answer("b" * 32, "What is the answer?")

        self.assertEqual(result.answer, NO_ANSWER)
        self.assertFalse(result.grounded)
        self.assertEqual(result.sources, [])

    def test_gemini_prompt_contains_only_question_and_retrieved_notes(self) -> None:
        class FakeGenerate:
            def __init__(self):
                self.kwargs = None

            def generate_content(self, **kwargs):
                self.kwargs = kwargs
                return SimpleNamespace(text="The notes say this is stored energy. [S1]")

        fake_generate = FakeGenerate()
        generator = GeminiAnswerGenerator(
            api_key="test-key",
            model_name="test-model",
            client=SimpleNamespace(models=fake_generate),
        )
        contexts = [
            {
                "source_id": "S1",
                "filename": "biology.pdf",
                "page_number": 4,
                "text": "The notes describe stored energy.",
            }
        ]

        history = [{"role": "user", "content": "What did I ask about energy?"}]
        answer = generator.generate("What is stored?", contexts, history)

        self.assertIn("[S1] biology.pdf (page 4)", fake_generate.kwargs["contents"])
        self.assertIn("The notes describe stored energy.", fake_generate.kwargs["contents"])
        self.assertIn("What did I ask about energy?", fake_generate.kwargs["contents"])
        self.assertIn("Recent conversation for context only", fake_generate.kwargs["contents"])
        self.assertNotIn("outside knowledge", fake_generate.kwargs["contents"])
        self.assertIn(
            "simple, student-friendly English",
            fake_generate.kwargs["config"].system_instruction,
        )
        self.assertIn(
            "short example", fake_generate.kwargs["config"].system_instruction
        )
        self.assertIn(
            "using only the supplied PDF note excerpts",
            fake_generate.kwargs["config"].system_instruction,
        )
        self.assertEqual(answer, "The notes say this is stored energy. [S1]")

    def test_missing_gemini_key_reports_configuration_error(self) -> None:
        generator = GeminiAnswerGenerator(api_key=None)

        with self.assertRaises(RAGServiceError) as context:
            generator.generate_text(
                "question",
                "instruction",
                max_output_tokens=100,
            )

        self.assertEqual(context.exception.code, "gemini_key_missing")
        self.assertEqual(context.exception.status_code, 503)

    def test_chat_retrieves_local_note_text_and_refuses_unmatched_questions(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            app = create_app(
                {
                    "TESTING": True,
                    "SECRET_KEY": "test-secret",
                    "UPLOAD_FOLDER": temporary_directory,
                }
            )
            client = app.test_client()
            upload = client.post(
                "/api/documents",
                data={
                    "file": (
                        io.BytesIO(
                            make_pdf(
                                [
                                    "Chapter 1: Biology\n"
                                    "Photosynthesis converts light into chemical energy.\n"
                                    "Chlorophyll absorbs sunlight in the leaves."
                                ]
                            )
                        ),
                        "biology.pdf",
                    )
                },
                content_type="multipart/form-data",
            )
            self.assertEqual(upload.status_code, 201)

            response = client.post(
                "/api/chat",
                json={"question": "Explain photosynthesis using my notes."},
            )
            missing = client.post(
                "/api/chat",
                json={"question": "What do my notes say about thermodynamics?"},
            )

        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertTrue(result["grounded"])
        self.assertIn(
            "Photosynthesis converts light into chemical energy.", result["answer"]
        )
        self.assertIn("This local answer quotes matching note text", result["answer"])
        self.assertEqual(result["sources"][0]["filename"], "biology.pdf")
        self.assertEqual(result["sources"][0]["page_number"], 1)
        self.assertEqual(missing.status_code, 200)
        self.assertEqual(missing.get_json()["answer"], NO_ANSWER)
        self.assertFalse(missing.get_json()["grounded"])

    def test_gemini_network_failure_is_reported_as_service_error(self) -> None:
        class FailingGenerate:
            def generate_content(self, **kwargs):
                raise ConnectError("connection refused")

        generator = GeminiAnswerGenerator(
            api_key="test-key",
            model_name="test-model",
            client=SimpleNamespace(models=FailingGenerate()),
        )

        with self.assertRaises(RAGServiceError) as context:
            generator.generate_text(
                "question",
                "instruction",
                max_output_tokens=100,
            )

        self.assertEqual(context.exception.code, "gemini_request_failed")
        self.assertEqual(context.exception.status_code, 502)

    def test_chat_route_validates_input_and_returns_sources(self) -> None:
        app = create_app(
            {"TESTING": True, "SECRET_KEY": "test-secret", "UPLOAD_FOLDER": "unused"}
        )
        app.extensions["rag_question_answerer"] = RAGQuestionAnswerer(
            FakeRetriever(
                [
                    RetrievedChunk(
                        text="A note excerpt.",
                        document_id="a" * 32,
                        filename="notes.pdf",
                        page_number=3,
                        score=0.9,
                    )
                ]
            ),
            FakeAnswerGenerator("The notes say this. [S1]"),
        )
        client = app.test_client()

        invalid = client.post("/api/chat", json={"question": " "})
        self.assertEqual(invalid.status_code, 400)
        invalid_history = client.post(
            "/api/chat",
            json={"question": "What do the notes say?", "history": "not a list"},
        )
        self.assertEqual(invalid_history.status_code, 400)
        invalid_role = client.post(
            "/api/chat",
            json={
                "question": "What do the notes say?",
                "history": [{"role": [], "content": "An invalid role."}],
            },
        )
        self.assertEqual(invalid_role.status_code, 400)
        history = [{"role": "user", "content": "What did I ask about?"}]
        response = client.post(
            "/api/chat",
            json={"question": "What do the notes say?", "history": history},
        )

        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertTrue(result["grounded"])
        self.assertEqual(result["sources"][0]["page_number"], 3)
        self.assertEqual(
            app.extensions["rag_question_answerer"].answer_generator.received_history,
            history,
        )

    def test_chat_without_uploaded_notes_returns_no_answer(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            app = create_app(
                {
                    "TESTING": True,
                    "SECRET_KEY": "test-secret",
                    "UPLOAD_FOLDER": temporary_directory,
                }
            )
            response = app.test_client().post(
                "/api/chat", json={"question": "What do my notes say?"}
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["answer"], NO_ANSWER)
        self.assertFalse(response.get_json()["grounded"])


if __name__ == "__main__":
    unittest.main()
