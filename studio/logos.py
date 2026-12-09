"""Brand logos for image overlays ("Apple", "Tinder", "Microsoft Word"...).

Looks the brand up on Wikidata, takes its official logo image (property P154)
from Wikimedia, and puts it on a rounded card in brand colours so it reads on
any footage. Cached in assets/logos/<slug>.png (git-ignored).

    python -m studio logo "Tinder"
    python -m studio logo "Apple" --id Q312      # pick the entity when the name is ambiguous
"""
import io
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from . import media

LOGOS = media.ASSETS / 'logos'
WIKIDATA = 'https://www.wikidata.org/w/api.php'
WIKIPEDIA = 'https://en.wikipedia.org/w/api.php'   # serves Commons files and local (non-free) logos alike
AGENT = 'studio-video-editor/1.0 (local video editing tool)'
CARD = 640
LIGHT, DARK = (241, 230, 226, 255), (17, 16, 16, 255)   # brand text and background colours


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.casefold()).strip('-') or 'logo'


def get(url, params=None):
    if params:
        url += '?' + urllib.parse.urlencode({**params, 'format': 'json'})
    request = urllib.request.Request(url, headers={'User-Agent': AGENT})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == 3:
                raise
            # Wikimedia rate limit: wait as asked (capped), then try again.
            wait = min(20.0, float(error.headers.get('Retry-After') or 2 * (attempt + 1)))
            time.sleep(wait)


def candidates(name, limit=7):
    data = json.loads(get(WIKIDATA, {'action': 'wbsearchentities', 'search': name, 'language': 'en',
                                     'type': 'item', 'limit': limit}))
    return [{'id': c['id'], 'label': c.get('label', ''), 'description': c.get('description', '')}
            for c in data.get('search', [])]


def logo_file(entity):
    """Wikimedia file name of an entity's logo, or None."""
    data = json.loads(get(WIKIDATA, {'action': 'wbgetclaims', 'entity': entity, 'property': 'P154'}))
    for claim in data.get('claims', {}).get('P154', []):
        value = claim.get('mainsnak', {}).get('datavalue', {}).get('value')
        if value:
            return value
    return None


def image_url(file_name, width=800):
    data = json.loads(get(WIKIPEDIA, {'action': 'query', 'titles': f'File:{file_name}', 'prop': 'imageinfo',
                                      'iiprop': 'url', 'iiurlwidth': width}))
    for page in data.get('query', {}).get('pages', {}).values():
        for info in page.get('imageinfo', []):
            return info.get('thumburl') or info.get('url')
    return None


def card(raw_bytes, out):
    """Logo centred on a rounded card; dark card for light logos, light card otherwise."""
    from PIL import Image, ImageDraw
    logo = Image.open(io.BytesIO(raw_bytes)).convert('RGBA')
    bbox = logo.getchannel('A').getbbox()
    if bbox:
        logo = logo.crop(bbox)
    # Square card for icons; a wide card for wordmarks ("Google Play"), so the text stays big.
    card_w, card_h = (CARD, CARD) if logo.width < 1.6 * logo.height else (int(CARD * 1.8), int(CARD * 0.75))
    scale = min(card_w * 0.78 / logo.width, card_h * 0.7 / logo.height)
    logo = logo.resize((max(1, int(logo.width * scale)), max(1, int(logo.height * scale))), Image.LANCZOS)
    background = LIGHT if _mostly_dark(logo) else DARK
    plate = Image.new('RGBA', (card_w, card_h), (0, 0, 0, 0))
    ImageDraw.Draw(plate).rounded_rectangle((0, 0, card_w - 1, card_h - 1), radius=int(CARD * 0.16), fill=background)
    plate.alpha_composite(logo, ((card_w - logo.width) // 2, (card_h - logo.height) // 2))
    out.parent.mkdir(parents=True, exist_ok=True)
    plate.save(out)


def _mostly_dark(logo):
    """True unless the logo's visible pixels are mostly light (a white logo needs a dark card)."""
    pixels = [p for p in logo.getdata() if p[3] > 128]
    if not pixels:
        return True
    light = sum(1 for r, g, b, _ in pixels if 0.299 * r + 0.587 * g + 0.114 * b > 200)
    return light / len(pixels) < 0.6


def fetch(name, entity=None, force=False):
    out = LOGOS / f'{slug(name)}.png'
    if out.exists() and not force and not entity:
        return {'file': str(out), 'cached': True,
                'note': 'Cached. Look at the file; if it is the wrong brand, rerun with --id and --force.'}
    try:
        return _fetch(name, out, entity)
    except (urllib.error.URLError, OSError, ValueError) as error:
        return {'file': None, 'error': str(error), 'note': 'Logo lookup failed (network?). Try again later, or skip the logo.'}


def _fetch(name, out, entity):
    found = candidates(name) if not entity else []
    tried = [{'id': entity, 'label': name, 'description': ''}] if entity else found
    for candidate in tried:
        file_name = logo_file(candidate['id'])
        if not file_name:
            continue
        url = image_url(file_name)
        if not url:
            continue
        card(get(url), out)
        others = [c for c in found if c['id'] != candidate['id']][:5]
        return {'file': str(out), 'entity': candidate, 'source': file_name, 'others': others,
                'note': 'Look at the file before using it; if it is the wrong brand, rerun with --id <other id> --force.'}
    return {'file': None, 'candidates': found,
            'note': f'No logo found for "{name}". Try a fuller name ("Microsoft Word") or --id from the candidates.'}
