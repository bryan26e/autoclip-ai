@echo off
REM AutoClip AI v2.1.0 — Instalador para Windows (modo desarrollo / fuente)
REM Instala Python 3.11, FFmpeg y las dependencias fijadas en requirements.txt.
REM Para el producto final (.exe) usa BUILD_EXE.bat después de instalar.
setlocal
cd /d "%~dp0"
if exist INSTALAR_IA.bat del /q INSTALAR_IA.bat

echo [1/6] Comprobando Python 3.11...
py -3.11 --version 2>nul | findstr /R /C:"^Python 3\.11\." >nul
if errorlevel 1 (
  echo ERROR: se necesita Python 3.11 exacto.
  echo Descargalo en python.org/downloads (marca "Add python.exe to PATH") y vuelve a ejecutar INSTALAR.bat.
  pause
  exit /b 1
)

echo [2/6] Comprobando 5 GB libres en esta unidad...
powershell -NoProfile -Command "if ((Get-Location).Drive.Free -lt 5GB) { exit 1 }"
if errorlevel 1 (
  echo ERROR: no hay 5 GB libres en esta unidad. Libera espacio y vuelve a intentar.
  pause
  exit /b 1
)

echo [3/6] Comprobando FFmpeg y FFprobe...
where ffmpeg >nul 2>&1
if errorlevel 1 (
  echo FFmpeg no detectado. Instalando con winget...
  winget install --id Gyan.FFmpeg -e --accept-package-agreements --accept-source-agreements
  if errorlevel 1 (
    echo ERROR: no se pudo instalar FFmpeg con winget.
    echo Instalalo a mano desde gyan.dev/ffmpeg/builds/ y vuelve a ejecutar INSTALAR.bat.
    pause
    exit /b 1
  )
  REM winget actualiza el PATH solo para ventanas nuevas: busca el binario instalado.
  for /D %%D in ("%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*") do if exist "%%D\bin\ffmpeg.exe" set "PATH=%PATH%;%%D\bin"
)
where ffmpeg >nul 2>&1 || (
  echo ERROR: ffmpeg sigue sin estar en el PATH.
  echo Cierra esta ventana, abre una nueva y ejecuta INSTALAR.bat otra vez.
  pause
  exit /b 1
)
where ffprobe >nul 2>&1 || (
  echo ERROR: ffprobe no encontrado. Reinstala FFmpeg completo y vuelve a intentar.
  pause
  exit /b 1
)
ffmpeg -version >nul 2>&1 || (
  echo ERROR: ffmpeg esta instalado pero no se ejecuta. Reinstalo y vuelve a intentar.
  pause
  exit /b 1
)
ffprobe -version >nul 2>&1 || (
  echo ERROR: ffprobe esta instalado pero no se ejecuta. Reinstalo y vuelve a intentar.
  pause
  exit /b 1
)

echo [4/6] Creando entorno virtual con Python 3.11...
if not exist .venv\Scripts\python.exe (
  py -3.11 -m venv .venv
  if errorlevel 1 (
    echo ERROR: no se pudo crear el entorno virtual. Se requiere Python 3.11.
    pause
    exit /b 1
  )
)

echo [5/6] Instalando dependencias fijadas (requirements.txt, sin actualizaciones)...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (
  echo ERROR instalando dependencias. Revisa tu conexion a internet y vuelve a intentar.
  pause
  exit /b 1
)

echo [6/6] Verificando la instalacion...
.venv\Scripts\python.exe -m compileall -q app.py worker.py engine.py license.py health.py launcher.py
if errorlevel 1 (
  echo ERROR: el codigo no compila. No continues: revisa el mensaje anterior.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -c "import streamlit, faster_whisper, yt_dlp, numpy, PIL, psutil; print('Dependencias OK:', streamlit.__version__, faster_whisper.__version__)"
if errorlevel 1 (
  echo ERROR: falta alguna dependencia. Ejecuta INSTALAR.bat otra vez.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m health
if errorlevel 1 (
  echo.
  echo AVISO: el autochequeo encontro un problema critico (ver arriba).
  echo Resuelvelo antes de usar la app.
  pause
  exit /b 1
)
echo.
echo Instalacion terminada. Cierra esta ventana y ejecuta INICIAR.bat.
echo Para compilar el producto final (.exe), ejecuta BUILD_EXE.bat.
pause
endlocal
