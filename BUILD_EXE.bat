@echo off
REM =====================================================================
REM  AutoClip AI v2.2.0-open — COMPILAR EL .EXE (opcional, conveniencia)
REM =====================================================================
REM  Se ejecuta EN TU PC WINDOWS, en esta misma carpeta,
REM  DESPUÉS de INSTALAR.bat. No se ejecuta en Linux ni en la nube.
REM
REM  OPCIONAL: el proyecto es el código fuente abierto (MIT). Este
REM  .bat solo empaqueta un .exe para quien prefiera no instalar
REM  Python. NO es protección ni producto de venta: cualquiera puede
REM  usar el código directamente con INSTALAR.bat + INICIAR.bat.
REM
REM  Qué hace:
REM    1. Comprueba Python 3.11, 5 GB libres y FFmpeg instalado.
REM    2. Instala PyInstaller 6.22.3 (fijado) en el entorno virtual.
REM    3. Empaqueta la app en UNA CARPETA: dist\AutoClipAI\
REM       - El código va congelado (bytecode, sin .py en claro), salvo
REM         run_app.py, un stub de 3 líneas sin lógica que Streamlit
REM         necesita como archivo de script.
REM    4. Incluye ffmpeg.exe y ffprobe.exe dentro del paquete: quien
REM       lo use NO tiene que instalar FFmpeg.
REM    5. Verifica el resultado (exe, archivos, que no haya .py en
REM       claro, prueba de arranque).
REM
REM  El resultado es la carpeta dist\AutoClipAI\ completa. Es solo
REM  una forma cómoda de usar la app sin instalar Python: el proyecto
REM  sigue siendo el código fuente abierto de este repositorio.
REM
REM  El modelo de voz (Whisper) NO va en el .exe: se descarga la
REM  primera vez que se genera un clip (necesita internet). Ver LEEME.md.
REM =====================================================================
setlocal
cd /d "%~dp0"

echo [1/7] Comprobando Python 3.11...
py -3.11 --version 2>nul | findstr /R /C:"^Python 3\.11\." >nul
if errorlevel 1 (
  echo ERROR: se necesita Python 3.11 exacto. Instala Python 3.11 y ejecuta INSTALAR.bat primero.
  pause
  exit /b 1
)
if not exist .venv\Scripts\python.exe (
  echo ERROR: no existe el entorno virtual. Ejecuta INSTALAR.bat primero.
  pause
  exit /b 1
)

echo [2/7] Comprobando 5 GB libres en esta unidad...
powershell -NoProfile -Command "if ((Get-Location).Drive.Free -lt 5GB) { exit 1 }"
if errorlevel 1 (
  echo ERROR: no hay 5 GB libres. La compilacion necesita espacio para el paquete (1-2 GB) y archivos temporales.
  pause
  exit /b 1
)

echo [3/7] Localizando FFmpeg para incluirlo en el paquete...
set "FFMPEG_BIN="
for /f "delims=" %%F in ('where ffmpeg') do if not defined FFMPEG_BIN set "FFMPEG_BIN=%%F"
set "FFPROBE_BIN="
for /f "delims=" %%F in ('where ffprobe') do if not defined FFPROBE_BIN set "FFPROBE_BIN=%%F"
if not defined FFMPEG_BIN (
  echo ERROR: ffmpeg no encontrado. Instalalo (INSTALAR.bat lo instala con winget) y vuelve a intentar.
  pause
  exit /b 1
)
if not defined FFPROBE_BIN (
  echo ERROR: ffprobe no encontrado. Reinstala FFmpeg completo y vuelve a intentar.
  pause
  exit /b 1
)
echo   ffmpeg:  %FFMPEG_BIN%
echo   ffprobe: %FFPROBE_BIN%

echo [4/7] Instalando PyInstaller 6.22.3 (fijado)...
.venv\Scripts\python.exe -m pip install "pyinstaller==6.22.3"
if errorlevel 1 (
  echo ERROR instalando PyInstaller. Revisa tu conexion a internet.
  pause
  exit /b 1
)

