"""The speech track must stay exactly as long as the video, however many cuts there are."""
import unittest

from studio import render


class FitAudioTests(unittest.TestCase):
    def test_short_audio_is_padded_and_long_audio_trimmed(self):
        size = 48000 * render.SAMPLE_BYTES
        self.assertEqual(len(render.fit_audio(bytes(size - 4000), 0.0, 1.0)), size)
        self.assertEqual(len(render.fit_audio(bytes(size + 4000), 0.0, 1.0)), size)

    def test_hundreds_of_cuts_add_up_to_no_drift(self):
        out, total = 0.0, 0
        for _ in range(300):
            duration = round(35 / 30, 4)     # timeline values are rounded to 4 decimals
            total += len(render.fit_audio(b'', out, out + duration))
            out = round(out + duration, 4)
        self.assertLessEqual(abs(total / render.SAMPLE_BYTES / 48000 - out), 0.001)


if __name__ == '__main__':
    unittest.main()
