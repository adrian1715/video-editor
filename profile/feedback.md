# Editing feedback

What Adrian has taught the editor. **This file overrides everything else**
(creator.md, brand.md, formats/, the defaults in style.json). Claude reads it
before every edit and updates it every time Adrian reacts to an edit or a plan,
following "Learn from Adrian" in `.claude/skills/edit-video/SKILL.md`.

Adrian can also write here directly, or log a note from the terminal:
`npm run feedback -- "<project>" "what to change"`.

## Standing preferences

The rules every edit follows. One line each, newest wording wins, with the
date it was last confirmed and how many times it came up. Rules that are a
number (pacing, caption size, music volume...) are also set in
`profile/style.json`, so the renderer enforces them; the line says so.

### Story and cuts
- When Adrian gives a script or content doc for a video (e.g. `script-reference.md`), it decides the structure: use it to choose takes, order segments, and write chapters, titles, description and on-screen text, and check dates, names and numbers against it. Keep only what he actually says on camera: never add doc facts as pops or text he didn't say, and when his words and the doc disagree, keep his words and flag the mismatch. (last: 2026-12-07, 3x)
- The hook is short and ends on its punch: the reaction itself (e.g. "what the fuck" + WTF), then straight into the story. The explanation behind it stays out of the hook. (last: 2026-12-08, 1x)
- Self-corrections: when he mispronounces or misspeaks a word and corrects it straight away, keep only the correction (`cut` the wrong attempt), as often as the cut stays clean. Exception: a mistake he later turns into a joke stays, since it can be funny. (last: 2026-12-07, 1x)
- A funny behind-the-scenes moment (camera setup, off-script reactions before he "starts") can open the video as a black-and-white backstage cold open (`grade: "bw"`), before the real hook. (last: 2026-12-07, 1x)
- Builder episodes follow his five beats, Idea → Attempt → Obstacle → Result → Lesson/next, with chapters named after them; stories the doc saves for their own episode are left out of the main cut (they can become Shorts). (last: 2026-12-07, 3x)

