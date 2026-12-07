@echo off
setlocal

wsl -d Ubuntu -- bash -lc "cd ~/pqsb-offline-signer && python3 pqsb_offline_signer.py"

pause
