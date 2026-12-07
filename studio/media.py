"""FFmpeg discovery, probing, encoding settings and small file helpers."""
import functools
import glob
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / 'assets'
OUTPUT = Path(os.environ.get('STUDIO_OUTPUT', ROOT / 'output'))


def _find_tool(name):
    """Locate ffmpeg/ffprobe: env override, PATH, then a winget install."""
    env = os.environ.get(name.upper())
    if env and (Path(env).exists() or shutil.which(env)):
        return env
    if os.environ.get('FFMPEG_DIR'):
        candidate = Path(os.environ['FFMPEG_DIR']) / (name + ('.exe' if os.name == 'nt' else ''))
        if candidate.exists():
            return str(candidate)
    found = shutil.which(name)
    if found:
        return found
    local = os.environ.get('LOCALAPPDATA')
    if local:
        hits = glob.glob(os.path.join(local, 'Microsoft', 'WinGet', 'Packages', '*FFmpeg*', '**', name + '.exe'), recursive=True)
        if hits:
            return hits[0]
    raise SystemExit(f'{name} not found. Install FFmpeg (winget install Gyan.FFmpeg) or set FFMPEG_DIR.')


@functools.lru_cache(None)
def ffmpeg():
    return _find_tool('ffmpeg')


@functools.lru_cache(None)
def ffprobe():
    return _find_tool('ffprobe')


class FFmpegError(RuntimeError):
    pass


def run(args, log=None, cwd=None):
    """Run a command (argument list, never a shell). Raises with the stderr tail on failure."""
    args = [str(a) for a in args]
    result = subprocess.run(args, capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=cwd)
    if log:
        with open(log, 'a', encoding='utf-8') as handle:
            handle.write('$ ' + ' '.join(args) + '\n' + result.stderr[-20000:] + '\n')
    if result.returncode != 0:
        raise FFmpegError(f'{Path(args[0]).name} failed ({result.returncode}):\n{result.stderr[-3000:]}')
    return result.stdout + result.stderr


def probe(path):
    """Duration, size, frame rate and audio facts for one media file."""
    data = json.loads(run([ffprobe(), '-v', 'error', '-show_format', '-show_streams', '-of', 'json', path]))
    video = next((s for s in data['streams'] if s['codec_type'] == 'video' and s.get('disposition', {}).get('attached_pic') != 1), None)
    audio = next((s for s in data['streams'] if s['codec_type'] == 'audio'), None)
    info = {'duration': float(data['format'].get('duration', 0)), 'has_video': bool(video), 'has_audio': bool(audio)}
    if video:
        width, height = int(video['width']), int(video['height'])
        rotation = _rotation(video)
        if rotation in (90, 270):
            width, height = height, width
        num, den = (video.get('avg_frame_rate') or video.get('r_frame_rate') or '30/1').split('/')
        fps = float(num) / float(den) if float(den) else 30.0
        info.update(width=width, height=height, fps=round(fps, 3))
    if audio:
        info.update(sample_rate=int(audio.get('sample_rate', 48000)), channels=int(audio.get('channels', 2)))
    return info


def _rotation(stream):
    for side in stream.get('side_data_list', []):
        if 'rotation' in side:
            return abs(int(side['rotation'])) % 360
    return abs(int(stream.get('tags', {}).get('rotate', 0))) % 360


def standard_fps(fps):
    """Snap variable/odd phone frame rates to the nearest standard rate."""
    for standard in (24, 25, 30, 50, 60):
        if abs(fps - standard) < 1.5:
            return standard
    return 30 if fps < 40 else 60


# Hardware encoders, tried in order; libx264 is always the fallback.
ENCODERS = {
    'h264_nvenc': ['-c:v', 'h264_nvenc', '-preset', 'p5', '-rc', 'vbr', '-cq', '{q}', '-b:v', '0'],
    'h264_qsv': ['-c:v', 'h264_qsv', '-preset', 'medium', '-global_quality', '{q}'],
    'h264_amf': ['-c:v', 'h264_amf', '-quality', 'quality', '-rc', 'cqp', '-qp_i', '{q}', '-qp_p', '{q}'],
    'h264_videotoolbox': ['-c:v', 'h264_videotoolbox', '-q:v', '65'],
    'libx264': ['-c:v', 'libx264', '-preset', 'medium', '-crf', '{q}'],
}


@functools.lru_cache(None)
def best_encoder():
    """First hardware H.264 encoder that actually works here (cached on disk)."""
    if os.environ.get('STUDIO_ENCODER'):
        return os.environ['STUDIO_ENCODER']
    cache = OUTPUT / '.cache' / 'encoder.json'
    if cache.exists():
        return json.loads(cache.read_text())['encoder']
    choice = 'libx264'
    for name in ('h264_nvenc', 'h264_qsv', 'h264_amf', 'h264_videotoolbox'):
        try:
            run([ffmpeg(), '-hide_banner', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=640x360:d=0.5',
                 *encoder_args(name, 20), '-f', 'null', '-'])
            choice = name
            break
        except FFmpegError:
            continue
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({'encoder': choice}))
    return choice


def encoder_args(name, quality):
    return [a.replace('{q}', str(quality)) for a in ENCODERS[name]]


def filter_path(path):
    """Escape a file path for use inside an FFmpeg filter argument."""
    return str(Path(path).resolve()).replace('\\', '/').replace(':', '\\:').replace("'", "\\'")


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    tmp.replace(path)


def clock(seconds, decimals=0):
    """Seconds -> M:SS or H:MM:SS (optionally with fractions)."""
    seconds = max(0.0, float(seconds))
    whole = int(seconds)
    h, m, s = whole // 3600, whole % 3600 // 60, whole % 60
    frac = f'{seconds - whole:.{decimals}f}'[1:] if decimals else ''
    return f'{h}:{m:02d}:{s:02d}{frac}' if h else f'{m}:{s:02d}{frac}'
