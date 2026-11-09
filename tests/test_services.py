import os
import tempfile
import unittest

from services.media_service import add_bookmark, delete_bookmark, find_bookmark, list_bookmarks
from services.notes_service import create_note, delete_note, list_notes, toggle_note_status
from utils.export_helper import rows_to_csv
from utils.init_schema import init_database
from utils.validators import is_valid_http_url, normalize_alias, normalize_priority


class ServicesTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_services.db")
        init_database(db_path=self.db_path, seed=True)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_schema_init_is_idempotent(self):
        before = len(list_bookmarks(db_path=self.db_path))
        init_database(db_path=self.db_path, seed=True)
        after = len(list_bookmarks(db_path=self.db_path))
        self.assertEqual(before, after)
        self.assertGreaterEqual(after, 8)

    def test_media_crud_and_validation(self):
        ok, msg = add_bookmark("lofi", "Lo-Fi Radio", "https://youtube.com/watch?v=jfKfPfyJRdk", "music", db_path=self.db_path)
        self.assertTrue(ok, msg)

        found = find_bookmark("lofi", db_path=self.db_path)
        self.assertIsNotNone(found)
        self.assertEqual(found["title"], "Lo-Fi Radio")

        dup_ok, _ = add_bookmark("lofi", "Duplicate", "https://example.com", "music", db_path=self.db_path)
        self.assertFalse(dup_ok)

        bad_url_ok, _ = add_bookmark("bad", "Bad URL", "ftp://invalid.local", "web", db_path=self.db_path)
        self.assertFalse(bad_url_ok)

        self.assertTrue(delete_bookmark(found["id"], db_path=self.db_path))
        self.assertIsNone(find_bookmark("lofi", db_path=self.db_path))

    def test_notes_crud_and_toggle(self):
        ok, _, note_id = create_note("Write unit tests", "Cover services and routes", priority="HIGH", db_path=self.db_path)
        self.assertTrue(ok)
        self.assertIsNotNone(note_id)

        pending = list_notes(status="PENDING", db_path=self.db_path)
        self.assertTrue(any(n["id"] == note_id for n in pending))

        new_status = toggle_note_status(note_id, db_path=self.db_path)
        self.assertEqual(new_status, "COMPLETED")

        self.assertTrue(delete_note(note_id, db_path=self.db_path))
        self.assertIsNone(toggle_note_status(note_id, db_path=self.db_path))

    def test_validators_and_csv_export(self):
        self.assertEqual(normalize_alias(" My-Track! "), "my-track")
        self.assertEqual(normalize_priority("urgent"), "MEDIUM")
        self.assertTrue(is_valid_http_url("https://github.com/anurag-rj24"))
        self.assertFalse(is_valid_http_url("javascript:alert(1)"))

        csv_out = rows_to_csv([{"id": 1, "cmd": "time"}], ["id", "cmd"])
        self.assertIn("id,cmd", csv_out)
        self.assertIn("1,time", csv_out)


if __name__ == "__main__":
    unittest.main()
