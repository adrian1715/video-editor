import unittest

from studio import analyze
from tests.helpers import evenly, project, words


class TakesTests(unittest.TestCase):
    def test_pause_starts_new_phrase(self):
        ws = evenly('first phrase here') + evenly('second phrase', start=5.0)
        groups = analyze.phrases(ws)
        self.assertEqual(groups, [(0, 2), (3, 4)])

    def test_takes_mark_fillers_restarts_and_pauses(self):
        ws = words([('So', 0.0, 0.2), ('um', 0.3, 0.6), ('I', 0.7, 0.8), ('I', 0.85, 0.95), ('think.', 1.0, 1.4),
                    ('Then', 4.0, 4.3), ('more.', 4.35, 4.8)])
        p = project({'a': ws}, duration=10.0)
        text = '\n'.join(analyze.source_takes(p, 'a'))
        self.assertIn('~um~', text)
        self.assertIn('⟲I', text)
        self.assertIn('(pause 2.6s)', text)
        self.assertIn('[   0.00-   1.40]', text)
        self.assertIn('(pause 5.2s to end)', text)


if __name__ == '__main__':
    unittest.main()
