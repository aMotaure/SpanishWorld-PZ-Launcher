"""Copias de seguridad antes de tocar cualquier fichero del jugador."""

from __future__ import annotations

import datetime
import os
import shutil


def backups_root() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "SpanishWorldLauncher", "backups")


class BackupSession:
    """Una carpeta con fecha por ejecucion. Guarda cada fichero una sola vez."""

    def __init__(self, root: str | None = None) -> None:
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.dir = os.path.join(root or backups_root(), stamp)
        self.saved: dict[str, str] = {}

    def save(self, path: str) -> str | None:
        if path in self.saved:
            return self.saved[path]
        if not os.path.isfile(path):
            return None
        drive, rest = os.path.splitdrive(os.path.abspath(path))
        dst = os.path.join(self.dir, drive.replace(":", ""), rest.lstrip("\\/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(path, dst)
        self.saved[path] = dst
        return dst

    def restore_all(self) -> list[str]:
        restored: list[str] = []
        for original, copy in self.saved.items():
            shutil.copy2(copy, original)
            restored.append(original)
        return restored


def atomic_write(path: str, data: bytes) -> None:
    tmp = path + ".swl_tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
