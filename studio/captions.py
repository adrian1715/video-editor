"""Animated captions and text overlays, written as one ASS subtitle file.

Captions follow the spoken words on the *output* timeline: each chunk of a few
words is shown while it is spoken, with the current word highlighted (the
modern "word pop" look). Titles, pop-up text, chapter cards and lower thirds
are extra events in the same file, so a single `ass` filter burns everything.
"""
import re

from . import edl as edls, project as projects

CAPTION_OVERRIDES = {'box', 'position', 'size', 'uppercase', 'max_words', 'max_chars', 'highlight', 'pop'}
DEFAULT_DURATION = {'title': 2.5, 'pop': 1.6, 'chapter': 3.0, 'lower': 4.0}


def ass_color(hex_color, alpha=0):
    h = hex_color.lstrip('#')
    return f'&H{alpha:02X}{h[4:6]}{h[2:4]}{h[0:2]}'.upper()


def ass_time(seconds):
    cs = int(round(max(0.0, seconds) * 100))
    return f'{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}'


def escape(text):
    return text.replace('\\', '⧵').replace('{', '(').replace('}', ')').replace('\n', '\\N')


def output_words(timeline, project):
    """Spoken words placed on the output timeline (words cut by tightening are dropped)."""
    result = []
    cache = {}
    for clip in timeline['clips']:
        words = cache.setdefault(clip['src'], projects.words(project, clip['src']))
        for w in words:
            mid = (w['start'] + w['end']) / 2
            if clip['start'] <= mid < clip['end']:
                start = clip['out'] + max(0.0, w['start'] - clip['start'])
                end = clip['out'] + min(clip['duration'], w['end'] - clip['start'])
                result.append({'text': w['text'], 'start': start, 'end': max(end, start + 0.05),
                               'segment': clip['segment'], 'view': clip['view']})
    return result


def chunk(words, max_words, max_chars):
    chunks, current = [], []
    for w in words:
        if current:
            previous = current[-1]
            chars = sum(len(x['text']) + 1 for x in current) + len(w['text'])
            if (len(current) >= max_words or chars > max_chars or w['start'] - previous['end'] > 0.5
                    or w['segment'] != previous['segment'] or previous['text'].endswith(('.', '?', '!'))
                    or (previous['text'].endswith(',') and len(current) >= 3)):
                chunks.append(current)
                current = []
        current.append(w)
    if current:
        chunks.append(current)
    return chunks


def clean_word(text, uppercase):
    text = text.strip()
    text = re.sub(r'[.,;:]+$', '', text)  # trailing punctuation looks noisy in burned captions
    return text.upper() if uppercase else text


def styles_block(cfg, brand, size):
    W, H = size
    base = min(W, H)
    font_size = round(cfg['size'] * base)
    outline = max(1, round(font_size * cfg.get('outline', 0.08)))
    margin = round(H * (1 - cfg['position']))
    # box: a translucent plate behind captions, for legibility over busy screens.
    caption_border, caption_outline, caption_out = 1, None, outline
    if cfg.get('box'):
        caption_border, caption_outline, caption_out = 3, ass_color('#000000', 0x40), max(4, round(font_size * 0.22))
    white, black = ass_color(brand['text']), ass_color(brand['outline'])
    accent, accent2 = ass_color(brand['accent']), ass_color(brand.get('accent2', brand['accent']))
    shadow = ass_color('#000000', 0x60)
    head_font, body_font = brand['font'], brand.get('font_body', brand['font'])
    fmt = ('Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, '
           'Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding')

    def style(name, fontname, fsize, primary, outline_color, border, out, align, ml, mr, mv, back=shadow, shadow_px=2):
        return f'Style: {name},{fontname},{fsize},{primary},{primary},{outline_color},{back},0,0,0,0,100,100,0,0,{border},{out},{shadow_px},{align},{ml},{mr},{mv},1'

    side = round(W * 0.06)
    return '\n'.join([
        '[Script Info]', 'ScriptType: v4.00+', f'PlayResX: {W}', f'PlayResY: {H}', 'WrapStyle: 0',
        'ScaledBorderAndShadow: yes', '', '[V4+ Styles]', fmt,
        style('Caption', cfg.get('font', head_font), font_size, white, caption_outline or black, caption_border, caption_out, 2, side, side, margin,
              back=caption_outline or shadow, shadow_px=0 if cfg.get('box') else 2),
        style('Title', head_font, round(base * 0.11), white, black, 1, round(base * 0.012), 5, side, side, 0, shadow_px=4),
        style('Pop', head_font, round(base * 0.09), accent, black, 1, round(base * 0.009), 8, side, side, round(H * 0.14), shadow_px=3),
        style('Chapter', head_font, round(base * 0.042), ass_color('#111111'), accent, 3, round(base * 0.014), 7, round(W * 0.04), side, round(H * 0.06), back=accent, shadow_px=0),
        style('Lower', body_font, round(base * 0.050), white, accent2, 3, round(base * 0.014), 1, round(W * 0.04), side, round(H * 0.20), back=accent2, shadow_px=0),
        '', '[Events]', 'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text',
    ]), accent


