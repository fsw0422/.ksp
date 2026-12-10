"""Tests of how the map's page slows a clip down: it rewrites the delay of each frame in the GIF's own bytes, and
leaves the pictures as they were. clip_speed.js runs the page's own script in Node, so these are skipped without
Node or Pillow."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

try:
    from PIL import Image, ImageSequence
except ImportError:
    Image = None

HERE = Path(__file__).parent
NODE = shutil.which('node')
COLOURS = (240, 240, 240), (40, 90, 200), (201, 240, 216), (253, 231, 200)


@unittest.skipUnless(NODE and Image, "needs Node, to run the page's script, and Pillow, to make and read GIFs")
class ClipSpeed(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def clip(self, durations, one_palette=True):
        """A GIF of one colour for each frame, which Pillow keeps apart, each lasting its milliseconds."""
        frames = [Image.new('RGB', (40, 30), COLOURS[at % len(COLOURS)]) for at in range(len(durations))]
        if one_palette:  # as flow_sheets.py saves a clip: one palette for all frames
            strip = Image.new('RGB', (len(COLOURS), 1))
            strip.putdata(COLOURS)
            palette = strip.quantize(colors=16)
            frames = [frame.quantize(palette=palette) for frame in frames]
        path = self.folder / 'clip.gif'
        frames[0].save(path, save_all=True, append_images=frames[1:], duration=durations, loop=0)
        return path

    def slowed(self, path, rate):
        out = self.folder / 'slowed.gif'
        out.unlink(missing_ok=True)
        subprocess.run([NODE, str(HERE / 'clip_speed.js'), str(HERE.parent / 'assets'), str(path), str(rate), str(out)],
                       check=True)
        return out

    def read(self, path):
        with Image.open(path) as gif:
            return [(frame.info['duration'], frame.convert('RGB').getpixel((0, 0))) for frame in ImageSequence.Iterator(gif)]

    def test_at_half_speed_each_frame_lasts_twice_as_long_and_shows_the_same_picture(self):
        clip = self.clip([400, 100, 100, 600])

        before, after = self.read(clip), self.read(self.slowed(clip, 0.5))

        self.assertEqual([duration for duration, _ in after], [800, 200, 200, 1200])
        self.assertEqual([colour for _, colour in after], [colour for _, colour in before])

    def test_at_a_quarter_speed_each_frame_lasts_four_times_as_long(self):
        self.assertEqual([duration for duration, _ in self.read(self.slowed(self.clip([100, 300]), 0.25))], [400, 1200])

    def test_a_gif_with_a_palette_for_each_frame_slows_down_too(self):
        clip = self.clip([100, 200, 300], one_palette=False)

        self.assertEqual([duration for duration, _ in self.read(self.slowed(clip, 0.5))], [200, 400, 600])

    def test_a_still_picture_is_left_as_it_is(self):
        still = self.folder / 'still.png'
        Image.new('RGB', (40, 30), COLOURS[1]).save(still)

        self.assertFalse(self.slowed(still, 0.5).exists())


if __name__ == '__main__':
    unittest.main()
