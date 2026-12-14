@echo off
setlocal
cd /d "%~dp0"
title VendettaEditor - Windows x64 Builder

echo =============================================
echo       VENDETTAEDITOR - WINDOWS x64
echo =============================================
echo.

if not exist "ffmpeg\bin\ffmpeg.exe" goto :download_ffmpeg
if not exist "ffmpeg\bin\ffprobe.exe" goto :download_ffmpeg
goto :ffmpeg_ready

:download_ffmpeg
echo FFmpeg is not present or incomplete. Downloading FFmpeg and FFprobe...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0prepare_ffmpeg.ps1"
if errorlevel 1 goto :failed
if not exist "ffmpeg\bin\ffmpeg.exe" goto :failed
if not exist "ffmpeg\bin\ffprobe.exe" goto :failed

:ffmpeg_ready

if not exist ".venv\Scripts\python.exe" py -3.11 -m venv .venv
if errorlevel 1 goto :failed
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
if errorlevel 1 goto :failed
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto :failed

pyinstaller --noconfirm --clean --windowed --onedir ^
  --name VendettaEditor ^
  --icon app.ico ^
  --add-data "app.ico;." ^
  --collect-all cv2 ^
  --collect-all rawpy ^
  mediastudio_pro.py
if errorlevel 1 goto :failed

if not exist "dist\VendettaEditor" goto :failed
copy /Y "ffmpeg\bin\*.exe" "dist\VendettaEditor\" >nul
if exist "ffmpeg\bin\*.dll" copy /Y "ffmpeg\bin\*.dll" "dist\VendettaEditor\" >nul

echo.
echo BUILD SUCCESSFUL.
echo Application: dist\VendettaEditor\VendettaEditor.exe
echo Keep the entire dist\VendettaEditor folder together.
pause
exit /b 0

:failed
echo.
echo BUILD FAILED. Read the error above.
pause
exit /b 1
