import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

import requests
from docx import Document as WordDocument
from django.test import SimpleTestCase
from django.urls import reverse

from .services import (
    OllamaServiceError,
    ask_ollama_from_context,
    get_relevant_context,
    is_corrupted_output,
    process_document,
)
from .quiz_validator import extract_json_object, validate_and_ground_quiz
from .views import call_ollama_quiz


class OllamaServiceErrorTests(SimpleTestCase):
    def test_quiz_generation_uses_ollama_chat_messages_field(self):
        response_body = {"message": {"content": '{"questions": []}'}}
        with patch("main.views.urllib.request.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = json.dumps(
                response_body
            ).encode()

            result = call_ollama_quiz("Create a quiz.")

        request = urlopen.call_args.args[0]
        request_body = json.loads(request.data)
        self.assertIn("messages", request_body)
        self.assertNotIn("message", request_body)
        self.assertEqual(request_body["options"]["num_predict"], 1024)
        self.assertEqual(result, '{"questions": []}')

    def test_quiz_generation_url_has_single_api_prefix(self):
        self.assertEqual(reverse("api_quiz_generate"), "/api/quiz/generate/")

    def test_quiz_generation_returns_422_when_both_model_responses_are_invalid(self):
        with (
            patch("main.views.get_document_chunks", return_value=[(0, "Source text.")]),
            patch(
                "main.views.call_ollama_quiz",
                side_effect=["", '{"questions": ['],
            ) as generate_quiz,
        ):
            response = self.client.post(
                reverse("api_quiz_generate"),
                data='{"document_id": "doc-1", "count": 4}',
                content_type="application/json",
            )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(
            response.json()["error"],
            "The quiz model returned an invalid response. Please try again.",
        )
        self.assertEqual(generate_quiz.call_count, 2)

    def test_quiz_generation_returns_422_when_model_json_is_not_an_object(self):
        with (
            patch("main.views.get_document_chunks", return_value=[(0, "Source text.")]),
            patch("main.views.call_ollama_quiz", return_value="[]"),
        ):
            response = self.client.post(
                reverse("api_quiz_generate"),
                data='{"document_id": "doc-1", "count": 4}',
                content_type="application/json",
            )

        self.assertEqual(response.status_code, 422)

    def test_quiz_generation_retries_when_questions_fail_validation(self):
        invalid_quiz = {
            "questions": [
                {
                    "question": "What is the threshold?",
                    "options": ["10", "20", "30", "40"],
                    "answer_index": 1,
                    "citation": {"chunk_index": 0, "quote": "Unrelated quote."},
                }
            ]
        }
        valid_quiz = {
            "questions": [
                {
                    "question": "What threshold does the source state?",
                    "options": ["10", "20", "30", "40"],
                    "answer_index": 1,
                    "citation": {"chunk_index": 0, "quote": "The threshold is 20."},
                }
            ]
        }
        with (
            patch(
                "main.views.get_document_chunks",
                return_value=[(0, "The threshold is 20.")],
            ),
            patch(
                "main.views.call_ollama_quiz",
                side_effect=[json.dumps(invalid_quiz), json.dumps(valid_quiz)],
            ) as generate_quiz,
        ):
            response = self.client.post(
                reverse("api_quiz_generate"),
                data='{"document_id": "doc-1", "count": 4}',
                content_type="application/json",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["questions"]), 1)
        self.assertEqual(generate_quiz.call_count, 2)


class QuizValidationTests(SimpleTestCase):
    def test_empty_and_truncated_json_are_rejected_before_parsing(self):
        with patch("main.quiz_validator.json.loads") as json_loads:
            for response in ("", " \t\n ", '{"questions": [', '{"questions": [}'):
                with self.subTest(response=response), self.assertRaises(ValueError):
                    extract_json_object(response)

        json_loads.assert_not_called()

    def test_fenced_nested_json_is_extracted_completely(self):
        response = (
            '```json\n{"questions":[{"citation":{"chunk_index":0,'
            '"quote":"A {braced} quotation"}}]}\n```'
        )

        payload = extract_json_object(response)

        self.assertEqual(
            payload["questions"][0]["citation"]["quote"],
            "A {braced} quotation",
        )

    def test_quiz_validation_rejects_option_wording_reused_across_questions(self):
        payload = {
            "questions": [
                {
                    "question": "Which value is first?",
                    "options": ["Shared", "Alpha", "Bravo", "Charlie"],
                    "answer_index": 0,
                    "citation": {"chunk_index": 0, "quote": "Source one."},
                },
                {
                    "question": "Which value is second?",
                    "options": ["shared!", "Delta", "Echo", "Foxtrot"],
                    "answer_index": 1,
                    "citation": {"chunk_index": 1, "quote": "Source two."},
                },
            ]
        }

        quiz = validate_and_ground_quiz(
            payload,
            "document-1",
            {0: "Source one.", 1: "Source two."},
        )

        self.assertEqual(len(quiz["questions"]), 1)

    def test_quiz_validation_rejects_quotes_not_found_in_cited_chunk(self):
        payload = {
            "questions": [
                {
                    "question": "What does the source state?",
                    "options": ["A", "B", "C", "D"],
                    "answer_index": 0,
                    "citation": {"chunk_index": 0, "quote": "Missing source quote."},
                }
            ]
        }

        quiz = validate_and_ground_quiz(payload, "document-1", {0: "Actual source text."})

        self.assertEqual(quiz["questions"], [])

    def test_quiz_validation_accepts_grounded_quotes_with_punctuation_variations(self):
        payload = {
            "questions": [
                {
                    "question": "What sequence should be kept?",
                    "options": ["A", "B", "C", "D"],
                    "answer_index": 0,
                    "citation": {
                        "chunk_index": 0,
                        "quote": "Keep this exact sequence — then continue.",
                    },
                }
            ]
        }

        quiz = validate_and_ground_quiz(
            payload,
            "document-1",
            {0: "The source states: Keep this exact sequence, then continue!"},
        )

        self.assertEqual(len(quiz["questions"]), 1)

    def test_homepage_renders_frontend_and_api_configuration(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("csrftoken", response.cookies)
        self.assertContains(response, 'data-api-base-url="http://localhost:8000"')
        self.assertContains(response, "main/app.js?v=8")
        self.assertContains(response, "styles.css?v=9")
        self.assertContains(response, "main/quiz.css?v=6")
        self.assertContains(
            response,
            'id="generate-quiz-btn" class="generate-quiz-button" type="button">Generate Quiz</button>',
        )
        self.assertContains(response, 'id="quiz-container" class="quiz-panel"')
        self.assertContains(response, 'id="chat-tab" class="workspace-tab"')
        self.assertContains(response, 'id="quiz-tab" class="workspace-tab"')
        self.assertContains(response, 'id="chat-messages" class="chat-view"')
        self.assertContains(response, "main/brand/pocketlm-logo.svg")
        self.assertContains(response, "main/theme.js?v=1")
        self.assertContains(response, 'id="theme-toggle"')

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
