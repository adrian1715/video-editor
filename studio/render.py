"""Render an EDL to a finished MP4.

Pipeline (production rules borrowed from video-use, which proved them):
  1. every clip is extracted and framed on its own, with 30 ms audio fades
     (no pops at cuts), at the output size and a constant frame rate;
     clips are cached by content hash, so re-renders only redo what changed
  2. clips are joined losslessly (concat demuxer, stream copy)
  3. audio: voice polish + ducked music + sound effects, then 2-pass loudnorm
  4. one final encode burns captions/text (ASS, applied last) and overlays
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import audio, cards, captions, edl as edls, layout, media, plates

CLIP_FORMAT = 2  # bump to invalidate cached clips when extraction changes


def log(message):
    print(message, file=sys.stderr, flush=True)


def render_dir(edl, project):
    return Path(project['dir']) / 'renders' / edl['id']


def clip_key(clip, vf, fps, source):
    data = json.dumps([CLIP_FORMAT, source['fingerprint'], clip['start'], clip['duration'], vf, fps, clip['transition']])
    return hashlib.sha1(data.encode()).hexdigest()[:20]


def extract(clip, edl, project, timeline, cache_dir, log_file):
    source = project['sources'][clip['src']]
    fps = timeline['fps']
    vf = layout.clip_filter(clip, edl, source, timeline['size'], fps)
    out = cache_dir / f'{clip_key(clip, vf, fps, source)}.mkv'
    if out.exists() and out.stat().st_size > 0:
        return out
    duration = clip['duration']
    frames = max(1, round(duration * fps))
    fade = 0.25 if clip['transition'] == 'fade' else 0.03
    af = (f'aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d={fade},'
          f'afade=t=out:st={max(0.0, duration - 0.03):.4f}:d=0.03,apad')
    args = [media.ffmpeg(), '-hide_banner', '-v', 'error', '-y', '-ss', f'{clip["start"]:.4f}', '-i', source['path']]
    audio_input = 0
    if not source.get('has_audio'):
        args += ['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo']
        audio_input = 1
    tmp = out.with_suffix('.tmp.mkv')
    args += ['-filter_complex', f'{vf};[{audio_input}:a:0]{af}[a]',
             '-map', '[v]', '-map', '[a]', '-frames:v', str(frames), '-t', f'{duration:.4f}',
             '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '15', '-pix_fmt', 'yuv420p', '-g', str(int(fps * 2)),
             '-c:a', 'pcm_s16le', tmp]
    media.run(args, log=log_file)
    tmp.replace(out)
    return out


SAMPLE_RATE = 48000
SAMPLE_BYTES = 4   # 16-bit stereo


def fit_audio(data, start, end):
    """A clip's raw audio, padded or trimmed to the samples between output times start and end.

    FFmpeg leaves a clip's audio up to ~20 ms short of its video. Joined as they are, those
    slivers add up (a second over 270 clips) and the voice drifts ahead of the picture.
    Counting samples from the output times means no rounding error can accumulate either.
    """
    size = (round(end * SAMPLE_RATE) - round(start * SAMPLE_RATE)) * SAMPLE_BYTES
    return data[:size] + bytes(max(0, size - len(data)))


def join_audio(files, clips, out, log_file):
    """Write the speech track: every clip's audio exactly where its video is."""
    def decode(path):
        args = [media.ffmpeg(), '-hide_banner', '-v', 'error', '-i', str(path), '-vn', '-f', 's16le',
                '-ar', str(SAMPLE_RATE), '-ac', '2', '-']
        result = subprocess.run(args, capture_output=True, check=False)
        if result.returncode != 0:
            with open(log_file, 'a', encoding='utf-8') as handle:
                handle.write(result.stderr.decode('utf-8', 'replace'))
            raise media.FFmpegError(f'could not read the audio of {path}')
        return result.stdout

    with ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 4) // 2))) as pool, wave.open(str(out), 'wb') as track:
        track.setnchannels(2)
        track.setsampwidth(2)
        track.setframerate(SAMPLE_RATE)
        for data, clip in zip(pool.map(decode, files), clips):
            track.writeframes(fit_audio(data, clip['out'], clip['out'] + clip['duration']))


