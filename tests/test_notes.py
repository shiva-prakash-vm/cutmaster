import tempfile
import unittest
from pathlib import Path

from cutmaster import notes


class NotesTest(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "notes.md"

    def test_add_then_list_round_trip(self):
        notes.add_note(self.path, "Hold wide shots   longer", "pacing", "2026-12-08")
        notes.add_note(self.path, "Loudness felt low", "", "2026-12-09")
        found = notes.read_notes(self.path)
        self.assertEqual([n["text"] for n in found], ["Hold wide shots longer", "Loudness felt low"])
        self.assertEqual(found[0]["tag"], "pacing")
        self.assertEqual(found[1]["tag"], "")

    def test_filters(self):
        notes.add_note(self.path, "a", "pacing", "2026-12-01")
        notes.add_note(self.path, "b", "audio", "2026-12-02")
        notes.add_note(self.path, "c", "pacing", "2026-12-03")
        found = notes.read_notes(self.path)
        self.assertEqual([n["text"] for n in notes.select(found, tag="pacing")], ["a", "c"])
        self.assertEqual([n["text"] for n in notes.select(found, last=1)], ["c"])

    def test_missing_file_is_empty_and_other_lines_survive(self):
        self.assertEqual(notes.read_notes(self.path), [])
        self.path.write_text("# My notes\n\nfree text\n", encoding="utf-8")
        notes.add_note(self.path, "kept", "", "2026-12-08")
        text = self.path.read_text(encoding="utf-8")
        self.assertIn("free text", text)
        self.assertEqual(len(notes.read_notes(self.path)), 1)

    def test_empty_note_is_rejected(self):
        with self.assertRaises(SystemExit):
            notes.add_note(self.path, "   ")


if __name__ == "__main__":
    unittest.main()
