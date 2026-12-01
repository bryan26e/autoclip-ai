"""Pruebas del autochequeo de salud (v2.1.0)."""
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))

import health


class HealthTests(unittest.TestCase):
    def test_python_311_ok_312_advertencia_310_critico(self):
        self.assertEqual(health.check_python((3, 11, 0))["level"], "ok")
        self.assertEqual(health.check_python((3, 11, 5))["level"], "ok")
        result = health.check_python((3, 12, 3))
        self.assertTrue(result["ok"])
        self.assertEqual(result["level"], "advertencia")
        result = health.check_python((3, 10, 0))
        self.assertFalse(result["ok"])
        self.assertEqual(result["level"], "critico")
        self.assertIn("3.11", result["message"])

    def test_ffmpeg_ausente_es_critico(self):
        result = health.check_ffmpeg(Path("/tmp"), which=lambda name: None)
        self.assertFalse(result["ok"])
        self.assertEqual(result["level"], "critico")

    def test_ffmpeg_presente_y_ejecutable_ok(self):
        import shutil
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("ffmpeg/ffprobe no instalados en esta máquina")
        result = health.check_ffmpeg(Path("/tmp"))
        self.assertTrue(result["ok"])
        self.assertEqual(result["level"], "ok")

    def test_ffmpeg_que_no_responde_es_critico(self):
        def fake_run(*args, **kwargs):
            return SimpleNamespace(returncode=1)
        result = health.check_ffmpeg(
            Path("/tmp"),
            which=lambda name: f"/usr/bin/{name}",
            run=fake_run)
        self.assertFalse(result["ok"])
        self.assertEqual(result["level"], "critico")

    def test_disco_con_poco_espacio_avisa_y_con_casi_nada_bloquea(self):
        low = health.check_disk_free(
            "/tmp", disk_usage=lambda p: SimpleNamespace(free=2 * 1024 ** 3))
        self.assertTrue(low["ok"])
        self.assertEqual(low["level"], "advertencia")
        empty = health.check_disk_free(
            "/tmp", disk_usage=lambda p: SimpleNamespace(free=100 * 1024 ** 2))
        self.assertFalse(empty["ok"])
        self.assertEqual(empty["level"], "critico")
        fine = health.check_disk_free(
            "/tmp", disk_usage=lambda p: SimpleNamespace(free=50 * 1024 ** 3))
        self.assertEqual(fine["level"], "ok")

    def test_clips_no_escribible_es_critico(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "clips").write_text("soy un archivo, no una carpeta")
            result = health.check_clips_writable(root)
            self.assertFalse(result["ok"])
            self.assertEqual(result["level"], "critico")

    def test_clips_escribible_ok(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            result = health.check_clips_writable(Path(tmp))
            self.assertTrue(result["ok"])

    def test_whisper_sin_internet_avisa_no_bloquea(self):
        import tempfile
        fake = types.ModuleType("faster_whisper")
        old = sys.modules.get("faster_whisper")
        sys.modules["faster_whisper"] = fake
        try:
            with tempfile.TemporaryDirectory() as tmp:
                def no_net(*args, **kwargs):
                    raise OSError("sin red")
                result = health.check_whisper(cache_dir=Path(tmp),
                                             urlopen=no_net)
                self.assertTrue(result["ok"])
                self.assertEqual(result["level"], "advertencia")
        finally:
            if old is None:
                sys.modules.pop("faster_whisper", None)
            else:
                sys.modules["faster_whisper"] = old

    def test_whisper_con_modelo_en_cache_ok(self):
        import tempfile
        fake = types.ModuleType("faster_whisper")
        old = sys.modules.get("faster_whisper")
        sys.modules["faster_whisper"] = fake
        try:
            with tempfile.TemporaryDirectory() as tmp:
                cache = Path(tmp) / "models--x"
                cache.mkdir()
                (cache / "model.bin").write_bytes(b"x")
                result = health.check_whisper(cache_dir=Path(tmp))
                self.assertTrue(result["ok"])
                self.assertEqual(result["level"], "ok")
        finally:
            if old is None:
                sys.modules.pop("faster_whisper", None)
            else:
                sys.modules["faster_whisper"] = old

    def test_check_all_devuelve_cinco_y_separa_criticos(self):
        import tempfile
        fake = types.ModuleType("faster_whisper")
        old = sys.modules.get("faster_whisper")
        sys.modules["faster_whisper"] = fake
        try:
            # /tmp es un tmpfs pequeño en esta máquina: el temporal va
            # en el disco grande para que el chequeo de espacio pase.
            with tempfile.TemporaryDirectory(dir=str(Path(__file__).resolve().parent)) as tmp:
                results = health.check_all(Path(tmp))
                self.assertEqual(len(results), 5)
                self.assertEqual(health.critical_failures(results), [])
                report = health.format_report(results)
                self.assertIn("Python", report)
                self.assertIn("FFmpeg", report)
        finally:
            if old is None:
                sys.modules.pop("faster_whisper", None)
            else:
                sys.modules["faster_whisper"] = old


if __name__ == "__main__":
    unittest.main()
