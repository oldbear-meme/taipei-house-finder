@echo off
chcp 65001 >nul
for /d %%d in ("%~dp0*") do if exist "%%d\run_update.py" python -X utf8 "%%d\run_update.py" %*
if errorlevel 9009 echo Python not found. https://www.python.org/downloads/
if "%~1"=="" pause
