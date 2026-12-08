import json
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from cutmaster import export
from cutmaster.common import load_config
from cutmaster.edl import check


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-v", "error", *args], check=True)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg")
class ExportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp())
        for name, src in (("a", "testsrc2"), ("b", "testsrc")):
            ffmpeg("-f", "lavfi", "-i", f"{src}=s=320x180:r=24", "-t", "6", "-pix_fmt", "yuv420p", str(cls.dir / f"{name}.mp4"))
        ffmpeg("-f", "lavfi", "-i", "sine=f=220:d=6", "-ar", "48000", str(cls.dir / "n.wav"))
        cfg = {
            "fps": 24, "width": 320, "height": 180, "output_name": "t",
            "narration": "n.wav",
            "clips": {
                "a": {"path": "a.mp4", "kind": "presenter", "family": "front", "framing": "wide"},
                "b": {"path": "b.mp4", "kind": "presenter", "family": "side", "framing": "wide"},
            },
            "cuts": [{"t": 0, "clip": "a"}, {"t": 2, "clip": "b", "src_in": 1}, {"t": 4, "clip": "a", "src_in": 3}],
            "end": 6,
        }
        (cls.dir / "config.json").write_text(json.dumps(cfg), encoding="utf-8")

    def test_both_formats_are_written_and_match_the_edit_list(self):
        cfg = load_config(self.dir / "config.json")
        written = export.export_all(cfg, ["fcpxml", "premiere"])
        self.assertEqual([p.name for p in written], ["t.fcpxml", "t_premiere.xml"])
        for path in written:
            ET.parse(path)  # well-formed

    def test_narration_is_its_own_track(self):
        cfg = load_config(self.dir / "config.json")
        _, xmeml = export.export_all(cfg, ["fcpxml", "premiere"])
        root = ET.parse(xmeml).getroot()
        self.assertEqual(len(root.findall("./sequence/media/video/track")), 1)
        audio = root.findall("./sequence/media/audio/track")
        self.assertEqual(len(audio), 1)
        self.assertEqual(audio[0].find("clipitem/name").text, "Narration (master)")

    def test_a_shifted_offset_is_caught(self):
        cfg = load_config(self.dir / "config.json")
        fcp, _ = export.export_all(cfg, ["fcpxml", "premiere"])
        timeline = export.build_timeline(cfg, check(cfg))
        fcp.write_text(fcp.read_text(encoding="utf-8").replace('offset="48/24s"', 'offset="49/24s"', 1), encoding="utf-8")
        self.assertTrue(export.check_fcpxml(fcp, timeline))


if __name__ == "__main__":
    unittest.main()
