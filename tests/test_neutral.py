"""The tools add nothing the filmmaker didn't ask for, and don't stand in the way of what they did.

Offline. Run after setup with python3 -m unittest discover -s tests."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import afm
import afm_sources
import search

try:
    import numpy as np
    import cut
    import fonts
except ImportError:
    raise unittest.SkipTest("Run afm.py setup first.")

W, H = 320, 180
RED = (191, 80, 63)


class Film(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        afm.private_media()

    def setUp(self):
        workspace = tempfile.TemporaryDirectory(prefix="Someone's film ")
        self.addCleanup(workspace.cleanup)
        self.project = Path(workspace.name)
        self.ffmpeg("-f", "lavfi", "-i", "color=c=0x{:02X}{:02X}{:02X}:s={}x{}:r=24:d=2".format(*RED, W, H),
                    "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-crf", "4",
                    "-colorspace", "bt709", "red.mp4")
        self.ffmpeg("-f", "lavfi", "-i", f"testsrc2=s={W}x{H}:d=1", "-frames:v", "1", "photo.png")
        self.cut = {"title": "Plain", "fps": 24, "formats": {"wide": [W, H]},
                    "sources": {"red": {"file": "red.mp4", "made": "a flat colour"},
                                "photo": {"file": "photo.png", "made": "a test card"}},
                    "shots": [{"src": "red", "dur": 1}, {"src": "photo", "dur": 2}]}

    def ffmpeg(self, *args):
        subprocess.run(["ffmpeg", "-v", "error", "-y", *args], cwd=self.project, check=True)

    def tool(self, *args, success=True):
        (self.project / "cut.json").write_text(json.dumps(self.cut), encoding="utf-8")
        r = subprocess.run([sys.executable, str(ROOT / "scripts/afm.py"), *args], cwd=self.project, text=True,
                           encoding="utf-8", errors="replace", capture_output=True, timeout=90)
        self.assertEqual(r.returncode == 0, success, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def frame(self, path, at):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(at), "-i", path, "-frames:v", "1", "-f", "rawvideo",
                              "-pix_fmt", "rgb24", "-"], cwd=self.project, capture_output=True, check=True).stdout
        return np.frombuffer(raw, np.uint8).reshape(H, W, 3).astype(float)

    def render(self):
        self.tool("cut", "render", "cut.json")
        return "picture_wide.mp4"

    def test_nothing_is_added(self):
        film = self.render()
        red = self.frame(film, 0.5)
        np.testing.assert_allclose(red.mean((0, 1)), RED, atol=4)
        self.assertLess(red.std((0, 1)).max(), 0.5, "grain or dark corners that nobody asked for")
        self.assertLess(np.abs(self.frame(film, 1.1) - self.frame(film, 2.9)).mean(), 0.5,
                        "a still that moves by itself")
        stored = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=color_space", "-of", "csv=p=0", film],
                                cwd=self.project, capture_output=True, text=True).stdout
        self.assertIn("bt709", stored)

    def test_levels_reach_black_and_white(self):
        self.cut["shots"] = [{"src": "photo", "dur": 1, "levels": "auto"}]
        photo = self.frame(self.render(), 0.5)
        self.assertLess(photo.min(), 3)
        self.assertGreater(photo.max(), 252)

    def test_the_older_look_on_request(self):
        self.cut["look"] = dict(cut.BEFORE_BETA_6)
        film = self.render()
        red = self.frame(film, 0.5).mean(2)
        self.assertGreater(red[80:100, 150:170].std(), 1)
        self.assertGreater(red[80:100, 150:170].mean() - red[:12, :12].mean(), 8)
        self.assertGreater(np.abs(self.frame(film, 1.1) - self.frame(film, 2.9)).mean(), 2)

    def test_black_edges_can_be_left_out(self):
        self.ffmpeg("-i", "red.mp4", "-vf", f"scale={W // 2}:{H},setsar=1,pad={W}:{H}:{W // 4}:0", "-crf", "4", "barred.mp4")
        self.cut["sources"]["red"]["file"] = "barred.mp4"
        self.cut["shots"] = [{"src": "red", "dur": 1}]
        self.assertLess(self.frame(self.render(), 0.5)[:, :W // 4 - 4].max(), 12)
        self.cut["sources"]["red"]["crop"] = [0.25, 0, 0.75, 1]
        np.testing.assert_allclose(self.frame(self.render(), 0.5)[:, 2:-2].min((0, 1)), RED, atol=6)
        self.cut["sources"]["red"]["crop"] = [0.75, 0, 0.25, 1]
        self.assertIn("crop is [left, top, right, bottom]", self.tool("cut", "plan", "cut.json", success=False))

    def test_words_off_the_screen_are_mentioned(self):
        words = {"say": "a line far too long to fit across a small screen", "size": 0.12, "dur": 1}
        self.cut["formats"]["square"] = [H, H]
        self.cut["shots"] = [{"src": "red", "dur": 1, "text": [words]}]
        said = self.tool("cut", "plan", "cut.json")
        self.assertIn("runs off the wide screen", said)
        self.assertIn("runs off the square screen", said)
        words["say"] = "short"
        self.assertNotIn("runs off", self.tool("cut", "plan", "cut.json"))
        words["pos"] = "middle"
        self.assertIn("Text pos is", self.tool("cut", "plan", "cut.json", success=False))

    def test_a_sound_can_stop_on_a_shot(self):
        self.ffmpeg("-f", "lavfi", "-i", "sine=f=300:d=8", "tone.wav")
        self.cut["sources"]["tone"] = {"file": "tone.wav", "made": "a test tone"}
        self.cut["shots"] = [{"name": "one", "src": "red", "dur": 1}, {"name": "two", "src": "photo", "dur": 1.5}]
        clip = {"src": "tone", "in": 0, "at": {"shot": "one", "offset": 0.5}, "until": {"shot": "two", "offset": 0.5}}
        self.cut["sound"] = {"clips": [clip]}
        self.assertIn("0–1.00 @ 0.50–1.50s", self.tool("sound", "cut.json"))
        self.cut["shots"][0]["dur"] = 2
        self.assertIn("0–2.00 @ 0.50–2.50s", self.tool("sound", "cut.json"))
        self.assertIn("Ready for review", self.tool("make", "cut.json", "--preview"))
        clip["until"] = 0.25
        self.assertIn("ends before it begins", self.tool("make", "cut.json", "--preview", success=False))
        del clip["until"]
        self.assertIn('needs "dur" or "until"', self.tool("make", "cut.json", "--preview", success=False))

    def test_silence_is_measured_from_end_to_end(self):
        self.ffmpeg("-f", "lavfi", "-i", f"color=red:s={W}x{H}:d=4", "-f", "lavfi", "-i", "sine=f=300:d=4",
                    "-af", "volume=0:enable='between(t,1,2)+gte(t,3)'", "-c:a", "pcm_s16le", "quiet.mov")
        said = self.tool("check", "film", "quiet.mov")
        self.assertRegex(said, r"silence 1\.0\d–2\.0\d")
        self.assertRegex(said, r"silence 3\.0\d–4\.0\d")

    def test_black_said_either_way(self):
        self.cut["shots"] = [{"black": 1.5}, {"black": True, "dur": 2}]
        self.assertIn("2 shots, 3.50s", self.tool("cut", "plan", "cut.json"))

    def test_a_record_that_outlives_the_defaults(self):
        self.cut["shots"][0]["text"] = [{"say": "hello", "font": "words.otf"}]
        (self.project / "words.otf").write_bytes((ROOT / "assets/fonts/Inter-Light.otf").read_bytes())
        self.tool("make", "--silent", "--preview")
        saved = json.loads((self.project / "exports/cut-wide-preview-01/timeline.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["look"], cut.PLAIN)
        self.assertEqual(saved["made_with"], cut.VERSION)
        self.assertEqual(saved["shots"], self.cut["shots"])

    def test_films_begun_before_beta_6_are_told(self):
        self.assertNotIn("To match them", self.tool("cut", "plan", "cut.json"))
        older = self.project / "exports/cut-wide-master-01"
        older.mkdir(parents=True)
        (older / "timeline.json").write_text(json.dumps(self.cut), encoding="utf-8")
        said = self.tool("cut", "plan", "cut.json")
        self.assertIn(json.dumps(cut.BEFORE_BETA_6)[1:-1], said)
        self.cut["look"] = dict(cut.BEFORE_BETA_6)
        self.assertNotIn("To match them", self.tool("cut", "plan", "cut.json"))

    def test_a_new_font_file_redraws_its_words(self):
        self.cut["shots"] = [{"src": "red", "dur": 1, "text": [{"say": "hello", "font": "words.otf"}]}]
        words = self.project / "words.otf"
        words.write_bytes((ROOT / "assets/fonts/Inter-Light.otf").read_bytes())
        self.tool("make", "--silent", "--preview")
        self.assertIn("Reusing shot 1", self.tool("make", "--silent", "--preview"))
        words.write_bytes((ROOT / "assets/fonts/Inter-SemiBold.otf").read_bytes())
        self.assertIn("Rendering 1/1", self.tool("make", "--silent", "--preview"))

    def ledger(self, *records):
        folder = self.project / "footage"
        folder.mkdir(exist_ok=True)
        (folder / "ledger.json").write_text(json.dumps([
            {"key": key, "file": "red.mp4", "library": "Fixture", "title": title, "credit": "A. Maker", "source": "fixture",
             "page": "https://example.org/" + key, "kind": "video",
             "rights": {"status": status, "licence": licence, "basis": "test only"}}
            for key, title, status, licence in records]), encoding="utf-8")

    def test_a_shot_built_by_hand_keeps_its_credits(self):
        self.ledger(("one", "Pier at Noon", "by", "CC BY 4.0"), ("two", "Harbour Bells", "nc", "CC BY-NC 4.0"))
        self.cut["sources"]["red"] = {"file": "red.mp4", "made": "two films side by side", "uses": ["one", "two"]}
        said = self.tool("check", "rights", "cut.json")
        self.assertIn("red uses one", said)
        self.assertIn("2 item(s) need credit", said)
        credits = self.tool("check", "credits", "cut.json")
        self.assertIn("“Pier at Noon”", credits)
        self.assertIn("“Harbour Bells”", credits)
        self.assertIn("two films side by side (Pier at Noon, Harbour Bells)", credits)
        self.cut["commercial"] = True
        self.assertIn("non-commercial", self.tool("check", "rights", "cut.json", success=False))
        self.cut["sources"]["red"]["uses"] = ["one", "three"]
        self.assertIn('"uses" names three', self.tool("check", "rights", "cut.json", success=False))

    def test_a_drawn_title_can_stay_off_the_credits(self):
        self.cut["sources"]["photo"]["credit"] = ""
        credits = self.tool("check", "credits", "cut.json")
        card = credits.split("```")[1]
        self.assertIn("a flat colour", card)
        self.assertNotIn("a test card", card)
        self.assertIn("a test card", credits)

    def test_thanks_go_to_the_people_and_the_site_they_chose(self):
        self.ledger(("ring", "Telephone", "pd-claimed", "CC0 1.0"))
        path = self.project / "footage/ledger.json"
        record = json.loads(path.read_text(encoding="utf-8"))[0]
        record.update(source="openverse", library="Openverse", credit="owstu; freesound")
        record["rights"]["basis"] = "Openverse (freesound): cc0 1.0"
        path.write_text(json.dumps([record]), encoding="utf-8")
        self.cut["sources"]["red"] = {"key": "ring"}
        credits = self.tool("check", "credits", "cut.json")
        self.assertIn("— owstu. Freesound, found through Openverse: https://example.org/ring (CC0)", credits)
        self.assertIn("from Freesound", credits.split("```")[1])

    def test_a_cut_list_away_from_its_ledger_says_so(self):
        self.cut["sources"]["red"] = {"key": "one"}
        self.assertIn("No ledger at", self.tool("cut", "plan", "cut.json", success=False))
        self.ledger(("two", "Harbour Bells", "by", "CC BY 4.0"))
        self.assertIn("key one is not in", self.tool("cut", "plan", "cut.json", success=False))

    def test_one_credit_for_one_item(self):
        self.ledger(("one", "Pier at Noon", "by", "CC BY 4.0"))
        self.cut["sources"] = {"red": {"key": "one"}, "photo": {"file": "photo.png", "made": "a tinted frame", "uses": ["one"]}}
        self.assertEqual(self.tool("check", "credits", "cut.json").count("“Pier at Noon”"), 1)


class Framing(unittest.TestCase):
    """The whole picture can be shown, and a move in or out of it is smooth."""
    picture = np.full((300, 400, 3), 200, np.uint8)      # an old 4:3 frame

    def shown(self, picture, box, size=(640, 360)):
        return cut.place(picture, *size, cut.framing(box, picture.shape[1], picture.shape[0], size[0] / size[1]))

    def test_whole_shows_every_edge(self):
        wide = self.shown(self.picture, "whole")
        lit = np.flatnonzero(wide[180, :, 0] > 100)
        self.assertAlmostEqual(lit[0], 80, delta=1)
        self.assertAlmostEqual(lit[-1], 559, delta=1)
        self.assertEqual(wide[:, :78].max(), 0)
        self.assertEqual(wide[[0, -1], 320].min(), 200)
        tall = self.shown(self.picture, "whole", (360, 640))
        self.assertEqual(np.flatnonzero(tall[:, 180, 0] > 100).size, 270)
        same = self.shown(np.full((180, 320, 3), 200, np.uint8), "whole")
        self.assertEqual(same.min(), 200)

    def test_filling_the_screen_is_still_the_default(self):
        self.assertEqual(self.shown(self.picture, [0.5, 0.5, 1]).min(), 200)

    def test_pulling_back_never_jumps(self):
        picture = np.zeros((300, 400, 3), np.uint8)
        picture[140:160, 300:320] = 255
        middle = []
        for zoom in np.linspace(1.6, 0.5, 120):
            mark = self.shown(picture, [0.8, 0.5, zoom])[:, :, 0]
            middle.append(np.flatnonzero(mark.max(0) > 120).mean())
        self.assertLess(np.abs(np.diff(middle)).max(), 6)

    def test_fine_lines_do_not_shimmer(self):
        y, x = np.mgrid[0:1800, 0:2400].astype(np.float32)
        lines = np.where(np.sin(np.hypot(x - 1200, y - 900) * 2 * np.pi / 5) > 0, 235, 30).astype(np.uint8)
        lines = np.repeat(lines[:, :, None], 3, 2)
        a, b = self.shown(lines, [0.5, 0.5, 1]), self.shown(lines, [0.5, 0.5, 1.004])
        self.assertLess(np.abs(a.astype(int) - b).mean(), 45)


class Type(unittest.TestCase):
    """Words can be set in any typeface, and a missing one is never quietly swapped for another."""
    faces = [("Old Style", "Roman", "a", 0, None), ("Old Style", "Demi Bold", "b", 0, None), ("Old Style", "Italic", "c", 0, None)]

    def setUp(self):
        fonts.resolve.cache_clear()
        self.addCleanup(fonts.resolve.cache_clear)

    def test_by_name(self):
        with mock.patch.object(fonts, "installed", return_value=self.faces):
            self.assertEqual(fonts.resolve("old style", None, ".")[1], "Roman")
            self.assertEqual(fonts.resolve("Old Style", "SemiBold", ".")[1], "Demi Bold")
            self.assertEqual(fonts.resolve("Old Style Italic", None, ".")[1], "Italic")
            with self.assertRaisesRegex(SystemExit, "Close: Old Style"):
                fonts.resolve("Old Stile", None, ".")
            with self.assertRaisesRegex(SystemExit, "It has: Roman, Demi Bold, Italic"):
                fonts.resolve("Old Style", "Black", ".")

    def test_inter_when_nothing_is_said(self):
        with mock.patch.object(fonts, "installed", side_effect=AssertionError("no need to search")):
            self.assertEqual(fonts.resolve(None, None, ".")[:2], ("Inter", "Regular"))

    def test_by_file(self):
        self.assertEqual(fonts.resolve("Inter-Light.otf", None, fonts.BUNDLED)[1], "Light")
        with self.assertRaisesRegex(SystemExit, "No font file"):
            fonts.resolve("missing.ttf", None, fonts.BUNDLED)

    def test_letters_that_would_come_out_wrong(self):
        inter = fonts.resolve(None, None, ".")
        fonts.check(inter, "“Где?” — café,\nnº 5 → £3")
        with self.assertRaisesRegex(SystemExit, "has no 日本"):
            fonts.check(inter, "日本 1958")
        with mock.patch.object(fonts.features, "check", return_value=False), \
                mock.patch.object(fonts, "load", return_value=mock.Mock(getmask=lambda c: c.encode("utf-16"))):
            with self.assertRaisesRegex(SystemExit, "right to left"):
                fonts.check(inter, "שלום")

    def test_where_the_words_sit(self):
        def edges(**item):
            words = dict({"say": "Hello\nthere everyone", "fade": 0, "pos": [0.5, 0.5], "size": 0.06}, **item)
            drawn = cut.draw_text(np.zeros((360, 640, 3), np.uint8), 0.1, [words], {})
            columns = np.flatnonzero(drawn.max((0, 2)) > 60)
            return columns[0], columns[-1]
        left, right = edges()
        self.assertAlmostEqual((left + right) / 2, 320, delta=3)
        self.assertAlmostEqual(edges(align="left")[0], 320, delta=4)
        self.assertAlmostEqual(edges(align="right")[1], 320, delta=4)
        self.assertAlmostEqual(edges(align="left", pos="lower")[0], 0.07 * 640, delta=4)

    def test_tight_lines_are_not_clipped(self):
        face = fonts.resolve(None, None, ".")
        mask, _ = cut.text_mask("gypsy\ngypsy", 80, face, 0.0, 0.5, "center")
        self.assertEqual(mask[[0, -1]].max(), 0)
        self.assertEqual(mask[:, [0, -1]].max(), 0)


class Launcher(unittest.TestCase):
    def test_search_uses_the_private_python(self):
        with mock.patch.object(afm, "run") as run, mock.patch.object(afm, "runtime", return_value="private python"), \
                mock.patch.object(sys, "argv", ["afm.py", "scout", "a pier"]), mock.patch.dict("os.environ"):
            afm.main()
        self.assertEqual(run.call_args[0][0][0], "private python")

    def test_no_big_download_unless_asked(self):
        with tempfile.TemporaryDirectory() as empty, mock.patch.object(afm_sources, "CACHE", Path(empty)), mock.patch("builtins.print"):
            self.assertEqual(afm_sources.available_sources(["met", "nga"], "image"), ["met"])
            self.assertEqual(afm_sources.available_sources(["met", "nga"], "image", explicit=True), ["met", "nga"])

    def test_an_old_python_is_named_as_the_reason(self):
        with mock.patch("builtins.print") as said:
            search.report_error("svs", "SourceError: URLError: [SSL: TLSV1_ALERT_PROTOCOL_VERSION]")
        self.assertIn("newer Python", said.call_args[0][0])

    def test_one_version_everywhere(self):
        self.assertEqual(afm.VERSION, cut.VERSION)
        self.assertIn(f'version: "{afm.VERSION}"', (ROOT / "SKILL.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
