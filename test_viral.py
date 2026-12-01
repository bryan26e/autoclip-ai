"""Viral automatic export: peak start, yellow subtitles, 1080p, loudnorm."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import wave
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

from engine import OUT
from smart import peak_start
from worker import process

FLASH = "gte(t,2)*lt(mod(t,2),0.12)"


def make_tone_source(tmp):
    """20 s source: continuous 880 Hz tone + white flash every 2 s."""
    video = Path(tmp) / 'tone-video.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                    f"color=c=black:s=320x180:r=30:d=20,"
                    f"drawbox=x=0:y=0:w=320:h=180:color=white:t=fill:enable='{FLASH}'",
                    '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-g', '150',
                    '-pix_fmt', 'yuv420p', str(video)], check=True)
    wav = Path(tmp) / 'tone.wav'
    sr = 48000
    t = np.arange(int(20 * sr)) / sr
    sig = 0.2 * np.sin(2 * np.pi * 880 * t)
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((sig * 32767).astype(np.int16).tobytes())
    out = Path(tmp) / 'tone.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-i', str(wav),
                    '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac',
                    '-ar', '48000', '-shortest', str(out)], check=True)
    return out


def integrated_loudness(path):
    p = subprocess.run(['ffmpeg', '-v', 'info', '-i', str(path), '-vn',
                        '-af', 'loudnorm=print_format=json', '-f', 'null', '-'],
                       capture_output=True, text=True)
    # input_i is the measured loudness of the file itself; output_i
    # would be the measuring pass's own normalization to -24 LUFS.
    m = re.search(r'\{.*\}', p.stderr, re.S)
    return float(json.loads(m.group(0))['input_i'])


def band_mean(path, t, y0=40, y1=80):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', str(path),
                        '-frames:v', '1', '-vf',
                        'scale=320:320:force_original_aspect_ratio=decrease,pad=320:320:(ow-iw)/2:(oh-ih)/2,format=gray',
                        '-f', 'rawvideo', '-pix_fmt', 'gray', 'pipe:1'],
                       capture_output=True)
    frame = np.frombuffer(p.stdout, dtype=np.uint8).reshape(320, 320).astype(float)
    return float(frame[y0:y1].mean())


class ViralTests(unittest.TestCase):
    def test_peak_start_moves_to_peak(self):
        audio = [10] * 8 + [90] + [10] * 21
        ns = peak_start(dict(start=0, end=30), ([0] * 30, audio, 1))
        self.assertAlmostEqual(ns, 7.5)

    def test_peak_start_unchanged_when_peak_at_start(self):
        audio = [90] + [10] * 19
        self.assertEqual(peak_start(dict(start=0, end=20), ([0] * 20, audio, 1)), 0)

    def test_peak_start_unchanged_when_too_short_left(self):
        audio = [10] * 18 + [90] + [10]
        self.assertEqual(peak_start(dict(start=0, end=20), ([0] * 20, audio, 1)), 0)

    def test_subtitles_default_yellow_large_word_by_word(self):
        # Subtitles stay, but redesigned: yellow, bigger (140%), still
        # word by word. At 1080 wide the font is round(1080*0.092*1.4).
        from engine import ass_file
        segs = [dict(start=10.0, end=14.0, text='Hola mundo increíble',
                     words=[dict(start=10.0, end=10.5, text='Hola'),
                            dict(start=10.5, end=11.0, text='mundo'),
                            dict(start=11.0, end=11.5, text='increíble')])]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'captions.ass'
            ass_file(segs, dict(start=10.0, end=14.0), path, 1080, 1920)
            text = path.read_text(encoding='utf-8-sig')
            style = [l for l in text.splitlines() if l.startswith('Style:')][0]
            self.assertIn(',Arial,139,&H0000FFFF,', style)
            dialogue = [l for l in text.splitlines() if l.startswith('Dialogue:')]
            self.assertEqual(len(dialogue), 3)

    def test_viral_export(self):
        # One export covers the three export checks: 1080p even with
        # the old fast/economic settings, audio at -14 LUFS, and no
        # burned-in hook text anywhere (the top band stays black).
        with tempfile.TemporaryDirectory() as tmp:
            src = make_tone_source(tmp)
            before = set(OUT.iterdir()) if OUT.exists() else set()
            cfg = dict(lo=20, hi=20, threshold=65, limit=1, subs=False,
                       crop=True, profiles=['Facebook Reels'], size='base',
                       live_fast=True, performance='Económico', smart=True,
                       published=True, source_label='Test',
                       titles_from_audio=False, trim_silence=False,
                       audio_delay_ms=0)
            try:
                n = process(str(src), cfg, None, {}, lambda *a: None)
            finally:
                jobs = [p for p in OUT.iterdir() if p not in before] if OUT.exists() else []
            self.assertEqual(n, 1)
            clips = [p for job in jobs for p in job.glob('*.mp4')]
            self.assertEqual(len(clips), 1)
            clip = clips[0]
            dims = subprocess.run(
                ['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                 '-show_entries', 'stream=width,height', '-of', 'csv=p=0',
                 str(clip)], capture_output=True, text=True, check=True
            ).stdout.strip()
            self.assertEqual(dims, '1080,1920')
            loudness = integrated_loudness(clip)
            self.assertGreaterEqual(loudness, -16)
            self.assertLessEqual(loudness, -12)
            # No hook text: the top band stays black in the first
            # seconds and later on.
            self.assertLess(band_mean(clip, 1), 2)
            self.assertLess(band_mean(clip, 5), 2)
            for job in jobs:
                shutil.rmtree(job, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
