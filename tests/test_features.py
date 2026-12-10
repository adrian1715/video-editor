"""Optional features (plates, bubble), flash-frame protection, the bubble view, plate sounds and capture."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from studio import audio, edl as edls, layout, media, plates
from tests.helpers import evenly, project, words


def base_edl(**extra):
    return edls.deep_merge(edls.style()['defaults']['long'], {
        'id': 'test', 'aspect': '16:9', 'kind': 'long', **extra})


class FeatureSwitchTests(unittest.TestCase):
    def setUp(self):
        self.project = project({'a': evenly('one two three four five', start=10.0)})

    def test_defaults_plates_on_bubble_off(self):
        edl = base_edl()
        self.assertTrue(edls.feature(edl, 'plates'))
        self.assertFalse(edls.feature(edl, 'bubble'))

    def test_music_format_turns_plates_off(self):
        music = edls.deep_merge(base_edl(), edls.style()['formats']['music'])
        self.assertFalse(edls.feature(music, 'plates'))

    def test_run_file_keeps_only_known_features(self):
        folder = Path(tempfile.mkdtemp())
        (folder / 'features.json').write_text(json.dumps({'bubble': True, 'plates': False, 'nope': True}), encoding='utf-8')
        self.assertEqual(edls.run_features(folder), {'bubble': True, 'plates': False})
        self.assertEqual(edls.run_features(Path(tempfile.mkdtemp())), {})

    def test_plate_while_plates_are_off_is_an_error(self):
        edl = base_edl(features={'plates': False}, segments=[{'src': 'a', 'start': 10.0, 'end': 11.6}],
                       overlays=[{'type': 'plate', 'template': 'lower-third', 'params': {'name': 'A'}, 'src': 'a', 'at': 10.0}])
        errors, _ = edls.validate(edl, self.project)
        self.assertTrue(any('plates are off' in e for e in errors))

    def test_bubble_view_needs_the_feature_and_a_camera(self):
        segment = {'src': 'a', 'start': 10.0, 'end': 11.6, 'view': 'bubble'}
        errors, _ = edls.validate(base_edl(segments=[segment], camera={'a': [0.7, 0.7, 0.3, 0.3]}), self.project)
        self.assertTrue(any('bubble view is off' in e for e in errors))
        errors, _ = edls.validate(base_edl(segments=[segment], features={'bubble': True}), self.project)
        self.assertTrue(any('camera' in e for e in errors))
        errors, _ = edls.validate(base_edl(segments=[segment], features={'bubble': True},
                                           camera={'a': [0.7, 0.7, 0.3, 0.3]}), self.project)
        self.assertEqual(errors, [])

    def test_unknown_feature_is_a_warning(self):
        edl = base_edl(features={'confetti': True}, segments=[{'src': 'a', 'start': 10.0, 'end': 11.6}])
        _, warnings = edls.validate(edl, self.project)
        self.assertTrue(any('confetti' in w for w in warnings))


class FlashFrameTests(unittest.TestCase):
    def test_short_piece_grows_into_the_gap_after_it(self):
        fps = 30
        pieces = edls.steady_pieces([(10.0, 10.5), (11.0, 11.05), (12.0, 12.5)], fps, 10.0, 12.5)
        self.assertEqual(pieces[0], (10.0, 10.5))
        self.assertAlmostEqual(pieces[1][1] - pieces[1][0], edls.MIN_CLIP_FRAMES / fps)
        self.assertEqual(pieces[1][0], 11.0)   # grows forward first

    def test_short_piece_with_no_room_joins_its_neighbour(self):
        pieces = edls.steady_pieces([(10.0, 10.5), (10.5, 10.52)], 30, 10.0, 10.52)
        self.assertEqual(pieces, [(10.0, 10.52)])

    def test_normal_pieces_are_untouched(self):
        pieces = [(10.0, 10.5), (11.0, 11.6)]
        self.assertEqual(edls.steady_pieces(pieces, 30, 10.0, 11.6), pieces)

    def test_timeline_has_no_clip_under_four_frames(self):
        spoken = words([('hello', 10.0, 10.5), ('a', 11.6, 11.65), ('world', 12.8, 13.3)])
        proj = project({'a': spoken})
        edl = base_edl(segments=[{'src': 'a', 'start': 10.0, 'end': 13.3}])
        timeline = edls.build_timeline(edl, proj)
        self.assertEqual(edls.flash_frames(timeline), [])
        self.assertTrue(all(round(c['duration'] * timeline['fps']) >= edls.MIN_CLIP_FRAMES for c in timeline['clips']))

    def test_very_short_clip_keeps_the_framing_before_it(self):
        proj = project({'a': evenly('one two three four five six seven eight', start=10.0)})
        edl = base_edl(segments=[{'src': 'a', 'start': 10.0, 'end': 13.0}])
        pieces = [(10.0, 10.6), (11.0, 11.2), (11.5, 12.2), (12.5, 13.0)]   # the second is 6 frames
        with mock.patch.object(edls.tighten, 'tighten', return_value=pieces):
            clips = edls.build_timeline(edl, proj)['clips']
        zooms = [c['zoom'] for c in clips]
        self.assertEqual(zooms[1], zooms[0])     # the blink-length clip doesn't punch in
        self.assertNotEqual(zooms[2], zooms[1])  # the next real clip does
        self.assertNotEqual(zooms[3], zooms[2])

    def test_overlay_edges_near_a_cut_snap_onto_it(self):
        timeline = {'fps': 30, 'clips': [{'out': 0.0}, {'out': 2.0}, {'out': 5.0}]}
        self.assertEqual(edls.steady_span(0.5, 1.95, timeline), (0.5, 2.0))    # ended 1.5 frames early
        self.assertEqual(edls.steady_span(2.05, 4.0, timeline), (2.0, 4.0))    # started 1.5 frames late
        self.assertEqual(edls.steady_span(0.5, 1.5, timeline), (0.5, 1.5))     # far from any cut


class BubbleTests(unittest.TestCase):
    def setUp(self):
        self.source = {'width': 1920, 'height': 1080}
        self.edl = base_edl(features={'bubble': True}, camera={'a': [0.78, 0.72, 0.2, 0.26]})
        self.clip = {'src': 'a', 'view': 'bubble', 'zoom': 1.0, 'focus': None, 'transition': 'cut'}

    def test_bubble_goes_to_the_webcam_corner(self):
        frame = layout.framing(self.clip, self.edl, self.source, (1920, 1080))
        diameter, x, y, ring, colour = frame['bubble']
        self.assertGreater(x, 1920 / 2)
        self.assertGreater(y, 1080 / 2)
        self.assertEqual(diameter, layout.even(1080 * 0.34))
        self.assertEqual(colour, edls.style()['brand']['fill'])

    def test_corner_and_ring_can_be_set(self):
        self.edl['bubble'] = {'corner': 'top-left', 'ring': False, 'size': 0.25}
        diameter, x, y, _, colour = layout.framing(self.clip, self.edl, self.source, (1920, 1080))['bubble']
        self.assertLess(x, 200)
        self.assertLess(y, 200)
        self.assertIsNone(colour)
        self.assertNotIn('[ring]', layout.clip_filter(self.clip, self.edl, self.source, (1920, 1080), 30))

    def test_filter_masks_the_face_into_a_circle(self):
        graph = layout.clip_filter(self.clip, self.edl, self.source, (1920, 1080), 30)
        self.assertIn('alphamerge', graph)
        self.assertIn('hypot', graph)
        self.assertTrue(graph.endswith('[v]'))

    def test_full_screen_bubble_zooms_in_until_the_webcam_is_out(self):
        self.edl['camera'] = {'a': [0.034, 0.655, 0.304, 0.305]}   # a big webcam, bottom-left
        frame = layout.framing(self.clip, self.edl, self.source, (1920, 1080))
        camera = layout.region_px(self.edl['camera']['a'], 1920, 1080)
        self.assertIsNotNone(frame['bubble_zoom'])
        self.assertLess(frame['bubble_zoom'], 2.0)
        self.assertLessEqual(layout.visible_share(frame['main'], camera), layout.CAM_HIDDEN)

    def test_screen_crop_leaves_the_webcam_out_when_it_can(self):
        camera = (1500, 780, 380, 280)
        rect = (800, 450, 1100, 600)   # (w, h, x, y): a zoomed crop over the webcam
        moved, changed = layout.exclude_camera(rect, (0, 0, 1920, 1080), camera)
        self.assertTrue(changed)
        self.assertLessEqual(layout.visible_share(moved, camera), layout.CAM_HIDDEN)


class PlateSoundTests(unittest.TestCase):
    def setUp(self):
        self.project = project({'a': evenly('one two three four five six', start=10.0)})
        self.edl = base_edl(segments=[{'src': 'a', 'start': 10.0, 'end': 12.0}])
        self.timeline = edls.build_timeline(self.edl, self.project)

    def plate_events(self, **overlay):
        self.edl['overlays'] = [{'type': 'plate', 'template': 'stat', 'src': 'a', 'at': 10.0, **overlay}]
        with mock.patch.object(audio, 'sfx_file', return_value=Path('x.wav')):
            return audio.sfx_events(self.edl, self.timeline)

    def test_plate_makes_its_template_sound_quietly(self):
        self.assertEqual(self.plate_events(), [(0.05, 'pop', plates.SOUND_DB)])

    def test_sound_can_be_swapped_moved_or_silenced(self):
        self.assertEqual(self.plate_events(sfx='ding', sfx_at=0.3), [(0.3, 'ding', plates.SOUND_DB)])
        self.assertEqual(self.plate_events(sfx='none'), [])

    def test_no_sound_when_plates_are_off(self):
        self.edl['features'] = {'plates': False}
        self.assertEqual(self.plate_events(), [])


class CaptureTests(unittest.TestCase):
    def test_only_web_urls(self):
        with self.assertRaises(media.FFmpegError):
            plates.capture('file:///C:/secret.txt', Path(tempfile.mkdtemp()) / 'x')

    def test_runs_locally_without_ai_captioning_and_removes_agent_files(self):
        out = Path(tempfile.mkdtemp()) / 'site'

        def fake_run(args, log=None, cwd=None):
            (out / 'screenshots').mkdir(parents=True)
            (out / 'screenshots' / 'full-page.png').write_bytes(b'png')
            (out / 'CLAUDE.md').write_text('instructions', encoding='utf-8')
            fake_run.args = args
            return '{}'

        with mock.patch.object(plates, 'npx', return_value='npx'), mock.patch.object(media, 'run', side_effect=fake_run):
            result = plates.capture('https://example.com', out)
        self.assertIn('--skip-vision', fake_run.args)
        self.assertFalse((out / 'CLAUDE.md').exists())
        self.assertEqual(len(result['screenshots']), 1)


if __name__ == '__main__':
    unittest.main()
