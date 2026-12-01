@echo off
REM AutoClip AI v2.1.0 — Actualizador
REM Reinstala las dependencias FIJADAS en requirements.txt. Nunca
REM actualiza paquetes sin fijar versión: subir una versión es editar
REM requirements.txt, verificar las pruebas y publicar una nueva versión.
setlocal
cd /d "%~dp0"
if exist INSTALAR_IA.bat del /q INSTALAR_IA.bat
if not exist .venv\Scripts\python.exe (
  echo Ejecuta INSTALAR.bat primero.
  pause
  exit /b 1
)
echo Reinstalando dependencias fijadas (requirements.txt)...
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (
  echo Error instalando dependencias.
  pause
  exit /b 1
)
echo Verificando...
.venv\Scripts\python.exe -m compileall -q app.py worker.py engine.py license.py health.py launcher.py
if errorlevel 1 (
  echo Error: el codigo no compila despues de actualizar.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -c "import streamlit, faster_whisper, yt_dlp, numpy, PIL, psutil; print('Dependencias OK')"
if errorlevel 1 (
  echo Error: falta alguna dependencia despues de actualizar.
  pause
  exit /b 1
)
echo Actualizacion completada.
pause
endlocal
