# EDL reference (`output/<project>/edits/<id>.json`)

One file per deliverable (`youtube.json`, `short-1.json`, ...). Claude writes
it; `python -m studio check` validates it; `render` makes the video. Unset
fields come from `profile/style.json` (`defaults.long` or `defaults.short`
by aspect, then `formats.<format>`).

All times in segments and overlays are **source seconds** (as printed in
`takes.md`), except `out`, which is output-timeline seconds. Boxes and
points are **normalized 0-1** fractions of the source frame (read them off
the gridded overview sheets).

```json
{
  "title": "I Built a Chrome Extension in 7 Days",
  "format": "builder",
  "aspect": "16:9",
  "pacing": "medium",

  "camera": {"a": [0.74, 0.70, 0.24, 0.27]},
  "screen": {"a": [0.0, 0.0, 1.0, 1.0]},
  "face":   {"a": [0.52, 0.38]},

  "segments": [
    {"src": "a", "start": 1834.20, "end": 1841.90, "note": "cold open: it finally works", "zoom": 1.25},
    {"src": "a", "start": 12.40, "end": 58.10, "note": "context: why Producer", "transition": "whoosh"},
    {"src": "a", "start": 402.00, "end": 471.30, "note": "attempt", "view": "screen", "focus": [0.3, 0.4], "zoom": 1.6},
    {"src": "a", "start": 980.50, "end": 1010.00, "note": "reaction", "view": "cam"}
  ],

  "captions": {"style": "clean", "emphasis": ["zero", "users"]},
  "overlays": [
    {"type": "chapter", "text": "The idea", "src": "a", "at": 12.4},
    {"type": "pop", "text": "0 USERS", "src": "a", "at": 1102.3, "duration": 1.5},
    {"type": "lower", "text": "Producer · Chrome extension", "src": "a", "at": 20.0},
    {"type": "image", "file": "C:/Users/Adrian/Pictures/stats.png", "src": "a", "at": 1105.0, "duration": 3, "position": "center"},
    {"type": "title", "text": "Underdogs Win.", "out": 412.0, "duration": 2.5}
  ],

  "music": {"tracks": [
    {"track": "aitech", "from": 0, "to": 180},
    {"track": "inspired", "from": 180, "volume": -27}
  ]},
  "sfx": true,

  "publish": {
    "titles": ["I Built a Chrome Extension in 7 Days. Nobody Used It.", "..."],
    "description": "2-4 sentences in Adrian's voice...",
    "hashtags": ["buildinpublic", "coding"],
    "tags": ["chrome extension", "devlog"],
    "pinned_comment": "What should I build next?",
    "notes": ["⚠️ 14:20 mentions a friend's name: check they're OK with it"]
  }
}
```

## Top level

