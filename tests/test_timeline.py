import unittest

from studio import captions, edl as edls, layout
from tests.helpers import evenly, project, words


def make_edl(segments, **extra):
    base = edls.deep_merge(edls.style()['defaults']['long'], {'segments': segments, 'id': 'test', 'aspect': '16:9', 'kind': 'long'})
    return edls.deep_merge(base, extra)


class SnapTests(unittest.TestCase):
    ws = words([('hello', 1.0, 1.5), ('world', 1.6, 2.2)])

    def test_start_inside_word_moves_to_word_start(self):
        self.assertEqual(edls.snap(self.ws, 1.2, 'start'), 1.0)

    def test_end_inside_word_includes_it(self):
        self.assertEqual(edls.snap(self.ws, 1.9, 'end'), 2.2)

    def test_end_barely_into_word_excludes_it(self):
        self.assertEqual(edls.snap(self.ws, 1.62, 'end'), 1.6)

    def test_gap_times_unchanged(self):
        self.assertEqual(edls.snap(self.ws, 1.55, 'start'), 1.55)


class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.words = evenly('one two three four five', start=10.0) + evenly('six seven eight nine ten', start=20.0)
        self.project = project({'a': self.words})

    def test_out_of_order_segments_and_mapping(self):
        edl = make_edl([{'src': 'a', 'start': 20.0, 'end': 21.7}, {'src': 'a', 'start': 10.0, 'end': 11.7}])
        timeline = edls.build_timeline(edl, self.project)
        self.assertEqual(timeline['clips'][0]['start'], 20.0)
        self.assertAlmostEqual(timeline['clips'][1]['out'], timeline['clips'][0]['duration'], places=3)
        self.assertAlmostEqual(edls.to_output(timeline, 'a', 10.5), timeline['clips'][1]['out'] + 0.5, places=3)
        self.assertAlmostEqual(edls.to_output(timeline, 'a', 20.5), 0.5, places=3)

    def test_durations_are_whole_frames(self):
        edl = make_edl([{'src': 'a', 'start': 10.0, 'end': 11.71}])
        timeline = edls.build_timeline(edl, self.project)
        for clip in timeline['clips']:
            self.assertAlmostEqual(clip['duration'] * 30, round(clip['duration'] * 30), places=6)

    def test_held_beat_after_question_survives(self):
        # Thinker: a question segment ends 1.2 s after its last word ("five" ends at ~11.7) to hold the beat.
        edl = make_edl([{'src': 'a', 'start': 10.0, 'end': 12.9}, {'src': 'a', 'start': 20.0, 'end': 21.7}],
                       pacing='essay')
        timeline = edls.build_timeline(edl, self.project)
        first = [c for c in timeline['clips'] if c['segment'] == 0]
        self.assertAlmostEqual(first[-1]['end'], 12.9, places=1)

    def test_validation_catches_missing_camera(self):
        edl = make_edl([{'src': 'a', 'start': 10.0, 'end': 11.0, 'view': 'cam'}])
        errors, _ = edls.validate(edl, self.project)
        self.assertTrue(any('camera' in e for e in errors))

    def test_validation_rejects_bad_times(self):
        edl = make_edl([{'src': 'a', 'start': 12.0, 'end': 11.0}])
        errors, _ = edls.validate(edl, self.project)
        self.assertTrue(errors)


class LayoutTests(unittest.TestCase):
    def test_vertical_crop_from_landscape_centres_on_focus(self):
        w, h, x, y = layout.cover_crop((0, 0, 1920, 1080), 9 / 16, 1.0, (0.25, 0.5))
        self.assertEqual(h, 1080)
        self.assertAlmostEqual(w, 1080 * 9 / 16, delta=2)
        self.assertAlmostEqual(x + w / 2, 480, delta=2)

    def test_crop_is_clamped_inside_region(self):
        w, h, x, y = layout.cover_crop((0, 0, 1920, 1080), 9 / 16, 1.0, (0.0, 0.5))
        self.assertEqual(x, 0)

    def test_zoom_shrinks_crop(self):
        w, h, _, _ = layout.cover_crop((0, 0, 1920, 1080), 16 / 9, 2.0)
        self.assertEqual((w, h), (960, 540))


class CaptionTests(unittest.TestCase):
    def test_chunks_respect_word_limit_and_sentences(self):
        ws = [dict(w, segment=0) for w in evenly('one two three four. five six')]
        chunks = captions.chunk(ws, max_words=3, max_chars=40)
        self.assertEqual([len(c) for c in chunks], [3, 1, 2])

    def test_ass_time_format(self):
        self.assertEqual(captions.ass_time(3723.456), '1:02:03.46')

    def test_ass_colour_is_bgr(self):
        self.assertEqual(captions.ass_color('#FFC83D'), '&H003DC8FF')

    def test_captions_follow_output_timeline(self):
        p = project({'a': evenly('hello there friend', start=50.0)})
        edl = make_edl([{'src': 'a', 'start': 50.0, 'end': 51.0}], captions={'style': 'bold'})
        timeline = edls.build_timeline(edl, p)
        placed = captions.output_words(timeline, p)
        self.assertAlmostEqual(placed[0]['start'], 0.0, places=3)
        doc = captions.build(edl, p, timeline)
        self.assertIn('HELLO', doc)

    def test_overlay_keyword_in_voice_colour_and_uppercase(self):
        brand = edls.style()['brand']
        text = captions.overlay_text('Underdogs *win*', 'title', brand)
        self.assertEqual(text, f"UNDERDOGS {{\c{captions.ass_color(brand['accent'])}}}WIN{{\c{captions.ass_color(brand['text'])}}}")

    def test_lower_third_keeps_case(self):
        self.assertEqual(captions.overlay_text('Adrian Lobato', 'lower', edls.style()['brand']), 'Adrian Lobato')


if __name__ == '__main__':
    unittest.main()
