"""Smart thumbnails: pick the frame with content, not second 1."""
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

import numpy as np

# Stub optional runtime deps so these tests run without the full app env.
if 'faster_whisper' not in sys.modules:
    try:
        import faster_whisper  # noqa: F401
    except ModuleNotFoundError:
        _fw = types.ModuleType('faster_whisper')
        _fw.WhisperModel = object
        sys.modules['faster_whisper'] = _fw
if 'psutil' not in sys.modules:
    try:
        import psutil  # noqa: F401
    except ModuleNotFoundError:
        _psutil = types.ModuleType('psutil')
        _psutil.cpu_percent = lambda *a, **k: 0.0
        _psutil.virtual_memory = lambda: types.SimpleNamespace(percent=0, available=8 * 1024 ** 3)
        sys.modules['psutil'] = _psutil

from studio import best_frame_time, thumbnail


def make_video(tmp, segments, name='clip'):
    """10 fps RGB video from (seconds, kind) segments: black/noise/white."""
    rng = np.random.default_rng(7)
    raw = b''
    for secs, kind in segments:
        for _ in range(int(secs * 10)):
            if kind == 'black':
                frame = np.zeros((180, 320, 3), dtype=np.uint8)
            elif kind == 'white':
                frame = np.full((180, 320, 3), 255, dtype=np.uint8)
            else:
                frame = rng.integers(0, 256, (180, 320, 3), dtype=np.uint8)
            raw += frame.tobytes()
    out = Path(tmp) / f'{name}.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo',
                    '-pix_fmt', 'rgb24', '-s', '320x180', '-r', '10',
                    '-i', 'pipe:0', '-c:v', 'libx264', '-preset', 'veryfast',
                    '-pix_fmt', 'yuv420p', str(out)], input=raw, check=True)
    return out


class ThumbnailTests(unittest.TestCase):
    def test_picks_detailed_frame_not_black_leader(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = make_video(tmp, [(3, 'black'), (4, 'noise'), (3, 'black')])
            t = best_frame_time(clip)
            self.assertIsNotNone(t)
            self.assertGreaterEqual(t, 3.0)
            self.assertLess(t, 7.0)

    def test_rejects_white_flash(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = make_video(tmp, [(3, 'black'), (1, 'white'),
                                    (3, 'noise'), (3, 'black')])
            t = best_frame_time(clip)
            self.assertIsNotNone(t)
            self.assertGreaterEqual(t, 4.0)
            self.assertLess(t, 7.0)

    def test_all_black_falls_back_to_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = make_video(tmp, [(5, 'black')])
            self.assertEqual(best_frame_time(clip), 0.0)

    def test_range_returns_absolute_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = make_video(tmp, [(3, 'black'), (4, 'noise'), (3, 'black')])
            t = best_frame_time(clip, start=3, end=7)
            self.assertIsNotNone(t)
            self.assertGreaterEqual(t, 3.0)
            self.assertLess(t, 7.0)
            # All-black range: falls back to the range start.
            self.assertEqual(best_frame_time(clip, start=0, end=3), 0.0)

    def test_missing_file_returns_none(self):
        self.assertIsNone(best_frame_time(Path('/nonexistent/clip.mp4')))

    def test_thumbnail_is_the_picked_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = make_video(tmp, [(3, 'black'), (4, 'noise'), (3, 'black')])
            jpg = thumbnail(clip)
            self.assertIsNotNone(jpg)
            self.assertTrue(jpg.is_file())
            # 320x320, and far bigger than a black frame's JPG: the
            # thumbnail really shows the detailed segment, not second 1.
            dims = subprocess.run(
                ['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                 '-show_entries', 'stream=width,height',
                 '-of', 'csv=p=0', str(jpg)],
                capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(dims, '320,320')
            self.assertGreater(jpg.stat().st_size, 5000)
            # Cached: a second call returns the same file.
            self.assertEqual(thumbnail(clip), jpg)


if __name__ == '__main__':
    unittest.main()
