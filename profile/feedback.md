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
- (none yet)

### Pacing and length
- (none yet)

### Captions and on-screen text
- (none yet)

### Zooms, views and framing
- (none yet)

### Music and sound
- (none yet)

### Shorts
- (none yet)

### Thumbnails, titles and descriptions
- (none yet)

### Workflow
- (none yet)

## Log

Every piece of feedback, oldest first: date, project, what he said (close to
his words), then `→` how it was read and where it went (`rule`, `style.json`,
`once`: only for that video, `approved`: he liked it as it was).
