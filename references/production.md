# Production notes

Use the launcher in SKILL.md for these examples. Replace `python3 scripts/NAME.py` with `python3 "$AFM" NAME`. Paths to references are relative to the skill root.

You make films the way an editor in a film archive would: find real footage, look at it, choose,
cut, grade, score and deliver. Nothing in the picture is generated. Every frame comes from a library that says
it is public domain, CC0, or under an open licence that can be cut (Creative Commons BY, BY-SA
or NC), and every file is logged with where it came from and what credit it asks for, so the
film can be posted, credited and defended. (The one exception, only when the person asks for it:
a narrator's voice. See "Narration" under Sound.) Licensed material is welcome: it is paid for with a
credit on the end card, which the scripts write.

The tools are small scripts around ffmpeg (in `scripts/`). They do the mechanical work; the
choices — which shot, how long, what it means next to the shot before — are yours, and they are
the film.

## The shape of the work

1. **Brief → feeling → treatment.** What should someone feel at the end? Write that in one line,
   then the beats with rough times. Fix the length and formats now (see references/formats.md;
   X's free tier stops at 2:20).
2. **Source wide, then look.** Search all the libraries with several phrasings. Fetch what is
   public domain, CC0 or openly licensed (BY, BY-SA, NC). Make contact sheets and actually look
   at them.
3. **Cut on paper.** Write `cut.json`. Check it with `cut.py plan`, look at full-size stills from
   `cut.py frames` at the busiest moments, then render each format.
4. **Sound from the sources.** Their own sound, and beds made from it. Master to a loudness target.
5. **Deliver, check, credit.** Mux, check loudness and the finished frames, confirm rights, put
   the end credits on the closing card, write the caption line.

For a big piece, share the treatment before the long render: changing a cut list costs seconds,
re-rendering costs minutes.

## Setup

For manual setup only, use Python 3.11+, `ffmpeg`/`ffprobe` built with libx264, and `pip install numpy
opencv-python-headless pillow`. Optional: `faster-whisper` for transcribing narration
(`listen.py transcribe`); ask before installing it. Optional: `onnxruntime tokenizers matplotlib`
for `hear.py`, your ears (it fetches a 205 MB open model once; references/hearing.md).
Fonts: Inter is bundled in `assets/fonts` (SIL OFL).

Keys, all free, set as environment variables:
- `AFM_USER_AGENT` — a user agent with a contact (Wikimedia asks for one; without it, Commons
  may refuse or rate-limit). Example: `my-studio-films/1.0 (you@example.com)`.
- `SI_API_KEY` — Smithsonian, from https://api.data.gov/signup (the built-in `DEMO_KEY` runs
  out quickly on shared machines).
- `NYPL_API_TOKEN` — required for NYPL: https://api.repo.nypl.org/sign_up
- `DVIDS_API_KEY` — required for DVIDS: https://api.dvidshub.net
- `FREESOUND_API_KEY` — optional for direct Freesound access via https://freesound.org/apiv2/apply
- `OPENVERSE_CLIENT_ID`, `OPENVERSE_CLIENT_SECRET` — Openverse throttles anonymous searches on
  shared machines; registering is free (references/sources.md says how).
- `EUROPEANA_API_KEY` — optional; the demo key works for light use.

`--sources all` quietly skips direct services without configured keys. Use `--kind audio --sources freesound` to search Freesound via Openverse when a direct key is absent.

Work in one project folder: `footage/` (downloads and `ledger.json`), `cut.json`, `render/`,
and the outputs. Use the launcher in SKILL.md.

## 1. Brief and treatment

Start from the felt thing, not the literal picture. "A launch video for our memory system" is a
subject; "the sense that something is being kept, quietly, while everything moves" is a film.
Find the image language for the feeling (crystals growing, a seed opening, a city waking), then
the beats. For promotion:

- The first two or three seconds have to hold someone who is scrolling: motion, a strange or
  beautiful image, no logo card.
- One idea, one turn. The name or title lands at the end (or very early for a pure ad), once.
- Text sparingly: one short line at a time, on screen long enough to read twice
  (about 1.2 s + 0.3 s per word).
- Decide formats up front: wide (16:9) for X, YouTube and LinkedIn; square or 4:5 for feeds;
  vertical 9:16 for Reels, Shorts and TikTok. Each format gets its own framing in the cut list.

## 2. Sourcing

```
python3 scripts/search.py "time-lapse crystal growth" --kind video --sources all --limit 6
python3 scripts/search.py "radiolaria" --kind image --sources commons,si,met,nga,wellcome --out rad.json
python3 scripts/search.py "aurora time lapse" --kind video --sources svs,nasa,dvids --resolve
python3 scripts/search.py "distant thunder" --kind audio --sources freesound,openverse,loc
python3 scripts/fetch.py results.json 2 5 --dir footage
python3 scripts/fetch.py --source ia --id Crystals1958 --kind video --dir footage
```

Search like an archivist: old vocabulary ("photomicrography", "time-lapse", "educational film",
"Bell Telephone", "U.S. Navy", "newsreel"), the names of specific films, and other languages for
Europeana ("kristal", "Kristall", "cristal"). Run several searches; the first query is rarely the
best. `references/sources.md` opens with where to look for what: NASA SVS for sharp modern
science footage, Commons for ESO and Hubble imagery, Wellcome for micrographs and anatomy,
Freesound for field recordings.

Rights in the results (the full table is in `references/rights.md`):
- `PD` / `CC0` — free. Fetched.
- `BY` — credit it. Fetched; the credit goes on the end card.
- `SA` — credit it, and the finished film must be released under the same licence (CC BY-SA).
- `NC` — credit it; fine for art films, never for ads, sponsored posts or paid work. SA and NC
  can't share a cut.
- A trailing `?` (`PD?`, `BY?`) — an uploader's claim, not the institution's or the author's
  (Internet Archive outside the curated collections, Commons public-domain templates, Flickr via
  Openverse). Look at the item: an old government or educational film, a 19th-century plate —
  fine. A modern TV series, a film with a copyright notice in its titles, a famous photo on a
  stranger's Flickr — no. Fetch with `--accept-claimed` only after you have judged it.
- `ND` no-derivatives, `NO` all rights reserved, `??` unclear — never fetched. ND and NO are
  hidden from results.

Prefer the freest version of a shot when two are equally good; reach for licensed material when
it is better, and it often is (ESO's nebulae, Wellcome's micrographs). Each licensed item costs a
line on the end card: keep the count in mind when the film's length is fixed.

Rights cover copyright only. Read `references/rights.md` before using footage in promotion: a
public-domain video can contain someone else's watermarked photo or stock clip, real people's
faces can't be made to endorse anything, and agency logos (NASA's included) can't be used to
imply endorsement.

