"""End-to-end render of a synthetic video (real FFmpeg; no speech recognition).

    python tests/smoke_render.py

Builds a 40 s test pattern with tone "speech" bursts and fake word timestamps,
then renders a long-form and a vertical EDL exercising every view, captions,
overlays, music, sound effects and loudness, and runs QA on both.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault('STUDIO_OUTPUT', tempfile.mkdtemp(prefix='studio-smoke-'))

from studio import audio, media, plates, project as projects, qa, render  # noqa: E402


def main():
    work = Path(os.environ['STUDIO_OUTPUT'])
    work.mkdir(parents=True, exist_ok=True)
    source = work / 'synthetic source.mp4'
    # Tone bursts: 1.2 s "speech" every 2 s, i.e. 0.8 s pauses for tightening to remove.
    media.run([media.ffmpeg(), '-hide_banner', '-v', 'error', '-y',
               '-f', 'lavfi', '-i', 'testsrc2=s=1920x1080:r=30:d=40',
               '-f', 'lavfi', '-i', "aevalsrc='0.3*sin(2*PI*220*t)*lt(mod(t,2),1.2)':s=48000:d=40",
               '-c:v', 'libx264', '-preset', 'ultrafast', '-c:a', 'aac', '-shortest', source])
    project = projects.create([source], 'smoke')
    words = []
    for n in range(20):
        t = n * 2.0
        words += [{'text': w, 'start': round(t + i * 0.4, 2), 'end': round(t + i * 0.4 + 0.35, 2)}
                  for i, w in enumerate(['word', f'number{n}', 'here.'])]
    media.write_json(projects.words_path(project, 'a'), {'fingerprint': project['sources']['a']['fingerprint'], 'language': 'en', 'words': words})
    tracks = audio.library()
    music = {'tracks': [{'track': tracks[0]['id'], 'from': 0}]} if tracks else {'tracks': []}

    edits = Path(project['dir']) / 'edits'
    long_form = {
        'title': 'Smoke long', 'format': 'builder', 'camera': {'a': [0.7, 0.65, 0.28, 0.33]},
        'segments': [
            {'src': 'a', 'start': 20.0, 'end': 23.2, 'note': 'cold open', 'zoom': 1.3},
            {'src': 'a', 'start': 0.0, 'end': 9.2, 'transition': 'whoosh'},
            {'src': 'a', 'start': 10.0, 'end': 15.2, 'view': 'cam'},
            {'src': 'a', 'start': 30.0, 'end': 35.2, 'view': 'screen', 'focus': [0.3, 0.3], 'zoom': 1.8, 'transition': 'fade'},
        ],
        'overlays': [
            {'type': 'chapter', 'text': 'Part one', 'src': 'a', 'at': 0.0},
            {'type': 'pop', 'text': '0 USERS', 'src': 'a', 'at': 4.0},
            {'type': 'lower', 'text': 'Synthetic test', 'src': 'a', 'at': 10.5},
            {'type': 'title', 'text': 'Underdogs Win.', 'out': 1.0},
        ],
        'music': music,
        'publish': {'titles': ['Smoke test'], 'description': 'Test.', 'hashtags': ['test']},
    }
    short = {
        'title': 'Smoke short', 'aspect': '9:16', 'camera': {'a': [0.7, 0.65, 0.28, 0.33]},
        'segments': [{'src': 'a', 'start': 0.0, 'end': 5.2}, {'src': 'a', 'start': 6.0, 'end': 11.2, 'view': 'split'},
                     {'src': 'a', 'start': 12.0, 'end': 15.2, 'view': 'fit'}],
        'music': music,
    }
    deliverables = [('youtube', long_form), ('short-1', short)]
    if plates.npx():
        # Thinker essay: essay pacing, no captions, full-screen cards whose steps land on beats
        deliverables.append(('thinker', {
            'title': 'Smoke thinker', 'format': 'thinker',
            'segments': [{'src': 'a', 'start': 0.0, 'end': 9.2}, {'src': 'a', 'start': 10.0, 'end': 15.2}],
            'overlays': [
                {'type': 'plate', 'template': 'part', 'src': 'a', 'at': 0.0, 'duration': 2.5,
                 'params': {'number': '1', 'total': '4', 'title': 'The *lazy* brain'}},
                {'type': 'plate', 'template': 'counter', 'src': 'a', 'at': 4.0, 'duration': 4.5,
                 'beats': [4.0, 6.0, 8.0], 'params': {'steps': '1 day | 1 week | 1 year'}},
                # b-roll timelapse: 2 s of output covering 16 s of the source
                {'type': 'video', 'file': str(source), 'from': 20.0, 'speed': 8, 'src': 'a', 'at': 11.0,
                 'duration': 2.0, 'position': 'full'},
            ],
            'music': music,
        }))
    results = {}
    for name, edl in deliverables:
        path = edits / f'{name}.json'
        media.write_json(path, edl)
        rendered = render.render(path)
        report = qa.check(path)
        results[name] = {'video': rendered['video'], 'duration': rendered['duration'], 'clips': rendered['clips'],
                         'loudness': report['loudness_lufs'], 'problems': report['problems'], 'sheets': report['review_sheets']}
    print(json.dumps(results, indent=2))
    failed = [n for n, r in results.items() if r['problems']]
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
