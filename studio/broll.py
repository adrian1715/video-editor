"""B-roll library: an index of Adrian's own footage, so an edit can cut to real proof by topic.

The footage stays where it is (by default ~/Videos/Content Creation: his creative footage, sorted
by project; the rest of ~/Videos is raw OBS recordings and videos that aren't his); nothing is
copied, moved or changed. Clips he puts in a "B-roll" folder (subfolders become tags: B-roll/Gaming
-> "gaming") rank first. The index lives in assets/broll/ (git-ignored: it holds his paths and
notes): library.json plus a contact sheet per file in sheets/.

    scan   walk the roots, add new files (duration, fingerprint, tags from folder and file names,
           a 12-frame contact sheet), keep the notes already written, mark vanished files missing
    note   the editor's description and tags for a file after looking at its sheet; or private
    find   rank files for a topic ("cold shower", "writing at night", "producer")
    frames a closer contact sheet of one file's time range, to choose the exact moment

In an EDL a clip is a muted `video` overlay: {"type": "video", "file": <path>, "from": <seconds
into the file>, "duration": 3, "position": "full"}.
"""
import re
import time
from datetime import datetime
from pathlib import Path

from . import frames, media, project as projects

LIBRARY = media.ASSETS / 'broll'
VIDEO_TYPES = {'.mp4', '.mkv', '.mov', '.webm', '.avi', '.m4v'}
SKIP_DIRS = {'.cache', 'node_modules', 'renders', 'sources'}
STILL_RECORDING = 10 * 60   # a file written to in the last 10 minutes may still be recording
SHEET_FRAMES = 12
MIN_DURATION = 2.0
CURATED = {'broll', 'brolls'}   # a folder named "B-roll" holds footage Adrian set aside for edits: it ranks first
# words in file and folder names that say nothing about the content
NOISE = {'mp4', 'mkv', 'mov', 'webm', 'pxl', 'video', 'whatsapp', 'at', 'part', 'final', 'the', 'a', 'an',
         'and', 'of', 'to', 'in', 'on', 'for', 'with', 'my', 'edits', 'highlights', 'copy'}


def default_roots():
    return [Path.home() / 'Videos' / 'Content Creation']


def index_path():
    return LIBRARY / 'library.json'


def load():
    if index_path().exists():
        return media.read_json(index_path())
    return {'roots': [str(p) for p in default_roots()], 'files': {}}


def under(path, roots):
    """Is the file inside one of the roots?"""
    path = Path(path)
    return any(path == Path(root) or Path(root) in path.parents for root in roots)


def save(index):
    LIBRARY.mkdir(parents=True, exist_ok=True)
    media.write_json(index_path(), index)


def words_of(text):
    """Lowercase content words of a name: no dates, times, numbers, ids or noise words."""
    found = []
    for word in re.split(r'[^a-zA-Z0-9\']+', text.lower()):
        word = word.strip("'")
        if len(word) < 2 or word in NOISE or not re.search(r'[a-z]', word):
            continue
        if re.fullmatch(r'[a-z0-9]{8,}', word) and re.search(r'\d', word):   # random ids like 7ba17c94
            continue
        if word.endswith("'s"):
            word = word[:-2]
        found.append(word)
    return found


def tags_for(path, root):
    """Tags from the folders under the root and the file name, most general first."""
    return path_tags(Path(path).relative_to(root))


def path_tags(relative):
    relative = Path(relative)
    tags = []
    for part in [*relative.parent.parts, relative.stem]:
        if re.sub(r'[^a-z]', '', part.lower()) in CURATED:
            continue   # the B-roll folder itself becomes the "b-roll" tag below, not "roll"
        for word in words_of(part):
            if word not in tags:
                tags.append(word)
    if any(part.endswith(' - edits') for part in relative.parent.parts):
        tags.append('past video')
    if any(re.sub(r'[^a-z]', '', part.lower()) in CURATED for part in relative.parent.parts):
        tags.append('b-roll')
    return tags


def candidates(roots, now=None):
    """Video files under the roots that are finished (not still being written)."""
    now = now or time.time()
    found, recording = [], []
    for root in roots:
        root = Path(root)
        if not root.is_dir():
            continue
        for path in sorted(root.rglob('*')):
            if path.suffix.lower() not in VIDEO_TYPES or not path.is_file():
                continue
            if any(part in SKIP_DIRS for part in path.relative_to(root).parts[:-1]):
                continue
            if now - path.stat().st_mtime < STILL_RECORDING:
                recording.append(str(path))
                continue
            found.append((root, path))
    return found, recording


