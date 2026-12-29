@echo off
chcp 65001 >nul
rem Dental Trueness Analyzer - Windows kurulumu
rem Programi %LOCALAPPDATA%\DentalTruenessAnalyzer klasorune kurar, Masaustu ve Baslat menusune logolu kisayol ekler.
cd /d "%~dp0"
set "DEST=%LOCALAPPDATA%\DentalTruenessAnalyzer"
set "PY=py -3.12"
%PY% -c "import sys" >nul 2>&1 || set "PY=py -3.11"
%PY% -c "import sys" >nul 2>&1 || set "PY=python"
%PY% -c "import sys; sys.exit(0 if (3,10)<=sys.version_info[:2]<=(3,13) else 1)" >nul 2>&1 || goto :nopython
echo Dosyalar kopyalaniyor: %DEST%
if not exist "%DEST%\app" mkdir "%DEST%\app"
xcopy /e /i /y /q "kaynak\*.py" "%DEST%\app\" >nul
copy /y "kaynak\requirements.txt" "%DEST%\app\" >nul
xcopy /e /i /y /q "kaynak\assets" "%DEST%\app\assets\" >nul
if not exist "%DEST%\venv" %PY% -m venv "%DEST%\venv" || goto :fail
echo Kutuphaneler kuruluyor (3-10 dakika, internet gerekir)...
"%DEST%\venv\Scripts\python.exe" -m pip install --upgrade pip
"%DEST%\venv\Scripts\python.exe" -m pip install -r "%DEST%\app\requirements.txt" || goto :fail
set "PYW=%DEST%\venv\Scripts\pythonw.exe"
set "APPDIR=%DEST%\app"
powershell -NoProfile -Command "$s=New-Object -ComObject WScript.Shell; foreach($d in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))){ $l=$s.CreateShortcut((Join-Path $d 'Dental Trueness Analyzer.lnk')); $l.TargetPath=$env:PYW; $l.Arguments='app.py'; $l.WorkingDirectory=$env:APPDIR; $l.IconLocation=(Join-Path $env:APPDIR 'assets\icon.ico'); $l.Description='Dental Trueness Analyzer'; $l.Save() }"
echo.
echo Kurulum tamamlandi. Masaustundeki "Dental Trueness Analyzer" simgesiyle acabilirsiniz.
start "" "%PYW%" "%APPDIR%\app.py"
pause
exit /b 0
:nopython
echo Python 3.10-3.13 bulunamadi. python.org adresinden Python 3.12 kurun ("Add Python to PATH" kutusunu isaretleyin).
start https://www.python.org/downloads/windows/
pause
exit /b 1
:fail
echo Kurulum basarisiz oldu. Internet baglantinizi kontrol edip tekrar deneyin.
pause
exit /b 1
