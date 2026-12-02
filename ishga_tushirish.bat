@echo off
rem Kompyuter tozalagichni Windowsda ikki marta bosib ishga tushirish uchun.
chcp 65001 >nul
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
    set "PYTHON=py -3"
) else (
    set "PYTHON=python"
)

%PYTHON% -c "import psutil" >nul 2>nul
if not %errorlevel%==0 (
    echo psutil kutubxonasi o'rnatilmoqda...
    %PYTHON% -m pip install -r requirements.txt
)

%PYTHON% main.py %*
pause
