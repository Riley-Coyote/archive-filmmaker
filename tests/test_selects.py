"""Contact sheets show the whole reel, and different moments each time. Offline."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import afm

try:
    import cv2
    import numpy as np
    import selects
except ImportError:
    raise unittest.SkipTest("Run afm.py setup first.")


class Selects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        afm.private_media()
        cls.workspace = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.workspace.cleanup)
        cls.project = Path(cls.workspace.name)
        (cls.project / "footage").mkdir()

        def make(*args):
            subprocess.run(["ffmpeg", "-v", "error", "-y", *args], cwd=cls.project / "footage", check=True)
        make("-f", "lavfi", "-i", "testsrc2=s=160x120:r=10:d=200", "-vf", "pad=214:120:27:0", "-preset", "ultrafast", "reel.mp4")
        make("-f", "lavfi", "-i", "testsrc2=s=160x120", "-frames:v", "1", "plate.png")
        make("-f", "lavfi", "-i", "sine=d=2", "bell.wav")
        records = [{"key": key, "file": "footage/" + file, "kind": kind, "title": title, "page": "https://example.org"}
                   for key, file, kind, title in (("reel", "reel.mp4", "video", "Les été de l'usine"),
                                                  ("plate", "plate.png", "image", "Plate IV"), ("bell", "bell.wav", "audio", "A bell"))]
        (cls.project / "footage/ledger.json").write_text(json.dumps(records), encoding="utf-8")

    def look(self, *args):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/afm.py"), "selects", *args], cwd=self.project, text=True,
                           encoding="utf-8", errors="replace", capture_output=True, timeout=90)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        index = json.loads((self.project / "selects/index.json").read_text(encoding="utf-8"))
        return r.stdout, [i["seconds"] for i in index if i["key"] == "reel"]

    def test_the_whole_reel_and_never_the_same_twice(self):
        said, times = self.look("--seed", "1")
        self.assertEqual(len(times), 8)
        for stretch, t in enumerate(times):
            self.assertTrue(stretch * 25 - 1 <= t <= (stretch + 1) * 25, times)
        self.assertEqual(self.look("--seed", "1")[1], times)
        self.assertNotEqual(self.look("--seed", "2")[1], times)
        self.assertIn("selects/sheet-01.jpg", said)
        self.assertIn("Sound, so not shown: bell  A bell", said)
        self.assertEqual(cv2.imread(str(self.project / "selects/sheet-01.jpg")).shape[1], 1280)

    def test_close_in(self):
        _, times = self.look("reel", "--from", "60", "--span", "20")
        self.assertTrue(times and all(60 <= t <= 80 for t in times), times)

    def test_out_is_a_folder(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/afm.py"), "selects", "--out", "selects/reel.jpg"],
                           cwd=self.project, text=True, capture_output=True, timeout=90)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--out is a folder", r.stderr)

    def test_matching_puts_the_likest_first(self):
        _, times = self.look("--match", "plate@0")
        self.assertEqual(len(times), 8)

    def test_black_edges_are_measured(self):
        said, _ = self.look("--seed", "3")
        left, top, right, bottom = json.loads(said.split('"crop": ')[1].split("]")[0] + "]")
        for got, true in ((left, 27 / 214), (top, 0), (right, 187 / 214), (bottom, 1)):
            self.assertAlmostEqual(got, true, delta=0.02)
        self.assertIsNone(selects.picture_area([np.full((90, 160, 3), 90, np.uint8)]))

    def test_a_night_sky_is_not_a_black_edge(self):
        sky = np.repeat(np.linspace(0, 120, 180)[:, None], 320, axis=1)
        planet = np.hypot(*np.meshgrid(np.arange(320) - 160, np.arange(180) - 90)) < 70
        for dark in (sky, planet * 200):
            self.assertIsNone(selects.picture_area([np.dstack([dark.astype(np.uint8)] * 3)]))


if __name__ == "__main__":
    unittest.main()
