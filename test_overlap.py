"""Live-interval overlap regression tests.

A moment starting near the end of one capture interval could never
form a full clip there (`events()` only generates windows starting at
most `lo` seconds before the end), so it was lost. The monitor now
carries the last `lo` seconds of the previous interval into the next
one (`overlap_tail`) and skips picks that mostly repeat a clip already
exported (`spans`).

The synthetic source is a white flash + 880 Hz tone only during wall
seconds 28-42, i.e. straddling the 30 s interval boundary.
"""
import datetime
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import wave
from pathlib import Path

import numpy as np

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

from engine import OUT
from worker import overlap_tail, process

BASE = datetime.datetime(2026, 12, 1, 0, 0, 0)


def make_burst_intervals(tmp, suffix):
    """Two 30 s .mkv intervals, activity only during wall 28-42 s."""
    video = Path(tmp) / f'ov-video.{suffix}'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                    "color=c=black:s=320x180:r=30:d=60,"
                    "drawbox=x=0:y=0:w=320:h=180:color=white:t=fill:enable='between(t,28,42)'",
                    '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-g', '150',
                    '-pix_fmt', 'yuv420p', str(video)], check=True)
    wav = Path(tmp) / 'ov-audio.wav'
    sr = 48000
    n = 60 * sr
    t = np.arange(n) / sr
    sig = np.zeros(n)
    m = (t >= 28) & (t < 42)
    sig[m] = 0.7 * np.sin(2 * np.pi * 880 * t[m])
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((sig * 32767).astype(np.int16).tobytes())
    master = Path(tmp) / f'ov-master.{suffix}'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-i', str(wav),
                    '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac',
                    '-ar', '48000', '-shortest', str(master)], check=True)
    first = Path(tmp) / f'ov-int1.{suffix}'
    second = Path(tmp) / f'ov-int2.{suffix}'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '0', '-i', str(master),
                    '-t', '30', '-c', 'copy', str(first)], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '30', '-i', str(master),
                    '-t', '30', '-c', 'copy', str(second)], check=True)
    return master, first, second


def duration(path):
    return float(subprocess.check_output(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
         '-of', 'default=noprint_wrappers=1:nokey=1', str(path)]).decode().strip())


def live_cfg(captured_at):
    return dict(lo=15, hi=15, threshold=65, limit=1, subs=False, crop=True,
                profiles=['Facebook Reels'], size='base', live_fast=False,
                performance='Inteligente', smart=True, published=False,
                source_label='Test', captured_at=captured_at)


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg required')
class OverlapTests(unittest.TestCase):
    def test_overlap_tail_builds_combined_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, first, second = make_burst_intervals(tmp, 'mkv')
            res = overlap_tail(str(first), str(second), 15, Path(tmp))
            self.assertIsNotNone(res)
            combined, offset = res
            self.assertAlmostEqual(offset, 15, delta=1.0)
            self.assertAlmostEqual(duration(combined), duration(second) + offset, delta=1.0)

    def test_overlap_tail_rejects_timestamp_mismatch(self):
        # .mp4 intervals use different time bases than the .mkv tail,
        # which used to stretch the combined timestamps wildly; the
        # helper must refuse the file instead of passing it on.
        with tempfile.TemporaryDirectory() as tmp:
            _, first, second = make_burst_intervals(tmp, 'mp4')
            self.assertIsNone(overlap_tail(str(first), str(second), 15, Path(tmp)))

    def test_process_skips_duplicate_spans(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, first, second = make_burst_intervals(tmp, 'mkv')
            res = overlap_tail(str(first), str(second), 15, Path(tmp))
            self.assertIsNotNone(res)
            combined, offset = res
            work_start = BASE + datetime.timedelta(seconds=30) - datetime.timedelta(seconds=offset)
            before = set(OUT.iterdir()) if OUT.exists() else set()
            spans = []
            try:
                n1 = process(str(combined), live_cfg(work_start.isoformat()), None, {}, lambda *a: None, spans=spans)
                n2 = process(str(combined), live_cfg(work_start.isoformat()), None, {}, lambda *a: None, spans=spans)
            finally:
                Path(combined).unlink(missing_ok=True)
                for job in (set(OUT.iterdir()) - before) if OUT.exists() else []:
                    shutil.rmtree(job, ignore_errors=True)
            self.assertEqual(n1, 1)
            self.assertEqual(len(spans), 1)
            self.assertEqual(n2, 0, 'same file, same time must not export the same moment twice')

    def test_boundary_moment_recovered_via_tail(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, first, second = make_burst_intervals(tmp, 'mkv')
            before = set(OUT.iterdir()) if OUT.exists() else set()
            spans = []
            try:
                n1 = process(str(first), live_cfg(BASE.isoformat()), None, {}, lambda *a: None, spans=spans)
                self.assertEqual(n1, 0, 'first interval alone must miss the straddling moment')
                res = overlap_tail(str(first), str(second), 15, Path(tmp))
                self.assertIsNotNone(res)
                combined, offset = res
                work_start = BASE + datetime.timedelta(seconds=30) - datetime.timedelta(seconds=offset)
                n2 = process(str(combined), live_cfg(work_start.isoformat()), None, {}, lambda *a: None, spans=spans)
                self.assertEqual(n2, 1, 'combined file must recover the moment')
                self.assertEqual(len(spans), 1)
                # The exported span must sit around the real burst (wall 28-42).
                self.assertLess(spans[0][0], (BASE + datetime.timedelta(seconds=35)).timestamp())
                self.assertGreater(spans[0][1], (BASE + datetime.timedelta(seconds=28)).timestamp())
                n3 = process(str(second), live_cfg((BASE + datetime.timedelta(seconds=30)).isoformat()),
                             None, {}, lambda *a: None, spans=spans)
                self.assertEqual(n3, 0, 'second interval must not re-export the same moment')
            finally:
                if 'combined' in locals() and combined:
                    Path(combined).unlink(missing_ok=True)
                for job in (set(OUT.iterdir()) - before) if OUT.exists() else []:
                    shutil.rmtree(job, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
