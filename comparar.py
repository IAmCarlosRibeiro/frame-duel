import csv
import ctypes
from ctypes import wintypes
from datetime import datetime
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from PIL import ImageTk
from visual import BG, PANEL, EDGE, TEXT, MUTED, MINT, BLUE, METRICS, badge, graphics, number
from uuid import uuid4
import winsound

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ["LOCALAPPDATA"]) / "FrameDuel" if getattr(sys, "frozen", False) else ROOT
SETTINGS = DATA / "preferencias.json"
COLLECTOR = ROOT / "PresentMon-2.6.1-x64.exe"
SCRIPT = ROOT / "capturar.ps1"
kernel = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)
kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel.OpenProcess.restype = wintypes.HANDLE
kernel.CloseHandle.argtypes = [wintypes.HANDLE]
kernel.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
]
psapi.EnumProcesses.argtypes = [
    ctypes.POINTER(wintypes.DWORD), wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)
]


def normalized(path):
    return os.path.normcase(os.path.realpath(path))


def matching_processes(executable):
    size = 1024
    while True:
        ids = (wintypes.DWORD * size)()
        used = wintypes.DWORD()
        if not psapi.EnumProcesses(ids, ctypes.sizeof(ids), ctypes.byref(used)):
            raise ctypes.WinError(ctypes.get_last_error())
        if used.value < ctypes.sizeof(ids):
            break
        size *= 2
    target = normalized(executable)
    filename = os.path.basename(target)
    matches = []
    for pid in ids[:used.value // ctypes.sizeof(wintypes.DWORD)]:
        handle = kernel.OpenProcess(0x1000, False, pid)  # Query limited information.
        if not handle:
            continue
        try:
            buffer = ctypes.create_unicode_buffer(32768)
            length = wintypes.DWORD(len(buffer))
            if kernel.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(length)):
                if os.path.basename(buffer.value).lower() == filename and normalized(buffer.value) == target:
                    matches.append(pid)
        finally:
            kernel.CloseHandle(handle)
    return matches


