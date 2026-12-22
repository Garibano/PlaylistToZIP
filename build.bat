@echo off
rem Yerelde EXE ve kurulum dosyasi uretir. Python 3.9+ ve (kurulum icin) Inno Setup 6 gerekir.
setlocal
cd /d "%~dp0"

python -m pip install -U pip
python -m pip install -U -r requirements.txt
if errorlevel 1 exit /b 1

python -m PyInstaller --noconfirm --clean --onefile --noconsole --name YTMusicMP3Zip --collect-submodules yt_dlp app.py
if errorlevel 1 exit /b 1

echo.
echo EXE hazir: dist\YTMusicMP3Zip.exe

set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" "%ISCC%" installer.iss
if not exist "%ISCC%" echo Inno Setup 6 bulunamadi, kurulum dosyasi uretilmedi. https://jrsoftware.org/isdl.php

echo.
echo Bitti. Kurulum dosyasi: installer_output\
pause
