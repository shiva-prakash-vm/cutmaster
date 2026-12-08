import json
import tempfile
import unittest
from pathlib import Path

from cutmaster import edl
from cutmaster.common import load_config


class MissingMediaTest(unittest.TestCase):
    def test_lists_every_missing_file_instead_of_a_probe_error(self):
        folder = Path(tempfile.mkdtemp())
        config = {
            "clips": {
                "a": {"path": "src/a.mp4", "kind": "presenter"},
                "g": {"path": "src/g.mp4", "kind": "animation"},
            },
            "cuts": [{"t": 0, "clip": "a"}, {"t": 2, "clip": "g"}],
            "end": 4,
        }
        (folder / "config.json").write_text(json.dumps(config), encoding="utf-8")
        cfg = load_config(folder / "config.json")
        with self.assertRaises(SystemExit) as caught:
            edl.segments(cfg)
        text = str(caught.exception)
        self.assertIn("missing media (2 files)", text)
        self.assertIn("a.mp4", text)
        self.assertIn("g.mp4", text)


if __name__ == "__main__":
    unittest.main()
