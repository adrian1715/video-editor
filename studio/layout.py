"""Framing: turn a clip's view (full/cam/screen/fit/split + focus + zoom) into an FFmpeg filter.

All boxes and points in EDLs are normalized (0-1) to the source frame, so they
work at any resolution. Crops always *cover* the output (no black bars),
except `fit`, which shows the whole region over a blurred copy of itself.
"""


def even(value):
    return max(2, int(round(value / 2)) * 2)


def region_px(box, width, height):
    """Normalized [x, y, w, h] -> pixel box clamped to the frame."""
    x, y, w, h = box or (0, 0, 1, 1)
    return x * width, y * height, w * width, h * height


def cover_crop(region, aspect, zoom=1.0, focus=None):
    """Largest crop of `region` with the output aspect, zoomed and centred on focus (normalized in region)."""
    rx, ry, rw, rh = region
    if rw / rh > aspect:
        ch = rh
        cw = ch * aspect
    else:
        cw = rw
        ch = cw / aspect
    zoom = max(1.0, float(zoom or 1.0))
    cw, ch = cw / zoom, ch / zoom
    fx, fy = focus or (0.5, 0.5)
    x = rx + fx * rw - cw / 2
    y = ry + fy * rh - ch / 2
    x = min(max(x, rx), rx + rw - cw)
    y = min(max(y, ry), ry + rh - ch)
    return even(cw), even(ch), int(x), int(y)


def crop(rect):
    w, h, x, y = rect
    return f'crop={w}:{h}:{x}:{y}'


def clip_filter(clip, edl, source, size, fps):
    """Filter graph from input [0:v] to output [v] for one clip."""
    W, H = size
    sw, sh = source['width'], source['height']
    sid = clip['src']
    # A segment's own boxes win (the webcam overlay can move during a recording).
    camera = clip.get('camera') or (edl.get('camera') or {}).get(sid)
    screen = clip.get('screen') or (edl.get('screen') or {}).get(sid)
    face = (edl.get('face') or {}).get(sid)
    view, zoom, focus = clip['view'], clip['zoom'], clip.get('focus')
    tail = f'setsar=1,fps={fps:g},format=yuv420p'
    fade = 'fade=t=in:st=0:d=0.25,' if clip.get('transition') == 'fade' else ''

    if view == 'split':
        # Screen on top, webcam below (vertical formats).
        ratio = float((edl.get('split') or {}).get('ratio', 0.5))
        top_h = even(H * ratio)
        bottom_h = H - top_h
        top = cover_crop(region_px(screen, sw, sh), W / top_h, zoom, focus)
        cam = cover_crop(region_px(camera, sw, sh), W / bottom_h, 1.0, None)
        return (f'[0:v]split=2[a][b];[a]{crop(top)},scale={W}:{top_h}:flags=lanczos[t];'
                f'[b]{crop(cam)},scale={W}:{bottom_h}:flags=lanczos[c];[t][c]vstack,{fade}{tail}[v]')

    if view == 'fit':
        region = region_px(screen, sw, sh)
        whole = crop((even(region[2]), even(region[3]), int(region[0]), int(region[1])))
        background = cover_crop(region, W / H)
        return (f'[0:v]split=2[a][b];[a]{crop(background)},scale={W // 4}:{H // 4},boxblur=12:2,scale={W}:{H},eq=brightness=-0.12[bg];'
                f'[b]{whole},scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos[fg];'
                f'[bg][fg]overlay=(W-w)/2:(H-h)/2,{fade}{tail}[v]')

    if view == 'cam':
        region, default_focus = region_px(camera, sw, sh), (0.5, 0.45)
    elif view == 'screen':
        region, default_focus = region_px(screen, sw, sh), (0.5, 0.5)
    else:
        region, default_focus = (0, 0, sw, sh), tuple(face) if face else (0.5, 0.5)
    rect = cover_crop(region, W / H, zoom, focus or default_focus)
    return f'[0:v]{crop(rect)},scale={W}:{H}:flags=lanczos,{fade}{tail}[v]'
