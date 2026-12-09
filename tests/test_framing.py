"""Editor-requested cuts, dead air hidden inside words, colour grades and webcam-safe crops."""
import unittest

from studio import layout, silence, tighten
from tests.helpers import evenly, words

SOURCE = {'width': 1920, 'height': 1080}
CAMERA = [0.034, 0.655, 0.304, 0.305]   # bottom-left webcam overlay, as in Adrian's screen recordings


def clip(view='full', zoom=1.0, focus=None, **extra):
    return {'src': 'a', 'view': view, 'zoom': zoom, 'focus': focus, **extra}


class CutTests(unittest.TestCase):
    def test_cut_range_removes_the_wrong_word(self):
        ws = evenly('we built the apt the app in nine days')
        wrong = ws[3]
        clips = tighten.tighten(ws, 0.0, ws[-1]['end'], 'medium', drop=[(wrong['start'], wrong['end'])])
        self.assertEqual(len(clips), 2)
        self.assertLessEqual(clips[0][1], wrong['start'] + 0.01)
        self.assertGreaterEqual(clips[1][0], wrong['end'] - 0.01)

    def test_cut_applies_even_without_tightening(self):
        ws = evenly('one two three four')
        clips = tighten.tighten(ws, 0.0, ws[-1]['end'], 'none', drop=[(ws[1]['start'], ws[1]['end'])])
        self.assertEqual(len(clips), 2)


class VoicedWordTests(unittest.TestCase):
    def test_quiet_tail_is_trimmed_off_a_stretched_word(self):
        ws = words([('I', 1.0, 4.2), ('think', 4.3, 4.6)])
        trimmed = silence.voiced_words(ws, [(1.3, 4.25)])
        self.assertEqual(trimmed[0]['end'], 1.3)
        clips = tighten.tighten(trimmed, 1.0, 4.6, 'medium')
        self.assertEqual(len(clips), 2)   # the 3 s of dead air is now cut

    def test_quiet_inside_a_word_splits_it_without_text(self):
        trimmed = silence.voiced_words(words([('so', 0.0, 3.0)]), [(0.5, 2.5)])
        self.assertEqual([(w['start'], w['end'], w['text']) for w in trimmed], [(0.0, 0.5, 'so'), (2.5, 3.0, '')])

    def test_word_entirely_inside_quiet_is_left_alone(self):
        ws = words([('yes', 1.0, 1.4)])
        self.assertEqual(silence.voiced_words(ws, [(0.5, 2.0)]), ws)


class FramingTests(unittest.TestCase):
    def test_crop_never_cuts_the_webcam_in_half(self):
        edl = {'camera': {'a': CAMERA}}
        for focus in ([0.2, 0.75], [0.3, 0.6], [0.1, 0.9], [0.45, 0.7]):
            frame = layout.framing(clip('screen', 2.0, focus), edl, SOURCE, (1920, 1080))
            share = layout.visible_share(frame['main'], layout.region_px(CAMERA, 1920, 1080))
            self.assertTrue(share <= layout.CAM_HIDDEN or share >= layout.CAM_SHOWN, (focus, share))

    def test_split_top_is_webcam_safe_too(self):
        edl = {'camera': {'a': CAMERA}}
        frame = layout.framing(clip('split', 1.5, [0.25, 0.7]), edl, SOURCE, (1080, 1920))
        share = layout.visible_share(frame['top'], layout.region_px(CAMERA, 1920, 1080))
        self.assertTrue(share <= layout.CAM_HIDDEN or share >= layout.CAM_SHOWN, share)

    def test_cam_view_zooms_in_on_the_face(self):
        edl = {'camera': {'a': CAMERA}, 'face': {'a': [0.25, 0.86]}, 'cam': {'zoom': 1.35}}
        w, h, x, y = layout.framing(clip('cam'), edl, SOURCE, (1920, 1080))['main']
        self.assertLess(w, CAMERA[2] * 1920 / 1.3)
        face_x = 0.25 * 1920
        self.assertLess(abs((x + w / 2) - face_x), w * 0.2)

    def test_grade_goes_into_the_filter(self):
        vf = layout.clip_filter(clip('full', grade='bw'), {}, SOURCE, (1920, 1080), 30)
        self.assertIn('hue=s=0', vf)
        self.assertNotIn('hue=s=0', layout.clip_filter(clip('full'), {}, SOURCE, (1920, 1080), 30))


if __name__ == '__main__':
    unittest.main()
