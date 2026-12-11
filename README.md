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
- Cole o `lock.json` do cofre.
- Cole o funding hex se estiver offline, ou use **Atualizar saldo online**.
- Endereço de destino.
- Taxa em sat/vB.

Ao carregar o lock, o app tenta buscar o saldo online e baixa o funding
automaticamente. Se estiver offline, cole o funding hex manualmente.
O `txid:vout` e o valor são identificados automaticamente.

Depois de assinar, ele mostra a transação em hex e o txid para transmissão
manual. O app **não** faz broadcast.

## Funciona offline?

Sim. A assinatura é feita localmente e não depende de internet.

No modo offline, você precisa ter em mãos:

- o `lock.json`;
- o funding transaction em hex;
- o endereço de destino;
- a taxa em sats.

O botão **Atualizar saldo online** é apenas uma conveniência para buscar o
saldo e o funding automaticamente. Sem internet, basta colar o funding hex.

## Windows

Use os arquivos `install-windows.bat` e `run-windows.bat`. Veja
[`WINDOWS.md`](WINDOWS.md).

No Windows/WSL2 não usamos câmera nem QR. Transfira o arquivo JSON exportado
pela carteira para a máquina Windows (pasta compartilhada, e-mail, cabo etc.)
e no signer clique em **Carregar arquivo...**.

O QR continua disponível apenas quando o signer roda em Linux nativo, onde a
câmera funciona normalmente.
