import shutil, subprocess, sys, tempfile, unittest
import types
from pathlib import Path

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

from smart import events, scan

CFG = dict(lo=60, hi=120, performance='Inteligente', event_profile='Auto')


def signals(motion, sound, seconds=180, fps=1):
    return ([motion] * int(seconds * fps), [sound] * seconds, fps)


class SmartTests(unittest.TestCase):
    def test_short_video_returns_no_events(self):
        self.assertEqual(events(signals(80, 80, 30), 30, CFG), [])

    def test_quiet_video_returns_no_events(self):
        self.assertEqual(events(signals(5, 10), 180, CFG), [])

    def test_active_video_returns_ranked_windows(self):
        hits = events(signals(80, 80), 180, CFG)
        self.assertTrue(hits)
        for hit in hits:
            self.assertGreaterEqual(hit['start'], 0)
            self.assertLessEqual(hit['end'], 180)
            self.assertGreaterEqual(hit['end'] - hit['start'], 60)
            self.assertTrue(0 <= hit['score'] <= 100)
            self.assertIn(hit['category'], ('Actividad visual', 'Actividad sonora'))
        starts = [h['start'] for h in hits]
        self.assertEqual(starts, sorted(starts))

    def test_visual_category_when_motion_dominates(self):
        hits = events(signals(90, 40), 180, CFG)
        self.assertTrue(hits)
        self.assertEqual(hits[0]['category'], 'Actividad visual')

    def test_sound_only_video_can_hit(self):
        hits = events(signals(5, 90), 180, CFG)
        self.assertTrue(hits)
        self.assertEqual(hits[0]['category'], 'Actividad sonora')

    def test_podcast_profile_weights_sound_over_motion(self):
        cfg = dict(CFG, event_profile='Podcast')
        hits = events(signals(5, 90), 180, cfg)
        self.assertTrue(hits)
        # With podcast weights (.20 motion, .65 sound) the score is sound-driven.
        self.assertGreater(hits[0]['score'], 50)

    def test_speech_density_raises_score(self):
        # Same 75th-percentile motion and sound, different speech density.
        steady = events(signals(30, 60), 180, CFG)
        patchy = events(([30] * 180, [60] * 90 + [20] * 90, 1), 180, CFG)
        self.assertTrue(steady and patchy)
        self.assertGreater(steady[0]['score'], patchy[0]['score'])

    def test_sparse_sound_moment_is_detected(self):
        # A loud moment filling only a sixth of a long quiet video must
        # still be scored as sound-led, not buried by General weights.
        hits = events(([5] * 180, [0] * 150 + [90] * 30, 1), 180, CFG)
        self.assertTrue(hits)
        self.assertGreater(hits[0]['score'], 50)

    def test_audio_bursts_raise_score(self):
        calm = events(signals(30, 40), 180, CFG)
        bursty = events(([30] * 180, [40, 70] * 90, 1), 180, CFG)
        self.assertTrue(calm and bursty)
        self.assertGreater(bursty[0]['score'], calm[0]['score'])
        self.assertGreater(bursty[0]['metrics']['Picos de audio'], 0)
        self.assertIn('Densidad de voz', bursty[0]['metrics'])

    def test_agenda_bonus_is_gone(self):
        # 'active_event' used to add +15 and rename the category; it is dead
        # config now, so the same signals must score identically with or
        # without it.
        plain = events(signals(80, 80), 180, CFG)
        with_agenda = events(signals(80, 80), 180, dict(CFG, active_event='Partido'))
        self.assertEqual(plain, with_agenda)

    @unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg required')
    def test_scan_reads_synthetic_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'clip.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi',
                            '-i', 'testsrc2=size=96x54:rate=10',
                            '-f', 'lavfi', '-i', 'sine=frequency=440',
                            '-t', '3', '-c:v', 'libx264', '-c:a', 'aac', str(p)],
                           check=True)
            visual, audio, fps = scan(p, 3, CFG)
            self.assertEqual(fps, 1)
            self.assertTrue(len(visual) > 0)
            self.assertTrue(len(audio) > 0)
            self.assertTrue(all(0 <= v <= 100 for v in visual))
            self.assertTrue(all(0 <= a <= 100 for a in audio))


if __name__ == '__main__':
    unittest.main()
