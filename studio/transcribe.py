"""Word-level speech recognition with faster-whisper, cached per source file.

Settings (environment variables):
  WHISPER_MODEL   small (default) | medium | large-v3 | base ...
  WHISPER_DEVICE  auto (default) | cpu | cuda
  WHISPER_BEAM    1 (default, fast) .. 5 (slower, a little more accurate)
"""
import os
import sys
import time

from . import media, project as projects

CACHE = media.OUTPUT / '.cache' / 'transcripts'
PROMPTS = {
    'en': "Umm, let me think like, hmm... Okay, here's what I, uh, think.",
    'pt': 'Hum, então, tipo, eu acho que, é... Bom, ahn, vamos lá.',
}


def transcribe_source(project, sid, language=None, force=False):
    source = project['sources'][sid]
    out = projects.words_path(project, sid)
    model_name = os.environ.get('WHISPER_MODEL', 'small')
    cache = CACHE / f'{source["fingerprint"]}-{model_name}-{language or "auto"}.json'
    if not force:
        for candidate in (out, cache):
            if candidate.exists():
                data = media.read_json(candidate)
                if data.get('fingerprint') == source['fingerprint']:
                    if candidate != out:
                        media.write_json(out, data)
                    return data
    if not source.get('has_audio'):
        data = {'fingerprint': source['fingerprint'], 'language': None, 'words': []}
        media.write_json(out, data)
        return data

    from faster_whisper import WhisperModel  # imported lazily: slow to load
    import ctranslate2
    device = os.environ.get('WHISPER_DEVICE', 'auto')
    if device == 'auto':
        device = 'cuda' if ctranslate2.get_cuda_device_count() > 0 else 'cpu'
    log(f'Transcribing {source["name"]} ({media.clock(source["duration"])}) with whisper {model_name} on {device}...')
    started = time.time()
    model = WhisperModel(model_name, device=device, compute_type='float16' if device == 'cuda' else 'int8',
                         cpu_threads=min(8, os.cpu_count() or 4))
    if not language:
        # transcribe() is lazy: asking for info only runs language detection.
        language = model.transcribe(source['path'], vad_filter=True)[1].language
    segments, info = model.transcribe(
        source['path'], language=language, word_timestamps=True, vad_filter=True,
        beam_size=int(os.environ.get('WHISPER_BEAM', '1')),
        # A disfluent prompt keeps fillers and restarts in the transcript: they are editorial signal.
        initial_prompt=PROMPTS.get(language, PROMPTS['en']),
        condition_on_previous_text=False)
    words, last_report = [], time.time()
    for segment in segments:
        for w in segment.words or []:
            words.append({'start': round(float(w.start), 3), 'end': round(float(w.end), 3), 'text': w.word.strip()})
        if time.time() - last_report > 15:
            pct = 100 * segment.end / max(source['duration'], 1)
            log(f'  {pct:4.0f}%  ({media.clock(segment.end)} of {media.clock(source["duration"])})')
            last_report = time.time()
    words = clean(words)
    data = {'fingerprint': source['fingerprint'], 'language': info.language, 'model': model_name,
            'seconds': round(time.time() - started, 1), 'words': words}
    media.write_json(cache, data)
    media.write_json(out, data)
    log(f'  done in {media.clock(data["seconds"])} - {len(words)} words, language {info.language}')
    return data


def clean(words):
    """Drop empty tokens and make times monotonic (whisper occasionally overlaps words)."""
    result = []
    for w in words:
        if not w['text']:
            continue
        if result and w['start'] < result[-1]['end']:
            w['start'] = result[-1]['end']
        if w['end'] < w['start']:
            w['end'] = w['start']
        result.append(w)
    return result


def log(message):
    print(message, file=sys.stderr, flush=True)