### Pacing and length
- No dead air: cut every pause, "umm", mumble and drawn-out hesitation, even inside kept segments. The renderer trims words to audible speech and `medium` pacing is tighter (max gap 0.35 s, in `studio/tighten.py`); the editor cuts every `long_words` entry that `check` lists. (last: 2026-12-07, 1x)
- Never leave him talking to the camera with nothing else happening for long: about every 10-20 s add something (a highlighted keyword pop, a logo, a cut to the screen he's describing). Exception: a serious or important moment where plain camera works better; judge it first. (last: 2026-12-07, 1x)

### Captions and on-screen text
- Lists: when he names several things in a row (features, steps, reasons), show them as a numbered on-screen list that builds as he says each one (`list` overlay). (last: 2026-12-08, 1x)
- Names and rebrands: the logo on screen matches the name he is saying; while he talks about an old name show the old logo (e.g. Unify), and switch to the new one when he says it. (last: 2026-12-08, 1x)
- Highlighted words: use `pop`s more often to stress key words and topics (not constantly), so the video stays dynamic. (last: 2026-12-07, 1x)
- Logos: when he names a well-known brand or product (Apple, Tinder, Hinge, Word, Google Play, Chrome, Gmail...), show its logo (`python -m studio logo`), mostly on the first mention, not every time. (last: 2026-12-07, 1x)
- A strong reaction (e.g. "what the fuck" at the Apple email) gets the word big in the centre of the screen (`title`, e.g. "WTF"). (last: 2026-12-07, 1x)

### Zooms, views and framing
- Camera shots are tight on him, not his bedroom: `cam` views zoom in and centre on his face (style.json: `defaults.long.cam.zoom` 1.25, `defaults.short.cam.zoom` 1.15; more crops his chin because the webcam is aimed high). (last: 2026-12-07, 1x)
- Never cut the webcam overlay in half when zooming the screen: either show all (or most) of it or none of it. The renderer enforces this; check the shot still shows the right thing when `check` says the crop moved. (last: 2026-12-07, 1x)
- Websites and apps: show the whole homepage or screen first, then zoom into details. Never open on a zoomed crop. (last: 2026-12-08, 1x)
- Browser (Chrome) pages: zoom in on the content and crop out the URL bar, tabs, bookmarks and anything personal or sensitive. (last: 2026-12-07, 1x)
- When he reacts to something on screen and then keeps explaining, cut from the screen to his camera on the reaction word and stay on camera until the end of that explanation. (last: 2026-12-07, 1x)
- Sad stretches of a story (a setback with sad music) get a darker, colder look (`grade: "sad"`) for as long as the sad music plays. (last: 2026-12-07, 1x)

### Music and sound
- A setback subplot (e.g. the Apple story) gets more dramatic music, changing on the line that opens it ("until one thing stopped"), not later. (last: 2026-12-08, 1x)

### Shorts
- Shorts use `split`: his camera always at the bottom; at the top, the screen content he's actually talking about, zoomed onto it. Never an unrelated screen; if nothing relevant is on screen, find the moment that shows it or use a pop/logo. (last: 2026-12-07, 1x)

### Thumbnails, titles and descriptions
- (none yet)

### Workflow
- Wish (not possible yet): correct caption words that Whisper mishears, especially names (Unies, Atharva, Expo, Supabase), ideally from a spelling list in the script doc. Until then, the editor works around them with pops and flags them. (last: 2026-12-07, 1x)

## Log

Every piece of feedback, oldest first: date, project, what he said (close to
his words), then `→` how it was read and where it went (`rule`, `style.json`,
`once`: only for that video, `approved`: he liked it as it was).

- 2026-12-07 [2026-12-07 19-32-53/plan] approved the plan, with: "use script-reference.md (UNIES_CONTENT_INVENTORY.docx) as the reference script; section 9 'Episode 0' (five beats, three workflow questions) decides which takes to keep, the order, chapters, titles, description and on-screen text, and the fact checks; keep only what I actually say on camera, the doc guides structure, it is not text to add" → read as a standing rule for any video with a script doc, plus the five-beat Builder shape; two new rules (Story and cuts). Applied here: rebuilt the cut into the five beats (10:43), dropped the Missed Connections chapter and the login-email story (their own episodes in the doc's backlog; kept as Shorts 3 and 2), fixed on-screen spelling to "Unies", no doc numbers added as pops, fact mismatches flagged. Caption mishears logged as a Workflow wish.
- 2026-12-07 [2026-12-07 19-32-53/review] repeated the same instruction for the render review: "use script-reference.md as the reference script; section 9 'Episode 0' (five beats Idea → Attempt → Obstacle → Result → Lesson, three workflow questions) decides takes, order, chapters, titles, description, on-screen text and fact checks; keep only what I actually say on camera" → same two Story rules confirmed (now 2x), no new rule. Applied in review: chapters, titles and description re-checked against section 9; the Apple email on screen is dated Sat 14 Nov (added to the flags; no date written on screen); no doc text added.
- 2026-12-07 [2026-12-07 19-32-53/review 2] same instruction again for the final review round: "use script-reference.md as the reference script; section 9 'Episode 0' (five beats, three workflow questions) decides takes, order, chapters, titles, description, on-screen text and fact checks; keep only what I actually say on camera" → same two Story rules confirmed (now 3x), no new rule. Applied: structure, chapters and titles unchanged (still match section 9); review fixes were framing only (YouTube 9:08 DevTools cropped out; Short 2 setup clips on full camera instead of an unrelated doc).
- 2026-12-07 [2026-12-07 19-32-53/all] after watching the finished edits: "remove captions" → read as no captions on any of this project's four deliverables (YouTube + Shorts 1-3); `once` for now (no "always", first time it came up), so style.json is unchanged and I asked whether every video should go caption-free. Likely related to the Whisper mishearings in the captions (Unified, Adarka, "war document"; see the Workflow wish). Applied: `captions.style: "none"` in all four EDLs; pops, lower thirds, chapter cards and the end title stay; caption flags removed from the publish notes, plan and report.
- 2026-12-07 [2026-12-07 19-32-53/all] after rewatching, a list of fixes: (1) still too many gaps (umm, no talking, mumbling); (2) the first camera scene is funny: open with it in black and white, like a backstage scene; (3) Apple email: switch from the email to my camera from "what the fuck", put "WTF" highlighted in the middle, stay on camera to the end of the scene; (4) mispronounced words I correct straight away: keep only the corrections, unless the mistake becomes a joke; (5) when the sad music starts in the Apple part, darker, sadder colours; (6) zoom in more on me in camera shots, too much bedroom; (7) logos for Apple, Tinder, Hinge, Word etc., mostly on first mention; (8) Chrome pages: zoom in, avoid the URL and anything sensitive; (9) shorts: my camera at the bottom, the right content on top; (10) zooms cut my camera in half: show it all (or most) or none; (11) more highlighted words, avoid long stretches of only me talking unless it's serious → he asked for all of it in future edits too, so every point is a standing rule (Story and cuts, Pacing, Captions and on-screen text, Zooms/views/framing, Shorts). New tools built for it: dead-air trimming to audible speech + tighter `medium` pacing, `long_words` in check, segment `cut` ranges, `grade` (`bw`, `sad`), `cam.zoom` with face focus (style.json), webcam-safe crops, `python -m studio logo` + image `size`. Applied to all four deliverables of this project.
- 2026-12-08 [2026-12-07 19-32-53/youtube] (1) after "what the fuck" + WTF cut straight to where I explain the idea, no Apple explanation in the hook → rule (Story and cuts); (2) list likes, modes, matches on screen → rule (Captions and on-screen text), new `list` overlay; (3) show the old Unify logo while I mention Unify, Unies when I say Unies → rule; (4) from 5:06 my voice is out of sync → editor bug, fixed in render.py (each clip's audio was up to 20 ms short and the error added up to 0.9 s), affected all four videos; (5) more dramatic music from "until one thing stopped" → rule (Music and sound), `impact-moderato`; (6) 5:29-6:46 Apple story "change the editing" → asked what: "leave it for now, I'll look into it myself and decide later", left unchanged; (7) show the homepage first before zooming → rule (Zooms, views and framing); (8) "We need Apple" with praying hands and apple emojis → `once` (emoji pops now possible).
