"""Music library, sound design and the final audio mix.

Music lives in assets/music/: royalty-free tracks under library/ (downloaded by
`npm run setup`) and Adrian's own songs under own/. Each track's moods,
energy and attribution are in assets/music/library.json; untagged files dropped
into own/ are picked up automatically.
"""
import json
import re
from pathlib import Path

from . import media, plates

MUSIC = media.ASSETS / 'music'
SFX = media.ASSETS / 'sfx'
AUDIO_EXTENSIONS = {'.mp3', '.wav', '.flac', '.m4a', '.ogg', '.aac'}


STARTER_URL = 'https://incompetech.com/music/royalty-free/mp3-royaltyfree/{title}.mp3'
STARTER_CREDIT = ('"{title}" Kevin MacLeod (incompetech.com) Licensed under Creative Commons: '
                  'By Attribution 4.0 License http://creativecommons.org/licenses/by/4.0/')


def with_defaults(entry):
    """Entries without a `file` are the starter pack: fill in file, URL, license and credit."""
    if 'file' in entry:
        return entry
    return {'file': f'library/{entry["title"]}.mp3', 'url': STARTER_URL.format(title=entry['title'].replace(' ', '%20')),
            'artist': 'Kevin MacLeod', 'license': 'CC BY 4.0', 'credit': STARTER_CREDIT.format(title=entry['title']), **entry}


def library():
    """All usable tracks: library.json entries whose files exist, plus untagged files in own/."""
    index = MUSIC / 'library.json'
    entries = [with_defaults(t) for t in media.read_json(index)['tracks']] if index.exists() else []
    tracks = [dict(t, path=str(MUSIC / t['file'])) for t in entries if (MUSIC / t['file']).exists()]
    known = {Path(t['path']).resolve() for t in tracks}
    own = MUSIC / 'own'
    if own.exists():
        for file in sorted(own.rglob('*')):
            if file.suffix.lower() in AUDIO_EXTENSIONS and file.resolve() not in known:
                tracks.append({'id': 'own-' + re.sub(r'\W+', '-', file.stem.lower()).strip('-'), 'file': str(file.relative_to(MUSIC)),
                               'path': str(file), 'title': file.stem, 'artist': 'Adrian Lobato', 'license': 'own',
                               'moods': ['own'], 'energy': 3})
    return tracks


def find_track(ref):
    if ref and Path(ref).exists():
        return {'id': Path(ref).stem, 'path': str(Path(ref).resolve()), 'title': Path(ref).stem, 'license': 'unknown'}
    for track in library():
        if track['id'] == ref:
            return track
    raise SystemExit(f'Music track "{ref}" not found. List tracks with: python -m studio music')


def credits(edl):
    """Attribution lines required by the licenses of the music used."""
    lines = []
    for cue in (edl.get('music') or {}).get('tracks', []):
        track = find_track(cue['track'])
        if track.get('credit') and track['credit'] not in lines:
            lines.append(track['credit'])
    return lines


def sfx_file(name):
    path = SFX / f'{name}.wav'
    return path if path.exists() else None


def sfx_events(edl, timeline):
    """(output_time, name, volume_db) for transitions and pop-up overlays."""
    if not edl.get('sfx', True):
        return []
    from .captions import overlay_time
    events = []
    for clip in timeline['clips']:
        if clip['transition'] == 'whoosh' and clip['out'] > 0.2:
            events.append((clip['out'] - 0.22, 'whoosh', -14))
    overlays = list(edl.get('overlays') or [])
    # Each list item pops in on its own.
    for overlay in edl.get('overlays') or []:
        if overlay.get('type') == 'list':
            overlays += [{'type': 'pop', 'src': overlay.get('src', 'a'), 'at': item['at'], 'sfx': overlay.get('sfx', 'click')}
                         for item in overlay.get('items') or [] if 'at' in item]
    for overlay in overlays:
        if overlay.get('type') == 'plate':
            sound = plates.entrance_sound(overlay) if (edl.get('features') or {}).get('plates') else None
            at = overlay_time(overlay, timeline) if sound else None
            if at is not None:
                events.append((at + sound[1], sound[0], plates.SOUND_DB))
            continue
        name = overlay.get('sfx', 'pop' if overlay.get('type') in ('pop', 'image', 'title') else None)
        if name and name != 'none':
            at = overlay_time(overlay, timeline)
            if at is not None:
                events.append((at, name, -16))
    return [e for e in events if sfx_file(e[1])]


