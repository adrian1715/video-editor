import unittest

from studio import speech, tighten
from tests.helpers import evenly, words


class TightenTests(unittest.TestCase):
    def test_continuous_speech_is_one_clip(self):
        ws = evenly('this is one continuous thought with no pauses at all')
        self.assertEqual(tighten.tighten(ws, 0.0, ws[-1]['end'], 'medium'), [(0.0, ws[-1]['end'])])

    def test_long_pause_is_cut_with_padding(self):
        ws = words([('first', 0.0, 0.4), ('part', 0.45, 0.9), ('then', 3.0, 3.4), ('second', 3.45, 4.0)])
        clips = tighten.tighten(ws, 0.0, 4.0, 'medium')
        self.assertEqual(len(clips), 2)
        medium = tighten.PACING['medium']
        self.assertAlmostEqual(clips[0][1], 0.9 + medium['pad_out'])
        self.assertAlmostEqual(clips[1][0], 3.0 - medium['pad_in'])
        self.assertEqual(clips[1][1], 4.0)

    def test_short_pause_is_kept(self):
        ws = words([('a', 0.0, 0.5), ('b', 0.8, 1.3)])  # 0.3 s gap < medium max_gap
        self.assertEqual(len(tighten.tighten(ws, 0.0, 1.3, 'medium')), 1)

    def test_filler_is_removed_without_padding_it_back(self):
        ws = words([('so', 0.0, 0.3), ('this', 0.35, 0.6), ('um', 0.7, 1.2), ('works', 1.3, 1.7), ('fine', 1.75, 2.0)])
        clips = tighten.tighten(ws, 0.0, 2.0, 'medium')
        self.assertEqual(len(clips), 2)
        self.assertLessEqual(clips[0][1], 0.7)   # stops before "um"
        self.assertGreaterEqual(clips[1][0], 1.2)  # resumes after "um"

    def test_leading_filler_trimmed(self):
        ws = words([('uh', 0.0, 0.4), ('hello', 0.6, 1.0), ('there', 1.05, 1.5)])
        clips = tighten.tighten(ws, 0.0, 1.5, 'medium')
        self.assertGreaterEqual(clips[0][0], 0.4)

    def test_essay_pause_after_segment_end_is_held(self):
        # A question to the viewer: the editor ends the segment 1.2 s after the last word to hold the beat.
        ws = words([('answer', 0.0, 0.4), ('it', 0.45, 0.6), ('honestly', 0.65, 1.2)])
        clips = tighten.tighten(ws, 0.0, 2.4, 'essay')
        self.assertEqual(clips, [(0.0, 2.4)])

    def test_essay_cuts_pauses_inside_a_segment(self):
        ws = words([('first', 0.0, 0.4), ('thought', 0.45, 0.9), ('second', 1.5, 2.0)])
        self.assertEqual(len(tighten.tighten(ws, 0.0, 2.0, 'essay')), 2)

    def test_portuguese_um_is_a_word(self):
        ws = words([('é', 0.0, 0.2), ('um', 0.25, 0.4), ('projeto', 0.45, 1.0)])
        self.assertEqual(len(tighten.tighten(ws, 0.0, 1.0, 'medium', language='pt')), 1)

    def test_none_pacing_keeps_everything(self):
        ws = words([('a', 0.0, 0.5), ('b', 5.0, 5.5)])
        self.assertEqual(tighten.tighten(ws, 0.0, 6.0, 'none'), [(0.0, 6.0)])

    def test_tiny_clips_are_merged(self):
        ws = words([('a', 0.0, 0.2), ('b', 1.5, 1.7), ('c', 3.0, 3.5), ('d', 3.55, 4.5)])
        clips = tighten.tighten(ws, 0.0, 4.5, 'fast')
        self.assertTrue(all(e - s >= tighten.MIN_CLIP for s, e in clips))


class RestartTests(unittest.TestCase):
    def test_repeated_phrase_marks_first_copy(self):
        ws = evenly("I'm gonna try I'm gonna try to do it")
        self.assertEqual(speech.restart_marks(ws), {0, 1, 2})

    def test_stutter_word(self):
        ws = evenly('I I think so')
        self.assertEqual(speech.restart_marks(ws), {0})

    def test_emphasis_repeat_is_kept(self):
        ws = evenly('very very good')
        self.assertEqual(speech.restart_marks(ws), set())


if __name__ == '__main__':
    unittest.main()
