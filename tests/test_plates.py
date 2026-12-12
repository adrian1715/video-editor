"""Motion plates: template filling, validation, caching and how the renderer feeds them to FFmpeg."""
import unittest
from pathlib import Path
from unittest import mock

from studio import edl as edls, plates, render
from tests.helpers import evenly, project

BRAND = edls.style()['brand']


class FillTests(unittest.TestCase):
    def test_text_is_escaped_and_starred_word_is_voice_blue(self):
        self.assertEqual(plates.text_value('Ship <it> *now*'),
                         'Ship &lt;it&gt; <span class="voice">now</span>')

    def test_missing_value_names_the_key(self):
        with self.assertRaises(KeyError) as caught:
            plates.fill('{{a}} {{ b }}', {'a': 1})
        self.assertIn('b', str(caught.exception))

    def test_defaults_come_from_the_comment(self):
        description, defaults = plates.meta('<!-- plate: A card. params: x. defaults: {"side": "right"} -->')
        self.assertEqual(description, 'A card. params: x.')
        self.assertEqual(defaults, {'side': 'right'})

    def test_every_template_fills_with_its_defaults_and_sample_params(self):
        found = plates.templates()
        self.assertTrue({'lower-third', 'stat', 'screenshot', 'title', 'statement', 'part', 'quote', 'versus',
                         'counter', 'ledger', 'cycle', 'receipt'} <= set(found))
        image = next((Path(__file__).parent.parent / 'assets').rglob('*.png'), None) or Path(__file__)
        for name, info in found.items():
            params = {key: 'Sample' for key in info['params'] if key not in info['defaults']}
            if 'image' in params:
                params['image'] = str(image)
            if 'value' in params:
                params['value'] = '42'
            overlay = {'type': 'plate', 'template': name, 'params': params}
            text, _, _ = plates.prepare(overlay, (1920, 1080), 30, BRAND, Path('.'))
            self.assertNotIn('{{', text, name)
            self.assertIn('data-duration="4"', text, name)
            self.assertTrue(text.lstrip().lower().startswith('<!doctype html>'), f'{name}: comment before doctype')


class BeatTests(unittest.TestCase):
    def test_no_beats_leaves_the_overlay_alone(self):
        overlay = {'type': 'plate', 'template': 'counter', 'params': {'steps': 'a | b'}}
        self.assertIs(plates.timed(overlay, 5.0, float), overlay)

    def test_beats_become_seconds_after_the_plate_starts(self):
        overlay = {'type': 'plate', 'template': 'counter', 'params': {'steps': 'a | b'}, 'beats': [100.0, 101.5]}
        timed = plates.timed(overlay, 20.0, lambda t: t - 79.0)   # source 100 plays at output 21
        self.assertEqual(timed['params']['beats'], '1.00,2.50')
        self.assertEqual(timed['params']['steps'], 'a | b')
        self.assertNotIn('beats', overlay['params'])   # the EDL's overlay is not changed

    def test_a_beat_before_the_start_clamps_to_zero(self):
        overlay = {'type': 'plate', 'template': 'ledger', 'params': {'items': 'a'}, 'beats': [3.0]}
        self.assertEqual(plates.timed(overlay, 5.0, float)['params']['beats'], '0.00')

    def test_beats_reach_the_filled_template(self):
        overlay = plates.timed({'type': 'plate', 'template': 'counter', 'params': {'steps': '1 day | 1 week'},
                                'beats': [1.0, 2.0]}, 0.5, float)
        text, _, _ = plates.prepare(overlay, (1920, 1080), 30, BRAND, Path('.'))
        self.assertIn('"0.50,1.50"', text)


