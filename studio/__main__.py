"""python -m studio <command> ... (results are JSON on stdout; progress goes to stderr)."""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

from . import analyze, audio, broll, captions, edl as edls, faces, frames, logos, media, plates, project as projects, publish, qa, render, sfx, thumbnail, transcribe


def emit(data):
    print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_prepare(args):
    files = projects.expand_inputs(args.inputs)
    project = projects.create(files, args.name)
    for sid, source in project['sources'].items():
        data = transcribe.transcribe_source(project, sid, args.language, args.force)
        source['language'] = data.get('language')
    projects.save(project)
    takes = analyze.write_takes(project)
    overviews, face_info = {}, {}
    for sid, source in project['sources'].items():
        if not source.get('has_video'):
            continue
        out = Path(project['dir']) / f'overview-{sid}.jpg'
        if not out.exists() or args.force:
            count = 16 if source['duration'] > 120 else 8
            frames.overview(source['path'], source['duration'], out, count=count, grid=True)
        overviews[sid] = str(out)
        cached = Path(project['dir']) / f'faces-{sid}.json'
        if cached.exists():
            face_info[sid] = media.read_json(cached)
        else:
            found = faces.scan(source['path'], source['duration'])
            if found is not None:
                media.write_json(cached, found)
                face_info[sid] = found
    emit({'project': str(project['dir']), 'takes': str(takes), 'overview_sheets': overviews,
          'sources': {sid: {k: s.get(k) for k in ('name', 'duration', 'width', 'height', 'fps', 'language')}
                      for sid, s in project['sources'].items()},
          'faces': {sid: {k: v for k, v in f.items() if k != 'detections'} for sid, f in face_info.items()}
          or 'OpenCV not installed: read face/webcam positions from the gridded overview sheets'})


def cmd_takes(args):
    emit({'takes': str(analyze.write_takes(projects.load(args.project)))})


def cmd_frames(args):
    project = projects.load(args.project)
    source = project['sources'][args.src]
    if args.at:
        times = [float(t) for t in args.at.split(',')]
    else:
        start = args.start or 0.0
        end = min(args.end or source['duration'], source['duration'])
        step = args.every or max(1.0, (end - start) / 16)
        times, t = [], start
        while t < end and len(times) < 48:
            times.append(t)
            t += step
    out = args.out or Path(project['dir']) / 'frames' / f'{args.src}-{times[0]:.1f}-{times[-1]:.1f}.jpg'
    emit({'sheet': frames.sheet(source['path'], times, out, grid=args.grid)})


def cmd_check(args):
    edl, project = edls.load(args.edl)
    errors, warnings = edls.validate(edl, project)
    if errors:
        emit({'ok': False, 'errors': errors, 'warnings': warnings})
        sys.exit(1)
    timeline = edls.build_timeline(edl, project)
    emit({'ok': True, 'warnings': warnings, **edls.summary(edl, project, timeline)})


def cmd_render(args):
    emit(render.render(args.edl, draft=args.draft))


def cmd_qa(args):
    emit(qa.check(args.edl))


def cmd_thumbnail(args):
    edl, project = edls.load(args.edl)
    out = render.render_dir(edl, project) / 'thumbnail.jpg'
    emit({'thumbnail': thumbnail.make(project['dir'], args.src, args.at, args.text, out, side=args.side, sub=args.sub)})


def cmd_publish(args):
    emit({'publish': publish.write(args.edl)})


def cmd_deliver(args):
    emit({'delivered': publish.deliver(args.edl, args.to)})


def cmd_music(args):
    tracks = audio.library()
    emit({'tracks': [{k: t.get(k) for k in ('id', 'title', 'artist', 'moods', 'energy', 'license')} for t in tracks],
          'note': 'Use the id in an EDL music cue. Own songs: drop files into assets/music/own/.' if tracks else
                  'No music yet: run npm run setup, or drop files into assets/music/own/.'})


def cmd_sfx(args):
    emit({'generated': sfx.generate()})


def cmd_transcript(args):
    """Plain timestamped transcript, paragraph per pause, saved beside the source."""
    project = projects.load(args.project)
    written = []
    for sid, source in project['sources'].items():
        words = projects.words(project, sid)
        paragraphs, current = [], []
        for w in words:
            if current and (w['start'] - current[-1]['end'] > 1.5 or
                            (current[-1]['text'].endswith(('.', '?', '!')) and w['start'] - current[0]['start'] > 45)):
                paragraphs.append(current)
                current = []
            current.append(w)
        if current:
            paragraphs.append(current)
        text = '\n\n'.join(f'[{media.clock(p[0]["start"])}] ' + ' '.join(w['text'] for w in p) for p in paragraphs)
        target = publish.unique(Path(source['path']).with_name(Path(source['path']).stem + ' - transcript.txt'))
        target.write_text(text + '\n', encoding='utf-8')
        written.append(str(target))
    emit({'transcripts': written})


