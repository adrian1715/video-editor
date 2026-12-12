"""Jump-cut tightening: remove dead air, fillers and restarts inside a segment.

Claude chooses *what* to keep (segments). Tightening decides the fine cuts
inside each segment from word timestamps, so every cut lands between words.
"""
from . import speech

PACING = {
    # max_gap: longest pause left in; pad_in/pad_out: air kept before/after speech.
    'fast': {'max_gap': 0.30, 'pad_in': 0.10, 'pad_out': 0.12},
    'medium': {'max_gap': 0.35, 'pad_in': 0.10, 'pad_out': 0.14},
    # Video essays (Thinker): as tight as fast, with a little more air after each phrase.
    # Held beats (a question to the viewer) are kept by ending the segment after the pause.
    'essay': {'max_gap': 0.30, 'pad_in': 0.10, 'pad_out': 0.16},
    'relaxed': {'max_gap': 0.80, 'pad_in': 0.15, 'pad_out': 0.25},
}
MIN_CLIP = 0.5      # never produce clips shorter than this (they flicker)
MERGE_GAP = 0.08    # cuts that would remove less than this are not worth making
LONG_GAP = 1.0      # a short clip is never merged across a pause longer than this


def tighten(words, start, end, pacing='medium', language='en', fillers=True, restarts=True, drop=None):
    """Return [(clip_start, clip_end)] covering the speech in [start, end].

    The first clip starts at `start` and the last ends at `end` (the editor's
    chosen boundaries are respected); only the inside is tightened.
    `drop`: [(start, end)] source ranges the editor cut out (a mispronounced
    word before its correction); words centred inside them are removed even
    when pacing is 'none'.
    """
    drop = [tuple(r) for r in drop or []]
    if pacing in (None, 'none') or pacing not in PACING:
        if not drop:
            return [(start, end)]
        # Untightened, but the editor's cuts still apply.
        p = {'max_gap': float('inf'), 'pad_in': 0.08, 'pad_out': 0.08}
        fillers = restarts = False
    else:
        p = PACING[pacing]
    inside = [w for w in words if w['end'] > start + 0.01 and w['start'] < end - 0.01]
    if not inside:
        return [(start, end)]
    restart_set = speech.restart_marks(inside) if restarts else set()
    keep = [not ((fillers and speech.is_filler(w, language)) or i in restart_set or _dropped(w, drop))
            for i, w in enumerate(inside)]
    if not any(keep):
        return [(start, end)]

    # Walk kept words; open a new clip when a long pause or removed words sit between two kept words.
    clips = []
    kept = [w for w, k in zip(inside, keep) if k]
    removed_between = _removed_between(inside, keep)
    # Leading/trailing fillers ("Um, so...") are trimmed off the segment edges too.
    first_kept, last_kept = keep.index(True), len(keep) - 1 - keep[::-1].index(True)
    clip_start = start
    if first_kept > 0:
        clip_start = max(start, kept[0]['start'] - p['pad_in'], inside[first_kept - 1]['end'])
    if last_kept < len(inside) - 1:
        end = min(end, kept[-1]['end'] + p['pad_out'], inside[last_kept + 1]['start'])
    for i in range(len(kept) - 1):
        a, b = kept[i], kept[i + 1]
        gap = b['start'] - a['end']
        if gap > p['max_gap'] or removed_between[i]:
            # Split the silence: keep a little air after a and before b, never overlapping.
            out_pad = min(p['pad_out'], gap / 2)
            in_pad = min(p['pad_in'], gap / 2)
            cut_out, cut_in = a['end'] + out_pad, b['start'] - in_pad
            if removed_between[i]:
                # Don't let padding pull a removed filler back in.
                first_removed, last_removed = removed_between[i]
                cut_out = min(cut_out, max(a['end'], first_removed['start']))
                cut_in = max(cut_in, min(b['start'], last_removed['end']))
            if cut_in - cut_out >= MERGE_GAP:
                clips.append([clip_start, cut_out])
                clip_start = cut_in
    clips.append([clip_start, end])
    clips = [(max(start, s), min(end, e)) for s, e in clips if e > s]
    return _enforce_min_length(clips, inside, removed=[w for w, k in zip(inside, keep) if not k])


def _dropped(word, ranges):
    middle = (word['start'] + word['end']) / 2
    return any(a <= middle <= b for a, b in ranges)


def _removed_between(inside, keep):
    """For each consecutive pair of kept words: (first, last) removed word between them, or None."""
    result, pending = [], []
    seen_kept = False
    for w, k in zip(inside, keep):
        if k:
            if seen_kept:
                result.append((pending[0], pending[-1]) if pending else None)
            pending, seen_kept = [], True
        elif seen_kept:
            pending.append(w)
    return result


def _enforce_min_length(clips, words=(), removed=()):
    """Make clips shorter than MIN_CLIP (they flicker) long enough.

    First grow the clip into the silence around it (never into a word). If it is
    still short, merge it into a neighbour, unless that would bring back a removed
    word or a long pause: then a short clip is the lesser evil and it stays.
    """
    clips = [list(c) for c in clips]
    i = 0
    while len(clips) > 1 and i < len(clips):
        clip = clips[i]
        if clip[1] - clip[0] >= MIN_CLIP:
            i += 1
            continue
        _grow_into_silence(clips, i, words)
        if clip[1] - clip[0] >= MIN_CLIP:
            i += 1
            continue
        neighbour = i + 1 if i + 1 < len(clips) else i - 1
        a, b = sorted((i, neighbour))
        gap = (clips[a][1], clips[b][0])
        if gap[1] - gap[0] > LONG_GAP or any(gap[0] < (w['start'] + w['end']) / 2 < gap[1] for w in removed):
            i += 1
            continue
        clips[a][1] = clips[b][1]
        del clips[b]
        i = a
    return [tuple(c) for c in clips]


def _grow_into_silence(clips, i, words):
    clip = clips[i]
    need = MIN_CLIP - (clip[1] - clip[0])
    after_limit = clips[i + 1][0] if i + 1 < len(clips) else clip[1]
    before_limit = clips[i - 1][1] if i > 0 else clip[0]
    next_word = min((w['start'] for w in words if w['start'] >= clip[1] - 0.001), default=after_limit)
    prev_word = max((w['end'] for w in words if w['end'] <= clip[0] + 0.001), default=before_limit)
    grow_end = max(0.0, min(need, min(after_limit, next_word) - clip[1]))
    clip[1] += grow_end
    need -= grow_end
    grow_start = max(0.0, min(need, clip[0] - max(before_limit, prev_word)))
    clip[0] -= grow_start


def stats(segment_span, clips):
    kept = sum(e - s for s, e in clips)
    return {'removed': round(segment_span - kept, 2), 'cuts': len(clips) - 1}
