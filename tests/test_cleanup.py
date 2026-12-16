"""Offline safety checks for project-local shot cleanup."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import cleanup


class CacheTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name).resolve()
        self.cache = cleanup.cache_dir(self.project)
        self.cache.mkdir(parents=True)

    def shot(self, letter, tracked=True):
        file = self.cache / (letter * 64 + ".mp4")
        file.write_bytes(b"test")
        if tracked:
            cleanup.record(file)
        return file

    def test_dry_run_and_selective_removal(self):
        good = self.shot("a")
        changed = self.shot("b")
        changed.write_bytes(b"edit")
        legacy = self.shot("c", tracked=False)
        stray = self.cache / "film.mp4"
        stray.write_bytes(b"final")
        cleanup.record(stray)
        self.assertEqual(cleanup.clean(self.cache), (1, 4))
        self.assertTrue(good.exists())
        with cleanup.locked(self.cache):
            self.assertEqual(cleanup.clean(self.cache, apply=True), (1, 4))
            self.assertEqual(cleanup.clean(self.cache, apply=True), (0, 0))
        self.assertFalse(good.exists())
        self.assertFalse(good.with_suffix(".sha256").exists())
        self.assertEqual(changed.read_bytes(), b"edit")
        self.assertEqual(stray.read_bytes(), b"final")
        self.assertTrue(legacy.exists())

    def test_skip_links_and_refuse_redirected_cache(self):
        target = self.project / "source.mp4"
        target.write_bytes(b"test")
        linked = self.shot("a")
        linked.unlink()
        try:
            linked.symlink_to(target)
        except OSError:
            self.skipTest("No symlink support")
        hard = self.shot("b")
        hard.unlink()
        os.link(target, hard)
        self.assertEqual(cleanup.clean(self.cache, apply=True), (0, 0))
        self.assertTrue(linked.is_symlink())
        self.assertEqual(target.read_bytes(), b"test")
        self.cache.rename(self.project / "elsewhere")
        self.cache.symlink_to(self.project / "elsewhere", target_is_directory=True)
        with self.assertRaises(ValueError):
            cleanup.cache_dir(self.project)
