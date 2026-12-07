@echo off
setlocal

echo Instalando/atualizando dependencias no WSL2...
wsl -d Ubuntu -- bash -lc "sudo apt update && sudo apt install -y python3 python3-tk git build-essential"

echo Clonando o repositorio PQSB...
wsl -d Ubuntu -- bash -lc "cd ~ && (git clone https://github.com/EspressoSystems/PQSB.git || true) && cd PQSB/pqai-btc-everything/implementation-app && solver/build.sh"

echo Clonando o PQSB Offline Signer...
wsl -d Ubuntu -- bash -lc "cd ~ && (git clone https://github.com/FelipeCOjeda/pqsb-offline-signer.git || true)"

echo.
echo Pronto. Agora execute run-windows.bat para abrir o assinador.
pause
