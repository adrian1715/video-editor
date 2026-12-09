"""Pop text that contains emojis.

libass (which draws captions and pops) can't draw colour emojis, so such a pop is
drawn here with Pillow, in the same brand look, and overlaid as a picture.
"""
import os
import re
from pathlib import Path

from . import media

EMOJI_FONT = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / 'seguiemj.ttf'
EMOJI = re.compile('[\U0001F000-\U0001FAFF\u2600-\u27BF][\uFE0F\U0001F3FB-\U0001F3FF]*')


def has_emoji(text):
    return bool(EMOJI.search(text or ''))


def runs(text, brand):
    """Split pop text into (chunk, colour or None for emoji): *word* is set in the warm white."""
    result = []
    for i, part in enumerate(re.split(r'\*([^*]+)\*', text)):
        colour = brand['text'] if i % 2 else brand['accent']
        position = 0
        for match in EMOJI.finditer(part):
            if match.start() > position:
                result.append((part[position:match.start()].upper(), colour))
            result.append((match.group(), None))
            position = match.end()
        if position < len(part):
            result.append((part[position:].upper(), colour))
    return result


def pop_image(text, brand, size, out):
    """Draw a pop for an output of `size` (width, height) to a transparent PNG."""
    from PIL import Image, ImageDraw, ImageFont
    base = min(size)
    font_size = round(base * 0.09 * 0.85)   # matches the visual size of the ASS pop
    stroke = max(2, round(base * 0.009))
    text_font = ImageFont.truetype(str(media.ASSETS / 'fonts' / 'ArchivoBlack-Regular.ttf'), font_size)
    emoji_font = ImageFont.truetype(str(EMOJI_FONT), font_size) if EMOJI_FONT.exists() else None
    pieces = [(chunk, colour) for chunk, colour in runs(text, brand) if colour or emoji_font]
    widths = [(text_font if colour else emoji_font).getlength(chunk) for chunk, colour in pieces]
    width = int(sum(widths)) + stroke * 4
    height = int(font_size * 1.5) + stroke * 2
    image = Image.new('RGBA', (min(width, size[0]), height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    x, middle = stroke * 2, height / 2
    for (chunk, colour), length in zip(pieces, widths):
        if colour:
            draw.text((x, middle), chunk, font=text_font, fill=colour, anchor='lm',
                      stroke_width=stroke, stroke_fill=brand['outline'])
        else:
            draw.text((x, middle), chunk, font=emoji_font, anchor='lm', embedded_color=True)
        x += length
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    image.save(out)
    return str(out)
