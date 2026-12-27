from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

import requests
from docx import Document as WordDocument
from django.test import SimpleTestCase

from .services import (
    OllamaServiceError,
    ask_ollama_from_context,
    get_relevant_context,
    is_corrupted_output,
    process_document,
)


class OllamaServiceErrorTests(SimpleTestCase):
    def test_homepage_renders_frontend_and_api_configuration(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("csrftoken", response.cookies)
        self.assertContains(response, 'data-api-base-url="http://localhost:8000"')
        self.assertContains(response, "main/app.js?v=2")
        self.assertContains(response, "styles.css?v=2")

    @patch("main.services.requests.post", side_effect=requests.exceptions.ConnectionError)
    def test_connection_errors_are_raised_with_api_contract_fields(self, post):
        with self.assertRaises(OllamaServiceError) as raised:
            ask_ollama_from_context("context", "question")

        self.assertEqual(raised.exception.code, "ollama_connection_error")
        self.assertEqual(raised.exception.status_code, 503)
        self.assertIsInstance(raised.exception.message, str)

    @patch("main.services.requests.post", side_effect=requests.exceptions.Timeout)
    def test_timeout_errors_are_raised_with_gateway_timeout_status(self, post):
        with self.assertRaises(OllamaServiceError) as raised:
            ask_ollama_from_context("context", "question")

        self.assertEqual(raised.exception.code, "ollama_timeout")
        self.assertEqual(raised.exception.status_code, 504)

    @patch("main.services.requests.post")
    def test_generation_length_is_exposed_as_truncation(self, post):
        response = post.return_value
        response.json.return_value = {
            "message": {"content": "Partial answer"},
            "done": True,
            "done_reason": "length",
        }

        answer = ask_ollama_from_context("context", "question")

        self.assertEqual(answer.content, "Partial answer")
        self.assertTrue(answer.truncated)
        self.assertEqual(post.call_args.kwargs["timeout"], 180)
        self.assertEqual(
            post.call_args.kwargs["json"]["options"],
            {
                "temperature": 0.0,
                "top_p": 0.85,
                "repeat_penalty": 1.15,
                "num_ctx": 8192,
                "num_predict": 512,
                "seed": 42,
            },
        )

    @patch("main.services.requests.post")
    def test_corrupted_generation_is_retried_with_rotating_seeds(self, post):
        first_response = Mock()
        first_response.json.return_value = {
            "message": {"content": "The answer is forty two. " * 3}
        }
        second_response = Mock()
        second_response.json.return_value = {
            "message": {"content": "The document gives the answer as forty two."}
        }
        post.side_effect = [first_response, second_response]

        answer = ask_ollama_from_context("context", "question")

        self.assertEqual(answer.content, "The document gives the answer as forty two.")
        self.assertEqual(post.call_count, 2)
        self.assertEqual(
            [
                call.kwargs["json"]["options"]["seed"]
                for call in post.call_args_list
            ],
            [42, 43],
        )

    @patch("main.services.requests.post")
    def test_corrupted_generations_return_fallback_after_two_retries(self, post):
        response = Mock()
        response.json.return_value = {
            "message": {"content": "Привет, document answer."}
        }
        post.return_value = response

        answer = ask_ollama_from_context("context", "question")

        self.assertEqual(
            answer.content,
            "The model could not generate a reliable response. Please try again.",
        )
        self.assertEqual(post.call_count, 3)


class DocumentProcessingTests(SimpleTestCase):
    def test_docx_paragraphs_and_tables_keep_document_order(self):
        with TemporaryDirectory() as directory:
            file_path = Path(directory) / "ordered.docx"
            doc = WordDocument()
            doc.add_paragraph("Before the callout")
            callout = doc.add_table(rows=1, cols=1)
            callout.cell(0, 0).text = "Callout box"
            doc.add_paragraph("Between the tables")
            comparison = doc.add_table(rows=1, cols=2)
            comparison.cell(0, 0).text = "Option A"
            comparison.cell(0, 1).text = "Option B"
            doc.add_paragraph("After the comparison")
            doc.save(file_path)

            document = SimpleNamespace(
                file=SimpleNamespace(path=str(file_path))
            )
            with patch(
                "main.services.DocumentChunk",
                side_effect=lambda **kwargs: SimpleNamespace(**kwargs),
            ) as chunk_model:
                process_document(document)

            chunks = chunk_model.objects.bulk_create.call_args.args[0]
            extracted_text = chunks[0].content
            ordered_phrases = [
                "Before the callout",
                "Callout box",
                "Between the tables",
                "Option A | Option B",
                "After the comparison",
            ]
            positions = [extracted_text.index(phrase) for phrase in ordered_phrases]
            self.assertEqual(positions, sorted(positions))

    def test_overlapping_chunks_share_the_boundary_words(self):
        with TemporaryDirectory() as directory:
            file_path = Path(directory) / "long.txt"
            file_path.write_text(
                " ".join(f"word{index}" for index in range(510)),
                encoding="utf-8",
            )
            document = SimpleNamespace(
                file=SimpleNamespace(path=str(file_path))
            )
            with patch(
                "main.services.DocumentChunk",
                side_effect=lambda **kwargs: SimpleNamespace(**kwargs),
            ) as chunk_model:
                process_document(document)

            chunks = chunk_model.objects.bulk_create.call_args.args[0]
            self.assertEqual(len(chunks), 2)
            self.assertEqual(
                chunks[0].content.split()[-60:],
                chunks[1].content.split()[:60],
            )


class ContextSelectionTests(SimpleTestCase):
    def test_selection_skips_oversized_chunk_and_keeps_later_status_codes(self):
        chunks = [
            SimpleNamespace(
                chunk_index=0,
                content="HTTP 503 " + ("unrelated " * 30),
            ),
            SimpleNamespace(chunk_index=1, content="HTTP 503: unavailable."),
            SimpleNamespace(chunk_index=2, content="HTTP 504: gateway timeout."),
            SimpleNamespace(chunk_index=3, content="HTTP 400: invalid request."),
        ]
        related_chunks = Mock()
        related_chunks.all.return_value.order_by.return_value = chunks
        document = SimpleNamespace(chunks=related_chunks)

        context = get_relevant_context(
            document,
            "Compare HTTP status codes 503, 504, and 400.",
            max_chars=100,
        )

        self.assertNotIn("unrelated", context)
        self.assertIn("503", context)
        self.assertIn("504", context)
        self.assertIn("400", context)
        self.assertLess(context.index("503"), context.index("504"))
        self.assertLess(context.index("504"), context.index("400"))


class OutputCorruptionTests(SimpleTestCase):
    def test_clean_output_is_not_corrupted(self):
        self.assertFalse(
            is_corrupted_output("The report lists three supported options.")
        )

    def test_empty_and_too_short_output_is_corrupted(self):
        self.assertTrue(is_corrupted_output(""))
        self.assertTrue(is_corrupted_output("OK"))

    def test_repeated_phrase_loop_is_corrupted(self):
        self.assertTrue(
            is_corrupted_output("The answer is forty two. " * 3)
        )

    def test_cyrillic_leaking_into_english_output_is_corrupted(self):
        self.assertTrue(
            is_corrupted_output("The document says Привет in this section.")
        )
