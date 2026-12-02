@echo off
REM AutoClip AI v2.2.3 — Inicio (modo desarrollo / fuente)
REM Comprueba la salud antes de arrancar: si falta algo crítico, se
REM detiene con el mensaje en español en vez de abrir una app rota.
REM El navegador se abre solo a los 8 s con PowerShell: Streamlit no
REM siempre lo abre por sí mismo en Windows, y eso parecía que la
REM app no arrancaba aunque el servidor sí estaba corriendo.
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Ejecuta INSTALAR.bat primero.
  pause
  exit /b 1
)
echo Comprobando el estado de la app...
.venv\Scripts\python.exe -m health
if errorlevel 1 (
  echo.
  echo La app no arranca: hay un problema critico (ver arriba).
  echo Resuelvelo y ejecuta INICIAR.bat otra vez.
  pause
  exit /b 1
)
echo Abriendo AutoClip AI en http://127.0.0.1:8501 ...
start /min powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep 8; Start-Process 'http://127.0.0.1:8501'"
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.maxUploadSize 2048
pause
endlocal
