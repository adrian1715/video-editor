"""Project workspace: output/<name>/ holds everything generated for one video.

Layout:
  project.json        sources (id -> path + probe), language
  sources/<id>.words.json   word-level transcript per source
  takes.md            readable transcript for Claude (see analyze.py)
  overview-<id>.jpg   contact sheet of each source
  plan.md             Claude's editorial plan
  edits/<edit>.json   one EDL per deliverable (youtube, short-1, ...)
  renders/<edit>/     render outputs, QA, thumbnail, publish notes
"""
import hashlib
import re
from pathlib import Path

from . import media

SOURCE_IDS = 'abcdefghijklmnopqrstuvwxyz'
VIDEO_EXTENSIONS = {'.mp4', '.mov', '.mkv', '.webm', '.avi', '.m4v', '.mts', '.wav', '.mp3', '.m4a', '.flac'}


def slug(text):
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', ' ', text).strip()
    return re.sub(r'\s+', ' ', text)[:80] or 'video'


def expand_inputs(paths):
    """Files are kept in the given order; folders contribute their media files sorted by name."""
    files = []
    for raw in paths:
        path = Path(raw).expanduser().resolve()
        if path.is_dir():
            files += sorted(p for p in path.iterdir() if p.suffix.lower() in VIDEO_EXTENSIONS)
        elif path.exists():
            files.append(path)
        else:
            raise SystemExit(f'Not found: {raw}')
    if not files:
        raise SystemExit('No video files given.')
    return files


def default_name(files):
    first = files[0]
    if len(files) > 1 and all(f.parent == first.parent for f in files):
        return slug(first.parent.name)
    return slug(first.stem)


def folder(name):
    return media.OUTPUT / slug(name)


def load(name_or_path):
    """Accept a project name, its folder, or any file inside it."""
    path = Path(name_or_path)
    for candidate in (path, *path.parents) if path.exists() else (folder(str(name_or_path)),):
        if (candidate / 'project.json').exists():
            data = media.read_json(candidate / 'project.json')
            data['dir'] = candidate
            return data
    raise SystemExit(f'No project found for {name_or_path}. Run: python -m studio prepare "<video>"')


def save(project):
    data = {k: v for k, v in project.items() if k != 'dir'}
    media.write_json(Path(project['dir']) / 'project.json', data)


def create(files, name=None):
    """Create or refresh a project for these source files."""
    directory = folder(name or default_name(files))
    existing = media.read_json(directory / 'project.json') if (directory / 'project.json').exists() else {'sources': {}}
    by_path = {s['path']: sid for sid, s in existing['sources'].items()}
    sources = {}
    for index, file in enumerate(files):
        sid = by_path.get(str(file)) or SOURCE_IDS[index]
        info = media.probe(file)
        sources[sid] = {'path': str(file), 'name': file.name, 'fingerprint': fingerprint(file), **info}
    project = {**existing, 'name': directory.name, 'sources': sources, 'dir': directory}
    directory.mkdir(parents=True, exist_ok=True)
    save(project)
    return project


def fingerprint(path, chunk=1 << 20):
    """Cheap identity for a media file: size + first and last megabyte."""
    path = Path(path)
    digest = hashlib.sha1(str(path.stat().st_size).encode())
    with path.open('rb') as handle:
        digest.update(handle.read(chunk))
        if path.stat().st_size > chunk:
            handle.seek(-chunk, 2)
            digest.update(handle.read(chunk))
    return digest.hexdigest()[:16]


def words_path(project, sid):
    return Path(project['dir']) / 'sources' / f'{sid}.words.json'


def words(project, sid):
    """Word list [{start, end, text}] for one source (empty if not transcribed / no speech)."""
    path = words_path(project, sid)
    return media.read_json(path)['words'] if path.exists() else []


def source_path(project, sid):
    try:
        return project['sources'][sid]['path']
    except KeyError:
        raise SystemExit(f'Unknown source "{sid}". Sources: {", ".join(project["sources"])}')
