# Craft for archive films

Notes from making films out of other people's footage. None of this is a rule; each is a reason.

## Finding the film

- **Feeling before picture.** Say what the viewer should feel, then find images that carry it.
  The literal illustration of an idea ("memory" → a filing cabinet) is usually the weakest shot.
  A process that looks like the idea (a crystal growing, a seed splitting, a tide) carries it.
- **One idea, one turn.** A two-minute film holds one idea and one change in it. The turn is the
  moment the images mean something different from what they meant before — often the cut that
  joins two worlds (a crystal lattice → a city grid at night).
- **Start from what exists.** If the person has made films before, start from their look and
  rhythm, then deepen it (light, texture, atmosphere) rather than inventing a new language.

## Choosing shots

- Prefer footage with life in it: motion, light changing, something growing or breaking. Hold a photograph perfectly still when waiting matters. Set `to` equal to `frame` to disable drift.
- Look for shapes and directions that rhyme across shots: a circle to a circle, a fall to a fall,
  light entering from the same side. Graphic matches are how unrelated footage becomes one world.
- Wonder shots (microscopy, time-lapse, slow motion of real events) earn their length. Hold them
  longer than feels safe; cut the moment the eye has finished.
- Avoid shots whose meaning is fixed by their original context (an identifiable person in a
  specific event, a branded product) unless that meaning is what you want.

## Cutting

- **Cut on motion** inside the frame; a cut during movement hides itself. Cut on stillness when
  you want the cut to be felt.
- **Rhythm** comes from varying shot length. Three shots of the same length make a pattern; the
  fourth breaking it makes an accent. In promotion, the first 3 seconds hold a scrolling viewer:
  open on motion or a strange image, not on a logo.
- **Dissolves** say "and meanwhile" or "becomes". Use them for transformation (crystal → city),
  not as a default. 0.5–1.5 s.
- **Hard cuts to black or silence** are strong punctuation. Use one, maybe two, per film.
- **Slow motion** (speed 0.3–0.6 with blending) turns ordinary archive into something seen fresh;
  freezes (speed 0) for the one image that must be studied.
- **The letterbox that opens** (bars 2.2 → full frame at the turn) is a visible change of state.
  Use it once, at the moment it means something.

## Unifying mixed sources

Footage from 1904, 1958 and 2018 will not sit together raw. Pick one look for the film and let it
do the unifying:
- one grade family (silver throughout, or dye throughout, with a single exception that means
  something — e.g. colour arriving at the turn);
- film-wide grain, weave and flicker at low values, so clean digital footage inherits the texture
  of the older material instead of the reverse;
- `levels: "auto"` on mixed-exposure sources, so blacks and whites match.

`silver` with the infrared mix makes skies dark and foliage and skin luminous; `negative` makes
crystals and microscopy glow like light sources. `dye` is warm and elegiac. `cyanotype` reads as
scientific and cold.

Negative is worth trying on any bright-field microscopy: bubbles, cells, crystals all become
light on black, and suddenly a 1958 bubble raft rhymes with a 1904 drawing of a radiolarian. Soft,
interlaced or blocky old prints (a 1931 MPEG at 640×480) hold up better in negative with
`"vf": "gblur=sigma=1.1"`: the defects melt into the grain. If negative leaves a print pale,
set `levels` by hand (`[0.5, 0.97, 1.0]`) rather than auto.

The single exception can be the subject itself: in a black-and-white film about glass, one piece
of iridescent Roman glass in its own colour (`natural`, sat 0.8) lands harder than any title.

## Text

- One short line at a time. Sentence case. Lower third or centre.
- Time to read ≈ 1.2 s + 0.3 s per word; give it a little more than that.
- Put text over the calm part of a shot, never over a cut — and over empty picture, not texture.
  A light line over a light lattice can't be read; place it beside the subject with `[x, y]`,
  or give it a shadow (`look.text_shadow` 0.5–0.7), which keeps it light and elegant.
- For a launch, the product's own sentences carry the message better than new slogans: lift
  them verbatim from its README or site, one line per card, and let archive voices answer them.
- The square and vertical formats need their own line breaks (`text_square`).
- Credits for footage go in the post's caption (`check.py credits`), not on screen, unless a
  closing card is part of the film.

## Sound

- Sound can lead picture: bring the next shot's sound in a moment before its picture (a clip
  starting slightly before the shot's start time).
- Old narration is the most powerful sound in the archive — a single sentence lifted out of a
  1950s educational film can carry the whole idea. Choose lines that mean something new in your
  context ("so the crystal keeps its shape while it grows"). Transcribe the whole film with
  `listen.py` and read it; the line that becomes the film's spine is often one you weren't
  looking for. A second, older voice for one line marks a change of world.
- Let the voice set the cut's spine and fit pictures around it: place each line on its shot by
  reference (`sync` or `offset`), leave 1.5–2 s between lines, and let at least one stretch of
  picture run with no voice at all.
- A freeze bed from a single breath of a source's room tone or music is a score that belongs to
  the footage. From a public-domain record, freeze single held notes and bring them in one at a
  time across the film: root, fifth, third, octave. A note a semitone off the chord, let in
  where the film's idea goes wrong and taken out where it resolves, is felt rather than heard.
- Leave room, but not dead air. One silence before the title is louder than any music; a film
  that goes quiet for every text card stalls. When text carries the message, let a voice carry
  the film: keep gaps between spoken lines to 2-3 s, start the next line under the previous
  card's last second (a negative `offset`), and keep cards to one short sentence. Stitch old
  narrators into one continuous story, each finishing the thought the last one started.

## Before posting

- Watch the `check.py film` sheet of the finished file: titles in the wrong place, a stray frame
  of a source's own title card, a watermark at the edge.
- Watch it once on a phone, small, with the sound off: does it still hold? Most feeds start muted.
