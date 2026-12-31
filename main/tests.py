import os
from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings

from .models import Document


class HomepageTests(SimpleTestCase):
    def test_homepage_renders_frontend_and_api_configuration(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("csrftoken", response.cookies)
        self.assertContains(response, 'data-api-base-url="http://localhost:8000"')
        self.assertContains(response, "main/app.js?v=11")
        self.assertContains(response, "styles.css?v=11")
        self.assertContains(response, 'id="chat-messages" class="chat-view"')
        self.assertNotContains(response, "quiz")
        self.assertNotContains(response, "Generate Quiz")

    def test_quiz_endpoint_is_removed(self):
        response = self.client.post("/api/quiz/generate/", content_type="application/json")

        self.assertEqual(response.status_code, 404)


class DocumentDeletionTests(TestCase):
    def setUp(self):
        self.media_directory = TemporaryDirectory()
        self.override = override_settings(MEDIA_ROOT=self.media_directory.name)
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        self.media_directory.cleanup()

    def test_delete_document_removes_database_row_file_and_chunks(self):
        document = Document.objects.create(
            title="Notes",
            file=SimpleUploadedFile("notes.txt", b"Hello world"),
        )
        document.chunks.create(content="Hello world", chunk_index=0)
        file_path = document.file.path

        response = self.client.delete(f"/api/documents/{document.id}/")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Document.all_objects.filter(id=document.id).exists())
        self.assertFalse(document.chunks.exists())
        self.assertFalse(os.path.exists(file_path))
