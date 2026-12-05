"""Seguimiento del arranque del juego tras pulsar JUGAR (pantalla de carga del launcher).

Lee en directo el DebugLog nuevo del juego y traduce sus fases a un porcentaje real. El juego
carga detras del launcher (que va a pantalla completa y encima de todo) sin recibir el foco: el
launcher quita "Pausar cuando se pierda el foco" (launch.disable_focus_pause). El relevo es cuando
SW_AutologinLauncher escribe "conectando": en ese momento el juego ya pinta la imagen de carga
de Spanish World.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import glob
import os
import re
import subprocess
import threading
import time
from dataclasses import dataclass, field

# (clave, patron en el DebugLog, porcentaje al llegar). Textos del juego en espanol e ingles.
PHASES: list[tuple[str, str | None, int]] = [
    ("boot", None, 0),
    ("mods", r"Loading Mods", 4),
    ("scripts", r"Cargando scripts|Loading Scripts|texturepack: loading", 30),
    ("clothing", r"Cargando ropa|Loading Clothing", 31),
    ("lua", r"Cargando Lua|Loading Lua", 32),
    ("models", r"modelos y animaciones|models and animations", 45),
    ("booting", r"Iniciando el juego|Game booting", 49),
    ("connecting", r"\[SW_AutologinLauncher\] conectando", 50),
]
# Duraciones esperadas (s) de cada fase hasta la siguiente; se ajustan con lo medido en este PC.
DEFAULT_TIMINGS: dict[str, float] = {"boot": 8, "mods": 37, "scripts": 5, "clothing": 5, "lua": 43,
                                     "models": 52, "booting": 14}
_RX = [(k, re.compile(p), pct) for k, p, pct in PHASES if p]
START_TIMEOUT_S = 150
MENU_GRACE_S = 40
APPROVAL_LINE = "Waiting for Java mods approval"
APPROVAL_WAIT_S = 15.0
CONNECT_TIMEOUT_S = 120
# Al conectar, el juego recarga todos los mods del servidor sin pintar (ventana en blanco). Vuelve a
# pintar cuando SpanishWorldScreen dibuja la primera imagen de carga y lo anota.
PAINT_MARKS = ("diag img=media/ui/SWScreen/carga/", "STATE: exit zombie.gameStates.GameLoadingState")
# Entrada en la pantalla de carga: si no llega la marca de la imagen, se cede la pantalla poco despues.
LOADING_MARK = "(inicio de la carga)"
LOADING_GRACE_S = 60
# Linea viva bajo la barra: lo ultimo que el juego dice estar cargando.
_ITEMS = [("mod", re.compile(r"> loading \\?([\w .'\[\]-]{2,60}?)\.?\s*$")),
          ("textures", re.compile(r"texturepack: loading ([\w.-]{2,60}?)\.?\s*$")),
          ("anims", re.compile(r"\[SW_AnimCompress\] AnimSets")),
          ("lua", re.compile(r"Cargando Lua|Loading Lua")),
          ("scripts", re.compile(r"Cargando scripts|Loading Scripts")),
          ("models", re.compile(r"modelos y animaciones|models and animations")),
          ("world", re.compile(r"\(inicio de la carga\)"))]


def _item_of(line: str) -> dict | None:
    for key, rx in _ITEMS:
        m = rx.search(line)
        if m:
            return {"key": key, "name": m.group(1) if m.groups() else ""}
    return None


# Barra de la segunda mitad: (marca en el DebugLog, porcentaje al llegar, segundos hasta la siguiente).
CHECK_STEP = (50, 61, 32)
RELOAD_STEPS = [(None, 61, 10), (r"> loading \S", 64, 8), (r"texturepack: loading", 67, 32),
                (r"AnimSets: recorrer", 82, 15), (r"AnimSets: checksum", 88, 34),
                (r"STATE: exit zombie\.gameStates\.MainScreenState", 96, 2), (r"\(inicio de la carga\)", 97, 8)]
AFTER_BOOT_S = CHECK_STEP[2] + sum(s for _m, _p, s in RELOAD_STEPS)
RELOAD_TIMEOUT_S = 25 * 60
STEAM_STUCK_S = 45
TOTAL_TIMEOUT_S = 20 * 60

user32 = ctypes.WinDLL("user32", use_last_error=True) if os.name == "nt" else None


def _game_pid() -> int | None:
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq ProjectZomboid64.exe", "/FO", "CSV", "/NH"],
                             capture_output=True, text=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r'"ProjectZomboid64\.exe","(\d+)"', out, re.I)
    return int(m.group(1)) if m else None


def _alive(pid: int) -> bool:
    """False solo si es seguro que el proceso ha terminado; ante la duda, sigue vivo."""
    if os.name != "nt":
        return True
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = wt.HANDLE
    k.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
    k.CloseHandle.argtypes = [wt.HANDLE]
    handle = k.OpenProcess(0x1000, False, pid)
    if not handle:
        return ctypes.get_last_error() != 87
    code = wt.DWORD()
    ok = k.GetExitCodeProcess(handle, ctypes.byref(code))
    k.CloseHandle(handle)
    return not ok or code.value == 259


def _window_of(pid: int) -> int | None:
    if not user32:
        return None
    found: list[int] = []
    proc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def cb(hwnd: int, _l: int) -> bool:
        p = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            found.append(hwnd)
        return True

    user32.EnumWindows(proc(cb), 0)
    return found[0] if found else None


def focus(hwnd: int) -> None:
    """Da el foco a la ventana del juego (SetForegroundWindow a secas falla entre procesos)."""
    if not user32 or not hwnd:
        return
    if user32.GetForegroundWindow() == hwnd:
        return
    kernel32 = ctypes.WinDLL("kernel32")
    fg_thread = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
    me = kernel32.GetCurrentThreadId()
    user32.AttachThreadInput(me, fg_thread, True)
    try:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        user32.AttachThreadInput(me, fg_thread, False)


def _kill(pid: int | None) -> None:
    if not pid:
        return
    try:
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=15,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        pass


def logs_dir() -> str:
    return os.path.join(os.path.expanduser("~"), "Zomboid", "Logs")


def _between(base: int, ceiling: int, spent: float, expected: float) -> int:
    return int(base + (ceiling - base) * min(0.95, spent / max(1.0, expected)))


@dataclass
class LaunchWatch:
    timings: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_TIMINGS))
    on_handoff: object = None  # callable(motivo) cuando el juego ya se puede enseñar
    pre_launch: object = None  # callable(watch) -> None | "error": espera mods al dia y lanza el juego
    state: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.hidden_hwnd: int | None = None
        self._lock = threading.Lock()
        self._force = False
        self._painting = False
        self._t0 = time.time()
        self._phase_t: dict[str, float] = {"boot": self._t0}
        self.state = {"status": "starting", "phase": "boot", "percent": 0, "elapsed": 0, "expected": self.expected(),
                      "error": None, "lines": 0, "next_restart_at": None}

    def expected(self) -> int:
        return int(sum(self.timings.get(k, DEFAULT_TIMINGS[k]) for k in DEFAULT_TIMINGS)) + AFTER_BOOT_S

    def snapshot(self) -> dict:
        with self._lock:
            s = dict(self.state)
        s["elapsed"] = int(time.time() - self._t0)
        return s

    def force_show(self) -> None:
        self._force = True

    def _set(self, **kw: object) -> None:
        with self._lock:
            self.state.update(kw)

    def _percent(self, phase: str) -> int:
        keys = [k for k, _p, _pct in PHASES]
        if phase not in keys:
            return 0
        i = keys.index(phase)
        base = PHASES[i][2]
        nxt = PHASES[i + 1][2] if i + 1 < len(PHASES) else 100
        spent = time.time() - self._phase_t.get(phase, time.time())
        exp = max(1.0, self.timings.get(phase, DEFAULT_TIMINGS.get(phase, 10)))
        return int(base + (nxt - base) * min(0.95, spent / exp))

    def measured(self) -> dict[str, float]:
        """Duracion real de cada fase en esta ejecucion (para afinar la barra la proxima vez)."""
        keys = [k for k, _p, _pct in PHASES]
        seen = sorted(((t, k) for k, t in self._phase_t.items()), key=lambda x: x[0])
        out: dict[str, float] = {}
        for (t, k), (t2, _k2) in zip(seen, seen[1:]):
            if k in DEFAULT_TIMINGS and keys.index(_k2) > keys.index(k):
                out[k] = round(t2 - t, 1)
        return out

    def run(self) -> None:
        if callable(self.pre_launch):
            self._set(status="updating", phase="updating")
            error = self.pre_launch(self)
            if error:
                self._set(status="failed", error=error)
                return
            self._t0 = time.time()
            self._phase_t = {"boot": self._t0}
            self._set(status="starting", phase="boot")
            self._force = False  # "Ver el juego ya" durante la espera solo salta la espera de mods
        pid = hwnd = None
        log_fh = None
        phase = "boot"
        order = [k for k, _p, _pct in PHASES]
        booting_at = None
        last_alive = 0.0
        approval_at = None
        asking = False
        while True:
            now = time.time()
            if now - self._t0 > TOTAL_TIMEOUT_S:
                self._handoff("timeout")
                return
            if pid is None:
                pid = _game_pid()
                if pid is None and now - self._t0 > START_TIMEOUT_S:
                    self._set(status="failed", error="no_start")
                    return
            elif now - last_alive > 2:
                last_alive = now
                if not _alive(pid):
                    self._set(status="failed", error="closed")
                    return
            if pid and not hwnd:
                hwnd = _window_of(pid)
            # El juego carga oculto hasta el relevo (se vuelve a ocultar si el juego la muestra).
            if hwnd and user32 and not asking and user32.IsWindowVisible(hwnd):
                user32.ShowWindow(hwnd, 0)  # SW_HIDE
                self.hidden_hwnd = hwnd
            if pid and log_fh is None:
                cands = [p for p in glob.glob(os.path.join(logs_dir(), "*DebugLog*.txt"))
                         if os.path.getmtime(p) >= self._t0 - 2]
                if cands:
                    log_fh = open(max(cands, key=os.path.getmtime), encoding="utf-8", errors="replace")
                    self._set(status="loading")
            if log_fh:
                for line in log_fh.readlines():
                    item = _item_of(line)
                    if item:
                        self._set(item=item)
                    approval_at = time.time() if APPROVAL_LINE in line else None
                    with self._lock:
                        self.state["lines"] += 1
                    for key, rx, _pct in _RX:
                        if order.index(key) > order.index(phase) and rx.search(line):
                            phase = key
                            self._phase_t[key] = time.time()
                            if key == "booting":
                                booting_at = time.time()
            # ZombieBuddy espera a que el jugador apruebe un jar: con la ventana oculta se quedaria colgado.
            if approval_at and time.time() - approval_at > APPROVAL_WAIT_S:
                if not asking:
                    asking = True
                    self.reveal(take_focus=True)
                self._set(phase="approval", percent=self._percent(phase))
                if self._force:
                    self._handoff("forced", hwnd)
                    return
                time.sleep(0.3)
                continue
            asking = False
            self._set(phase=phase, percent=self._percent(phase))
            if phase == "connecting":
                # No se da paso al juego hasta que confirma los mods con el servidor: si Steam no responde o la
                # version no coincide, el juego se queda parado sin decir nada (visto el 01/12).
                result = self._wait_mods_check(log_fh)
                if result in ("version", "steam_stuck", "disconnected"):
                    _kill(pid)
                    self.hidden_hwnd = None
                    self._set(status="failed", error=result)
                    return
                if result == "ok" and self._wait_paint(log_fh, pid, hwnd) == "closed":
                    self.hidden_hwnd = None
                    self._set(status="failed", error="closed")
                    return
                self._handoff("connecting", hwnd)
                return
            if self._force:
                self._handoff("forced", hwnd)
                return
            if booting_at and now - booting_at > MENU_GRACE_S:
                self._handoff("menu", hwnd)  # sin entrada directa: se enseña el menu
                return
            time.sleep(0.3)

    def _wait_mods_check(self, log_fh) -> str:  # type: ignore[no-untyped-def]
        """Tras "conectando": 'ok', 'version', 'steam_stuck', 'disconnected' o 'timeout' (se da paso igual)."""
        start = time.time()
        confirm_at = None
        while time.time() - start < CONNECT_TIMEOUT_S:
            self._set(percent=_between(CHECK_STEP[0], CHECK_STEP[1], time.time() - start, CHECK_STEP[2]))
            for line in log_fh.readlines() if log_fh else []:
                if any(mark in line for mark in PAINT_MARKS):
                    self._painting = True
                    return "ok"
                if "CheckItemState -> Ready" in line:
                    return "ok"
                if "CheckItemState -> Fail" in line:
                    return "version"
                if "WorkshopConfirm" in line and confirm_at is None:
                    confirm_at = time.time()
                    self._set(phase="checking")
                if "OnConnectFailed" in line or "Disconnected," in line:
                    return "disconnected"
                if "ResetLua" in line or "GameLoadingState" in line:
                    return "ok"
            if confirm_at and time.time() - confirm_at > STEAM_STUCK_S:
                return "steam_stuck"
            if self._force:
                return "ok"
            time.sleep(0.3)
        return "timeout"

    def _wait_paint(self, log_fh, pid: int | None, hwnd: int | None) -> str:  # type: ignore[no-untyped-def]
        """Mantiene la pantalla del launcher hasta que el juego vuelve a dibujar: 'ok' o 'closed'."""
        start = last_alive = time.time()
        loading_at = None
        step, step_at = 0, start
        self._set(phase="reloading", percent=RELOAD_STEPS[0][1])
        while not self._painting and time.time() - start < RELOAD_TIMEOUT_S and not self._force:
            for line in log_fh.readlines() if log_fh else []:
                if any(mark in line for mark in PAINT_MARKS) or "Disconnected," in line:
                    return "ok"
                item = _item_of(line)
                if item:
                    self._set(item=item)
                for i in range(len(RELOAD_STEPS) - 1, step, -1):
                    if re.search(RELOAD_STEPS[i][0], line):
                        step, step_at = i, time.time()
                        break
                if LOADING_MARK in line and loading_at is None:
                    loading_at = time.time()
            if loading_at and time.time() - loading_at > LOADING_GRACE_S:
                return "ok"
            if time.time() - last_alive > 2:
                last_alive = time.time()
                if pid and not _alive(pid):
                    return "closed"
            if hwnd and user32 and user32.IsWindowVisible(hwnd):
                user32.ShowWindow(hwnd, 0)
                self.hidden_hwnd = hwnd
            _mark, base, seconds = RELOAD_STEPS[step]
            ceiling = RELOAD_STEPS[step + 1][1] if step + 1 < len(RELOAD_STEPS) else 99
            self._set(percent=_between(base, ceiling, time.time() - step_at, seconds))
            time.sleep(0.3)
        return "ok"

    def reveal(self, take_focus: bool) -> None:
        """Vuelve a mostrar la ventana del juego. El foco solo se pasa si el jugador estaba mirando el launcher."""
        hwnd = self.hidden_hwnd
        if not (hwnd and user32):
            return
        user32.ShowWindow(hwnd, 5)  # SW_SHOW
        self.hidden_hwnd = None
        if take_focus:
            focus(hwnd)

    def _handoff(self, why: str, hwnd: int | None = None) -> None:
        self._set(status="handoff", percent=100 if why == "connecting" else self.state["percent"], reason=why)
        if callable(self.on_handoff):
            self.on_handoff(why)
