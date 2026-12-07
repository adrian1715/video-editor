"""Language helpers shared by analysis and tightening: fillers and restarts."""
import re

# Pure disfluencies only. Words like "like"/"tipo"/"so" carry meaning too often to cut blindly.
COMMON_FILLERS = {'uh', 'uhh', 'uhm', 'ah', 'ahh', 'hmm', 'hm', 'mm', 'mhm', 'eh', 'ehh'}
FILLERS = {
    'en': COMMON_FILLERS | {'um', 'umm', 'er', 'erm'},
    # Portuguese "um" means "a/one", so it is never a filler here.
    'pt': COMMON_FILLERS | {'ahn', 'hã', 'hum', 'humm', 'éé', 'ééé', 'éh'},
}
# Short words whose immediate repetition ("I I", "the the") is a stutter, not emphasis.
STUTTER_WORDS = {
    'i', 'the', 'a', 'an', 'to', 'and', 'so', 'it', 'is', 'we', 'you', 'that', 'this', 'in', 'of', 'my',
    'eu', 'o', 'a', 'os', 'as', 'que', 'e', 'de', 'do', 'da', 'um', 'uma', 'no', 'na', 'pra', 'se',
}


def norm(text):
    return re.sub(r"[^\w']+", '', text.casefold())


def is_filler(word, language='en'):
    return norm(word['text']) in FILLERS.get(language, COMMON_FILLERS)


def restart_marks(words):
    """Indexes of words that are the abandoned first copy of an immediate repetition.

    "I'm gonna try I'm gonna try to do" -> the first "I'm gonna try" is marked.
    """
    tokens = [norm(w['text']) for w in words]
    marked = set()
    i = 0
    while i < len(tokens):
        hit = 0
        for k in (4, 3, 2, 1):
            a, b = tokens[i:i + k], tokens[i + k:i + 2 * k]
            if len(b) < k or a != b or not all(a):
                continue
            if k == 1 and a[0] not in STUTTER_WORDS:
                continue
            # A long pause between the copies means it may be deliberate; the copies must be close.
            if words[i + k]['start'] - words[i + k - 1]['end'] > 1.0:
                continue
            hit = k
            break
        if hit:
            marked.update(range(i, i + hit))
            i += hit
        else:
            i += 1
    return marked
