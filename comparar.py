from bisect import bisect_right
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
from uuid import uuid4
import winsound
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QFileDialog,
    QFrame, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QListWidget, QListWidgetItem,
    QMainWindow, QMessageBox, QProgressBar, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget)
from visual import METRICS, badge, graphics, number

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ["LOCALAPPDATA"]) / "FrameDuel" if getattr(sys, "frozen", False) else ROOT
SETTINGS = DATA / "preferencias.json"
COLLECTOR = ROOT / "PresentMon-2.6.1-x64.exe"
SCRIPT = ROOT / "capturar.ps1"
FINISH_SOUND = ROOT / "captura-concluida.wav"


def play_finish_sound():
    try:
        winsound.PlaySound(str(FINISH_SOUND), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except RuntimeError:
        # Audio output can be unavailable. Keep processing the measurement.
        pass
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


def peak_fps(times):
    """Count presentations in the busiest complete one-second window."""
    epsilon = 1e-9
    first_end = times[0] + 1
    if times[-1] < first_end - epsilon:
        return None
    first_right = bisect_right(times, first_end + epsilon)
    peak = first_right - 1
    left = 1
    for right in range(first_right, len(times)):
        while times[left] <= times[right] - 1 + epsilon:
            left += 1
        peak = max(peak, right - left + 1)
    return peak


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
                peak=peak_fps(times), median=statistics.median(intervals),
                frames=len(times), seconds=times[-1] - times[0], swap_chain=chain)



THEME = """
QWidget { background: #101218; color: #f2f4f9; font-family: "Segoe UI"; font-size: 13px; }
QLabel { background: transparent; }
QFrame#card, QFrame#capture { background: #181b24; border: 1px solid #2b3040; border-radius: 16px; }
QFrame#capture { background: #1c2030; border-color: #363e57; }
QFrame#metric { background: #11141c; border: 1px solid #292f3e; border-radius: 11px; }
QLabel#brand { font-size: 29px; font-weight: 700; }
QLabel#section { font-size: 21px; font-weight: 650; }
QLabel#muted, QLabel#metricLabel { color: #a7b0c4; }
QLabel#metricValue { color: #c2f985; font-size: 27px; font-weight: 650; }
QLabel#status { color: #e0e6f4; font-size: 15px; }
QLabel#empty { background: #141720; border: 1px dashed #363d50; border-radius: 10px; padding: 14px; color: #9ca7bd; }
QLabel#phase, QLabel#shortcut { color: #bac4d9; background: #262d40; border: 1px solid #3a435a; border-radius: 8px; padding: 6px 10px; }
QLabel#shortcut { background: #141720; }
QPushButton { border: 1px solid #363c4e; border-radius: 8px; padding: 8px 11px; background: #242a39; color: #f2f4f9; font-weight: 600; }
QPushButton:hover { background: #343e54; }
QPushButton:pressed { background: #1d2333; }
QPushButton:focus { border-color: #c2f985; }
QPushButton#primary { background: #c2f985; border-color: #c2f985; color: #18220d; padding: 10px 14px; }
QPushButton#primary:hover { background: #dcffb4; }
QPushButton#secondary { background: #232f29; border-color: #485d43; color: #d6f8b8; }
QPushButton#secondary:hover { background: #344732; }
QPushButton#quiet, QPushButton#compact { background: #202533; padding: 7px 8px; }
QPushButton#segment { background: #151923; }
QPushButton#segment:checked { color: #d9e7ff; background: #344261; border-color: #586d9c; }
QPushButton:disabled, QPushButton#primary:disabled, QPushButton#secondary:disabled, QPushButton#compact:disabled {
    color: #81899d; background: #202431; border-color: #303749;
}
QSpinBox, QLineEdit, QComboBox { border: 1px solid #414961; border-radius: 8px; background: #141824; padding: 7px; selection-background-color: #465779; }
QSpinBox { min-width: 69px; }
QListWidget, QTableWidget { background: #141720; border: 1px solid #292f3e; border-radius: 9px; outline: none; }
QListWidget { padding: 5px; }
QListWidget::item { padding: 4px 9px; border-radius: 6px; background: #202533; }
QListWidget::item:selected, QTableWidget::item:selected { background: #344261; color: #f7faff; }
QTableWidget::item { padding: 5px; }
QHeaderView::section { border: none; background: #202533; color: #afb9cf; padding: 8px 5px; }
QScrollBar:vertical { background: #151923; width: 10px; }
QScrollBar::handle:vertical { background: #46516b; min-height: 24px; border-radius: 4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QProgressBar { background: #10131b; border: none; border-radius: 2px; }
QProgressBar::chunk { background: #c2f985; border-radius: 2px; }
"""


