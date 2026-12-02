# AutoClip AI v2.2.3 — Reinicio limpio cada 2 (anti-desfase)

A petición del usuario: después de los 2 primeros, los demás clips
salían desincronizados. El desfase crece con la sesión, así que la
herramienta ahora no sigue con el estado acumulado: cada 2
intervalos en directo (o cada 2 clips en video publicado) hace una
pausa y arranca de nuevo como recién iniciada.

- **En directo (monitor):** el productor captura 2 intervalos y se
  detiene; el consumidor termina los pendientes; la herramienta
  guarda los contadores en `monitor_totals.json`, descansa 10 s y
  se relanza a sí misma (`os.execv`, mismo proceso, misma
  configuración). Al arrancar retoma los contadores, así la
  interfaz no vuelve a cero. Si el usuario detiene el monitor
  durante la pausa, no se reinicia. Un arranque manual nuevo
  borra los contadores acumulados.
- **Video publicado:** cada 2 clips, pausa de 5 s, se recarga el
  modelo de voz y se vuelve a medir el desfase de la fuente.
- **Límite honesto:** en la pausa de 10 s del directo no se
  captura nada — esos 10 s del vivo se pierden. Y al reiniciar se
  pierde la memoria de qué momentos ya se exportaron, así que un
  momento justo en el corte entre ciclos podría salir duplicado
  una vez. No es una corrección del desfase en sí: es arrancar
  limpio para que no se acumule.

Para aplicar: detener el monitor, extraer este ZIP sobre la
instalación anterior conservando .venv y clips, ejecutar
INICIAR.bat. Pruebas: `python -m unittest test_clean_restart
test_session_control test_sync test_overlap` (27 en total: 22
anteriores + 5 nuevas).

---

# AutoClip AI v2.2.0-open — Código abierto y gratis (MIT)

La v2.1.0 de venta cerrada queda sustituida: **ya no se vende**.
AutoClip AI es ahora código abierto bajo licencia MIT, gratis y sin
límite, y se sostiene con donaciones (ver `README.md` y
`.github/FUNDING.yml`). No hay claves, ni prueba de 3 clips, ni
bloqueo: la app funciona completa para todo el mundo.

## Qué cambió en v2.2.0-open

- **Sin bloqueo de licencia.** `app.py` y `worker.py` ya no importan
  `license.py` ni aplican ningún límite. `license.py` queda como
  módulo legacy sin uso, solo como referencia histórica (sus pruebas
  en `test_license.py` están marcadas como obsoletas como función
  del producto). `LICENCIA.txt` es ahora una nota corta que apunta
  a `LICENSE` (MIT).
- **Archivos de repo abierto.** `README.md`, `LICENSE` (MIT, 2026,
  Bryan Daniel Mendez Barrios), `CONTRIBUTING.md`, `SECURITY.md`,
  `.github/FUNDING.yml` (GitHub Sponsors para bryan26e; Ko-fi no
  configurado) y `.gitignore`
  (cubre `.venv/`, `__pycache__/`, `clips/`, `*.log`,
  `preferences.json`, `license.json`, `trial.json`, `*.pem`,
  `tools/seller_private.pem`, `dist/`, `build/`).
- **Paquete abierto (`tools/make_release.py`).** Arma
  `AutoClipAI_v2.2.0-open.zip` con el código, los tests, los .bat,
  `requirements.txt` fijado, `LEEME.md` y los archivos del repo.
  Nunca incluye `tools/` (clave privada), `clips/`, cachés,
  entornos, logs ni archivos de licencia/prueba. El script se niega
  a construir si detecta algo prohibido o la clave privada.
- **`BUILD_EXE.bat` es solo una conveniencia.** Compila un .exe para
  quien prefiera no instalar Python. NO es protección ni producto:
  el proyecto es el código fuente abierto.

## Qué se mantiene de v2.1.0

- Dependencias fijadas (`requirements.txt`): streamlit 1.67.0,
  faster-whisper 1.2.1, yt-dlp 2026.11.23, psutil 7.2.2,
  numpy 2.3.5, Pillow 13.0.0.
- Autochequeo al arrancar (`health.py`) e instaladores endurecidos
  (`INSTALAR.bat` comprueba Python 3.11, 5 GB libres y FFmpeg).
- Todo lo de cómo se hacen los clips, sin cambios.

## Límites honestos

- La medición de desfase audio/video por clip no es fiable en
  escenas con mucha gente y cambios de cámara: en esos casos no
  corrige nada en vez de corregir mal.
- La validación en stream real de Windows sigue pendiente para las
  últimas versiones.
- Las plataformas cambian: un directo puede dejar de capturarse si
  YouTube, Twitch, Kick o TikTok cambian su acceso.

---

# AutoClip AI v2.1.0 — Versión de venta confiable y segura (.exe)

Esta versión no cambia nada de cómo se hacen los clips. Cambia cómo se
vende: el producto final es un **.exe para Windows**, no el código
fuente. El ZIP con el código es solo el paquete para compilar.

## Qué cambió

- **Dependencias fijadas.** `requirements.txt` fija versiones exactas
  verificadas (streamlit 1.67.0, faster-whisper 1.2.1, yt-dlp 2026.11.23,
  psutil 7.2.2, numpy 2.3.5, Pillow 13.0.0). Ojo: numpy 2.5.5 exige
  Python >=3.12 y no sirve en el Python 3.11 del comprador; por eso se
  fija 2.3.5, que soporta 3.11 y 3.12. `ACTUALIZAR.bat` ya no hace
  `pip install -U` de yt-dlp ni de nada.
- **Instaladores endurecidos.** `INSTALAR.bat` comprueba Python 3.11
  exacto, 5 GB libres, instala FFmpeg con winget y verifica que
  ffmpeg y ffprobe se ejecutan, y al final compila el código, importa
  las dependencias y pasa el autochequeo antes de decir que terminó.
  `INICIAR.bat` hace el autochequeo antes de arrancar.
- **Autochequeo (`health.py`).** Al arrancar comprueba Python, FFmpeg/
  ffprobe, 5 GB libres, carpeta de clips escribible y el modelo de voz
  (instalado y descargable). Lo crítico muestra error y para; lo demás
  avisa y sigue. También se ejecuta con `python -m health`.
