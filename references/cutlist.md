# The cut list (`cut.json`)

One JSON file describes the film. Paths are relative to the file's folder.

```json
{
  "title": "Glass that grows",
  "fps": 24,
  "length": 150,
  "footage": "footage/ledger.json",
  "formats": {"wide": [1920, 1080], "square": [1080, 1080], "vertical": [1080, 1920]},
  "sources": { ... },
  "look": { ... },
  "shots": [ ... ],
  "sound": { ... }
}
```

- `fps` — film rate; 24 suits archive film. Everything is retimed to it.
- `commercial` — `true` for ads, sponsored posts or client work: `check.py rights` then refuses
  non-commercial (NC) material. Leave it out for art films.
- `length` — the target in seconds; `cut.py plan` warns when the cut drifts from it.
- `formats` — every format the film is delivered in. Render each one: `--format square`.

## sources

```json
"sources": {
  "cry":     {"key": "ia-Crystals1958", "prep": "ivtc", "denoise": 1.5},
  "haeckel": {"key": "commons-Haeckel-Stephoidea-jpg"},
  "voice":   {"key": "loc-jukebox-123"},
  "local":   {"file": "extra/thing.mp4"}
}
```

- `key` — a ledger key (what `fetch.py` printed). Use this; `check.py rights` needs it.
- `file` — a bare path. For new material made for this production, include `"made"` describing its origin and `"credit"` giving its credit. Never use these fields to bypass a missing archive receipt. Undeclared files fail rights checks.
- `prep` (video) — `none`, `ivtc` (29.97 film transfers: field match + decimate back to 24),
  `deinterlace`, `decimate`.
- `denoise` — hqdn3d strength, 0–3. 1–2 is plenty.

Images, video and sound files can all be sources. Sound-only sources are for the sound section.

## look (whole film)

```json
"look": {"grade": "silver", "grade_opts": {}, "levels": null,
         "grain": 0.4, "vignette": 0.25, "glow": 0.0, "weave": 0.0, "flicker": 0.0,
         "still_push": 1.05, "bars": null, "bars_square": null, "text_shadow": 0.6, "preset": "veryfast"}
```

- `grade`, `grade_opts`, `levels` — defaults for shots that don't set their own.
- `grain` 0–1 (luma only, moving), `vignette` 0–1, `glow` 0–1 (highlight bloom, warm),
  `weave` pixels of slow gate weave, `flicker` brightness wobble (0.01 is plenty).
- `still_push` — how far a still with no `to` drifts in over its shot (1.05 = 5%).
- `bars`, `bars_<format>` — film-wide letterbox; shots can override.
- `text_shadow` — 0–1, a soft dark halo behind every line of text so light type reads over light
  or busy picture (0.5–0.7). A text item's own `"shadow"` overrides it; 0 turns it off.
- `preset` — x264 preset. `veryfast` is the default; `slow` for a final master if time allows.

## shots

Shots play in order. A shot with `dissolve` overlaps the next one by that many seconds, so the
film's length is the sum of durations minus the dissolves.

```json
{
  "name": "crystal opens",
  "src": "cry", "in": 486.9, "dur": 4.0,
  "speed": 0.35, "blend": true, "reverse": false,
  "frame": [0.48, 0.36, 1.3], "to": [0.5, 0.4, 1.45], "ease": "inout",
  "frame_square": [0.5, 0.37, 1.35], "to_square": [0.5, 0.4, 1.5],
  "grade": "silver", "grade_opts": {"mix": "ir", "negative": true, "gamma": 1.1},
  "levels": "auto",
  "bars": 2.2, "bars_to": null, "bars_when": [0.2, 0.9], "bars_square": 1.43,
  "fade_in": 0.0, "fade_out": 0.0, "dissolve": 1.0,
  "text": [{"say": "glass that grows", "at": 1.0, "dur": 2.8, "pos": "lower",
            "size": 0.042, "weight": "Regular", "tracking": 0.0, "fade": 0.5, "color": [232, 232, 228]}],
  "text_square": [{"say": "glass\nthat grows", "at": 1.0, "dur": 2.8, "pos": "lower"}]
}
```

Black, with or without a title card: `{"black": 1.5, "text": [...]}`.

**Timing.** `in` is the source time in seconds where the shot starts. `dur` is seconds on screen.
`speed` is source seconds per screen second: 0.5 = half speed, 2 = double, 0 = freeze on `in`.
Slow shots blend neighbouring frames (`blend`, default on below speed 1). `reverse` plays the
range backwards (from `in + dur × speed` back to `in`).

**Framing.** `frame` is `[centre_x, centre_y, zoom]`: centre as a fraction of the source's width
and height, zoom 1 = the largest crop of the output's shape that fits the source. `to` moves the
frame to a second framing over the shot (`ease`: `inout`, `in`, `out`, `linear`). Any key can be
given per format with a suffix: `frame_square`, `to_vertical`, `bars_square`, `text_square`.
A still with no `to` drifts in by `look.still_push`.

