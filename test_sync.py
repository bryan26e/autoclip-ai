"""Audio/video sync regression tests.

Reproduces the reported bug: a source whose audio track starts late
(separate DASH/HLS tracks often do) used to produce clips with the
same offset baked in — about +0.8 s in the synthetic case — because
capture tolerated up to 1.5 s and the export cut both tracks by PTS
without correcting it.

The synthetic source is a white flash + 880 Hz burst every 2 s, so the
offset can be measured from the content itself, not just from container
start times (an exported clip can carry the offset inside its samples
while both start times look fine).
"""
import hashlib
import json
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

from engine import (OUT, audio_correction_filter, av_offset, delay_filter,
                    measure_clip_offset, normalize_sync, validate_capture)
from worker import process

FLASH = "gte(t,2)*lt(mod(t,2),0.12)"
DURATION = 20


def make_source(tmp, name, audio_delay=0.0, video_delay=0.0):
    """Flash/beep source; delays simulate a capture with misaligned tracks."""
    video = Path(tmp) / f'{name}-video.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                    f"color=c=black:s=320x180:r=30:d={DURATION},"
                    f"drawbox=x=0:y=0:w=320:h=180:color=white:t=fill:enable='{FLASH}'",
                    '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-g', '150',
                    '-pix_fmt', 'yuv420p', str(video)], check=True)
    wav = Path(tmp) / f'{name}-bursts.wav'
    sr = 48000
    n = int(DURATION * sr)
    t = np.arange(n) / sr
    sig = np.zeros(n)
    for k in range(9):
        c = 2 + 2 * k + 0.06
        m = (t >= c - 0.06) & (t < c + 0.06)
        sig[m] = 0.7 * np.sin(2 * np.pi * 880 * t[m])
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((sig * 32767).astype(np.int16).tobytes())
    out = Path(tmp) / f'{name}.mp4'
    args = ['ffmpeg', '-v', 'error', '-y']
    if video_delay:
        args += ['-itsoffset', str(video_delay)]
    args += ['-i', str(video)]
    if audio_delay:
        args += ['-itsoffset', str(audio_delay)]
    args += ['-i', str(wav), '-map', '0:v:0', '-map', '1:a:0',
             '-c:v', 'copy', '-c:a', 'aac', '-ar', '48000',
             '-shortest', str(out)]
    subprocess.run(args, check=True)
    return out


def make_quiet_edges_source(tmp):
    """30 s source: flashes/bursts only between 7 s and 24 s."""
    video = Path(tmp) / 'edges-video.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                    'color=c=black:s=320x180:r=30:d=30,'
                    "drawbox=x=0:y=0:w=320:h=180:color=white:t=fill:enable='gte(t,7)*lt(t,24)*lt(mod(t-7,2),0.12)'",
                    '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-g', '150',
                    '-pix_fmt', 'yuv420p', str(video)], check=True)
    wav = Path(tmp) / 'edges-bursts.wav'
    sr = 48000
    n = int(30 * sr)
    t = np.arange(n) / sr
    sig = np.zeros(n)
    for k in range(9):
        c = 7 + 2 * k + 0.06
        m = (t >= c - 0.06) & (t < c + 0.06)
        sig[m] = 0.7 * np.sin(2 * np.pi * 880 * t[m])
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((sig * 32767).astype(np.int16).tobytes())
    out = Path(tmp) / 'edges.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-i', str(wav),
                    '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac',
                    '-ar', '48000', '-shortest', str(out)], check=True)
    return out


