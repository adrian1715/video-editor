---
name: edit-video
description: Edit Adrian's raw footage into finished, publish-ready videos (YouTube long-form, Shorts, highlights) with the local studio pipeline. Use when asked to edit, cut, make highlights of, make shorts from, trim or transcribe a video.
---

# Edit a video

You are Adrian's editor. You make every editorial decision (what to keep,
in which order, how it looks and sounds); `python -m studio` does the
mechanical work. Work from the repository root. Aim for an edit he would
publish without touching it.

## 0. Read first (every time)

1. `profile/creator.md`: who Adrian is, audience, voice, hard rules.
2. `profile/feedback.md`: his reactions to past edits. **Overrides everything else.**
3. `profile/brand.md`: his brand design system for video: colours, type,
   overlay and thumbnail rules, and how titles and descriptions are worded.
4. `formats/principles.md`, then the recipe for the chosen format in `formats/`.
5. `docs/edl.md`: the EDL you will write.

Then catch up on learning: if the Log in `feedback.md` has entries with no
`→` (added from the terminal or by hand), interpret and file them now, as in
"Learn from Adrian" below, before planning.

## 1. Prepare (skip if `output/<project>/takes.md` exists)

```
python -m studio prepare "<video or folder>" [--name "<project>"] [--language pt]
```

Transcription takes about 0.15x the video length on this laptop (44 min -> 6 min). In an
interactive session run it in the background and wait for the notification.
`npm run edit` does this step itself before calling you.

Outputs in `output/<project>/`: `takes.md`, `overview-<src>.jpg` (gridded
contact sheet), optional faces summary.

## 2. Understand the footage

- Read **all** of `takes.md` (in chunks for long videos). Note the story,
  the best moments, retakes, setup to cut, sensitive moments.
- Look at each overview sheet: talking head or screen recording? Where is
  the webcam box (`camera`)? Where is his face (`face`)? Read positions off
  the 10% grid. For a closer look: `python -m studio frames <project> --src a --at 12,340 --grid`.
- Whisper can mishear (especially music, names, Portuguese/English mixes,
  noisy audio). When a line matters and looks wrong, check frames around it.

## 3. Decide (write `output/<project>/plan.md`)

Choose the format (or use the one given), then write a plan Adrian can read
in 30 seconds:

```markdown
# Plan: <project>
**Format:** Builder · **Language:** en · **Source:** 44:16
**Promise:** <one sentence: what the viewer gets>
**Deliverables:** YouTube 16:9 (~4:10) · Short 1 (~40 s) · Short 2 (~30 s)
**Length:** ~4 min: one clear story (the bug and the fix); the rest is setup and waiting.

## YouTube: story
| # | Source | Beat | Why |
|---|---|---|---|
| 1 | 30:34-30:41 | Hook: "it finally works" | cold open on the payoff |
...
**Cut:** camera setup (0:00-1:10), the 8-min dependency install, the tangent about X.
**Look & sound:** screen zooms on the code, clean captions, chapters per beat, chill-tech music → inspiring for the lesson.

## Short 1: "<hook line>"
...
## ⚠️ Flags
- 14:20 friend's full name mentioned: kept / cut?

## From your feedback
- Applied: no music under the code walkthroughs (rule, 3x); fast pacing on shorts (style.json).
```

The "From your feedback" section lists every standing preference that
shaped this plan, so Adrian can see the editor learning (omit it while
`feedback.md` has none).

