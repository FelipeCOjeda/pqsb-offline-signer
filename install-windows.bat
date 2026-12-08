@echo off
setlocal

echo Instalando/atualizando dependencias no WSL2...
wsl -d Ubuntu -- bash -lc "sudo apt update && sudo apt install -y python3 python3-pip python3-venv python3-tk git build-essential curl libgl1 libglib2.0-0 pkg-config v4l-utils && curl https://sh.rustup.rs -sSf | sh -s -- -y"

echo Clonando o repositorio PQSB...
wsl -d Ubuntu -- bash -lc "cd ~ && rm -rf PQSB && git clone https://github.com/EspressoSystems/PQSB.git && cd PQSB/pqai-btc-everything/implementation-app && solver/build.sh && source ~/.cargo/env && cd verifier && cargo build --release"

echo Clonando o PQSB Offline Signer...
wsl -d Ubuntu -- bash -lc "cd ~ && rm -rf pqsb-offline-signer && git clone https://github.com/FelipeCOjeda/pqsb-offline-signer.git && cd pqsb-offline-signer && python3 -m venv .venv && .venv/bin/pip install -U pip && .venv/bin/pip install -r requirements.txt"

echo.
echo Pronto. Agora execute run-windows.bat para abrir o assinador.
pause
