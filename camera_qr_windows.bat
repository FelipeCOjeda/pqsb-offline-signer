@echo off
setlocal

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 camera_qr_windows.py
) else (
    python camera_qr_windows.py
)

pause