def voice_chain(edl):
    voice = edl.get('voice') or {}
    chain = []
    if voice.get('enhance', True):
        chain += ['highpass=f=75', 'acompressor=threshold=-22dB:ratio=3:attack=5:release=150:makeup=2']
    if voice.get('denoise'):
        chain.insert(0, 'afftdn=nf=-25')
    return ','.join(chain) or 'anull'


def mix(edl, timeline, speech_wav, out_wav, log=None):
    """Voice + ducked music + sound effects -> out_wav (not yet loudness-normalized)."""
    duration = timeline['duration']
    music = edl.get('music') or {}
    cues = music.get('tracks') or []
    inputs = ['-i', speech_wav]
    graph = [f'[0:a]aresample=48000,aformat=channel_layouts=stereo,{voice_chain(edl)}[voice]']
    voice_label = '[voice]'
    music_labels = []
    for n, cue in enumerate(cues, start=1):
        track = find_track(cue['track'])
        start = float(cue.get('from', 0))
        end = min(float(cue.get('to') or duration), duration)
        if end - start < 1:
            continue
        length = end - start
        volume = float(cue.get('volume', music.get('volume', -24)))
        inputs += ['-stream_loop', '-1', '-i', track['path']]
        offset = float(cue.get('offset', 0))
        fade_out = min(2.0, length / 3)
        graph.append(f'[{n}:a]aresample=48000,aformat=channel_layouts=stereo,atrim={offset}:{offset + length},asetpts=PTS-STARTPTS,'
                     f'volume={volume}dB,afade=t=in:d={min(1.0, length / 4)},afade=t=out:st={length - fade_out}:d={fade_out},'
                     f'adelay={int(start * 1000)}:all=1[m{n}]')
        music_labels.append(f'[m{n}]')
    final_inputs = []
    if music_labels:
        graph.append(f'{"".join(music_labels)}amix=inputs={len(music_labels)}:normalize=0[music]')
        if music.get('duck', True):
            graph.append('[voice]asplit=2[voice1][key]')
            graph.append('[music][key]sidechaincompress=threshold=0.02:ratio=8:attack=30:release=450:makeup=1[ducked]')
            voice_label = '[voice1]'
            final_inputs.append('[ducked]')
        else:
            final_inputs.append('[music]')
    for k, (at, name, volume) in enumerate(sfx_events(edl, timeline)):
        index = len(cues) + 1 + k
        inputs += ['-i', str(sfx_file(name))]
        graph.append(f'[{index}:a]aresample=48000,aformat=channel_layouts=stereo,volume={volume}dB,adelay={int(max(0, at) * 1000)}:all=1[s{k}]')
        final_inputs.append(f'[s{k}]')
    graph.append(f'{voice_label}aformat=channel_layouts=stereo[v2]')
    all_inputs = ['[v2]'] + final_inputs
    graph.append(f'{"".join(all_inputs)}amix=inputs={len(all_inputs)}:normalize=0:duration=first,apad,atrim=0:{duration:.3f}[out]')
    media.run([media.ffmpeg(), '-hide_banner', '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(graph),
               '-map', '[out]', '-c:a', 'pcm_s16le', '-ar', '48000', out_wav], log=log)


def loudnorm(in_wav, out_wav, target=-14.0, log=None):
    """Two-pass EBU R128 normalization (YouTube plays at about -14 LUFS)."""
    if target is None:
        media.run([media.ffmpeg(), '-hide_banner', '-v', 'error', '-y', '-i', in_wav, '-c:a', 'pcm_s16le', out_wav], log=log)
        return None
    spec = f'loudnorm=I={target}:TP=-1.5:LRA=11'
    text = media.run([media.ffmpeg(), '-hide_banner', '-y', '-i', in_wav, '-af', spec + ':print_format=json', '-f', 'null', '-'])
    measured = json.loads(text[text.rindex('{'):text.rindex('}') + 1])
    media.run([media.ffmpeg(), '-hide_banner', '-v', 'error', '-y', '-i', in_wav, '-af',
               f'{spec}:measured_I={measured["input_i"]}:measured_TP={measured["input_tp"]}:measured_LRA={measured["input_lra"]}'
               f':measured_thresh={measured["input_thresh"]}:offset={measured["target_offset"]}:linear=true,aresample=48000',
               '-c:a', 'pcm_s16le', out_wav], log=log)
    return float(measured['input_i'])
