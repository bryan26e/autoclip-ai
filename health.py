"""Autochequeo de salud de AutoClip AI.

Se ejecuta al arrancar la app (y con `python -m health` desde
INICIAR.bat) y dice en español claro qué falta para poder trabajar.

Niveles:
- "critico": sin esto la app no puede generar clips. La app muestra
  el error y se detiene.
- "advertencia": la app puede seguir, pero algo va a fallar más tarde
  o a ir más lento. Se avisa y se sigue.

Solo usa la biblioteca estándar, para que el chequeo funcione incluso
si las dependencias de la app están rotas. No descarga nada: la
comprobación del modelo Whisper solo mira si ya hay un modelo en
caché y si hay internet para descargarlo al primer uso.
"""

import os
import shutil
import sys
import urllib.request
from pathlib import Path

MIN_PYTHON = (3, 11)
MIN_FREE_GB = 5
WHISPER_CACHE_ENV = "HF_HOME"


def _result(name, ok, level, message):
    return {"name": name, "ok": bool(ok), "level": level, "message": message}


def check_python(version=None):
    """Python 3.11 es la versión soportada. Otra 3.x funciona, pero
    no es la verificada."""
    version = version or sys.version_info
    major, minor = version[0], version[1]
    if (major, minor) < MIN_PYTHON:
        return _result("Python", False, "critico",
                       f"Python {major}.{minor} es demasiado "
                       f"antiguo. AutoClip AI necesita Python 3.11.")
    if (major, minor) != MIN_PYTHON:
        return _result("Python", True, "advertencia",
                       f"Python {major}.{minor} funciona, "
                       f"pero la versión verificada es 3.11.")
    return _result("Python", True, "ok", f"Python {major}.{minor} correcto.")


def _find_ffmpeg(root):
    """FFmpeg empaquetado junto al .exe tiene prioridad; si no, el del sistema."""
    root = Path(root)
    for name in ("ffmpeg.exe", "ffmpeg"):
        candidate = root / name
        if candidate.is_file():
            return str(candidate)
    return shutil.which("ffmpeg")


def _find_ffprobe(root):
    root = Path(root)
    for name in ("ffprobe.exe", "ffprobe"):
        candidate = root / name
        if candidate.is_file():
            return str(candidate)
    return shutil.which("ffprobe")


def check_ffmpeg(root, which=None, run=None):
    """ffmpeg y ffprobe deben existir y ejecutarse."""
    import subprocess
    which = which or shutil.which
    run = run or subprocess.run
    ffmpeg = _find_ffmpeg(root) if which is shutil.which else which("ffmpeg")
    ffprobe = _find_ffprobe(root) if which is shutil.which else which("ffprobe")
    if not ffmpeg:
        return _result("FFmpeg", False, "critico",
                       "No se encontró ffmpeg. Ejecuta INSTALAR.bat o "
                       "instala FFmpeg y vuelve a intentar.")
    if not ffprobe:
        return _result("FFmpeg", False, "critico",
                       "Se encontró ffmpeg pero no ffprobe. Reinstala "
                       "FFmpeg completo (los dos vienen juntos).")
    try:
        proc = run([ffmpeg, "-version"], capture_output=True, timeout=15)
        if proc.returncode != 0:
            raise RuntimeError("ffmpeg no responde")
    except Exception:
        return _result("FFmpeg", False, "critico",
                       "ffmpeg está instalado pero no se ejecuta. "
                       "Reinstálalo y vuelve a intentar.")
    return _result("FFmpeg", True, "ok", "ffmpeg y ffprobe listos.")


def check_disk_free(path, min_gb=MIN_FREE_GB, disk_usage=None):
    """5 GB libres como mínimo para capturar y exportar sin quedarse
    sin disco a mitad de un clip."""
    disk_usage = disk_usage or shutil.disk_usage
    try:
        free_gb = disk_usage(str(path)).free / 1024 ** 3
    except OSError:
        return _result("Disco", False, "critico",
                       f"No se pudo comprobar el espacio libre en {path}.")
    if free_gb < 1:
        return _result("Disco", False, "critico",
                       f"Solo quedan {free_gb:.1f} GB libres. Libera espacio: "
                       f"la app necesita al menos {min_gb} GB.")
    if free_gb < min_gb:
        return _result("Disco", True, "advertencia",
                       f"Quedan {free_gb:.1f} GB libres, menos de los "
                       f"{min_gb} GB recomendados. La captura se pausará "
                       f"si el disco se llena.")
    return _result("Disco", True, "ok", f"{free_gb:.1f} GB libres.")


def check_clips_writable(root):
    """La carpeta de clips debe existir y permitir escribir."""
    clips = Path(root) / "clips"
    try:
        clips.mkdir(parents=True, exist_ok=True)
        probe = clips / ".health-check.tmp"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError:
        return _result("Carpeta de clips", False, "critico",
                       f"No se puede escribir en {clips}. Revisa los "
                       f"permisos o mueve la app a otra carpeta.")
    return _result("Carpeta de clips", True, "ok", "Carpeta de clips escribible.")


def _whisper_cache_dir():
    home = Path(os.environ.get(WHISPER_CACHE_ENV) or Path.home() / ".cache" / "huggingface")
    return home


def check_whisper(cache_dir=None, urlopen=None):
    """faster-whisper instalado y modelo descargable.

    El modelo NO viene en el paquete: se descarga la primera vez que
    se usa (con internet). Si no hay modelo en caché y no hay
    internet, el primer clip fallará; por eso es advertencia, no
    bloqueo: la app abre y avisa.
    """
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        return _result("Voz (Whisper)", False, "critico",
                       "No está instalado faster-whisper. Ejecuta "
                       "INSTALAR.bat para instalar las dependencias.")
    cache_dir = Path(cache_dir) if cache_dir is not None else _whisper_cache_dir()
    cached = list(cache_dir.rglob("model*.bin")) if cache_dir.exists() else []
    if cached:
        return _result("Voz (Whisper)", True, "ok",
                       "Modelo de voz ya descargado.")
    urlopen = urlopen or urllib.request.urlopen
    try:
        request = urllib.request.Request("https://huggingface.co",
                                         method="HEAD")
        with urlopen(request, timeout=5):
            pass
        return _result("Voz (Whisper)", True, "advertencia",
                       "Modelo de voz aún no descargado; se descargará "
                       "al generar el primer clip (necesita internet).")
    except Exception:
        return _result("Voz (Whisper)", True, "advertencia",
                       "No se pudo comprobar si hay internet para descargar "
                       "el modelo de voz. El primer clip lo intentará; si "
                       "no hay internet, fallará.")


def check_all(root):
    """Todos los chequeos, en orden. `root` es la carpeta de la app."""
    root = Path(root)
    return [
        check_python(),
        check_ffmpeg(root),
        check_disk_free(root),
        check_clips_writable(root),
        check_whisper(),
    ]


def critical_failures(results):
    return [r for r in results if not r["ok"] and r["level"] == "critico"]


def warnings(results):
    return [r for r in results if r["ok"] and r["level"] == "advertencia"]


def format_report(results):
    lines = []
    for r in results:
        mark = "OK " if r["ok"] and r["level"] == "ok" else ("AVISO " if r["level"] == "advertencia" else "ERROR")
        lines.append(f"[{mark}] {r['name']}: {r['message']}")
    return "\n".join(lines)


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    results = check_all(root)
    print(format_report(results))
    sys.exit(1 if critical_failures(results) else 0)