def make_drifted_source(tmp, name, shift):
    """Source whose offset is baked into the samples, not the container.

    The beeps are shifted inside the wav itself, so the container
    start times look fine (av_offset ~ 0) while the content is off by
    `shift` seconds — the live-drift case. Positive shift = audio late.
    """
    video = Path(tmp) / f'{name}-video.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                    f"color=c=black:s=320x180:r=30:d={DURATION},"
                    f"drawbox=x=0:y=0:w=320:h=180:color=white:t=fill:enable='{FLASH}'",
                    '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-g', '150',
                    '-pix_fmt', 'yuv420p', str(video)], check=True)
    wav = Path(tmp) / f'{name}-bursts.wav'
    sr = 48000
    n = int(DURATION * sr)
    t = np.arange(n) / sr
    sig = np.zeros(n)
    for k in range(9):
        c = 2 + 2 * k + 0.06 + shift
        m = (t >= c - 0.06) & (t < c + 0.06)
        sig[m] = 0.7 * np.sin(2 * np.pi * 880 * t[m])
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((sig * 32767).astype(np.int16).tobytes())
    out = Path(tmp) / f'{name}.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-i', str(wav),
                    '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac',
                    '-ar', '48000', '-shortest', str(out)], check=True)
    return out


def make_silent_source(tmp, name='silent'):
    out = Path(tmp) / f'{name}.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi',
                    '-i', f'color=c=black:s=320x180:r=30:d={DURATION}',
                    '-f', 'lavfi', '-i', f'anullsrc=r=48000:cl=mono:d={DURATION}',
                    '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'libx264',
                    '-preset', 'veryfast', '-pix_fmt', 'yuv420p',
                    '-c:a', 'aac', '-shortest', str(out)], check=True)
    return out


