@echo off
rem Avvio di Garmin Dashboard su Windows: doppio clic su questo file.
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (py -3 avvia.py) else (python avvia.py)
if errorlevel 1 pause
