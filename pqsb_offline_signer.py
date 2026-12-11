#!/usr/bin/env python3
"""GUI offline para assinar um cofre PQSB-segwit."""

from __future__ import annotations

import pathlib
import re
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
import hashlib
import json
import math
import base64
import os
import tempfile
import urllib.request


CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
QR_PREFIX = "PQSB1"


def is_wsl() -> bool:
    if os.environ.get("WSL_DISTRO_NAME"):
        return True
    try:
        return "microsoft" in pathlib.Path("/proc/version").read_text(encoding="utf-8").lower()
    except Exception:
        return False


def decode_qr_frame(text: str):
    parts = text.strip().split("|")
    if len(parts) != 4 or parts[0] != QR_PREFIX:
        return None
    try:
        total = int(parts[1])
        index = int(parts[2])
        if not (0 <= index < total):
            return None
        return index, total, base64.b64decode(parts[3])
    except Exception:
        return None


def encode_qr_frames(payload: str, chunk_size: int = 200):
    data = payload.encode("utf-8")
    chunks = [data[i:i + chunk_size] for i in range(0, len(data), chunk_size)]
    return [
        f"{QR_PREFIX}|{len(chunks)}|{i}|{base64.b64encode(chunk).decode('ascii')}"
        for i, chunk in enumerate(chunks)
    ]


def clean_hex(value: str) -> str:
    return re.sub(r"[^0-9a-fA-F]", "", value or "")


def bech32_polymod(values):
    generator = [0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3]
    chk = 1
    for value in values:
        top = chk >> 25
        chk = ((chk & 0x1FFFFFF) << 5) ^ value
        for i, g in enumerate(generator):
            if (top >> i) & 1:
                chk ^= g
    return chk


def hrp_expand(hrp):
    return [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]


def convertbits(data, frombits, tobits, pad=True):
    acc = 0
    bits = 0
    ret = []
    maxv = (1 << tobits) - 1
    for value in data:
        acc = (acc << frombits) | value
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            ret.append((acc >> bits) & maxv)
    if pad and bits:
        ret.append((acc << (tobits - bits)) & maxv)
    return ret


def p2wsh_address(script_hex):
    program = sha256(bytes.fromhex(script_hex))
    data = [0] + convertbits(program, 8, 5, True)
    mod = bech32_polymod(hrp_expand("bc") + data + [0] * 6) ^ 1
    checksum = [(mod >> (5 * (5 - i))) & 31 for i in range(6)]
    return "bc1" + "".join(CHARSET[d] for d in data + checksum)


def sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def dblsha(data: bytes) -> bytes:
    return sha256(sha256(data))


def read_varint(data: bytes, pos: int) -> tuple[int, int]:
    first = data[pos]
    pos += 1
    if first < 0xFD:
        return first, pos
    if first == 0xFD:
        value = int.from_bytes(data[pos:pos + 2], "little")
        return value, pos + 2
    if first == 0xFE:
        value = int.from_bytes(data[pos:pos + 4], "little")
        return value, pos + 4
    value = int.from_bytes(data[pos:pos + 8], "little")
    return value, pos + 8


def encode_varint(value: int) -> bytes:
    if value < 0xFD:
        return bytes([value])
    if value <= 0xFFFF:
        return b"\xfd" + value.to_bytes(2, "little")
    if value <= 0xFFFFFFFF:
        return b"\xfe" + value.to_bytes(4, "little")
    return b"\xff" + value.to_bytes(8, "little")


def parse_tx(raw_hex: str) -> dict:
    data = bytes.fromhex(raw_hex.strip())
    pos = 0
    version = data[pos:pos + 4]
    pos += 4

    segwit = False
    if data[pos:pos + 2] == b"\x00\x01":
        segwit = True
        pos += 2

    input_count, pos = read_varint(data, pos)
    inputs = []
    for _ in range(input_count):
        prev_txid = data[pos:pos + 32]
        pos += 32
        prev_vout = data[pos:pos + 4]
        pos += 4
        script_len, pos = read_varint(data, pos)
        script_sig = data[pos:pos + script_len]
        pos += script_len
        sequence = data[pos:pos + 4]
        pos += 4
        inputs.append((prev_txid, prev_vout, script_sig, sequence))

    output_count, pos = read_varint(data, pos)
    outputs = []
    for _ in range(output_count):
        value = int.from_bytes(data[pos:pos + 8], "little")
        pos += 8
        script_len, pos = read_varint(data, pos)
        script_pubkey = data[pos:pos + script_len]
        pos += script_len
        outputs.append((value, script_pubkey))

    witnesses = []
    if segwit:
        for _ in range(input_count):
            item_count, pos = read_varint(data, pos)
            items = []
            for _ in range(item_count):
                item_len, pos = read_varint(data, pos)
                items.append(data[pos:pos + item_len])
                pos += item_len
            witnesses.append(items)

    locktime = data[pos:pos + 4]
    return {
        "version": version,
        "inputs": inputs,
        "outputs": outputs,
        "witnesses": witnesses,
        "locktime": locktime,
        "segwit": segwit,
    }


