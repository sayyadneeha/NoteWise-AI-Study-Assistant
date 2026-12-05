"""Integration smoke tests for Flask pages, static assets, and API routes."""

import unittest

from backend.app import create_app


class AppIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret",
                "SUPABASE_URL": "",
                "SUPABASE_SERVICE_ROLE_KEY": "",
            }
        )
        self.client = self.app.test_client()

    def test_all_frontend_pages_render(self) -> None:
        paths = (
            "/",
            "/dashboard",
            "/upload",
            "/summary",
            "/quiz",
            "/flashcards",
            "/chat",
            "/performance",
        )

        for path in paths:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b"<main", response.data)
                self.assertNotIn(b"GEMINI_API_KEY", response.data)
                self.assertNotIn(b"API key", response.data)
                self.assertNotIn(b"Gemini", response.data)

    def test_api_key_is_not_rendered_in_the_chat_page(self) -> None:
        sentinel_key = "private-test-key-not-for-the-browser"
        app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret",
                "GEMINI_API_KEY": sentinel_key,
            }
        )

        response = app.test_client().get("/chat")

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(sentinel_key.encode(), response.data)

    def test_static_assets_and_feature_api_routes_are_registered(self) -> None:
        for path in ("/static/css/style.css", "/static/js/main.js"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                if path.endswith(".js"):
                    self.assertNotIn(b"Gemini", response.data)
                response.close()

        registered_paths = {rule.rule for rule in self.app.url_map.iter_rules()}
        expected_api_paths = {
            "/api/documents",
            "/api/summaries/documents",
            "/api/summaries/chapters",
            "/api/summaries",
            "/api/quizzes",
            "/api/quizzes/attempts",
            "/api/flashcards",
            "/api/chat",
            "/api/performance",
        }
        self.assertTrue(expected_api_paths.issubset(registered_paths))


if __name__ == "__main__":
    unittest.main()