def plate_overlay(overlay, start, timeline):
    """A plate overlay with its beats turned into seconds after `start` (its output start)."""
    if 'out' in overlay:
        return plates.timed(overlay, start, float)
    src = overlay.get('src', 'a')
    return plates.timed(overlay, start, lambda t: edls.to_output(timeline, src, t))


def overlay_inputs(edl, timeline, first_index, work_dir=None, log_file=None):
    """Inputs and filter chains for image/video/plate overlays."""
    W, H = timeline['size']
    inputs, chains, index = [], [], first_index
    for number, overlay in enumerate(edl.get('overlays') or []):
        emoji_pop = overlay.get('type') == 'pop' and cards.has_emoji(overlay.get('text'))
        if overlay.get('type') not in ('image', 'video', 'plate') and not emoji_pop:
            continue
        start = captions.overlay_time(overlay, timeline)
        if start is None:
            continue
        is_plate = overlay['type'] == 'plate'
        if is_plate and not edls.feature(edl, 'plates'):
            continue
        default = 1.6 if emoji_pop else plates.DEFAULT_DURATION if is_plate else 3.0
        start, end = edls.steady_span(start, start + float(overlay.get('duration', default)), timeline)
        duration = end - start
        if emoji_pop:
            picture = cards.pop_image(overlay['text'], edls.style()['brand'], (W, H), Path(work_dir) / f'pop-{number}.png')
            inputs += ['-loop', '1', '-t', f'{duration:.3f}', '-i', picture]
        elif overlay['type'] == 'image':
            inputs += ['-loop', '1', '-t', f'{duration:.3f}', '-i', overlay['file']]
        elif is_plate:
            log(f'  plate {number + 1}: {overlay.get("template") or Path(overlay["file"]).stem}')
            plate = plates.build(plate_overlay(overlay, start, timeline), (W, H), timeline['fps'],
                                 edls.style()['brand'], plates.project_dir_of(edl), log=log_file)
            inputs += ['-t', f'{duration:.3f}', *plates.decoder_args(plate), '-i', plate]
        else:
            # speed > 1 plays the clip faster (a timelapse of real-time desk footage): read that much more of it
            speed = float(overlay.get('speed', 1))
            inputs += ['-ss', f'{float(overlay.get("from", 0)):.3f}', '-t', f'{duration * speed:.3f}',
                       *plates.decoder_args(overlay['file']), '-i', overlay['file']]
        position = overlay.get('position', 'full' if is_plate else 'center')
        size = overlay.get('size')   # share of the output width (logos: ~0.2)
        if emoji_pop:
            fit = 'null'
            x, y = '(W-w)/2', f'{int(H * 0.14)}'
        elif position == 'full':
            fit = f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}'
            x, y = '0', '0'
        elif position in ('right', 'left', 'pip'):
            if size:
                box = int(W * float(size))
                fit = f'scale={box}:{box}:force_original_aspect_ratio=decrease'
            else:
                fit = f'scale={int(W * 0.38)}:-2'
            x = f'{int(W * 0.04)}' if position == 'left' else f'W-w-{int(W * 0.04)}'
            y = f'{int(H * 0.08)}'
        else:
            if size:
                box = int(W * float(size))
                fit = f'scale={box}:{min(box, int(H * 0.8))}:force_original_aspect_ratio=decrease'
            else:
                fit = f'scale={int(W * 0.72)}:{int(H * 0.62)}:force_original_aspect_ratio=decrease'
            x, y = '(W-w)/2', '(H-h)/2'
        label = f'ov{index}'
        # plates animate themselves; everything else gets a short alpha fade in and out
        fades = '' if is_plate else (f'fade=t=in:st=0:d=0.15:alpha=1,'
                                     f'fade=t=out:st={max(0, duration - 0.2):.3f}:d=0.2:alpha=1,')
        speed = float(overlay.get('speed', 1)) if overlay['type'] == 'video' else 1.0
        retime = f'setpts=(PTS-STARTPTS)/{speed:g},' if speed != 1 else ''
        chains.append((f'[{index}:v]{retime}{fit},format=yuva420p,{fades}setpts=PTS-STARTPTS+{start:.3f}/TB[{label}]',
                       label, x, y, start, start + duration))
        index += 1
    return inputs, chains