def measure(path, game_pid):
    chains = {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        required = {"ProcessID", "SwapChainAddress", "TimeInSeconds"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("O PresentMon não registrou quadros desse processo.")
        for row in reader:
            if row["ProcessID"] != str(game_pid):
                continue
            try:
                timestamp = float(row["TimeInSeconds"])
            except (ValueError, TypeError):
                continue
            if math.isfinite(timestamp):
                chains.setdefault(row["SwapChainAddress"], []).append(timestamp)
    if not chains:
        raise ValueError("Nenhum quadro registrado. Selecione o executável que renderiza o jogo.")
    chain, times = max(chains.items(), key=lambda item: len(item[1]))
    times = sorted(set(times))
    intervals = [(right - left) * 1000 for left, right in zip(times, times[1:])]
    if not intervals:
        raise ValueError("Quadros insuficientes. Jogue por mais tempo antes de parar.")
    slow = sorted(intervals, reverse=True)[:math.ceil(len(intervals) / 100)]
    return dict(fps=1000 / statistics.mean(intervals), low=1000 / statistics.mean(slow),
                p99=sorted(intervals)[math.ceil(len(intervals) * .99) - 1],
                peak=1000 / min(intervals), median=statistics.median(intervals),
                frames=len(times), seconds=times[-1] - times[0], swap_chain=chain)


class Comparator:
    def __init__(self, root):
        self.root = root
        root.title("Frame Duel | Comparador de Builds")
        root.geometry("1090x750")
        root.minsize(840, 650)
        root.configure(background=BG)
        self.icon = ImageTk.PhotoImage(badge(64))
        root.iconphoto(True, self.icon)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", background=BG, foreground=TEXT, font=("Segoe UI", 10))
        style.configure("TButton", background=PANEL, foreground=TEXT, bordercolor=EDGE, padding=(12, 8))
        style.map("TButton", background=[("active", EDGE)], foreground=[("disabled", MUTED)])
        style.configure("Accent.TButton", background=MINT, foreground=BG)
        style.map("Accent.TButton", background=[("active", "#9fffe6"), ("disabled", PANEL)],
                  foreground=[("disabled", MUTED)])
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=TEXT,
                        rowheight=30, bordercolor=EDGE)
        style.configure("Treeview.Heading", background=EDGE, foreground=TEXT, font=("Segoe UI", 10, "bold"))
        style.map("Treeview", background=[("selected", "#31557b")])
        style.configure("TRadiobutton", indicatorbackground=PANEL, indicatorforeground=MINT)
        style.map("TRadiobutton", background=[("active", PANEL)])
        style.configure("TSpinbox", fieldbackground=PANEL, foreground=TEXT, arrowcolor=TEXT)
        self.index = 0
        self.folder = None
        self.work = None
        self.state = "idle"
        self.closing = False
        self.hotkey = False
        self.pending = []
        self.results = {}
        self.matches = []
        self.next_scan = 0
        try:
            prefs = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            prefs = {}
        self.builds = prefs.get("builds", [
            [prefs.get(name, "") or Path(prefs[key]).stem, prefs[key]]
            for name, key in (("name_a", "a"), ("name_b", "b"))
            if prefs.get(key) and (key != "b" or prefs.get("mode") == "duel")
        ])
        self.stop_mode = tk.StringVar(value=prefs.get("stop_mode", "timed"))
        self.seconds = tk.StringVar(value=str(prefs.get("seconds", 90)))
        self.status = tk.StringVar(value="Adicione o executável que renderiza o jogo.")
        panel = ttk.Frame(root, padding=22)
        panel.pack(fill="both", expand=True)
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(2, weight=1)
        panel.rowconfigure(6, weight=1)
        header = ttk.Frame(panel)
        header.grid(row=0, sticky="ew", pady=(0, 16))
        ttk.Label(header, image=self.icon).pack(side="left", padx=(0, 13))
        heading = ttk.Frame(header)
        heading.pack(side="left")
        ttk.Label(heading, text="FRAME DUEL", foreground=MINT, font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(heading, text="Comparador de Builds", font=("Segoe UI", 24, "bold")).pack(anchor="w")
        tools = ttk.Frame(panel)
        tools.grid(row=1, sticky="ew", pady=(0, 5))
        ttk.Label(tools, text="Fila de builds", font=("Segoe UI", 13, "bold")).pack(side="left", padx=(0, 16))
        self.inputs = []
        for label, command in (("Adicionar EXE", self.browse), ("Renomear", self.rename),
                               ("Mover ↑", lambda: self.move(-1)), ("Mover ↓", lambda: self.move(1)),
                               ("Remover", self.remove)):
            button = ttk.Button(tools, text=label, command=command)
            button.pack(side="left", padx=(0, 5))
            self.inputs.append(button)
        self.queue = self.make_table(panel, 2, ("name", "path"), ("Build", "Executável"), (210, 680), 4)
        self.refresh_queue()
        timing = ttk.Frame(panel)
        timing.grid(row=3, sticky="w", pady=(11, 6))
        for label, value in (("Por tempo", "timed"), ("Até eu parar", "manual")):
            radio = ttk.Radiobutton(timing, text=label, value=value, variable=self.stop_mode, command=self.controls)
            radio.pack(side="left", padx=(0, 12))
            self.inputs.append(radio)
        self.duration = ttk.Spinbox(timing, from_=1, to=86400, width=7, textvariable=self.seconds)
        self.duration.pack(side="left")
        ttk.Label(timing, text="segundos por build", foreground=MUTED).pack(side="left", padx=6)
        buttons = ttk.Frame(panel)
        buttons.grid(row=4, sticky="w", pady=5)
        self.primary = ttk.Button(buttons, text="Preparar teste", command=self.action, style="Accent.TButton")
        self.primary.pack(side="left", padx=(0, 8))
        self.cancel = ttk.Button(buttons, text="Encerrar teste", command=self.end)
        self.cancel.pack(side="left", padx=(0, 8))
        self.open_report = ttk.Button(buttons, text="Abrir pasta do resultado", command=self.open_folder)
        self.open_report.pack(side="left", padx=(0, 8))
        self.open_image = ttk.Button(buttons, text="Ver imagem", command=self.show_image)
        self.open_image.pack(side="left")
        ttk.Label(panel, textvariable=self.status, wraplength=765, foreground=MINT).grid(
            row=5, sticky="w", pady=(6, 8))
        columns = ("build", *(key for key, _ in METRICS))
        labels = ("Build", *(label for _, label in METRICS))
        self.table = self.make_table(panel, 6, columns, labels, (150, 94, 99, 72, 76, 131, 71, 82), 5)
        ttk.Label(panel, text="Abra pelo launcher habitual • Ctrl + Shift + End inicia ou para a captura",
                  foreground=MUTED).grid(row=7, sticky="w", pady=(9, 0))
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.controls()
        self.tick()

    def make_table(self, panel, row, columns, labels, widths, height):
        wrapper = ttk.Frame(panel)
        wrapper.grid(row=row, sticky="nsew")
        tree = ttk.Treeview(wrapper, columns=columns, show="headings", height=height, selectmode="browse")
        scroll = ttk.Scrollbar(wrapper, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        for key, label, width in zip(columns, labels, widths):
            tree.heading(key, text=label)
            tree.column(key, width=width, minwidth=50,
                        anchor="w" if key in ("build", "name", "path") else "center")
        return tree

    def refresh_queue(self, selection=None):
        self.queue.delete(*self.queue.get_children())
        for i, (name, path) in enumerate(self.builds):
            self.queue.insert("", "end", iid=str(i), values=(f"{i + 1:02}  {name}", path))
        if selection is not None:
            self.queue.selection_set(str(selection))
            self.queue.see(str(selection))

    def selected(self):
        selection = self.queue.selection()
        return int(selection[0]) if selection else None

    def browse(self):
        paths = filedialog.askopenfilenames(title="Selecione os executáveis que renderizam o jogo",
                                            filetypes=[("Executáveis", "*.exe")])
        for path in paths:
            self.builds.append([Path(path).stem, path])
        if paths:
            self.refresh_queue(len(self.builds) - 1)

    def rename(self):
        index = self.selected()
        if index is not None:
            name = simpledialog.askstring("Renomear build", "Nome no relatório",
                                         initialvalue=self.builds[index][0], parent=self.root)
            if name and name.strip():
                self.builds[index][0] = name.strip()
                self.refresh_queue(index)

    def move(self, direction):
        index = self.selected()
        if index is not None and 0 <= index + direction < len(self.builds):
            target = index + direction
            self.builds[index], self.builds[target] = self.builds[target], self.builds[index]
            self.refresh_queue(target)

    def remove(self):
        index = self.selected()
        if index is not None:
            self.builds.pop(index)
            self.refresh_queue(min(index, len(self.builds) - 1) if self.builds else None)

    def show_image(self):
        if self.folder:
            image = self.folder / "Relatorio-01.png"
            if image.exists():
                os.startfile(image)

    def controls(self):
        idle = self.state == "idle"
        for widget in self.inputs:
            widget.configure(state="normal" if idle else "disabled")
        self.duration.configure(state="normal" if idle and self.stop_mode.get() == "timed" else "disabled")
        text = {"idle": "Preparar teste", "waiting": "Iniciar captura", "launching": "Parar captura",
                "recording": "Parar captura", "stopping": "Finalizando…"}[self.state]
        self.primary.configure(text=text, state="disabled" if self.state == "stopping" else "normal")
        self.cancel.configure(state="normal" if self.state == "waiting" else "disabled")
        self.open_report.configure(state="normal" if self.folder else "disabled")
        self.open_image.configure(state="normal" if self.folder and (self.folder / "Relatorio-01.png").exists()
                                  else "disabled")

    def prepare(self):
        pending = []
        if not self.builds:
            raise ValueError("Adicione pelo menos um executável.")
        for i, (name, executable) in enumerate(self.builds, 1):
            path = Path(executable)
            if path.suffix.lower() != ".exe" or not path.is_file():
                raise ValueError(f"Selecione um EXE válido para a build {i}.")
            pending.append((name, path.resolve()))
        duration = int(self.seconds.get()) if self.stop_mode.get() == "timed" else 0
        if self.stop_mode.get() == "timed" and not 1 <= duration <= 86400:
            raise ValueError("Informe uma duração de 1 a 86.400 segundos.")
        if not COLLECTOR.is_file() or not SCRIPT.is_file():
            raise ValueError("O PresentMon ou o script de coleta está faltando na pasta do comparador.")
        folder = DATA / "Capturas" / (datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:6])
        folder.mkdir(parents=True)
        prefs = dict(builds=self.builds, stop_mode=self.stop_mode.get(), seconds=self.seconds.get())
        SETTINGS.write_text(json.dumps(prefs, ensure_ascii=False, indent=2), encoding="utf-8")
        self.folder, self.pending, self.duration_seconds = folder, pending, duration
        self.index = self.attempt = 0
        self.results = {}
        self.table.delete(*self.table.get_children())
        self.wait_for_build()

    def wait_for_build(self):
        self.state = "waiting"
        self.next_scan = 0
        self.controls()

    def scan(self, now):
        name, executable = self.pending[self.index]
        self.matches = matching_processes(executable)
        self.next_scan = now + 1
        label = f"{self.index + 1}/{len(self.pending)} · {name}"
        if not self.matches:
            self.status.set(f"{label} — aguardando {executable.name}. Abra o jogo como de costume.")
        elif len(self.matches) == 1:
            self.status.set(f"{label} — processo encontrado (PID {self.matches[0]}). Inicie a captura quando quiser.")
        else:
            self.status.set(f"{label} — há várias instâncias. Clique em Iniciar captura para escolher o PID.")

    def action(self, from_hotkey=False):
        try:
            if self.state == "idle" and not from_hotkey:
                self.prepare()
            elif self.state == "waiting":
                self.scan(time.monotonic())
                if self.matches:
                    if len(self.matches) > 1:
                        if not from_hotkey:
                            self.choose_pid()
                    else:
                        self.start(self.matches[0])
            elif self.state in ("launching", "recording"):
                self.stop()
        except (OSError, ValueError, RuntimeError) as error:
            self.status.set(str(error))

    def choose_pid(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Escolher instância do jogo")
        dialog.transient(self.root)
        dialog.grab_set()
        ttk.Label(dialog, text="Selecione o PID da instância que você quer medir.", padding=12).pack()
        for pid in self.matches:
            def choose(value=pid):
                dialog.destroy()
                try:
                    self.start(value)
                except (OSError, RuntimeError) as error:
                    self.status.set(str(error))
            ttk.Button(dialog, text=f"PID {pid}", command=choose).pack(fill="x", padx=12, pady=3)
        ttk.Button(dialog, text="Cancelar", command=dialog.destroy).pack(pady=8)

    def start(self, pid):
        if self.state != "waiting" or pid not in matching_processes(self.pending[self.index][1]):
            raise RuntimeError("Essa instância já fechou.")
        self.attempt += 1
        work = self.folder / f"{self.index + 1:03}-{self.attempt:02}"
        work.mkdir()
        args = ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
                "-GameId", str(pid), "-OwnerId", str(os.getpid()), "-Work", str(work),
                "-DurationSeconds", str(self.duration_seconds)]
        shell = ctypes.windll.shell32.ShellExecuteW
        shell.restype = ctypes.c_void_p
        if (shell(None, "runas", "powershell.exe", subprocess.list2cmdline(args), None, 0) or 0) <= 32:
            raise RuntimeError("Autorize o coletor do Windows e tente iniciar a captura novamente.")
        self.work, self.pid = work, pid
        self.started = time.monotonic()
        self.state = "launching"
        self.status.set("Iniciando o PresentMon…")
        self.controls()

    def stop(self):
        (self.work / "stop").touch()
        self.state = "stopping"
        self.stop_deadline = time.monotonic() + 35
        self.status.set("Finalizando a captura e lendo os quadros…")
        self.controls()

    def save_result(self):
        result = measure(self.work / "frames.csv", self.pid)
        name, path = self.pending[self.index]
        result.update(name=name, executable=str(path), pid=self.pid, csv=str(self.work / "frames.csv"),
                      requested_seconds=self.duration_seconds or None)
        key = f"{self.index + 1:02}"
        self.results[key] = result
        report = self.folder / "medidas.json"
        temp = report.with_suffix(".tmp")
        temp.write_text(json.dumps(self.results, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(report)
        self.table.insert("", "end", values=(f"{key} · {name}", *(number(k, result[k]) for k, _ in METRICS)))
        try:
            graphics(self.folder, self.results)
        except (OSError, ValueError) as error:
            messagebox.showwarning("Imagem indisponível", f"Os dados foram salvos. Falha ao gerar a imagem.\n{error}")
        if self.index + 1 < len(self.pending):
            self.index += 1
            self.attempt = 0
            self.wait_for_build()
        else:
            self.end("Medição concluída. Resultados e CSVs salvos.")

    def end(self, message=None):
        self.status.set(message or "Teste encerrado. Capturas concluídas continuam na pasta do resultado.")
        self.state = "idle"
        self.controls()

    def open_folder(self):
        if self.folder:
            os.startfile(self.folder)

    def close(self):
        if self.state in ("launching", "recording", "stopping"):
            self.closing = True
            self.stop()
        else:
            self.root.destroy()

    def tick(self):
        now = time.monotonic()
        pressed = all(ctypes.windll.user32.GetAsyncKeyState(key) & 0x8000 for key in (0x11, 0x10, 0x23))
        try:
            if pressed and not self.hotkey:
                self.action(from_hotkey=True)
            self.hotkey = pressed
            if self.state == "waiting" and now >= self.next_scan:
                self.scan(now)
            elif self.state in ("launching", "recording", "stopping"):
                if (self.work / "failure").exists():
                    raise RuntimeError((self.work / "failure").read_text(encoding="utf-8-sig"))
                if (self.work / "done").exists():
                    self.save_result()
                    if self.closing:
                        self.root.destroy()
                        return
                elif self.state == "launching" and (self.work / "ready").exists():
                    self.state = "recording"
                    self.started = now
                    winsound.MessageBeep()
                elif self.state == "recording":
                    elapsed = int(now - self.started)
                    target = f" / {self.duration_seconds} s" if self.duration_seconds else " s"
                    self.status.set(f"Capturando {self.pending[self.index][0]} · {elapsed}{target}")
                elif self.state == "launching" and now - self.started > 25:
                    self.stop()
                elif self.state == "stopping" and now > self.stop_deadline:
                    raise RuntimeError("O coletor não confirmou o encerramento. Consulte a pasta da captura.")
        except (OSError, ValueError, RuntimeError) as error:
            if self.closing:
                self.root.destroy()
                return
            self.wait_for_build()
            self.next_scan = now + 6
            self.status.set(str(error) + " Você pode repetir a captura.")
        self.root.after(60, self.tick)


if __name__ == "__main__":
    window = tk.Tk()
    Comparator(window)
    window.mainloop()
