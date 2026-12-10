"""Framing: turn a clip's view (full/cam/screen/fit/split/bubble + focus + zoom) into an FFmpeg filter.

All boxes and points in EDLs are normalized (0-1) to the source frame, so they
work at any resolution. Crops always *cover* the output (no black bars),
except `fit`, which shows the whole region over a blurred copy of itself.

Two framing rules are enforced here rather than left to each EDL:
- `cam` crops (and the webcam half of `split`) zoom in by `cam.zoom` and
  centre on the face, so the picture is about Adrian, not his room.
- a crop of the screen never shows only part of the webcam overlay: it is
  nudged until the webcam is either (almost) all in frame or out of it.
"""

# Colour grades a segment can ask for (`grade`). Applied after scaling.
GRADES = {
    # Black and white with a little film grain: behind-the-scenes, flashbacks.
    'bw': 'hue=s=0,eq=contrast=1.12:brightness=-0.02,noise=alls=7:allf=t,vignette=angle=PI/5',
    # Darker, colder, washed out: the sad part of a story.
    'sad': ('eq=saturation=0.35:contrast=1.05:brightness=-0.07:gamma=0.9,'
            'colorbalance=rs=-0.08:gs=-0.02:bs=0.10:rm=-0.06:bm=0.08:rh=-0.04:bh=0.05,vignette=angle=PI/3.5'),
}

# The webcam is "shown" when at least this much of it is in frame, and "not shown" below CAM_HIDDEN.
CAM_SHOWN = 0.85
CAM_HIDDEN = 0.005
HEADROOM = 0.05   # cam crops centre slightly above the face, so there is room above the head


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


def visible_share(rect, box):
    """Share (0-1) of pixel box [x, y, w, h] that falls inside crop rect (w, h, x, y)."""
    w, h, x, y = rect
    bx, by, bw, bh = box
    overlap_w = max(0.0, min(x + w, bx + bw) - max(x, bx))
    overlap_h = max(0.0, min(y + h, by + bh) - max(y, by))
    return overlap_w * overlap_h / max(bw * bh, 1e-9)


def avoid_partial_camera(rect, region, camera):
    """Move a crop the least possible so the webcam box is fully in it or fully out of it.

    Returns (rect, moved). If no position inside the region works, the crop is left alone.
    """
    if not camera:
        return rect, False
    share = visible_share(rect, camera)
    if share <= CAM_HIDDEN or share >= CAM_SHOWN:
        return rect, False
    w, h, x, y = rect
    rx, ry, rw, rh = region
    cx, cy, cw, ch = camera
    min_x, max_x = rx, rx + rw - w
    min_y, max_y = ry, ry + rh - h
    candidates = []
    # Leave the webcam out: move left, right, up or down, one axis at a time.
    for new_x in (cx - w - 1, cx + cw + 1):
        candidates.append((new_x, y))
    for new_y in (cy - h - 1, cy + ch + 1):
        candidates.append((x, new_y))
    # Or take all of it in (only possible when the crop is bigger than the webcam).
    if w >= cw and h >= ch:
        candidates.append((min(max(x, cx + cw - w), cx), min(max(y, cy + ch - h), cy)))
    best = None
    for new_x, new_y in candidates:
        if not (min_x - 0.5 <= new_x <= max_x + 0.5 and min_y - 0.5 <= new_y <= max_y + 0.5):
            continue
        moved = (w, h, int(min(max(new_x, min_x), max_x)), int(min(max(new_y, min_y), max_y)))
        share = visible_share(moved, camera)
        if CAM_HIDDEN < share < CAM_SHOWN:
            continue
        distance = abs(moved[2] - x) + abs(moved[3] - y)
        if best is None or distance < best[0]:
            best = (distance, moved)
    if best is None:
        return rect, False
    return best[1], True


def exclude_camera(rect, region, camera, hidden=0.0):
    """Move a crop the least possible so the webcam box is out of it (the bubble shows the face instead).

    Returns (rect, moved). If the webcam can't be left out inside the region, the crop is left alone
    and the bubble goes over the webcam's corner. `hidden`: the share of the webcam still allowed in
    frame (0: not even a sliver at the edge).
    """
    if not camera or visible_share(rect, camera) <= hidden:
        return rect, False
    w, h, x, y = rect
    rx, ry, rw, rh = region
    cx, cy, cw, ch = camera
    min_x, max_x = rx, rx + rw - w
    min_y, max_y = ry, ry + rh - h
    best = None
    for new_x, new_y in ((cx - w - 1, y), (cx + cw + 1, y), (x, cy - h - 1), (x, cy + ch + 1)):
        if not (min_x - 0.5 <= new_x <= max_x + 0.5 and min_y - 0.5 <= new_y <= max_y + 0.5):
            continue
        moved = (w, h, int(min(max(new_x, min_x), max_x)), int(min(max(new_y, min_y), max_y)))
        if visible_share(moved, camera) > hidden:
            continue
        distance = abs(moved[2] - x) + abs(moved[3] - y)
        if best is None or distance < best[0]:
            best = (distance, moved)
    return (best[1], True) if best else (rect, False)


