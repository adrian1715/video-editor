"""Synthesized sound effects (so they are royalty-free by construction).

`python -m studio sfx` writes assets/sfx/*.wav. Drop your own WAVs there to
replace or add effects; EDL overlays refer to them by file name.
"""
import wave

import numpy as np

from . import media

RATE = 48000


def _write(name, samples):
    path = media.ASSETS / 'sfx' / f'{name}.wav'
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = np.max(np.abs(samples)) or 1.0
    data = (samples / peak * 0.89 * 32767).astype(np.int16)
    stereo = np.column_stack([data, data]).ravel()
    with wave.open(str(path), 'wb') as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes(stereo.tobytes())
    return path


def _sweep_noise(duration, low, high, seed):
    """Noise through a resonant band-pass whose centre sweeps low -> high -> low."""
    rng = np.random.default_rng(seed)
    n = int(duration * RATE)
    noise = rng.standard_normal(n)
    t = np.linspace(0, 1, n)
    centre = low + (high - low) * np.sin(np.pi * t) ** 1.5
    out = np.zeros(n)
    y1 = y2 = 0.0
    for i in range(n):  # state-variable band-pass, coefficient updated per sample
        f = 2 * np.sin(np.pi * centre[i] / RATE)
        y1 += f * (noise[i] - y2 - 0.35 * y1)
        y2 += f * y1
        out[i] = y1
    envelope = np.sin(np.pi * t) ** 2
    return out * envelope


def generate():
    paths = [
        _write('whoosh', _sweep_noise(0.45, 300, 4200, 1)),
        _write('swoosh', _sweep_noise(0.30, 800, 6000, 2) * 0.8),
    ]
    t = np.linspace(0, 0.12, int(0.12 * RATE), endpoint=False)
    freq = 900 * np.exp(-t * 18) + 260
    pop = np.sin(2 * np.pi * np.cumsum(freq) / RATE) * np.exp(-t * 38)
    paths.append(_write('pop', pop))
    t = np.linspace(0, 0.6, int(0.6 * RATE), endpoint=False)
    ding = (np.sin(2 * np.pi * 1318.5 * t) + 0.45 * np.sin(2 * np.pi * 2637 * t)) * np.exp(-t * 7)
    paths.append(_write('ding', ding))
    t = np.linspace(0, 0.05, int(0.05 * RATE), endpoint=False)
    click = np.random.default_rng(3).standard_normal(len(t)) * np.exp(-t * 160)
    paths.append(_write('click', click))
    return [str(p) for p in paths]