def content_offset(path):
    """Absolute audio-minus-video offset, in seconds.

    Adds the container start-time difference to the offset measured
    from the flash/burst content, because a raw audio decode drops
    leading silence and would otherwise hide the container offset.
    """
    probe = json.loads(subprocess.check_output(
        ['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,start_time',
         '-of', 'json', str(path)]))
    start = {s['codec_type']: float(s.get('start_time', 0)) for s in probe['streams']}
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-an',
                        '-vf', 'fps=30,scale=64:36,format=gray', '-f', 'rawvideo',
                        '-pix_fmt', 'gray', 'pipe:1'], capture_output=True)
    raw = p.stdout
    n = len(raw) // (64 * 36)
    frames = np.frombuffer(raw[:n * 64 * 36], dtype=np.uint8).reshape(n, 64 * 36).mean(axis=1)
    vtimes = np.where(frames > 150)[0] / 30.0
    vcent = [float(g.mean()) for g in np.split(vtimes, np.where(np.diff(vtimes) > 0.1)[0] + 1)] if len(vtimes) else []
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-ac', '1',
                        '-ar', '48000', '-f', 's16le', 'pipe:1'], capture_output=True)
    a = np.frombuffer(p.stdout, dtype='<i2').astype(np.float32) / 32768
    win = 480
    m = len(a) // win
    rms = np.sqrt((a[:m * win].reshape(m, win) ** 2).mean(axis=1)) if m else np.array([])
    atimes = np.where(rms > 0.15)[0] * 0.01
    acent = [float(g.mean()) for g in np.split(atimes, np.where(np.diff(atimes) > 0.05)[0] + 1)] if len(atimes) else []
    if not vcent or not acent:
        raise AssertionError(f'no flash/burst found in {path}: video={vcent} audio={acent}')
    rel = float(np.mean([acent[i] - vcent[i] for i in range(min(len(vcent), len(acent)))]))
    total = (start.get('audio', 0) - start.get('video', 0)) + rel
    # The synthetic flashes/bursts repeat every 2 s. When a correction
    # trims the audio, the first burst can disappear and the index
    # pairing slips by one period (e.g. a true -0.30 s reads as +1.70 s).
    # Offsets of interest here are within +/-1 s, so wrap into that
    # range instead of trusting the raw pairing.
    return ((total + 1.0) % 2.0) - 1.0


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg required')
class SyncTests(unittest.TestCase):
    def test_av_offset_measures_container_offset(self):
        with tempfile.TemporaryDirectory() as tmp:
            clean = make_source(tmp, 'clean')
            late = make_source(tmp, 'late', audio_delay=0.8)
            early = make_source(tmp, 'early', video_delay=0.3)
            self.assertAlmostEqual(av_offset(clean), 0.0, delta=0.08)
            self.assertAlmostEqual(av_offset(late), 0.8, delta=0.05)
            self.assertAlmostEqual(av_offset(early), -0.3, delta=0.05)

    def test_audio_correction_filter(self):
        self.assertEqual(audio_correction_filter(0.0), '')
        self.assertEqual(audio_correction_filter(0.05), '')
        self.assertIn('atrim=start=0.500', audio_correction_filter(0.5))
        self.assertIn('adelay=300', audio_correction_filter(-0.3))

    def test_delay_filter(self):
        self.assertEqual(delay_filter(0), '')
        self.assertEqual(delay_filter(None), '')
        self.assertIn('adelay=350', delay_filter(350))
        self.assertIn('atrim=start=0.300', delay_filter(-300))

    def test_normalize_sync_fixes_late_audio_in_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            for suffix in ('.mp4', '.mkv'):
                src = make_source(tmp, 'late', audio_delay=0.8)
                target = Path(tmp) / f'fixed{suffix}'
                shutil.copy(src, target)
                normalize_sync(target)
                self.assertLess(abs(av_offset(target)), 0.15)
                self.assertLess(abs(content_offset(target)), 0.15)

    def test_normalize_sync_leaves_synced_file_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = make_source(tmp, 'clean')
            before = hashlib.sha256(src.read_bytes()).digest()
            normalize_sync(src)
            self.assertEqual(hashlib.sha256(src.read_bytes()).digest(), before)

    def test_normalize_sync_rejects_huge_offset(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = make_source(tmp, 'huge', audio_delay=2.0)
            with self.assertRaises(RuntimeError):
                normalize_sync(src)

    def test_validate_capture_reports_offset(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = make_source(tmp, 'late', audio_delay=0.8)
            info = validate_capture(src, DURATION)
            self.assertAlmostEqual(info['av_offset'], 0.8, delta=0.05)

    def test_process_applies_manual_audio_delay(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = make_source(tmp, 'clean')
            before = set(OUT.iterdir()) if OUT.exists() else set()
            try:
                for delay_ms, expected in ((350, 0.35), (-300, -0.30)):
                    cfg = dict(lo=10, hi=10, threshold=65, limit=1, subs=False,
                               crop=True, profiles=['Facebook Reels'], size='base',
                               live_fast=False, performance='Inteligente', smart=True,
                               published=True, source_label='Test',
                               audio_delay_ms=delay_ms)
                    n = process(str(src), cfg, None, {}, lambda *a: None)
                    self.assertEqual(n, 1)
                    jobs = [p for p in OUT.iterdir() if p not in before] if OUT.exists() else []
                    clips = [p for job in jobs for p in job.glob('*.mp4')]
                    self.assertEqual(len(clips), 1)
                    self.assertAlmostEqual(content_offset(clips[0]), expected, delta=0.1)
                    for job in jobs:
                        shutil.rmtree(job, ignore_errors=True)
                    before = set(OUT.iterdir()) if OUT.exists() else set()
            finally:
                for job in (set(OUT.iterdir()) - before) if OUT.exists() else []:
                    shutil.rmtree(job, ignore_errors=True)

    def test_process_titles_from_exported_clip_without_subtitles(self):
        # With subtitles off, the old code left generic motion titles;
        # the title must now come from what happens in the exported
        # clip (its audio/visual event), with real hashtags.
        with tempfile.TemporaryDirectory() as tmp:
            src = make_source(tmp, 'clean')
            before = set(OUT.iterdir()) if OUT.exists() else set()
            cfg = dict(lo=10, hi=10, threshold=65, limit=1, subs=False,
                       crop=True, profiles=['Facebook Reels'], size='base',
                       live_fast=False, performance='Inteligente', smart=True,
                       published=True, source_label='Test', titles_from_audio=True)
            try:
                n = process(str(src), cfg, None, {}, lambda *a: None)
            finally:
                jobs = [p for p in OUT.iterdir() if p not in before] if OUT.exists() else []
            self.assertEqual(n, 1)
            items = []
            for job in jobs:
                meta = job / 'metadata.json'
                if meta.is_file():
                    items.extend(json.loads(meta.read_text(encoding='utf-8')))
            self.assertEqual(len(items), 1)
            title, tags = items[0]['title'], items[0]['hashtags']
            self.assertNotIn(title, ('Movimiento intenso y sostenido en la escena',
                                     'La escena cobra movimiento',
                                     'Cambios de movimiento durante la escena',
                                     'Escena con poca actividad visual',
                                     'Título pendiente de análisis de voz'))
            self.assertTrue(tags)
            self.assertIn('Reacción', items[0].get('moment_event', '') + title)
            for job in jobs:
                shutil.rmtree(job, ignore_errors=True)

    def test_process_trims_silence_at_clip_edges(self):
        # The only possible 30 s window holds 5 s of silence at each
        # end; the exported clip must start on the first burst and
        # end after the last one, and stay whole when trimming is off.
        with tempfile.TemporaryDirectory() as tmp:
            src = make_quiet_edges_source(tmp)
            before = set(OUT.iterdir()) if OUT.exists() else set()
            base = dict(lo=30, hi=30, threshold=65, limit=1, subs=False,
                        crop=True, profiles=['Facebook Reels'], size='base',
                        live_fast=False, performance='Inteligente', smart=True,
                        published=True, source_label='Test',
                        titles_from_audio=False)
            try:
                n = process(str(src), dict(base, trim_silence=True), None, {},
                            lambda *a: None)
                self.assertEqual(n, 1)
                jobs = [p for p in OUT.iterdir() if p not in before] if OUT.exists() else []
                clips = [p for job in jobs for p in job.glob('*.mp4')]
                self.assertEqual(len(clips), 1)
                dur = float(subprocess.run(
                    ['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                     '-of', 'default=noprint_wrappers=1:nokey=1', str(clips[0])],
                    capture_output=True, text=True, check=True).stdout.strip())
                self.assertAlmostEqual(dur, 18.0, delta=1.5)
                meta = [job / 'metadata.json' for job in jobs
                        if (job / 'metadata.json').is_file()]
                self.assertEqual(len(meta), 1)
                item = json.loads(meta[0].read_text(encoding='utf-8'))[0]
                self.assertAlmostEqual(item['start'], 6.5, delta=0.6)
                self.assertAlmostEqual(item['end'], 24.5, delta=0.6)
                for job in jobs:
                    shutil.rmtree(job, ignore_errors=True)
                before = set(OUT.iterdir()) if OUT.exists() else set()
                n = process(str(src), dict(base, trim_silence=False), None, {},
                            lambda *a: None)
                self.assertEqual(n, 1)
                jobs = [p for p in OUT.iterdir() if p not in before] if OUT.exists() else []
                clips = [p for job in jobs for p in job.glob('*.mp4')]
                self.assertEqual(len(clips), 1)
                dur = float(subprocess.run(
                    ['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                     '-of', 'default=noprint_wrappers=1:nokey=1', str(clips[0])],
                    capture_output=True, text=True, check=True).stdout.strip())
                self.assertAlmostEqual(dur, 30.0, delta=1.5)
                for job in jobs:
                    shutil.rmtree(job, ignore_errors=True)
            finally:
                for job in (set(OUT.iterdir()) - before) if OUT.exists() else []:
                    shutil.rmtree(job, ignore_errors=True)

    def test_measure_clip_offset_finds_baked_in_delay(self):
        # The container looks fine; only the content is off. Positive
        # shift = audio late, same sign as av_offset.
        with tempfile.TemporaryDirectory() as tmp:
            for shift, expected in ((0.4, 0.4), (-0.4, -0.4), (0.0, 0.0)):
                src = make_drifted_source(tmp, f'drift-{shift}', shift)
                self.assertAlmostEqual(av_offset(src), 0.0, delta=0.08)
                off, conf = measure_clip_offset(src, 0, DURATION)
                self.assertIsNotNone(off, f'no reading for shift {shift}')
                self.assertAlmostEqual(off, expected, delta=0.15)
                self.assertGreater(conf, 0.0)

    def test_measure_clip_offset_rejects_unreliable_readings(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = make_drifted_source(tmp, 'drift', 0.4)
            self.assertEqual(measure_clip_offset(src, 0, 5), (None, 0.0))
            silent = make_silent_source(tmp)
            self.assertEqual(measure_clip_offset(silent, 0, DURATION), (None, 0.0))

    def test_process_applies_per_clip_correction(self):
        # Content offset 0.4 s, container clean: the interval correction
        # alone cannot see it, so without the per-clip measurement the
        # exported clip keeps the offset; with it, the clip comes out
        # in sync. Subtitles stay off so no Whisper model is needed.
        with tempfile.TemporaryDirectory() as tmp:
            src = make_drifted_source(tmp, 'drift', 0.4)
            self.assertAlmostEqual(content_offset(src), 0.4, delta=0.08)
            before = set(OUT.iterdir()) if OUT.exists() else set()
            base = dict(lo=10, hi=10, threshold=65, limit=1, subs=False,
                        crop=True, profiles=['Facebook Reels'], size='base',
                        live_fast=False, performance='Inteligente', smart=True,
                        published=True, source_label='Test',
                        titles_from_audio=False)
            try:
                n = process(str(src), dict(base, per_clip_sync=True), None, {},
                            lambda *a: None)
                self.assertEqual(n, 1)
                jobs = [p for p in OUT.iterdir() if p not in before] if OUT.exists() else []
                clips = [p for job in jobs for p in job.glob('*.mp4')]
                self.assertEqual(len(clips), 1)
                self.assertLess(abs(content_offset(clips[0])), 0.15)
                for job in jobs:
                    shutil.rmtree(job, ignore_errors=True)
                before = set(OUT.iterdir()) if OUT.exists() else set()
                n = process(str(src), dict(base, per_clip_sync=False), None, {},
                            lambda *a: None)
                self.assertEqual(n, 1)
                jobs = [p for p in OUT.iterdir() if p not in before] if OUT.exists() else []
                clips = [p for job in jobs for p in job.glob('*.mp4')]
                self.assertEqual(len(clips), 1)
                self.assertAlmostEqual(content_offset(clips[0]), 0.4, delta=0.15)
                for job in jobs:
                    shutil.rmtree(job, ignore_errors=True)
            finally:
                for job in (set(OUT.iterdir()) - before) if OUT.exists() else []:
                    shutil.rmtree(job, ignore_errors=True)

    def test_process_exports_synced_clip_from_offset_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = make_source(tmp, 'late', audio_delay=0.8)
            self.assertAlmostEqual(content_offset(src), 0.8, delta=0.08)
            before = set(OUT.iterdir()) if OUT.exists() else set()
            cfg = dict(lo=10, hi=10, threshold=65, limit=1, subs=False,
                       crop=True, profiles=['Facebook Reels'], size='base',
                       live_fast=False, performance='Inteligente', smart=True,
                       published=True, source_label='Test')
            try:
                n = process(str(src), cfg, None, {}, lambda *a: None)
            finally:
                jobs = [p for p in OUT.iterdir() if p not in before] if OUT.exists() else []
            self.assertEqual(n, 1)
            clips = [p for job in jobs for p in job.glob('*.mp4')]
            self.assertEqual(len(clips), 1)
            try:
                self.assertLess(abs(content_offset(clips[0])), 0.15)
            finally:
                for job in jobs:
                    shutil.rmtree(job, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
