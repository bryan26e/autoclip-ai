"""Punto de entrada del .exe de AutoClip AI (PyInstaller, one-folder).

Este archivo es lo que PyInstaller congela como ejecutable. NO importa
la app al arrancar: según los argumentos hace una de tres cosas:

- Sin argumentos: abre la interfaz (Streamlit) con el script mínimo
  run_app.py, que a su vez ejecuta el módulo `app` ya congelado.
- `--worker <config.json>`: ejecuta el monitor de directo en este
  mismo proceso (es como lanzar `python worker.py <config>` en
  desarrollo). Lo usa session_control.start_monitor.
- `--published-worker <config.json>`: ejecuta el trabajo de video
  publicado (como `python published_worker.py <config>`).

Por qué no se ejecuta `app.py` directamente: Streamlit necesita un
archivo de script real para ejecutarlo y vigilarlo. En el .exe el
código va congelado (bytecode, sin .py en claro), así que el script
real es run_app.py, un stub de 3 líneas que re-ejecuta el módulo
`app` congelado con runpy. El stub es visible pero no contiene lógica.

Toda la lógica está en funciones para poder probarla sin arrancar
Streamlit (ver test_install.py). Nada de este archivo se ejecuta al
importarlo.
"""

import os
import sys
from pathlib import Path


def is_frozen():
    """True cuando se ejecuta como .exe congelado."""
    return bool(getattr(sys, "frozen", False))


def bundle_dir():
    """Carpeta con los archivos empaquetados (datos de solo lectura).

    En one-folder es la misma carpeta del .exe; en one-file sería la
    carpeta temporal _MEIPASS.
    """
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def app_root():
    """Carpeta donde viven clips, preferencias y licencia (escribible).

    Junto al .exe cuando está congelado; junto al código en desarrollo.
    NUNCA es _MEIPASS: en one-file esa carpeta es temporal y se borra.
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def streamlit_argv(stub_path):
    """Argumentos para arrancar Streamlit con el stub."""
    return ["streamlit", "run", str(stub_path),
            "--server.address", "127.0.0.1",
            "--server.port", "8501",
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false"]


def run_ui():
    """Abre la interfaz en el navegador (http://127.0.0.1:8501)."""
    stub = bundle_dir() / "run_app.py"
    if not stub.is_file():
        print(f"No se encontró el script de arranque: {stub}", file=sys.stderr)
        print("Reinstala AutoClip AI o ejecuta BUILD_EXE.bat de nuevo.",
              file=sys.stderr)
        return 1
    # La configuración de tema (.streamlit/config.toml) se busca en la
    # carpeta de trabajo: nos movemos a la carpeta del paquete.
    os.chdir(bundle_dir())
    os.environ["STREAMLIT_SERVER_HEADLESS"] = "true"
    os.environ["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
    from streamlit.web import cli as stcli
    sys.argv = streamlit_argv(stub)
    return stcli.main()


def run_worker(config_path):
    """Monitor de directo (proceso hijo del .exe)."""
    import json
    from worker import monitor
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    monitor(config)
    return 0


def run_published_worker(config_path):
    """Trabajo de video publicado (proceso hijo del .exe)."""
    import json
    from published_worker import main
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    main(config)
    return 0


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    if len(argv) > 1 and argv[1] == "--worker" and len(argv) > 2:
        return run_worker(argv[2])
    if len(argv) > 1 and argv[1] == "--published-worker" and len(argv) > 2:
        return run_published_worker(argv[2])
    if len(argv) > 1 and argv[1] in ("--worker", "--published-worker"):
        print(f"Falta la ruta del archivo de configuración para {argv[1]}.",
              file=sys.stderr)
        return 2
    return run_ui()


if __name__ == "__main__":
    raise SystemExit(main())
