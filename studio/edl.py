"""Edit decision lists: load, fill defaults, validate, and build the output timeline.

An EDL (output/<project>/edits/<id>.json) is what Claude writes. Times in it are
*source* seconds. The timeline is the list of clips actually rendered, after
snapping to word boundaries and tightening; it maps source time -> output time
for captions, overlays and chapters. See docs/edl.md for the format.
"""
import copy
import math
from pathlib import Path

from . import layout, media, plates, project as projects, silence, tighten

STYLE_FILE = media.ROOT / 'profile' / 'style.json'
VIEWS = {'full', 'cam', 'screen', 'split', 'fit', 'bubble'}
ASPECTS = {'16:9': (16, 9), '9:16': (9, 16), '1:1': (1, 1), '4:5': (4, 5)}
OVERLAY_TYPES = {'title', 'pop', 'chapter', 'lower', 'image', 'video', 'list', 'plate'}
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
    run = run_features(project['dir'])
    if run:
        # `npm run edit -- --with/--without ...` wins over the profile, the format and the EDL
        edl['features'] = {**(edl.get('features') or {}), **run}
    edl.update(id=path.stem, kind=kind, aspect=aspect, path=str(path))
    edl.setdefault('title', path.stem)
    return edl, project


FEATURES = {'plates', 'bubble'}
FEATURES_FILE = 'features.json'


def run_features(project_dir):
    """Feature switches set for this project by `npm run edit -- --with X --without Y`, or {}."""
    path = Path(project_dir) / FEATURES_FILE
    if not path.exists():
        return {}
    data = media.read_json(path)
    return {key: bool(value) for key, value in data.items() if key in FEATURES}


def feature(edl, name):
    """Is an optional feature (plates, bubble) on for this edit?"""
    return bool((edl.get('features') or {}).get(name, False))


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
        if view == 'bubble' and not feature(edl, 'bubble'):
            errors.append(f'{where}: the bubble view is off for this edit; use "screen", or turn it on '
                          '("features": {"bubble": true} in the EDL, or npm run edit -- --with bubble)')
        if view in ('cam', 'split', 'bubble') and not seg.get('camera') and sid not in (edl.get('camera') or {}):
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
        if ov.get('speed') is not None:
            if ov.get('type') != 'video':
                errors.append(f'overlay {i + 1}: speed is only for video overlays')
            elif not (isinstance(ov['speed'], (int, float)) and 0.25 <= ov['speed'] <= 120):
                errors.append(f'overlay {i + 1}: speed must be 0.25-120 (1 = normal; 30 = a minute in two seconds)')
        if ov.get('type') in ('image', 'video') and not Path(ov.get('file', '')).exists():
            errors.append(f'overlay {i + 1}: file not found: {ov.get("file")}')
        if ov.get('type') == 'plate':
            if not feature(edl, 'plates'):
                errors.append(f'overlay {i + 1}: plates are off for this edit; remove it, or turn them on '
                              '("features": {"plates": true} in the EDL, or npm run edit -- --with plates)')
            else:
                errors += [f'overlay {i + 1}: {problem}' for problem in plates.problems(ov, project['dir'])]
    for name in edl.get('features') or {}:
        if name not in FEATURES:
            warnings.append(f'features.{name} is not a feature (known: {", ".join(sorted(FEATURES))})')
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


MIN_CLIP_FRAMES = 4    # a clip shorter than this is a flash frame
HOLD_ZOOM_FRAMES = 8   # clips shorter than this keep the previous framing instead of punching in
FLASH_FRAMES = 3       # an overlay edge this close to a cut is moved onto the cut