def render(edl_path, draft=False):
    started = time.time()
    edl, project = edls.load(edl_path)
    errors, warnings = edls.validate(edl, project)
    if errors:
        raise SystemExit('EDL errors:\n- ' + '\n- '.join(errors))
    for warning in warnings:
        log(f'warning: {warning}')
    timeline = edls.build_timeline(edl, project)
    out_dir = render_dir(edl, project)
    out_dir.mkdir(parents=True, exist_ok=True)
    media.write_json(out_dir / 'timeline.json', timeline)
    log_file = out_dir / 'render.log'
    log_file.write_text('', encoding='utf-8')
    cache_dir = Path(project['dir']) / 'renders' / '.clips'
    cache_dir.mkdir(parents=True, exist_ok=True)

    clips = timeline['clips']
    log(f'Rendering "{edl["title"]}": {len(clips)} clips -> {media.clock(timeline["duration"], 1)} '
        f'at {timeline["size"][0]}x{timeline["size"][1]} {timeline["fps"]:g}fps')
    done = [0]

    def work(clip):
        path = extract(clip, edl, project, timeline, cache_dir, log_file)
        done[0] += 1
        if done[0] % 10 == 0 or done[0] == len(clips):
            log(f'  clips {done[0]}/{len(clips)}')
        return path

    with ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 4) // 2))) as pool:
        files = list(pool.map(work, clips))
    concat = out_dir / 'concat.txt'
    concat.write_text(''.join(f"file '{f.resolve().as_posix()}'\n" for f in files), encoding='utf-8')

    log('  mixing audio')
    speech, mixed, final_audio = out_dir / 'speech.wav', out_dir / 'mix.wav', out_dir / 'audio.wav'
    join_audio(files, clips, speech, log_file)
    audio.mix(edl, timeline, speech, mixed, log=log_file)
    source_lufs = audio.loudnorm(mixed, final_audio, edl.get('loudness', -14), log=log_file)

    log('  burning captions and encoding')
    ass = out_dir / 'captions.ass'
    ass.write_text(captions.build(edl, project, timeline), encoding='utf-8')
    extra_inputs, chains = overlay_inputs(edl, timeline, first_index=2, work_dir=out_dir, log_file=log_file)
    graph, current = [], '[0:v]'
    for n, (chain, label, x, y, start, end) in enumerate(chains):
        graph.append(chain)
        graph.append(f'{current}[{label}]overlay={x}:{y}:enable=\'between(t,{start:.3f},{end:.3f})\':eof_action=pass[base{n}]')
        current = f'[base{n}]'
    fonts = media.ASSETS / 'fonts'
    scale = ',scale=iw/2:ih/2' if draft else ''
    graph.append(f"{current}ass='{media.filter_path(ass)}':fontsdir='{media.filter_path(fonts)}'{scale},format=yuv420p[vout]")
    encoder = 'libx264' if draft else media.best_encoder()
    video_args = ['-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '28'] if draft else media.encoder_args(encoder, 20 if encoder != 'libx264' else 18)
    name = f'{edl["id"]}{"-draft" if draft else ""}.mp4'
    final = out_dir / name
    tmp = out_dir / ('.' + name)
    media.run([media.ffmpeg(), '-hide_banner', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', concat, '-i', final_audio,
               *extra_inputs, '-filter_complex', ';'.join(graph), '-map', '[vout]', '-map', '1:a',
               *video_args, '-r', f'{timeline["fps"]:g}', '-c:a', 'aac', '-b:a', '192k', '-t', f'{timeline["duration"]:.3f}',
               '-movflags', '+faststart', '-f', 'mp4', tmp], log=log_file)
    tmp.replace(final)
    for scratch in (speech, mixed):
        scratch.unlink(missing_ok=True)
    result = {'edit': edl['id'], 'video': str(final), 'duration': timeline['duration'], 'clips': len(clips),
              'encoder': encoder, 'source_loudness_lufs': source_lufs, 'seconds': round(time.time() - started, 1),
              'warnings': warnings}
    media.write_json(out_dir / 'render.json', result)
    log(f'  done in {media.clock(result["seconds"])}: {final}')
    return result
