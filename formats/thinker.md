# Thinker (video essay)

Question something, take a position, and hand the viewer something to do
with it. Topics: creativity, focus, ambition, boredom, discipline,
technology, culture, personal experience.

The model is the long talking-head essay (Dan Koe, Craig Perry). Take their
**structure and rhythm**, never their **look**: every visual is Adrian's
brand (`profile/brand.md`) and every line is his voice (below). No serif
text on black, no classical paintings, no stock faces. A viewer should
know it is Adrian's video from any single frame.

References, by how closely to follow them:
- Dan Koe, "The Deep Work Routine That Changed My Life": roadmap, then
  numbered parts, then recap.
- Craig Perry, "How To Become Dangerously Self-Educated": cold open, then
  the problem, then the "profound idea", then a numbered plan, then a
  stacked recap.
- Dan Koe, "The One-Person Business Model" and "If You Have Multiple
  Interests…": long versions, with framework diagrams.
- Dan Koe, "How To Get Ahead Of 99% Of People": the **short** version.

## Length

- **Long (the default): about 25-35 min.** Most Thinker videos. The
  references run 21-36 min.
- **Short: about 6-12 min.** Used when the recording only has enough strong
  material for one promise and 3-5 chapters.
- The content decides, as always (principles.md): never pad to reach 25
  minutes. If the footage only supports the short cut, make the short cut
  and say why in the plan. If Adrian asked for a length, stay inside it.

## Script

Thinker videos are usually scripted from one of Adrian's essays (saved in
`scripts/`; the file to copy goes in `output/<project>/script-reference.md`).
The script decides the structure, the parts and their names, the take
order, the on-screen text, and the facts to check: names, quotes, sources
and numbers. **Only what he says on camera goes in the edit.** When he
riffs past the script, keep it if it's better (it usually is: that's the
voice). When he skips a passage, the edit skips it too. Never paste script
text on screen that he didn't say, except for quotes and source headlines
he refers to.

Recorded essays have several takes per paragraph: keep the best take,
usually the last complete one.

## Structure

**Long:**
1. **Cold open (0:00-~1:30).** The promise, a pattern, a bold claim or a
   joke that sets up the thesis. Start on the first strong sentence; no
   "hi guys", no intro.
2. **Stakes and confession.** Why it matters in real life, and where
   Adrian himself got it wrong ("trust me, I've done that a lot"). The
   honesty is the brand: keep it.
3. **Roadmap.** One or two lines previewing the 3-5 parts, shown as a
   `ledger`. If he didn't say a roadmap, don't invent one: the
   part cards carry the structure instead.
4. **Plug slot (optional, only if he recorded one).** About 2-3 min in,
   after the hook lands; 15-30 s.
5. **Parts 1 to N.** Each part: a `part` card, the claim, evidence (a story,
   a quote, history, a source), an analogy or framework, then the line
   that lands it (a `statement` with the keyword).
6. **The plan (when there is one).** Numbered steps built up on a `ledger`;
   each step goes rule, then example, then why.
7. **Recap.** The parts or steps stacked again in one `ledger`, or the
   thesis `statement` returning.