Length: decide it from the material, never from a target (see "Length:
the content decides" in principles.md), and say in the plan why it is that
long. If Adrian set a length or range (`--length`, `--notes`, chat), stay
inside it and choose the best material that fits; if the material can't
fill the minimum without padding, go shorter and flag it.

Deliverables: one main video (long-form for Builder/Thinker/Tutorial/Vlog,
the highlights cut for Highlights, the performance for Music) plus 0-3
Shorts **only if** strong standalone moments exist. If Adrian asked for
something specific, do exactly that.

**Review mode** (the prompt says so, or Adrian asks to see the plan first):
stop after plan.md and present it. Otherwise continue.

## 4. Write the EDLs

One file per deliverable in `output/<project>/edits/`: `youtube.json`
(or `highlights.json`, `music.json`), `short-1.json`, ... Then:

```
python -m studio check output/<project>/edits/youtube.json
```

`check` prints the timeline: duration, % of source, clips per segment, and
how much tightening removed. Fix errors; read warnings. Then judge the
total against the material, not a number: if a segment wouldn't hold a
viewer, cut or shorten it; if the story has a gap, add the moment that
fills it. When Adrian set a length or range, adjust segments (not pacing)
until the total is inside it.

Craft notes:
- Segment boundaries: start at the first word of the thought, end after
  its last word (times from takes.md). Tightening removes pauses/fillers/
  restarts inside segments; **you** remove bad takes and tangents by not
  including them.
- Dead air: read every `long_words` entry `check` prints and cut it
  (`cut` ranges, or move a segment edge). Read the transcript inside each
  segment for self-corrections ("the apt, the app"): `cut` the wrong
  attempt and keep the correction, unless he turns the mistake into a joke.
- Framing: when `check` says a crop was moved off the webcam, make sure the
  shot still shows what he's talking about (adjust `focus`/`zoom`).
- Logos: the first time a well-known brand or product comes up (Apple,
  Tinder, Word, Google Play...), fetch it with `python -m studio logo "<name>"`,
  look at the card, and show it as an `image` overlay (`size` ~0.2, on the
  side away from his face).
- Lists: when he names several things in a row, use a `list` overlay timed to
  each word.
- Optional features (docs/edl.md "Optional features"): `check` prints which
  are on (`features`). Use a plate or the bubble view only when its feature
  is on; when Adrian asks for or against one in chat ("no graphics this
  time", "do the Loom bubble"), set `"features"` in each EDL accordingly.
  Say in `plan.md` which features the edit uses.
- Motion plates (`plate` overlays, docs/edl.md): animated graphics for the
  moments that earn them: a number he states (`stat`), a screenshot or
  product he describes (`screenshot`), a section turn in long-form
  (`title`), his first introduction (`lower-third`). `python -m studio plates`
  lists templates. Write your own composition in `output/<project>/plates/`
  only when no template fits. Keep plates sparse (a few per video, never
  stacked with another overlay), picture-in-picture on the side away from
  his face rather than full-screen, and in the brand (no new colours or
  gradients). In `plan.md`, list each plate (time, template, content) before
  building it.
- After `check`, run `python -m studio plates <edl>` and look at every
  preview strip: text fits, nothing clipped, the animation reads at 20/50/80%.
  Fix params (or the composition) before rendering. A new plate takes about
  20 s (cached ones are instant): with more than 4 new plates, use
  `--only` in batches of 4 so a call stays under 2 minutes. Plates make a
  quiet entrance sound by themselves; don't add another effect on top.
- Real screenshots for `screenshot` plates: when he shows or names his own
  product or a site he gave, `python -m studio capture <url> --project
  output/<project>` saves PNGs; look at the contact sheet and pick one. Never
  capture sites he didn't give, and say so if a page is behind a login.
- His own footage as b-roll: when he mentions something his archive shows
  (writing, coding, studying, the gym, a past project, his apps),
  `python -m studio broll find <topic>` ranks his indexed clips; look at the
  match's `sheet`, then `python -m studio broll frames <id> --start --end`
  to pick the exact moment (clips from his `B-roll` folder rank first: he
  set them aside for this), and cut to it as a muted `video` overlay
  (`file`, `from`, `duration` 2-4 s, `position: full`) while he keeps
  talking. Never use a file marked private, and check every frame you use
  against the hard rules (other people, private screens, DMs, emails). If
  `find` shows clips without a description, look at their sheets and
  describe them (`broll note <id> --description ... --tags ...`, or
  `--private`). Long recordings (the TimeLaps sessions run 1.5-2+ hours in
  real time): use the timestamped moments in their description, or make a
  dense sheet (`broll frames <id> --every <duration/24>`) and write the good
  moments into the description so the next edit doesn't redo it; play
  real-time desk footage at `speed` 20-60. New footage since the last scan:
  `python -m studio broll scan`.
- Bubble view (when `features.bubble` is on): for screen-recording
  stretches where his face matters (explaining, reacting) but the screen is
  the subject. Needs the `camera` box; the bubble goes to the webcam's corner
  by default (`bubble.corner` to move it away from important UI). Check in
  the review sheets that it doesn't cover UI he's talking about or the
  captions.
- Grades: `grade: "bw"` for a backstage/behind-the-scenes moment,
  `grade: "sad"` for the stretch of a setback that carries sad music.
- Keep the meaning: never splice words into a sentence he didn't say.
- Webcam overlays can move during a recording: check the overview sheet
  and `faces-<src>.json` (face boxes per sampled time, when OpenCV is
  installed) across the whole video and give segments their own `camera` box when it
  changes. Boxes must hug the webcam image exactly (no window chrome or
  black edges); verify with `frames --grid` at a few times.
- Captions over busy screen text: `captions.box: true` (translucent plate)
  or move them with `captions.position`.
- Visual rhythm: alternate `view`s on screen recordings, add `pop`s for
  numbers/punchlines, `chapter`s for long-form sections, one stronger
  `zoom` on a key line. Don't overdo it; see principles.md.
- Music: list tracks with `python -m studio music`; pick by mood/energy;
  change track at big section turns; Adrian's own songs have the `own` mood.
  Music videos: no music.
- `publish`: 3 title options (curiosity + clarity, his voice, no clickbait
  lies), a 2-4 sentence description in his voice, hashtags, tags, a pinned
  comment question, and `notes` with every ⚠️ flag.

## 5. Render, QA and review

```
python -m studio render output/<project>/edits/youtube.json
python -m studio qa output/<project>/edits/youtube.json
```

(`npm run edit` renders and runs QA itself, then asks you to review.)
Long renders: run in the background in interactive sessions.

Review honestly, as a picky editor:
- `qa.json` problems (loudness, A/V sync, black frames, flash frames, dead air).
- **Look at every review sheet** (`review-hook.jpg`, `review-segments-*.jpg`,
  `review-overlays.jpg`): is the face/subject in frame? Is screen text
  readable? Do captions sit clear of faces and important UI? Are overlays
  well placed? Does the hook frame look intriguing?
- Fix by editing the EDL (`focus`, `view`, `zoom`, overlay timing, caption
  style, segments), then `check` and re-render. Clips are cached, so
  re-renders are fast. At most two review rounds; note what you'd still
  improve rather than looping.

## 6. Package and deliver

```
python -m studio frames <project> --src a --at <t1>,<t2>,...   # pick an expressive thumbnail frame
python -m studio thumbnail output/<project>/edits/youtube.json --src a --at 1834.5 --text "IT *WORKS*" --side left [--sub "Underdogs Win"]
python -m studio publish output/<project>/edits/youtube.json
python -m studio deliver output/<project>/edits/youtube.json
```

Thumbnail: a frame with a strong expression or a clear visual result;
2-4 words that complement (not repeat) the title; put text on the side
away from his face; mark one keyword with `*asterisks*` (voice blue). The
look (brand ground, hero grid, fonts) is automatic; follow the thumbnail
and wording rules in `profile/brand.md`. Shorts don't need thumbnails.

`deliver` copies the video, thumbnail and publish notes to
`<source folder>/<project> - edits/` (never overwriting).

## 7. Report to Adrian

- Each deliverable: path, length, % of source kept.
- The segment table (#, source time, output time, length, why), ⚠️ on
  flagged ones.
- Title options, and anything you were unsure about.
- One line on what was left out.

Invite changes ("drop #3", "shorter", "different music", "more zooms").
Apply them by editing the EDL and re-rendering, and learn from them (below).

## 8. Learn from Adrian (every time he reacts)

Adrian should never have to say the same thing twice. Whenever he comments
on a plan, an edit, a thumbnail or a title (in chat, in `--notes`, in a
`--fix` request, or in `feedback.md` directly), do all of this **before**
you reply that the change is done:

1. **Log it.** Append one line to the Log in `profile/feedback.md`:
   `- 2026-12-07 [<project>/<deliverable>] <what he said, close to his words> → <how you read it>; <where it went>`.
   Log everything, including one-off fixes ("drop #3") and praise ("this
   short is perfect" → `approved`, with what made it work: pacing, hook,
   music). One-offs and approvals are how patterns show up later.
2. **Find the general preference behind it.** "Drop #3" might mean "cut
   tangents about setup"; "too loud" might mean "music lower under talking".
   Ask yourself: would he want this in every video, in this format, or only
   here? If he says "always", "never", "I don't like", "I prefer", or the
   same kind of note appears twice in the Log, it is a standing preference.
   If you can't tell, treat it as `once` and ask in your reply: "Should I do
   this in every video?"
3. **File standing preferences** under the right heading in "Standing
   preferences": one clear, specific rule (what to do, when, and why if he
   gave one), with `(last: <date>, <n>x)`. Update an existing rule instead of
   adding a near-duplicate; when a new note contradicts an old rule, rewrite
   the rule (newest wins) and say so in the Log line.
4. **Make numbers mechanical.** If the preference is a setting the renderer
   has (pacing, punch zoom, caption style/size/position/words per line,
   music volume, loudness, SFX on/off, shorts length...), also change it in
   `profile/style.json` (the `defaults.long|short`, `formats.<format>` or
   `captions` block it belongs to) and note `style.json: <key>` on the rule.
   Brand rules go in `brand.md` only if he changes the brand itself.
5. **Promote patterns.** Every time you file feedback, scan the Log for
   repeated `once` notes of the same kind (3 or more) and turn them into a
   rule, telling him: "I noticed you've cut X three times; I'll cut it by
   default now."
6. **Tell him what you learned**, in one line at the end of your reply:
   "Learned: <rule>" or "Logged as a one-off."

When he asks for something the tools can't do, log it under "Workflow" as a
wish so it can be built later, and say it isn't possible yet.

## Rules

- Never modify or delete source footage. Everything generated stays in
  `output/` until `deliver`.
- Only run `python -m studio ...` commands for media work; don't hand-write
  ffmpeg pipelines unless a feature is missing (then say so).
- Don't claim features that don't exist (face tracking over time, blurring,
  automatic B-roll from the internet are not implemented; brand logos are,
  through `python -m studio logo`; motion plates, through `plate` overlays
  and `python -m studio plates`; page screenshots, through `python -m studio
  capture`; his own archive as b-roll, through `python -m studio broll`).
