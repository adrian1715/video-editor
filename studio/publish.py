"""Publishing notes (titles, description, chapters, credits, tags) and delivery."""
import shutil
from pathlib import Path

from . import audio, captions, edl as edls, media, project as projects, render


def chapters(edl, timeline):
    """YouTube chapters from chapter overlays; omitted unless YouTube's rules are met."""
    marks = []
    for overlay in edl.get('overlays') or []:
        if overlay.get('type') == 'chapter':
            t = captions.overlay_time(overlay, timeline)
            if t is not None:
                marks.append((t, overlay.get('title') or overlay.get('text', '')))
    marks.sort()
    if marks and marks[0][0] > 0.5:
        marks.insert(0, (0.0, edl.get('publish', {}).get('intro_chapter', 'Intro')))
    elif marks:
        marks[0] = (0.0, marks[0][1])
    ok = len(marks) >= 3 and all(b[0] - a[0] >= 10 for a, b in zip(marks, marks[1:])) and timeline['duration'] - marks[-1][0] >= 10
    return [f'{media.clock(t)} {title}' for t, title in marks] if ok else []


def write(edl_path):
    edl, project = edls.load(edl_path)
    out_dir = render.render_dir(edl, project)
    timeline = media.read_json(out_dir / 'timeline.json')
    pub = edl.get('publish') or {}
    lines = [f'# {edl["title"]}', '']
    if pub.get('titles'):
        lines += ['## Title options', ''] + [f'{i}. {t}' for i, t in enumerate(pub['titles'], 1)] + ['']
    description = [pub.get('description', '').strip()]
    marks = chapters(edl, timeline)
    if marks:
        description += ['', 'Chapters:'] + marks
    credit_lines = audio.credits(edl)
    if credit_lines:
        description += ['', 'Music:'] + credit_lines
    if pub.get('hashtags'):
        description += ['', ' '.join(h if h.startswith('#') else f'#{h}' for h in pub['hashtags'])]
    lines += ['## Description', '', '\n'.join(description).strip(), '']
    if pub.get('tags'):
        lines += ['## Tags', '', ', '.join(pub['tags']), '']
    if pub.get('pinned_comment'):
        lines += ['## Pinned comment', '', pub['pinned_comment'], '']
    thumb = out_dir / 'thumbnail.jpg'
    if thumb.exists():
        lines += ['## Thumbnail', '', str(thumb), '']
    if pub.get('notes'):
        lines += ['## Notes for Adrian', ''] + [f'- {n}' for n in pub['notes']] + ['']
    path = out_dir / 'publish.md'
    path.write_text('\n'.join(lines), encoding='utf-8')
    return str(path)


def unique(path):
    path = Path(path)
    if not path.exists():
        return path
    n = 2
    while (candidate := path.with_name(f'{path.stem} ({n}){path.suffix}')).exists():
        n += 1
    return candidate


def deliver(edl_path, destination=None):
    """Copy the finished video (+ thumbnail and publish notes) beside the first source, never overwriting."""
    edl, project = edls.load(edl_path)
    out_dir = render.render_dir(edl, project)
    video = Path(media.read_json(out_dir / 'render.json')['video'])
    first_source = Path(next(iter(project['sources'].values()))['path'])
    target_dir = Path(destination) if destination else first_source.parent / f'{project["name"]} - edits'
    target_dir.mkdir(parents=True, exist_ok=True)
    delivered = {}
    name = projects.slug(edl['title'])  # titles may contain ? : etc.
    for src, suffix in ((video, '.mp4'), (out_dir / 'thumbnail.jpg', ' - thumbnail.jpg'), (out_dir / 'publish.md', ' - publish.md')):
        if src.exists():
            target = unique(target_dir / f'{name}{suffix}')
            shutil.copy2(src, target)
            delivered[src.name] = str(target)
    return delivered
