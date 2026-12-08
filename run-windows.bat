@echo off
setlocal

wsl -d Ubuntu -- bash -lc "cd ~/pqsb-offline-signer && if [ -x .venv/bin/python3 ]; then .venv/bin/python3 pqsb_offline_signer.py; else python3 pqsb_offline_signer.py; fi"

pause
