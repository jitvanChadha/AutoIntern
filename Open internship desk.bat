@echo off
rem Opens the internship desk in your browser. Close this window to stop it.
cd /d "%~dp0"
title Internship desk
python server.py
pause
