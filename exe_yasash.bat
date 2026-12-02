@echo off
rem Windows ilovasini bitta .exe faylga yig'ish (Python o'rnatilmagan kompyuterlarda ham ishlaydi).
rem Natija:  dist\KompyuterTozalagich.exe
chcp 65001 >nul
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")

echo [1/2] Kerakli kutubxonalar o'rnatilmoqda...
%PY% -m pip install -r requirements.txt pyinstaller
if not %errorlevel%==0 goto xato

echo [2/2] .exe fayl yig'ilmoqda (bir necha daqiqa)...
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name KompyuterTozalagich ^
    --hidden-import psutil ^
    windows_ilova.py
if not %errorlevel%==0 goto xato

echo.
echo Tayyor:  %~dp0dist\KompyuterTozalagich.exe
pause
exit /b 0

:xato
echo.
echo Xatolik yuz berdi. Yuqoridagi xabarlarni tekshiring.
pause
exit /b 1
