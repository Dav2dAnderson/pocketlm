from django.test import SimpleTestCase


class HomepageTests(SimpleTestCase):
    def test_homepage_renders_frontend_and_api_configuration(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("csrftoken", response.cookies)
        self.assertContains(response, 'data-api-base-url="http://localhost:8000"')
        self.assertContains(response, "main/app.js?v=10")
        self.assertContains(response, "styles.css?v=9")
        self.assertContains(response, 'id="chat-messages" class="chat-view"')
        self.assertNotContains(response, "quiz")
        self.assertNotContains(response, "Generate Quiz")

    def test_quiz_endpoint_is_removed(self):
        response = self.client.post("/api/quiz/generate/", content_type="application/json")

        self.assertEqual(response.status_code, 404)
