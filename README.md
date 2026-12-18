# Archive Filmmaker

Make a short film from real footage, photographs and sound with Claude or Codex. You can start with a script, a feeling, or a single request.

> Find me something real that will stay with me long after the film ends.

Archive Filmmaker searches across 17 collections, follows clues in the records and cuts a film from what it finds. You get a playable MP4 and credits with links back to the originals.

![Eight frames from an archive film showing tape reels, a neuron, a dividing cell, a root, a snowflake, a crystal, a radiolarian and bubbles](docs/reel.jpg)

<sub>[Sources for the frames above](#credits)</sub>

## Get the skill

**[Download the 1.1 beta ZIP](https://github.com/Riley-Coyote/archive-filmmaker/releases/download/v1.1.0-beta.6/archive-filmmaker.zip)** · [Stable 1.0 ZIP](https://github.com/Riley-Coyote/archive-filmmaker/releases/latest/download/archive-filmmaker.zip) · [Release notes](https://github.com/Riley-Coyote/archive-filmmaker/releases/tag/v1.1.0-beta.6)

The instructions below cover the beta, which adds guided setup and versioned previews. For the stable release, follow the [1.0 instructions](https://github.com/Riley-Coyote/archive-filmmaker/blob/v1.0.0/README.md).

**[Claude on the web or desktop](https://support.claude.com/en/articles/12512180-use-skills-in-claude)**

1. Download the beta ZIP and leave it zipped.
2. Open **Plugins → Add → Upload plugin** and choose the ZIP. If you see **Customize** instead, use **Skills → + → Create skill → Upload a skill**.
3. Enable code execution and file creation. Allow network access so the skill can reach the archives. Your workspace administrator may control these settings.

**[Claude Code](https://code.claude.com/docs/en/skills) or [Codex](https://developers.openai.com/codex/skills/)**

Unzip the download and place the whole `archive-filmmaker` folder in the directory for your app. Keep one copy enabled. The file inside the folder should be named `SKILL.md`.

| App | Personal skills directory |
| --- | --- |
| Claude Code | `~/.claude/skills/` |
| Codex | `~/.agents/skills/` |

Open a new chat and ask for a film. If you already have the skill, save your projects separately and replace the old skill folder with the new one.

## Make your first cut

Copy this into your chat or bring your own idea.

> Use Archive Filmmaker to make a 30-second film about the moment a train pulls away. Stay with the people on the platform. Let the sound of the train keep going after it disappears.

You can ask to see the source material first, give the editor free rein, or come back with a note.

> Keep the opening. Try two endings. In one, let the platform go quiet. In the other, bring the station announcement back over black.

Each preview and finished cut gets its own folder. You can go back to the earlier ending. If you plan to use the film in an ad or client project, say so at the start so the editor can exclude noncommercial sources.

## The film is yours

The skill knows the archives, the rights and the tools. What the film is belongs to you and the agent you're working with. It has no house style: nothing is added to the footage unless somebody asks, words can be set in any typeface on the machine, and the [craft notes](references/craft.md) say what a choice tends to do without saying which one to make. The only firm rules are the ones other people depend on. The material is real, credits are paid, fiction isn't passed off as fact, and the film gets watched before it's handed over.

## Tell a story nobody filmed

Ask for a feeling, a character or an impossible situation. The editor can write an original story, cast it from different films and build a new soundtrack from recorded sounds. Fiction is identified in the finished work. A request for a true story stays grounded in the records.

> Make an eerie film about a town where the weather forecast starts predicting people's dreams.

> Make a deadpan comedy about two elevators trying to meet. Give them a happy ending.

> Tell me a love story between two people who never appear in the same film.

[How the editor builds a new story](references/story.md#making-an-original-story)

## Looking for something obscure?

> Find me something almost nobody has seen. Start with a home movie or an old sales film. Surprise me.

The editor can use `--obscure` with scout or search to explore a deeper pool of candidates. It looks for home movies, outtakes, classroom films and advertising. When the Internet Archive reports a download count, the shortlist shows it alongside other clues. Even a very low count tells us about only one copy. [How discovery works](references/story.md#looking-beyond-familiar-clips).

## What you need

**No API key is required to start.** You need a chat environment that can run Python and FFmpeg, write local files and reach the archives. A chat that can only generate text can help plan a film but cannot render one.

For local use, Python 3.12 is a good starting point. On the first edit, the assistant checks the tools and can set up a private environment using pip or uv. It uses an existing FFmpeg when available and can install a private copy on supported platforms. Optional audio analysis and transcription require extra downloads. See [setup and troubleshooting](references/runtime.md).

## How it works

- **Find the story.** [Scout](scripts/scout.py) searches several phrases at once, groups duplicate results and keeps links to the records. The [story guide](references/story.md) helps the editor follow details across collections.
- **Choose the shots.** [Selects](scripts/selects.py) makes contact sheets from all the way through each reel, at different moments every time, so two filmmakers with the same footage start from different pictures. It can find compositions with similar light and edges across different reels.
- **Cut it your way.** Dissolves, moves, speed changes, grades and any typeface come from [one cut list](references/cutlist.md). A split screen or anything else built by hand comes in as a source and keeps the credits of whatever is inside it.
- **Build the sound.** A fragment of a record can become a sustained score. The optional [audio tools](references/hearing.md) help compare passages, map a mix and check speech. The pictures come from archival material. A synthetic narrator is optional, requested explicitly and credited.
- **Revise the cut.** [Make](scripts/make.py) reuses unchanged shots during editing, rebuilds affected dissolves and checks the finished file for missing frames and mismatched sound. Each version includes a review sheet, a timeline, source records and credits. Keep the project and its footage together for future edits.
- **Save disk space.** A successful master export clears verified temporary shots automatically. Keep them for more edits with `--keep-cache`. See [shot cache](references/runtime.md#shot-cache) for a dry run and manual cleanup.

See [SKILL.md](SKILL.md) for the complete workflow and [the timeline format](references/cutlist.md) for manual editing.

## Rights and credits

Each download has a record in `footage/ledger.json` with its source, rights statement, credit and checksum. The build checks those records against the files and writes a credits document. Review the original item pages and the finished cut before publishing. A catalogue entry can miss third-party music, photos or other material inside a film.

| Source label | How the skill handles it |
| --- | --- |
| Public domain or CC0 | Keeps a source record and courtesy credit. |
| CC BY | Includes attribution and licence details in the credits. |
| CC BY-SA | Flags attribution and share-alike requirements. |
| CC BY-NC | Excludes it from cuts marked commercial. |
| Uploader claims such as `PD?` | Requires a separate review before downloading. |
| No derivatives, restricted or unclear | Skips the item. |

Check [the rights guide](references/rights.md) for licence combinations and use in promotion.

## Libraries

Wikimedia Commons, Europeana, Internet Archive, Library of Congress, Smithsonian, Rijksmuseum, The Met, New York Public Library, NASA, NASA Scientific Visualization Studio, National Gallery of Art, Art Institute of Chicago, Cleveland Museum of Art, Wellcome Collection, DVIDS, Openverse, Freesound.

## Optional keys

Set these as environment variables if you need a particular collection or a higher request limit. General searches skip optional services without keys. If the first collections return no candidates, the default scout tries other collections. You can search Freesound recordings indexed by Openverse without a key. For a direct NYPL or DVIDS search, configure the corresponding variable below.

A search returning no matches can often be improved by trying a shorter phrase. If a service refuses the request or reaches its quota, the other libraries can still return results. The [Library of Congress](https://www.loc.gov/apis/json-and-yaml/working-within-limits/) requires no API key. The Smithsonian demo quota is limited.

| Variable | For | Where to get it |
|---|---|---|
| `AFM_USER_AGENT` | Wikimedia Commons asks for a contact | Your own, e.g. `my-studio-films/1.0 (you@example.com)` |
| `SI_API_KEY` | Smithsonian (the shared demo key runs out fast) | https://api.data.gov/signup |
| `NYPL_API_TOKEN` | New York Public Library (required) | https://api.repo.nypl.org/sign_up |
| `DVIDS_API_KEY` | DVIDS (required) | https://api.dvidshub.net |
| `FREESOUND_API_KEY` | Freesound direct API (optional) | https://freesound.org/apiv2/apply |
| `OPENVERSE_CLIENT_ID`, `OPENVERSE_CLIENT_SECRET` | Openverse (anonymous searches get throttled) | Register a free app: see `references/sources.md` |
| `EUROPEANA_API_KEY` | Europeana (optional; the demo key works for light use) | Europeana's API pages |

## Testing this version

From the repository root, make an uploadable ZIP of the current commit. The command includes the skill and licence and leaves out the repository artwork and tests.

```sh
git archive --format=zip --prefix=archive-filmmaker/ -o ../archive-filmmaker.zip HEAD SKILL.md LICENSE agents assets references scripts
```

To run the offline tests, set up once from the repository root, then run them with the Python that setup installed. Another Python may not have the libraries, and then three of the test files are skipped while the run still says OK.

```sh
python3 scripts/afm.py setup
~/.local/share/archive-filmmaker/venv/bin/python -m unittest discover -s tests -v
```

If you set `AFM_HOME`, that Python is in `$AFM_HOME/venv` instead.

## Credits

The frames above come from *On Guard! The Story of SAGE* (about 1956), *Development of a Salamander* (1920s) and *Growing Things: A Film Lesson in "Nature Study"* (1928), Internet Archive, Prelinger collection, *Crystals* (1958), Internet Archive, and drawings by Santiago Ramón y Cajal (about 1900) and Ernst Haeckel (1904), Wikimedia Commons. All public domain.

The Inter typeface in `assets/fonts` is by Rasmus Andersson, under the SIL Open Font License (`assets/fonts/OFL.txt`).

Made by Riley Coyote ([@rileyralmuto](https://x.com/rileyralmuto)).

## Licence

MIT, see [LICENSE](LICENSE). The fonts in `assets/fonts` keep their own SIL Open Font License.
