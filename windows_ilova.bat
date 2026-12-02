@echo off
rem Kompyuter Tozalagich — grafik (oynali) Windows ilovasini ikki marta bosib ishga tushirish.
chcp 65001 >nul
cd /d "%~dp0"

where pyw >nul 2>nul
if %errorlevel%==0 (
    set "PY=py -3"
    set "PYW=pyw -3"
) else (
    set "PY=python"
    set "PYW=pythonw"
)

%PY% -c "import psutil" >nul 2>nul
if not %errorlevel%==0 (
    echo psutil kutubxonasi o'rnatilmoqda...
    %PY% -m pip install -r requirements.txt
)

start "" %PYW% windows_ilova.py
