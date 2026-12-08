@echo off
setlocal

echo Instalando Python/OpenCV no Windows para a camera...
where py >nul 2>nul
if errorlevel 1 (
    winget install -e --id Python.Python.3.12
)

py -3 -m pip install --upgrade opencv-python qrcode[pil] pyzbar pillow

echo.
echo Agora use camera_qr_windows.bat para ler os QR codes.
pause
