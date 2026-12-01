"""Stub de arranque de Streamlit para el .exe (archivo de datos).

Streamlit necesita un archivo de script real para ejecutarlo. Este
stub no contiene lógica de la app: re-ejecuta el módulo `app`, que va
congelado dentro del .exe (bytecode, sin .py en claro).

Se usa runpy.run_module en vez de `import app` porque Streamlit
re-ejecuta este archivo en cada interacción: con un import normal, el
módulo quedaría en caché y la app no se actualizaría al pulsar nada.
runpy vuelve a ejecutar el código en cada pasada, como hace Streamlit
con un .py normal.
"""

import runpy

runpy.run_module("app", run_name="__main__")
