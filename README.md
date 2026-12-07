# PQSB Offline Signer

GUI local para assinar cofres PQSB-segwit sem depender de servidor online.

## Pré-requisitos

- Linux ou macOS.
- Python 3.12 ou superior.
- Tkinter instalado.
- Repositório PQSB do Espresso:

```bash
git clone https://github.com/EspressoSystems/PQSB.git
cd PQSB/pqai-btc-everything/implementation-app
solver/build.sh
```

## Executar

```bash
python3 pqsb_offline_signer.py
```

## O que ele pede

- Pasta do PQSB.
- `lock.json` do cofre.
- Arquivo hex da transação de funding, **ou** use o botão **Buscar saldo online**.
- Endereço de destino.
- Taxa em sats.

O `txid:vout` e o valor do UTXO são identificados automaticamente a partir do
funding e do lock.

No modo online, o app consulta o saldo do endereço, lista os UTXOs e baixa o
funding sozinho. No modo offline, você carrega o funding manualmente e o app
identifica o UTXO.

Depois de assinar, ele mostra a transação em hex e o txid para transmissão
manual. O app **não** faz broadcast.

## Windows

Use os arquivos `install-windows.bat` e `run-windows.bat`. Veja
[`WINDOWS.md`](WINDOWS.md).