def scan(roots=None, log=print):
    """Bring the index up to date with the files under the roots. Returns a summary."""
    index = load()
    roots = [Path(r) for r in (roots or default_roots())]
    index['roots'] = [str(r) for r in roots]
    files = index.setdefault('files', {})
    by_path = {entry['path']: fid for fid, entry in files.items()}
    found, recording = candidates(roots)
    added, moved, failed, seen = [], [], [], set()
    for root, path in found:
        known = by_path.get(str(path))
        if known and files[known].get('size') == path.stat().st_size:
            seen.add(known)
            files[known].pop('missing', None)
            continue
        if known:   # the file changed (re-saved, re-encoded): index it afresh, keeping the notes
            old = files.pop(known)
            carried = {key: old[key] for key in ('description', 'private') if old.get(key)}
            carried_tags = [tag for tag in old.get('tags', []) if tag not in tags_for(path, root)]
        else:
            carried, carried_tags = {}, []
        try:
            fid = projects.fingerprint(path)
            if fid in files:   # same file, new place or name: keep its notes, rebuild the tags from the new path
                entry = files[fid]
                old_path_tags = path_tags(Path(entry.get('folder', '.')) / entry.get('name', ''))
                own_tags = [tag for tag in entry.get('tags', []) if tag not in old_path_tags]
                new_path_tags = tags_for(path, root)
                entry.update(path=str(path), folder=str(path.parent.relative_to(root)), name=path.name,
                             size=path.stat().st_size,
                             tags=new_path_tags + [tag for tag in own_tags if tag not in new_path_tags])
                files[fid].pop('missing', None)
                seen.add(fid)
                moved.append(str(path))
                continue
            info = media.probe(path)
            if not info.get('has_video') or info['duration'] < MIN_DURATION:
                continue
            log(f'  indexing {path.relative_to(root)} ({media.clock(info["duration"])})')
            sheet = LIBRARY / 'sheets' / f'{fid}.jpg'
            frames.overview(str(path), info['duration'], sheet, count=SHEET_FRAMES)
            files[fid] = {
                'path': str(path), 'folder': str(path.parent.relative_to(root)), 'name': path.name,
                'size': path.stat().st_size, 'duration': round(info['duration'], 2),
                'width': info.get('width'), 'height': info.get('height'),
                'date': datetime.fromtimestamp(path.stat().st_mtime).strftime('%Y-%m-%d'),
                'tags': tags_for(path, root) + carried_tags, 'description': '', 'private': False, 'sheet': str(sheet),
            }
            files[fid].update(carried)
            seen.add(fid)
            added.append(str(path))
        except (media.FFmpegError, OSError, ValueError) as error:
            failed.append({'path': str(path), 'error': str(error).splitlines()[0]})
    # only footage inside the roots is his content: drop what an earlier, wider scan picked up.
    # This runs after the walk, so a file that was only renamed or moved in has been matched (notes kept).
    dropped = [files.pop(fid)['path'] for fid in [f for f, e in files.items() if f not in seen and not under(e['path'], roots)]]
    missing = []
    for fid, entry in files.items():
        if fid not in seen and not Path(entry['path']).exists():
            entry['missing'] = True
            missing.append(entry['path'])
    save(index)
    return {'index': str(index_path()), 'roots': index['roots'], 'files': len(files), 'added': added, 'moved': moved,
            'dropped_outside_roots': dropped,
            'skipped_still_recording': recording, 'missing': missing, 'failed': failed,
            'undescribed': [fid for fid, e in files.items() if not e.get('description') and not e.get('private')]}


def note(fid, description=None, tags=None, private=None):
    """The editor's notes on one file. Tags are added to the ones from its path."""
    index = load()
    entry = index['files'].get(fid)
    if entry is None:
        raise SystemExit(f'no b-roll file with id {fid} (python -m studio broll find shows the ids)')
    if description is not None:
        entry['description'] = description.strip()
    for tag in tags or []:
        tag = tag.strip().lower()
        if tag and tag not in entry['tags']:
            entry['tags'].append(tag)
    if private is not None:
        entry['private'] = bool(private)
    save(index)
    return {'id': fid, **entry}


def score(entry, query_words):
    """How well a file matches: tags and description count most, the folder and name a little."""
    tags = {w for tag in entry.get('tags', []) for w in words_of(tag)}
    described = set(words_of(entry.get('description', '')))
    named = set(words_of(entry.get('folder', ''))) | set(words_of(Path(entry.get('name', '')).stem))
    total = 0.0
    for word in query_words:
        if word in tags:
            total += 3
        if word in described:
            total += 2
        if word in named:
            total += 1
        # partial matches ("shower" in "showering", "writ" in "writing")
        if not (word in tags or word in described or word in named) and len(word) >= 4:
            if any(word in other or other in word for other in tags | described | named if len(other) >= 4):
                total += 1
    if total and 'b-roll' in entry.get('tags', []):
        total += 2   # set aside by Adrian for edits
    return total


def find(query, limit=8, include_private=False):
    index = load()
    query_words = words_of(query)
    ranked = []
    for fid, entry in index.get('files', {}).items():
        if entry.get('missing') or (entry.get('private') and not include_private):
            continue
        points = score(entry, query_words)
        if points > 0:
            ranked.append((points, fid, entry))
    ranked.sort(key=lambda item: (-item[0], item[2].get('date', '')))
    return [{'id': fid, 'score': points, 'path': e['path'], 'duration': e['duration'], 'date': e.get('date'),
             'tags': e.get('tags', []), 'description': e.get('description', ''), 'sheet': e.get('sheet')}
            for points, fid, e in ranked[:limit]]


def frame_sheet(fid, start=None, end=None, every=None, out=None):
    """A closer look at one file: frames across [start, end] to choose the exact "from"."""
    entry = load()['files'].get(fid)
    if entry is None:
        raise SystemExit(f'no b-roll file with id {fid}')
    start = max(0.0, start or 0.0)
    end = min(end or entry['duration'], entry['duration'])
    step = every or max(0.5, (end - start) / 16)
    times = []
    t = start
    while t < end and len(times) < 48:
        times.append(round(t, 2))
        t += step
    out = out or LIBRARY / 'sheets' / f'{fid}-{int(start)}-{int(end)}.jpg'
    return {'id': fid, 'path': entry['path'], 'sheet': frames.sheet(entry['path'], times, out)}