def build(edl, project, timeline):
    """Full ASS document for this edit."""
    s = edls.style()
    brand = s['brand']
    caption_style = (edl.get('captions') or {}).get('style', 'none')
    cfg = dict(s['captions'].get(caption_style, s['captions']['clean']))
    # Per-edit tweaks: {"captions": {"style": "clean", "box": true, "position": 0.85, "size": 0.06}}
    cfg.update({k: v for k, v in (edl.get('captions') or {}).items() if k in CAPTION_OVERRIDES})
    header, accent = styles_block(cfg, brand, timeline['size'])
    events = []
    if caption_style != 'none':
        events += caption_events(edl, project, timeline, cfg, accent)
    events += overlay_events(edl, timeline)
    return header + '\n' + '\n'.join(events) + '\n'


def caption_events(edl, project, timeline, cfg, accent):
    emphasis = {w.casefold() for w in (edl.get('captions') or {}).get('emphasis', [])}
    uppercase = cfg.get('uppercase', False)
    pop = cfg.get('pop', False)
    events = []
    W, H = timeline['size']
    # In split view (screen over webcam) captions sit on the seam, not over the face.
    seam = round(H * float((edl.get('split') or {}).get('ratio', 0.5)))
    chunks = chunk(output_words(timeline, project), cfg['max_words'], cfg['max_chars'])
    for n, words in enumerate(chunks):
        place = f'{{\\an5\\pos({W // 2},{seam})}}' if words[0].get('view') == 'split' else ''
        chunk_end = words[-1]['end'] + 0.25
        if n + 1 < len(chunks):
            chunk_end = min(chunk_end, chunks[n + 1][0]['start'])
        for i, active in enumerate(words):
            start = active['start'] if i else words[0]['start']
            end = words[i + 1]['start'] if i + 1 < len(words) else chunk_end
            if end <= start:
                continue
            parts = []
            for j, w in enumerate(words):
                text = escape(clean_word(w['text'], uppercase))
                if not text:
                    continue
                key = re.sub(r'\W+', '', w['text']).casefold()
                if j == i and cfg.get('highlight'):
                    grow = '\\fscx112\\fscy112' if pop else ''
                    parts.append(f'{{\\c{accent}{grow}}}{text}{{\\r}}')
                elif key in emphasis:
                    parts.append(f'{{\\c{accent}}}{text}{{\\r}}')
                else:
                    parts.append(text)
            events.append(f'Dialogue: 1,{ass_time(start)},{ass_time(end)},Caption,,0,0,0,,{place}{" ".join(parts)}')
    return events


def overlay_time(overlay, timeline):
    if 'out' in overlay:
        return float(overlay['out'])
    return edls.to_output(timeline, overlay.get('src', 'a'), float(overlay['at']))


def overlay_events(edl, timeline):
    events = []
    for overlay in edl.get('overlays') or []:
        kind = overlay.get('type')
        if kind not in DEFAULT_DURATION or overlay.get('show') is False:
            continue
        start = overlay_time(overlay, timeline)
        if start is None:
            continue
        end = min(start + float(overlay.get('duration', DEFAULT_DURATION[kind])), timeline['duration'])
        text = escape(overlay.get('text', ''))
        animation = {
            'title': '{\\fad(120,200)\\fscx70\\fscy70\\t(0,160,\\fscx100\\fscy100)}',
            'pop': '{\\fad(60,150)\\fscx60\\fscy60\\t(0,120,\\fscx108\\fscy108)\\t(120,200,\\fscx100\\fscy100)}',
            'chapter': '{\\fad(150,200)}',
            'lower': '{\\fad(200,250)}',
        }[kind]
        events.append(f'Dialogue: 2,{ass_time(start)},{ass_time(end)},{kind.capitalize()},,0,0,0,,{animation}{text}')
    return events