class CacheTests(unittest.TestCase):
    def overlay(self, name='Adrian'):
        return {'type': 'plate', 'template': 'lower-third', 'params': {'name': name, 'role': 'Builder'}}

    def test_same_plate_same_key(self):
        a = plates.prepare(self.overlay(), (1920, 1080), 30, BRAND, Path('.'))[2]
        b = plates.prepare(self.overlay(), (1920, 1080), 30, BRAND, Path('.'))[2]
        self.assertEqual(a, b)

    def test_text_size_and_fps_change_the_key(self):
        base = plates.prepare(self.overlay(), (1920, 1080), 30, BRAND, Path('.'))[2]
        self.assertNotEqual(base, plates.prepare(self.overlay('Lobato'), (1920, 1080), 30, BRAND, Path('.'))[2])
        self.assertNotEqual(base, plates.prepare(self.overlay(), (1080, 1920), 30, BRAND, Path('.'))[2])
        self.assertNotEqual(base, plates.prepare(self.overlay(), (1920, 1080), 60, BRAND, Path('.'))[2])


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.project = project({'a': evenly('one two three four', start=10.0)})
        self.edl = edls.deep_merge(edls.style()['defaults']['long'], {
            'id': 'test', 'aspect': '16:9', 'kind': 'long', 'segments': [{'src': 'a', 'start': 10.0, 'end': 11.4}]})

    def errors(self, overlay):
        self.edl['overlays'] = [{'src': 'a', 'at': 10.0, **overlay}]
        with mock.patch.object(plates, 'npx', return_value='npx'):
            return edls.validate(self.edl, self.project)[0]

    def test_good_plate_passes(self):
        self.assertEqual(self.errors({'type': 'plate', 'template': 'lower-third', 'params': {'name': 'Adrian'}}), [])

    def test_needs_template_or_file(self):
        self.assertTrue(any('template' in e for e in self.errors({'type': 'plate'})))

    def test_unknown_template_lists_the_real_ones(self):
        errors = self.errors({'type': 'plate', 'template': 'nope'})
        self.assertTrue(any('lower-third' in e for e in errors))

    def test_missing_param_is_named(self):
        errors = self.errors({'type': 'plate', 'template': 'stat', 'params': {'value': '10'}})
        self.assertTrue(any('label' in e for e in errors))

    def test_missing_image_is_an_error(self):
        errors = self.errors({'type': 'plate', 'template': 'screenshot', 'params': {'image': 'missing.png'}})
        self.assertTrue(any('image file not found' in e for e in errors))

    def test_beats_must_be_times_in_order(self):
        base = {'type': 'plate', 'template': 'counter', 'params': {'steps': 'a | b'}}
        self.assertEqual(self.errors({**base, 'beats': [10.0, 10.5]}), [])
        self.assertTrue(any('list of times' in e for e in self.errors({**base, 'beats': 'soon'})))
        self.assertTrue(any('in order' in e for e in self.errors({**base, 'beats': [11.0, 10.0]})))

    def test_without_node_it_says_so(self):
        self.edl['overlays'] = [{'type': 'plate', 'template': 'lower-third', 'params': {'name': 'A'}, 'src': 'a', 'at': 10.0}]
        with mock.patch.object(plates, 'npx', return_value=None):
            errors = edls.validate(self.edl, self.project)[0]
        self.assertTrue(any('Node.js' in e for e in errors))

    def test_custom_composition_file_relative_to_the_project(self):
        folder = Path(self.project['dir']) / 'plates'
        folder.mkdir()
        (folder / 'intro.html').write_text('<!doctype html><div data-duration="{{duration}}">{{headline}}</div>', encoding='utf-8')
        self.assertEqual(self.errors({'type': 'plate', 'file': 'plates/intro.html', 'params': {'headline': 'Hi'}}), [])


