"""Jump-cut tightening: remove dead air, fillers and restarts inside a segment.

Claude chooses *what* to keep (segments). Tightening decides the fine cuts
inside each segment from word timestamps, so every cut lands between words.
"""
from . import speech

PACING = {
    # max_gap: longest pause left in; pad_in/pad_out: air kept before/after speech.
    'fast': {'max_gap': 0.30, 'pad_in': 0.10, 'pad_out': 0.12},
    'medium': {'max_gap': 0.45, 'pad_in': 0.12, 'pad_out': 0.16},
    'relaxed': {'max_gap': 0.80, 'pad_in': 0.15, 'pad_out': 0.25},
}
MIN_CLIP = 0.5      # never produce clips shorter than this (they flicker)
MERGE_GAP = 0.08    # cuts that would remove less than this are not worth making


def tighten(words, start, end, pacing='medium', language='en', fillers=True, restarts=True):
    """Return [(clip_start, clip_end)] covering the speech in [start, end].

    The first clip starts at `start` and the last ends at `end` (the editor's
    chosen boundaries are respected); only the inside is tightened.
    """
    if pacing in (None, 'none') or pacing not in PACING:
        return [(start, end)]
    p = PACING[pacing]
    inside = [w for w in words if w['end'] > start + 0.01 and w['start'] < end - 0.01]
    if not inside:
        return [(start, end)]
    restart_set = speech.restart_marks(inside) if restarts else set()
    keep = [not ((fillers and speech.is_filler(w, language)) or i in restart_set) for i, w in enumerate(inside)]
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
    return _enforce_min_length([(max(start, s), min(end, e)) for s, e in clips if e > s])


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


def _enforce_min_length(clips):
    """Merge clips shorter than MIN_CLIP into a neighbour (keeping the gap between them)."""
    clips = [list(c) for c in clips]
    i = 0
    while len(clips) > 1 and i < len(clips):
        if clips[i][1] - clips[i][0] >= MIN_CLIP:
            i += 1
            continue
        if i + 1 < len(clips):
            clips[i + 1][0] = clips[i][0]
        else:
            clips[i - 1][1] = clips[i][1]
        del clips[i]
    return [tuple(c) for c in clips]


def stats(segment_span, clips):
    kept = sum(e - s for s, e in clips)
    return {'removed': round(segment_span - kept, 2), 'cuts': len(clips) - 1}