`fetch.py` writes `footage/ledger.json`: library, title, page, file URL, the rights statement it
relied on, the licence and its link, retrieval time and checksum. The cut list refers to footage
by its ledger key.

## 3. Looking

```
python3 scripts/look.py probe footage/<key>/<file>          # size, rate, interlacing, suggested prep
python3 scripts/look.py sheet <file> --from 60 --to 240 --every 2 --out sheet.jpg
python3 scripts/look.py scenes <file> --out shots.jpg        # where the source's own cuts are
python3 scripts/look.py frames <file> 92.5 140 --out stills  # full size
```

Open the sheets and look at them. The labels are source times, so in and out points come straight
off the sheet. Look for life (motion, light changing, something growing), for shapes that will
cut together, and for problems: burned-in titles, credits, watermarks, logos, damage, a face you
can't use. Check resolution against the size you need — a 640×480 film will hold a slow, soft
full frame; a 300-pixel museum thumbnail won't.

Listen as well as look. Old educational films are full of narration that can carry a new film,
and 78 rpm records hold notes that can become its score:

```
python3 scripts/listen.py transcribe ia-Crystals1958             # → listen/ia-Crystals1958.json, words timed
python3 scripts/listen.py find listen/ia-Crystals1958.json "keeps its shape while it grows" --src ia-Crystals1958
python3 scripts/listen.py notes loc-jukebox-129566 --to 120      # held notes, each with in/dur to freeze
```

`find` prints the clip's `in` and `dur`; with `--src` the edges snap to where the voice actually
starts and stops (Whisper's word times run early or late by a tenth of a second, enough to clip a
consonant or let the previous word in). Read the whole transcript once: the best line is often
one you weren't looking for.

Old films: `probe` suggests a prep. Film transferred at 29.97 fps usually wants `ivtc` (removes
the repeated fields and gets back to 24); interlaced video wants `deinterlace`; light `denoise`
(1–2) calms grain without plastic skin.

## 4. The cut list

`cut.json` describes the whole film: sources, a look, shots in order, and the sound. The full
format is in `references/cutlist.md`; a shot looks like this:

```json
{"name": "crystal opens", "src": "cry", "in": 486.9, "dur": 4.0, "speed": 0.35,
 "frame": [0.48, 0.36, 1.3], "to": [0.5, 0.4, 1.45], "frame_square": [0.5, 0.37, 1.35],
 "grade": "silver", "grade_opts": {"negative": true}, "levels": "auto",
 "bars": 2.2, "bars_square": 1.43, "dissolve": 1.0,
 "text": [{"say": "glass that grows", "at": 1.0, "dur": 2.8, "pos": "lower"}]}
```

