"""Regression guards for the dead-code cleanup (v2.0.35).

These tests lock in what was removed, so a future copy-paste or merge
cannot silently resurrect the dead modules and functions.
"""
import importlib.util
import sys, types, unittest
from pathlib import Path

# Stub optional runtime deps (see test_engine.py / test_smart.py) so the
# cleanup guards run even without the full app environment installed.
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

import engine
import smart
import studio
import visual
import worker

ROOT = Path(__file__).resolve().parent


class CleanupTests(unittest.TestCase):
    def test_dead_modules_are_gone(self):
        for name in ('discovery', 'universal'):
            self.assertIsNone(importlib.util.find_spec(name),
                              f'{name}.py should not exist')
            self.assertFalse((ROOT / f'{name}.py').exists())

    def test_dead_functions_are_gone(self):
        self.assertFalse(hasattr(engine, 'candidates'))
        self.assertFalse(hasattr(worker, 'metadata'))
        self.assertFalse(hasattr(worker, 'TOPICS'))
        self.assertFalse(hasattr(studio, 'metrics'))
        self.assertFalse(hasattr(studio, 'score'))
        self.assertFalse(hasattr(studio, 'bundle'))
        self.assertFalse(hasattr(visual, 'score_chip'))
        self.assertFalse(hasattr(smart, 'agenda_now'))
        self.assertFalse(hasattr(smart, 'CATEGORIES'))

    def test_live_functions_survived(self):
        for module, names in (
                (engine, ('ass_file', 'stamp', 'capture_source', 'identify_source')),
                (smart, ('scan', 'events', 'resources', 'MODES')),
                (studio, ('library', 'expire_clips', 'notification_state', 'thumbnail')),
                (visual, ('classify', 'chip', 'CSS', 'PALETTE')),
                (worker, ('process', 'monitor', 'atomic', 'lazy_model', 'PROFILES'))):
            for name in names:
                self.assertTrue(hasattr(module, name), f'{module.__name__}.{name}')

    def test_app_does_not_import_dead_modules(self):
        text = (ROOT / 'app.py').read_text(encoding='utf-8')
        self.assertNotIn('discovery', text)
        self.assertNotIn('universal', text)
        self.assertNotIn('from engine import run', text)
        self.assertNotIn('candidates', text)


if __name__ == '__main__':
    unittest.main()
