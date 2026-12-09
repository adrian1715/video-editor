"""Edit decision lists: load, fill defaults, validate, and build the output timeline.

An EDL (output/<project>/edits/<id>.json) is what Claude writes. Times in it are
*source* seconds. The timeline is the list of clips actually rendered, after
snapping to word boundaries and tightening; it maps source time -> output time
for captions, overlays and chapters. See docs/edl.md for the format.
"""
import copy
import math
from pathlib import Path

from . import layout, media, project as projects, silence, tighten

STYLE_FILE = media.ROOT / 'profile' / 'style.json'
VIEWS = {'full', 'cam', 'screen', 'split', 'fit'}
ASPECTS = {'16:9': (16, 9), '9:16': (9, 16), '1:1': (1, 1), '4:5': (4, 5)}
OVERLAY_TYPES = {'title', 'pop', 'chapter', 'lower', 'image', 'video', 'list'}
TRANSITIONS = {'cut', 'whoosh', 'fade'}


def style():
    return media.read_json(STYLE_FILE)


def deep_merge(base, override):
    result = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def load(path):
    """Read an EDL and resolve it against style defaults. Returns (edl, project)."""
    path = Path(path)
    raw = media.read_json(path)
    project = projects.load(path.parent.parent if path.parent.name == 'edits' else path.parent)
    s = style()
    aspect = raw.get('aspect') or ('9:16' if raw.get('kind') == 'short' else '16:9')
    kind = raw.get('kind') or ('short' if ASPECTS.get(aspect, (16, 9))[0] < ASPECTS.get(aspect, (16, 9))[1] else 'long')
    edl = deep_merge(s['defaults'][kind], s.get('formats', {}).get(raw.get('format', ''), {}))
    edl = deep_merge(edl, raw)
    edl.update(id=path.stem, kind=kind, aspect=aspect, path=str(path))
    edl.setdefault('title', path.stem)
    return edl, project


def output_size(edl):
    """Output width/height: the short side is `resolution` (default 1080), even numbers."""
    a, b = ASPECTS[edl['aspect']]
    short = int(edl.get('resolution', 1080))
    w, h = (short * a / b, short) if a >= b else (short, short * b / a)
    return int(round(w / 2) * 2), int(round(h / 2) * 2)


def output_fps(edl, project):
    if edl.get('fps'):
        return float(edl['fps'])
    rates = [s.get('fps', 30) for s in project['sources'].values() if s.get('has_video')]
    return media.standard_fps(max(rates) if rates else 30)


