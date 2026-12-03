@echo off
rem Windows ilovasini yig'ish:
rem   dist\KompyuterTozalagich.exe                      — o'rnatishsiz ishlaydigan bitta fayl
rem   dist\KompyuterTozalagich_Setup_<versiya>.exe     — o'rnatuvchi (Inno Setup bo'lsa)
chcp 65001 >nul
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")

echo [1/4] Kerakli kutubxonalar o'rnatilmoqda...
%PY% -m pip install -r requirements.txt pyinstaller
if not %errorlevel%==0 goto xato

echo [2/4] C++ tezkor skaner...
rem g++ bo'lsa qayta yig'iladi, bo'lmasa tayyor _tez.dll ishlatiladi
where g++ >nul 2>nul
if %errorlevel%==0 call cpp\yigish.bat
cd /d "%~dp0"

set "TEZ="
if exist tozalagich\_tez.dll set "TEZ=--add-binary tozalagich\_tez.dll;tozalagich"
if not exist assets\ornatuvchi_katta.bmp %PY% assets\ikonka_yasash.py

echo [3/4] .exe fayl yig'ilmoqda (bir necha daqiqa)...
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name KompyuterTozalagich ^
    --icon assets\ikonka.ico ^
    --version-file installer\exe_malumoti.txt ^
    --uac-admin ^
    --add-data "assets\ikonka.ico;assets" ^
    --add-data "assets\ikonka.png;assets" ^
    --hidden-import psutil ^
    --hidden-import pystray._win32 ^
    %TEZ% ^
    windows_ilova.py
if not %errorlevel%==0 goto xato
if not exist dist\KompyuterTozalagich.exe goto xato

echo [4/4] O'rnatuvchi (setup) yig'ilmoqda...
set "ISCC="
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC (
    echo Inno Setup topilmadi — setup yig'ilmadi. O'rnatish:  winget install JRSoftware.InnoSetup
    goto tayyor
)
"%ISCC%" /Q installer\setup.iss
if not %errorlevel%==0 goto xato

:tayyor
echo.
echo Tayyor:
dir /b dist\*.exe
pause
exit /b 0

:xato
echo.
echo Xatolik yuz berdi. Yuqoridagi xabarlarni tekshiring.
pause
exit /b 1
