# Video editor

Raw footage in, publish-ready videos out. Claude Code acts as the editor:
it reads the transcript, looks at the footage, picks the story, writes the
edit and reviews its own render. A local studio (FFmpeg + faster-whisper)
does the mechanical work. Everything runs on this machine; Claude Code uses
your subscription, so there is no per-video API cost.

What you get for each video, beside the source in `<name> - edits/`:

- the main video (YouTube long-form, highlights cut or performance), with
  jump cuts, punch-in zooms, word-by-word captions, chapter cards, text pops,
  ducked background music, sound effects and -14 LUFS loudness, all in your
  brand's colours and fonts
- 0-3 vertical Shorts, but only when there's a moment strong enough to stand alone
- a thumbnail, and `publish.md` with title options, description, chapters,
  music credits, hashtags and tags

It edits the way your profile says you want (`profile/`) and learns from
every piece of feedback you give, so you never have to say the same thing twice.

## Setup (once)

Needs Node 18+ (22+ for motion plates), Python 3.10+, FFmpeg (`winget install Gyan.FFmpeg`) and Claude Code.

```powershell
npm run setup                 # Python packages, fonts, sound effects, ~150 MB royalty-free music
npm run setup -- --check      # only report what's installed
```

Optional: `python -m pip install opencv-python-headless` lets the editor
find your face automatically (better vertical crops for Shorts).

## What happens when you edit a video

Every edit goes through the same seven steps, whichever way you start it:

| # | Step | Who | What happens | Output (in `output/<project>/`) |
|---|---|---|---|---|
| 1 | **Prepare** | studio | Transcribes the video word by word (about 0.15x its length: 6 min for a 44-min video; cached, so only the first time), marks pauses, filler words ("um", "like") and restarts, and makes contact sheets of the footage. | `takes.md`, `overview-a.jpg` |
| 2 | **Read** | Claude | Reads your profile, brand, **feedback**, the format playbook, the whole transcript and the contact sheets: what the video is about, the best moments, the retakes, where your face and webcam are. | |
| 3 | **Plan** | Claude | Chooses the format and writes a plan: the hook, the story beats with source times and why each is kept, what gets cut, the length and why, the look and music, which Shorts to make, anything sensitive to check, and which of your past feedback it applied. | `plan.md` |
| 4 | **Edit** | Claude + studio | Claude writes an edit list (EDL) per video; the studio checks it and cuts pauses, fillers and restarts inside each kept part (jump cuts). | `edits/youtube.json`, `edits/short-1.json` ... |
| 5 | **Render and review** | studio + Claude | Renders each video (zooms, captions, overlays, music, sound effects, loudness), runs quality checks, then Claude looks at frames from the render and fixes what's wrong (face out of frame, captions over text...). Up to two review rounds. | `renders/<edit>/` with the video, `qa.json`, review sheets |
| 6 | **Package** | Claude + studio | Thumbnail from an expressive frame, titles, description, chapters, music credits. | `thumbnail.jpg`, `publish.md` |
| 7 | **Deliver and report** | studio + Claude | Copies the finished files beside your source (never overwriting), and writes a report: lengths, what was kept and cut, title options, flags. | `<source folder>/<project> - edits/`, `report.md` |

Your source footage is never modified or deleted.

### How long the videos are

There's no fixed length: **the content decides**. The editor keeps every
moment that earns its place and cuts the rest, so a thin recording becomes
a tight 3-minute video and a rich one can run 15-20 minutes. It never pads
to reach a "normal" length or cuts a strong moment to stay under one, and
the plan says why the video is that long.

When you do want a length, set it and it becomes a hard limit (the editor
picks the best material that fits):

```powershell
npm run edit -- "C:\...\video.mp4" --length 5-8    # between 5 and 8 minutes
npm run edit -- "C:\...\video.mp4" --length 8      # about 8 minutes
npm run edit -- "C:\...\video.mp4" --length -8     # at most 8 minutes
npm run edit -- "C:\...\video.mp4" --length 5-     # at least 5 minutes
```

