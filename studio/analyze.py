"""takes.md: the transcript in the form Claude reads to make editorial decisions.

Each line is one phrase with source-time seconds, so Claude can copy times
straight into an EDL. Pauses, fillers and restarts are marked because they
are where cuts happen.
"""
from pathlib import Path

from . import media, project as projects, speech

PHRASE_GAP = 0.6       # a pause this long starts a new line
MAX_PHRASE = 14.0      # long run-ons are split at the next sentence end or comma
SHOW_PAUSE = 1.0       # pauses this long are printed on their own line


def phrases(words):
    """Group words into readable phrases: [(first_index, last_index)]."""
    groups, start = [], 0
    for i in range(1, len(words) + 1):
        if i < len(words):
            gap = words[i]['start'] - words[i - 1]['end']
            length = words[i - 1]['end'] - words[start]['start']
            ends_sentence = words[i - 1]['text'].endswith(('.', '?', '!'))
            ends_clause = words[i - 1]['text'].endswith((',', ';', ':'))
            if not (gap >= PHRASE_GAP or (ends_sentence and length > 4) or (length > MAX_PHRASE and (ends_sentence or ends_clause))
                    or length > MAX_PHRASE * 2):
                continue
        groups.append((start, i - 1))
        start = i
    return groups


def render_words(words, first, last, restarts, language):
    parts = []
    for i in range(first, last + 1):
        text = words[i]['text']
        if speech.is_filler(words[i], language):
            text = f'~{text}~'
        elif i in restarts:
            text = f'⟲{text}'
        parts.append(text)
    return ' '.join(parts)


def source_takes(project, sid):
    source = project['sources'][sid]
    words = projects.words(project, sid)
    duration = source['duration']
    spoken = sum(w['end'] - w['start'] for w in words)
    header = [f'## Source {sid}: {source["name"]}',
              f'{media.clock(duration)} ({duration:.1f}s)'
              + (f' · {source["width"]}x{source["height"]} {source["fps"]:g}fps' if source.get('has_video') else ' · audio only')
              + f' · {len(words)} words · speech {100 * spoken / max(duration, 1):.0f}% of runtime', '']
    if not words:
        return header + ['(no speech detected: edit from visuals/audio, e.g. frames and silence)', '']
    restarts = speech.restart_marks(words)
    language = source.get('language') or 'en'
    header[1] += f' · language {language}'
    lines, minute, previous_end = [], -1, 0.0
    for first, last in phrases(words):
        start, end = words[first]['start'], words[last]['end']
        if start - previous_end >= SHOW_PAUSE:
            lines.append(f'   (pause {start - previous_end:.1f}s)')
        if int(start // 60) != minute:
            minute = int(start // 60)
            lines.append(f'--- {media.clock(minute * 60)} ---')
        lines.append(f'[{start:7.2f}-{end:7.2f}] {render_words(words, first, last, restarts, language)}')
        previous_end = end
    if duration - previous_end >= SHOW_PAUSE:
        lines.append(f'   (pause {duration - previous_end:.1f}s to end)')
    return header + lines + ['']


def write_takes(project):
    lines = [f'# Takes: {project["name"]}', '',
             'Times are source seconds. [start-end] phrase. ~um~ filler (auto-removed when tightening). ',
             '⟲word = first copy of an immediate restart (auto-removed). (pause Ns) = silence.', '']
    for sid in project['sources']:
        lines += source_takes(project, sid)
    path = Path(project['dir']) / 'takes.md'
    path.write_text('\n'.join(lines), encoding='utf-8')
    return path
