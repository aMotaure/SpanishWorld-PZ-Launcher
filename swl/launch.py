"""Arrancar el juego a traves de Steam y entrar directo al servidor.

La entrada directa la hace el mod SW_AutologinLauncher (pack Nucleo): el launcher deja en
Zomboid/mod_storage/sw_autologinlauncher/ (antes de 42.23, Zomboid/Lua/) un aviso de UN SOLO USO que caduca a los 15 minutos, con el
servidor y la cuenta de ESTE jugador; el mod lo lee en el menu principal, lo vacia y conecta.
Sin +connect: esa ruta abre la ventana de usuario y contrasena del juego.
"""

from __future__ import annotations

import os
import subprocess
import threading
import time

TICKET_NAME = "SWLauncher_connect.txt"
TICKET_TTL_S = 900
AUTOLOGIN_MOD = "SW_AutologinLauncher"


def ticket_path() -> str:
    """42.23: getFileReader de un mod lee de Zomboid/mod_storage/<id en minusculas>/."""
    return os.path.join(os.path.expanduser("~"), "Zomboid", "mod_storage", AUTOLOGIN_MOD.lower(), TICKET_NAME)


def legacy_ticket_path() -> str:
    return os.path.join(os.path.expanduser("~"), "Zomboid", "Lua", TICKET_NAME)


def _clean(v: object) -> str:
    return str(v).replace("\r", "").replace("\n", "")


def write_ticket(name: str, host: str, port: int, user: str, pwd_hash: str, server_password: str = "") -> str:
    lines = ["v=1", f"issued={int(time.time() * 1000)}", f"name={_clean(name)}", f"host={_clean(host)}",
             f"port={int(port)}", f"user={_clean(user)}", f"hash={_clean(pwd_hash)}",
             f"spass={_clean(server_password)}"]
    for path in (legacy_ticket_path(), ticket_path()):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        os.replace(tmp, path)
    return ticket_path()


def wipe_ticket() -> None:
    for path in (legacy_ticket_path(), ticket_path()):
        try:
            if os.path.isfile(path) and os.path.getsize(path) > 0:
                with open(path, "w", encoding="utf-8"):
                    pass
        except OSError:
            pass


def wipe_ticket_later(seconds: int = TICKET_TTL_S) -> None:
    def run() -> None:
        time.sleep(seconds)
        wipe_ticket()
    threading.Thread(target=run, daemon=True).start()


def options_path() -> str:
    return os.path.join(os.path.expanduser("~"), "Zomboid", "options.ini")


def disable_focus_pause(backup) -> bool:  # type: ignore[no-untyped-def]
    """Quita "Pausar cuando se pierda el foco": con ella el juego carga a la mitad de velocidad detras del
    launcher y no pasa del menu. En multijugador no pausa nada. True si se ha cambiado."""
    import re

    from .backup import atomic_write

    path = options_path()
    if not os.path.isfile(path):
        return False
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    if not re.search(r"(?m)^focusloss=true\s*$", text):
        return False
    backup.save(path)
    atomic_write(path, re.sub(r"(?m)^focusloss=true(\s*)$", r"focusloss=false\1", text).encode("utf-8"))
    return True


def apply_textures(compress: bool, backup) -> None:  # type: ignore[no-untyped-def]
    """Eleccion de compresion de texturas: la lee SW_MemoriaCliente y se refleja en options.ini."""
    import re

    from .backup import atomic_write

    flag = os.path.join(os.path.dirname(options_path()), "Lua", "SWLauncher_texturas.txt")
    os.makedirs(os.path.dirname(flag), exist_ok=True)
    atomic_write(flag, b"con_compresion" if compress else b"sin_compresion")
    path = options_path()
    if not os.path.isfile(path):
        return
    with open(path, "rb") as f:
        data = f.read()
    value = b"true" if compress else b"false"
    new = re.sub(rb"(?m)^textureCompression=(true|false)", b"textureCompression=" + value, data)
    if new != data:
        backup.save(path)
        atomic_write(path, new)


def play(steam_path: str | None) -> None:
    """Abre Project Zomboid a traves de Steam (sin +connect)."""
    exe = os.path.join(steam_path, "steam.exe") if steam_path else None
    if exe and os.path.isfile(exe):
        subprocess.Popen([exe, "-applaunch", "108600"], close_fds=True,
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
        return
    os.startfile("steam://rungameid/108600")  # type: ignore[attr-defined]