def validate(edl, project):
    """Return (errors, warnings). Errors make the EDL unrenderable."""
    errors, warnings = [], []
    if edl['aspect'] not in ASPECTS:
        errors.append(f'aspect must be one of {", ".join(ASPECTS)}')
    segments = edl.get('segments') or []
    if not segments:
        errors.append('segments is empty')
    for i, seg in enumerate(segments):
        where = f'segment {i + 1}'
        sid = seg.get('src', 'a')
        if sid not in project['sources']:
            errors.append(f'{where}: unknown src "{sid}"')
            continue
        duration = project['sources'][sid]['duration']
        start, end = seg.get('start'), seg.get('end')
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (start, end)):
            errors.append(f'{where}: start/end must be numbers (source seconds)')
            continue
        if not 0 <= start < end <= duration + 0.05:
            errors.append(f'{where}: needs 0 <= start < end <= {duration:.2f}')
        if end - start < 0.8:
            warnings.append(f'{where}: only {end - start:.2f}s long')
        view = seg.get('view', 'full')
        if view not in VIEWS:
            errors.append(f'{where}: view must be one of {", ".join(sorted(VIEWS))}')
        if view in ('cam', 'split') and not seg.get('camera') and sid not in (edl.get('camera') or {}):
            errors.append(f'{where}: view "{view}" needs camera.{sid} (or a segment "camera") = [x, y, w, h] normalized webcam box')
        for box_kind in ('camera', 'screen'):
            box = seg.get(box_kind)
            if box is not None and not _valid_box(box):
                errors.append(f'{where}: {box_kind} must be [x, y, w, h] with values 0-1')
        if seg.get('grade') not in (None, 'none', *layout.GRADES):
            errors.append(f'{where}: grade must be one of {", ".join(sorted(layout.GRADES))} (or omitted)')
        for r in seg.get('cut') or []:
            if not (isinstance(r, list) and len(r) == 2 and all(isinstance(v, (int, float)) for v in r) and r[0] < r[1]):
                errors.append(f'{where}: cut must be a list of [start, end] source-second ranges')
            elif not (start <= r[0] and r[1] <= end):
                warnings.append(f'{where}: cut {r} is outside the segment ({start}-{end}), so it does nothing')
        if seg.get('transition', 'cut') not in TRANSITIONS:
            errors.append(f'{where}: transition must be one of {", ".join(sorted(TRANSITIONS))}')
        for j, other in enumerate(segments[:i]):
            if other.get('src', 'a') == sid and other.get('start', 0) < end and start < other.get('end', 0):
                warnings.append(f'{where} overlaps segment {j + 1} (same footage used twice)')
    for i, ov in enumerate(edl.get('overlays') or []):
        if ov.get('type') not in OVERLAY_TYPES:
            errors.append(f'overlay {i + 1}: type must be one of {", ".join(sorted(OVERLAY_TYPES))}')
        if 'at' not in ov and 'out' not in ov:
            errors.append(f'overlay {i + 1}: needs "at" (source seconds, with "src") or "out" (output seconds)')
        if ov.get('type') == 'list' and not (ov.get('items') and all(item.get('text') for item in ov['items'])):
            errors.append(f'overlay {i + 1}: a list needs "items": [{{"text": "...", "at": source seconds}}]')
        if ov.get('type') == 'image' and ov.get('size') is not None and not 0.05 <= float(ov['size']) <= 1:
            errors.append(f'overlay {i + 1}: size is a share of the output width, 0.05-1')
        if ov.get('type') in ('image', 'video') and not Path(ov.get('file', '')).exists():
            errors.append(f'overlay {i + 1}: file not found: {ov.get("file")}')
    for box_kind in ('camera', 'screen'):
        for sid, box in (edl.get(box_kind) or {}).items():
            if not _valid_box(box):
                errors.append(f'{box_kind}.{sid} must be [x, y, w, h] with values 0-1')
    return errors, warnings


def _valid_box(box):
    return (isinstance(box, list) and len(box) == 4 and all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in box)
            and box[2] > 0 and box[3] > 0 and box[0] + box[2] <= 1.001 and box[1] + box[3] <= 1.001)


def snap(words, t, edge):
    """Move a cut point that falls inside a word to the word boundary (never cut a word)."""
    for w in words:
        if w['start'] < t < w['end']:
            into = (t - w['start']) / (w['end'] - w['start'])
            if edge == 'start':   # include the word unless the cut is already near its end
                return w['start'] if into < 0.7 else w['end']
            return w['end'] if into > 0.3 else w['start']   # end: include the word once it has begun
    return t