def cmd_plates(args):
    """List plate templates, or render an EDL's plates and make a preview strip of each."""
    if not args.edl:
        emit({'templates': plates.templates(), 'hyperframes': plates.VERSION,
              'node': bool(plates.npx()) or 'not found: plates need Node.js 22+ (npx)'})
        return
    edl, project = edls.load(args.edl)
    if not edls.feature(edl, 'plates'):
        emit({'plates': [], 'note': 'Plates are off for this edit (features.plates). Turn them on with '
                                    '"features": {"plates": true} in the EDL or npm run edit -- --with plates.'})
        return
    size, fps = edls.output_size(edl), edls.output_fps(edl, project)
    brand = edls.style()['brand']
    out_dir = render.render_dir(edl, project) / 'plates'
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    timeline = None
    for number, overlay in enumerate(edl.get('overlays') or []):
        if overlay.get('type') != 'plate' or (args.only and number + 1 not in args.only):
            continue
        errors = plates.problems(overlay, project['dir'])
        if errors:
            results.append({'overlay': number + 1, 'errors': errors})
            continue
        name = overlay.get('template') or Path(overlay['file']).stem
        print(f'plate {number + 1}: {name}', file=sys.stderr, flush=True)
        if overlay.get('beats'):
            # beats land on the cut's timing, exactly as in the render
            timeline = timeline or edls.build_timeline(edl, project)
            start = captions.overlay_time(overlay, timeline)
            duration = float(overlay.get('duration', plates.DEFAULT_DURATION))
            start, _ = edls.steady_span(start, start + duration, timeline)
            overlay = render.plate_overlay(overlay, start, timeline)
        plate = plates.build(overlay, size, fps, brand, project['dir'], log=out_dir / 'plates.log')
        duration = float(overlay.get('duration', plates.DEFAULT_DURATION))
        strip = plates.preview(plate, size, duration, out_dir / f'plate-{number + 1}-{name}.png')
        results.append({'overlay': number + 1, 'name': name, 'video': str(plate), 'preview': strip})
    emit({'plates': results, 'note': 'Look at every preview strip (20%, 50%, 80% of each plate) before rendering the edit.'})


def cmd_broll(args):
    """Adrian's own footage as b-roll: index it, describe it, find it, look closer."""
    if args.action == 'scan':
        emit(broll.scan(args.root or None, log=lambda line: print(line, file=sys.stderr, flush=True)))
    elif args.action == 'find':
        emit({'matches': broll.find(' '.join(args.words), limit=args.limit, include_private=args.all),
              'note': 'Look at a match\'s sheet before using it; broll frames <id> --start --end for the exact moment.'})
    elif args.action == 'note':
        if not args.words:
            raise SystemExit('broll note <id> [--description ...] [--tags a,b] [--private | --public]')
        private = True if args.private else False if args.public else None
        tags = args.tags.split(',') if args.tags else None
        emit(broll.note(args.words[0], args.description, tags, private))
    elif args.action == 'frames':
        if not args.words:
            raise SystemExit('broll frames <id> [--start S] [--end S] [--every S]')
        emit(broll.frame_sheet(args.words[0], args.start, args.end, args.every))
    elif args.action == 'list':
        index = broll.load()
        emit({'roots': index.get('roots'), 'files': [
            {'id': fid, 'path': e['path'], 'duration': e['duration'], 'tags': e['tags'], 'description': e['description'],
             'private': e.get('private', False), 'missing': e.get('missing', False), 'sheet': e.get('sheet')}
            for fid, e in index.get('files', {}).items()]})


def cmd_capture(args):
    """Screenshots of a web page (an app, a product site) for `screenshot` plates."""
    name = args.name or re.sub(r'[^a-z0-9]+', '-', re.sub(r'^https?://(www\.)?', '', args.url.lower())).strip('-')[:40]
    base = Path(projects.load(args.project)['dir']) if args.project else media.OUTPUT
    emit(plates.capture(args.url, base / 'captures' / name, log=base / 'captures' / f'{name}.log'))


def cmd_logo(args):
    emit(logos.fetch(args.name, entity=args.id, force=args.force))


def cmd_feedback(args):
    path = media.ROOT / 'profile' / 'feedback.md'
    stamp = datetime.date.today().isoformat()
    with path.open('a', encoding='utf-8') as handle:
        handle.write(f'\n- {stamp} [{args.project}] {args.text.strip()}\n')
    emit({'saved': str(path)})


