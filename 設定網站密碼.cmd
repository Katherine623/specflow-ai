@echo off
"%~dp0backend\.venv\Scripts\python.exe" -I -X utf8 "%~dp0infra\owner_settings.py"
if errorlevel 1 pause
