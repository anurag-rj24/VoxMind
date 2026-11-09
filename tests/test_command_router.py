import os
import tempfile
import unittest
from unittest.mock import patch

from services.audit_service import list_command_history
from services.command_router import _safe_eval_math, execute_command
from services.media_service import find_bookmark
from utils.init_schema import init_database


class CommandRouterTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_router.db")
        init_database(db_path=self.db_path, seed=True)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_help_time_and_system_intents(self):
        help_res = execute_command("help", source="cli", db_path=self.db_path)
        self.assertEqual(help_res["intent"], "HELP")

        time_res = execute_command("what time is it", source="cli", db_path=self.db_path)
        self.assertEqual(time_res["intent"], "TIME_DATE")

        sys_res = execute_command("system status", source="cli", db_path=self.db_path)
        self.assertEqual(sys_res["intent"], "SYSTEM_INFO")
        self.assertIn("Python", sys_res["response_text"])

    def test_safe_math_blocks_code_injection(self):
        res = execute_command("calculate (48 * 12) / 3", source="web", db_path=self.db_path)
        self.assertEqual(res["intent"], "MATH")
        self.assertIn("192", res["response_text"])

        self.assertIsNone(_safe_eval_math("__import__('os').system('echo pwned')"))
        self.assertIsNone(_safe_eval_math("2 ** 10000"))

    def test_media_and_web_navigation(self):
        play_res = execute_command("play skyfall", source="voice", db_path=self.db_path)
        self.assertEqual(play_res["intent"], "MEDIA_PLAY")
        self.assertIn("youtube.com", play_res["action_url"])

        bm = find_bookmark("skyfall", db_path=self.db_path)
        self.assertEqual(bm["play_count"], 1)

        open_res = execute_command("open github.", source="web", db_path=self.db_path)
        self.assertEqual(open_res["intent"], "WEB_OPEN")
        self.assertEqual(open_res["action_url"], "https://github.com")

        domain_res = execute_command("Open naukri.com.", source="voice", db_path=self.db_path)
        self.assertEqual(domain_res["action_url"], "https://naukri.com")

        search_res = execute_command("Open KL Rahul profile.", source="voice", db_path=self.db_path)
        self.assertIn("google.com/search?q=KL+Rahul+profile", search_res["action_url"])

        yt_res = execute_command("Open Akash Chopra video.", source="voice", db_path=self.db_path)
        self.assertIn("youtube.com/results?search_query=Akash+Chopra", yt_res["action_url"])

    def test_note_creation_and_listing_via_commands(self):
        create_res = execute_command("remind me to prepare resume demo", source="web", db_path=self.db_path)
        self.assertEqual(create_res["intent"], "NOTE_CREATE")
        self.assertEqual(create_res["status"], "SUCCESS")

        list_res = execute_command("list tasks", source="web", db_path=self.db_path)
        self.assertEqual(list_res["intent"], "NOTE_LIST")
        self.assertIn("prepare resume demo", list_res["response_text"])

    def test_news_and_ai_offline_fallbacks_are_logged(self):
        old_gemini = os.environ.pop("GEMINI_API_KEY", None)
        old_openai = os.environ.pop("OPENAI_API_KEY", None)
        old_news = os.environ.pop("NEWS_API_KEY", None)
        try:
            with patch("services.news_service._fetch_google_news_rss", side_effect=OSError("offline")):
                news_res = execute_command("tech news", source="api", db_path=self.db_path)
            self.assertEqual(news_res["intent"], "NEWS")
            self.assertEqual(news_res["status"], "FALLBACK")

            ai_res = execute_command("Explain microservices architecture", source="api", db_path=self.db_path)
            self.assertEqual(ai_res["intent"], "AI_QUERY")
            self.assertEqual(ai_res["status"], "FALLBACK")

            history = list_command_history(limit=10, db_path=self.db_path)
            self.assertGreaterEqual(len(history), 2)
        finally:
            if old_gemini is not None:
                os.environ["GEMINI_API_KEY"] = old_gemini
            if old_openai is not None:
                os.environ["OPENAI_API_KEY"] = old_openai
            if old_news is not None:
                os.environ["NEWS_API_KEY"] = old_news


if __name__ == "__main__":
    unittest.main()
