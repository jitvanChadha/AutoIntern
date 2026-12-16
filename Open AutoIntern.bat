@echo off
rem Opens AutoIntern in your browser. Close this window to stop it.
cd /d "%~dp0"
title AutoIntern
python server.py
pause
