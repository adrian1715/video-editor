"""Animated captions and text overlays, written as one ASS subtitle file.

Captions follow the spoken words on the *output* timeline: each chunk of a few
words is shown while it is spoken, with the current word highlighted (the
modern "word pop" look). Titles, pop-up text, chapter cards and lower thirds
are extra events in the same file, so a single `ass` filter burns everything.
"""
import re

from . import cards, edl as edls, project as projects

CAPTION_OVERRIDES = {'box', 'position', 'size', 'uppercase', 'max_words', 'max_chars', 'highlight', 'pop'}
DEFAULT_DURATION = {'title': 2.5, 'pop': 1.6, 'chapter': 3.0, 'lower': 4.0}
LIST_DURATION = 5.0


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
    """ASS header with the brand styles (profile/brand.md): Archivo Black display,
    Inter body, JetBrains Mono labels, warm-white text, voice-blue accent."""
    W, H = size
    base = min(W, H)
    font_size = round(cfg['size'] * base)
    outline = max(1, round(font_size * cfg.get('outline', 0.08)))
    margin = round(H * (1 - cfg['position']))
    ground = brand.get('background', brand['outline'])
    # box: a translucent plate behind captions, for legibility over busy screens.
    caption_border, caption_outline, caption_out = 1, None, outline
    if cfg.get('box'):
        caption_border, caption_outline, caption_out = 3, ass_color(ground, 0x40), max(4, round(font_size * 0.22))
    text, dark = ass_color(brand['text']), ass_color(brand['outline'])
    accent = ass_color(brand['accent'])
    fill = ass_color(brand.get('fill', brand['accent']))
    plate = ass_color(ground, 0x18)
    shadow = ass_color('#000000', 0x60)
    head_font = brand['font']
    body_font = brand.get('font_body', head_font)
    mono_font = brand.get('font_mono', body_font)
    fmt = ('Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, '
           'Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding')

    def style(name, fontname, fsize, primary, outline_color, border, out, align, ml, mr, mv,
              back=shadow, shadow_px=2, bold=False, spacing=0):
        weight = -1 if bold else 0
        return (f'Style: {name},{fontname},{fsize},{primary},{primary},{outline_color},{back},{weight},0,0,0,100,100,'
                f'{spacing},0,{border},{out},{shadow_px},{align},{ml},{mr},{mv},1')

    side = round(W * 0.06)
    label_size = round(base * 0.042)
    return '\n'.join([
        '[Script Info]', 'ScriptType: v4.00+', f'PlayResX: {W}', f'PlayResY: {H}', 'WrapStyle: 0',
        'ScaledBorderAndShadow: yes', '', '[V4+ Styles]', fmt,
        style('Caption', cfg.get('font', head_font), font_size, text, caption_outline or dark, caption_border, caption_out, 2, side, side, margin,
              back=caption_outline or shadow, shadow_px=0 if cfg.get('box') else 2, bold=cfg.get('bold', False)),
        style('Title', head_font, round(base * 0.105), text, dark, 1, round(base * 0.010), 5, side, side, 0, shadow_px=3),
        style('Pop', head_font, round(base * 0.09), accent, dark, 1, round(base * 0.009), 8, side, side, round(H * 0.14), shadow_px=3),
        style('Chapter', mono_font, label_size, accent, plate, 3, round(base * 0.016), 7, round(W * 0.04), side, round(H * 0.06),
              back=plate, shadow_px=0, bold=True, spacing=round(label_size * 0.14)),
        style('Lower', body_font, round(base * 0.046), ass_color('#FFFFFF'), fill, 3, round(base * 0.014), 1, round(W * 0.04), side, round(H * 0.20),
              back=fill, shadow_px=0, bold=True),
        '', '[Events]', 'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text',
    ]), accent


def overlay_text(text, kind, brand):
    """Overlay text in brand form: display and label text uppercase, and
    *word* set in the voice colour (the brand hero's "Underdogs *Win*")."""
    if kind in ('title', 'pop', 'chapter'):
        text = text.upper()
    base = {'pop': brand['accent'], 'chapter': brand['accent'], 'lower': '#FFFFFF'}.get(kind, brand['text'])
    highlight = brand['text'] if base == brand['accent'] else brand['accent']
    parts = re.split(r'\*([^*]+)\*', text)
    result = []
    for i, part in enumerate(parts):
        if i % 2:
            result.append(f'{{\\c{ass_color(highlight)}}}{escape(part)}{{\\c{ass_color(base)}}}')
        else:
            result.append(escape(part))
    return ''.join(result)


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
    events += overlay_events(edl, timeline, brand)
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


def overlay_events(edl, timeline, brand=None):
    brand = brand or edls.style()['brand']
    events = []
    for overlay in edl.get('overlays') or []:
        kind = overlay.get('type')
        if kind == 'list' and overlay.get('show') is not False:
            events += list_events(overlay, timeline, brand)
            continue
        if kind not in DEFAULT_DURATION or overlay.get('show') is False:
            continue
        if kind == 'pop' and cards.has_emoji(overlay.get('text')):
            continue   # drawn as a picture by the renderer
        start = overlay_time(overlay, timeline)
        if start is None:
            continue
        start, end = edls.steady_span(start, start + float(overlay.get('duration', DEFAULT_DURATION[kind])), timeline)
        end = min(end, timeline['duration'])
        text = overlay_text(overlay.get('text', ''), kind, brand)
        animation = {
            'title': '{\\fad(120,200)\\fscx70\\fscy70\\t(0,160,\\fscx100\\fscy100)}',
            'pop': '{\\fad(60,150)\\fscx60\\fscy60\\t(0,120,\\fscx108\\fscy108)\\t(120,200,\\fscx100\\fscy100)}',
            'chapter': '{\\fad(150,200)}',
            'lower': '{\\fad(200,250)}',
        }[kind]
        events.append(f'Dialogue: 2,{ass_time(start)},{ass_time(end)},{kind.capitalize()},,0,0,0,,{animation}{text}')
    return events


def list_events(overlay, timeline, brand):
    """A list that builds up: the heading, then each numbered item as he says it, down one side."""
    start = overlay_time(overlay, timeline)
    if start is None:
        return []
    end = min(start + float(overlay.get('duration', LIST_DURATION)), timeline['duration'])
    W, H = timeline['size']
    size = round(min(W, H) * 0.065)
    step = round(size * 1.5)
    right = overlay.get('position') == 'right'
    x = round(W * 0.68) if right else round(W * 0.05)
    y = round(H * 0.28)
    fade = '\\fad(120,200)'
    rows = []
    if overlay.get('title'):
        label = escape(overlay['title'].upper())
        rows.append((start, f'{{\\fs{round(size * 0.65)}\\c{ass_color(brand["text"])}}}{label}'))
    for number, item in enumerate(overlay.get('items') or [], 1):
        at = start
        if 'at' in item:
            at = edls.to_output(timeline, overlay.get('src', 'a'), float(item['at']))
        if at is None:
            continue
        text = (f'{{\\fs{size}\\c{ass_color(brand["accent"])}}}{number}  '
                f'{{\\c{ass_color(brand["text"])}}}{escape(item["text"].upper())}')
        rows.append((at, text))
    events = []
    for line, (at, text) in enumerate(rows):
        if at >= end:
            continue
        place = f'{{\\an4\\pos({x},{y + line * step}){fade}}}'
        events.append(f'Dialogue: 2,{ass_time(at)},{ass_time(end)},Pop,,0,0,0,,{place}{text}')
    return events
