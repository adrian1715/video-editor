# Music (covers, performances, production sessions)

Two very different jobs. Decide which one the footage is.

## Performance (a cover or original song played through)

- Use the **best complete take**; never cut inside a musical phrase. Cut
  points go in silences or at clear section boundaries (verse/chorus).
- `pacing: "none"` (no tightening: pauses are music), `keep_pauses: true`.
- No background music, no captions over singing (unless Adrian asks for
  lyrics), no sound effects. `voice.enhance: false` (don't compress the mix).
- A short intro is fine: title card (song, original artist "cover") over the
  first bar, or 2-4 s of him talking before playing, if it adds context.
- Loudness still normalised to -14 LUFS (linear, dynamics preserved).
- Visual variety: a gentle 1.1-1.2 zoom on a chorus or solo segment.
- Credit the original artist in the publish notes ("Cover of X by Y").

## Production / learning session (e.g. "Making Music")

This is a Builder story, so read builder.md. The speech is often fragmented
(talking to himself, counting, playing). Typical arc: the goal (song idea) →
problem (finding the key / chords) → breakthrough ("now that makes much more
sense") → playing the result. Keep musical payoffs long enough to enjoy
(5-20 s); cut the noodling between them.

Whisper transcripts of music sessions are unreliable (lyrics, chord names,
guitar noise produce gibberish). Trust frames and pauses more than words;
check suspicious lines against the video with `python -m studio frames`.