In a chat, just say it ("keep it between 5 and 8 minutes"). To make a range
your default, tell it so ("my vlogs should always be 8-12 minutes"); it's
saved as a rule in `profile/feedback.md`. Shorts stay at 60 s maximum.

## Ways to use it

### 1. Fully automatic

```powershell
npm run edit -- "C:\Users\Adrian\Videos\2026-11-09 21-53-05.mp4"
```

Runs all seven steps without stopping. Use it when you trust the editor
with the video. Takes roughly transcription + 10-20 min.

### 2. Check the plan first

```powershell
npm run edit -- "C:\...\video.mp4" --review                               # steps 1-3, then stops
npm run edit -- "C:\...\video.mp4" --go                                   # approve: steps 4-7
npm run edit -- "C:\...\video.mp4" --go --notes "drop the part about X"   # approve with changes
```

Stops after the plan and prints it. Use it for important videos, or when
you want a say in the story before anything is rendered.

### 3. Talk to it (interactive)

Open Claude Code in any folder and say "edit C:\...\video.mp4", "make
highlights of ...", or "make 2 shorts from ...". It runs the same steps,
shows you the plan, and you can steer it as you go: "drop #3", "shorter",
"different music", "more zooms", "use the other take". Use it when you want
to work on the edit together.

### 4. Fix a finished edit

```powershell
npm run edit -- "C:\...\video.mp4" --fix "music too loud, cut the intro"
```

After watching the result, describe what to change. Claude changes the
edit, only the videos affected are re-rendered and delivered again (as a
new file, the old one stays), and the feedback is learned (see below).

### 5. Transcript only

```powershell
npm run transcribe -- "C:\...\video.mp4"     # -> "video - transcript.txt" beside it
```

No editing, just a timestamped transcript.

### Options

| Option | What it does |
|---|---|
| `--review` / `--go` | Stop after the plan / continue from an approved plan |
| `--length RANGE` | Length of the main video in minutes: `5-8` between, `8` about, `-8` at most, `5-` at least (default: the content decides) |
| `--notes "..."` | Instructions for this edit: "max 8 minutes", "keep it funny", "no music" (also learned) |
| `--fix "..."` | Change a finished edit (also learned) |
| `--format NAME` | Force a format: `builder`, `thinker`, `tutorial`, `vlog`, `highlights`, `music` (otherwise Claude picks) |
| `--shorts N` / `--no-shorts` | Make exactly N Shorts / none (otherwise Claude decides, 0-3) |
| `--language pt` | Force the transcription language (otherwise detected) |
| `--name NAME` | Project name (default: the file or folder name) |
| `--model NAME` | Claude model to use for the editing |
| `--no-deliver` | Keep results in `output/` only |
| `--with LIST` / `--without LIST` | Turn optional features on/off for this video: `plates`, `bubble` (see below) |
| `--default-features` | Forget this video's `--with`/`--without` and use your defaults again |

A folder, or several files, becomes one project (sources `a`, `b`, ...),
for videos recorded in parts.

## Optional features (choose per video)

Some features change the *look* of a video, so you decide when to use
them. Each has a default in `profile/style.json` (`"features"` under
`defaults.long` and `defaults.short`, and per format under `formats`):

