# AutoClip AI

Genera clips verticales listos para Reels y TikTok desde directos
y videos publicados. Código abierto (MIT), gratis y sin cuentas.

## Qué hace

- **Directos:** captura un directo de YouTube, Twitch, Kick o TikTok
  por intervalos y exporta los mejores momentos en vertical
  1080x1920, de 30 a 45 segundos.
- **Videos publicados:** toma un video de YouTube y genera de 1 a 30
  clips de 45 segundos, sin superponerlos.
- **Automático:** detecta los momentos por movimiento y sonido,
  arranca cada clip en su pico de energía, recorta los silencios
  de los bordes y completa la idea (no corta frases a la mitad).
- **Listo para publicar:** subtítulos palabra por palabra, amarillos
  y grandes, en zona segura; título y hashtags sacados de lo que
  se dice en el clip; audio normalizado a -14 LUFS; miniatura
  inteligente; y una cola para Facebook con el mejor clip del día.

La detección es automática y aproximada (movimiento + sonido, no
entiende el contenido como una persona). Revisa los clips antes de
publicarlos.

## Requisitos

- Windows 10/11 de 64 bits
- Python 3.11 (el instalador te avisa si no lo tienes)
- FFmpeg y FFprobe (el instalador los pone con winget)
- 5 GB libres, internet (la primera descarga del modelo de voz)

Sin cuentas, sin suscripción, sin servidores: todo corre en tu PC.
Los clips se eliminan automáticamente a las 24 horas; descarga los
que quieras conservar.

## Instalación

1. Descarga el código (o clona el repo).
2. Ejecuta `INSTALAR.bat`: crea el entorno virtual, instala las
   dependencias fijadas en `requirements.txt` y verifica que todo
   funciona.
3. Ejecuta `INICIAR.bat`: se abre en tu navegador (solo en tu PC,
   `127.0.0.1`).
4. Pega el enlace del directo o del video y pulsa Generar clips.

Para actualizar dependencias sin sorpresas: `ACTUALIZAR.bat`
(siempre con las versiones fijadas, nunca con upgrades libres).

## Uso

- **Directo:** elige "Directo", pega el enlace y pulsa
  "Conectarse al directo". El monitor captura por intervalos y la
  galería se llena sola.
- **Video publicado:** elige "Video publicado", pega el enlace de
  YouTube y elige cuántos clips quieres.
- **Cola para Facebook:** en la galería, "Generar cola de hoy" arma
  la cola del día (mejor clip a las 21:00, los demás cada ~90 min)
  y guarda el manifiesto `facebook-queue-<fecha>.json` junto a los
  clips. La app no publica sola: tú programas desde ese manifiesto.

Solo usa contenido que tengas derecho a usar. Generar un clip no
te da derechos sobre el video original.

## .exe opcional

Si prefieres no instalar Python, `BUILD_EXE.bat` compila un .exe
para Windows con PyInstaller (solo una conveniencia para quien
quiera su propio ejecutable; no es protección ni producto, el
código fuente es el proyecto). Necesita Python 3.11, FFmpeg y
varios minutos. Ver "Compilar el .exe en Windows" en `LEEME.md`.

## Cómo contribuir

Ver `CONTRIBUTING.md`. En resumen: abre un issue antes de un cambio
grande, haz tu cambio en una rama, corre las pruebas
(`python -m unittest discover`) y envía el pull request con una
descripción clara de qué cambia y por qué.

## Donaciones

AutoClip AI es gratis y se sostiene con donaciones. Si te sirve,
puedes apoyar su desarrollo:

- GitHub Sponsors: https://github.com/sponsors/bryan26e
- PayPal: [donar](https://www.paypal.com/donate/?business=danielbarrios0826@gmail.com&currency_code=USD)

## Licencia

MIT — ver `LICENSE`. Copyright (c) 2026 Bryan Daniel Mendez Barrios.

## Límites honestos

- La medición de desfase audio/video por clip no es fiable en
  escenas con mucha gente y cambios de cámara: en esos casos no
  corrige nada en vez de corregir mal.
- La validación en stream real de Windows sigue pendiente para las
  últimas versiones.
- Las plataformas cambian: un directo puede dejar de capturarse si
  YouTube, Twitch, Kick o TikTok cambian su acceso.