def build_timeline(edl, project):
    """Snap, tighten and frame-quantize every segment into output clips."""
    fps = output_fps(edl, project)
    punch = (edl.get('zoom') or {}).get('punch') or 1.0
    clips, out_time, notes = [], 0.0, []
    voiced = {}
    for index, seg in enumerate(edl['segments']):
        sid = seg.get('src', 'a')
        source = project['sources'][sid]
        if sid not in voiced:
            # Words trimmed to audible speech, so pauses whisper folded into words are cut too.
            quiet = silence.quiet_ranges(source) if edl.get('dead_air', True) else []
            voiced[sid] = silence.voiced_words(projects.words(project, sid), quiet)
        words = voiced[sid]
        start, end = snap(words, seg['start'], 'start'), snap(words, seg['end'], 'end')
        end = min(end, source['duration'])
        if (start, end) != (seg['start'], seg['end']):
            notes.append(f'segment {index + 1}: snapped to word boundaries {start:.2f}-{end:.2f}')
        pacing = seg.get('pacing', edl.get('pacing', 'medium'))
        language = source.get('language') or 'en'
        cuts = [(snap(words, a, 'start'), snap(words, b, 'end')) for a, b in seg.get('cut') or []]
        if seg.get('keep_pauses'):
            pacing = 'none'
        pieces = tighten.tighten(words, start, end, pacing, language, drop=cuts)
        for piece_index, (s, e) in enumerate(pieces):
            frames = round((e - s) * fps)
            if frames < 1:
                continue
            zoom = seg.get('zoom')
            if zoom is None:
                # Alternate framing on every jump cut (classic punch-in), starting wide each segment.
                zoom = punch if piece_index % 2 == 1 else 1.0
            clips.append({
                'segment': index, 'src': sid, 'start': round(s, 3), 'end': round(s + frames / fps, 3),
                'out': round(out_time, 4), 'duration': round(frames / fps, 4),
                'view': seg.get('view', 'full'), 'focus': seg.get('focus'), 'zoom': float(zoom),
                'camera': seg.get('camera'), 'screen': seg.get('screen'), 'grade': seg.get('grade'),
                'transition': seg.get('transition', 'cut') if piece_index == 0 else 'cut',
            })
            out_time += frames / fps
    size = output_size(edl)
    for clip in clips:
        if layout.framing(clip, edl, project['sources'][clip['src']], size)['moved']:
            clip['framing_moved'] = True
    hesitations = {}
    for index, seg in enumerate(edl['segments']):
        sid = seg.get('src', 'a')
        mine = [c for c in clips if c['segment'] == index]
        long_words = [w for w in voiced.get(sid, []) if w['text'] and _hesitation(w)
                      and any(c['start'] <= (w['start'] + w['end']) / 2 <= c['end'] for c in mine)]
        if long_words:
            hesitations[index] = long_words
    return {'fps': fps, 'size': size, 'duration': round(out_time, 3), 'clips': clips, 'notes': notes,
            'hesitations': {str(k): [[w['start'], w['end'], w['text']] for w in v] for k, v in hesitations.items()}}


def _hesitation(word):
    """A word held far longer than it takes to say: usually a drawn-out "sooo" or a mumble whisper folded in."""
    duration = word['end'] - word['start']
    return duration > 1.0 and duration > 0.35 + 0.12 * len(word['text'])


def to_output(timeline, src, t, snap_forward=True):
    """Map a source time to output time. Times inside a removed gap snap to the next kept moment."""
    best = None
    for clip in timeline['clips']:
        if clip['src'] != src:
            continue
        if clip['start'] <= t <= clip['end']:
            return clip['out'] + (t - clip['start'])
        if snap_forward and clip['start'] > t and (best is None or clip['start'] < best['start']):
            best = clip
    return best['out'] if best else None


def summary(edl, project, timeline):
    """What Claude needs to judge an EDL before rendering."""
    source_total = sum(s['duration'] for s in project['sources'].values())
    rows = []
    for index, seg in enumerate(edl['segments']):
        mine = [c for c in timeline['clips'] if c['segment'] == index]
        if not mine:
            continue
        span = seg['end'] - seg['start']
        kept = sum(c['duration'] for c in mine)
        rows.append({'#': index + 1, 'src': seg.get('src', 'a'), 'start': seg['start'], 'end': seg['end'],
                     'out_at': media.clock(mine[0]['out']), 'kept': round(kept, 1), 'tightened': round(span - kept, 1),
                     'cuts': len(mine) - 1, 'note': seg.get('note', '')})
        if any(c.get('framing_moved') for c in mine):
            rows[-1]['framing'] = 'crop moved so the webcam is fully in or out of frame: check focus/zoom still show the right thing'
        held = (timeline.get('hesitations') or {}).get(str(index))
        if held:
            rows[-1]['long_words'] = [f'{a:.2f}-{b:.2f} "{t}"' for a, b, t in held]
    return {'edit': edl['id'], 'title': edl.get('title'), 'aspect': edl['aspect'], 'size': timeline['size'],
            'fps': timeline['fps'], 'duration': media.clock(timeline['duration'], 1), 'seconds': timeline['duration'],
            'percent_of_source': round(100 * timeline['duration'] / max(source_total, 1), 1),
            'clips': len(timeline['clips']), 'segments': rows, 'notes': timeline['notes']}
