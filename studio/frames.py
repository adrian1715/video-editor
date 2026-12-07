"""Contact sheets: how Claude sees the footage and checks renders."""
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import media

TILE_WIDTH = 480


def font(size, bold=True):
    for name in (('Poppins-Bold.ttf', 'arialbd.ttf', 'DejaVuSans-Bold.ttf') if bold else ('Poppins-SemiBold.ttf', 'arial.ttf', 'DejaVuSans.ttf')):
        for base in (media.ASSETS / 'fonts', Path('C:/Windows/Fonts'), Path('/Library/Fonts'), Path('/usr/share/fonts/truetype/dejavu')):
            if (base / name).exists():
                return ImageFont.truetype(str(base / name), size)
    return ImageFont.load_default()


def grab(video, seconds, width=TILE_WIDTH, directory=None):
    """One frame as a PIL image (scaled to width)."""
    directory = directory or tempfile.mkdtemp(prefix='studio-frames-')
    out = Path(directory) / f'{seconds:010.3f}.jpg'
    media.run([media.ffmpeg(), '-hide_banner', '-v', 'error', '-y', '-ss', f'{max(0.0, seconds):.3f}', '-i', video,
               '-frames:v', '1', '-vf', f'scale={width}:-2', '-q:v', '3', out])
    return Image.open(out).convert('RGB')


def draw_grid(image):
    """10% grid with labels, so positions can be read as normalized 0-1 coordinates."""
    draw = ImageDraw.Draw(image)
    w, h = image.size
    small = font(max(10, w // 48), bold=False)
    for i in range(1, 10):
        x, y = w * i // 10, h * i // 10
        draw.line([(x, 0), (x, h)], fill=(255, 255, 0), width=1)
        draw.line([(0, y), (w, y)], fill=(255, 255, 0), width=1)
        draw.text((x + 2, 2), f'.{i}', fill=(255, 255, 0), font=small)
        draw.text((2, y + 1), f'.{i}', fill=(255, 255, 0), font=small)
    return image


def sheet(video, times, out, columns=4, width=TILE_WIDTH, grid=False, labels=None):
    """Grid of frames at the given times, each labelled with its timestamp."""
    times = list(times)
    with tempfile.TemporaryDirectory(prefix='studio-frames-') as tmp, ThreadPoolExecutor(4) as pool:
        tiles = list(pool.map(lambda t: grab(video, t, width, tmp), times))
        tiles = [draw_grid(t) if grid else t for t in tiles]
        tile_h = max(t.size[1] for t in tiles)
        rows = (len(tiles) + columns - 1) // columns
        canvas = Image.new('RGB', (columns * width, rows * tile_h), (20, 20, 20))
        label_font = font(max(14, width // 22))
        for index, (tile, t) in enumerate(zip(tiles, times)):
            x, y = index % columns * width, index // columns * tile_h
            canvas.paste(tile, (x, y))
            text = labels[index] if labels else f'{media.clock(t, 1)}  ({t:.1f}s)'
            draw = ImageDraw.Draw(canvas)
            box = draw.textbbox((x + 8, y + 6), text, font=label_font)
            draw.rectangle([box[0] - 4, box[1] - 3, box[2] + 4, box[3] + 3], fill=(0, 0, 0))
            draw.text((x + 8, y + 6), text, fill=(255, 255, 255), font=label_font)
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out, quality=85)
    return str(out)


def overview(video, duration, out, count=16, grid=False):
    """Evenly spaced frames across the whole video."""
    step = duration / (count + 1)
    return sheet(video, [step * (i + 1) for i in range(count)], out, grid=grid)
