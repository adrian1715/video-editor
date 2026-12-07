# Video editor

Raw footage in, publish-ready videos out. Claude Code acts as the editor:
it reads the transcript, looks at the footage, picks the story, writes the
edit and reviews its own render. A local studio (FFmpeg + faster-whisper)
does the mechanical work. Everything runs on this machine; Claude Code uses
your subscription, so there is no per-video API cost.

What you get for each video, beside the source in `<name> - edits/`:

- the main video (YouTube long-form, highlights cut or performance), with
  jump cuts, punch-in zooms, word-by-word captions, chapter cards, text pops,
  ducked background music, sound effects and -14 LUFS loudness
- 0-3 vertical Shorts, but only when there's a moment strong enough to stand alone
- a thumbnail, and `publish.md` with title options, description, chapters,
  music credits, hashtags and tags

It edits the way your profile says you want (`profile/`) and learns from your
feedback.

## Setup (once)

Needs Node 18+, Python 3.10+, FFmpeg (`winget install Gyan.FFmpeg`) and Claude Code.

```powershell
npm run setup                 # Python packages, fonts, sound effects, ~150 MB royalty-free music
```

Optional: `python -m pip install opencv-python-headless` lets prepare find
your face automatically for vertical crops.

## Edit a video

```powershell
npm run edit -- "C:\Users\Adrian\Videos\2026-11-09 21-53-05.mp4"            # fully automatic
npm run edit -- "C:\...\video.mp4" --review                                  # stop after the plan
npm run edit -- "C:\...\video.mp4" --go --notes "drop the part about X"      # continue after reading it
```

Options: `--format builder|thinker|tutorial|vlog|highlights|music`,
`--shorts N` / `--no-shorts`, `--notes "max 8 minutes, keep it funny"`,
`--name`, `--language pt`, `--model`, `--no-deliver`. A folder (or
several files) becomes one project with sources `a`, `b`, ...

First run on a video transcribes it (about 0.15x its length on this laptop: 6 min for a 44-min video; cached
afterwards). Then Claude plans and writes the edit, the studio renders it,
Claude reviews the review sheets and fixes problems (up to two rounds), and
the results are delivered.

Prefer to work interactively? Open Claude Code in this folder and say
"edit C:\...\video.mp4" (or "make highlights of ..."). It follows the same
`edit-video` skill, shows you the plan, and takes changes like "drop #3",
"shorter", "different music", "more zooms".

## Teach it your taste

- `profile/creator.md`: who you are, audience, voice, formats, hard rules.
- `profile/brand.md`: the brand design system for video (colours, type,
  overlay, thumbnail and wording rules), from the Adrian Lobato Brand System
- `profile/style.json`: colours, fonts, caption looks, pacing, zoom, music
  level, per-format defaults.
- `profile/feedback.md`: your reactions; the newest win. Add one with
  `npm run feedback -- "<project>" "too many zooms, love the captions"`, or
  just tell Claude in a session.
- `formats/*.md`: the editing playbooks (principles, Builder, Thinker,
  Tutorial, Vlog, Highlights, Music, Short).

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
npm run transcribe -- "video.mp4"        # transcript only -> "video - transcript.txt" beside it
npm run download -- "<url>"              # download a video with yt-dlp
npm run studio -- <command> ...          # the studio directly (see below)
npm test                                 # unit tests
python tests/smoke_render.py             # full synthetic render through FFmpeg
```

Studio commands (`python -m studio ...`): `prepare`, `takes`, `frames`,
`check`, `render [--draft]`, `qa`, `thumbnail`, `publish`, `deliver`,
`music`, `sfx`, `transcript`, `feedback`. Results print as JSON.

## How it works

```
edit.js ─ prepare ─> output/<project>/  takes.md (transcript with pauses, fillers, restarts)
        │                                overview-a.jpg (gridded contact sheet)
        ├ claude -p (edit-video skill) ─> plan.md + edits/youtube.json, short-1.json ... (EDLs)
        ├ render + qa ─> renders/<edit>/<edit>.mp4, qa.json, review sheets
        ├ claude -p review ─> fixes EDLs (re-rendered), thumbnail.jpg, report.md
        └ publish + deliver ─> <source folder>/<project> - edits/
```

The EDL format is documented in [docs/edl.md](docs/edl.md). Rendering
extracts each clip once (cached by content, so re-renders after a change are
quick), joins them losslessly, mixes audio (voice polish, ducked music,
effects, two-pass loudnorm) and burns captions/overlays in one final encode
with the best available hardware encoder.

## Limits (honest list)

- Face position is fixed per segment (set by Claude or the optional face
  scan); there's no moving face tracking yet.
- No blurring of on-screen secrets: they must be cut (Claude flags them).
- No automatic B-roll from the internet; image/video overlays use your files.
- Whisper can mishear music, names and mixed-language speech; Claude
  checks suspicious lines against frames, but read the report's flags.
