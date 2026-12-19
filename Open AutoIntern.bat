@echo off
rem Opens AutoIntern in your browser. The dashboard keeps running in the background (dashboard_service.pyw),
rem so you can close this window and the browser tab whenever you like.
cd /d "%~dp0"
for /f "delims=" %%p in ('python -c "import sys; print(sys.executable.replace('python.exe', 'pythonw.exe'))"') do set PYW=%%p
start "" "%PYW%" dashboard_service.pyw
rem give it a moment to start the first time
powershell -NoProfile -Command "for($i=0;$i -lt 20;$i++){try{Invoke-WebRequest http://127.0.0.1:8765/ -UseBasicParsing -TimeoutSec 2 | Out-Null; break}catch{Start-Sleep -Milliseconds 500}}"
start "" http://127.0.0.1:8765/