def legacy_serialization(tx: dict) -> bytes:
    out = bytearray(tx["version"])
    out += encode_varint(len(tx["inputs"]))
    for prev_txid, prev_vout, _, sequence in tx["inputs"]:
        out += prev_txid + prev_vout + b"\x00" + sequence
    out += encode_varint(len(tx["outputs"]))
    for value, script_pubkey in tx["outputs"]:
        out += value.to_bytes(8, "little") + encode_varint(len(script_pubkey)) + script_pubkey
    out += tx["locktime"]
    return bytes(out)


def txid_from_raw(raw_hex: str) -> str:
    tx = parse_tx(raw_hex)
    return dblsha(legacy_serialization(tx))[::-1].hex()


def find_lock_output(raw_hex: str, lock_script_hex: str) -> tuple[str, int]:
    target = "0020" + sha256(bytes.fromhex(lock_script_hex)).hex()
    tx = parse_tx(raw_hex)
    txid = txid_from_raw(raw_hex)
    for vout, (value, script_pubkey) in enumerate(tx["outputs"]):
        if script_pubkey.hex() == target:
            return f"{txid}:{vout}", value
    raise ValueError("Nenhuma saída do funding paga este lock.")


class PqsbOfflineSigner(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("PQSB Offline Signer v3")
        self.geometry("820x720")
        self.minsize(720, 640)

        self.repo_var = tk.StringVar(value=str(pathlib.Path.home() / "PQSB" / "pqai-btc-everything" / "implementation-app"))
        self.dest_var = tk.StringVar()
        self.fee_var = tk.StringVar()
        self.detected_var = tk.StringVar(value="")
        self.utxo_var = tk.StringVar(value="")
        self.utxos = []
        self.lock_text = None
        self.funding_text = None
        self.lock_temp_path = None
        self.funding_temp_path = None
        self.raw_var = tk.StringVar()
        self.txid_var = tk.StringVar()

        self._build_ui()

    def _build_ui(self) -> None:
        pad = {"padx": 8, "pady": 6}

        form = ttk.Frame(self)
        form.pack(fill="x", **pad)

        self._label_entry(form, 0, "Caminho do PQSB", self.repo_var)

        ttk.Label(form, text="Cole o lock.json").grid(row=1, column=0, sticky="w", padx=8, pady=4)
        self.lock_text = scrolledtext.ScrolledText(form, height=9, width=90)
        self.lock_text.grid(row=1, column=1, columnspan=2, sticky="ew", padx=8, pady=4)
        form.columnconfigure(1, weight=1)

        ttk.Label(form, text="Funding hex (opcional se online)").grid(row=2, column=0, sticky="w", padx=8, pady=4)
        self.funding_text = scrolledtext.ScrolledText(form, height=5, width=90)
        self.funding_text.grid(row=2, column=1, columnspan=2, sticky="ew", padx=8, pady=4)

        self._label_entry(form, 3, "Endereço de destino", self.dest_var)
        self._label_entry(form, 4, "Taxa (sat/vB)", self.fee_var)

        online = ttk.Frame(self)
        online.pack(fill="x", **pad)
        ttk.Button(online, text="Atualizar saldo online", command=self.load_balance_online).pack(side="left")
        ttk.Combobox(online, textvariable=self.utxo_var, state="readonly", width=110).pack(side="left", padx=8, fill="x", expand=True)
        self.utxo_combo = online.winfo_children()[-1]
        self.utxo_combo.bind("<<ComboboxSelected>>", lambda _event: self._select_online_utxo(self.utxo_combo.current()))

        detected = ttk.Frame(self)
        detected.pack(fill="x", **pad)
        ttk.Label(detected, text="UTXO identificado").pack(side="left")
        ttk.Entry(detected, textvariable=self.detected_var, state="readonly", width=90).pack(side="left", padx=8, fill="x", expand=True)

        buttons = ttk.Frame(self)
        buttons.pack(fill="x", **pad)
        ttk.Button(buttons, text="Assinar offline", command=self.sign).pack(side="left")
        ttk.Button(buttons, text="Copiar transação", command=lambda: self._copy(self.raw_var.get())).pack(side="left", padx=8)
        ttk.Button(buttons, text="Copiar txid", command=lambda: self._copy(self.txid_var.get())).pack(side="left")
        ttk.Button(buttons, text="Carregar arquivo...", command=self.load_payload_file).pack(side="left", padx=8)
        if not is_wsl():
            ttk.Button(buttons, text="Ler QR da wallet", command=self.scan_wallet_qr).pack(side="left", padx=8)
        ttk.Button(buttons, text="Mostrar QR da transação", command=self.show_tx_qr).pack(side="left")

        ttk.Label(self, text="Log").pack(anchor="w", **pad)
        self.log = scrolledtext.ScrolledText(self, height=14, state="disabled")
        self.log.pack(fill="both", expand=True, **pad)

        result = ttk.LabelFrame(self, text="Resultado")
        result.pack(fill="x", **pad)
        ttk.Label(result, text="Transação assinada").grid(row=0, column=0, sticky="w", padx=8, pady=4)
        ttk.Entry(result, textvariable=self.raw_var, width=100).grid(row=1, column=0, sticky="ew", padx=8, pady=4)
        ttk.Label(result, text="txid").grid(row=2, column=0, sticky="w", padx=8, pady=4)
        ttk.Entry(result, textvariable=self.txid_var, width=100).grid(row=3, column=0, sticky="ew", padx=8, pady=4)
        result.columnconfigure(0, weight=1)

    def _file_row(self, parent: ttk.Frame, row: int, label: str, var: tk.StringVar, *, directory: bool = False, filetypes=None, on_select=None) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=4)
        entry = ttk.Entry(parent, textvariable=var, width=90)
        entry.grid(row=row, column=1, sticky="ew", padx=8, pady=4)
        ttk.Button(
            parent,
            text="...",
            command=lambda: self._browse(var, directory=directory, filetypes=filetypes, on_select=on_select),
        ).grid(row=row, column=2, padx=8, pady=4)
        parent.columnconfigure(1, weight=1)

    def _label_entry(self, parent: ttk.Frame, row: int, label: str, var: tk.StringVar) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=4)
        ttk.Entry(parent, textvariable=var, width=90).grid(row=row, column=1, sticky="ew", padx=8, pady=4)
        parent.columnconfigure(1, weight=1)

    def _browse(self, var: tk.StringVar, *, directory: bool = False, filetypes=None, on_select=None) -> None:
        if directory:
            value = filedialog.askdirectory(title="Selecione a pasta do PQSB")
        else:
            value = filedialog.askopenfilename(title="Selecione o arquivo", filetypes=filetypes or [])
        if value:
            var.set(value)
            if on_select:
                on_select()

    def _copy(self, value: str) -> None:
        if not value:
            messagebox.showwarning("Nada para copiar", "Gere uma transação antes.")
            return
        copied = False
        try:
            self.clipboard_clear()
            self.clipboard_append(value)
            self.update()
            copied = True
        except Exception:
            pass

        try:
            subprocess.run(
                ["clip.exe"],
                input=value,
                text=True,
                timeout=5,
                check=True,
                capture_output=True,
            )
            copied = True
        except Exception:
            pass

        if not copied:
            for cmd in (["xclip", "-selection", "clipboard"], ["wl-copy"]):
                try:
                    subprocess.run(cmd, input=value, text=True, timeout=5, check=True, capture_output=True)
                    copied = True
                    break
                except Exception:
                    continue

        if copied:
            self._log("Copiado para a área de transferência.")
        else:
            messagebox.showwarning("Não copiei", "Não encontrei uma forma de copiar no clipboard do sistema.")

    def scan_wallet_qr(self) -> None:
        self._log("Abrindo câmera para ler QR codes...")
        threading.Thread(target=self._scan_wallet_qr_worker, daemon=True).start()

    def load_payload_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Carregar pedido ou lock PQSB",
            filetypes=[("JSON", "*.json"), ("Todos os arquivos", "*.*")],
        )
        if not path:
            return
        try:
            payload = pathlib.Path(path).read_text(encoding="utf-8")
            self._apply_scanned_payload(payload)
        except Exception as exc:
            messagebox.showerror("Arquivo inválido", str(exc))

    def _scan_wallet_qr_worker(self) -> None:
        try:
            import cv2
        except Exception:
            self.after(0, messagebox.showerror, "OpenCV ausente", "Instale as dependências: pip install -r requirements.txt")
            return

        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            self.after(0, messagebox.showerror, "Câmera indisponível", "Não consegui abrir a câmera.")
            return

        frames = {}
        detector = cv2.QRCodeDetector()
        self.after(0, self._log, "Mostre os QR codes da wallet, um por vez.")
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    continue
                data, _, _ = detector.detectAndDecode(frame)
                if data:
                    decoded = decode_qr_frame(data)
                    if decoded:
                        index, total, chunk = decoded
                        frames[index] = chunk
                        self.after(0, self._log, f"Frame {len(frames)}/{total} recebido")
                        if len(frames) == total:
                            payload = b"".join(frames[i] for i in range(total)).decode("utf-8")
                            self.after(0, self._apply_scanned_payload, payload)
                            break
                if cv2.waitKey(1) & 0xFF == 27:
                    break
        finally:
            cap.release()
            cv2.destroyAllWindows()

    def _apply_scanned_payload(self, payload: str) -> None:
        try:
            data = json.loads(payload)
        except Exception as exc:
            self.after(0, messagebox.showerror, "QR inválido", str(exc))
            return

        if data.get("type") == "pqsb_spend_request":
            lock = data.get("lock")
            if not isinstance(lock, dict):
                self.after(0, messagebox.showerror, "QR inválido", "O pedido não contém um lock válido.")
                return
            self.lock_text.delete("1.0", "end")
            self.lock_text.insert("1.0", json.dumps(lock))
            self.dest_var.set(str(data.get("destination", "")))
            self.fee_var.set(str(data.get("fee_rate_sat_vb", "")))
            self.funding_text.delete("1.0", "end")
            self.funding_text.insert("1.0", str(data.get("funding_hex", "")))
            self.detected_var.set(f"{data.get('outpoint', '')} · {data.get('amount_sats', '')} sats")
            self._log("Pedido PQSB carregado.")
            return

        self.lock_text.delete("1.0", "end")
        self.lock_text.insert("1.0", payload)
        self._log("Payload lido. Se for o pacote da wallet, use Atualizar saldo online.")
        try:
            self.load_balance_online()
        except Exception as exc:
            self._log(f"Não consegui atualizar saldo automaticamente: {exc}")

    def show_tx_qr(self) -> None:
        raw = self.raw_var.get().strip()
        if not raw:
            messagebox.showwarning("Nada para exibir", "Assine uma transação antes.")
            return
        try:
            import qrcode
            from PIL import Image, ImageTk
        except Exception:
            messagebox.showerror("Dependência ausente", "Instale as dependências: pip install -r requirements.txt")
            return

        frames = encode_qr_frames(raw)
        top = tk.Toplevel(self)
        top.title("QR da transação")
        top.geometry("560x640")
        image_label = ttk.Label(top)
        image_label.pack(padx=16, pady=16)
        info = ttk.Label(top, text="")
        info.pack()
        state = {"index": 0}

        def render():
            text = frames[state["index"]]
            img = qrcode.make(text).convert("RGB")
            img = img.resize((480, 480))
            photo = ImageTk.PhotoImage(img)
            image_label.configure(image=photo)
            image_label.image = photo
            info.configure(text=f"Frame {state['index'] + 1}/{len(frames)}")

        def next_frame():
            state["index"] = (state["index"] + 1) % len(frames)
            render()

        ttk.Button(top, text="Próximo", command=next_frame).pack(pady=8)
        render()

    def load_balance_online(self) -> None:
        try:
            lock_data = self._lock_data_from_text()
            lock_data = self._ensure_script_hex(lock_data)
            if len(lock_data["script"]) % 2:
                raise ValueError("O campo script do lock tem tamanho ímpar. Verifique se copiou o lock inteiro.")
            address = p2wsh_address(lock_data["script"])
            with urllib.request.urlopen(f"https://mempool.space/api/address/{address}/utxo", timeout=20) as resp:
                utxos = json.loads(resp.read().decode())
            if not utxos:
                messagebox.showinfo("Sem saldo", "Nenhum UTXO encontrado para este cofre.")
                return
            self.utxos = [
                {
                    "txid": u["txid"],
                    "vout": u["vout"],
                    "value": u["value"],
                }
                for u in utxos
            ]
            labels = [f"{u['txid']}:{u['vout']} · {u['value']} sats" for u in self.utxos]
            self.utxo_combo.configure(values=labels)
            self.utxo_var.set(labels[0])
            self._select_online_utxo(0)
        except Exception as exc:
            messagebox.showerror("Falha ao buscar saldo", str(exc))

    def _pqsb_repo(self) -> pathlib.Path:
        value = self.repo_var.get().strip() or str(pathlib.Path.home() / "PQSB" / "pqai-btc-everything" / "implementation-app")
        repo = pathlib.Path(value).expanduser()
        if not repo.is_dir():
            fallback = pathlib.Path.home() / "PQSB" / "pqai-btc-everything" / "implementation-app"
            if fallback.is_dir():
                repo = fallback
        if not repo.is_dir() or not (repo / "qsb2").is_dir():
            raise ValueError(f"PQSB não encontrado em:\n{repo}\n\nAjuste o caminho ou rode o install-windows.bat.")
        return repo

    def _ensure_script_hex(self, lock_data: dict) -> dict:
        script = clean_hex(str(lock_data.get("script", "")))
        if script and len(script) % 2 == 0:
            lock_data["script"] = script
            return lock_data

        repo = self._pqsb_repo()
        handle = tempfile.NamedTemporaryFile("w", delete=False, suffix=".json")
        json.dump(lock_data, handle)
        handle.close()
        code = (
            "import json,sys;"
            "sys.path.insert(0,sys.argv[1]);"
            "from qsb2.p2wsh_pins import PinLock;"
            "d=json.load(open(sys.argv[2]));"
            "lock=PinLock([int(x,16) for x in d['scalars']],int(d['key'],16),tuple(d['limits']),d['pins']);"
            "print(lock.script.hex())"
        )
        proc = subprocess.run(
            ["python3", "-c", code, str(repo), handle.name],
            cwd=str(repo),
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0:
            raise ValueError(proc.stderr.strip() or "Não consegui reconstruir o script do lock.")
        lock_data["script"] = proc.stdout.strip()
        return lock_data

    def _lock_data_from_text(self) -> dict:
        raw = self.lock_text.get("1.0", "end").strip()
        if not raw:
            raise ValueError("Cole o lock.json antes de continuar.")
        start = raw.find("{")
        if start < 0:
            raise ValueError("Não encontrei um objeto JSON no campo do lock.")
        lock, _ = json.JSONDecoder().raw_decode(raw[start:])
        if isinstance(lock.get("script"), str):
            lock["script"] = re.sub(r"[^0-9a-fA-F]", "", lock["script"])
        if isinstance(lock.get("key"), str):
            lock["key"] = re.sub(r"[^0-9a-fA-F]", "", lock["key"])
        if isinstance(lock.get("scalars"), list):
            lock["scalars"] = [re.sub(r"[^0-9a-fA-F]", "", str(v)) for v in lock["scalars"]]
        return lock

    def _select_online_utxo(self, index: int) -> None:
        if not self.utxos:
            return
        utxo = self.utxos[index]
        outpoint = f"{utxo['txid']}:{utxo['vout']}"
        amount = utxo["value"]
        self.detected_var.set(f"{outpoint} · {amount} sats")
        with urllib.request.urlopen(f"https://mempool.space/api/tx/{utxo['txid']}/hex", timeout=20) as resp:
            funding_hex = resp.read().decode().strip()
        self.funding_text.delete("1.0", "end")
        self.funding_text.insert("1.0", funding_hex)
        self._log(f"Funding carregado online: {outpoint}")

    def _log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def sign(self) -> None:
        try:
            repo = self._pqsb_repo()
        except Exception as exc:
            messagebox.showerror("PQSB não encontrado", str(exc))
            return
        destination = self.dest_var.get().strip()

        try:
            fee_rate = float(self.fee_var.get().strip())
        except ValueError:
            messagebox.showerror("Taxa inválida", "Informe a taxa em sat/vB.")
            return

        if not destination:
            messagebox.showerror("Destino ausente", "Informe o endereço de destino.")
            return
        if fee_rate <= 0:
            messagebox.showerror("Taxa inválida", "Informe uma taxa positiva em sat/vB.")
            return

        try:
            lock_data = self._lock_data_from_text()
            lock_data = self._ensure_script_hex(lock_data)
            lock_path = self._write_temp(lock_data, "lock", ".json")
            lock_script_hex = lock_data["script"]
            funding_raw = re.sub(r"[^0-9a-fA-F]", "", self.funding_text.get("1.0", "end").strip())
            if not funding_raw:
                raise ValueError("Cole o funding hex ou clique em Atualizar saldo online.")
            if len(funding_raw) % 2:
                raise ValueError("O funding hex tem tamanho ímpar. Verifique se copiou o hex inteiro.")
            funding_path = self._write_temp(funding_raw, "funding", ".hex")
            outpoint, amount = find_lock_output(funding_raw, lock_script_hex)
            vsize = self._vsize_for(lock_path, destination, repo)
            fee = math.ceil(fee_rate * vsize)
        except Exception as exc:
            messagebox.showerror("Não consegui identificar o UTXO", str(exc))
            return

        if fee >= amount:
            messagebox.showerror("Taxa inválida", "A taxa precisa ser menor que o valor do cofre.")
            return

        self.detected_var.set(f"{outpoint} · {amount} sats")

        self.raw_var.set("")
        self.txid_var.set("")
        self._log("Iniciando assinatura PQSB...")
        threading.Thread(target=self._run, args=(repo, lock_path, funding_path, outpoint, amount, destination, fee), daemon=True).start()

    def _vsize_for(self, lock_path: pathlib.Path, destination: str, repo: pathlib.Path) -> int:
        code = (
            "import sys;"
            "sys.path.insert(0,sys.argv[1]);"
            "from qsb2.p2wsh_pins import from_json;"
            "from qsb2.tx import script_of_address;"
            "d=__import__('json').load(open(sys.argv[2]));"
            "lock=from_json(d);"
            "print(lock.spend_vsize(script_of_address(sys.argv[3], d['network'])))"
        )
        proc = subprocess.run(
            ["python3", "-c", code, str(repo), str(lock_path), destination],
            cwd=str(repo),
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0:
            raise ValueError(proc.stderr.strip() or "Não consegui calcular o vsize.")
        return int(proc.stdout.strip())

    def _write_temp(self, content, prefix: str, suffix: str) -> pathlib.Path:
        handle = tempfile.NamedTemporaryFile("w", delete=False, prefix=prefix, suffix=suffix)
        if isinstance(content, dict):
            handle.write(json.dumps(content))
        else:
            handle.write(content)
        handle.close()
        return pathlib.Path(handle.name)

    def _run(
        self,
        repo: pathlib.Path,
        lock_path: pathlib.Path,
        funding_path: pathlib.Path,
        outpoint: str,
        amount: int,
        destination: str,
        fee: int,
    ) -> None:
        spend_path = lock_path.with_suffix(".spend.hex")
        args = [
            "python3",
            "-m",
            "qsb2",
            "p2wsh",
            "spend",
            str(lock_path),
            "--outpoint",
            outpoint,
            "--amount",
            str(amount),
            "--to",
            destination,
            "--fee",
            str(fee),
            "--funding",
            str(funding_path),
        ]
        try:
            proc = subprocess.run(args, cwd=str(repo), capture_output=True, text=True, timeout=4 * 60 * 60)
            self.after(0, self._log, proc.stdout)
            if proc.stderr:
                self.after(0, self._log, proc.stderr)
            if proc.returncode != 0:
                raise RuntimeError("O assinador terminou com erro.")

            if not spend_path.is_file():
                raise RuntimeError("O arquivo de transação assinada não foi encontrado.")
            raw = spend_path.read_text().strip()
            m = re.search(r"spend ([0-9a-fA-F]{64})", proc.stdout)
            if not m:
                raise RuntimeError("Não foi possível extrair o txid da saída.")
            txid = m.group(1)
            self.after(0, self.raw_var.set, raw)
            self.after(0, self.txid_var.set, txid)
            self.after(0, self._log, f"Concluído. txid: {txid}")
            self.after(0, messagebox.showinfo, "Assinado", "Transação assinada. Transmita manualmente quando quiser.")
        except Exception as exc:
            self.after(0, self._log, f"Erro: {exc}")
            self.after(0, messagebox.showerror, "Erro", str(exc))


if __name__ == "__main__":
    app = PqsbOfflineSigner()
    app.mainloop()
