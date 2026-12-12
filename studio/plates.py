"""Motion plates: short animated overlays rendered from HTML by HyperFrames.

A plate is an HTML composition (HTML/CSS + a seekable GSAP timeline) that
HyperFrames renders to a transparent WebM. The renderer then lays it over the
cut like any `video` overlay. Plates come from a brand template in
profile/plates/<name>.html, or from a composition Claude writes for one edit
(output/<project>/plates/<name>.html).

Templates use {{placeholders}}:
  {{width}} {{height}} {{duration}} {{fps}}  the plate's frame and length
  {{unit}}                                   min(width, height) / 1080, to scale sizes
  {{brand.<key>}}                            colours and fonts from profile/style.json
  {{<param>}}                                the overlay's own "params"
Text params are HTML-escaped and *word* becomes <span class="voice">word</span>.
A param that names an existing file (an image) is copied next to the composition
and replaced by its relative path.

Rendered plates are cached in output/.cache/plates/ by a hash of the filled
HTML, its assets, the frame size, fps and the HyperFrames version.
"""
import hashlib
import html
import json
import os
import re
import shutil
from pathlib import Path

from . import media

VERSION = os.environ.get('HYPERFRAMES_VERSION', '0.10.29')   # pinned so a plate re-renders identically
PLATE_FORMAT = 1   # bump to invalidate cached plates when the build changes
TEMPLATES = media.ROOT / 'profile' / 'plates'
DEFAULT_DURATION = 4.0
FONTS = ('Inter-Bold.ttf', 'ArchivoBlack-Regular.ttf', 'JetBrainsMono-Bold.ttf')
BUILT_IN = {'width', 'height', 'duration', 'fps', 'unit'}
PLACEHOLDER = re.compile(r'\{\{\s*([\w.]+)\s*\}\}')
DESCRIPTION = re.compile(r'<!--\s*plate:(.*?)-->', re.S)


# The sound each template makes as it animates in: (effect in assets/sfx/, seconds after the plate starts).
SOUNDS = {
    'lower-third': ('swoosh', 0.15),
    'stat': ('pop', 0.05),
    'screenshot': ('whoosh', 0.0),
    'title': ('whoosh', 0.0),
    # Thinker cards are quiet: only the part card announces itself, like a chapter
    'part': ('whoosh', 0.0),
    'statement': (None, 0.0),
    'quote': (None, 0.0),
    'versus': (None, 0.0),
    'counter': (None, 0.0),
    'ledger': (None, 0.0),
    'cycle': (None, 0.0),
    'receipt': (None, 0.0),
}
CUSTOM_SOUND = ('swoosh', 0.0)
SOUND_DB = -20   # quieter than pops (-16): a texture under the motion, not an event


def entrance_sound(overlay):
    """(effect, seconds after the start) for a plate, or None. The overlay's "sfx" overrides the template's."""
    name, offset = SOUNDS.get(overlay.get('template'), CUSTOM_SOUND)
    chosen = overlay.get('sfx', name)
    if not chosen or chosen == 'none':
        return None
    return chosen, float(overlay.get('sfx_at', offset))


def timed(overlay, start, to_output):
    """The overlay with its "beats" passed to the template as params.beats: seconds after the plate starts.

    "beats" are moments the plate reacts to (each counter step, each ledger row, the verdict),
    on the overlay's own clock: source seconds when it uses "at", output seconds when it uses "out".
    `to_output` maps one of those to output seconds; `start` is the plate's output start.
    """
    beats = overlay.get('beats')
    if not beats:
        return overlay
    offsets = [max(0.0, to_output(float(t)) - start) for t in beats]
    params = {**(overlay.get('params') or {}), 'beats': ','.join(f'{o:.2f}' for o in offsets)}
    return {**overlay, 'params': params}


def cache_dir():
    return media.OUTPUT / '.cache' / 'plates'


def npx():
    """The npx launcher, or None when Node.js isn't installed."""
    return shutil.which('npx')


def meta(text):
    """(description, defaults) from a composition's <!-- plate: ... defaults: {...} --> comment."""
    match = DESCRIPTION.search(text)
    if not match:
        return '', {}
    description, _, defaults = match.group(1).partition('defaults:')
    return ' '.join(description.split()), json.loads(defaults) if defaults.strip() else {}


def params_of(text):
    """The {{params}} a composition uses, besides the built-in and brand values."""
    return sorted({key for key in PLACEHOLDER.findall(text) if key not in BUILT_IN and not key.startswith('brand.')})


def templates():
    """{name: {'description', 'params', 'defaults'}} for every brand template."""
    found = {}
    for path in sorted(TEMPLATES.glob('*.html')):
        text = path.read_text(encoding='utf-8')
        description, defaults = meta(text)
        found[path.stem] = {'description': description, 'params': params_of(text), 'defaults': defaults}
    return found


def project_dir_of(edl):
    path = Path(edl['path'])
    return path.parent.parent if path.parent.name == 'edits' else path.parent


