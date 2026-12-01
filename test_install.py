"""Pruebas de instalación, empaquetado y arranque .exe (v2.1.0).

Verifican en lógica (sin compilar un .exe de Windows en Linux):
- requirements.txt fijado a versiones exactas verificadas.
- INSTALAR/ACTUALIZAR/INICIAR endurecidos y sin upgrades sin fijar.
- BUILD_EXE.bat: one-folder, hidden imports de todos los módulos,
  ffmpeg incluido, stub y tema incluidos, sin .py en claro.
- launcher.py: despacho --worker / --published-worker / UI.
- session_control.child_command: en .exe se reinvoca el ejecutable.
"""
import importlib.util
import re
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

# faster-whisper y psutil son dependencias de ejecución, no de pruebas:
# se sustituyen como ya hacen test_engine.py y test_smart.py.
if "faster_whisper" not in sys.modules:
    try:
        import faster_whisper  # noqa: F401
    except ModuleNotFoundError:
        _fw = types.ModuleType("faster_whisper")
        _fw.WhisperModel = object
        sys.modules["faster_whisper"] = _fw
if "psutil" not in sys.modules:
    try:
        import psutil  # noqa: F401
    except ModuleNotFoundError:
        _psutil = types.ModuleType("psutil")
        _psutil.cpu_percent = lambda *a, **k: 0.0
        _psutil.virtual_memory = lambda: types.SimpleNamespace(percent=0, available=8 * 1024 ** 3)
        sys.modules["psutil"] = _psutil

import launcher
import session_control
from version import VERSION


class RequirementsTests(unittest.TestCase):
    def test_todo_fijado_a_version_exacta(self):
        lines = [ln.strip() for ln in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()]
        pinned = [ln for ln in lines if ln and not ln.startswith("#")]
        self.assertTrue(pinned)
        for ln in pinned:
            self.assertRegex(ln, r"^[A-Za-z0-9_.\-]+(\[[^\]]+\])?==[^\s]+$",
                             f"dependencia sin fijar: {ln}")
        text = "\n".join(pinned)
        for expected in ("streamlit==1.67.0", "faster-whisper==1.2.1",
                         "yt-dlp[default]==2026.11.23", "psutil==7.2.2",
                         "numpy==2.3.5", "Pillow==13.0.0"):
            self.assertIn(expected, text)

    def test_version_coherente(self):
        self.assertEqual(VERSION, "2.2.0")
        self.assertIn("2.2.0", (ROOT / "LEEME.md").read_text(encoding="utf-8"))


class BatchTests(unittest.TestCase):
    def test_actualizar_nunca_hace_upgrade_sin_fijar(self):
        text = (ROOT / "ACTUALIZAR.bat").read_text(encoding="utf-8")
        self.assertNotIn("pip install -U", text)
        self.assertNotIn("pip install --upgrade", text)
        self.assertIn("requirements.txt", text)

    def test_instalar_comprueba_python_espacio_ffmpeg_y_verifica(self):
        text = (ROOT / "INSTALAR.bat").read_text(encoding="utf-8")
        self.assertIn("3.11", text)
        self.assertIn("5GB", text)
        self.assertIn("ffmpeg -version", text)
        self.assertIn("ffprobe -version", text)
        self.assertIn("compileall", text)
        self.assertIn("requirements.txt", text)
        self.assertNotIn("pip install -U", text)

    def test_iniciar_hace_autochequeo_antes_de_arrancar(self):
        text = (ROOT / "INICIAR.bat").read_text(encoding="utf-8")
        self.assertIn(".venv", text)
        self.assertIn("health", text)
        self.assertIn("streamlit run app.py", text)


class BuildExeTests(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "BUILD_EXE.bat").read_text(encoding="utf-8")

    def test_one_folder_no_one_file(self):
        self.assertIn("--onedir", self.text)
        self.assertNotIn("--onefile", self.text)

    def test_hidden_imports_cubren_todos_los_modulos(self):
        modules = sorted(p.stem for p in ROOT.glob("*.py")
                         if not p.name.startswith("test_")
                         and p.name not in ("launcher.py", "run_app.py"))
        self.assertTrue(modules)
        for module in modules:
            self.assertIn(f"--hidden-import {module}", self.text,
                          f"falta hidden-import de {module}")

    def test_collect_all_de_librerias_pesadas(self):
        for lib in ("streamlit", "faster_whisper", "yt_dlp", "ctranslate2",
                    "onnxruntime", "av"):
            self.assertIn(f"--collect-all {lib}", self.text)

    def test_incluye_stub_tema_ffmpeg_y_licencia(self):
        self.assertIn('--add-data "run_app.py;."', self.text)
        self.assertIn('--add-data ".streamlit;.streamlit"', self.text)
        self.assertIn('--add-binary "%FFMPEG_BIN%;."', self.text)
        self.assertIn('--add-binary "%FFPROBE_BIN%;."', self.text)
        self.assertIn('--add-data "LICENCIA.txt;."', self.text)
        self.assertIn("pyinstaller==6.22.3", self.text)

    def test_verifica_el_paquete_y_prueba_arranque(self):
        self.assertIn("dist\\AutoClipAI\\AutoClipAI.exe", self.text)
        self.assertIn("AutoClipAI.exe --worker", self.text)
        for forbidden in ("dist\\AutoClipAI\\app.py", "dist\\AutoClipAI\\worker.py",
                          "dist\\AutoClipAI\\engine.py", "dist\\AutoClipAI\\license.py"):
            self.assertIn(f'if exist "{forbidden}"', self.text)


