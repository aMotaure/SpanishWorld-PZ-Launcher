@echo off
rem Genera dist\SpanishWorldLauncher.exe (un solo fichero, sin consola).
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  python -m venv .venv || exit /b 1
)
.venv\Scripts\python -m pip install -q -r requirements.txt || exit /b 1
.venv\Scripts\python -m unittest discover -s tests || exit /b 1
.venv\Scripts\pyinstaller --noconfirm --clean --onefile --windowed ^
  --name SpanishWorldLauncher ^
  --icon assets\icon.ico ^
  --add-data "ui;ui" ^
  --add-data "launcher_config.json;." ^
  --collect-submodules webview ^
  app.py || exit /b 1
echo.
echo Listo: dist\SpanishWorldLauncher.exe