- **Licencia y prueba gratis (`license.py`, `LICENCIA.txt`).** Prueba de
  3 exportaciones: el contador vive en dos archivos con hash
  encadenado (si se borra uno, el otro conserva el conteo; si se
  alteran los dos, se da por agotado). Al gastar los 3, la app bloquea
  generar más clips y pide la clave. La licencia es pago único, 1 PC:
  la clave es una firma RSA del vendedor sobre
  `email|hash-de-máquina|fecha`, atada al equipo, verificable offline
  con la clave pública que lleva la app. La clave privada vive solo en
  `tools/seller_private.pem` del vendedor y nunca viaja en el paquete.
- **El .exe es el producto (`BUILD_EXE.bat`, `launcher.py`, `run_app.py`).**
  PyInstaller 6.22.3 empaqueta todo en una carpeta `dist\AutoClipAI\`:
  código congelado (sin .py en claro, salvo el stub `run_app.py` de 3
  líneas que Streamlit necesita), ffmpeg y ffprobe incluidos, tema
  oscuro y licencia incluidos. El comprador no instala Python ni
  FFmpeg: doble clic y se abre en el navegador. El monitor y el trabajo
  de video publicado, que antes eran `python worker.py`, ahora se
  lanzan reinvocando el propio .exe (`--worker`, `--published-worker`).
- **Código PyInstaller-friendly.** `engine.py` resuelve la carpeta de
  la app junto al .exe cuando está congelado (nunca en la carpeta
  temporal `_MEIPASS`) y añade el FFmpeg empaquetado al PATH.
  `session_control.py` lanza los procesos hijos según el modo.
- **Paquete para compilar (`tools/make_release.py`).** Arma
  `AutoClipAI_v2.1.0-fuente-para-compilar.zip` + `SHA256SUMS.txt` con
  solo el código fuente, los .bat, `BUILD_EXE.bat`, `requirements.txt`
  fijado, `LEEME.md` y `LICENCIA.txt`. Sin tests, sin `tools/`, sin
  claves. El script se niega a construir si detecta algo prohibido.

## Límites honestos

- La licencia en el código fuente es evitable por quien sabe: la
  protección real es el .exe, y ni el .exe es absoluto (el bytecode
  se puede descompilar con esfuerzo). Es un freno fuerte y cómodo,
  no una cerradura.
- El contador de prueba solo frena el borrado casual: si alguien
  borra los dos archivos del contador, vuelve a cero. La protección
  real contra eso sería comprobar en servidor, que no existe aún.
- El modelo de voz (Whisper) NO va en el .exe: se descarga la primera
  vez que se genera un clip y necesita internet. En un PC sin internet
  el primer clip fallará.
- La medición de desfase por clip sigue sin lectura fiable en escenas
  con varias personas y cambios de cámara (devuelve "sin lectura").
- Validación en stream real de Windows sigue pendiente para esta
  versión; las pruebas son automatizadas en Linux.

## Cómo instalar (modo fuente, para el vendedor)

1. Ejecuta `INSTALAR.bat` (Python 3.11, FFmpeg, dependencias fijadas).
2. Ejecuta `INICIAR.bat` y abre http://127.0.0.1:8501.

## Compilar el .exe en Windows

Paso a paso, en el PC Windows del vendedor:

1. Copia el paquete para compilar (`AutoClipAI_v2.1.0-fuente-para-compilar.zip`)
   a tu PC Windows y descomprímelo. Verifica el hash con `SHA256SUMS.txt`.
2. Ejecuta `INSTALAR.bat` y espera a "Instalación terminada".
3. Ejecuta `BUILD_EXE.bat` y espera a "COMPILACIÓN TERMINADA". Tarda
   varios minutos. El script comprueba Python 3.11, 5 GB libres,
   localiza ffmpeg/ffprobe para incluirlos, instala PyInstaller 6.22.3
   fijado, compila en una carpeta y verifica el resultado (exe, stub,
   tema, ffmpeg incluido, que no haya .py en claro, prueba de arranque).
4. El producto es la carpeta `dist\AutoClipAI\` completa. Comprímela
   (ZIP) y entrégala al comprador. El ZIP con el código fuente NO es
   el producto: nunca lo envíes a un comprador.
5. Haz la lista de verificación de abajo en otro PC o con otro usuario
   de Windows antes de vender el primer .exe.

Qué NO se puede verificar en Linux (esta máquina) y debe probarse en
Windows: que PyInstaller compile sin errores, que el .exe arranque
Streamlit y abra el navegador, que la interfaz responda (cada clic
re-ejecuta la app), que el monitor de directo y el video publicado
funcionen reinvocando el .exe, que el ffmpeg incluido se use sin
instalar nada, y que la primera descarga del modelo Whisper funcione.

## Instalación limpia para el comprador

Haz esto en un PC (o usuario de Windows) que nunca haya tenido
AutoClip AI instalado, con el .exe final:

1. Copia la carpeta `dist\AutoClipAI\` (o su ZIP) y descomprímela.
2. Doble clic en `AutoClipAI.exe`. Debe abrirse una ventana de consola
   y luego el navegador en http://127.0.0.1:8501 con la app. No cierres
   la consola: cerrarla detiene la app.
3. La app debe abrir sin errores de salud (si falta algo, lo dice en
   español en vez de abrir rota).
4. Prueba gratis: genera clips de un video publicado corto. Deben
   salir 3 clips. El cuarto intento debe bloquearse con "Prueba
   terminada, introduce tu clave".
5. Activa la licencia: copia el código de equipo que muestra la app,
   genera la clave con `tools/make_license_key.py` (ver abajo), pega
   email y clave, pulsa Activar. Debe decir "Licencia activada".
6. Genera 1 clip más con la licencia activa. Debe salir sin límite.
7. Comprueba la galería: los clips generados se ven y se descargan, y
   la cola para Facebook genera el manifiesto del día para tu página
   de Facebook.
8. Cierra el navegador y la consola, vuelve a hacer doble clic: la
   licencia y los clips siguen ahí.

## Cómo activar la licencia (comprador)

En la app, abre "Activar licencia", copia tu código de equipo y
envíalo al vendedor con tu email de compra. El vendedor te devuelve
una clave: pega el email y la clave y pulsa Activar. La clave solo
sirve en ese equipo; si cambias de PC, pide una clave nueva.

## Cómo generar claves (vendedor)

Todo se hace en esta máquina (Linux), nunca en el paquete de venta:

1. Una sola vez: `python3 tools/make_license_key.py --generate-keypair`
   (ya hecho para v2.1.0; la privada está en `tools/seller_private.pem`,
   haz copia privada: sin ella no hay más licencias).
2. El comprador te pasa su email y su código de equipo (lo muestra la
   app en "Activar licencia").
3. `python3 tools/make_license_key.py --email cliente@ejemplo.com --machine-hash <código>`
   e envíale la clave que imprime.
4. Para tu propio PC, usa `--show-machine-hash` en ese PC (o el código
   que muestra la app) y emite tu clave igual que a un comprador. La
   clave de prueba de `tools/test_license_owner.txt` es SOLO para
   pruebas y no sirve en un PC real.

Validación: 152 pruebas automatizadas superadas (110 anteriores + 42
nuevas: licencia, salud, instalación, empaquetado .exe y arranque),
ejecutadas en el entorno virtual con las dependencias fijadas
(numpy 2.3.5, streamlit 1.67.0, faster-whisper 1.2.1, yt-dlp
2026.11.23, psutil 7.2.2, Pillow 13.0.0).

---

# AutoClip AI v2.0.47 — Medición del desfase en cada clip

A petición del usuario: después de 2 o 3 clips bien sincronizados, los demás salían mal. La causa es que el desfase no es fijo: va creciendo (deriva) mientras dura el directo, y la herramienta solo lo medía una vez por intervalo. Volver a medir el mismo archivo del intervalo no sirve, porque esa medida lee el inicio del archivo y siempre da el mismo número; tampoco hace falta reiniciar el proceso, porque eso cortaría la captura del directo.

Ahora cada clip mide su propio desfase en el momento exacto donde está, a partir del contenido (los inicios de sonido contra los inicios de movimiento), y se corrige con su propio valor. La misma corrección se aplica al audio que transcribe Whisper y al de la exportación, para que los subtítulos queden alineados con el audio corregido. No se toca la corrección del intervalo ni el ajuste manual: la del clip se suma a esas dos.

Seguro contra mediciones malas: la medida se hace en dos mitades del clip y solo se aplica si las dos coinciden (dentro de 0,2 s) y la correlación es suficiente; si no, el clip sale solo con la corrección del intervalo, como antes. La corrección por clip está topada en 0,6 s y no se aplica por debajo de 0,08 s. Se puede desactivar poniendo `"per_clip_sync": false` en `preferences.json` (por defecto está activado).

Honestidad sobre el límite: en escenas con varias personas, gestos y cambios de cámara la medición no es fiable y el seguro la descarta — en el clip real que el usuario envió para probar, la función devuelve "sin lectura" en vez de corregir mal. En esas escenas sigue mandando el ajuste manual de audio (pendiente de que el usuario elija 250, 350 o 500 ms con las versiones de prueba). La medición funciona donde hay un hablante claro a cámara y el desfase es estable dentro del clip.

Para aplicar: detener el monitor, instalar esta versión y volver a iniciar la captura. Los clips ya exportados no cambian.

Validación: 110 pruebas automatizadas superadas (107 anteriores + 3 nuevas: la medida encuentra un desfase de 0,4 s metido en el contenido con el contenedor limpio, rechaza lecturas no fiables — ventana corta y fuente silenciosa — y el proceso completo exporta en sincronía un clip de una fuente con desfase y lo deja como estaba con la función apagada). El signo de la medida se verificó con fuentes sintéticas: audio tarde 0,4 s → +0,40; audio adelantado 0,4 s → −0,40; en fase → 0,00.

---

# AutoClip AI v2.0.46 — Idea completa: el clip termina donde termina la idea

A petición del usuario: había clips que se cortaban en medio de algo importante — una frase a medias, una reacción que no se veía, una acción que quedaba a medias. El problema era que el intervalo se elegía por segundos fijos: el arranque en el pico y el recorte de silencios dejaban los bordes en cualquier punto, sin mirar qué se estaba diciendo, viendo o haciendo.

Ahora, al elegir cada intervalo, la herramienta analiza el contexto y deja la idea completa:

- **Lo que se habla:** antes de exportar, transcribe un poco más allá del intervalo (5 s antes y 15 s después) y mueve los bordes a las frases de Whisper. Si el corte cae en medio de una frase, el final se extiende hasta que esa frase termina, y sigue mientras la siguiente frase empiece en menos de 1 s (una idea que fluye entre pausas cortas). El inicio retrocede hasta el comienzo de la frase que se cortó, cuando está a menos de 10 s.
- **Lo que se ve o se hace:** si las palabras terminan pero el momento no — movimiento intenso o un sonido repentino (risas, aplausos, exclamación) — el final sigue la acción. Sin habla, las señales de audio y movimiento son todo el contexto: el clip se extiende mientras hay actividad y se detiene en la pausa.
- **Lo que no estira el clip:** una música de fondo constante no cuenta como "el momento sigue", así que no alarga todos los clips hasta el tope. Y hay topes: como mucho 15 s más allá del final original y 60 s de clip en total; si una frase es más larga que el tope, el clip toma lo que cabe.
- **Sin transcripción también funciona:** si los subtítulos y los títulos por audio están apagados, el ajuste se hace solo con las señales. Se puede desactivar por completo poniendo `"complete_idea": false` en `preferences.json` (por defecto está activado).

Honestidad sobre el límite: la herramienta no "entiende" la idea como una persona. Lo que hace es oír dónde empieza y termina cada frase y esperar a la pausa, en vez de cortar en un segundo fijo. En ideas muy largas o sin pausas claras, el tope de 60 s sigue mandando.

Para aplicar: detener el monitor, instalar esta versión y volver a iniciar la captura. Los clips ya exportados no cambian; los nuevos intervalos ya salen con la idea completa. La transcripción de cada clip tarda un poco más (hasta ~20 s extra de audio por clip).

Validación: 107 pruebas automatizadas superadas (94 anteriores + 13 nuevas: 12 de lógica de bordes y 1 de extremo a extremo que comprueba que un clip de 20 s cortado en medio de una frase se exporta con la frase completa, ~30,3 s).

---

# AutoClip AI v2.0.45 — Sin texto gancho, subtítulos amarillos y más grandes

A petición del usuario: el título quemado arriba del video (el gancho de la v2.0.42) ya no aparece. Se quitó el filtro `drawtext` del gancho de la exportación y se eliminó su código (buscar la fuente, copiarla y partir el título en líneas), que ya no se usa.

Los subtítulos se quedan, rediseñados: ahora son amarillos (color primario `&H0000FFFF` en el estilo palabra por palabra) y más grandes, tamaño 140% en vez de 120% (a 1080 de ancho, unos 139 px en vez de 119 px), con el mismo borde negro y la misma zona segura de 400 px. Todo lo demás sigue igual: arranque en el pico, silencios recortados, 1080p, CRF 20 y audio a -14 LUFS.

Validación: 94 pruebas automatizadas superadas (97 anteriores − 4 del gancho eliminado + 1 nueva: subtítulos por defecto amarillos, grandes y palabra por palabra; y la de extremo a extremo ahora comprueba que la banda superior queda negra, sin gancho).

---

# AutoClip AI v2.0.44 — Gancho roto en Windows (exportación fallida)

El texto gancho de la v2.0.42 rompió todas las exportaciones en Windows: el filtro `drawtext` recibía la ruta `C:\Windows\Fonts\arialbd.ttf` y ffmpeg lee los dos puntos de `C:` como separador de opciones, así que abortaba la exportación entera. El monitor seguía capturando, pero no salía ningún clip (errores 07:57 y 09:59 del 2026-12-01 en `monitor.log`, diagnóstico "Error de procesamiento multimedia").

Corrección: la fuente ya no se pasa por ruta. Antes de exportar, `engine.stage_hook_font()` copia la fuente junto al clip con el nombre `hook-font.ttf` y el filtro usa solo ese nombre, sin letra de unidad, sin dos puntos y sin barras. Si la copia falla, el gancho se omite como antes y la exportación sigue. Reproducido en este equipo: la cadena antigua con `C\:` da exactamente el mismo error del registro del usuario y la nueva exporta en 1080x1920.

Para aplicar: detener el monitor, instalar esta versión y volver a iniciar la captura. Los intervalos que fallaron no dejaron clips y no se pueden recuperar; los nuevos intervalos ya exportan.

Validación: 97 pruebas automatizadas superadas (95 anteriores + 2 nuevas: la copia con ruta estilo Windows devuelve un nombre sin dos puntos ni barras, y la copia de una fuente inexistente devuelve None).

---

# AutoClip AI v2.0.43 — Borrado a las 24 h reparado + cola para Facebook

## Por qué los clips no se borraban

La lógica principal estaba bien (verificado: un clip de 25 h se borraba y uno de 1 h se quedaba), pero tenía cuatro agujeros:

- **Clips huérfanos:** solo se borraban los videos listados en `metadata.json`. Un clip sin entrada (exportación interrumpida, copia manual) no se borraba nunca. Ahora se barren por fecha de archivo.
- **Una fila mala bloqueaba la carpeta entera:** si una fila del `metadata.json` tenía la fecha ilegible, el `try/except` de todo el bloque saltaba el trabajo completo. Ahora cada fila se aísla y la fecha ilegible cae al barrido por fecha de archivo.
- **Quedaban restos:** al borrar el video quedaban `metadata.json` y los `editorial-*.json` en la carpeta, que parecía seguir llena. Ahora, cuando una carpeta queda sin videos, se borran sus restos y la carpeta misma.
- **Fallos silenciosos:** si Windows tenía el archivo bloqueado (en uso), el borrado fallaba sin decir nada y nadie se enteraba. Ahora `expire_clips()` devuelve cuántos se borraron y cuántos fallaron, la app avisa con un aviso cuando borra, y hay un botón manual "Eliminar clips de más de 24 h" en la galería que dice cuántos eliminó.

En este equipo no había clips de AutoClip que borrar (viven en el PC del usuario, no aquí); los `.mp4` antiguos encontrados en `imagine_media/` son de otros proyectos y no se tocaron. La corrección actúa al arrancar la nueva versión en su PC.

## Cola para Facebook

Nueva sección "Cola para Facebook" en la galería. El botón "Generar cola de hoy" arma la cola del día desde los clips de hoy con título y hashtags listos: el mejor clip (mayor puntuación) va a las 21:00 con la estrella ⭐, los demás llenan huecos cada ~90 minutos desde las 09:00 en orden de puntuación; los huecos ya pasados se saltan y los clips que no caben quedan pendientes. Cada entrada lleva su pregunta corta en inglés según el tipo de momento (Conversación, Reacción, Música, Acción, Escena), y el manifiesto `facebook-queue-<fecha>.json` se guarda junto a los clips con la hora local (Santo Domingo, UTC-4), la hora Unix para programar, el archivo y el texto. La programación se hace desde ese manifiesto con el conector de Facebook; la app no publica sola. Los clips son reales, sin etiqueta de contenido generado con IA.

Validación: 95 pruebas automatizadas superadas (83 anteriores + 6 nuevas de borrado + 6 nuevas de cola).

---

# AutoClip AI v2.0.42 — Modo automático viral

El usuario pidió aplicar todo lo recomendado para viralidad, aunque hubiera que quitar funciones. La Configuración desapareció: ya no hay ajustes manuales, el video siempre sale en el mejor formato para Reels.

- **Formato automático:** siempre vertical 1080x1920 para Reels (el horizontal rinde peor en el feed), recorte central, clips de 30 a 45 s en directo y de 45 s en videos publicados. Sin elección de perfil, duración, estilo, marca de agua ni logo: video limpio.
- **Arranque en el pico:** el clip empieza en el segundo de mayor energía (audio + movimiento), y si el mejor fotograma de ese momento está a menos de 2 s, arranca en él, así que el primer fotograma es el mejor. Con guarda de 15 s mínimos.
- **Texto gancho:** el título del clip se quema en pantalla los primeros 3 s, arriba y en grande (2 líneas como máximo). Si no se encuentra una fuente en negrita (Arial en Windows, DejaVu en Linux), se omite sin fallar la exportación.
- **Subtítulos para ver sin sonido:** estilo palabra por palabra por defecto, tamaño 120% y margen inferior de 400 px en vertical, por encima de la zona donde Facebook pone la descripción y los botones.
- **Calidad:** siempre 1080p (se eliminó el modo rápido de 720p), CRF 20 en vez de 23, y audio normalizado a -14 LUFS en una sola pasada (solo en la exportación, la transcripción no cambia).
- El retraso de audio calibrado se conserva desde `preferences.json` (ya no tiene control en pantalla; si hay que cambiarlo, se ajusta el valor guardado). El título se calcula antes de exportar para poder quemarlo como gancho y usarlo en el nombre del archivo.

Validación: 83 pruebas automatizadas superadas (76 anteriores + 7 nuevas: inicio en el pico, líneas del gancho, fuente, miniatura por rango, y una de extremo a extremo que comprueba 1080x1920 con los ajustes antiguos de rápido/económico, audio a -14 LUFS y texto gancho visible en el primer segundo y ausente a los 5 s).

---

# AutoClip AI v2.0.41 — Miniaturas inteligentes

La miniatura ya no es el fotograma del segundo 1, que muchas veces era negro o vacío:

- Nuevo `studio.best_frame_time()`: muestrea el clip a 2 fotogramas por segundo en baja resolución y puntúa cada fotograma por detalle (textura), exposición (ni muy oscuro ni quemado) y movimiento contra el fotograma anterior. El negro del inicio, los destellos blancos y los fotogramas estáticos puntúan ~0, así que la miniatura cae en un fotograma con contenido real. Solo señales visuales, sin modelos nuevos.
- `thumbnail()` usa ese instante, con vuelta al segundo 1 si algo falla. El comportamiento de caché no cambia: si el clip ya tiene su .jpg, se conserva; borrando el .jpg se regenera con la elección inteligente.

Validación: 76 pruebas automatizadas superadas (71 anteriores + 5 nuevas: fotograma con detalle frente a inicio negro, rechazo de destello blanco, video todo negro, archivo inexistente y miniatura 320x320 real).

---

# AutoClip AI v2.0.40 — Recorte de silencios

Cada clip ahora empieza en la acción y no se arrastra al final:

- Nuevo `smart.trim_silence()`: un segundo cuenta como activo si su audio llega a nivel de conversación (≥25, la banda de voz que ya usa la detección) o su movimiento llega al umbral (≥20). El corte deja medio segundo de margen a cada lado para no empezar a media palabra, y se aplica antes de la deduplicación, así que la transcripción, los subtítulos, el título y la ventana exportada usan el mismo recorte.
- Seguridad: si toda la ventana está en silencio no se recorta nada, y si el recorte dejaría un clip de menos de 15 s tampoco se aplica (no se crean clips por debajo de la duración mínima de la app).
- Nuevo ajuste "Recortar silencios al inicio y al final" en Configuración (activado por defecto, guardado en `preferences.json`); apagarlo devuelve el comportamiento anterior. Vale para directos y para videos publicados.

Validación: 71 pruebas automatizadas superadas (62 anteriores + 9 nuevas: 8 de la lógica de recorte y una de extremo a extremo con una fuente de 30 s con 5 s de silencio en cada borde — el clip sale de 18 s, de 6,5 a 24,5 s, y con el ajuste apagado sale entero de 30 s).

---

# AutoClip AI v2.0.39 — Títulos y hashtags desde lo que ocurre en el clip

Antes los títulos solo describían números de movimiento ("Movimiento intenso...") y el título desde la transcripción solo existía si los subtítulos estaban activados. Ahora el título se genera desde el contenido del clip ya exportado:

- Nuevo módulo `moment.py`: clasifica lo que ocurre en la ventana (Conversación, Reacción, Música, Acción o Escena) a partir de su transcripción y de sus señales de audio y video. Con palabras, el título es la frase central de lo que se dice en el clip; sin palabras, es un título del evento observado (risas/aplausos, música y baile, acción), con variante para el mejor clip de la tanda y sufijo mm:ss para no repetir títulos.
- Los hashtags combinan las palabras clave de la frase elegida con etiquetas del evento (#Conversación, #Reacción, #Risas, #Música, #Baile, #Acción, #EnVivo), sin duplicados, máximo 8. La descripción dice el evento y la evidencia (sonido, picos de audio, movimiento, densidad de voz), sin inventar actividades.
- Nuevo ajuste "Títulos desde el audio aunque no haya subtítulos" (activado por defecto): transcribe cada fragmento solo para titularlo, aunque los subtítulos estén apagados. Los subtítulos quemados solo se generan si están activados. Cuesta unos segundos más por clip (una pasada de Whisper).

Validación: 62 pruebas automatizadas superadas (53 anteriores + 9 nuevas: clasificación de los 5 eventos, títulos desde señales, unicidad y títulos de videos publicados). Sin cambios en la selección de momentos ni en la codificación.

---

# AutoClip AI v2.0.38 — Ajuste manual de sincronía de audio

El arreglo de v2.0.36 solo corrige desfases visibles en las marcas de tiempo. Un clip real de 120 s generado con v2.0.37 seguía desincronizado y al medirlo el archivo estaba limpio por dentro (desfase de contenedor -0,01 s, sin deriva ni huecos, 3600 fotogramas exactos): el desfase viene metido en las muestras, porque la fuente en directo ya llega así, y ningún ffprobe lo ve. Medido por regiones (movimiento de la boca contra la voz, 12 tramos): los 12 coinciden en que el audio va adelantado, entre 0,10 y 0,35 s, centro ~0,25 s, aunque la correlación es débil en este tipo de escena.

- Nuevo ajuste en Configuración: "Retraso de audio (ms)", de -2000 a +2000, guardado en `preferences.json` (0 por defecto, sin cambio de comportamiento). Positivo retrasa el audio (voz antes que los labios); negativo lo adelanta. Se aplica en la exportación (`adelay`/`atrim`) y también en el fragmento que transcribe Whisper, para que los subtítulos queden alineados con el audio corregido. Vale para directos y para videos publicados.
- `engine.delay_filter()` con sus pruebas, y `worker.process()` compone el ajuste manual con la corrección automática medida.

Validación: 53 pruebas automatizadas superadas (51 anteriores + 2 nuevas: el filtro de retraso y la exportación completa con +350 ms y -300 ms, medidos desde el contenido). Calibración pendiente: el usuario debe elegir entre las versiones de prueba del clip real (audio retrasado 200/350/500 ms, en `your_files/autoclip-ai/sync-calib/`) y poner ese valor en el ajuste. Los clips son metraje real, así que no llevan la etiqueta de contenido generado con IA.

---

# AutoClip AI v2.0.37 — Detección y momentos en los cortes

- **Momentos perdidos en los cortes (en vivo):** un momento que empezaba cerca del final de un intervalo nunca podía formar un clip completo ahí, así que se perdía. El monitor ahora arrastra los últimos `lo` segundos del intervalo anterior al siguiente (`worker.overlap_tail`, concatenación sin recodificar) y `process()` descarta los fragmentos que repiten más del 25% de un clip ya exportado (`spans`, con tiempo absoluto), así que el momento se exporta una vez, no dos. Si la concatenación sale con las marcas de tiempo dañadas (p. ej. mezclar .mkv con .mp4), se descarta y se procesa el intervalo solo, como antes.
- **Detección:** `smart.events()` ahora suma densidad de voz (segundos a nivel de conversación, no silencio ni ruido constante) y picos de audio (subidas bruscas: risas, exclamaciones, aplausos), hasta +10 puntos cada uno, con el total limitado a 100. La detección automática del perfil usa el percentil 90 en vez del 75, para que un momento sonoro que ocupa solo una parte de un video largo y silencioso se puntúe como sonoro y no se entierre con los pesos de movimiento.
- **Videos publicados:** `published.choose_windows()` ya no obliga un clip por cada partición igual del video; todas las ventanas compiten en un ranking global y se quedan las de mayor actividad que no se solapen. Un video con dos grandes momentos en la primera mitad ya no saca un clip flojo de la segunda mitad solo por rellenar.

Validación: 51 pruebas automatizadas superadas (43 anteriores + 8 nuevas: solape, duplicados, densidad de voz, picos, momento sonoro escaso y ranking global), incluido el caso reproducido: un momento en el segundo 28-42, a caballo del corte en el 30, que antes se perdía y ahora se exporta una vez. No se ha validado una transmisión real en Windows. Coste: cada intervalo analiza unos `lo` segundos extra y hace una concatenación rápida sin recodificar.

---

# AutoClip AI v2.0.36 — Corrección de sincronía audio/video

Corrige el problema reportado: algunos clips salían con el audio desfasado. Causa verificada con un video sintético de destellos + pitidos: cuando la fuente trae el audio desplazado (las pistas separadas de DASH/HLS suelen empezar en marcas de tiempo distintas), la captura lo toleraba hasta 1,5 s y la exportación lo reproducía tal cual — en la prueba, +0,79 s en el clip. El `-ss` de la exportación y el `aresample=async=1000` no lo corregían.

- `engine.av_offset()`: mide el desfase (inicio de audio menos inicio de video) con ffprobe.
- `engine.normalize_sync()`: tras cada captura y tras cada descarga de video publicado, remezcla el archivo en su sitio (copia de streams, sin recodificar) retrasando la pista adelantada con `-itsoffset`, y verifica que el desfase quede por debajo de 0,15 s. Archivos ya sincronizados no se tocan. Desfases mayores de 1,5 s se siguen rechazando.
- `worker.process()`: mide el desfase de la fuente una vez y lo aplica también en la exportación (`atrim` si el audio va tarde, `adelay` si va pronto) y en el fragmento de Whisper, para que los subtítulos queden alineados con el audio corregido. El monitor avisa cuando corrige un desfase.
- `aresample=async=1000` pasa a `async=1` en la exportación, para que el remuestreador no estire el audio persiguiendo marcas de tiempo malas. En la captura se mantiene `async=1000` para los huecos de HLS en directo.
- Nuevas pruebas en `test_sync.py` (7): miden el desfase desde el contenido (destello/pitido), no solo desde los tiempos de inicio, y cubren audio tarde, audio pronto, MP4 y MKV, rechazo de desfase enorme y la exportación completa con `process()`.

Validación: 43 pruebas automatizadas superadas (36 anteriores + 7 nuevas), incluido el caso reproducido: de +0,79 s a menos de 0,05 s. Verificado también con marca de agua. No se ha validado una transmisión real en Windows. Limitación: los clips ya exportados con el desfase no se pueden corregir automáticamente desde el archivo, porque el desfase quedó dentro de las muestras y no en los tiempos de inicio.

---

# AutoClip AI v2.0.35 — Limpieza de código muerto y más pruebas

Sin cambios de comportamiento. Eliminados, tras verificar con grep/AST que nada los usaba: `discovery.py` y `universal.py` completos; `engine.candidates()`; `worker.metadata()` y `TOPICS`; `studio.metrics()`, `studio.score()` y `studio.bundle()`; `visual.score_chip()` y su CSS `.ac-score`; `smart.agenda_now()`, `smart.CATEGORIES` y el bonus de agenda (+15) en `smart.events()` — `active_event` ya siempre era `''`, así que la puntuación no cambia. Limpieza de imports sin uso en `app.py`, `worker.py`, `engine.py`, `smart.py`, `studio.py` y `editorial_history.py` (`app.py` ahora importa `ThreadPoolExecutor` directamente de `concurrent.futures`).

Nuevas pruebas: `test_smart.py` (detección por movimiento/sonido, perfil Podcast, escaneo real con FFmpeg), `test_editorial.py`, `test_engine.py` (formato ASS y `stamp()`) y `test_cleanup.py` (guarda que lo eliminado no vuelva). Los tests nuevos usan stubs de `psutil`/`faster-whisper` cuando no están instalados, para poder correr sin el entorno completo.

Validación: 36 pruebas automatizadas superadas (14 de la base + 22 nuevas). No se ha validado una transmisión real en Windows. Los archivos eliminados quedan en la papelera de recuperación 30 días por si hace falta restaurarlos.

---

# AutoClip AI v2.0.34 — Captura local sin cuotas

Base restaurada: v2.0.30. Se elimina la programación por hora de v2.0.32–33 y el limitador preventivo de v2.0.31. Se conserva el monitor por intervalos, con el límite interno original de clips por captura (preferencia live_limit, por defecto 1), sin cupos horarios ni pausas por cuota. Se conserva la detención ante restricciones de acceso de la fuente. Sin créditos, pagos ni cuentas.

Se mantienen biblioteca simplificada, mejoras opcionales de calidad, configuración persistente y ajustes independientes de videos publicados. Detén la aplicación antes de actualizar. Conserva .venv, clips, logos y preferences.json. No ejecutes ACTUALIZAR.bat si las dependencias funcionan. Los archivos hourly.py, test_hourly.py y request_guard.py de versiones previas no son necesarios; puedes retirarlos si existen. No se requiere eliminar datos de clips.

Validación: 14 pruebas automatizadas de la base superadas. No se ha validado una transmisión real en Windows.

---

# AutoClip AI v2.0.30 — Calidad y biblioteca

- Base: v2.0.29.1. Motor de captura y exportación original sin cambios.
- Biblioteca se actualiza cada diez segundos si no hay un clip abierto.
- Recuperación editorial de clips sin voz transcrita: un trabajo a la vez, iniciado cuando no hay captura ni video publicado activos. Si se inicia una captura durante ese trabajo, puede coincidir temporalmente. Usa el algoritmo extractivo existente, no IA generativa.
- Abrir un clip > Mejorar calidad de descarga: copia opcional a 720p, 1080p o 1440p, nitidez suave y normalización del volumen. No altera el original, ni recupera detalle perdido. Se prepara en memoria, no amplía la conservación de 24 horas. Disponible al detener el monitor.
- No se modifica el FPS original del clip. La escala conserva las proporciones.
- Pendientes: limitador global de consultas, cuotas por hora, seguimiento facial, IA generativa y pruebas de YouTube/Streamlit en Windows.
- Conservar .venv, clips, logos y preferences.json. No ejecutar ACTUALIZAR.bat si ya funciona.
- Pruebas: python -m unittest discover -v (14 pruebas, incluidas exportaciones reales mediante FFmpeg).

# AutoClip AI v2.0.27 — Videos publicados

Base funcional: v2.0.3. Motor de captura, worker, subtítulos, dependencias y scripts de instalación sin cambios. Interfaz recuperada de v2.0.12: encabezado, colores, carrusel y descarga directa. La puntuación se oculta, pero se mantiene el umbral interno original de 65 y máximo de 5 momentos por intervalo para no alterar el motor. Se conserva la captura por intervalos. La cuota por hora y la duración de sesión se posponen hasta validar la captura real.

Prueba en una carpeta independiente con las mismas dependencias de la instalación funcional. No ejecutes ACTUALIZAR.bat para esta comparación. Utiliza contenido autorizado.

---

# AutoClip AI v2.0.3 — edición local minimalista (beta)
Windows 10/11, Python 3.11 de 64 bits, FFmpeg/FFprobe. Para actualizar, detén el monitor y cierra la aplicación, extrae este ZIP sobre la instalación anterior conservando .venv y clips. Ejecuta INICIAR.bat. Para una instalación nueva ejecuta INSTALAR.bat primero. ACTUALIZAR.bat actualiza dependencias existentes si fuese necesario.

Nuevo proyecto: pega un enlace autorizado. El tipo de fuente se detecta mediante yt-dlp; también puedes seleccionar Directo o Video publicado manualmente. Los videos publicados se admiten desde YouTube. Los directos compatibles incluyen YouTube, Twitch, Kick y TikTok experimental, además de URL multimedia HLS/RTMP. No hay carga de archivos de video; la carga de imagen permanece exclusivamente para la marca de agua.

Todos los apartados aparecen en una sola página. La configuración es plegable. No se muestra el monitor de recursos; la regulación inteligente continúa activa internamente. El aviso de permisos sustituye las casillas repetidas: iniciar la captura o habilitar la captura automática implica confirmar que se cuenta con autorización. No se verifican derechos automáticamente. Agenda eliminada. La detección adapta los pesos de movimiento y sonido sin clasificación semántica. No se incluye CLIP, Ollama ni editor. Los títulos editoriales reutilizan la transcripción existente cuando está disponible. No se garantiza viralidad.

Subtítulos: modelo Whisper Small multilingüe cuando hay 4 GiB disponibles, Base si hay menos. Puede descargar Small (aprox. 466 MB) al primer uso; no es CLIP. Detección de idioma por fragmentos con voz y fijación por fuente cuando hay evidencia suficiente. Idioma original manual opcional en Configuración. Sin traducción, filtrado de segmentos dudosos y marcas temporales de palabras. Solo transcribe clips seleccionados. Puede omitir palabras o clips con idioma incierto; no garantiza precisión con ruido, acentos o voces superpuestas. Para fuentes realmente multilingües, el idioma fijo puede perder precisión. Ejecuta ACTUALIZAR.bat si necesitas actualizar faster-whisper.

Los clips y miniaturas caducan tras 24 horas; descarga fuera de clips lo que quieras conservar. La aplicación escucha solo en localhost por defecto. No hay cuentas ni pagos. Usa solo contenido autorizado. Las capturas por intervalos pueden perder momentos; FFprobe rechaza archivos inválidos, pero no garantiza sincronización labial. No se ha probado la transmisión ni la interfaz completa en Windows.

## v2.0.21
Captura original intacta. Cola temporal de seis archivos, sin espera por porcentaje de CPU. La RAM superior al 95% todavía pausa el análisis. Por defecto un clip como máximo por captura en directo y exportación rápida (720x1280 para 9:16, Whisper Base); ambos configurables. La cola no es persistente y puede llenarse si la producción supera el procesamiento. No actualizar dependencias durante la comparación.

## v2.0.22
Títulos, hashtags y descripción se asignan solo a metadatos después de la exportación. Sin transcripción adicional ni nuevas dependencias. Si se desactivan subtítulos o no hay texto fiable, se emplean títulos generales. La fuente se usa cuando ya existe en la configuración; el monitor manual no consulta nombres adicionales. Se evita repetir títulos dentro de cada lote cuando hay alternativas. Los archivos MP4, la cola, el filtrado y los motores multimedia no se modifican. Los clips existentes conservan sus títulos.

## v2.0.23
Títulos extractivos: elige una frase central por relevancia respecto a la transcripción completa, sin plantillas de temas. Hashtags proceden de esa misma frase; si no hay suficientes términos relevantes se generan menos de cuatro. No es un modelo generativo ni garantiza una paráfrasis editorial. Los nuevos clips aprovechan la transcripción existente. En Biblioteca > Actualizar títulos y hashtags de clips guardados, regenera los textos de todos los momentos todavía disponibles. Opcionalmente transcribe el audio de clips sin texto con Whisper Base (puede descargar el modelo si no está en caché). Detén el monitor para hacerlo. Los cambios se guardan en archivos editoriales separados, sin tocar MP4 ni metadata.json originales ni cambiar la caducidad de 24 horas. Las ediciones manuales se reemplazan al regenerar explícitamente. No hay dependencias nuevas. Mantén la carpeta clips y no ejecutes ACTUALIZAR.bat.

## v2.0.24
La biblioteca recalcula títulos antiguos con texto disponible y muestra pendientes si falta voz. La regeneración analiza audio por defecto incluso si el texto anterior es insuficiente. El reconocimiento editorial no necesita marcas por palabra. No cambia el motor multimedia.

## v2.0.25
Los botones de análisis editorial y regeneración de biblioteca están disponibles durante la captura. El reconocimiento editorial usa un hilo CPU; puede competir por recursos. No se modifica la generación de clips.

## v2.0.26
La configuración se guarda automáticamente en `preferences.json` (duración, subtítulos, idioma, destinos, encuadre, calidad rápida, máximo de clips por captura, marcas de agua, intervalo manual y favoritos, búsqueda automática y frecuencia). La imagen permanece en `logos/`; conserva ambas rutas al actualizar. El inicio automático de capturas por favoritos no se reactiva por sí solo al reiniciar, por seguridad. El monitor lee la configuración justo antes de iniciar cada captura y adjunta una copia a la tarea en cola. Los intervalos iniciados y los trabajos pendientes conservan sus ajustes originales. Si se quitan todos los destinos, un monitor ya iniciado usa los destinos de inicio; selecciona al menos uno para iniciar uno nuevo. No cambia la URL de una sesión activa. Motor de captura y exportación, subtítulos y editorial conservados. Pruebas de persistencia y snapshots: `python -m unittest test_preferences`. No probado con interfaz Streamlit ni transmisión real en Windows.

## v2.0.27
En Video publicado (o detección automática si la fuente es un video publicado), elige entre 1 y 30 clips de 15–180 segundos y exportación rápida opcional. Se guardan en preferences.json, independientes de los directos. Se descarga el video completo y se analiza una vez; se elige un fragmento de duración fija por sección, sin superposición ni umbral mínimo. La cantidad puede ser menor si el video es corto o falla una exportación. La exportación rápida reduce resolución y usa Whisper Base; no modifica el motor de captura en vivo.

## v2.0.28 — Transición entre modalidades
El procesamiento de videos publicados se ejecuta en un proceso independiente que termina antes de permitir una nueva captura. El monitor consulta el estado real del proceso y libera su archivo de registro al terminar. No se modifica engine.py ni el algoritmo de selección/exportación de worker.py; únicamente se robustece la escritura de JSON. Diagnóstico: monitor.log y published.log. Pruebas: python -m unittest test_preferences test_published test_session_control. Las pruebas de transición usan procesos hijos simulados; falta validar YouTube y Streamlit en Windows.

## v2.0.28.1 — Ajustes visibles por modalidad
Los ajustes de video publicado solo aparecen al seleccionar Video publicado. La detección automática conserva los ajustes guardados. El motor y el control de sesiones no cambian.

## v2.0.28.2 — Diagnóstico de intervalos
Se conserva engine.py sin cambios. El monitor registra categorías seguras de error en monitor.log, distingue intervalos sin momentos elegibles y aumenta el intervalo efectivo si es menor que la duración mínima de clip. No se actualizan dependencias. Las pruebas son locales de lógica; no se ha verificado una fuente real de YouTube.

## v2.0.28.3 — Recuperación de intervalos
Se restaura worker.py íntegramente desde v2.0.27 y el comando original de lanzamiento del monitor, sin desconectar stdin. engine.py y preferencias no cambian. Se conserva el proceso independiente de video publicado, el estado real del monitor y sus ajustes exclusivos. No se modifica automáticamente el intervalo elegido. Las pruebas de sesión son simuladas; falta validar la captura real en Windows. No ejecutar ACTUALIZAR.bat durante la comparación. Mantener copia de la instalación anterior.

## v2.0.28.4 — Diagnóstico y bloqueos Windows
Reintentos de escritura atómica de estado, limpieza tolerante a bloqueos y registro de excepciones con etapa y ubicación, omitiendo líneas de red sensibles. Motor de captura y comandos de exportación sin cambios. El error multimedia de la última sesión no se puede identificar con el registro anterior; si persiste, enviar las nuevas entradas de monitor.log.

## v2.0.28.5 — Actualización de controles al finalizar el monitor
El fragmento de estado solicita una actualización completa de la interfaz cuando cambia la actividad real del proceso. Al detener un directo se espera el cierre de los trabajos pendientes y se habilita Generar clips automáticamente. No cambia el motor multimedia.

## v2.0.28.6 — Restricciones de acceso
Detiene reintentos de captura ante HTTP 429, verificación antibot o rechazo HTTP 401/403. No elimina restricciones de YouTube. Sin cambios en la exportación.

## v2.0.29 — Simplificación inicial
Una sola entrada de enlace, selección Directo/Video publicado, sin consultas automáticas de favoritos, sin selector de destinos (una exportación vertical Facebook Reels), intervalo y cantidad por captura conservados internamente según preferencias. Monitor reducido. No se modifica el motor ni la exportación. Aún no se implementa límite horario global, clips por hora ni análisis editorial automático. Pruebas: 12 unittest y exportación local de dos MP4 720x1280 con audio, sin Whisper. Interfaz Windows/YouTube pendiente.
