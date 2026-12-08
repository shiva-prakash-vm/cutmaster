"""The timed script (alignment.json): `all` needs it for captions, or --no-captions."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cutmaster import cli
from cutmaster.common import read_alignment_lines

LINES = {"lines": [{"start": 0.3, "end": 2.7, "text": "Story comes first."}]}


class AllCaptionsTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        (self.dir / "config.json").write_text(
            json.dumps({"narration": "n.wav", "clips": {}, "cuts": [], "work_dir": "build", "out_dir": "out"}),
            encoding="utf-8",
        )
        self.config = str(self.dir / "config.json")

    def run_all(self, *flags):
        ran = []
        with mock.patch.object(cli, "_entry", lambda command: (lambda argv: ran.append(command))):
            with contextlib.redirect_stdout(io.StringIO()):
                cli.run_all(["--config", self.config, *flags])
        return ran

    def test_with_alignment_runs_captions(self):
        (self.dir / "alignment.json").write_text(json.dumps(LINES), encoding="utf-8")
        self.assertEqual(self.run_all(), ["edl", "render", "captions", "export", "qc"])

    def test_missing_alignment_stops_before_any_step_and_explains(self):
        ran = []
        with mock.patch.object(cli, "_entry", lambda command: (lambda argv: ran.append(command))):
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as caught:
                cli.run_all(["--config", self.config])
        text = str(caught.exception)
        self.assertEqual(ran, [])
        self.assertIn("alignment.json not found", text)
        self.assertIn("--no-captions", text)
        self.assertIn('"lines"', text)
        self.assertIn("docs/alignment.md", text)

    def test_no_captions_runs_without_alignment_and_says_so_in_the_report(self):
        self.assertEqual(self.run_all("--no-captions"), ["edl", "render", "export", "qc"])
        report = json.loads((self.dir / "build" / "run_report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["steps"][0]["skipped"], "--no-captions")

    def test_alignment_key_overrides_the_default_location(self):
        (self.dir / "config.json").write_text(
            json.dumps({"narration": "n.wav", "alignment": "timing/lines.json", "work_dir": "build"}), encoding="utf-8"
        )
        (self.dir / "timing").mkdir()
        (self.dir / "timing" / "lines.json").write_text(json.dumps(LINES), encoding="utf-8")
        self.assertIn("captions", self.run_all())

    def test_there_is_no_align_command(self):
        self.assertNotIn("align", cli.COMMANDS)


class ReadAlignmentTest(unittest.TestCase):
    def write(self, data):
        path = Path(tempfile.mkdtemp()) / "alignment.json"
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return path

    def test_accepts_an_object_with_lines_or_a_bare_list(self):
        self.assertEqual(len(read_alignment_lines(self.write(LINES))), 1)
        self.assertEqual(len(read_alignment_lines(self.write(LINES["lines"]))), 1)

    def test_rejects_bad_files_with_the_format_in_the_message(self):
        bad = [
            "not json",
            {"words": []},
            {"lines": [{"start": 1, "text": "no end"}]},
            {"lines": [{"start": 3, "end": 2, "text": "backwards"}]},
            {"lines": [{"start": 0, "end": 1, "text": "  "}]},
        ]
        for data in bad:
            with self.subTest(data=data), self.assertRaises(SystemExit) as caught:
                read_alignment_lines(self.write(data))
            self.assertIn("docs/alignment.md", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
