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


def conflicting_extras(server_mods: list[str], current: list[str], infos: dict) -> list[str]:
    """Mods extra del jugador incompatibles (segun mod.info, en cualquier sentido) con un mod del servidor."""
    mods = set(normalize(server_mods))
    out: list[str] = []
    for m in normalize(current):
        if m in mods:
            continue
        mine = set(infos[m].incompatible) if m in infos else set()
        theirs = any(m in infos[s].incompatible for s in mods if s in infos)
        if mine & mods or theirs:
            out.append(m)
    return out


def merged(server_mods: list[str], current: list[str], drop: list[str] = ()) -> list[str]:
    """Mods del servidor en su orden y, detras, los extra que ya tenia el jugador (no se pierden),
    salvo los de `drop` (incompatibles con el servidor)."""
    mods = normalize(server_mods)
    extra = [m for m in normalize(current) if m not in set(mods) and m not in set(drop)]
    return mods + extra


def local_mod_dirs() -> list[str]:
    """Carpetas que el juego carga antes que Steam: Zomboid/mods y el buzon Zomboid/Workshop/*/Contents/mods."""
    zomboid = os.path.join(os.path.expanduser("~"), "Zomboid")
    dirs = [os.path.join(zomboid, "mods")]
    ws = os.path.join(zomboid, "Workshop")
    if os.path.isdir(ws):
        dirs += [os.path.join(ws, d, "Contents", "mods") for d in sorted(os.listdir(ws))]
    return dirs


def ordered(server_mods: list[str], cfg: dict, libs: list[str]) -> tuple[list[str], list[str], dict]:
    """Lista del servidor ordenada con los mod.info descargados y las reglas firmadas.
    Devuelve (orden, mods en ciclo, infos)."""
    from . import modcheck, steam

    infos = modcheck.scan(steam.workshop_roots(libs), local_mod_dirs())
    order, cycle = modcheck.sort(normalize(server_mods), infos, modcheck.Rules.from_config(cfg))
    return order, cycle, infos


def matches(server_mods: list[str], path: str | None = None) -> bool:
    current = read_current(path)
    return current == merged(server_mods, current)


def write(server_mods: list[str], backup: BackupSession, path: str | None = None, drop: list[str] = ()) -> bool:
    if not normalize(server_mods):
        raise ValueError("La lista de mods del servidor está vacía")
    path = path or default_txt_path()
    current = read_current(path)
    mods = merged(server_mods, current, drop)
    if current == mods:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    backup.save(path)
    atomic_write(path, render(mods).encode("utf-8"))
    return True


def ensure_mod(mod_id: str, backup: BackupSession, path: str | None = None) -> bool:
    """Anade un mod al final de default.txt si no esta (sin tocar el resto). True si lo anade."""
    path = path or default_txt_path()
    current = read_current(path)
    if mod_id in current:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    backup.save(path)
    atomic_write(path, render(current + [mod_id]).encode("utf-8"))
    return True