echo [5/7] Compilando el .exe (puede tardar varios minutos)...
.venv\Scripts\python.exe -m PyInstaller --noconfirm --onedir --clean ^
  --name AutoClipAI ^
  --add-data "run_app.py;." ^
  --add-data ".streamlit;.streamlit" ^
  --add-data "LICENCIA.txt;." ^
  --add-data "LEEME.md;." ^
  --add-binary "%FFMPEG_BIN%;." ^
  --add-binary "%FFPROBE_BIN%;." ^
  --hidden-import app ^
  --hidden-import worker ^
  --hidden-import published_worker ^
  --hidden-import engine ^
  --hidden-import smart ^
  --hidden-import studio ^
  --hidden-import visual ^
  --hidden-import subtitles ^
  --hidden-import moment ^
  --hidden-import preferences ^
  --hidden-import published ^
  --hidden-import session_control ^
  --hidden-import editorial ^
  --hidden-import editorial_history ^
  --hidden-import facebook_queue ^
  --hidden-import quality ^
  --hidden-import interval_diagnostics ^
  --hidden-import health ^
  --hidden-import license ^
  --hidden-import version ^
  --collect-all streamlit ^
  --collect-all faster_whisper ^
  --collect-all yt_dlp ^
  --collect-all ctranslate2 ^
  --collect-all onnxruntime ^
  --collect-all av ^
  launcher.py
if errorlevel 1 (
  echo ERROR: fallo la compilacion. Revisa el mensaje de PyInstaller arriba.
  pause
  exit /b 1
)

echo [6/7] Verificando el paquete...
if not exist "dist\AutoClipAI\AutoClipAI.exe" (
  echo ERROR: no se genero dist\AutoClipAI\AutoClipAI.exe.
  pause
  exit /b 1
)
if not exist "dist\AutoClipAI\run_app.py" (
  echo ERROR: falta run_app.py en el paquete (el stub de arranque de Streamlit).
  pause
  exit /b 1
)
if not exist "dist\AutoClipAI\.streamlit\config.toml" (
  echo ERROR: falta .streamlit\config.toml en el paquete (el tema oscuro).
  pause
  exit /b 1
)
if not exist "dist\AutoClipAI\ffmpeg.exe" (
  echo ERROR: ffmpeg.exe no quedo incluido en el paquete.
  pause
  exit /b 1
)
if not exist "dist\AutoClipAI\ffprobe.exe" (
  echo ERROR: ffprobe.exe no quedo incluido en el paquete.
  pause
  exit /b 1
)
if not exist "dist\AutoClipAI\LICENCIA.txt" (
  echo ERROR: falta LICENCIA.txt en el paquete.
  pause
  exit /b 1
)
if exist "dist\AutoClipAI\app.py" (
  echo ERROR: app.py quedo en claro dentro del paquete. El codigo no debe viajar como .py.
  pause
  exit /b 1
)
if exist "dist\AutoClipAI\worker.py" (
  echo ERROR: worker.py quedo en claro dentro del paquete.
  pause
  exit /b 1
)
if exist "dist\AutoClipAI\engine.py" (
  echo ERROR: engine.py quedo en claro dentro del paquete.
  pause
  exit /b 1
)
if exist "dist\AutoClipAI\license.py" (
  echo ERROR: license.py quedo en claro dentro del paquete.
  pause
  exit /b 1
)
if exist "dist\AutoClipAI\tools" (
  echo ERROR: la carpeta tools quedo en el paquete. Nunca debe viajar.
  pause
  exit /b 1
)

echo [7/7] Prueba de arranque del .exe...
dist\AutoClipAI\AutoClipAI.exe --worker >nul 2>&1
if errorlevel 3 (
  echo ERROR: el .exe devolvio un codigo inesperado al arrancar.
  pause
  exit /b 1
)
if errorlevel 2 (
  echo Prueba de arranque OK: el .exe responde y pide su configuracion como debe.
) else (
  echo ERROR: el .exe no respondio como se esperaba al arrancar.
  pause
  exit /b 1
)

echo.
echo =====================================================================
echo  COMPILACION TERMINADA. El ejecutable esta en la carpeta:
echo    dist\AutoClipAI\
echo  Antes de compartirlo, haz la lista de verificacion de LEEME.md
echo  ("Instalacion limpia") en otro PC o usuario.
echo =====================================================================
pause
endlocal
