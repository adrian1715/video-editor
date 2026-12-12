# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Autonomous video editor for Adrian Lobato's channel. Claude is the editor
(editorial decisions); the Python package `studio/` does the mechanical work
(FFmpeg + faster-whisper). Node scripts are thin launchers. No build step,
no npm dependencies.

## Editing a video

When asked to edit, cut, make highlights/shorts of, trim or transcribe a
video, use the `edit-video` skill (`.claude/skills/edit-video/SKILL.md`) and
follow it exactly. It reads `profile/creator.md`, `profile/feedback.md`
(overrides everything), `profile/brand.md` (the brand design system for
video), `formats/principles.md` + the format recipe, and
`docs/edl.md`. Run media work only through `python -m studio ...`. Never
modify or delete source footage; working files go in `output/<project>/`
(git-ignored) and finished files are delivered to
`<source folder>/<project> - edits/`.

## Commands

```powershell
npm test                                           # unit tests (python -m unittest discover -s tests -t .)
python -m unittest tests.test_tighten -v           # one module
python -m unittest tests.test_timeline.SnapTests.test_end_inside_word_includes_it
python tests/smoke_render.py                       # real FFmpeg render of synthetic footage; exits 1 on QA problems
npm run setup                                      # deps, fonts, sfx, starter music (setup -- --check to only report)
npm run edit -- "<video>" [--review|--go] [--length 5-8] [--notes ...] [--fix ...]   # full pipeline via headless Claude Code
python -m studio <prepare|takes|frames|check|render|qa|thumbnail|publish|deliver|music|sfx|logo|plates|capture|broll|transcript|feedback> ...
```

Set `STUDIO_OUTPUT` to redirect `output/` (the smoke test uses a temp dir).
`STUDIO_ENCODER` forces an encoder; the auto-detected one is cached in
`output/.cache/encoder.json`. Whisper settings: `WHISPER_MODEL`,
`WHISPER_DEVICE`, `WHISPER_BEAM`.

## Architecture

- **Division of labour.** Claude writes an EDL per deliverable
  (`output/<project>/edits/<id>.json`): segments in output order with
  *source* times, views, overlays, music cues, publish metadata. Everything
  derived (fine cuts, output times, captions) is computed, never written
  by hand.
- **Defaults cascade** (`edl.load`): `profile/style.json` `defaults.long|short`
  (by aspect) → `formats.<format>` → the EDL itself (`deep_merge`; dicts
  merge, other values replace) → `output/<project>/features.json` (only the
  `features` switches, written by `edit.js --with/--without`). Optional
  features (`edl.FEATURES`: `plates`, `bubble`) are checked with
  `edl.feature()`; `validate` rejects a plate or bubble view whose feature is off.
- **Flash frames** (`edl.steady_pieces`, `edl.steady_span`): jump-cut clips
  under `MIN_CLIP_FRAMES` grow into the removed gap, clips under
  `HOLD_ZOOM_FRAMES` don't toggle the punch zoom, and overlay edges within
  `FLASH_FRAMES` of a cut snap onto it (render and captions both).
