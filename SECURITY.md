# Política de seguridad — AutoClip AI

## Cómo reportar una vulnerabilidad

Si encuentras un problema de seguridad, **no lo publiques en un
issue público**. Escríbele al mantenedor por el canal de contacto
del repositorio (perfil de GitHub) con:

- Qué encontraste y dónde (archivo y líneas, si puedes).
- Cómo reproducirlo, sin datos personales de nadie.
- Qué impacto crees que tiene.

Te responderemos, lo arreglaremos y lo publicaremos con la
corrección. Por favor, da un tiempo razonable antes de hacerlo
público.

## Alcance

AutoClip AI es una app local: corre en tu PC, escucha solo en
`127.0.0.1`, no tiene cuentas ni servidores y no envía tus datos a
ningún sitio. Sí descarga contenido de internet (directos y videos
a través de yt-dlp y FFmpeg) y descarga el modelo de voz la
primera vez: usa solo enlaces de fuentes que tengas derecho a usar
y revisa los clips antes de publicarlos.

## Qué NO hacer

- No incluyas contraseñas, tokens, claves privadas ni datos
  personales en reportes, issues ni pull requests.
- No subas al repo: `*.pem`, `license.json`, `trial.json`,
  `preferences.json`, `*.log`, la carpeta `clips/` ni la carpeta
  `tools/` del autor original (contiene material privado).
- No pruebes vulnerabilidades contra servicios de terceros
  (YouTube, Twitch, Kick, TikTok) usando esta app.

## Versiones

Las correcciones de seguridad se publican en la última versión
(ver `version.py`). Si usas una versión vieja, actualiza.
