# Brand design system (video)

Adrian's personal brand system, applied to video. Source of truth: the
"Adrian Lobato Brand System" design system
(https://claude.ai/artifact/GBfMur6W92sf2r6UK9vWNg), synced 24 Nov 2026 from
`adrian1715/accountability-system`. The values below are wired into
`profile/style.json`, `studio/captions.py` and `studio/thumbnail.py`; if the
design system changes, update all three. `feedback.md` still overrides this.

## Colours (dark theme, the default)

| token | value | in the edit |
| --- | --- | --- |
| `background` | `#111010` | thumbnail ground, outlines and caption plates. Never pure black. |
| `foreground` | `#f1e6e2` | caption and title text (warm white, never pure white) |
| `voice` | `#6a90e2` | Adrian's voice: the active caption word, emphasis words, the keyword in a title or thumbnail, pop text, chapter labels |
| `brand-blue` | `#3e6fd9` | fills only: the lower-third plate |
| `muted-foreground` | `#a19b8f` | secondary lines: the thumbnail's supporting line |
| `card` / `border` | `#1a1918` / `#2d2b29` | plates and hairlines when needed |
| `status-published` / `brand-green` | `#55a67d` / `#3a7d5c` | means shipped or published, only |
| `status-failed` / `brand-red` | `#ff6253` / `#ff4d3d` | means missed or failed, only |

Blue is Adrian's voice; nothing decorative is blue. Red and green mean
status only: never use them for decoration, backgrounds or random emphasis.
There is no second accent colour.

## Type

- **Display**: Archivo Black, uppercase, tight leading. Titles, pop text,
  Shorts captions, thumbnail headlines, numbers.
- **Sans**: Inter (Bold in video). Long-form captions and lower thirds.
- **Mono**: JetBrains Mono, uppercase, wide tracking. Chapter labels
  (eyebrows) and the thumbnail's supporting line.

## Rules for the edit

- **One idea per frame.** Overlays are flat and calm, like the brand's
  ledger look: no glows, no gradients, no emoji, no confetti, no streak
  fireworks or hype graphics around results or misses.
- **The keyword in voice.** In titles, pops and thumbnails, mark one word
  with `*asterisks*` to set it in `voice`, the way the brand hero sets
  "Underdogs *Win*".
- **Status is a word first.** When a video reports a result, say it
  ("SHIPPED", "MISSED") in display type; colour (green/red) only backs the
  word up, never replaces it.
- **Motion is quiet.** Short fades; the only movement is the caption pop
  and the punch zoom. No bouncing overlays.
- **Essay cards** (Thinker, full screen): the `background` ground with the
  hero grid, sentences in Inter Bold in **sentence case** (the one place
  long text isn't uppercase: a sentence reads, a shout doesn't), titles
  in Archivo Black uppercase, labels and numbers in mono. One keyword in
  `voice` per card. Fades only (0.3-0.45 s), no bounces. No serif type,
  classical art or stock imagery: that is someone else's look.
- **The only texture** is the hero grid: faint `voice` hairlines at a 40px
  pitch fading in from one side (thumbnails use it automatically).

## Thumbnails

- Ground `background`; the text side fades into it. One idea per image.
- Headline in display, uppercase, `foreground`, tight leading (0.95), one
  keyword in `voice`.
- Optional supporting line (`--sub`) in mono, uppercase, `muted-foreground`.
- If a person appears it is Adrian, real and uncropped: no stock faces, no
  cut-out outlines, no exaggerated face filters.

## Words (titles, descriptions, on-screen text)

- First person, plain, honest. Say what happened, including misses. Never
  invent a result, a launch or a number.
- "Underdogs Win" is the rallying cry; "We'll Make It" the secondary motto
  (sign-offs). The community is "the Underdogs". Never write "The Underdogs
  Win Plan".
- No emoji, no exclamation-led hype, no hashtag stacks (3 relevant
  hashtags at most).
- Dates are exact and local ("Sat 12 Sep, 23:59 Irish time"); money is in
  euros.
- YouTube copy can be looser than LinkedIn copy, but the voice is always
  first person.
