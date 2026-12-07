"""YouTube thumbnails in the brand's thumbnail rules (profile/brand.md).

An expressive frame of Adrian, with the text side fading into the brand
ground (#111010) and the faint voice-blue hero grid; the headline in Archivo
Black, uppercase, warm white with *one keyword* in voice blue; an optional
supporting line in JetBrains Mono, uppercase, muted.
"""
import re
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from . import edl as edls, frames, media, project as projects

SIZE = (1280, 720)


def thumb_font(size, first=None):
    for name in (first, 'ArchivoBlack-Regular.ttf', 'Anton-Regular.ttf', 'impact.ttf', 'ariblk.ttf'):
        if not name:
            continue
        for base in (media.ASSETS / 'fonts', Path('C:/Windows/Fonts')):
            if (base / name).exists():
                return ImageFont.truetype(str(base / name), size)
    return ImageFont.load_default()


def hex_rgb(value):
    value = value.lstrip('#')
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def cover(image, size, focus_x=0.5):
    w, h = image.size
    target = size[0] / size[1]
    if w / h > target:
        new_w = int(h * target)
        left = int(min(max(0, focus_x * w - new_w / 2), w - new_w))
        image = image.crop((left, 0, left + new_w, h))
    else:
        new_h = int(w / target)
        image = image.crop((0, (h - new_h) // 2, w, (h - new_h) // 2 + new_h))
    return image.resize(size, Image.LANCZOS)


def wrap(words, font, max_width, draw):
    lines, current = [], []
    for word in words:
        trial = current + [word]
        if current and draw.textlength(' '.join(w for w, _ in trial), font=font) > max_width:
            lines.append(current)
            current = [word]
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def grid_texture(side, colour):
    """The brand's only texture: voice hairlines at a 40px pitch, 14% at most,
    fading in from the text side."""
    layer = Image.new('RGBA', SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    r, g, b = colour
    for x in range(0, SIZE[0], 40):
        draw.line([(x, 0), (x, SIZE[1])], fill=(r, g, b, 255))
    for y in range(0, SIZE[1], 40):
        draw.line([(0, y), (SIZE[0], y)], fill=(r, g, b, 255))
    fade = Image.new('L', SIZE, 0)
    fade_draw = ImageDraw.Draw(fade)
    for x in range(SIZE[0]):
        t = 1 - x / SIZE[0] if side == 'left' else x / SIZE[0]
        fade_draw.line([(x, 0), (x, SIZE[1])], fill=int(255 * 0.14 * max(0.0, t - 0.35) / 0.65))
    layer.putalpha(fade)
    return layer


def make(project_ref, src, at, text, out, side='left', focus_x=None, zoom=1.15, sub=None):
    project = projects.load(project_ref)
    brand = edls.style()['brand']
    video = projects.source_path(project, src)
    with tempfile.TemporaryDirectory() as tmp:
        frame = frames.grab(video, float(at), width=1920, directory=tmp)
    if focus_x is None:
        focus_x = 0.35 if side == 'right' else 0.65  # keep the face away from the text
    w, h = frame.size
    if zoom > 1:
        cw, ch = int(w / zoom), int(h / zoom)
        left = int(min(max(0, focus_x * w - cw / 2), w - cw))
        frame = frame.crop((left, (h - ch) // 2, left + cw, (h - ch) // 2 + ch))
        focus_x = 0.5
    image = cover(frame, SIZE, focus_x)
    # A light lift only: Adrian stays real (no heavy filters).
    image = ImageEnhance.Contrast(image).enhance(1.10)
    image = ImageEnhance.Color(image).enhance(1.10)

    # The text side fades into the brand ground so the words read on any frame.
    ground = hex_rgb(brand.get('background', '#111010'))
    shade = Image.new('L', SIZE, 0)
    shade_draw = ImageDraw.Draw(shade)
    for x in range(SIZE[0]):
        t = x / SIZE[0] if side == 'right' else 1 - x / SIZE[0]
        shade_draw.line([(x, 0), (x, SIZE[1])], fill=int(235 * min(1.0, max(0.0, t - 0.30) / 0.45)))
    image = Image.composite(Image.new('RGB', SIZE, ground), image, shade)
    accent_rgb, text_rgb = hex_rgb(brand['accent']), hex_rgb(brand['text'])
    image = Image.alpha_composite(image.convert('RGBA'), grid_texture(side, accent_rgb)).convert('RGB')

    draw = ImageDraw.Draw(image)
    tokens = [(m.group(1) or m.group(2), bool(m.group(1))) for m in re.finditer(r'\*([^*]+)\*|(\S+)', text.upper())]
    words = []
    for token, accent in tokens:
        words += [(part, accent) for part in token.split()]
    max_width = SIZE[0] * 0.50
    leading = 0.95
    sub_font = sub_height = None
    if sub:
        sub_font = thumb_font(34, brand.get('thumbnail_mono'))
        sub_height = 34 * 2.0
    for size in range(160, 60, -6):
        font = thumb_font(size, brand.get('thumbnail_font'))
        lines = wrap(words, font, max_width, draw)
        height = len(lines) * size * leading
        if len(lines) <= 3 and height + (sub_height or 0) < SIZE[1] * 0.8:
            break
    y = (SIZE[1] - height - (sub_height or 0)) / 2
    x0 = SIZE[0] * 0.05 if side == 'left' else SIZE[0] * 0.95 - max_width
    stroke = max(2, size // 40)  # a hairline in the ground colour, not a heavy outline
    for line in lines:
        x = x0
        for word, accent in line:
            draw.text((x, y), word, font=font, fill=accent_rgb if accent else text_rgb, stroke_width=stroke, stroke_fill=ground)
            x += draw.textlength(word + ' ', font=font)
        y += size * leading
    if sub:
        x = x0
        for char in sub.upper():  # wide tracking, as the brand's mono labels
            draw.text((x, y + 34 * 0.6), char, font=sub_font, fill=hex_rgb(brand.get('muted', '#A19B8F')))
            x += draw.textlength(char, font=sub_font) + 34 * 0.18
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out, quality=92)
    return str(out)
