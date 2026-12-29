@echo off
chcp 65001 >nul
rem Python gerektirmeyen bagimsiz Windows uygulamasi derler (PyInstaller).
rem Cikti: kaynak\dist\DentalTruenessAnalyzer\DentalTruenessAnalyzer.exe
cd /d "%~dp0"
set "PY=py -3.12"
%PY% -c "import sys" >nul 2>&1 || set "PY=python"
if not exist .build_venv %PY% -m venv .build_venv || goto :fail
call .build_venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller || goto :fail
if exist build rmdir /s /q build
if exist dist\DentalTruenessAnalyzer rmdir /s /q dist\DentalTruenessAnalyzer
pyinstaller --noconfirm DentalTruenessAnalyzer.spec || goto :fail
set "EXE=%CD%\dist\DentalTruenessAnalyzer\DentalTruenessAnalyzer.exe"
powershell -NoProfile -Command "$s=New-Object -ComObject WScript.Shell; foreach($d in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))){ $l=$s.CreateShortcut((Join-Path $d 'Dental Trueness Analyzer.lnk')); $l.TargetPath=$env:EXE; $l.WorkingDirectory=(Split-Path $env:EXE); $l.IconLocation=$env:EXE; $l.Save() }"
echo.
echo Hazir: %EXE%
echo Masaustu ve Baslat menusune kisayol eklendi.
pause
exit /b 0
:fail
echo Derleme basarisiz oldu. Yukaridaki hata mesajina bakin.
pause
exit /b 1
