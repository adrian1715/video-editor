"""Quiet stretches in a source's audio, used to find dead air that Whisper hides.

Whisper often stretches a word over the pause or hesitation next to it ("I"
lasting 3 s), so word gaps alone miss that dead air. We measure the audio
level in 20 ms windows, call anything well below the speaker's level quiet,
and trim each word to its voiced part. Tightening then sees the real pauses.

Cached per source fingerprint in output/.cache/silences/.
"""
import subprocess
import sys
from pathlib import Path

from . import media

CACHE = media.OUTPUT / '.cache' / 'silences'
VERSION = 1
RATE = 8000           # Hz, mono: plenty to measure loudness
WINDOW = 0.02         # seconds per level reading
MIN_QUIET = 0.25      # shorter quiet stretches are just gaps between syllables


def quiet_ranges(source):
    """[(start, end)] quiet stretches of a source, or [] when the audio can't be read."""
    path = Path(source.get('path') or '')
    if not source.get('has_audio') or not path.exists():
        return []
    cache = CACHE / f'{source["fingerprint"]}.json'
    if cache.exists():
        data = media.read_json(cache)
        if data.get('version') == VERSION:
            return [tuple(r) for r in data['quiet']]
    print(f'Measuring audio levels of {source.get("name", path.name)}...', file=sys.stderr, flush=True)
    levels = _levels(path)
    if levels is None:
        return []
    quiet, threshold = _find_quiet(levels)
    CACHE.mkdir(parents=True, exist_ok=True)
    media.write_json(cache, {'version': VERSION, 'threshold_db': threshold, 'quiet': quiet})
    return [tuple(r) for r in quiet]


def _levels(path):
    import numpy as np
    args = [media.ffmpeg(), '-hide_banner', '-v', 'error', '-i', str(path), '-vn', '-ac', '1', '-ar', str(RATE),
            '-f', 's16le', '-']
    result = subprocess.run(args, capture_output=True, check=False)
    if result.returncode != 0 or not result.stdout:
        return None
    samples = np.frombuffer(result.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    size = int(RATE * WINDOW)
    count = len(samples) // size
    if count == 0:
        return None
    windows = samples[:count * size].reshape(count, size)
    rms = np.sqrt(np.mean(windows ** 2, axis=1)) + 1e-9
    return 20 * np.log10(rms)


def _find_quiet(levels):
    """Quiet = clearly below speech: between the room's floor and the voice's level."""
    import numpy as np
    floor = float(np.percentile(levels, 10))
    voice = float(np.percentile(levels, 90))
    threshold = max(floor + 8.0, voice - 24.0)
    is_quiet = levels < threshold
    ranges, run_start = [], None
    for i, flag in enumerate(is_quiet):
        if flag and run_start is None:
            run_start = i
        elif not flag and run_start is not None:
            ranges.append((run_start, i))
            run_start = None
    if run_start is not None:
        ranges.append((run_start, len(is_quiet)))
    quiet = [[round(a * WINDOW, 3), round(b * WINDOW, 3)] for a, b in ranges if (b - a) * WINDOW >= MIN_QUIET]
    return quiet, round(threshold, 1)


def voiced_words(words, quiet):
    """Words trimmed to their voiced part. A quiet stretch inside a word splits it: the second
    part keeps the timing but has no text, so captions and filler/restart rules ignore it."""
    if not quiet:
        return words
    result, q = [], 0
    for w in words:
        start, end = w['start'], w['end']
        while q < len(quiet) and quiet[q][1] <= start:
            q += 1
        pieces = [[start, end]]
        k = q
        while k < len(quiet) and quiet[k][0] < end:
            a, b = quiet[k]
            last = pieces[-1]
            if a <= last[0] and b >= last[1]:
                break                     # the whole word reads as quiet: whisper's timing, not silence; keep it
            if a <= last[0]:
                last[0] = b               # quiet before the word starts
            elif b >= last[1]:
                last[1] = a               # quiet after the word ends
            else:
                pieces[-1] = [last[0], a]  # quiet in the middle: hesitation inside the word
                pieces.append([b, last[1]])
            k += 1
        kept = [(a, b) for a, b in pieces if b - a > 0.01] or [(start, end)]
        for n, (a, b) in enumerate(kept):
            result.append({**w, 'start': round(a, 3), 'end': round(b, 3), 'text': w['text'] if n == 0 else ''})
    return result
