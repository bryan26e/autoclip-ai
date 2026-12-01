"""Complete-idea snapping: a clip ends where the idea ends (smart.complete_idea).

A pick cut at a fixed second can start mid-sentence or end while
someone is still talking, the music is still playing, or the action is
still happening. complete_idea moves the edges to the nearest natural
break: the end of the phrase (Whisper segments), across short pauses
while the same idea flows, or — with no speech — while the scanned
audio/motion stays alive. A constant music bed does not count as the
moment still happening.
"""
import subprocess
import sys
import tempfile
import types
import unittest
import wave
from pathlib import Path

import numpy as np

# psutil is a runtime dependency, not a test dependency: stub it when it
# is not installed so these pure-logic tests run anywhere.
if 'psutil' not in sys.modules:
    try:
        import psutil  # noqa: F401
    except ModuleNotFoundError:
        _psutil = types.ModuleType('psutil')
        _psutil.cpu_percent = lambda *a, **k: 0.0
        _psutil.virtual_memory = lambda: types.SimpleNamespace(percent=0, available=8 * 1024 ** 3)
        sys.modules['psutil'] = _psutil
if 'faster_whisper' not in sys.modules:
    try:
        import faster_whisper  # noqa: F401
    except ModuleNotFoundError:
        _fw = types.ModuleType('faster_whisper')
        _fw.WhisperModel = object
        sys.modules['faster_whisper'] = _fw

from smart import complete_idea


def S(start, end, text='frase'):
    return dict(start=float(start), end=float(end), text=text, words=[])


def signals(audio, visual=None, fps=1):
    return (visual if visual is not None else [0] * (len(audio) * fps),
            list(audio), fps)


class CompleteIdeaTests(unittest.TestCase):
    def test_end_extends_to_phrase_end_and_start_pulls_back(self):
        # The pick starts inside the first phrase and ends inside the
        # second: both edges snap to the phrases.
        ns, ne = complete_idea(dict(start=10, end=20),
                               [S(5, 12), S(13, 26)],
                               signals([0] * 60), 60)
        self.assertAlmostEqual(ns, 4.7)
        self.assertAlmostEqual(ne, 26.3)

    def test_end_follows_short_gaps_stops_at_long_gap(self):
        # One idea flows across a 0.5 s pause; the 3 s pause ends it.
        ns, ne = complete_idea(dict(start=0, end=20),
                               [S(0, 10), S(10.6, 18), S(20.5, 30), S(33, 40)],
                               signals([0] * 60), 60)
        self.assertAlmostEqual(ns, 0)
        self.assertAlmostEqual(ne, 30.3)

    def test_start_pulls_back_only_within_cap(self):
        # The opening phrase started 25 s before the pick: pulling
        # back would bloat the clip, so the start stays.
        ns, ne = complete_idea(dict(start=25, end=40),
                               [S(0, 30), S(31, 45)],
                               signals([0] * 60), 60)
        self.assertAlmostEqual(ns, 25)
        self.assertAlmostEqual(ne, 45.3)

    def test_long_phrase_capped_at_max_len(self):
        # One 90 s monologue: the clip takes as much of the phrase as
        # the 60 s cap allows, not the whole phrase.
        ns, ne = complete_idea(dict(start=10, end=40), [S(0, 90)],
                               signals([0] * 120), 120)
        self.assertAlmostEqual(ns, 0)
        self.assertAlmostEqual(ne, 55.3)
        self.assertLessEqual(ne - ns, 60)

    def test_unchanged_when_window_ends_at_pause(self):
        self.assertEqual(complete_idea(dict(start=0, end=20),
                                       [S(0, 10), S(12, 18)],
                                       signals([0] * 60), 60),
                         (0, 20))

    def test_chain_stops_at_max_extra(self):
        # The next phrase would push the extension past 15 s over the
        # original end, so the clip stops at the previous phrase.
        ns, ne = complete_idea(dict(start=0, end=20),
                               [S(0, 10), S(10.5, 25), S(25.5, 40)],
                               signals([0] * 60), 60)
        self.assertAlmostEqual(ns, 0)
        self.assertAlmostEqual(ne, 25.3)

    def test_signals_fallback_extends_while_active(self):
        # No speech: the clip follows the activity to the lull.
        ns, ne = complete_idea(dict(start=5, end=20), [],
                               signals([80] * 30 + [0] * 30), 60)
        self.assertAlmostEqual(ns, 0)
        self.assertAlmostEqual(ne, 30.3)

    def test_signals_fallback_stops_at_lull(self):
        audio = [80] * 21 + [0] * 2 + [80] * 8 + [0] * 29
        ns, ne = complete_idea(dict(start=5, end=20), [],
                               signals(audio), 60)
        self.assertAlmostEqual(ns, 0)
        self.assertAlmostEqual(ne, 21.3)

    def test_action_tail_after_speech(self):
        # The words end at 10 s but the movement runs to 25 s: the
        # clip follows the action, not the last word.
        visual = [0] * 12 + [60] * 13 + [0] * 35
        ns, ne = complete_idea(dict(start=2, end=12), [S(0, 10)],
                               signals([0] * 60, visual), 60)
        self.assertAlmostEqual(ns, 0)
        self.assertAlmostEqual(ne, 25.3)

    def test_constant_bed_does_not_extend(self):
        # A constant music bed under and after the words is not the
        # moment still happening: the clip ends with the phrase.
        ns, ne = complete_idea(dict(start=2, end=12), [S(0, 10)],
                               signals([60] * 60), 60)
        self.assertAlmostEqual(ns, 0)
        self.assertAlmostEqual(ne, 12)

    def test_respects_total(self):
        ns, ne = complete_idea(dict(start=50, end=58), [S(50, 65)],
                               signals([0] * 60), 60)
        self.assertAlmostEqual(ns, 49.7)
        self.assertAlmostEqual(ne, 60)

    def test_empty_everything_unchanged(self):
        self.assertEqual(complete_idea(dict(start=10, end=40), [],
                                       signals([0] * 60), 60),
                         (10, 40))


