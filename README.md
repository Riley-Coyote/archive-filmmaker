# Archive filmmaker

A skill for Claude that makes real films from open archives. Claude searches seventeen libraries for public-domain and openly licensed footage, photographs and sound, checks the rights on every item, then cuts, grades and scores the film with ffmpeg and writes its credits. Nothing is generated.

![Eight frames from a reel cut with the skill: tape reels, a drawn neuron, an egg cell dividing, a root growing, a snowflake, a crystal face, a radiolarian, a raft of bubbles](docs/reel.jpg)

<sub>Frames from a reel cut with this skill. Footage credits are at the end.</sub>

## Install

### In Claude (web or desktop)

1. Download **[archive-filmmaker.zip](https://github.com/Riley-Coyote/archive-filmmaker/releases/latest/download/archive-filmmaker.zip)**.
2. Open **Plugins** in the sidebar, choose **Add → Upload plugin** and pick the zip. In the older layout it's **Customize → Skills → + → Upload a skill**.
3. In **Settings → Capabilities**, keep code execution on and turn on network egress, so Claude can reach the libraries. On Team and Enterprise plans an owner controls this.

### In Claude Code

```sh
git clone https://github.com/Riley-Coyote/archive-filmmaker ~/.claude/skills/archive-filmmaker
pip install numpy opencv-python-headless pillow
```

It needs Python 3.9 or later and ffmpeg built with libx264. `faster-whisper` is optional, for transcribing old narration.

## Use it

Ask for a film. Claude usually reaches for the skill on its own when a request calls for archive footage:

- "Make a 60-second film about memory from public-domain archive footage, wide for X."
- "Cut a 20-second vertical teaser from 1950s science films, using the narrator's own words."
- "Find time-lapse footage of seeds growing, check the rights, and show me contact sheets before you cut anything."

## How it works

1. **Brief.** Starts from what people should feel at the end, then writes the beats, the length and the formats: wide, square or vertical.
2. **Source.** Searches the libraries in several phrasings, fetches only what it's allowed to cut, and makes contact sheets to choose from.
3. **Cut.** Writes a cut list of shots, framing, speed, grade and text, checks it as full-size stills, then renders each format.
4. **Sound.** Builds the track from the archive's own sound: old narration, machines, held notes from 78 rpm records, mastered to a loudness target.
5. **Deliver.** Checks loudness, frames and rights, then writes the end credits and the caption for the post.

`SKILL.md` is the guide Claude follows. The scripts in `scripts/` do the mechanical work around ffmpeg: `search.py` and `fetch.py` (sourcing), `look.py` and `listen.py` (contact sheets, scene cuts, transcripts, held notes), `cut.py` (the picture), `sound.py` (the mix), `deliver.py` and `check.py` (delivery, rights, credits). `references/` holds the cut-list format, craft notes, platform formats, the rights table and each library's API details.

## Rights

| In the results | What the skill does |
|---|---|
| Public domain, CC0 | Free to cut. |
| CC BY | Credited on the end card. |
| CC BY-SA | Credited, and the film carries the same licence. |
| CC BY-NC | Credited. Fine for art films, never for ads or paid work. |
| Claimed public domain (`PD?`) | An uploader's word, not the library's. Fetched only after Claude has looked at the item and judged it. |
| No derivatives, all rights reserved | Never fetched. |

Every download is logged in `footage/ledger.json` with its library, page, file URL, rights statement, licence, retrieval time and checksum. `check.py rights` must pass before a film is posted, and `check.py credits` writes the end credits. Rights cover copyright only: read `references/rights.md` before using footage in promotion.

## Libraries

Wikimedia Commons, Europeana, Internet Archive, Library of Congress, Smithsonian, Rijksmuseum, The Met, New York Public Library, NASA, NASA Scientific Visualization Studio, National Gallery of Art, Art Institute of Chicago, Cleveland Museum of Art, Wellcome Collection, DVIDS, Openverse, Freesound.

## Keys

All free, set as environment variables. Searches across all libraries skip any whose key isn't set, and say which.

| Variable | For | Where to get it |
|---|---|---|
| `AFM_USER_AGENT` | Wikimedia Commons asks for a contact | Your own, e.g. `my-studio-films/1.0 (you@example.com)` |
| `SI_API_KEY` | Smithsonian (the shared demo key runs out fast) | https://api.data.gov/signup |
| `NYPL_API_TOKEN` | New York Public Library (required) | https://api.repo.nypl.org/sign_up |
| `DVIDS_API_KEY` | DVIDS (required) | https://api.dvidshub.net |
| `FREESOUND_API_KEY` | Freesound (required) | https://freesound.org/apiv2/apply |
| `OPENVERSE_CLIENT_ID`, `OPENVERSE_CLIENT_SECRET` | Openverse (anonymous searches get throttled) | Register a free app: see `references/sources.md` |
| `EUROPEANA_API_KEY` | Europeana (optional; the demo key works for light use) | Europeana's API pages |

## Credits

Frames above: *On Guard! The Story of SAGE* (about 1956), *Development of a Salamander* (1920s) and *Growing Things: A Film Lesson in "Nature Study"* (1928), Internet Archive, Prelinger collection; *Crystals* (1958), Internet Archive; drawings by Santiago Ramón y Cajal (about 1900) and Ernst Haeckel (1904), Wikimedia Commons. All public domain.

The Inter typeface in `assets/fonts` is by Rasmus Andersson, under the SIL Open Font License (`assets/fonts/OFL.txt`).

Made by Riley Coyote ([@rileyralmuto](https://x.com/rileyralmuto)).

## Licence

MIT, see [LICENSE](LICENSE). The fonts in `assets/fonts` keep their own SIL Open Font License.
