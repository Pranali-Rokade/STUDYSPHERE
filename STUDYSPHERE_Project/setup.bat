@echo off
python -m pip install -r requirements.txt
if errorlevel 1 pause & exit /b 1
echo Setup complete. Run run.bat to start StudySphere.
pause