| Feature | Default | What it is |
|---|---|---|
| `plates` | **on** (off for the `music` format) | **Motion plates**: short animated graphics rendered from HTML by [HyperFrames](https://github.com/heygen-com/hyperframes): a number counting up, a screenshot sliding in picture-in-picture, a section title, your name lower third. Used sparingly, in your brand. Needs Node.js 22+ and, the first time a plate is made, internet. Each new plate adds ~20 s of render time. |
| `bubble` | **off** | **Loom-style bubble**: on screen recordings, the screen fills the frame and your face sits in a round bubble (brand-blue ring) in the corner where your webcam was. |

To change them for **one video**:

```powershell
npm run edit -- "C:\...\video.mp4" --with bubble              # use the bubble view this time
npm run edit -- "C:\...\video.mp4" --without plates           # no motion graphics this time
npm run edit -- "C:\...\video.mp4" --with bubble --without plates
npm run edit -- "C:\...\video.mp4" --default-features         # back to your defaults
```

The choice is remembered for that video, so a later `--go` or `--fix` run
keeps it (it's stored in `output/<project>/features.json`). In a chat, just
say it: "use the Loom bubble on this one", "no graphics this time".

To change the **default for every video**, edit `profile/style.json`, e.g.
`"features": {"plates": true, "bubble": true}` under `defaults.long`, or
only for one format: `"builder": {..., "features": {"bubble": true}}`. Or
tell the editor "always use the bubble on builder videos" and it files the rule.

Fine-tuning (in style.json or one EDL, see [docs/edl.md](docs/edl.md)):

- Bubble: `"bubble": {"size": 0.34, "corner": "auto", "ring": true}`:
  size as a share of the frame's short side; corner `auto` (your webcam's
  corner) or `top-left`/`top-right`/`bottom-left`/`bottom-right`; ring
  `true` (brand blue), a colour like `"#55A67D"`, or `false`.
- Plate sounds: every plate makes a quiet entrance sound (swoosh, pop or
  whoosh, at -20 dB). `"sfx": false` in an edit silences all sound effects;
  on one plate, `"sfx": "none"` silences it and `"sfx": "ding"` swaps it.
- Plate templates live in `profile/plates/*.html` (edit them to restyle every
  future plate); `npm run studio -- plates` lists them with their settings.

### Real screenshots for plates

```powershell
npm run studio -- capture "https://your-app.com" --project "output/<project>"
```

Opens the page in a headless browser on this machine and saves screenshots
(full page and scrolled) to `output/<project>/captures/<name>/screenshots/`,
plus a contact sheet. The editor can then show one in a `screenshot` plate.
It only captures pages you give it or your own products; pages behind a
login come out as the login page. HyperFrames' optional AI image captioning
is always turned off, so nothing but the page visit leaves your machine.

### Your own footage as b-roll

```powershell
npm run studio -- broll scan                 # index ~/Videos/Content Creation (or --root <folder>); run again for new footage
npm run studio -- broll find "deep work"     # ranked clips with a contact sheet each
npm run studio -- broll note <id> --private  # never suggest this file
```

The editor indexes your recordings where they are (nothing is copied,
moved or changed), describes what's in each one, and cuts to a few seconds
of real footage when you talk about it: writing sessions, desk
timelapses, coding, your apps, music. Personal or sensitive files are
marked private and never suggested. The index lives in `assets/broll/`
and is git-ignored, so your paths and notes stay on this machine. A file
written to in the last 10 minutes is skipped (it may still be recording).
Only `Videos/Content Creation` counts as your content (the rest of `Videos` is raw
OBS recordings and other videos). Clips you set aside in its `B-roll` folder rank first, and its subfolders become
tags (`B-roll/Gaming` → "gaming"), so organising them there is all it takes.

### Always on (no setting needed)

- **No flash frames**: a jump cut can't leave a clip shorter than 4 frames
  (it borrows a few frames of the removed pause instead), very short clips
  don't punch in and out, and overlays that start or end within 3 frames of
  a cut are moved onto the cut. QA reports any that remain.

## How it learns from you

Just react to the results, any way you like: in a chat ("the intro drags",
"never put music under code", "love this short"), with `--notes` before an
edit, or with `--fix` after one. Every time, before replying, the editor:

1. **Logs it** in `profile/feedback.md`, close to your words, including
   one-off fixes ("drop #3") and praise, because those reveal patterns.
2. **Works out the general preference** behind it. If you say "always",
   "never" or "I prefer", or the same kind of note comes up twice, it becomes
   a standing rule. If it can't tell, it asks: "Should I do this in every video?"
3. **Files the rule** under a topic (story, pacing, captions, framing, music,
   Shorts, thumbnails and titles, workflow), updating an existing rule rather
   than duplicating it. When you contradict an old rule, the newest wins.
4. **Makes settings automatic.** Preferences that are a setting (pacing,
   caption size, music volume...) also go into `profile/style.json`, so the
   renderer applies them every time.
5. **Spots patterns.** After the same kind of one-off three times, it tells
   you ("you've cut X three times; I'll do it by default now") and makes it a rule.
6. **Shows what it learned**: replies end with "Learned: ...", and every new
   plan has a "From your feedback" section listing the rules it applied.

`profile/feedback.md` overrides everything else. You can read and edit it
yourself, or log a quick note without editing anything:

```powershell
npm run feedback -- "<project>" "too many zooms, love the captions"   # filed at the next edit
```

## What shapes the edit (files you can change)

| File | What it controls |
|---|---|
| `profile/feedback.md` | What you've taught it. Overrides everything below. |
| `profile/creator.md` | Who you are, your audience, voice, formats and hard rules (privacy, consent). |
| `profile/brand.md` | Your brand design system for video: colours, fonts, overlay and thumbnail rules, how titles and descriptions are worded. |
| `profile/style.json` | The numbers: colours, fonts, caption looks, pacing, zoom, music level, defaults per format. |
| `formats/*.md` | The editing playbooks: principles, then Builder, Thinker, Tutorial, Vlog, Highlights, Music, Short. |
| `scripts/*.md` | Adrian's essays and scripts for upcoming videos (git-ignored: they stay private until published); copied into `output/<project>/script-reference.md` when the footage is edited. |

## Music and sound

- `assets/music/library.json` lists the 29-track starter pack (Kevin
  MacLeod, CC BY 4.0, downloaded by setup) with moods; credits are added
  to the description automatically.
- **Your own songs**: drop files into `assets/music/own/`. They're picked
  up automatically (mood `own`); add an entry to library.json with moods so
  Claude knows when to use them.
- `npm run music` lists tracks. Sound effects (whoosh, swoosh, pop, ding,
  click) are generated into `assets/sfx/`; replace them with your own WAVs
  of the same names if you like.

## Other commands

```powershell
npm run download -- "<url>"              # download a video with yt-dlp
npm run studio -- <command> ...          # the studio directly (see below)
npm test                                 # unit tests
python tests/smoke_render.py             # full synthetic render through FFmpeg
```

Studio commands (`python -m studio ...`): `prepare`, `takes`, `frames`,
`check`, `render [--draft]`, `qa`, `thumbnail`, `publish`, `deliver`,
`music`, `sfx`, `logo`, `plates [edl]`, `capture <url>`, `broll`, `transcript`,
`feedback`. Results print as JSON.

## Under the hood

```
edit.js ─ prepare ─> output/<project>/  takes.md (transcript with pauses, fillers, restarts)
        │                                overview-a.jpg (gridded contact sheet)
        ├ claude -p (edit-video skill) ─> plan.md + edits/youtube.json, short-1.json ... (EDLs)
        ├ render + qa ─> renders/<edit>/<edit>.mp4, qa.json, review sheets
        ├ claude -p review ─> fixes EDLs (re-rendered), thumbnail.jpg, report.md
        └ publish + deliver ─> <source folder>/<project> - edits/
```

Claude only makes decisions and writes JSON; everything mechanical
(transcribing, cutting silences and fillers, rendering, captions, audio,
loudness) is plain code. The step-by-step procedure Claude follows is
`.claude/skills/edit-video/SKILL.md`; the EDL format is in
[docs/edl.md](docs/edl.md). Rendering extracts each clip once (cached, so
re-renders after a change are quick), joins them losslessly, mixes audio
(voice polish, ducked music, effects, two-pass loudnorm) and burns
captions and overlays in one final encode with the best available hardware
encoder.

## Limits (honest list)

- Face position is fixed per segment (set by Claude or the optional face
  scan); there's no moving face tracking yet.
- No blurring of on-screen secrets: they must be cut (Claude flags them).
- No automatic B-roll from the internet; image/video overlays use your files,
  and plates use screenshots of pages you name.
- Whisper can mishear music, names and mixed-language speech; Claude
  checks suspicious lines against frames, but read the report's flags.
