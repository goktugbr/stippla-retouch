@echo off
rem Stippla Retouch: start this computer's ComfyUI, reachable from this computer only (127.0.0.1).
rem Use: start-comfyui.cmd ["ComfyUI folder"] ["extra model paths .yaml"]
rem Without a folder: comfyui_dir, comfyui_models and comfyui_args from config\retouch.json.
setlocal
for %%I in ("%~dp0..") do set "RETOUCH=%%~fI"
set "COMFY=%~1"
set "MODELS=%~2"
set "PORT=8188"
set "EXTRA="
if not defined COMFY for /f "usebackq tokens=1,* delims==" %%A in (`powershell -NoProfile -Command "$c = Get-Content -LiteralPath ($env:RETOUCH + '\config\retouch.json') -Raw -Encoding UTF8 | ConvertFrom-Json; 'COMFY=' + $c.comfyui_dir; 'MODELS=' + $c.comfyui_models; 'EXTRA=' + ($c.comfyui_args -join ' '); 'PORT=' + ($c.comfyui_url -split ':')[-1]"`) do set "%%A=%%B"

if not exist "%RETOUCH%\logs" mkdir "%RETOUCH%\logs"
set "LOG=%RETOUCH%\logs\comfyui.log"
if not defined COMFY echo No ComfyUI folder is set: comfyui_dir in config\retouch.json> "%LOG%" & exit /b 1
if not exist "%COMFY%\main.py" echo ComfyUI was not found in "%COMFY%"> "%LOG%" & exit /b 1

set "PY="
for %%P in (".venv\Scripts" "venv\Scripts" "..\.venv\Scripts" "..\venv\Scripts" "..\python_embeded") do if not defined PY if exist "%COMFY%\%%~P\python.exe" set "PY=%COMFY%\%%~P\python.exe"
if not defined PY echo ComfyUI's Python was not found next to "%COMFY%"> "%LOG%" & exit /b 1

if not exist "%RETOUCH%\_downloads\tmp" mkdir "%RETOUCH%\_downloads\tmp"
set "TMP=%RETOUCH%\_downloads\tmp"
set "TEMP=%TMP%"
rem Krita hands its own Python folders to every program it starts; ComfyUI has its own
set "PYTHONPATH="
set "PYTHONHOME="
cd /d "%COMFY%"
if defined MODELS (
  "%PY%" main.py --listen 127.0.0.1 --port %PORT% --extra-model-paths-config "%MODELS%" %EXTRA% > "%LOG%" 2>&1
) else (
  "%PY%" main.py --listen 127.0.0.1 --port %PORT% %EXTRA% > "%LOG%" 2>&1
)
