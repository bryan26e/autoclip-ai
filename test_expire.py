"""24-hour expiry: old clips are deleted, fresh ones kept, orphans swept."""
import json
import os
import shutil
import sys
import tempfile
import time
import types
import unittest
import uuid
from pathlib import Path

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
from studio import expire_clips

HOUR = 3600


def _job(name):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def _clip(d, name, created_ago=None, mtime_ago=None):
    f = d / name
    f.write_bytes(b'x' * 100)
    if mtime_ago is not None:
        t = time.time() - mtime_ago
        os.utime(f, (t, t))
    return f


def _meta(d, rows):
    (d / 'metadata.json').write_text(json.dumps(rows), encoding='utf-8')


class ExpireTests(unittest.TestCase):
    def setUp(self):
        # Clear the deck: only >24h files are touched, and every test
        # fixture here is fresh unless it says otherwise.
        expire_clips()
        self._dirs = []

    def tearDown(self):
        for d in self._dirs:
            shutil.rmtree(d, ignore_errors=True)
        for f in OUT.glob('*.mp4'):
            if f.name.startswith('orphan-'):
                f.unlink(missing_ok=True)

    def _new_job(self):
        d = _job('test-expire-' + uuid.uuid4().hex[:8])
        self._dirs.append(d)
        return d

    def test_old_clip_deleted_fresh_kept(self):
        old = self._new_job()
        old_mp4 = _clip(old, 'viejo.mp4')
        (old / 'viejo.jpg').write_bytes(b'y' * 10)
        _meta(old, [{'file': 'viejo.mp4', 'created_at': time.time() - 25 * HOUR}])
        new = self._new_job()
        new_mp4 = _clip(new, 'nuevo.mp4')
        _meta(new, [{'file': 'nuevo.mp4', 'created_at': time.time() - HOUR}])
        deleted, failed = expire_clips()
        self.assertEqual((deleted, failed), (1, 0))
        self.assertFalse(old_mp4.exists())
        self.assertFalse((old / 'viejo.jpg').exists())
        self.assertTrue(new_mp4.exists())

    def test_orphan_without_metadata_deleted_by_file_date(self):
        old_orphan = OUT / 'orphan-old.mp4'
        _clip(OUT, 'orphan-old.mp4', mtime_ago=30 * HOUR)
        fresh_orphan = OUT / 'orphan-fresh.mp4'
        _clip(OUT, 'orphan-fresh.mp4')
        deleted, failed = expire_clips()
        self.assertEqual((deleted, failed), (1, 0))
        self.assertFalse(old_orphan.exists())
        self.assertTrue(fresh_orphan.exists())
        fresh_orphan.unlink(missing_ok=True)

    def test_bad_row_does_not_block_siblings(self):
        d = self._new_job()
        good = _clip(d, 'bueno.mp4')
        bad = _clip(d, 'malo.mp4', mtime_ago=30 * HOUR)
        _meta(d, [{'file': 'malo.mp4', 'created_at': 'not-a-date'},
                {'file': 'bueno.mp4', 'created_at': time.time() - 25 * HOUR}])
        deleted, failed = expire_clips()
        self.assertEqual((deleted, failed), (2, 0))
        self.assertFalse(good.exists())
        # The bad row falls through to the orphan sweep, which ages
        # it by file date (old here, so it goes too).
        self.assertFalse(bad.exists())

    def test_bad_row_with_fresh_file_is_kept(self):
        d = self._new_job()
        fresh = _clip(d, 'malo-fresco.mp4')
        _meta(d, [{'file': 'malo-fresco.mp4', 'created_at': 'not-a-date'}])
        deleted, failed = expire_clips()
        self.assertEqual((deleted, failed), (0, 0))
        self.assertTrue(fresh.exists())

    def test_emptied_job_folder_is_removed(self):
        d = self._new_job()
        _clip(d, 'unico.mp4')
        _meta(d, [{'file': 'unico.mp4', 'created_at': time.time() - 25 * HOUR}])
        (d / 'editorial-abc123.json').write_text('{}', encoding='utf-8')
        expire_clips()
        self.assertFalse(d.exists())

    def test_nothing_old_returns_zero(self):
        d = self._new_job()
        _clip(d, 'fresco.mp4')
        _meta(d, [{'file': 'fresco.mp4', 'created_at': time.time() - HOUR}])
        self.assertEqual(expire_clips(), (0, 0))


if __name__ == '__main__':
    unittest.main()
