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
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import audio, captions, edl as edls, layout, media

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


def overlay_inputs(edl, timeline, first_index):
    """Inputs and filter chains for image/video overlays."""
    W, H = timeline['size']
    inputs, chains, index = [], [], first_index
    for overlay in edl.get('overlays') or []:
        if overlay.get('type') not in ('image', 'video'):
            continue
        start = captions.overlay_time(overlay, timeline)
        if start is None:
            continue
        duration = float(overlay.get('duration', 3.0))
        if overlay['type'] == 'image':
            inputs += ['-loop', '1', '-t', f'{duration:.3f}', '-i', overlay['file']]
        else:
            inputs += ['-ss', f'{float(overlay.get("from", 0)):.3f}', '-t', f'{duration:.3f}', '-i', overlay['file']]
        position = overlay.get('position', 'center')
        if position == 'full':
            fit = f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}'
            x, y = '0', '0'
        elif position in ('right', 'left', 'pip'):
            fit = f'scale={int(W * 0.38)}:-2'
            x = f'{int(W * 0.04)}' if position == 'left' else f'W-w-{int(W * 0.04)}'
            y = f'{int(H * 0.08)}'
        else:
            fit = f'scale={int(W * 0.72)}:{int(H * 0.62)}:force_original_aspect_ratio=decrease'
            x, y = '(W-w)/2', '(H-h)/2'
        label = f'ov{index}'
        chains.append((f'[{index}:v]{fit},format=yuva420p,fade=t=in:st=0:d=0.15:alpha=1,'
                       f'fade=t=out:st={max(0, duration - 0.2):.3f}:d=0.2:alpha=1,setpts=PTS-STARTPTS+{start:.3f}/TB[{label}]',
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
    media.run([media.ffmpeg(), '-hide_banner', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', concat,
               '-vn', '-c:a', 'pcm_s16le', speech], log=log_file)
    audio.mix(edl, timeline, speech, mixed, log=log_file)
    source_lufs = audio.loudnorm(mixed, final_audio, edl.get('loudness', -14), log=log_file)

    log('  burning captions and encoding')
    ass = out_dir / 'captions.ass'
    ass.write_text(captions.build(edl, project, timeline), encoding='utf-8')
    extra_inputs, chains = overlay_inputs(edl, timeline, first_index=2)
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