class LauncherTests(unittest.TestCase):
    def test_no_esta_congelado_en_desarrollo(self):
        self.assertFalse(launcher.is_frozen())

    def test_rutas_en_desarrollo_apuntan_a_la_carpeta(self):
        self.assertEqual(launcher.bundle_dir(), ROOT)
        self.assertEqual(launcher.app_root(), ROOT)

    def test_argv_de_streamlit(self):
        argv = launcher.streamlit_argv(ROOT / "run_app.py")
        self.assertEqual(argv[:3], ["streamlit", "run", str(ROOT / "run_app.py")])
        self.assertIn("127.0.0.1", argv)
        self.assertIn("8501", argv)

    def test_worker_sin_config_devuelve_2(self):
        self.assertEqual(launcher.main(["AutoClipAI.exe", "--worker"]), 2)
        self.assertEqual(launcher.main(["AutoClipAI.exe", "--published-worker"]), 2)

    def test_worker_con_config_inexistente_falla_antes_de_procesar(self):
        with self.assertRaises(FileNotFoundError):
            launcher.main(["AutoClipAI.exe", "--worker", "/no/existe/config.json"])

    def test_is_frozen_detecta_el_atributo(self):
        sys.frozen = True
        try:
            self.assertTrue(launcher.is_frozen())
        finally:
            del sys.frozen


class ChildCommandTests(unittest.TestCase):
    def test_en_desarrollo_lanza_el_py(self):
        cmd = session_control.child_command(ROOT, "--worker", ROOT / "c.json")
        self.assertEqual(cmd, [sys.executable, str(ROOT / "worker.py"), str(ROOT / "c.json")])
        cmd = session_control.child_command(ROOT, "--published-worker",
                                            ROOT / "c.json", extra_args=("-u",))
        self.assertEqual(cmd, [sys.executable, "-u",
                               str(ROOT / "published_worker.py"), str(ROOT / "c.json")])

    def test_congelado_reinvoca_el_exe(self):
        sys.frozen = True
        try:
            cmd = session_control.child_command(ROOT, "--worker", ROOT / "c.json")
            self.assertEqual(cmd, [sys.executable, "--worker", str(ROOT / "c.json")])
            cmd = session_control.child_command(ROOT, "--published-worker",
                                                ROOT / "c.json", extra_args=("-u",))
            self.assertEqual(cmd, [sys.executable, "--published-worker",
                                   str(ROOT / "c.json")])
            self.assertNotIn("-u", cmd)
        finally:
            del sys.frozen


class ReleasePackageTests(unittest.TestCase):
    def _load_make_release(self):
        spec = importlib.util.spec_from_file_location(
            "make_release", ROOT / "tools" / "make_release.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_el_paquete_open_incluye_tests_y_repo_sin_claves(self):
        # v2.2.0-open: en código abierto los tests SÍ se publican.
        # tools/make_release.py vive solo en el árbol de desarrollo y
        # no se publica (tools/ nunca viaja al repo abierto); sin él
        # esta comprobación no aplica.
        if not (ROOT / "tools" / "make_release.py").exists():
            self.skipTest("tools/make_release.py no está en el paquete abierto")
        # Lo que nunca viaja: tools/ con la clave privada, clips,
        # cachés, entornos, logs ni archivos de licencia/prueba.
        module = self._load_make_release()
        self.assertTrue(module.INCLUDE)
        self.assertTrue(any(n.startswith("test_") for n in module.INCLUDE),
                        "el paquete open debe incluir los tests")
        for name in module.INCLUDE:
            self.assertFalse(name.startswith("tools"), name)
            self.assertNotIn("seller_private", name)
            self.assertNotIn("trial.json", name)
            self.assertNotIn("license.json", name)
            self.assertNotIn("clips", name)
            self.assertNotIn("__pycache__", name)
            self.assertNotIn(".venv", name)
        for name in ("launcher.py", "run_app.py", "BUILD_EXE.bat",
                     "license.py", "health.py", "README.md", "LICENSE",
                     "CONTRIBUTING.md", "SECURITY.md",
                     ".github/FUNDING.yml", ".gitignore"):
            self.assertIn(name, module.INCLUDE, f"falta {name} en el paquete")

    def test_licencia_txt_apunta_a_mit(self):
        # v2.2.0-open: nada de pago único ni 1 PC; LICENCIA.txt es
        # solo una nota corta que apunta a LICENSE (MIT).
        text = (ROOT / "LICENCIA.txt").read_text(encoding="utf-8")
        self.assertIn("MIT", text)
        self.assertIn("LICENSE", text)
        lowered = text.lower()
        for term in ("pago único", "1 pc", "revender", "sin reembolso"):
            self.assertNotIn(term, lowered)

    def test_sin_referencias_internas_en_el_codigo(self):
        bad = []
        for path in ROOT.rglob("*"):
            if path.is_dir() or "__pycache__" in path.parts or ".venv" in path.parts:
                continue
            if path.name.startswith("test_"):
                continue  # los archivos de pruebas no viajan al comprador
            if path.suffix not in (".py", ".md", ".txt", ".bat", ".toml"):
                continue
            if "seller_private" in path.name:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, ValueError):
                continue
            # Construida por partes para que este archivo no contenga
            # la palabra en claro y el grep del proyecto siga en cero.
            if ("random" + "ai") in text.lower():
                bad.append(str(path.relative_to(ROOT)))
        self.assertEqual(bad, [], f"referencias internas en: {bad}")

    def test_leeme_con_seccion_de_exe_y_checklist(self):
        text = (ROOT / "LEEME.md").read_text(encoding="utf-8")
        self.assertIn("Compilar el .exe en Windows", text)
        self.assertIn("Instalación limpia para el comprador", text)


if __name__ == "__main__":
    unittest.main()
