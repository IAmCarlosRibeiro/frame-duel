import ctypes
from ctypes import wintypes as wt
from dataclasses import dataclass
from pathlib import Path
import re

import psutil


@dataclass(frozen=True)
class Candidate:
    pid: int
    path: Path
    born: float
    ram: int = 0


def game_paths(selected):
    """Prefer native renderers over launch helpers, scoped to this installation."""
    folder = selected.parent
    stem = selected.stem.lower()
    if stem == 'clancy-game':
        return [selected]
    if stem == 'clancy-native':
        return [folder / 'clancy-game.exe']
    if stem == 'clancy' or re.fullmatch('clancy[ _-]?launcher', stem):
        base = folder if folder.name.lower() == 'bin' else folder / 'bin'
        native = base / 'native' / 'clancy-game.exe'
        legacy = base / 'clancy.exe'
        if native.is_file():
            return [native]
        if stem == 'clancy':
            return [native, selected]
        return [native, legacy, folder / 'clancy.exe']
    name = re.sub(r'[ _-]?launcher$', '', stem).rstrip(' _-')
    if name != stem:
        return [folder / (name + '.exe'), folder / 'bin' / (name + '.exe')] if name else []
    return [selected]


def visible_games():
    user = ctypes.WinDLL('user32')
    callback = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    user.IsWindowVisible.argtypes = [wt.HWND]
    user.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
    user.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    windows = set()

    @callback
    def visit(hwnd, _):
        rect, pid = wt.RECT(), wt.DWORD()
        if (user.IsWindowVisible(hwnd) and user.GetClientRect(hwnd, ctypes.byref(rect))
                and rect.right >= 480 and rect.bottom >= 270):
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            windows.add(pid.value)
        return True

    user.EnumWindows(visit, 0)
    return windows


def detect(selected):
    paths = game_paths(selected)
    names = {p.name.lower() for p in paths + [selected]}
    windows = visible_games()
    known, possible, parents = [], [], set()
    for proc in psutil.process_iter():
        try:
            if proc.pid not in windows and proc.name().lower() not in names:
                continue
            path = Path(proc.exe()).resolve()
            if path == selected:
                parents.add(proc.pid)
            if path in paths:
                known.append(Candidate(proc.pid, path, proc.create_time()))
            elif (proc.pid in windows and path != selected
                  and not re.search('launcher|crash|helper|updater|overlay|setup|compiler|reporter|webview', path.stem, re.I)
                  and path.is_relative_to(selected.parent) and selected.parent != Path(selected.anchor)):
                ram = proc.memory_info().rss
                if ram >= 128 * 1024**2:
                    possible.append((Candidate(proc.pid, path, proc.create_time(), ram), proc))
        except (psutil.Error, OSError, ValueError):
            continue
    if known:
        return sorted(known, key=lambda item: paths.index(item.path))
    if selected.stem.lower().startswith('clancy') or not re.search('launcher$', selected.stem, re.I):
        return []
    candidates = []
    for item, proc in possible:
        try:
            if any(p.pid in parents for p in proc.parents()) or item.path.stem.lower().endswith('-game'):
                candidates.append(item)
        except psutil.Error:
            continue
    return sorted(candidates, key=lambda item: -item.ram)


def still_running(item):
    try:
        proc = psutil.Process(item.pid)
        return proc.create_time() == item.born and Path(proc.exe()).resolve() == item.path
    except (psutil.Error, OSError):
        return False