class Comparator(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Frame Duel")
        self.setWindowIcon(QIcon(str(ROOT / "FrameDuel.ico")))
        self.resize(1180, 760)
        self.setMinimumSize(940, 660)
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
        shell = QWidget()
        self.setCentralWidget(shell)
        outer = QVBoxLayout(shell)
        outer.setContentsMargins(28, 22, 28, 22)
        outer.setSpacing(20)

        header = QHBoxLayout()
        header.setSpacing(12)
        icon = QLabel()
        image = badge(48)
        icon.setPixmap(QPixmap.fromImage(QImage(image.tobytes(), 48, 48, QImage.Format.Format_RGBA8888).copy()))
        header.addWidget(icon)
        header.addWidget(self.label("Frame Duel", "brand"))
        header.addStretch()
        header.addWidget(self.label("Ctrl + Shift + End", "shortcut"))
        outer.addLayout(header)

        columns = QHBoxLayout()
        columns.setSpacing(20)
        outer.addLayout(columns, 1)
        queue_card, queue_layout = self.card()
        queue_card.setFixedWidth(306)
        columns.addWidget(queue_card)
        queue_layout.addWidget(self.label("Fila de builds", "section"))
        self.queue_count = self.label("", "muted")
        queue_layout.addWidget(self.queue_count)
        self.queue = QListWidget()
        self.queue.setSpacing(5)
        self.queue.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.queue.currentRowChanged.connect(self.update_queue_actions)
        self.queue.itemDoubleClicked.connect(lambda _: self.rename())
        queue_layout.addWidget(self.queue, 1)
        self.empty_queue = self.label("Adicione o executável que renderiza o jogo.", "empty")
        self.empty_queue.setWordWrap(True)
        self.empty_queue.setAlignment(Qt.AlignmentFlag.AlignCenter)
        queue_layout.addWidget(self.empty_queue, 1)
        self.add_exe = self.button("+  Adicionar executáveis", self.browse, "secondary")
        queue_layout.addWidget(self.add_exe)
        tools = QHBoxLayout()
        tools.setSpacing(6)
        self.up = self.button("↑", lambda: self.move(-1), "compact", "Mover para cima")
        self.down = self.button("↓", lambda: self.move(1), "compact", "Mover para baixo")
        self.rename_button = self.button("Renomear", self.rename, "compact")
        self.remove_button = self.button("Remover", self.remove, "compact")
        for control in (self.up, self.down, self.rename_button, self.remove_button):
            tools.addWidget(control)
        queue_layout.addLayout(tools)

        main = QVBoxLayout()
        main.setSpacing(16)
        columns.addLayout(main, 1)
        capture_card, capture = self.card("capture")
        main.addWidget(capture_card)
        title = QHBoxLayout()
        title.addWidget(self.label("Captura", "section"))
        title.addStretch()
        self.phase = self.label("", "phase")
        title.addWidget(self.phase)
        capture.addLayout(title)
        self.status = self.label("Adicione uma build para preparar a captura.", "status")
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(42)
        self.status.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        capture.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 100)
        self.progress.setFixedHeight(5)
        capture.addWidget(self.progress)
        capture.addSpacing(2)

        options = QHBoxLayout()
        options.setSpacing(8)
        self.timed = QPushButton("Por tempo")
        self.manual = QPushButton("Manual")
        self.modes = QButtonGroup(self)
        for control in (self.timed, self.manual):
            self.modes.addButton(control)
            control.setCheckable(True)
            control.setObjectName("segment")
            control.clicked.connect(self.controls)
            options.addWidget(control)
        self.manual.setChecked(prefs.get("stop_mode") == "manual")
        self.timed.setChecked(not self.manual.isChecked())
        self.seconds = QSpinBox()
        self.seconds.setRange(1, 86400)
        self.seconds.setValue(int(prefs.get("seconds", 90)))
        self.seconds.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.seconds.setSuffix(" s")
        options.addWidget(self.seconds)
        options.addStretch()
        self.cancel = self.button("Encerrar", self.end, "quiet")
        self.primary = self.button("Preparar teste", self.action, "primary")
        self.primary.setMinimumWidth(155)
        options.addWidget(self.cancel)
        options.addWidget(self.primary)
        capture.addLayout(options)

        results_card, results = self.card()
        main.addWidget(results_card, 1)
        result_heading = QHBoxLayout()
        result_heading.addWidget(self.label("Resultados", "section"))
        result_heading.addStretch()
        self.open_report = self.button("Abrir pasta", self.open_folder, "compact")
        self.open_image = self.button("Ver imagem", self.show_image, "secondary")
        result_heading.addWidget(self.open_report)
        result_heading.addWidget(self.open_image)
        results.addLayout(result_heading)
        cards = QHBoxLayout()
        cards.setSpacing(9)
        self.highlight = {}
        for key, label in (("fps", "FPS médio"), ("peak", "Pico em 1 s"), ("low", "1% low"), ("p99", "P99 · ms")):
            frame, layout = self.card("metric")
            layout.setContentsMargins(12, 10, 12, 10)
            layout.setSpacing(4)
            layout.addWidget(self.label(label, "metricLabel"))
            value = self.label("—", "metricValue")
            layout.addWidget(value)
            self.highlight[key] = value
            cards.addWidget(frame, 1)
        results.addLayout(cards)
        self.table = QTableWidget(0, 1 + len(METRICS))
        self.table.setHorizontalHeaderLabels(["Build", "Médio", "Pico (1 s)", "1% low", "P99 (ms)", "Mediana", "Quadros", "Tempo (s)"])
        self.table.horizontalHeaderItem(2).setToolTip("Maior número de apresentações em uma janela completa de 1 segundo")
        self.table.horizontalHeaderItem(5).setToolTip("Tempo de quadro mediano (ms)")
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(37)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.currentCellChanged.connect(self.update_highlights)
        results.addWidget(self.table, 1)
        self.empty_results = self.label("A primeira captura vai aparecer aqui.", "empty")
        self.empty_results.setAlignment(Qt.AlignmentFlag.AlignCenter)
        results.addWidget(self.empty_results, 1)
        self.refresh_queue()
        self.controls()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(60)

    @staticmethod
    def label(text, style):
        label = QLabel(text)
        label.setObjectName(style)
        label.setTextFormat(Qt.TextFormat.PlainText)
        return label

    @staticmethod
    def button(text, action, style, tooltip=None):
        button = QPushButton(text)
        button.setObjectName(style)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        if tooltip:
            button.setToolTip(tooltip)
        button.clicked.connect(lambda checked=False: action())
        return button

    @staticmethod
    def card(style="card"):
        frame = QFrame()
        frame.setObjectName(style)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(17, 15, 17, 15)
        layout.setSpacing(10)
        return frame, layout

    def refresh_queue(self, selection=None):
        self.queue.clear()
        for position, (name, path) in enumerate(self.builds, 1):
            item = QListWidgetItem(f"{position:02}   {name}\n       {Path(path).name}")
            item.setToolTip(path)
            item.setSizeHint(QSize(0, 51))
            self.queue.addItem(item)
        if selection is not None:
            self.queue.setCurrentRow(selection)
        self.queue.setVisible(bool(self.builds))
        self.empty_queue.setVisible(not self.builds)
        count = len(self.builds)
        self.queue_count.setText(f"{count} {'build' if count == 1 else 'builds'} na fila")
        self.update_queue_actions()

    def update_queue_actions(self, *_):
        selection = self.queue.currentRow()
        idle = self.state == "idle"
        self.add_exe.setEnabled(idle)
        self.up.setEnabled(idle and selection > 0)
        self.down.setEnabled(idle and 0 <= selection < len(self.builds) - 1)
        self.rename_button.setEnabled(idle and selection >= 0)
        self.remove_button.setEnabled(idle and selection >= 0)

    def browse(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Selecionar executáveis", "", "Executáveis (*.exe)")
        for path in paths:
            self.builds.append([Path(path).stem, path])
        if paths:
            self.refresh_queue(len(self.builds) - 1)
            self.status.setText("Fila pronta. Escolha a duração e prepare o teste.")
            self.controls()

    def rename(self):
        row = self.queue.currentRow()
        if self.state == "idle" and row >= 0:
            name, confirmed = QInputDialog.getText(self, "Renomear build", "Nome no relatório",
                                                   text=self.builds[row][0])
            if confirmed and name.strip():
                self.builds[row][0] = name.strip()
                self.refresh_queue(row)

    def move(self, direction):
        row = self.queue.currentRow()
        target = row + direction
        if row >= 0 and 0 <= target < len(self.builds):
            self.builds[row], self.builds[target] = self.builds[target], self.builds[row]
            self.refresh_queue(target)

    def remove(self):
        row = self.queue.currentRow()
        if row >= 0:
            self.builds.pop(row)
            self.refresh_queue(min(row, len(self.builds) - 1))
            self.controls()

    def show_image(self):
        if self.folder:
            image = self.folder / "Relatorio-01.png"
            if image.exists():
                os.startfile(image)

    def update_highlights(self, row=-1, *_):
        results = list(self.results.values())
        for key, label in self.highlight.items():
            label.setText(number(key, results[row][key]) if 0 <= row < len(results) else "—")

    def append_result(self, key, name, result):
        self.table.show()
        self.empty_results.hide()
        row = self.table.rowCount()
        self.table.insertRow(row)
        for column, value in enumerate((f"{key}  {name}", *(number(k, result[k]) for k, _ in METRICS))):
            item = QTableWidgetItem(value)
            if column:
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, column, item)
        self.table.setCurrentCell(row, 0)

    def controls(self):
        idle = self.state == "idle"
        self.update_queue_actions()
        self.manual.setEnabled(idle)
        self.timed.setEnabled(idle)
        self.seconds.setVisible(self.timed.isChecked())
        self.seconds.setEnabled(idle)
        actions = {"idle": ("Preparar teste", "Pronto"),
                   "waiting": ("Iniciar captura", "Aguardando jogo"),
                   "launching": ("Parar captura", "Iniciando"),
                   "recording": ("Parar captura", "Gravando"),
                   "stopping": ("Finalizando…", "Finalizando")}
        action, phase = actions[self.state]
        self.phase.setText("Concluído" if idle and self.results else phase)
        self.primary.setText(action)
        self.primary.setEnabled(self.state != "stopping" and bool(self.builds))
        self.cancel.setVisible(self.state == "waiting")
        self.open_report.setEnabled(self.folder is not None)
        self.open_image.setEnabled(bool(self.folder and (self.folder / "Relatorio-01.png").exists()))
        self.empty_results.setVisible(not self.results)
        self.table.setVisible(bool(self.results))
        self.progress.setRange(0, 0 if self.state == "recording" and not self.duration_seconds else 100)
        self.progress.setValue(100 if idle and self.results else 0)
        if self.state == "waiting":
            self.queue.setCurrentRow(self.index)

    def prepare(self):
        pending = []
        if not self.builds:
            raise ValueError("Adicione pelo menos um executável.")
        for i, (name, executable) in enumerate(self.builds, 1):
            path = Path(executable)
            if path.suffix.lower() != ".exe" or not path.is_file():
                raise ValueError(f"Selecione um EXE válido para a build {i}.")
            pending.append((name, path.resolve()))
        duration = self.seconds.value() if self.timed.isChecked() else 0
        if self.timed.isChecked() and not 1 <= duration <= 86400:
            raise ValueError("Informe uma duração de 1 a 86.400 segundos.")
        if not COLLECTOR.is_file() or not SCRIPT.is_file():
            raise ValueError("O PresentMon ou o script de coleta está faltando na pasta do comparador.")
        folder = DATA / "Capturas" / (datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:6])
        folder.mkdir(parents=True)
        prefs = dict(builds=self.builds, stop_mode="timed" if self.timed.isChecked() else "manual",
                     seconds=self.seconds.value())
        SETTINGS.write_text(json.dumps(prefs, ensure_ascii=False, indent=2), encoding="utf-8")
        self.folder, self.pending, self.duration_seconds = folder, pending, duration
        self.index = self.attempt = 0
        self.results = {}
        self.table.setRowCount(0)
        self.update_highlights()
        self.wait_for_build()

    def wait_for_build(self):
        self.state = "waiting"
        self.status.setText(f"Abra {self.pending[self.index][0]} pelo launcher habitual.")
        self.next_scan = 0
        self.controls()

    def scan(self, now):
        name, executable = self.pending[self.index]
        self.matches = matching_processes(executable)
        self.next_scan = now + 1
        label = f"{self.index + 1}/{len(self.pending)} · {name}"
        if not self.matches:
            self.status.setText(f"{label} — aguardando {executable.name}. Abra o jogo como de costume.")
        elif len(self.matches) == 1:
            self.status.setText(f"{label} — processo encontrado (PID {self.matches[0]}). Inicie a captura quando quiser.")
        else:
            self.status.setText(f"{label} — há várias instâncias. Clique em Iniciar captura para escolher o PID.")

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
                            self.status.setText("Há várias instâncias. Clique em Iniciar captura para escolher.")
                    else:
                        self.start(self.matches[0])
            elif self.state in ("launching", "recording"):
                self.stop()
        except (OSError, ValueError, RuntimeError) as error:
            self.status.setText(str(error))

    def choose_pid(self):
        options = [str(pid) for pid in self.matches]
        pid, confirmed = QInputDialog.getItem(self, "Instância do jogo", "PID da instância para medir",
                                              options, 0, False)
        if confirmed:
            self.start(int(pid))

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
        self.status.setText("Iniciando o PresentMon…")
        self.controls()

    def stop(self):
        (self.work / "stop").touch()
        self.state = "stopping"
        self.stop_deadline = time.monotonic() + 35
        self.status.setText("Finalizando a captura e lendo os quadros…")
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
        self.append_result(key, name, result)
        try:
            graphics(self.folder, self.results)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Imagem indisponível", f"Os dados foram salvos. Falha ao gerar a imagem.\n{error}")
        if self.index + 1 < len(self.pending):
            self.index += 1
            self.attempt = 0
            self.wait_for_build()
        else:
            self.end("Medição concluída. Resultados e CSVs salvos.")

    def end(self, message=None):
        self.status.setText(message or "Teste encerrado. Capturas concluídas continuam na pasta do resultado.")
        self.state = "idle"
        self.controls()

    def open_folder(self):
        if self.folder:
            os.startfile(self.folder)

    def closeEvent(self, event):
        if not self.closing and self.state in ("launching", "recording", "stopping"):
            self.closing = True
            if self.state != "stopping":
                self.stop()
            event.ignore()
        else:
            event.accept()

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
                    play_finish_sound()
                    self.save_result()
                    if self.closing:
                        self.close()
                        return
                elif self.state == "launching" and (self.work / "ready").exists():
                    self.state = "recording"
                    self.started = now
                    self.controls()
                    winsound.MessageBeep()
                elif self.state == "recording":
                    elapsed = int(now - self.started)
                    if self.duration_seconds:
                        self.progress.setValue(min(100, round(100 * elapsed / self.duration_seconds)))
                    target = f" / {self.duration_seconds} s" if self.duration_seconds else " s"
                    self.status.setText(f"Capturando {self.pending[self.index][0]} · {elapsed}{target}")
                elif self.state == "launching" and now - self.started > 25:
                    self.stop()
                elif self.state == "stopping" and now > self.stop_deadline:
                    raise RuntimeError("O coletor não confirmou o encerramento. Consulte a pasta da captura.")
        except (OSError, ValueError, RuntimeError) as error:
            if self.closing:
                self.close()
                return
            self.wait_for_build()
            self.next_scan = now + 6
            self.status.setText(str(error) + " Você pode repetir a captura.")



if __name__ == "__main__":
    application = QApplication(sys.argv)
    application.setApplicationName("Frame Duel")
    application.setStyle("Fusion")
    application.setStyleSheet(THEME)
    window = Comparator()
    window.show()
    sys.exit(application.exec())
