@echo off
cd /d "%~dp0"
python -B curator.py --open
if errorlevel 1 pause
