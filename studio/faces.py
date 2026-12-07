"""Optional face finding (needs `pip install opencv-python-headless`).

Gives Claude a head start on framing: where the face usually is (for vertical
crops) and whether it sits in a small corner box (an OBS webcam overlay).
Without OpenCV, Claude reads positions off the gridded overview sheet instead.

OpenCV 5 uses the YuNet detector (model downloaded once to assets/models/);
OpenCV 4 falls back to the bundled Haar cascade.
"""
import os
import tempfile
import urllib.request

os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")  # hide backend warnings

from . import frames, media

YUNET_URL = 'https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx'
YUNET_MODEL = media.ASSETS / 'models' / 'face_detection_yunet_2023mar.onnx'


def available():
    try:
        import cv2  # noqa: F401
        return True
    except ImportError:
        return False


def yunet_model():
    """Path to the YuNet model, downloading it on first use."""
    if not YUNET_MODEL.exists():
        YUNET_MODEL.parent.mkdir(parents=True, exist_ok=True)
        tmp = YUNET_MODEL.with_suffix('.part')
        urllib.request.urlretrieve(YUNET_URL, tmp)
        tmp.replace(YUNET_MODEL)
    return str(YUNET_MODEL)


def detector():
    """A function image(RGB numpy array) -> [(x, y, w, h) in pixels]."""
    import cv2
    if hasattr(cv2, 'FaceDetectorYN'):
        yunet = cv2.FaceDetectorYN.create(yunet_model(), '', (320, 320), score_threshold=0.75)

        def detect(rgb):
            bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
            yunet.setInputSize((bgr.shape[1], bgr.shape[0]))
            _, found = yunet.detect(bgr)
            return [tuple(int(v) for v in f[:4]) for f in (found if found is not None else [])]
        return detect
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

    def detect(rgb):
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        return [tuple(int(v) for v in f) for f in cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=6, minSize=(28, 28))]
    return detect


def scan(video, duration, samples=24):
    """Face boxes (normalized x, y, w, h) at evenly spaced times; None if OpenCV is missing."""
    if not available():
        return None
    import numpy as np
    detect = detector()
    found = []
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(samples):
            t = duration * (i + 0.5) / samples
            image = frames.grab(video, t, width=960, directory=tmp)
            w, h = image.size
            for (x, y, fw, fh) in detect(np.array(image)):
                found.append({'t': round(t, 1), 'box': [round(x / w, 3), round(y / h, 3), round(fw / w, 3), round(fh / h, 3)]})
    return summarize(found, samples)


def summarize(found, samples):
    if not found:
        return {'faces_seen_in': 0, 'samples': samples}
    centres = [(f['box'][0] + f['box'][2] / 2, f['box'][1] + f['box'][3] / 2, f['box'][2]) for f in found]
    xs, ys, ws = (sorted(c[i] for c in centres) for i in range(3))
    mid = len(centres) // 2
    small = sum(1 for c in centres if c[2] < 0.12) / len(centres)
    return {'faces_seen_in': len({f['t'] for f in found}), 'samples': samples,
            'typical_face_center': [round(xs[mid], 3), round(ys[mid], 3)], 'typical_face_width': round(ws[mid], 3),
            'likely_webcam_overlay': small > 0.6, 'detections': found[:60]}
