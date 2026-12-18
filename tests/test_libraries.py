"""Offline coverage for a first search with no optional credentials."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import afm_sources as S
import scout
import search


class LibraryTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(S.os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "matches.json"
        self.addCleanup(setattr, S, "_loc_paused", None)
        self.addCleanup(setattr, S, "_loc_next", 0)

    def cli(self, tool, *args, fails=False):
        buf = io.StringIO()
        with patch.object(sys, "argv", ["tool", "train", *args, "--out", str(self.out)]), \
                contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            if fails:
                with self.assertRaises(SystemExit) as ex:
                    tool.main()
                self.assertNotEqual(ex.exception.code, 0)
                buf.write(str(ex.exception))
            else:
                tool.main()
        return buf.getvalue()

    def test_si_checks_media_not_metadata(self):
        good = dict(type="Images", usage={"access": "CC0"}, content="https://example.org/1.jpg")
        media = [dict(good, type="Videos"), dict(good, usage={}), dict(good, content=""), good]
        row = dict(id="1", content=dict(descriptiveNonRepeating=dict(
            metadata_usage={"access": "CC0"}, online_media={"media": media})))
        with patch.object(S, "_get", return_value={"response": {"rows": [row]}}) as req:
            hits = S.search_si("moon")
            self.assertIn("media_usage:CC0", parse_qs(urlsplit(req.call_args.args[0]).query)["q"][0])
            self.assertEqual([h["media"] for h in hits], [good["content"]])
            media.pop()
            self.assertFalse(S.search_si("moon"))

    def test_loc_denial_stops_only_loc(self):
        with patch.object(S, "_get", side_effect=S.SourceError("403 Forbidden for www.loc.gov")) as req, \
                patch.dict(S.SEARCH, nasa=lambda *a, **kw: [S._rec("nasa", 1, "video", "Film", status="pd")]):
            result = self.cli(scout, "station", "--sources", "loc,nasa,dvids")
            self.assertIn("HTTP 403", result)
            self.assertIn("optional", result)
            with self.assertRaises(S.SourceError):
                S.resolve_loc({"page": "https://www.loc.gov/item/1/"})
            self.assertEqual(req.call_count, 1)
            self.assertEqual(json.loads(self.out.read_text())[0]["leads"], ["train", "station"])

    def test_loc_pacing_and_reduced_response(self):
        with patch.object(S, "_get", return_value={"results": []}) as get, \
                patch.object(S.time, "monotonic", return_value=100), patch.object(S.time, "sleep") as wait:
            S.search_loc("test")
            S.search_loc("test2")
            self.assertIn("at=results", get.call_args.args[0])
            self.assertAlmostEqual(wait.call_args.args[0], 3.1)

    def test_unavailable_preserves_shortlist(self):
        self.out.write_text("prior")
        with patch.object(S, "_get", side_effect=S.SourceError("429 Too Many Requests")) as req:
            for cli in (scout, search):
                log = self.cli(cli, "--sources", "loc", fails=True)
                self.assertIn("429", log)
                self.assertEqual(self.out.read_text(), "prior")
            self.assertEqual(req.call_count, 1)

    def test_no_credentials_does_not_call_direct_apis(self):
        with patch.object(S, "_get") as req:
            for cli in (scout, search):
                log = self.cli(cli, "--kind", "image", "--sources", "nypl,dvids", fails=True)
                self.assertIn("optional", log)
                self.assertIn("NYPL_API_TOKEN", log)
            req.assert_not_called()

    def test_av_geeks_marks_are_a_claim_to_check(self):
        mark = "http://creativecommons.org/publicdomain/mark/1.0/"
        geeks = S._ia_rights({"identifier": "FilmA", "licenseurl": mark, "collection": ["avgeeks", "ephemera"]})
        prelinger = S._ia_rights({"identifier": "FilmB", "licenseurl": mark, "collection": ["prelinger"]})
        old = S._ia_rights({"identifier": "FilmC", "collection": ["avgeeks"], "date": "1926"})
        new = S._ia_rights({"identifier": "FilmD", "collection": ["avgeeks"], "date": "1956"})
        self.assertEqual(geeks[0], "pd-claimed")
        self.assertEqual(prelinger[0], "pd")
        self.assertEqual(old[0], "pd-claimed")
        self.assertEqual(new[0], "unclear")

    def test_freesound_fallback_preserves_provider_and_rights(self):
        good = dict(id="1", provider="freesound", license="by", license_version="4.0",
                    foreign_landing_url="https://freesound.org/recording", title="whistle")
        rows = [dict(good, id="other", provider="other"), good, dict(good, id="nc", license="by-nc")]
        with patch.object(S, "_get", return_value={"results": rows}) as req:
            for tool in (search, scout):
                flags = ["--commercial"] if tool == scout else []
                log = self.cli(tool, "--sources", "freesound", "--kind", "audio", *flags)
                self.assertIn("indexed by Openverse", log)
                self.assertIn("source=freesound", req.call_args.args[0])
                hits = json.loads(self.out.read_text())
                self.assertEqual([h["id"] for h in hits], ["1"] if flags else ["1", "nc"])
                self.assertEqual(hits[0]["source"], "openverse")
                self.assertEqual(hits[0]["rights"]["status"], "by")
                self.assertEqual(hits[0]["page"], good["foreign_landing_url"])

    def test_scoped_empty_and_automatic_backup(self):
        def results(name, *args, **kwargs):
            return [S._rec("openverse", 1, "image", "Train", status="cc0")] if name == "openverse" else []
        with patch.object(S, "search", side_effect=results):
            self.cli(scout, "--kind", "image", "--sources", "si", fails=True)
            self.assertEqual(json.loads(self.out.read_text()), [])
            self.cli(scout, "--kind", "image")
            self.assertEqual(json.loads(self.out.read_text())[0]["source"], "openverse")

    def test_generic_search_quietly_skips_unconfigured_sources(self):
        with patch.object(S, "search", return_value=[]) as run:
            log = self.cli(scout, "--kind", "audio", "--sources", "all", fails=True)
            self.assertNotIn("KEY", log)
            self.assertFalse(set(S.NEEDS_KEY) & {call.args[0] for call in run.call_args_list})