def composition_path(overlay, project_dir):
    if overlay.get('template'):
        return TEMPLATES / f'{overlay["template"]}.html'
    path = Path(overlay.get('file', ''))
    return path if path.is_absolute() else Path(project_dir) / path


def problems(overlay, project_dir):
    """Validation errors for one plate overlay."""
    errors = []
    if bool(overlay.get('template')) == bool(overlay.get('file')):
        return ['a plate needs either "template" (from profile/plates/) or "file" (an HTML composition)']
    path = composition_path(overlay, project_dir)
    if not path.exists():
        if overlay.get('template'):
            return [f'unknown plate template "{overlay["template"]}" (have: {", ".join(templates()) or "none"})']
        return [f'plate file not found: {path}']
    text = path.read_text(encoding='utf-8')
    try:
        _, defaults = meta(text)
    except ValueError:
        return [f'plate "{path.stem}": the defaults in its <!-- plate: ... --> comment are not valid JSON']
    given = {**defaults, **(overlay.get('params') or {})}
    missing = [key for key in params_of(text) if key not in given]
    if missing:
        errors.append(f'plate "{path.stem}" needs params: {", ".join(missing)}')
    for key in ('image', 'video', 'logo'):
        if key in given and file_param(given[key], project_dir) is None:
            errors.append(f'plate "{path.stem}": {key} file not found: {given[key]}')
    beats = overlay.get('beats')
    if beats is not None and not (isinstance(beats, list) and all(isinstance(t, (int, float)) for t in beats)):
        errors.append('beats must be a list of times (source seconds with "at", output seconds with "out")')
    elif beats and beats != sorted(beats):
        errors.append('beats must be in order')
    if overlay.get('duration') is not None and not 0.5 <= float(overlay['duration']) <= 30:
        errors.append('a plate lasts 0.5-30 seconds')
    if npx() is None:
        errors.append('plates need Node.js (npx) to render with HyperFrames: install Node.js 22+')
    return errors


def text_value(value):
    """Escape a text param for HTML; *word* becomes the voice-blue keyword."""
    escaped = html.escape(str(value), quote=True)
    return re.sub(r'\*([^*]+)\*', r'<span class="voice">\1</span>', escaped)


def fill(text, values):
    """Replace every {{key}} with values[key]. Raises KeyError naming what is missing."""
    missing = sorted({key for key in PLACEHOLDER.findall(text) if key not in values})
    if missing:
        raise KeyError(f'missing plate values: {", ".join(missing)}')
    return PLACEHOLDER.sub(lambda match: str(values[match.group(1)]), text)


def file_param(value, project_dir):
    """The file a param names (absolute, or relative to the project folder), or None for text."""
    if not isinstance(value, str) or not Path(value).suffix or len(value) > 400:
        return None
    for candidate in (Path(value), Path(project_dir) / value if project_dir else None):
        try:
            if candidate is not None and candidate.is_file():
                return candidate
        except (OSError, ValueError):   # text that isn't a valid path on this system
            return None
    return None


def values_for(overlay, size, fps, brand, assets, defaults=None, project_dir=None):
    """Everything a template can use. `assets` collects {relative name: source path} for file params."""
    width, height = size
    duration = float(overlay.get('duration', DEFAULT_DURATION))
    values = {'width': width, 'height': height, 'duration': f'{duration:g}', 'fps': f'{fps:g}',
              'unit': f'{min(width, height) / 1080:.4f}'}
    for key, value in brand.items():
        if not key.startswith('_'):
            values[f'brand.{key}'] = html.escape(str(value), quote=True)
    for key, value in {**(defaults or {}), **(overlay.get('params') or {})}.items():
        candidate = file_param(value, project_dir)
        if candidate is not None:
            name = f'assets/{key}{candidate.suffix.lower()}'
            assets[name] = candidate
            values[key] = name
        else:
            values[key] = text_value(value)
    return values


def plate_key(text, assets, size, fps):
    digest = hashlib.sha1()
    digest.update(json.dumps([PLATE_FORMAT, VERSION, text, list(size), fps]).encode())
    for name in sorted(assets):
        digest.update(name.encode())
        digest.update(Path(assets[name]).read_bytes())
    for font in FONTS:   # a changed font file re-renders the plates that use it
        path = media.ASSETS / 'fonts' / font
        if path.exists():
            digest.update(f'{font}:{path.stat().st_size}'.encode())
    return digest.hexdigest()[:20]


def prepare(overlay, size, fps, brand, project_dir):
    """Fill the composition. Returns (html, assets, cache key)."""
    path = composition_path(overlay, project_dir)
    assets = {}
    source = path.read_text(encoding='utf-8')
    text = fill(source, values_for(overlay, size, fps, brand, assets, meta(source)[1], project_dir))
    if not overlay.get('template'):
        # a hand-written composition may reference files beside it
        for sibling in path.parent.iterdir():
            if sibling.is_file() and sibling.suffix.lower() not in ('.html', '.webm', '.json'):
                assets.setdefault(sibling.name, sibling)
    return text, assets, plate_key(text, assets, size, fps)


