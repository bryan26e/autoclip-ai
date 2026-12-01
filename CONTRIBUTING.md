# Contribuir a AutoClip AI

¡Gracias por querer mejorar AutoClip AI! El proyecto es código
abierto (MIT) y acepta contribuciones.

## Antes de empezar

- Lee `README.md` y `LEEME.md` para entender qué hace la app y qué
  NO promete.
- Para un cambio grande, abre primero un issue describiendo el
  problema y tu propuesta. Así evitamos trabajo duplicado o cambios
  que van contra la dirección del proyecto.

## Cómo reportar un bug

Abre un issue con:

1. Qué hiciste (pasos para reproducirlo).
2. Qué esperabas y qué pasó en realidad.
3. Versión (ver `version.py`), Windows, Python y FFmpeg.
4. El mensaje de error y, si existe, las últimas líneas de
   `monitor.log` o `published.log` (sin enlaces privados ni claves).

No subas videos de terceros ni datos personales.

## Cómo proponer un cambio

1. Haz un fork y crea una rama (`mi-cambio`).
2. Haz el cambio mínimo que resuelve el problema.
3. Añade o actualiza pruebas en `test_*.py` cuando el cambio tenga
   lógica que se pueda probar.
4. Corre la suite completa antes de enviar:
   `python -m unittest discover`
   Todo debe estar en verde.
5. Envía el pull request explicando qué cambia, por qué y qué
   pruebas pasan.

## Reglas del código

- Python 3.11, solo lo necesario: no añadas dependencias nuevas sin
  justificarlo en el PR (hay que fijarlas en `requirements.txt`).
- Sin cuentas ni servidores: la app es local, no añadas telemetría
  ni llamadas a servicios externos sin discutirlo primero.
- Mensajes de error en español, claros y con el siguiente paso.
- No subas nunca: claves, tokens, contraseñas, `.pem`, la carpeta
  `clips/`, `preferences.json`, `*.log` ni archivos de licencia.
  Ver `.gitignore`.
- Respeta el estilo del código que tocas y no reformatees archivos
  enteros por gusto.

## Dudas

Abre un issue con la etiqueta de pregunta y describe qué intentas
hacer. Responderemos cuando podamos: esto es un proyecto personal
mantenido en tiempo libre.
