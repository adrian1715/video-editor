"""Technical checks on a finished render, plus review sheets for Claude to look at.

Automated: A/V duration agreement, expected length, integrated loudness and
true peak, black frames, flash frames (clips under 4 frames), leftover dead air. Visual: a sheet of the first
seconds (the hook), one frame shortly after every segment start (framing and
captions), and every overlay. Creative judgment stays with Claude/Adrian.
"""
import json
import re
from pathlib import Path

from . import captions, edl as edls, frames, media, render


def measure_loudness(video):
    text = media.run([media.ffmpeg(), '-hide_banner', '-nostats', '-i', video, '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-'])
    summary = text[text.rfind('Summary:'):]
    lufs = re.search(r'I:\s+(-?[\d.]+) LUFS', summary)
    peak = re.search(r'Peak:\s+(-?[\d.]+) dBFS', summary)
    return (float(lufs.group(1)) if lufs else None), (float(peak.group(1)) if peak else None)


def detect(video, filter_spec, pattern):
    text = media.run([media.ffmpeg(), '-hide_banner', '-nostats', '-i', video, '-vf' if 'black' in filter_spec else '-af',
                      filter_spec, '-f', 'null', '-'])
    return [tuple(float(x) for x in m) for m in re.findall(pattern, text)]


def check(edl_path):
    edl, project = edls.load(edl_path)
    out_dir = render.render_dir(edl, project)
    result_file = out_dir / 'render.json'
    if not result_file.exists():
        raise SystemExit(f'Render {edl["id"]} first: python -m studio render "{edl_path}"')
    video = media.read_json(result_file)['video']
    timeline = media.read_json(out_dir / 'timeline.json')
    info = media.probe(video)
    streams = json.loads(media.run([media.ffprobe(), '-v', 'error', '-show_streams', '-of', 'json', video]))['streams']
    durations = {s['codec_type']: float(s.get('duration', info['duration'])) for s in streams}
    lufs, peak = measure_loudness(video)
    blacks = detect(video, 'blackdetect=d=0.5:pix_th=0.08', r'black_start:([\d.]+) black_end:([\d.]+)')
    silences = detect(video, 'silencedetect=n=-40dB:d=1.2', r'silence_end: ([\d.]+) \| silence_duration: ([\d.]+)')
    problems = []
    if abs(durations.get('video', 0) - durations.get('audio', 0)) > 0.15:
        problems.append(f'audio/video durations differ: {durations}')
    if abs(info['duration'] - timeline['duration']) > 0.5:
        problems.append(f'duration {info["duration"]:.1f}s, expected {timeline["duration"]:.1f}s')
    target = edl.get('loudness', -14)
    if target is not None and lufs is not None and abs(lufs - target) > 1.5:
        problems.append(f'loudness {lufs} LUFS, target {target}')
    if peak is not None and peak > -0.5:
        problems.append(f'true peak {peak} dBFS (clipping risk)')
    for start, end in blacks:
        problems.append(f'black frames {media.clock(start, 1)}-{media.clock(end, 1)}')
    for clip in edls.flash_frames(timeline):
        problems.append(f'flash frame: a {round(clip["duration"] * timeline["fps"])}-frame clip at {media.clock(clip["out"], 2)} '
                        f'(segment {clip["segment"] + 1}); lengthen or drop that segment')
    dead_air = [(round(end - length, 2), round(length, 2)) for end, length in silences]

    # Review sheets: hook, every segment start, every overlay.
    hook_times = [0.3, 1.5, 3.0, 5.0, 7.5, 10.0, 13.0, 16.0]
    hook = frames.sheet(video, [t for t in hook_times if t < info['duration']], out_dir / 'review-hook.jpg', columns=4)
    starts, labels = [], []
    for clip in timeline['clips']:
        if not starts or clip['segment'] != timeline['clips'][timeline['clips'].index(clip) - 1]['segment']:
            starts.append(min(clip['out'] + 0.4, info['duration'] - 0.1))
            labels.append(f'seg {clip["segment"] + 1} @ {media.clock(clip["out"], 1)}')
    sheets = [hook]
    for page in range(0, len(starts), 16):
        sheets.append(frames.sheet(video, starts[page:page + 16], out_dir / f'review-segments-{page // 16 + 1}.jpg',
                                   columns=4, labels=labels[page:page + 16]))
    overlay_times = []
    for ov in edl.get('overlays') or []:
        t = captions.overlay_time(ov, timeline)
        if t is not None and ov.get('show') is not False:
            overlay_times.append(min(t + 0.6, info['duration'] - 0.1))
    if overlay_times:
        sheets.append(frames.sheet(video, overlay_times[:16], out_dir / 'review-overlays.jpg', columns=4))

    report = {'edit': edl['id'], 'video': video, 'duration': round(info['duration'], 2),
              'size': [info.get('width'), info.get('height')], 'loudness_lufs': lufs, 'true_peak_dbfs': peak,
              'problems': problems, 'dead_air_over_1.2s': dead_air[:30], 'review_sheets': sheets,
              'note': 'Technical checks only. Look at the review sheets: framing, caption legibility, overlay placement, hook.'}
    media.write_json(out_dir / 'qa.json', report)
    return report
