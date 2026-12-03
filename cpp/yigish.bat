@echo off
rem C++ tezkor skanerni yig'ish:  cpp\tez.cpp  ->  tozalagich\_tez.dll
rem Kerak: MinGW-w64 (g++).  O'rnatish:  winget install BrechtSanders.WinLibs.POSIX.UCRT
rem setlocal + pushd/popd: boshqa skript "call" qilganda uning joriy papkasi o'zgarmaydi.
setlocal
pushd "%~dp0"

where g++ >nul 2>nul
if not %errorlevel%==0 (
    echo g++ topilmadi. MinGW-w64 ni o'rnating:
    echo     winget install BrechtSanders.WinLibs.POSIX.UCRT
    popd
    exit /b 1
)

g++ -std=c++17 -O2 -Wall -Wextra -shared -static -static-libgcc -static-libstdc++ -s ^
    -o ..\tozalagich\_tez.dll tez.cpp
if not %errorlevel%==0 (
    echo Yig'ishda xatolik!
    popd
    exit /b 1
)
echo Tayyor: tozalagich\_tez.dll
popd
exit /b 0
