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
    return viewpoint_first(mods + extra)


def viewpoint_first(mods: list[str]) -> list[str]:
    """Con Viewpoint, ZombieBuddy va primero y Viewpoint justo detrás (si no, hay coches y objetos que no se ven)."""
    if "Viewpoint" not in mods:
        return mods
    return ["ZombieBuddy", "Viewpoint"] + [m for m in mods if m not in ("ZombieBuddy", "Viewpoint")]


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


def menu_list(order: list[str], cfg: dict, infos: dict) -> list[str]:
    """Mods que van activos en el menu principal, en el orden del servidor.

    Al conectar, el juego recarga SIEMPRE el Lua con la lista del servidor (ConnectToServerState.
    receiveServerOptions -> Core.ResetLua, sin condicion): cargar los 300 mods en el menu es trabajo
    doble. En el menu basta lo que solo se puede cargar al arrancar (mods Java de ZombieBuddy), la guia
    de modelos HD, lo que pide `menu_mods` en la configuracion y sus dependencias. Medido el 01/12:
    el arranque baja de 2:37 a 1:52.
    """
    want = set(cfg.get("menu_mods", [])) | set(cfg.get("approved_jars", {}))
    for chain in (cfg.get("order_rules") or {}).get("chains", []):
        want |= set(chain)
    pending = list(want)
    while pending:
        mi = infos.get(pending.pop())
        for r in (mi.require if mi else []):
            if r not in want:
                want.add(r)
                pending.append(r)
    return [m for m in normalize(order) if m in want]


def plan_menu(server_mods: list[str], cfg: dict, libs: list[str], path: str | None = None
              ) -> tuple[list[str], list[str], list[str], dict]:
    """(lista del menu, extras incompatibles a quitar, mods en ciclo, infos) para escribir default.txt."""
    order, cycle, infos = ordered(server_mods, cfg, libs)
    menu = menu_list(order, cfg, infos) if cfg.get("menu_mods") else order
    drop = conflicting_extras(order, read_current(path), infos)
    drop += [m for m in order if m not in set(menu)]  # mods del servidor: se cargan al conectar
    return menu, drop, cycle, infos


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


def fix_viewpoint_order(backup: BackupSession, path: str | None = None) -> bool:
    """Recoloca Viewpoint en la lista que ya tiene el jugador, sin quitar ni añadir mods suyos. True si cambia."""
    path = path or default_txt_path()
    current = read_current(path)
    fixed = viewpoint_first(current)
    if fixed == current:
        return False
    backup.save(path)
    atomic_write(path, render(fixed).encode("utf-8"))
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