BUBBLE_MAX_ZOOM = 2.5
BUBBLE_PAD = 0.012   # webcam boxes are drawn by eye: keep this much extra (share of the frame) out too


def padded(box, width, height):
    """A pixel box grown by BUBBLE_PAD of the frame on every side (clamped to the frame)."""
    if not box:
        return box
    x, y, w, h = box
    dx, dy = width * BUBBLE_PAD, height * BUBBLE_PAD
    left, top = max(0.0, x - dx), max(0.0, y - dy)
    right, bottom = min(float(width), x + w + dx), min(float(height), y + h + dy)
    return left, top, right - left, bottom - top


def bubble_crop(region, aspect, zoom, focus, camera):
    """Screen crop for the bubble view with the recorded webcam out of frame (else there are two faces).

    Tries the asked zoom first, then zooms in by small steps until the webcam can be left out.
    Returns (rect, moved, zoom used).
    """
    zoom = max(1.0, float(zoom or 1.0))
    first = None
    step = zoom
    while step <= BUBBLE_MAX_ZOOM + 1e-9:
        rect = cover_crop(region, aspect, step, focus)
        rect, moved = exclude_camera(rect, region, camera)
        if first is None:
            first = (rect, moved, step)
        if not camera or visible_share(rect, camera) <= 0.0:
            return rect, moved, step
        step = round(step + 0.02, 2)
    return first   # the webcam can't be left out: the bubble goes over its corner


CORNERS = {'top-left', 'top-right', 'bottom-left', 'bottom-right'}


def bubble_corner(setting, rect, camera):
    """The corner for the face bubble: as set, or (auto) the one nearest the webcam, so it covers it."""
    if setting in CORNERS:
        return setting
    if not camera:
        return 'bottom-right'
    w, h, x, y = rect
    centre_x = (camera[0] + camera[2] / 2 - x) / w
    centre_y = (camera[1] + camera[3] / 2 - y) / h
    return ('top' if centre_y < 0.5 else 'bottom') + '-' + ('left' if centre_x < 0.5 else 'right')


def bubble_box(edl, size, rect, camera):
    """(diameter, x, y, ring px, ring colour or None) of the face bubble in the output frame."""
    W, H = size
    settings = edl.get('bubble') or {}
    short = min(W, H)
    diameter = even(short * min(max(float(settings.get('size', 0.34)), 0.12), 0.6))
    margin = int(short * 0.045)
    corner = bubble_corner(settings.get('corner', 'auto'), rect, camera)
    x = margin if corner.endswith('left') else W - diameter - margin
    y = margin if corner.startswith('top') else H - diameter - margin
    ring = settings.get('ring', True)
    colour = None
    if ring:
        colour = ring if isinstance(ring, str) else brand_fill()
    return diameter, x, y, max(2, even(diameter * 0.025)), colour


def brand_fill():
    from . import media
    style = media.read_json(media.ROOT / 'profile' / 'style.json')
    return (style.get('brand') or {}).get('fill', '#3E6FD9')


def circle_mask(diameter, fps):
    """A grey disc (anti-aliased edge) for alphamerge: white inside the circle, black outside."""
    centre = (diameter - 1) / 2
    radius = diameter / 2
    return (f"color=c=black:s={diameter}x{diameter}:r={fps:g},format=gray,"
            f"geq=lum='255*clip({radius:.2f}-hypot(X-{centre:.2f},Y-{centre:.2f})+0.5,0,1)'")


def face_in_box(face, box):
    """Face point (normalized to the frame) as a point normalized inside box, or None if outside it."""
    if not face or not box:
        return None
    fx = (face[0] - box[0]) / box[2]
    fy = (face[1] - box[1]) / box[3]
    if 0 <= fx <= 1 and 0 <= fy <= 1:
        return (fx, max(0.0, fy - HEADROOM))
    return None


def boxes(clip, edl):
    """(camera, screen, face) for a clip: a segment's own boxes win (the webcam overlay can move)."""
    sid = clip['src']
    camera = clip.get('camera') or (edl.get('camera') or {}).get(sid)
    screen = clip.get('screen') or (edl.get('screen') or {}).get(sid)
    face = (edl.get('face') or {}).get(sid)
    return camera, screen, face


def cam_zoom(edl):
    return max(1.0, float((edl.get('cam') or {}).get('zoom', 1.0)))


