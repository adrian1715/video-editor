"""Lists that build up item by item, and pops with emojis."""
import unittest

from studio import captions, cards, edl as edls
from tests.helpers import evenly, project


class OverlayTests(unittest.TestCase):
    def setUp(self):
        self.project = project({'a': evenly('likes modes matches and that is it', start=10.0)})
        self.edl = edls.deep_merge(edls.style()['defaults']['long'], {
            'id': 'test', 'aspect': '16:9', 'kind': 'long', 'segments': [{'src': 'a', 'start': 10.0, 'end': 12.4}]})
        self.timeline = edls.build_timeline(self.edl, self.project)

    def test_list_items_appear_one_by_one_and_leave_together(self):
        overlay = {'type': 'list', 'title': 'Features', 'src': 'a', 'at': 10.0, 'duration': 2.0,
                   'items': [{'text': 'Likes', 'at': 10.0}, {'text': 'Modes', 'at': 10.35}]}
        events = captions.overlay_events({'overlays': [overlay]}, self.timeline)
        self.assertEqual(len(events), 3)
        starts = [e.split(',')[1] for e in events]
        self.assertEqual(starts, ['0:00:00.00', '0:00:00.00', '0:00:00.35'])
        self.assertEqual(len({e.split(',')[2] for e in events}), 1)
        self.assertIn('MODES', events[2])

    def test_list_without_items_is_an_error(self):
        self.edl['overlays'] = [{'type': 'list', 'src': 'a', 'at': 10.0}]
        errors, _ = edls.validate(self.edl, self.project)
        self.assertTrue(any('list' in e for e in errors))

    def test_emoji_pop_is_left_to_the_renderer(self):
        overlay = {'type': 'pop', 'text': 'We need *Apple* \U0001F64F', 'src': 'a', 'at': 10.0}
        self.assertTrue(cards.has_emoji(overlay['text']))
        self.assertFalse(cards.has_emoji('We need *Apple*'))
        self.assertEqual(captions.overlay_events({'overlays': [overlay]}, self.timeline), [])
        chunks = cards.runs(overlay['text'], edls.style()['brand'])
        self.assertEqual(chunks[-1], ('\U0001F64F', None))


if __name__ == '__main__':
    unittest.main()