def build(overlay, size, fps, brand, project_dir, log=None):
    """Render a plate to a transparent WebM (cached) and return its path."""
    text, assets, key = prepare(overlay, size, fps, brand, project_dir)
    out = cache_dir() / f'{key}.webm'
    if out.exists() and out.stat().st_size > 0:
        return out
    launcher = npx()
    if launcher is None:
        raise media.FFmpegError('plates need Node.js (npx) to render with HyperFrames')
    work = cache_dir() / key
    shutil.rmtree(work, ignore_errors=True)
    (work / 'fonts').mkdir(parents=True)
    (work / 'index.html').write_text(text, encoding='utf-8')
    for font in FONTS:
        if (media.ASSETS / 'fonts' / font).exists():
            shutil.copy2(media.ASSETS / 'fonts' / font, work / 'fonts' / font)
    for name, source in assets.items():
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, work / name)
    tmp = out.with_suffix('.tmp.webm')
    media.run([launcher, '--yes', f'hyperframes@{VERSION}', 'render', '--format', 'webm',
               '--fps', f'{fps:g}', '--output', tmp], log=log, cwd=work)
    if not tmp.exists() or tmp.stat().st_size == 0:
        raise media.FFmpegError(f'HyperFrames wrote no video for plate {composition_path(overlay, project_dir).name}')
    tmp.replace(out)
    shutil.rmtree(work, ignore_errors=True)
    return out


def preview(plate, size, duration, out, background='#3A3A3A'):
    """A strip of three frames of a plate over a grey ground, to look at before rendering the edit."""
    width, height = size
    times = [duration * share for share in (0.2, 0.5, 0.8)]
    parts = []
    for n, t in enumerate(times):
        part = Path(out).with_name(f'{Path(out).stem}-{n}.png')
        media.run([media.ffmpeg(), '-hide_banner', '-v', 'error', '-y',
                   '-f', 'lavfi', '-i', f'color=c={background}:s={width}x{height}:d={duration:.3f}',
                   '-c:v', 'libvpx-vp9', '-i', plate,
                   '-filter_complex', f'[0][1]overlay=0:0,trim=start={t:.3f},setpts=PTS-STARTPTS,scale=640:-2',
                   '-frames:v', '1', part])
        parts.append(part)
    media.run([media.ffmpeg(), '-hide_banner', '-v', 'error', '-y', *[arg for p in parts for arg in ('-i', p)],
               '-filter_complex', f'hstack=inputs={len(parts)}', '-frames:v', '1', out])
    for part in parts:
        part.unlink(missing_ok=True)
    return str(out)


AGENT_FILES = ('CLAUDE.md', 'AGENTS.md', '.cursorrules')   # instructions HyperFrames drops into a capture


def capture(url, out_dir, log=None, screenshots=12):
    """Screenshot a web page with `hyperframes capture`, locally (no AI captioning). Returns what it saved.

    The page is loaded in headless Chrome on this machine; pages behind a login come out as the login page.
    """
    if not re.match(r'^https?://', url):
        raise media.FFmpegError(f'capture needs an http(s) URL, not "{url}"')
    launcher = npx()
    if launcher is None:
        raise media.FFmpegError('capture needs Node.js (npx) to run HyperFrames')
    out_dir = Path(out_dir)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    media.run([launcher, '--yes', f'hyperframes@{VERSION}', 'capture', url, '-o', out_dir.name,
               '--skip-vision', '--json', '--max-screenshots', str(screenshots)], log=log, cwd=out_dir.parent)
    if not (out_dir / 'screenshots').exists():
        raise media.FFmpegError(f'HyperFrames saved no screenshots of {url}')
    for name in AGENT_FILES:
        (out_dir / name).unlink(missing_ok=True)
    shots = sorted(p for p in (out_dir / 'screenshots').glob('*.png'))
    title = ''
    if (out_dir / 'meta.json').exists():
        title = media.read_json(out_dir / 'meta.json').get('name', '')
    sheet = out_dir / 'screenshots' / 'contact-sheet.jpg'
    return {'url': url, 'title': title, 'folder': str(out_dir), 'screenshots': [str(p) for p in shots],
            'contact_sheet': str(sheet) if sheet.exists() else None,
            'text': str(out_dir / 'extracted' / 'visible-text.txt')}


LIBVPX = {'vp9': 'libvpx-vp9', 'vp8': 'libvpx'}


def video_codec(path):
    """The first video stream's codec name, or None when it can't be read."""
    try:
        output = media.run([media.ffprobe(), '-v', 'error', '-select_streams', 'v:0',
                            '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', path])
    except media.FFmpegError:
        return None
    return output.strip().splitlines()[0].strip() if output.strip() else None


def decoder_args(path):
    """VP8/VP9 WebM overlays keep their transparency only through libvpx: FFmpeg's own decoders drop alpha.

    Other codecs in a .webm (AV1 downloads) keep FFmpeg's default decoder; forcing libvpx would fail on them.
    """
    if not str(path).lower().endswith('.webm'):
        return []
    decoder = LIBVPX.get(video_codec(path))
    return ['-c:v', decoder] if decoder else []