def steady_pieces(pieces, fps, start, end):
    """Grow pieces shorter than MIN_CLIP_FRAMES into the removed gaps around them, or join a neighbour.

    Tightening can leave a single short word between two cuts; on screen that is a 1-3 frame flash.
    Growing it by a few frames of the gap keeps the word and removes the flash.
    """
    minimum = MIN_CLIP_FRAMES / fps
    result = [list(piece) for piece in pieces]
    i = 0
    while i < len(result):
        s, e = result[i]
        need = minimum - (e - s)
        if need <= 1e-9:
            i += 1
            continue
        after = result[i + 1][0] if i + 1 < len(result) else end
        grow = min(need, max(0.0, after - e))
        e, need = e + grow, need - grow
        before = result[i - 1][1] if i > 0 else start
        grow = min(need, max(0.0, s - before))
        s, need = s - grow, need - grow
        result[i] = [s, e]
        if need > 1e-9 and len(result) > 1:
            # no room on either side: it touches a neighbour, so join them into one clip
            j = i - 1 if i > 0 else i + 1
            low = min(i, j)
            result[low:low + 2] = [[min(result[i][0], result[j][0]), max(result[i][1], result[j][1])]]
            i = max(low - 1, 0)
            continue
        i += 1
    return [tuple(piece) for piece in result]


def cut_points(timeline):
    """Output times where the picture changes: every clip boundary."""
    return [clip['out'] for clip in timeline['clips'][1:]]


def steady_span(start, end, timeline):
    """Overlay start/end moved onto a cut when they land within FLASH_FRAMES of it.

    An overlay that ends two frames before a cut leaves two frames of the old shot without it
    (a flash); one that starts two frames before a cut appears for two frames on the old shot.
    """
    window = FLASH_FRAMES / timeline['fps']
    for cut in cut_points(timeline):
        if abs(start - cut) < window:
            start = cut
        if abs(end - cut) < window:
            end = cut
    if end - start < window:
        return start, max(end, start + window)
    return start, end


def flash_frames(timeline):
    """Clips still shorter than MIN_CLIP_FRAMES (for check and QA)."""
    fps = timeline['fps']
    return [clip for clip in timeline['clips'] if round(clip['duration'] * fps) < MIN_CLIP_FRAMES]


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
        pieces = steady_pieces(tighten.tighten(words, start, end, pacing, language, drop=cuts), fps, start, end)
        punched = False
        for piece_index, (s, e) in enumerate(pieces):
            frames = round((e - s) * fps)
            if frames < 1:
                continue
            zoom = seg.get('zoom')
            if zoom is None:
                # Alternate framing on every jump cut (classic punch-in), starting wide each segment.
                # A very short clip keeps the framing before it: a punch-in lasting a blink reads as a glitch.
                if piece_index > 0 and frames >= HOLD_ZOOM_FRAMES:
                    punched = not punched
                zoom = punch if punched else 1.0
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
        frame = layout.framing(clip, edl, project['sources'][clip['src']], size)
        if frame['moved']:
            clip['framing_moved'] = True
        if frame.get('bubble_zoom'):
            clip['bubble_zoom'] = frame['bubble_zoom']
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
        zoomed = max((c.get('bubble_zoom') or 0 for c in mine), default=0)
        if zoomed:
            rows[-1]['framing'] = (f'bubble: zoomed in to {zoomed:g} so the recorded webcam is out of frame: '
                                   'check focus still shows what he is talking about')
        held = (timeline.get('hesitations') or {}).get(str(index))
        if held:
            rows[-1]['long_words'] = [f'{a:.2f}-{b:.2f} "{t}"' for a, b, t in held]
    return {'edit': edl['id'], 'title': edl.get('title'), 'aspect': edl['aspect'], 'size': timeline['size'],
            'fps': timeline['fps'], 'duration': media.clock(timeline['duration'], 1), 'seconds': timeline['duration'],
            'percent_of_source': round(100 * timeline['duration'] / max(source_total, 1), 1),
            'clips': len(timeline['clips']), 'segments': rows,
            'notes': timeline['notes'] + [f'flash frame: clip at {media.clock(c["out"], 2)} is {round(c["duration"] * timeline["fps"])} '
                                          f'frame(s); its segment is too short to steady it, so lengthen or drop that segment'
                                          for c in flash_frames(timeline)],
            'features': {name: feature(edl, name) for name in sorted(FEATURES)}}
