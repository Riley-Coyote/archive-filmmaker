"""A film's own title cards can be read, and `check rights` says when nobody has. Offline."""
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
except ImportError:
    raise unittest.SkipTest("Run afm.py setup first.")


class Titles(unittest.TestCase):
    def setUp(self):
        afm.private_media()
        workspace = tempfile.TemporaryDirectory(prefix="Someone's film ")
        self.addCleanup(workspace.cleanup)
        self.project = Path(workspace.name)
        (self.project / "footage").mkdir()
        # red for the first five seconds, blue for the last five
        self.ffmpeg("-f", "lavfi", "-i", "color=gray:s=160x120:r=5:d=200", "-vf",
                    "drawbox=c=red:t=fill:enable='lt(t,5)',drawbox=c=blue:t=fill:enable='gte(t,195)'", "reel.mp4")
        self.ledger(status="pd-claimed", basis="an uploader says so")

    def ffmpeg(self, *args):
        subprocess.run(["ffmpeg", "-v", "error", "-y", *args], cwd=self.project / "footage", check=True)

    def ledger(self, **rights):
        record = {"key": "ia-reel", "file": "footage/reel.mp4", "kind": "video", "library": "Internet Archive", "source": "ia",
                  "title": "Reel", "page": "https://example.org", "rights": rights, "accepted_claim": True}
        (self.project / "footage/ledger.json").write_text(json.dumps([record]), encoding="utf-8")

    def check(self, *args, success=True):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/afm.py"), "check", *args], cwd=self.project, text=True,
                           encoding="utf-8", errors="replace", capture_output=True, timeout=90)
        self.assertEqual(r.returncode == 0, success, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def colour(self, sheet, across, down):
        """Which of blue, green and red is strongest in the middle of one picture, or None for grey."""
        image = cv2.imread(str(self.project / "titles" / sheet))
        self.assertEqual(image.shape[1], 3 * 512)
        b, g, r = (int(v) for v in image[down * 384 + 192, across * 512 + 256])
        return "red" if r > g + 60 else "blue" if b > g + 60 else None

    def test_the_opening_and_the_end(self):
        said = self.check("titles", "ia-reel")
        self.assertEqual(len(list((self.project / "titles").iterdir())), 15)
        self.assertIn("ia-reel-10.jpg  opening, 108–119 s", said)
        self.assertIn("ia-reel-11.jpg  end, 140–151 s", said)
        self.assertEqual([self.colour("ia-reel-01.jpg", *at) for at in ((0, 0), (1, 1), (2, 1))], ["red", "red", None])
        self.assertEqual([self.colour("ia-reel-15.jpg", *at) for at in ((0, 2), (1, 2), (2, 3))], [None, "blue", "blue"])

    def test_a_short_film_is_shown_once(self):
        self.ffmpeg("-i", "reel.mp4", "-t", "14", "short.mp4")
        said = self.check("titles", "footage/short.mp4")
        self.assertIn("short-02.jpg  opening, 12–13 s", said)
        self.assertNotIn("  end", said)

    def test_what_has_no_titles(self):
        self.ffmpeg("-i", "reel.mp4", "-frames:v", "1", "plate.png")
        self.assertIn("isn't a film", self.check("titles", "footage/plate.png", success=False))
        self.assertIn("neither a film here nor a key", self.check("titles", "ia-other", success=False))

    def test_a_reminder_and_never_a_failure(self):
        (self.project / "cut.json").write_text(json.dumps(
            {"sources": {"reel": {"key": "ia-reel"}}, "shots": [{"src": "reel", "dur": 1}]}), encoding="utf-8")
        reminder = "no title sheets yet for ia-reel"
        self.assertIn(reminder, self.check("rights", "cut.json"))
        self.ledger(status="pd", basis="IA licenseurl: publicdomain/mark; collections: avgeeks, ephemera")
        self.assertIn(reminder, self.check("rights", "cut.json"))
        self.ledger(status="pd", basis="US National Archives upload")
        self.assertNotIn(reminder, self.check("rights", "cut.json"))
        self.ledger(status="pd-claimed", basis="an uploader says so")
        self.check("titles", "ia-reel")
        self.assertNotIn(reminder, self.check("rights", "cut.json"))


if __name__ == "__main__":
    unittest.main()
