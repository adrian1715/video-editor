"""YouTube thumbnails: an expressive frame, punched up, with big outlined text.

Text in *asterisks* is drawn in the accent colour: "I SHIPPED *0 USERS*".
"""
import re
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from . import edl as edls, frames, media, project as projects

SIZE = (1280, 720)


def thumb_font(size):
    for name in ('Anton-Regular.ttf', 'Poppins-ExtraBold.ttf', 'impact.ttf', 'ariblk.ttf'):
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


def make(project_ref, src, at, text, out, side='left', focus_x=None, zoom=1.15):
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
    image = ImageEnhance.Contrast(image).enhance(1.15)
    image = ImageEnhance.Color(image).enhance(1.25)
    image = ImageEnhance.Brightness(image).enhance(1.05)

    # Darken the text side so the words stay readable on any frame.
    shade = Image.new('L', SIZE, 0)
    shade_draw = ImageDraw.Draw(shade)
    for x in range(SIZE[0]):
        t = x / SIZE[0] if side == 'right' else 1 - x / SIZE[0]
        shade_draw.line([(x, 0), (x, SIZE[1])], fill=int(170 * max(0.0, t - 0.25) / 0.75))
    image = Image.composite(Image.new('RGB', SIZE, (0, 0, 0)), image, shade)

    draw = ImageDraw.Draw(image)
    tokens = [(m.group(1) or m.group(2), bool(m.group(1))) for m in re.finditer(r'\*([^*]+)\*|(\S+)', text.upper())]
    words = []
    for token, accent in tokens:
        words += [(part, accent) for part in token.split()]
    max_width = SIZE[0] * 0.52
    for size in range(170, 60, -6):
        font = thumb_font(size)
        lines = wrap(words, font, max_width, draw)
        height = len(lines) * size * 1.02
        if len(lines) <= 3 and height < SIZE[1] * 0.8:
            break
    accent_rgb, white = hex_rgb(brand['accent']), (255, 255, 255)
    y = (SIZE[1] - height) / 2
    x0 = SIZE[0] * 0.05 if side == 'left' else SIZE[0] * 0.95 - max_width
    stroke = max(6, size // 12)
    for line in lines:
        x = x0
        for word, accent in line:
            draw.text((x, y), word, font=font, fill=accent_rgb if accent else white, stroke_width=stroke, stroke_fill=(0, 0, 0))
            x += draw.textlength(word + ' ', font=font)
        y += size * 1.02
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out, quality=92)
    return str(out)
