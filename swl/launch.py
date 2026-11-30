"""Arrancar el juego a traves de Steam y entrar directo al servidor."""

from __future__ import annotations

import os
import subprocess


def play(steam_path: str | None, host: str, port: int) -> None:
    """Steam -applaunch 108600 +connect host:port (la cuenta guardada rellena el usuario)."""
    args = ["+connect", f"{host}:{port}"]
    exe = os.path.join(steam_path, "steam.exe") if steam_path else None
    if exe and os.path.isfile(exe):
        subprocess.Popen([exe, "-applaunch", "108600", *args], close_fds=True,
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
        return
    os.startfile("steam://rungameid/108600")  # type: ignore[attr-defined]
