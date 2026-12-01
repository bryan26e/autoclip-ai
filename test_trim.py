"""Silence trimming at the edges of a clip (smart.trim_silence)."""
import sys
import types
import unittest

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

from smart import trim_silence


def signals(audio, visual=None, fps=1):
    return (visual if visual is not None else [0] * (len(audio) * fps),
            list(audio), fps)


class TrimTests(unittest.TestCase):
    def test_trims_leading_and_trailing_silence(self):
        ns, ne = trim_silence(dict(start=0, end=30),
                              signals([0] * 5 + [80] * 20 + [0] * 5))
        self.assertAlmostEqual(ns, 4.5)
        self.assertAlmostEqual(ne, 25.5)

    def test_trims_leading_only(self):
        ns, ne = trim_silence(dict(start=0, end=20),
                              signals([0] * 3 + [80] * 17))
        self.assertAlmostEqual(ns, 2.5)
        self.assertAlmostEqual(ne, 20)

    def test_trims_trailing_only(self):
        ns, ne = trim_silence(dict(start=0, end=20),
                              signals([80] * 15 + [0] * 5))
        self.assertAlmostEqual(ns, 0)
        self.assertAlmostEqual(ne, 15.5)

    def test_all_silent_is_unchanged(self):
        self.assertEqual(trim_silence(dict(start=0, end=20), signals([0] * 20)),
                         (0, 20))

    def test_all_active_is_unchanged(self):
        self.assertEqual(trim_silence(dict(start=0, end=20), signals([80] * 20)),
                         (0, 20))

    def test_too_short_after_trim_is_unchanged(self):
        # Activity only 27-30 s of a 30 s window: trimming to 3.5 s
        # would break the minimum clip length, so keep the window.
        self.assertEqual(trim_silence(dict(start=0, end=30),
                                      signals([0] * 27 + [80] * 3)),
                         (0, 30))

    def test_motion_only_activity_trims(self):
        visual = [0] * 30
        visual[3:18] = [50] * 15
        ns, ne = trim_silence(dict(start=0, end=30),
                              signals([0] * 30, visual))
        self.assertAlmostEqual(ns, 2.5)
        self.assertAlmostEqual(ne, 18.5)

    def test_respects_window_bounds(self):
        # Pick starts mid-source; the pad must not push past its edges.
        ns, ne = trim_silence(dict(start=10, end=30),
                              signals([0] * 30, fps=1))
        self.assertEqual((ns, ne), (10, 30))
        ns, ne = trim_silence(dict(start=10, end=30),
                              signals([0] * 10 + [80] * 20, fps=1))
        self.assertAlmostEqual(ns, 10)  # activity at 10, pad clamps to start
        self.assertAlmostEqual(ne, 30)


if __name__ == '__main__':
    unittest.main()
