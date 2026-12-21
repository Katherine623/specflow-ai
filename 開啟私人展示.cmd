@echo off
powershell.exe -NoProfile -STA -File "%~dp0infra\open-owner.ps1"
if errorlevel 1 pause
