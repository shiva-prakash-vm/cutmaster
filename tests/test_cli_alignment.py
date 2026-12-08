"""`all --skip-align` and the missing-Whisper message."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cutmaster import align, cli


class SkipAlignTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        (self.dir / "config.json").write_text(
            json.dumps({"narration": "n.wav", "clips": {}, "cuts": [], "work_dir": "build", "out_dir": "out"}),
            encoding="utf-8",
        )
        self.config = str(self.dir / "config.json")

    def run_all(self, *flags):
        ran = []
        err = io.StringIO()
        with mock.patch.object(cli, "_entry", lambda command: (lambda argv: ran.append(command))):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                cli.run_all(["--config", self.config, *flags])
        return ran, err.getvalue()

    def test_skip_align_without_alignment_skips_captions_with_a_warning(self):
        ran, err = self.run_all("--skip-align")
        self.assertEqual(ran, ["edl", "render", "export", "qc"])
        self.assertIn("captions skipped", err)
        report = json.loads((self.dir / "build" / "run_report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "ok")
        self.assertIn("skipped", report["steps"][0])

    def test_existing_alignment_is_used_for_captions(self):
        (self.dir / "build").mkdir()
        (self.dir / "build" / "alignment.json").write_text("{}", encoding="utf-8")
        ran, err = self.run_all("--skip-align")
        self.assertEqual(ran, ["edl", "render", "captions", "export", "qc"])
        self.assertNotIn("skipped", err)

    def test_default_runs_align_first(self):
        ran, _ = self.run_all()
        self.assertEqual(ran, ["align", "edl", "render", "captions", "export", "qc"])


class MissingWhisperTest(unittest.TestCase):
    def test_message_lists_the_options_and_uses_the_readme_install_command(self):
        with mock.patch.dict(sys.modules, {"whisper": None}):
            with self.assertRaises(SystemExit) as caught:
                align.require_whisper()
        text = str(caught.exception)
        self.assertIn('pip install -e ".[align]"', text)
        self.assertIn("--skip-align", text)
        self.assertIn("alignment.json", text)

    def test_align_checks_whisper_before_converting_audio_or_printing(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "n.wav").write_bytes(b"")
        (tmp / "config.json").write_text(json.dumps({"narration": "n.wav"}), encoding="utf-8")
        out = io.StringIO()
        with mock.patch.dict(sys.modules, {"whisper": None}), mock.patch.object(align, "wav16k") as convert:
            with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
                align.main(["--config", str(tmp / "config.json")])
        convert.assert_not_called()
        self.assertNotIn("transcribing", out.getvalue())


if __name__ == "__main__":
    unittest.main()
