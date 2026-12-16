"""Offline checks for the release. Run after setup with python3 -m unittest discover -s tests."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import afm
import cleanup


class FilmExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        afm.private_media()

    def setUp(self):
        workspace = tempfile.TemporaryDirectory(prefix="Editor's preview ")
        self.addCleanup(workspace.cleanup)
        self.project = Path(workspace.name)
        self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=24:duration=4",
                     "-f", "lavfi", "-i", "sine=frequency=440:duration=4", "-c:v", "libx264", "-c:a", "aac", "input.mp4")
        self.cut = {
            "title": "Offline test", "fps": 24, "formats": {"wide": [320, 180]},
            "sources": {"pattern": {"file": "input.mp4", "made": "FFmpeg test pattern and tone"}},
            "shots": [{"src": "pattern", "dur": 2, "dissolve": 0.5},
                      {"src": "pattern", "in": 2, "dur": 2}],
            "sound": {"clips": [{"src": "pattern", "in": 0, "dur": 3.5, "at": 0}]}
        }

    def command(self, *args, success=True):
        result = subprocess.run(args, cwd=self.project, text=True, encoding="utf-8",
                                errors="replace", capture_output=True, timeout=90)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def tool(self, *args, **kwargs):
        return self.command(sys.executable, str(ROOT / "scripts/afm.py"), *args, **kwargs)

    def preview(self, *args, **kwargs):
        (self.project / "cut.json").write_text(json.dumps(self.cut), encoding="utf-8")
        return self.tool("make", "--preview", *args, **kwargs)

    def test_versions_and_dissolve(self):
        self.preview()
        first = self.project / "exports/cut-wide-preview-01"
        film = first / "film.mp4"
        original = film.read_bytes()
        streams = json.loads(self.command("ffprobe", "-v", "error", "-show_streams", "-of", "json", str(film)))["streams"]
        self.assertEqual([s["codec_type"] for s in streams], ["video", "audio"])
        self.assertEqual(int(streams[0]["nb_frames"]), 84)
        self.assertAlmostEqual(float(streams[1]["duration"]), 3.5, delta=0.05)
        self.assertIn("FFmpeg test pattern", (first / "CREDITS.md").read_text(encoding="utf-8"))
        self.assertEqual(self.preview().count("Reusing shot"), 2)
        self.cut["shots"][1]["grade"] = "silver"
        self.assertEqual(self.preview().count("Rendering "), 2)
        self.assertTrue((first.parent / "cut-wide-preview-03/film.mp4").is_file())
        self.assertEqual(film.read_bytes(), original)

    def test_cleanup_after_master(self):
        source = (self.project / "input.mp4").read_bytes()
        self.preview()
        first = self.project / "exports/cut-wide-preview-01/film.mp4"
        original = first.read_bytes()
        cache = cleanup.cache_dir(self.project)
        self.assertIn("Would remove 2", self.tool("cleanup"))
        with cleanup.locked(cache):
            self.assertIn("Cannot lock", self.tool("cleanup", "--apply", success=False))
        self.tool("make", "--keep-cache")
        self.assertIn("Would remove 4", self.tool("cleanup"))
        master = self.project / "exports/cut-wide-master-01/film.mp4"
        preserved = master.read_bytes()
        self.tool("make", "--silent", success=False)
        self.assertIn("Would remove 4", self.tool("cleanup"))
        log = self.tool("make")
        self.assertEqual(log.count("Reusing shot"), 2)
        self.assertIn("Removed 4 cached shots", log)
        self.assertEqual(list(cache.iterdir()), [])
        self.assertEqual(self.preview().count("Rendering "), 2)
        self.assertIn("Removed 2", self.tool("cleanup", "--apply"))
        self.assertEqual(list(cache.iterdir()), [])
        self.assertEqual(first.read_bytes(), original)
        self.assertEqual(master.read_bytes(), preserved)
        self.assertEqual((self.project / "input.mp4").read_bytes(), source)
        self.assertEqual(json.loads((self.project / "cut.json").read_text()), self.cut)

    def test_modified_cache_does_not_block_rebuild(self):
        self.preview()
        cache = cleanup.cache_dir(self.project)
        shot = next(cache.glob("*.mp4"))
        shot.write_bytes(b"preserve this edit")
        result = self.preview()
        self.assertEqual(result.count("Reusing shot"), 1)
        self.assertIn("Leaving an unverified cache entry untouched", result)
        self.tool("cleanup", "--apply")
        self.assertEqual(shot.read_bytes(), b"preserve this edit")

    def test_short_audio_preserves_existing_export(self):
        self.command("ffmpeg", "-v", "error", "-i", "input.mp4", "-t", "1", "short.wav")
        existing = self.project / "existing.mp4"
        existing.write_bytes(b"previous cut")
        result = self.tool("deliver", "--picture", "input.mp4", "--sound", "short.wav",
                           "--out", "existing.mp4", success=False)
        self.assertIn("Remix", result)
        self.assertEqual(existing.read_bytes(), b"previous cut")

    def test_provenance_before_render(self):
        del self.cut["sources"]["pattern"]["made"]
        self.assertIn("not in the ledger", self.preview(success=False))
        self.cut["sources"]["pattern"] = {"key": "fixture"}
        ledger = self.project / "footage/ledger.json"
        ledger.parent.mkdir()
        record = {"key": "fixture", "file": "input.mp4", "library": "Fixture", "title": "Test",
                  "rights": {"status": "nc", "basis": "test only"}, "sha256": "0" * 64}
        ledger.write_text(json.dumps([record]), encoding="utf-8")
        self.assertIn("differs", self.preview(success=False))
        record["sha256"] = hashlib.sha256((self.project / "input.mp4").read_bytes()).hexdigest()
        ledger.write_text(json.dumps([record]), encoding="utf-8")
        self.cut["commercial"] = True
        self.assertIn("non-commercial", self.preview(success=False))
        self.assertFalse((self.project / "exports").exists())


if __name__ == "__main__":
    unittest.main()
