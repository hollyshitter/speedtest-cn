@echo off
title Network Speed Test
rem Edit PY below to your local python.exe path if needed
set PY=C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\python.exe
if exist "%PY%" (
    "%PY%" "%~dp0speed_test.py" %1
) else (
    python "%~dp0speed_test.py" %1
)
echo.
pause>nul
