"""Pruebas del modelo abierto (v2.2.0-open).

AutoClip AI es código abierto (MIT), gratis y sin límite:
- Nada de app.py ni de worker.py importa license.py ni aplica
  ningún bloqueo de pago o de prueba.
- Los archivos del repo abierto existen y la donación apunta al
  usuario real (GitHub Sponsors bryan26e, sin Ko-fi inventado).
- .gitignore cubre todo lo que nunca debe publicarse.
"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class OpenSourceTests(unittest.TestCase):
    def test_sin_bloqueo_de_licencia_en_la_ruta_de_ejecucion(self):
        for name in ("app.py", "worker.py"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("import license", text, name)
            self.assertNotIn("from license", text, name)
            self.assertNotIn("enforce_license", text, name)
            self.assertNotIn("lic_blocked", text, name)
            self.assertNotIn("Prueba terminada", text, name)
            self.assertNotIn("Activar licencia", text, name)

    def test_version_open(self):
        from version import VERSION
        self.assertEqual(VERSION, "2.2.0")

    def test_archivos_del_repo_abierto_existen(self):
        for name in ("README.md", "LICENSE", "CONTRIBUTING.md",
                     "SECURITY.md", ".github/FUNDING.yml", ".gitignore",
                     "LICENCIA.txt", "LEEME.md"):
            self.assertTrue((ROOT / name).exists(), f"falta {name}")

    def test_licencia_mit_con_autor(self):
        text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", text)
        self.assertIn("2026", text)
        self.assertIn("Bryan Daniel Mendez Barrios", text)

    def test_funding_con_usuario_real(self):
        text = (ROOT / ".github/FUNDING.yml").read_text(encoding="utf-8")
        self.assertIn("bryan26e", text)
        self.assertNotIn("TU_USUARIO", text)
        self.assertNotIn("ko-fi.com/", text)

    def test_gitignore_cubre_secretos_y_datos_locales(self):
        text = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for entry in (".venv/", "__pycache__/", "clips/", "*.log",
                      "preferences.json", "monitor_config.json",
                      "monitor_state.json", "license.json", "*.pem",
                      "tools/seller_private.pem", "dist/", "build/"):
            self.assertIn(entry, text, f"falta en .gitignore: {entry}")

    def test_license_py_marcado_como_legacy_sin_uso(self):
        text = (ROOT / "license.py").read_text(encoding="utf-8")
        self.assertIn("LEGACY", text)
        self.assertIn("DESACTIVADO", text)
        self.assertIn("2.2.0-open", text)

    def test_build_exe_es_opcional_no_producto_de_venta(self):
        text = (ROOT / "BUILD_EXE.bat").read_text(encoding="utf-8")
        self.assertIn("opcional", text.lower())
        self.assertNotIn("producto final de venta", text.lower())
        self.assertNotIn("lo que recibe el comprador", text.lower())


if __name__ == "__main__":
    unittest.main()
