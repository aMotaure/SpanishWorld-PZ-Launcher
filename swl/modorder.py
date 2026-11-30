"""default.txt del menu principal (Build 42) con los mods del servidor en orden."""

from __future__ import annotations

import os
import re

from .backup import BackupSession, atomic_write


def default_txt_path() -> str:
    return os.path.join(os.path.expanduser("~"), "Zomboid", "mods", "default.txt")


def normalize(server_mods: list[str]) -> list[str]:
    """Quita barras iniciales (formato \\ModID de B42) y duplicados, conservando el orden."""
    seen: set[str] = set()
    out: list[str] = []
    for m in server_mods:
        mid = m.strip().lstrip("\\").strip()
        if mid and mid not in seen:
            seen.add(mid)
            out.append(mid)
    return out


def render(mods: list[str]) -> str:
    lines = ["VERSION = 1,", "", "mods", "{"]
    lines += [f"    mod = {m}," for m in mods]
    lines += ["}", "", "maps", "{", "}", ""]
    return "\r\n".join(lines)


def read_current(path: str | None = None) -> list[str]:
    path = path or default_txt_path()
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    block = re.search(r"(?s)\bmods\s*\{(.*?)\}", text)
    if not block:
        return []
    return re.findall(r"(?m)^\s*mod\s*=\s*(.+?)\s*,?\s*$", block.group(1))


def matches(server_mods: list[str], path: str | None = None) -> bool:
    return read_current(path) == normalize(server_mods)


def write(server_mods: list[str], backup: BackupSession, path: str | None = None) -> bool:
    mods = normalize(server_mods)
    if not mods:
        raise ValueError("La lista de mods del servidor esta vacia")
    path = path or default_txt_path()
    if read_current(path) == mods:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    backup.save(path)
    atomic_write(path, render(mods).encode("utf-8"))
    return True