def main(argv=None):
    parser = argparse.ArgumentParser(prog='python -m studio', description='Mechanical half of the auto-editor.')
    sub = parser.add_subparsers(dest='command', required=True)

    p = sub.add_parser('prepare', help='transcribe + takes.md + overview sheets for new footage')
    p.add_argument('inputs', nargs='+')
    p.add_argument('--name')
    p.add_argument('--language', help='force a language code (en, pt, ...)')
    p.add_argument('--force', action='store_true', help='redo transcription and sheets')
    p.set_defaults(func=cmd_prepare)

    p = sub.add_parser('takes', help='rewrite takes.md')
    p.add_argument('project')
    p.set_defaults(func=cmd_takes)

    p = sub.add_parser('frames', help='contact sheet of source frames')
    p.add_argument('project')
    p.add_argument('--src', default='a')
    p.add_argument('--at', help='comma-separated source seconds')
    p.add_argument('--start', type=float)
    p.add_argument('--end', type=float)
    p.add_argument('--every', type=float)
    p.add_argument('--grid', action='store_true', help='draw a 10%% grid to read normalized positions')
    p.add_argument('--out')
    p.set_defaults(func=cmd_frames)

    for name, func, text in (('check', cmd_check, 'validate an EDL and show the resulting timeline'),
                             ('render', cmd_render, 'render an EDL'), ('qa', cmd_qa, 'check a render and make review sheets'),
                             ('publish', cmd_publish, 'write publish.md for a render')):
        p = sub.add_parser(name, help=text)
        p.add_argument('edl')
        if name == 'render':
            p.add_argument('--draft', action='store_true', help='half-size fast preview')
        p.set_defaults(func=func)

    p = sub.add_parser('thumbnail', help='make thumbnail.jpg for an edit')
    p.add_argument('edl')
    p.add_argument('--src', default='a')
    p.add_argument('--at', type=float, required=True, help='source seconds of the frame')
    p.add_argument('--text', required=True, help='2-5 words; *word* = voice blue')
    p.add_argument('--sub', help='optional supporting line (mono, uppercase, muted)')
    p.add_argument('--side', choices=['left', 'right'], default='left', help='where the text goes')
    p.set_defaults(func=cmd_thumbnail)

    p = sub.add_parser('deliver', help='copy the finished video beside the source')
    p.add_argument('edl')
    p.add_argument('--to')
    p.set_defaults(func=cmd_deliver)

    sub.add_parser('music', help='list music tracks').set_defaults(func=cmd_music)
    sub.add_parser('sfx', help='(re)generate sound effects').set_defaults(func=cmd_sfx)

    p = sub.add_parser('transcript', help='export a plain transcript beside the source')
    p.add_argument('project')
    p.set_defaults(func=cmd_transcript)

    p = sub.add_parser('logo', help='fetch a brand logo card (assets/logos/) for image overlays')
    p.add_argument('name', help='brand or product, e.g. "Tinder", "Microsoft Word"')
    p.add_argument('--id', help='Wikidata id (Q...) when the name is ambiguous')
    p.add_argument('--force', action='store_true', help='fetch again even if cached')
    p.set_defaults(func=cmd_logo)

    p = sub.add_parser('plates', help='list motion-plate templates, or render and preview an EDL\'s plates (HyperFrames)')
    p.add_argument('edl', nargs='?')
    p.add_argument('--only', type=int, nargs='+', help='overlay numbers (1-based) to render')
    p.set_defaults(func=cmd_plates)

    p = sub.add_parser('broll', help="Adrian's own footage as b-roll: scan, list, find, note, frames")
    p.add_argument('action', choices=['scan', 'list', 'find', 'note', 'frames'])
    p.add_argument('words', nargs='*', help='find: the topic; note/frames: the file id')
    p.add_argument('--root', action='append', help='scan: a folder to index (default ~/Videos; repeatable)')
    p.add_argument('--limit', type=int, default=8)
    p.add_argument('--all', action='store_true', help='find: include files marked private')
    p.add_argument('--description')
    p.add_argument('--tags', help='note: comma-separated tags to add')
    p.add_argument('--private', action='store_true', help='note: never suggest this file')
    p.add_argument('--public', action='store_true', help='note: undo --private')
    p.add_argument('--start', type=float)
    p.add_argument('--end', type=float)
    p.add_argument('--every', type=float)
    p.set_defaults(func=cmd_broll)

    p = sub.add_parser('capture', help='screenshot a web page for screenshot plates (HyperFrames, local)')
    p.add_argument('url')
    p.add_argument('--project', help='project folder; screenshots go to <project>/captures/<name>/')
    p.add_argument('--name', help='folder name (default: from the URL)')
    p.set_defaults(func=cmd_capture)

    p = sub.add_parser('feedback', help='record a preference in profile/feedback.md')
    p.add_argument('project')
    p.add_argument('text')
    p.set_defaults(func=cmd_feedback)

    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8', errors='replace')  # Portuguese text on Windows consoles
    try:
        args.func(args)
    except media.FFmpegError as error:
        print(f'error: {error}', file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