def _words(text, start, end):
    parts = text.split()
    step = (end - start) / max(1, len(parts))
    return [types.SimpleNamespace(start=start + i * step,
                                  end=start + (i + 1) * step,
                                  word=w) for i, w in enumerate(parts)]


class FakeWhisper:
    """Returns fixed phrases in excerpt-relative time, as recognize()
    expects: segments with words, plus language info."""

    def transcribe(self, path, **kw):
        with wave.open(path, 'rb') as w:
            dur = w.getnframes() / w.getframerate()
        phrases = [(0, 12, 'primera frase del directo'),
                   (12.6, 30, 'segunda frase que sigue despues del corte'),
                   (33, 34.5, 'tercera frase separada')]
        segs = []
        for s, e, text in phrases:
            e = min(e, dur)
            if e <= s:
                continue
            segs.append(types.SimpleNamespace(
                start=s, end=e, text=text, words=_words(text, s, e),
                avg_logprob=0.0, compression_ratio=1.0, no_speech_prob=0.0))
        return segs, types.SimpleNamespace(language='es',
                                          language_probability=0.95)


def make_long_source(tmp):
    """60 s source: black video + 880 Hz tone, loudest in the first
    second (so the pick and the peak are deterministic: [0, 20]) and
    silent after 20 s (so no later window can outrank it)."""
    video = Path(tmp) / 'long-video.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                    'color=c=black:s=320x180:r=30:d=60',
                    '-an', '-c:v', 'libx264', '-preset', 'veryfast',
                    '-pix_fmt', 'yuv420p', str(video)], check=True)
    wav = Path(tmp) / 'long.wav'
    sr = 48000
    t = np.arange(int(60 * sr)) / sr
    amp = np.where(t < 1, 0.3, np.where(t < 20, 0.2, 0.0))
    sig = amp * np.sin(2 * np.pi * 880 * t)
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((sig * 32767).astype(np.int16).tobytes())
    out = Path(tmp) / 'long.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video),
                    '-i', str(wav), '-map', '0:v:0', '-map', '1:a:0',
                    '-c:v', 'copy', '-c:a', 'aac', '-ar', '48000',
                    '-shortest', str(out)], check=True)
    return out


class CompleteIdeaEndToEndTests(unittest.TestCase):
    def test_export_uses_snapped_window(self):
        # The 20 s pick ends inside the second phrase (12.6-30 s), so
        # the exported clip must run to the end of that phrase
        # (~30.3 s), not stop at the fixed 20 s cut.
        import json
        from engine import OUT
        from worker import process
        with tempfile.TemporaryDirectory() as tmp:
            src = make_long_source(tmp)
            before = set(OUT.iterdir()) if OUT.exists() else set()
            cfg = dict(lo=20, hi=20, threshold=30, limit=1, subs=True,
                       crop=True, profiles=['Facebook Reels'], size='base',
                       live_fast=True, performance='Económico', smart=True,
                       published=True, source_label='Test',
                       titles_from_audio=True, trim_silence=True,
                       complete_idea=True, audio_delay_ms=0,
                       subtitle_language='es')
            try:
                n = process(str(src), cfg, FakeWhisper(), {},
                            lambda *a: None)
            finally:
                jobs = [p for p in OUT.iterdir() if p not in before] \
                    if OUT.exists() else []
            self.assertEqual(n, 1)
            self.assertEqual(len(jobs), 1)
            meta = json.loads((jobs[0] / 'metadata.json').read_text(
                encoding='utf-8'))
            self.assertEqual(len(meta), 1)
            self.assertAlmostEqual(meta[0]['start'], 0, places=1)
            self.assertAlmostEqual(meta[0]['end'], 30.3, places=1)
            clips = list(jobs[0].glob('*.mp4'))
            self.assertEqual(len(clips), 1)
            dur = subprocess.run(
                ['ffprobe', '-v', 'error', '-show_entries',
                 'format=duration', '-of',
                 'default=noprint_wrappers=1:nokey=1', str(clips[0])],
                capture_output=True, text=True, check=True).stdout.strip()
            self.assertAlmostEqual(float(dur), 30.3, delta=0.5)


if __name__ == '__main__':
    unittest.main()
