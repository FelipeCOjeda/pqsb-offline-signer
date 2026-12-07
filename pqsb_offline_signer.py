#!/usr/bin/env python3
"""GUI offline para assinar um cofre PQSB-segwit."""

from __future__ import annotations

import pathlib
import re
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk


class PqsbOfflineSigner(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("PQSB Offline Signer")
        self.geometry("820x720")
        self.minsize(720, 640)

        self.repo_var = tk.StringVar(value=str(pathlib.Path.home() / "PQSB" / "pqai-btc-everything" / "implementation-app"))
        self.lock_var = tk.StringVar()
        self.outpoint_var = tk.StringVar()
        self.amount_var = tk.StringVar()
        self.dest_var = tk.StringVar()
        self.fee_var = tk.StringVar()
        self.funding_var = tk.StringVar()
        self.raw_var = tk.StringVar()
        self.txid_var = tk.StringVar()

        self._build_ui()

    def _build_ui(self) -> None:
        pad = {"padx": 8, "pady": 6}

        form = ttk.Frame(self)
        form.pack(fill="x", **pad)

        self._file_row(form, 0, "Caminho do PQSB (implementation-app)", self.repo_var, directory=True)
        self._file_row(form, 1, "lock.json do cofre", self.lock_var, filetypes=[("JSON", "*.json")])
        self._file_row(form, 2, "Funding transaction (hex)", self.funding_var, filetypes=[("Hex", "*.hex *.txt")])

        self._label_entry(form, 3, "Outpoint (txid:vout)", self.outpoint_var)
        self._label_entry(form, 4, "Valor do UTXO (sats)", self.amount_var)
        self._label_entry(form, 5, "Endereço de destino", self.dest_var)
        self._label_entry(form, 6, "Taxa (sats)", self.fee_var)

        buttons = ttk.Frame(self)
        buttons.pack(fill="x", **pad)
        ttk.Button(buttons, text="Assinar offline", command=self.sign).pack(side="left")
        ttk.Button(buttons, text="Copiar transação", command=lambda: self._copy(self.raw_var.get())).pack(side="left", padx=8)
        ttk.Button(buttons, text="Copiar txid", command=lambda: self._copy(self.txid_var.get())).pack(side="left")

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

    def _file_row(self, parent: ttk.Frame, row: int, label: str, var: tk.StringVar, *, directory: bool = False, filetypes=None) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=4)
        entry = ttk.Entry(parent, textvariable=var, width=90)
        entry.grid(row=row, column=1, sticky="ew", padx=8, pady=4)
        ttk.Button(
            parent,
            text="...",
            command=lambda: self._browse(var, directory=directory, filetypes=filetypes),
        ).grid(row=row, column=2, padx=8, pady=4)
        parent.columnconfigure(1, weight=1)

    def _label_entry(self, parent: ttk.Frame, row: int, label: str, var: tk.StringVar) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=4)
        ttk.Entry(parent, textvariable=var, width=90).grid(row=row, column=1, sticky="ew", padx=8, pady=4)
        parent.columnconfigure(1, weight=1)

    def _browse(self, var: tk.StringVar, *, directory: bool = False, filetypes=None) -> None:
        if directory:
            value = filedialog.askdirectory(title="Selecione a pasta do PQSB")
        else:
            value = filedialog.askopenfilename(title="Selecione o arquivo", filetypes=filetypes or [])
        if value:
            var.set(value)

    def _copy(self, value: str) -> None:
        if not value:
            messagebox.showwarning("Nada para copiar", "Gere uma transação antes.")
            return
        self.clipboard_clear()
        self.clipboard_append(value)
        self.update()

    def _log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def sign(self) -> None:
        repo = pathlib.Path(self.repo_var.get().strip()).expanduser()
        lock_path = pathlib.Path(self.lock_var.get().strip()).expanduser()
        funding_path = pathlib.Path(self.funding_var.get().strip()).expanduser()
        outpoint = self.outpoint_var.get().strip()
        destination = self.dest_var.get().strip()

        try:
            amount = int(self.amount_var.get().strip())
            fee = int(self.fee_var.get().strip())
        except ValueError:
            messagebox.showerror("Valores inválidos", "Valor e taxa precisam ser números inteiros em sats.")
            return

        if not repo.is_dir() or not (repo / "qsb2").is_dir():
            messagebox.showerror("PQSB não encontrado", "Informe a pasta implementation-app do repositório PQSB.")
            return
        if not lock_path.is_file():
            messagebox.showerror("Lock ausente", "Selecione o lock.json do cofre.")
            return
        if not funding_path.is_file():
            messagebox.showerror("Funding ausente", "Selecione o arquivo hex da transação de funding.")
            return
        if not re.fullmatch(r"[0-9a-fA-F]{64}:\d{1,6}", outpoint):
            messagebox.showerror("Outpoint inválido", "Use txid:vout.")
            return
        if amount <= 0 or fee <= 0 or fee >= amount:
            messagebox.showerror("Valores inválidos", "Valor e taxa precisam ser positivos e taxa menor que o valor.")
            return
        if not destination:
            messagebox.showerror("Destino ausente", "Informe o endereço de destino.")
            return

        self.raw_var.set("")
        self.txid_var.set("")
        self._log("Iniciando assinatura PQSB...")
        threading.Thread(target=self._run, args=(repo, lock_path, funding_path, outpoint, amount, destination, fee), daemon=True).start()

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
