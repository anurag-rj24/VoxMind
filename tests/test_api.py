import base64
import os
import tempfile
import unittest
from unittest.mock import patch

from app import create_app


class FlaskIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_api.db")
        self.app = create_app(db_path=self.db_path)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_web_pages_render_successfully(self):
        for route in ("/", "/media", "/notes", "/history", "/settings"):
            resp = self.client.get(route)
            self.assertEqual(resp.status_code, 200, f"Failed on {route}")
            self.assertIn(b"VoxMind", resp.data)

    def test_api_health_and_command_execution(self):
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["status"], "ok")

        cmd_resp = self.client.post("/api/command", json={"command": "calculate 15 * 4"})
        self.assertEqual(cmd_resp.status_code, 200)
        payload = cmd_resp.get_json()["data"]
        self.assertEqual(payload["intent"], "MATH")
        self.assertIn("60", payload["response_text"])

        empty_resp = self.client.post("/api/command", json={"command": "   "})
        self.assertEqual(empty_resp.status_code, 400)

    def test_api_voice_command_and_secret_masking(self):
        save_resp = self.client.post(
            "/api/settings",
            json={"gemini_api_key": "fake_test_key_123", "gemini_model": "gemini-3.8-flash"},
        )
        self.assertEqual(save_resp.status_code, 200)

        public_settings = self.client.get("/api/settings").get_json()["data"]
        self.assertNotIn("gemini_api_key", public_settings)

        health_caps = self.client.get("/api/health").get_json()["capabilities"]
        self.assertTrue(health_caps["gemini_configured"])

        with patch("services.ai_service._post_gemini_interaction", return_value="play skyfall"):
            voice_resp = self.client.post(
                "/api/voice-command",
                json={
                    "audio_b64": base64.b64encode(b"fake-audio-bytes").decode("ascii"),
                    "mime_type": "audio/webm",
                },
            )
        self.assertEqual(voice_resp.status_code, 200)
        voice_data = voice_resp.get_json()["data"]
        self.assertEqual(voice_data["transcript"], "play skyfall")
        self.assertEqual(voice_data["intent"], "MEDIA_PLAY")
        self.assertEqual(voice_data["source"], "voice")

    def test_api_media_and_notes_crud(self):
        create_media = self.client.post(
            "/api/media",
            json={"alias": "docs", "title": "Python Docs", "url": "https://docs.python.org", "category": "web"},
        )
        self.assertEqual(create_media.status_code, 201)

        media_list = self.client.get("/api/media?category=web").get_json()["data"]
        doc_item = next((m for m in media_list if m["alias"] == "docs"), None)
        self.assertIsNotNone(doc_item)

        del_media = self.client.delete(f"/api/media/{doc_item['id']}")
        self.assertEqual(del_media.status_code, 200)

        create_note = self.client.post(
            "/api/notes",
            json={"title": "Polish portfolio README", "priority": "HIGH"},
        )
        self.assertEqual(create_note.status_code, 201)
        note_id = create_note.get_json()["id"]

        toggled = self.client.patch(f"/api/notes/{note_id}/toggle")
        self.assertEqual(toggled.status_code, 200)
        self.assertEqual(toggled.get_json()["new_status"], "COMPLETED")

    def test_history_csv_export_and_404_handlers(self):
        self.client.post("/api/command", json={"command": "time"})
        csv_resp = self.client.get("/history/export")
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("text/csv", csv_resp.content_type)
        self.assertIn(b"command_text,intent", csv_resp.data)

        api_404 = self.client.get("/api/does-not-exist")
        self.assertEqual(api_404.status_code, 404)
        self.assertEqual(api_404.get_json()["code"], 404)

        web_404 = self.client.get("/nonexistent-page")
        self.assertEqual(web_404.status_code, 404)
        self.assertIn(b"Page Not Found", web_404.data)


if __name__ == "__main__":
    unittest.main()