class RendererTests(unittest.TestCase):
    def setUp(self):
        self.project = project({'a': evenly('one two three four five six', start=10.0)})
        self.edl = edls.deep_merge(edls.style()['defaults']['long'], {
            'id': 'test', 'aspect': '16:9', 'kind': 'long', 'path': str(Path(self.project['dir']) / 'edits' / 'test.json'),
            'segments': [{'src': 'a', 'start': 10.0, 'end': 12.0}]})
        self.timeline = edls.build_timeline(self.edl, self.project)

    def test_plate_is_decoded_with_libvpx_and_not_faded(self):
        self.edl['overlays'] = [{'type': 'plate', 'template': 'lower-third', 'params': {'name': 'A'}, 'src': 'a', 'at': 10.0}]
        with mock.patch.object(plates, 'build', return_value=Path('plate.webm')) as build, \
                mock.patch.object(plates, 'video_codec', return_value='vp9'):
            inputs, chains = render.overlay_inputs(self.edl, self.timeline, first_index=2)
        build.assert_called_once()
        self.assertEqual(inputs[inputs.index('-i') - 2:inputs.index('-i') + 2], ['-c:v', 'libvpx-vp9', '-i', Path('plate.webm')])
        self.assertNotIn('fade=', chains[0][0])
        self.assertEqual((chains[0][2], chains[0][3]), ('0', '0'))   # full frame by default

    def test_plate_beats_follow_the_cut(self):
        # "four" is beat 2; the plate starts on "two". Beats are measured on the output clock.
        ws = evenly('one two three four five six', start=10.0)
        two, four = ws[1]['start'], ws[3]['start']
        self.edl['overlays'] = [{'type': 'plate', 'template': 'counter', 'params': {'steps': 'a | b'},
                                 'src': 'a', 'at': two, 'beats': [two, four]}]
        with mock.patch.object(plates, 'build', return_value=Path('plate.webm')) as build, \
                mock.patch.object(plates, 'video_codec', return_value='vp9'):
            render.overlay_inputs(self.edl, self.timeline, first_index=2)
        beats = build.call_args[0][0]['params']['beats'].split(',')
        start = edls.to_output(self.timeline, 'a', two)
        expected = edls.to_output(self.timeline, 'a', four) - start
        self.assertEqual(beats[0], '0.00')
        self.assertAlmostEqual(float(beats[1]), expected, places=2)

    def test_webm_video_overlay_keeps_its_alpha(self):
        self.edl['overlays'] = [{'type': 'video', 'file': 'broll.webm', 'src': 'a', 'at': 10.0}]
        for codec, decoder in (('vp9', 'libvpx-vp9'), ('vp8', 'libvpx')):
            with mock.patch.object(plates, 'video_codec', return_value=codec):
                inputs, _ = render.overlay_inputs(self.edl, self.timeline, first_index=2)
            self.assertEqual(inputs[inputs.index('-i') - 2:inputs.index('-i')], ['-c:v', decoder])

    def test_av1_webm_keeps_the_default_decoder(self):
        self.edl['overlays'] = [{'type': 'video', 'file': 'broll.webm', 'src': 'a', 'at': 10.0}]
        with mock.patch.object(plates, 'video_codec', return_value='av1'):
            inputs, _ = render.overlay_inputs(self.edl, self.timeline, first_index=2)
        self.assertNotIn('-c:v', inputs[:inputs.index('-i')])

    def test_sped_up_video_reads_more_footage_and_retimes_it(self):
        self.edl['overlays'] = [{'type': 'video', 'file': 'desk.mp4', 'src': 'a', 'at': 10.0, 'duration': 2.0,
                                 'from': 600.0, 'speed': 30, 'position': 'full'}]
        inputs, chains = render.overlay_inputs(self.edl, self.timeline, first_index=2)
        read = float(inputs[inputs.index('-t') + 1])
        self.assertAlmostEqual(read, 30 * (chains[0][5] - chains[0][4]), places=2)
        self.assertIn('setpts=(PTS-STARTPTS)/30,', chains[0][0])

    def test_normal_speed_video_is_not_retimed(self):
        self.edl['overlays'] = [{'type': 'video', 'file': 'desk.mp4', 'src': 'a', 'at': 10.0, 'duration': 2.0}]
        _, chains = render.overlay_inputs(self.edl, self.timeline, first_index=2)
        self.assertNotIn('/1,', chains[0][0])
        self.assertEqual(chains[0][0].count('setpts'), 1)

    def test_speed_is_validated(self):
        self.edl['overlays'] = [{'type': 'video', 'file': __file__, 'src': 'a', 'at': 10.0, 'speed': 500}]
        self.assertTrue(any('speed' in e for e in edls.validate(self.edl, self.project)[0]))
        self.edl['overlays'] = [{'type': 'pop', 'text': 'x', 'src': 'a', 'at': 10.0, 'speed': 2}]
        self.assertTrue(any('only for video' in e for e in edls.validate(self.edl, self.project)[0]))

    def test_mp4_video_overlay_uses_the_default_decoder(self):
        self.edl['overlays'] = [{'type': 'video', 'file': 'broll.mp4', 'src': 'a', 'at': 10.0}]
        inputs, _ = render.overlay_inputs(self.edl, self.timeline, first_index=2)
        self.assertNotIn('libvpx-vp9', inputs)


if __name__ == '__main__':
    unittest.main()