def framing(clip, edl, source, size):
    """Crop rectangles for a clip: {'main': rect} or {'top': rect, 'bottom': rect} for split,
    plus 'moved': True when a crop was nudged off the edge of the webcam."""
    W, H = size
    sw, sh = source['width'], source['height']
    camera, screen, face = boxes(clip, edl)
    camera_px = region_px(camera, sw, sh) if camera else None
    view, zoom, focus = clip['view'], clip['zoom'], clip.get('focus')
    cam_focus = face_in_box(face, camera) or (0.5, 0.45)

    if view == 'split':
        ratio = float((edl.get('split') or {}).get('ratio', 0.5))
        top_h = even(H * ratio)
        region = region_px(screen, sw, sh)
        top = cover_crop(region, W / top_h, zoom, focus)
        top, moved = avoid_partial_camera(top, region, camera_px)
        bottom = cover_crop(camera_px, W / (H - top_h), cam_zoom(edl), cam_focus)
        return {'top': top, 'bottom': bottom, 'top_h': top_h, 'moved': moved}
    if view == 'fit':
        return {'region': region_px(screen, sw, sh), 'moved': False}
    if view == 'bubble':
        # Loom style: the screen fills the frame, the face sits in a round bubble in a corner.
        region = region_px(screen, sw, sh)
        rect, moved, used = bubble_crop(region, W / H, zoom, focus or (0.5, 0.5), padded(camera_px, sw, sh))
        face_rect = cover_crop(camera_px, 1.0, cam_zoom(edl), cam_focus)
        return {'main': rect, 'face': face_rect, 'bubble': bubble_box(edl, size, rect, camera_px), 'moved': moved,
                'bubble_zoom': used if used > zoom + 1e-6 else None}
    if view == 'cam':
        rect = cover_crop(camera_px, W / H, zoom * cam_zoom(edl), focus or cam_focus)
        return {'main': rect, 'moved': False}
    if view == 'screen':
        region, default_focus = region_px(screen, sw, sh), (0.5, 0.5)
    else:
        region, default_focus = (0, 0, sw, sh), tuple(face) if face else (0.5, 0.5)
    rect = cover_crop(region, W / H, zoom, focus or default_focus)
    rect, moved = avoid_partial_camera(rect, region, camera_px)
    return {'main': rect, 'moved': moved}


def clip_filter(clip, edl, source, size, fps):
    """Filter graph from input [0:v] to output [v] for one clip."""
    W, H = size
    view = clip['view']
    grade = GRADES.get(clip.get('grade') or '', '')
    grade = grade + ',' if grade else ''
    tail = f'{grade}setsar=1,fps={fps:g},format=yuv420p'
    fade = 'fade=t=in:st=0:d=0.25,' if clip.get('transition') == 'fade' else ''
    frame = framing(clip, edl, source, size)

    if view == 'split':
        # Screen on top, webcam below (vertical formats).
        top_h = frame['top_h']
        return (f'[0:v]split=2[a][b];[a]{crop(frame["top"])},scale={W}:{top_h}:flags=lanczos[t];'
                f'[b]{crop(frame["bottom"])},scale={W}:{H - top_h}:flags=lanczos[c];[t][c]vstack,{fade}{tail}[v]')

    if view == 'fit':
        region = frame['region']
        whole = crop((even(region[2]), even(region[3]), int(region[0]), int(region[1])))
        background = cover_crop(region, W / H)
        return (f'[0:v]split=2[a][b];[a]{crop(background)},scale={W // 4}:{H // 4},boxblur=12:2,scale={W}:{H},eq=brightness=-0.12[bg];'
                f'[b]{whole},scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos[fg];'
                f'[bg][fg]overlay=(W-w)/2:(H-h)/2,{fade}{tail}[v]')

    if view == 'bubble':
        diameter, x, y, ring, colour = frame['bubble']
        graph = (f'[0:v]split=2[a][b];[a]{crop(frame["main"])},scale={W}:{H}:flags=lanczos[bg];'
                 f'[b]{crop(frame["face"])},scale={diameter}:{diameter}:flags=lanczos,format=yuva420p[f0];'
                 f'{circle_mask(diameter, fps)}[m];[f0][m]alphamerge[f];')
        base = '[bg]'
        if colour:
            outer = diameter + 2 * ring
            graph += (f'color=c=0x{colour.lstrip("#")}:s={outer}x{outer}:r={fps:g},format=yuva420p[rc];'
                      f'{circle_mask(outer, fps)}[rm];[rc][rm]alphamerge[ring];'
                      f'[bg][ring]overlay={x - ring}:{y - ring}:shortest=1[bgr];')
            base = '[bgr]'
        return graph + f'{base}[f]overlay={x}:{y}:shortest=1,{fade}{tail}[v]'

    return f'[0:v]{crop(frame["main"])},scale={W}:{H}:flags=lanczos,{fade}{tail}[v]'
