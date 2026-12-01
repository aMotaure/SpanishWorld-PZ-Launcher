"""Localizar Steam, sus bibliotecas, Project Zomboid y los mods del Workshop."""

from __future__ import annotations

import os
import string
from dataclasses import dataclass

from . import vdf

APP_ID = "108600"
GAME_MARKER = "ProjectZomboid64.json"


def get_steam_path() -> str | None:
    try:
        import winreg
    except ImportError:
        return None
    for hive, key, value in (
        (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
    ):
        try:
            with winreg.OpenKey(hive, key) as k:
                path = os.path.normpath(str(winreg.QueryValueEx(k, value)[0]))
                if os.path.isdir(path):
                    return path
        except OSError:
            continue
    return None


def get_libraries(steam_path: str | None) -> list[str]:
    libs: list[str] = []

    def add(p: str) -> None:
        p = os.path.normpath(p)
        if os.path.isdir(p) and all(os.path.normcase(p) != os.path.normcase(x) for x in libs):
            libs.append(p)

    if not steam_path:
        return libs
    add(steam_path)
    lf = os.path.join(steam_path, "steamapps", "libraryfolders.vdf")
    if os.path.exists(lf):
        root = vdf.load(lf)
        folders = vdf.get_ci(root, "libraryfolders")
        if isinstance(folders, dict):
            for entry in folders.values():
                if isinstance(entry, dict):
                    p = vdf.get_ci(entry, "path")
                    if isinstance(p, str):
                        add(p)
                elif isinstance(entry, str) and os.path.isdir(entry):
                    add(entry)
    return libs


def _is_game_dir(path: str) -> bool:
    return os.path.isfile(os.path.join(path, GAME_MARKER))


def find_game(libs: list[str]) -> str | None:
    for lib in libs:
        manifest = os.path.join(lib, "steamapps", f"appmanifest_{APP_ID}.acf")
        if not os.path.exists(manifest):
            continue
        state = vdf.get_ci(vdf.load(manifest), "AppState")
        folder = "ProjectZomboid"
        if isinstance(state, dict):
            d = vdf.get_ci(state, "installdir")
            if isinstance(d, str) and d:
                folder = d
        path = os.path.join(lib, "steamapps", "common", folder)
        if _is_game_dir(path):
            return path
    for letter in string.ascii_uppercase:
        for sub in (
            r"SteamLibrary\steamapps\common\ProjectZomboid",
            r"Steam\steamapps\common\ProjectZomboid",
            r"Program Files (x86)\Steam\steamapps\common\ProjectZomboid",
            r"Program Files\Steam\steamapps\common\ProjectZomboid",
        ):
            path = f"{letter}:\\{sub}"
            if _is_game_dir(path):
                return path
    return None


def is_valid_game_dir(path: str) -> bool:
    return _is_game_dir(path)


@dataclass
class WorkshopItem:
    workshop_id: str
    state: str  # "ok", "updating" o "missing"
    path: str | None


def _workshop_root(lib: str) -> str:
    return os.path.join(lib, "steamapps", "workshop", "content", APP_ID)


def workshop_roots(libs: list[str]) -> list[str]:
    return [_workshop_root(lib) for lib in libs]


def workshop_status(libs: list[str], ids: list[str]) -> dict[str, WorkshopItem]:
    """Estado de descarga de cada mod segun appworkshop_108600.acf de cada biblioteca.

    Un mod esta "ok" si esta en WorkshopItemsInstalled, su carpeta existe y su
    manifest instalado coincide con latest_manifest (si Steam lo publica).
    """
    found: dict[str, WorkshopItem] = {}
    for lib in libs:
        acf = os.path.join(lib, "steamapps", "workshop", f"appworkshop_{APP_ID}.acf")
        if not os.path.exists(acf):
            continue
        root = vdf.get_ci(vdf.load(acf), "AppWorkshop")
        if not isinstance(root, dict):
            continue
        installed = vdf.get_ci(root, "WorkshopItemsInstalled")
        details = vdf.get_ci(root, "WorkshopItemDetails")
        installed = installed if isinstance(installed, dict) else {}
        details = details if isinstance(details, dict) else {}
        pending = str(vdf.get_ci(root, "NeedsUpdate") or "0") != "0" or str(vdf.get_ci(root, "NeedsDownload") or "0") != "0"
        for wid in ids:
            if wid in found and found[wid].state == "ok":
                continue
            folder = os.path.join(_workshop_root(lib), wid)
            inst = installed.get(wid)
            if not isinstance(inst, dict) or not os.path.isdir(folder):
                continue
            det = details.get(wid)
            state = "ok"
            if isinstance(det, dict):
                latest = det.get("latest_manifest")
                if isinstance(latest, str) and latest and latest != inst.get("manifest"):
                    state = "updating"
                elif pending and str(det.get("latest_timeupdated") or "") not in ("", str(inst.get("timeupdated") or "")):
                    state = "updating"
            found[wid] = WorkshopItem(wid, state, folder)
    for wid in ids:
        found.setdefault(wid, WorkshopItem(wid, "missing", None))
    return found


def workshop_item_dir(libs: list[str], workshop_id: str) -> str | None:
    for lib in libs:
        p = os.path.join(_workshop_root(lib), workshop_id)
        if os.path.isdir(p):
            return p
    return None


def is_steam_running() -> bool:
    import subprocess

    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq steam.exe", "/NH"],
            capture_output=True, text=True, timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return "steam.exe" in out.lower()


def is_game_running() -> bool:
    import subprocess

    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq ProjectZomboid64.exe", "/NH"],
            capture_output=True, text=True, timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return "projectzomboid64.exe" in out.lower()


def restart_steam(steam_path: str | None) -> bool:
    """Cierra y vuelve a abrir Steam: al arrancar vuelve a consultar el Workshop y descarga lo que falte
    (con Steam abierto puede pasar horas sin enterarse de que un mod se ha actualizado; visto el 01/12/2026)."""
    import subprocess
    import time

    exe = os.path.join(steam_path, "steam.exe") if steam_path else None
    if not exe or not os.path.isfile(exe):
        return False
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen([exe, "-shutdown"], creationflags=flags)
    for _ in range(60):
        time.sleep(1)
        if not is_steam_running():
            break
    subprocess.Popen([exe, "-silent"], creationflags=flags)
    for _ in range(90):
        time.sleep(1)
        if is_steam_running():
            return True
    return False