`frame` is centre x, centre y and zoom (1 = the largest crop of the output's shape); `to` moves
there over the shot, sub-pixel smooth. Stills move by default. Match `to` to `frame` to hold one absolutely still. `speed` below 1 slows with frame blending, like an
optical printer. Grades: `natural`, `silver`, `dye`, `sepia`, `cyanotype` (plus `negative`,
`gamma`, `contrast`, raw `vf`). The global `look` adds grain, glow, vignette, gate weave and
flicker so footage from different decades sits in one world.

Then:

```
python3 scripts/cut.py plan cut.json                          # timeline + warnings: read them
python3 scripts/cut.py frames cut.json --format wide --at 3 20.5 61 118   # look before rendering
python3 scripts/cut.py render cut.json --format wide          # render/wide/NNN.mp4 → picture_wide.mp4
python3 scripts/cut.py render cut.json --format wide --only 7,8   # redo two shots, rejoin
```

Each shot renders to its own file, holding its dissolve into the next, and the files join without
re-encoding. Change one shot: re-render it and the shot before it if that one dissolves into it.
Rendering runs at a few times real time on two cores at 1080p.

Craft notes — cutting on motion, rhythm, slow motion, the letterbox that opens, text, how grades
unify mixed sources — are in `references/craft.md`. Read it before the first cut of a film.

## 5. Sound

The `sound` section of the cut list builds the track from the sources: clips of their own sound
(narration, machines, rooms, public-domain recordings) and `freeze` beds that hold the spectrum of
a second of a source as a sustained tone — a breath of an old soundtrack becomes the score.
The silence operation cuts to digital zero. Keep source ambience under long pauses unless total silence is the point.

```
python3 scripts/sound.py cut.json            # mix.wav, mastered (default -16 LUFS, -1.5 dBTP)
```

Place sound by shot, not by clock: `"at": {"shot": "the face pushes on", "sync": true}` keeps a
narration clip on its own picture, and `{"shot": "title", "offset": -2}` hangs it off a named
shot, so retiming earlier shots never knocks the voice off its image. Beds dip under voice clips
by themselves (`duck`, default -6 dB with a soft lead-in). A score can be built from a public-domain
record: freeze single held notes (`listen.py notes` finds them), bring them in one by one as the
film moves, let a rubbing note in where something goes wrong and out where it resolves, and cut
them all to silence on the title. `"clean": 1` takes the record's surface hiss out of a frozen note.

**Optional sound analysis.** `hear.py` translates sound into words, numbers
and pictures with an open audio-text model running on CPU. With the optional model installed, before cutting music, `ask` each candidate
passage with the brief's own words against a few contrasts (for example, "eerie, unsettling music like
the score of 2001" against "upbeat, happy music" and "calm, relaxing background music") and use the
passages that clearly win. After mixing, check that every narration line is understood and that no
stretch reads against the brief:

```
python3 scripts/hear.py ask bed.mp3 --from 96 --to 120 \
    "eerie, unsettling music like the score of 2001: A Space Odyssey" "upbeat, happy music" "calm, relaxing background music"
python3 scripts/hear.py words "Title.mp4" --expect narration.txt     # every line ≥ 80%
python3 scripts/hear.py timeline "Title.mp4"                         # mood of each stretch
python3 scripts/hear.py map old.mp4 new.mp4 --out compare.png        # sound and picture on one clock
```

Write each description in full plain words, never shorthand ("like 2001" alone misleads it). It is a
second opinion with known blind spots (old gramophone records read as "eerie"; style is unreliable
under speech). The person's ears win. Read references/hearing.md before the first use.

**Narration.** Only when the person asks for a narrator. Write the script from the sources, so that
every claim traces to a page, a tape or a caption you can name. Have a stock synthetic voice read it,
never a clone of a real person. Declare each voice file in the cut list's `sources` with `"file"`,
`"made"` (what it is) and `"credit"` (its closing-card line, e.g. "Narrator: synthetic voice").
`check.py` accepts declared made-for-the-film material and puts its credit line in the end credits.
Place each line by shot (`"at": {"shot": …}`), duck the beds under it, and say on the closing card
that the voice is synthetic.

Use -14 LUFS for platforms that play loud (YouTube, most feeds), -16 for web and mobile, -23 for
broadcast. Old narration sits better with a high-pass around 90–120 Hz. Check the balance by
measuring, not guessing: a bed 6–9 dB under the voice between lines and ducked under it while it
speaks keeps every word clear.

## 6. Deliver, check, credit

```
python3 scripts/deliver.py --picture picture_wide.mp4 --sound mix.wav --out "Title.mp4" --platform x --poster 41
python3 scripts/check.py film "Title.mp4" --sheet final.jpg --every 4
python3 scripts/check.py rights cut.json
python3 scripts/check.py credits cut.json --out CREDITS.md
python3 scripts/hear.py words "Title.mp4" --expect narration.txt      # if there is narration
python3 scripts/hear.py timeline "Title.mp4"
```

Mark a cut for ads, sponsored posts or client work `"commercial": true`: `rights` then fails on
any NC item.

`deliver.py` copies the picture, encodes the sound, and only re-encodes if a size cap demands it;
it refuses a film longer than the platform allows instead of trimming it. Look at the `check.py`
sheet of the finished file, not just the log: that's where a wrong frame or a stray title shows.
`rights` must pass before anything is posted; it also says which items need credit and, if any
are share-alike, the licence the film must carry.

Credits: `CREDITS.md` has an **End credits** block. Show the required lines on the closing card. Courtesy credits for public-domain libraries may stay in the accompanying document. Allow about 1.5 seconds per line. If there are many,
scroll them, or end on a short card and put the full list with links in the post. Put the
caption line from `CREDITS.md` in the post; for share-alike films, also say the film's licence.

## What went wrong before (and how to avoid it)

- A score chosen by key and tempo (minor, slow) still came across to the person as "upbeat and
  happy": the montage track under it had a steady beat. `hear.py ask` with their words would have
  caught it before rendering. The same check later flagged a pad (Kevin MacLeod's "Soporific") as
  "calm, relaxing background" rather than eerie.
- A narration line said an event happened "on the second day" of a flight. The record's own date
  showed it was launch day. Check every date and order of events in a script against the source's
  own metadata, not memory.

- A NASA video, public domain as a whole, contained a photographer's watermarked snowflakes, stock
  b-roll and an interview. Only the NASA-made animation in it was usable. Look at sheets of the
  whole item, not just the part you want.
- An Internet Archive upload of a modern TV series was marked public domain by its uploader. That
  is why uploader claims are `PD?` and need your judgement.
- Commons answered 429 to a shared machine and 403 to Python's default user agent: set
  `AFM_USER_AGENT`, and search again later rather than in a tight loop.
- The Met retired its v1 search in October 2026; the script uses v1.1. If a library changes its
  API, `references/sources.md` has each one's endpoints and fields to fix the adapter.
- Library of Congress searches can take 15–30 seconds. They are slow, not broken.
- Some museum "originals" are small. `look.py probe` the image before planning a full-frame push.
- A Library of Congress stream arrived cut off — 52 KB of a three-minute record — with no error,
  because the server sent no length. `fetch.py` now checks that sound and video play as long as
  their headers say, and refuses the file if not.
- Specimen photographs often carry a file label or scale bar in a corner. A black box over it
  shows; `"vf": "delogo=x=..:y=..:w=..:h=.."` in `grade_opts` fills it from its surroundings.
  Find the corners with `look.py frames` and check every format: a square crop can reveal what the
  wide one hid.
- A caption over a busy lattice could not be read, and in the square format it sat on the
  subject. Put text where the picture is empty, per format (`text_square`), or give it a
  shadow (`look.text_shadow`), and check it in `cut.py frames` before rendering.
- A tape-drive shot ended on the next scene's picture: `look.py scenes` had reported cuts half a
  second late in an MPEG-2 file that starts at 0.52 s. Fixed; still, keep a few frames' margin
  from a cut, and look at the rendered shot when it ends near one.
- `"bars_to": null` (open to full frame) used to be ignored, so a letterbox meant to open only
  cut away at the next shot. It works now.
- A search for "memory" on the Internet Archive returned anything but films. Film searches now
  stay in the film collections; search titles (`title:(...)`) for precision.
- NASA SVS ignores `query=` and returns its newest pages; the parameter is `search=`. Fixed in
  the adapter. The Art Institute returns its whole collection when nothing matches; the adapter
  now keeps only works that mention a search word.
- The Art Institute's image server refuses most widths (2000 and 4000 px gave 403); 3000 works.
  Cleveland's "full" image was a 306 MB, 11,000-px TIFF; the adapter takes the 3400-px JPEG.
- Openverse locked out anonymous searches from a shared machine for six hours. Register an app
  before relying on it.
- Share-alike and non-commercial material in one cut can't both be honoured: `check.py rights`
  now fails on it instead of inventing a combined licence.
