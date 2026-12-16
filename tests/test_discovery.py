"""Offline checks for opt-in archive discovery."""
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
import discovery
import scout
import search


def item(key, title, count=None, **overrides):
    return dict(dict(identifier=key, title=title, downloads=count, collection=["prelinger"],
                     licenseurl="https://creativecommons.org/publicdomain/mark/1.0/"), **overrides)


class DiscoveryTests(unittest.TestCase):
    def run_tool(self, tool, records, *args, env=""):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "test.json"
            log = io.StringIO()
            cmd = ["tool", "hammock", "--sources", "ia", "--kind", "video", "--out", str(out), *args]
            with patch.dict(S.os.environ, {"AFM_OBSCURE": env}), patch.object(sys, "argv", cmd), \
                    patch.object(S, "_get", return_value={"response": {"docs": records}}) as api, \
                    contextlib.redirect_stdout(log):
                tool.main()
            return json.loads(out.read_text()), parse_qs(urlsplit(api.call_args.args[0]).query), log.getvalue()

    def test_opt_in_and_override(self):
        docs = [item("a", "Hammock", 90000), item("b", "Hammock", "19")]
        for tool in (scout, search):
            for flags, env in [((), ""), (("--no-obscure",), "1")]:
                rows, query, output = self.run_tool(tool, docs, *flags, env=env)
                self.assertEqual(rows[0]["id"], "a")
                self.assertNotIn("downloads", query["fl[]"])
                self.assertNotIn("discovery", rows[0]["extra"])
            rows, query, output = self.run_tool(tool, docs, env="1")
            self.assertEqual(rows[0]["id"], "b")
            self.assertIn("19 IA downloads", output)
            self.assertIn("description", query["fl[]"])
            self.assertIn('title:"home movie"', query["q"][0])
            self.assertGreater(int(query["rows"][0]), len(rows))

    def test_description_rights_and_limit(self):
        docs = [item("wrong","Home movie about trains",1), item("copy","Hammock",2,collection=["stream_only"]),
                item("nd","Hammock",1, licenseurl="https://creativecommons.org/licenses/by-nd/4.0/"),
                item("home","Home movie",100,description="01:22 In a hammock",collection=["opensource_movies"],
                     licenseurl="https://creativecommons.org/licenses/by-nc-sa/4.0/"),
                item("regular","Hammock",23000)]
        rows, _, log = self.run_tool(scout, docs, "--obscure", "--limit", "1")
        self.assertEqual(rows[0]["id"], "home")
        self.assertTrue(S.needs_accept(rows[0]["rights"]))
        self.assertIn("match in description",log)
        self.assertNotIn("catalogue_description", rows[0]["extra"])
        rows, _, _ = self.run_tool(scout, docs, "--obscure","--commercial","--limit","1")
        self.assertEqual([r["id"] for r in rows], ["regular"])

    def test_unknown_counts_and_duplicate_ids(self):
        docs = [item("missing","Hammock"), item("wrong","Hammock",-1),
                item("a","Hammock",80),item("a","Hammock",80)]
        rows, _, _ = self.run_tool(search, docs,"--obscure")
        self.assertEqual([r["id"] for r in rows],["a","missing","wrong"])
        self.assertNotIn("downloads",rows[1]["extra"])
        self.assertNotIn("downloads",rows[2]["extra"])

    def test_no_popularity_claim_for_other_libraries(self):
        rec = S._rec("loc","1","video","Hammock outtakes",status="pd")
        plain = S._rec("loc","2","video","Hammock",status="pd")
        with patch.object(S,"search",return_value=[plain,rec]) as call:
            rows = discovery.discover("loc","hammock","video",1)
        self.assertEqual(call.call_args.args[0],"loc")
        self.assertEqual(rows[0]["extra"]["discovery"],["production material"])
