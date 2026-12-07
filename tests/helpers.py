"""Synthetic words and projects for tests (no media files needed)."""
import json
import tempfile
from pathlib import Path


def words(spec):
    """spec: [(text, start, end), ...] -> word dicts."""
    return [{'text': t, 'start': s, 'end': e} for t, s, e in spec]


def evenly(text, start=0.0, word=0.3, gap=0.05):
    """Words spoken back to back: 'a b c' -> timed words."""
    result, t = [], start
    for token in text.split():
        result.append({'text': token, 'start': round(t, 3), 'end': round(t + word, 3)})
        t += word + gap
    return result


def project(word_lists, duration=600.0, fps=30.0, size=(1920, 1080)):
    """In-memory project with words saved to a temp folder: {'a': [...], 'b': [...]}."""
    directory = Path(tempfile.mkdtemp(prefix='studio-test-'))
    sources = {}
    for sid, ws in word_lists.items():
        (directory / 'sources').mkdir(exist_ok=True)
        (directory / 'sources' / f'{sid}.words.json').write_text(json.dumps({'words': ws}), encoding='utf-8')
        sources[sid] = {'path': f'{sid}.mp4', 'name': f'{sid}.mp4', 'fingerprint': sid, 'duration': duration,
                        'has_video': True, 'has_audio': True, 'width': size[0], 'height': size[1], 'fps': fps, 'language': 'en'}
    return {'name': 'test', 'dir': directory, 'sources': sources}