| Field | Meaning |
|---|---|
| `title` | Deliverable name; the delivered file is `<title>.mp4` |
| `format` | `builder`, `thinker`, `tutorial`, `vlog`, `highlights`, `music`, `short`: selects defaults from style.json |
| `aspect` | `16:9` (default), `9:16` (makes it a short), `1:1`, `4:5` |
| `resolution` | Short side in px (default 1080) |
| `fps` | Output frame rate (default: source rate snapped to 24/25/30/50/60) |
| `pacing` | Tightening inside segments: `fast`, `medium`, `essay` (Thinker: tight, a little air after phrases), `relaxed`, `none`. A pause after a segment's last word is kept up to its `end`: end a segment after the pause to hold a beat |
| `zoom.punch` | Zoom used on every other jump cut (1.0 disables punch-ins) |
| `cam.zoom` | Extra zoom for `cam` views and the webcam half of `split`, centred on `face` (style: 1.25 long, 1.15 shorts) so the shot is about Adrian, not the room |
| `dead_air` | `true` (default): words are trimmed to audible speech before tightening, so pauses Whisper folded into words get cut too |
| `camera.<src>` | Webcam box `[x, y, w, h]` in a screen recording (needed for `cam`/`split`/`bubble`) |
| `screen.<src>` | Screen area `[x, y, w, h]` (default whole frame) |
| `face.<src>` | Usual face centre `[x, y]`; default focus for crops of `full` |
| `split.ratio` | Top share of `split` view (default 0.5) |
| `captions.style` | `bold` (shorts), `clean` (long-form), `none`; `emphasis`: words always in the voice blue |
| `captions.box` / `position` / `size` | Translucent plate behind captions (use over busy screens) / vertical position 0-1 / size as fraction of the short side. In `split` views captions sit on the seam automatically |
| `music.tracks` | Cues: `track` (id from `python -m studio music`, or a file path), `from`/`to` (output seconds; `to` omitted = end), `volume` (dB, default from style), `offset` (start position inside the track) |
| `music.duck` | Lower music under speech (default true) |
| `sfx` | Whoosh on `transition: whoosh`, pop on pop/title/image overlays, a quiet entrance sound on plates (default true; `false` silences all effects) |
| `features` | Optional features for this edit: `{"plates": true, "bubble": false}` (defaults from style.json; `npm run edit -- --with/--without` wins over everything). See "Optional features" below |
| `bubble` | Look of the `bubble` view: `size` (diameter as a share of the short side, default 0.34), `corner` (`auto` = the webcam's corner, or `top-left`, `top-right`, `bottom-left`, `bottom-right`), `ring` (`true` = brand-blue ring, a `"#RRGGBB"` colour, or `false`) |
| `voice.enhance` / `voice.denoise` | Gentle high-pass + compression / FFT denoise |
| `loudness` | Integrated LUFS target (default -14; `null` leaves levels alone) |
| `publish` | Titles, description, hashtags, tags, pinned comment, notes: written to publish.md |

## Segments (in output order)

| Field | Meaning |
|---|---|
| `src` | Source id (`a`, `b`, ... as in takes.md); default `a` |
| `start`, `end` | Source seconds; snapped to word boundaries automatically |
| `note` | Why this segment is here (shown in reports) |
| `view` | `full` (default), `cam` (webcam box), `screen` (screen box), `split` (screen over webcam), `fit` (whole frame over blurred fill), `bubble` (screen fills the frame, face in a round bubble in a corner, Loom style; only when `features.bubble` is on) |
| `focus` | `[x, y]` centre of the crop within the view's region |
| `zoom` | Fixed zoom for the whole segment (disables punch alternation) |
| `pacing` | Override tightening for this segment |
| `keep_pauses` | `true` = no tightening (music, emotional beats) |
| `cut` | `[[start, end], ...]` source ranges to remove inside the segment: a mispronounced word before its correction, a mumble `check` lists under `long_words`. Words centred in a range are dropped; cuts land between words |
| `grade` | Colour grade: `bw` (black and white with grain: backstage, behind the scenes) or `sad` (darker, colder, washed out: setbacks, sad music) |
| `transition` | `cut` (default), `whoosh` (sound + hard cut), `fade` (from black) |
| `camera` / `screen` | Per-segment `[x, y, w, h]` boxes overriding the top-level ones (the webcam overlay can move mid-recording) |

## Overlays

| `type` | Look | Fields |
|---|---|---|
| `title` | Big centred text (Archivo Black, uppercase), pops in | `text` |
| `pop` | Voice-blue punch text (Archivo Black), top centre | `text` (1-3 words) |
| `chapter` | Mono label (JetBrains Mono, voice blue on a dark plate) top-left; also a YouTube chapter | `text`, optional `title` (chapter name if different), `show: false` for description-only |
| `lower` | Name/label on a brand-blue plate, bottom-left | `text` |
| `image` | Picture overlay | `file`, `position`: `center`, `full`, `right`, `left`; `size`: share of the output width (logos ~0.18-0.25) |
| `video` | B-roll overlay (muted): his own footage from `python -m studio broll find` | `file`, `from` (seconds into that file), `position` (`full` for b-roll), `speed` (1; 20-60 turns real-time desk footage into a timelapse: `duration` 3 at `speed` 30 covers 90 s of work) |
| `list` | Numbered list that builds up on one side | `items`: `[{"text": "Likes", "at": source seconds}]`, optional `title`, `position`: `left` (default) or `right`; `duration` (default 5) is the whole list's time on screen |
| `plate` | Motion plate: an animated graphic rendered from HTML by HyperFrames (see below) | `template` (from `profile/plates/`) **or** `file` (your own composition), `params`; `position` (default `full`) |

Timing: `src` + `at` (source seconds; if that moment was tightened away it
snaps to the next kept moment) or `out` (output seconds). `duration`
defaults: title 2.5, pop 1.6, chapter 3, lower 4, image/video 3, plate 4.
`sfx: "none"` silences an overlay's pop; `sfx: "whoosh"`/`"ding"`/`"click"`
picks another effect from assets/sfx/.

A `pop` may contain emojis (`"We need *Apple* 🙏🍎"`); it is then drawn as a
picture so they appear in colour.

Logos: `python -m studio logo "Tinder"` saves a logo card to
`assets/logos/tinder.png` (from Wikidata/Wikimedia; `--id Q...` for an
ambiguous name). Look at the file before using it. Use it as an `image`
overlay with `position: right` (or `left`, away from the face) and `size: 0.2`.

## Optional features

Two features can be switched per edit; everything else is always on.

| Feature | Default | What it does when on |
|---|---|---|
| `plates` | on (off in the `music` format) | `plate` overlays are allowed and rendered (needs Node.js) |
| `bubble` | off | the `bubble` view is allowed |

Resolution, last wins: `profile/style.json` `defaults.long|short.features`
→ `formats.<format>.features` → the EDL's `features` →
`output/<project>/features.json` (written by `npm run edit -- --with X
--without Y`, kept for later `--go`/`--fix` runs of that video). `check`
prints the result under `features`. A `plate` overlay or `bubble` view in an
edit where the feature is off is a `check` error.

## Always on: flash-frame protection

- A jump-cut clip shorter than 4 frames grows into the removed gap around
  it (or joins its neighbour), so a single short word never flashes by.
- A clip shorter than 8 frames keeps the framing before it instead of
  punching in.
- An overlay (text, image, video, plate) whose start or end lands within 3
  frames of a cut is moved onto the cut.
- `check` notes and `qa` reports any clip still under 4 frames (only
  possible when a whole segment is that short).

## Motion plates

A plate is a short animated graphic (a stat counting up, a screenshot
sliding in, a section title) rendered by [HyperFrames](https://github.com/heygen-com/hyperframes)
from HTML/CSS/GSAP into a transparent WebM, then laid over the cut. Plates
need Node.js 22+ (`npx`); the HyperFrames version is pinned in
`studio/plates.py` (`HYPERFRAMES_VERSION` overrides it).

```json
{"type": "plate", "template": "stat", "src": "a", "at": 412.3, "duration": 4,
 "params": {"value": "1250", "prefix": "$", "label": "Monthly budget", "side": "left"}}
```

`python -m studio plates` lists the templates with their params and
defaults. `python -m studio plates <edl>` renders the EDL's plates and
writes a preview strip for each (`renders/<id>/plates/plate-N-<name>.png`,
frames at 20/50/80% over grey); `--only 2 5` renders just those overlays.
Look at the strips before rendering the edit.

Templates (brand colours and fonts are filled in from `profile/style.json`;
text params take `*word*` for the voice-blue keyword):

| Template | What | Params (defaults) |
|---|---|---|
| `lower-third` | Name and role, card plate with a brand-blue bar, bottom-left | `name`, `role` ("") |
| `stat` | A number that counts up with a mono label, on a card at one side | `value`, `label`, `prefix` (""), `suffix` (""), `side` ("right") |
| `screenshot` | An image in a rounded card with a slow push-in, picture-in-picture | `image` (path), `caption` (""), `side` ("right") |
| `title` | Section title: words rise in over a dark band, mono kicker above | `text`, `kicker` ("") |

Full-screen essay cards (Thinker; any format may use them). They cover the
frame with the brand ground and the faint hero grid while his voice keeps
going; `ground: "scrim"` lets him show through faintly instead. Hold them
for as long as the line needs (often 3-8 s; a ledger or cycle that builds
up, as long as the build).

| Template | What | Params (defaults) |
|---|---|---|
| `statement` | One sentence in Inter, keyword in voice; optional muted second line later | `text`, `sub` (""), `ground` ("solid") |
| `part` | Part card: mono eyebrow `PART 02 / 04`, hairline, title words rise in (Archivo Black). Pair with a `chapter` overlay with `show: false` for the YouTube chapter | `number`, `total` (""), `title`, `label` ("Part"), `ground` |
| `quote` | A real quote with `— AUTHOR · SOURCE` | `text`, `author`, `source` (""), `ground` |
| `versus` | Two scenarios side by side; optional verdict word under one side while the other dims | `left`, `right`, `left_label` ("Scenario 1"), `right_label` ("Scenario 2"), `verdict` (""), `verdict_side` ("left"), `ground` |
| `counter` | Escalation: a big value steps up on each beat ("1 day", "1 week", "1 year"), the steps so far in a mono trail | `steps` ("a \| b \| c"), `label` (""), `ground` |
| `ledger` | Numbered rows landing one per beat; newest bright, earlier muted. Roadmap, plan steps, rapid-fire questions, recap | `items` ("a \| b"), `title` (""), `ground` |
| `cycle` | 2-6 stages round a circle with hairline arrows; each beat lights the next stage, one more beat closes the loop | `items` ("a \| b \| c"), `title` (""), `ground` |
| `receipt` | A real headline on a card (outlet, date), optional screenshot, over a scrim; slow push-in | `outlet`, `headline`, `date` (""), `picture` (""), `ground` ("scrim") |

**Beats.** Cards that build (`statement` sub line, `quote` attribution,
`versus` left/right/verdict, `counter` steps, `ledger` rows, `cycle`
stages) take `"beats"` on the overlay: the moments he says each part, on
the overlay's own clock (source seconds with `at`, output seconds with
`out`), in order. The renderer turns them into the cut's timing, so each
step lands on his word after tightening. Without beats the steps spread
evenly over the plate.

```json
{"type": "plate", "template": "counter", "src": "a", "at": 1412.2, "duration": 7,
 "beats": [1412.4, 1414.0, 1415.3, 1416.9, 1418.2],
 "params": {"label": "The perfect day", "steps": "1 day | 1 week | 1 month | 6 months | 1 year"}}
```

Your own composition: write `output/<project>/plates/<name>.html` and use
`"file": "plates/<name>.html"`. It is a HyperFrames composition: a root
`data-composition-id="main"` element with `data-start="0"`,
`data-duration="{{duration}}"`, `data-width="{{width}}"`,
`data-height="{{height}}"`, timed elements with `class="clip"` +
`data-start`/`data-duration`, a transparent background, and one paused GSAP
timeline registered as `window.__timelines["main"]`. No `Math.random()`,
`Date.now()` or network fetches besides the GSAP script. It may use
`{{width}}`, `{{height}}`, `{{duration}}`, `{{fps}}`, `{{unit}}` (scale
factor, min side / 1080), `{{brand.<key>}}`, `{{<param>}}`, and the fonts
`fonts/Inter-Bold.ttf`, `fonts/ArchivoBlack-Regular.ttf`,
`fonts/JetBrainsMono-Bold.ttf`; files beside it (images) are copied along.
A param naming an existing file is copied in and replaced by its relative
path. Start from a template in `profile/plates/`.

Sound: each plate gets a quiet entrance effect (-20 dB) when `sfx` is on:
`lower-third` swoosh, `stat` pop, `screenshot` and `title` whoosh, your own
compositions swoosh. `"sfx": "none"` silences one plate, `"sfx": "ding"`
picks another effect, `"sfx_at": 0.3` moves it (seconds after the plate
starts).

Real screenshots: `python -m studio capture <url> --project output/<project>`
loads the page in headless Chrome on this machine (HyperFrames `capture`,
with its AI image captioning turned off) and saves full-page and scrolled
PNGs in `<project>/captures/<name>/screenshots/`, plus a contact sheet and
the page's visible text. Look at the contact sheet, then use a PNG as the
`image` of a `screenshot` plate. Only capture pages Adrian gave or his own
products; pages behind a login come out as the login page.

Plates are cached in `output/.cache/plates/` by a hash of the filled HTML,
its assets, size, fps and HyperFrames version; a re-render only redoes plates
that changed. They animate themselves, so the renderer adds no fade.

## Framing rules

Framing rules the renderer enforces: a crop of `full`/`screen` (and the top
of `split`) never shows only part of the webcam overlay; it is moved until
the webcam is fully in frame or out of it, and `check` says
`framing: crop moved...` on that segment so you can confirm the shot still
shows what you meant. `check` also lists `long_words` per segment: words
held over a second (a drawn-out "sooo", a mumble). Cut them with `cut` or
move the segment edge.

Text overlays follow `profile/brand.md`: title, pop and chapter text is set
uppercase automatically, and `*word*` sets one keyword in the voice blue
(`"Underdogs *Win*"`), or in warm white inside a pop, which is already blue.