- **Timeline** (`edl.build_timeline`): trim words to audible speech
  (`silence.voiced_words`, levels cached in `output/.cache/silences/`) →
  snap segment edges to word boundaries → `tighten.tighten` splits each segment into jump-cut clips (removes pauses
  over the pacing's `max_gap`, language-aware fillers from `speech.FILLERS`,
  restarts from `speech.restart_marks`, and the EDL's `cut` ranges) → durations quantized to whole
  frames → punch zoom alternates on every other clip. `edl.to_output` maps
  source → output time (snapping forward out of removed gaps); captions,
  overlays, chapters and SFX all use it.
- **Render** (`render.py`): per-clip extraction (framing filter from
  `layout.clip_filter`, 30 ms audio fades, libx264 intermediates in MKV with
  PCM) cached in `renders/.clips/` by a hash of source fingerprint + times +
  filter (bump `CLIP_FORMAT` when extraction changes) → video joined by the
  concat demuxer, audio by `render.join_audio` (sample-exact per clip, or the
  voice drifts) →
  `audio.mix` (voice chain, music with sidechain ducking, SFX) →
  two-pass `audio.loudnorm` → final encode with the ASS file from
  `captions.build` applied last (captions and text overlays are all ASS
  events; image/video overlays are FFmpeg overlays before it).
- **Layout math** is all normalized 0-1 coordinates: `camera`/`screen`
  boxes and `face`/`focus` points; `layout.cover_crop` always covers the
  output (no bars) except view `fit`. `layout.framing` also zooms `cam`
  shots onto the face (`cam.zoom`) and moves screen crops so the webcam
  overlay is never half in frame; per-segment `grade` adds a colour grade.
- **Motion plates** (`plates.py`): `plate` overlays are HTML compositions
  (brand templates in `profile/plates/`, or per-project files) filled with
  `{{placeholders}}` and rendered by HyperFrames (`npx hyperframes@<pinned>
  render --format webm`, needs Node.js 22+) to transparent WebM, cached in
  `output/.cache/plates/` by content hash (bump `PLATE_FORMAT` when the
  build changes). The renderer feeds every `.webm` overlay through the
  libvpx decoder when the codec is VP9/VP8: FFmpeg's native decoders drop
  alpha. A plate's `beats` (source or output seconds) reach the template as
  `params.beats`, seconds after the plate starts (`plates.timed`, called by
  `render.plate_overlay`), so build-up steps land on the cut's timing.
  `plates.SOUNDS` gives each template its entrance effect;
  `plates.capture` wraps `hyperframes capture --skip-vision` and deletes the
  agent instruction files it writes into the capture folder.
- **Bubble view** (`layout.framing`/`clip_filter`): screen crop moved off
  the webcam (`exclude_camera`), face cropped square from the camera box and
  masked to a circle with `geq` + `alphamerge` (optional brand ring), placed
  in the webcam's corner unless `bubble.corner` says otherwise.
- **B-roll library** (`broll.py`): an index of Adrian's own footage
  (default `~/Videos/Content Creation`, his organised creative footage; the rest
  of `~/Videos` is raw OBS recordings and other videos; files are never copied or changed) in
  `assets/broll/library.json` (git-ignored: his paths and notes) with a
  12-frame sheet per file. Tags come from folder and file names; the
  editor adds descriptions and `private` flags (`broll note`). Rescans keep
  notes (files are matched by path, then fingerprint; a moved file's path tags
  are rebuilt), drop entries outside the roots, skip files written in
  the last 10 minutes (still recording) and mark vanished files `missing`.
  Clips go into an edit as muted `video` overlays.
- **Logos** (`logos.py`): Wikidata P154 → Wikimedia image → brand-coloured
  card in `assets/logos/` (git-ignored), used as `image` overlays.
- **Orchestration** (`edit.js`): prepare → `claude -p` with a restricted
  tool allowlist (`Bash(python -m studio *)` + file tools) to write
  plan/EDLs → render + QA → review passes (re-render only EDLs whose hash
  changed, max 2 rounds) → publish + deliver. Long jobs (transcription,
  rendering) run in Node, not inside Claude's Bash, to avoid tool timeouts.
- **Caches:** transcripts by file fingerprint + model + language in
  `output/.cache/transcripts/`; per-project words in `sources/<id>.words.json`.
- Music index `assets/music/library.json`: entries without `file` are the
  starter pack (`audio.with_defaults` fills path/URL/credit); untagged files
  in `assets/music/own/` are auto-included. Fonts/SFX/music are downloaded
  or generated by setup and git-ignored.

## Conventions

- Python: standard library + Pillow/numpy/faster-whisper only (OpenCV
  optional, imported lazily in `faces.py`). Readable code: no dense one-liners.
- Subprocesses always use argument lists, never a shell. Paths inside
  FFmpeg filter strings go through `media.filter_path`.
- `studio` commands print JSON on stdout, progress on stderr.
- Commit messages: short, lowercase descriptions (e.g. `adding transcribe mode`).
