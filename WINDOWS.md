# Usar no Windows via WSL2

O assinador roda dentro do WSL2.

## 1. Instale o WSL2

Abra o PowerShell como administrador e rode:

```powershell
wsl --install -d Ubuntu
```

Reinicie o Windows se for pedido.

## 2. Baixe os arquivos

Baixe deste repositório:

- `install-windows.bat`
- `run-windows.bat`

Coloque os dois na mesma pasta do Windows.

## 3. Instale tudo

Clique duas vezes em `install-windows.bat`.

Ele vai:

1. Instalar Python, Tkinter, git e compilador.
2. Instalar Rust.
3. Clonar o PQSB em `~/PQSB`.
4. Compilar o solver.
5. Compilar o consensus verifier.
6. Clonar este assinador em `~/pqsb-offline-signer`.

## 4. Abrir o assinador

Clique duas vezes em `run-windows.bat`.

O GUI abre pela interface gráfica do WSLg.

Se a janela não abrir, rode manualmente dentro do Ubuntu:

```bash
cd ~/pqsb-offline-signer
python3 pqsb_offline_signer.py
```

## 5. Usar

No campo **Pasta do PQSB**, use:

```text
~/PQSB/pqai-btc-everything/implementation-app
```

Os outros campos são:

- lock.json colado no campo de texto
- funding hex, ou use **Atualizar saldo online**
- destino
- taxa em sat/vB

O outpoint e o valor são identificados automaticamente.

Ao carregar o lock, o saldo é consultado online e o funding é baixado
automaticamente. No modo offline, cole o funding hex.

## Funciona offline?

Sim. Depois de instalar o PQSB, o solver e o verifier, o GUI assina sem
internet. No modo offline, cole o funding hex manualmente.

## Carregar por arquivo no Windows

No Windows/WSL2, a câmera não é usada. Em vez de QR, exporte o pedido ou o
`lock.json` da carteira para um arquivo JSON e transfira esse arquivo para a
máquina Windows por qualquer meio disponível (pasta compartilhada, e-mail,
cabo, etc.).

No signer WSL, clique em **Carregar arquivo...** e selecione o JSON.

O QR continua disponível apenas quando o signer roda em Linux nativo, onde a
câmera funciona normalmente.