8. **Close (under ~30 s).** The final thought, the good news or the open
   question, the call to action if he said one, then his sign-off ("We'll
   make it. Underdogs win.") on its own beat.

**Short:** the promise in the first sentence, 3-5 chapters, no roadmap,
no plug, a visual beat about once a minute, a quick close and the sign-off.

## Adrian's voice (keep it, and edit for it)

He writes like a friend who has read the research and argues with you about it:
casual, profane, self-deprecating, honest, ending in hope. These devices are
the identity; protect each one:

| Device | Example | How to edit it |
|---|---|---|
| **Joke that undercuts the big claim** | "And yet, you guys couldn't make a fucking flying car." | Keep the beat before and after the punchline; a 1.2-1.4 punch zoom on the punchline. |
| **Imagined objection** | "Alright, Adrian, efficiency mode, cool, got it. But what…", "Holy shit Adrian, you sound like my mom." | A distinct shot for the objection (a stronger fixed `zoom` on that segment, or a second camera angle if there is one), then back to normal framing for the answer. Make it the running gag: the same treatment every time. |
| **Question to the viewer** | "In which case would it be harder? Please answer it honestly." | **Hold the beat**: end the question's segment 1.0-1.5 s after its last word (the pause survives tightening), and start the next segment on the answer. A `pop` of the question's keyword is optional. Never tighten these away. |
| **Two scenarios / versus** | busy day vs couch day | `versus` while he lays them out; the verdict word (beat 3) lands on the answer. |
| **Escalation** | one day, a week, a month, six months, a year | `counter` with a beat on each step; or a `pop` per step over his face with the punch zoom tightening as it escalates. |
| **Rapid-fire questions** | economy? jobs? housing? health? | One cut per question; a `ledger` building up one row per question (a beat each). |
| **Receipts** | sources, articles, memes | `receipt` with the real headline, word for word (or the `screenshot` plate for memes and posts); the links go in the description. Never a claim on screen that he didn't make. |
| **Quote from an authority** | Hopf, "Hard times create strong men…" | `quote` with the author and the book; a `cycle` when the quote is a loop (Hopf). |
| **Analogy** | storm and house, watering a garden | A `cycle`, `versus` or `statement` when the analogy has a shape; otherwise hold on his face. |
| **Mirrored line** | "heaven until it becomes hell" / "hell until it becomes heaven" | Land the second half with the same treatment as the first, so the mirror is visible. |
| **Thesis line** | "You keep what you maintain." | `statement` with the keyword in voice blue. It can return at the recap. |
| **Sign-off** | "We'll make it. Underdogs win." | Its own beat at the very end; never cut, never rushed. |

Swearing stays: it's his voice. Flag ⚠️ strong profanity in the first
~10 s (YouTube can limit ads); let him decide.

## Rhythm

- **Cut tight**: pacing `essay` (style.json). The references all talk at
  190-215 words a minute with almost no dead air. The exceptions are the
  held question beats and the punchlines above, plus `keep_pauses` on a
  genuinely emotional moment.
- **The screen leaves his face regularly**: a visual beat (card, list,
  receipt, quote, framework) about every 30-60 s in the argument, and every
  10-20 s in the plan and the rapid-fire stretches. No more than ~60 s of
  face without one. While a full-screen visual is up, his voice keeps going.
- Punch zoom alternates on jump cuts (automatic, subtle in this format);
  stronger zooms only on punchlines and objections.
- A `part` card per part, plus a hidden `chapter` (`show: false`) so it becomes a YouTube chapter.

## Look

Everything from `profile/brand.md`: ground `#111010`, warm-white text,
**one keyword in voice blue**, Archivo Black for display lines, Inter for
sentences, JetBrains Mono for labels and numbers, quiet fades. One idea
per frame. Red and green only for status.

B-roll is **his own proof**, not stock: screen recordings, his projects
and builds, his accountability system, clips from past videos, photos,
real headlines. A portrait or archive image only when he names a real
person or event. Find it with `python -m studio broll find <topic>`: his
desk and library timelapses for deep work and discipline, the writing
sessions for essays (the Lazy Brain essay was recorded being written),
VS Code sessions for coding, his Producer app for focus and distraction,
music sessions for creative work. Cut to it for 2-4 s as a full-frame
`video` overlay while he keeps talking (the TimeLaps sessions are real
time: play them at `speed` 20-60 so the work visibly moves); about one b-roll beat every
1-2 minutes, between the cards, not on top of them.

**The essay cards** (plates, docs/edl.md): `part` for each part (with a
hidden `chapter`), `statement` for the line that lands a point, `quote`,
`versus`, `counter`, `ledger` (roadmap, plan, rapid-fire questions,
recap), `cycle` (loops and vicious circles) and `receipt` (real headlines).
Give every card that builds `beats` on his words. Keep `pop` for short
punches over his face and `image`/`screenshot` for his own proof.
Two full-screen cards never touch: his face comes back between them, even
for a few seconds.

## Sound

- **No captions** (the references don't use them; style.json turns them
  off for Thinker).
- Music: reflective, calm or cinematic, low (-28 dB) and steady; change
  track between parts, not inside them. Silence under the most personal
  moments is fine.
- SFX: a quiet whoosh on chapter cards only.

## Titles

The question itself, the promise, or a provocative answer to it ("The
Easier Life Gets, The Weaker We Become"). First person, honest, no hype;
one keyword in voice on the thumbnail.

## Shorts from Thinker

One observation, joke or quiz that stands alone with its setup (the busy-day vs
couch-day quiz, the perfect-day escalation). Vertical, bold captions, the
answer as the payoff.