**Grades.** `natural` (light contrast, a little less saturation), `silver` (black and white from
an infrared-like channel mix: skies dark, foliage bright), `dye` (faded colour stock:
brown-magenta blacks, cream highlights), `sepia`, `cyanotype`. `grade_opts`: `mix` (`ir`, `luma`,
`red`, `green`, `blue`, or `mix_rgb: [r, g, b]`), `negative` (print as a negative — crystals and
microscopy glow), `sat` (for `natural` and `dye`), `gamma`, `contrast`, `brightness`, and `vf`
(any extra ffmpeg filter, applied last). `levels`: `"auto"` (stretch to the shot's own black and
white, measured once so it doesn't breathe), `[lo, hi]` or `[lo, hi, gamma]` in 0–1.

**Bars.** `bars` is the visible picture's aspect inside the frame (2.2, 2.39, 1.85…; a number
smaller than the frame's makes side bars). `bars_to` animates to another aspect (`null` = full
frame) over the fraction of the shot in `bars_when`. The framing is always for the full frame;
bars hide its top and bottom, so frame with them in mind and check with `cut.py frames`.

**Fades and dissolves.** `fade_in`/`fade_out` go from/to black. `dissolve` mixes into the next
shot; keep it shorter than both shots.

**Text.** `pos`: `center`, `upper`, `lower`, `top`, `bottom`, or `[x, y]` fractions. `size` is a
fraction of frame height (0.035–0.06 reads well) or pixels if > 1. `\n` breaks lines. `weight`:
`Light`, `Regular`, `Medium`, `SemiBold` (Inter). `tracking` in em (0.02–0.08 for small caps-like
titles). `at` is seconds from the shot's start. `shadow` (0–1) darkens a soft halo behind the line.

## sound

```json
"sound": {
  "rate": 48000,
  "beds":  [{"type": "freeze", "src": "harp", "in": 80.87, "dur": 0.35, "at": 0.3, "until": {"shot": "title"},
             "gain": -20, "fade_in": 6, "fade_out": 0.02, "evolve": 3, "seed": 11, "clean": 1.0,
             "pre_af": "highpass=f=60", "af": "highpass=f=70,lowpass=f=5200"},
            {"type": "plain", "src": "waltz", "in": 12.0, "at": {"shot": "the city wakes"}, "len": 30, "gain": -14}],
  "clips": [{"src": "cry", "in": 289.64, "dur": 7.63, "at": {"shot": "the face pushes on", "sync": true},
             "gain": 0, "fade_in": 0.03, "fade_out": 0.12, "af": "highpass=f=100,lowpass=f=7500"},
            {"src": "cry", "in": 1387.99, "dur": 26.31, "at": {"shot": "plates", "offset": -16.7}, "gain": 3}],
  "silence": [[{"shot": "title"}, "end"]],
  "duck": {"db": -7, "attack": 0.25, "release": 0.8},
  "master": {"lufs": -16, "true_peak": -1.5}
}
```

**When.** Every `at` (and a bed's `until`, and each end of a `silence` range) is either seconds
of film time or a reference to a named shot (black cards can have a `name` too):
- `{"shot": "title"}` — the start of that shot; add `"offset"` in seconds, negative to lead in.
- `{"shot": "the face pushes on", "sync": true}` — for a clip from the same source as the shot,
  the moment its `in` appears in the shot's picture (speed taken into account), so the voice
  stays on its lips or its crystal. Add `"offset"` to slip it.
- `"end"` — the end of the film.
Prefer references: retime a shot and everything hung on later shots moves with its picture.

**Beds.**
- `freeze` holds the spectrum of `dur` seconds from `in` for `len` seconds (or `until` a time);
  `evolve` is how many spectra it drifts between (1 = static drone, 3–5 = slowly turning; the
  timbre turns but the level holds, even for a decaying pluck). `seed` changes its texture. The
  two channels are separate random-phase draws: wide in stereo, clean in mono.
  `clean` (0–1.5) subtracts the recording's steady noise floor first — surface hiss on a 78.
  `listen.py notes` lists a record's held notes with the `in`/`dur` to freeze each.
- `plain` plays `len` seconds of the source as a bed.
- `fade_out: 0.02` makes a bed's end a cut, not a fade.

**Clips** place a source's own sound. `af` is any ffmpeg audio filter (`afftdn=nf=-28` calms an
old optical track). `"duck": false` on a clip keeps the beds up under it.

**Duck.** Beds dip by `db` under every clip, starting a little before the first word (`attack`)
and coming back after the last (`release`). Set `"duck": null` to turn it off.

- `silence` ranges are written as digital zero after mastering.
- `master.lufs`: -14 loud platforms, -16 web and mobile, -23 broadcast.
