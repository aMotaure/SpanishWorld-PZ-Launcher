"""Instalar ZombieBuddy igual que su instalador oficial (v4.4, modo "Both").

El oficial copia zbNative.dll y ZombieBuddy.jar desde la suscripcion del
Workshop (estable y, si no, beta) a la carpeta del juego, y anade el agente a
ProjectZomboid64.json (al principio de vmArgs) y a ProjectZomboid64.bat
(delante del valor de SET _JAVA_OPTIONS=, o una linea nueva arriba).
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import zipfile
from dataclasses import dataclass, field

from . import gamejson, steam
from .backup import BackupSession, atomic_write

BAT_NAME = "ProjectZomboid64.bat"
_JAVA_OPTS = "SET _JAVA_OPTIONS="


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_arg(value: str, arg: str) -> bool:
    return value == arg or value.startswith(arg + "=")


def source_dir(libs: list[str], workshop_ids: list[str]) -> tuple[str, str] | None:
    """(workshop_id, carpeta libs) de la primera copia suscrita que tenga los ficheros."""
    for wid in workshop_ids:
        item = steam.workshop_item_dir(libs, wid)
        if not item:
            continue
        libs_dir = os.path.join(item, "mods", "ZombieBuddy", "libs")
        if os.path.isdir(libs_dir):
            return wid, libs_dir
    return None


def jar_version(jar_path: str) -> str | None:
    """Implementation-Version del MANIFEST del jar (el mod.info no trae version)."""
    try:
        with zipfile.ZipFile(jar_path) as z:
            text = z.read("META-INF/MANIFEST.MF").decode("utf-8", errors="replace")
    except (OSError, KeyError, zipfile.BadZipFile):
        return None
    m = re.search(r"(?m)^Implementation-Version:\s*(\S+)", text)
    return m.group(1) if m else None


@dataclass
class ZBStatus:
    source_workshop_id: str | None = None
    source_version: str | None = None
    installed_version: str | None = None
    files_ok: dict[str, bool] = field(default_factory=dict)
    json_patched: bool = False
    bat_patched: bool | None = None  # None = no hay .bat

    @property
    def installed(self) -> bool:
        return bool(self.files_ok) and all(self.files_ok.values()) and self.json_patched


def _bat_options(text: str) -> str | None:
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        stripped = line.lstrip(" \t")
        if stripped.upper().startswith(_JAVA_OPTS):
            return stripped[len(_JAVA_OPTS):].strip()
    return None


def status(game_dir: str, libs: list[str], cfg: dict) -> ZBStatus:
    zb = cfg["zombiebuddy"]
    arg: str = zb["launch_arg"]
    st = ZBStatus()
    src = source_dir(libs, zb["workshop_ids"])
    if src:
        st.source_workshop_id = src[0]
        st.source_version = jar_version(os.path.join(src[1], "ZombieBuddy.jar"))
    st.installed_version = jar_version(os.path.join(game_dir, "ZombieBuddy.jar"))
    for name in zb["files"]:
        dst = os.path.join(game_dir, name)
        if not os.path.isfile(dst):
            st.files_ok[name] = False
        elif src and os.path.isfile(os.path.join(src[1], name)):
            st.files_ok[name] = _sha256(dst) == _sha256(os.path.join(src[1], name))
        else:
            st.files_ok[name] = True
    try:
        st.json_patched = any(_is_arg(a, arg) for a in gamejson.vm_args(gamejson.read(game_dir)))
    except (OSError, ValueError):
        st.json_patched = False
    bat = os.path.join(game_dir, BAT_NAME)
    if os.path.isfile(bat):
        with open(bat, encoding="utf-8", errors="replace") as f:
            opts = _bat_options(f.read())
        st.bat_patched = opts is not None and any(_is_arg(x, arg) for x in opts.split())
    return st


def patch_bat_text(text: str, arg: str) -> tuple[str, bool]:
    newline = "\r\n" if "\r\n" in text else ("\r" if "\r" in text else "\n")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for i, line in enumerate(lines):
        stripped = line.lstrip(" \t")
        if not stripped.upper().startswith(_JAVA_OPTS):
            continue
        indent = line[: len(line) - len(stripped)]
        value = stripped[len(_JAVA_OPTS):].strip()
        if any(_is_arg(x, arg) for x in value.split()):
            return text, False
        lines[i] = indent + _JAVA_OPTS + (arg + " " + value if value else arg)
        return newline.join(lines), True
    return newline.join([_JAVA_OPTS + arg] + lines), True


def install(game_dir: str, libs: list[str], cfg: dict, backup: BackupSession) -> list[str]:
    """Instala o actualiza. Devuelve la lista de cambios hechos (vacia si ya estaba bien)."""
    zb = cfg["zombiebuddy"]
    arg: str = zb["launch_arg"]
    src = source_dir(libs, zb["workshop_ids"])
    if not src:
        raise RuntimeError(
            "No se encuentra ZombieBuddy en el Workshop. Suscribete a la coleccion y espera a que Steam lo descargue."
        )
    changes: list[str] = []
    for name in zb["files"]:
        s = os.path.join(src[1], name)
        d = os.path.join(game_dir, name)
        if not os.path.isfile(s):
            raise RuntimeError(f"La copia del Workshop no trae {name}")
        if os.path.isfile(d) and _sha256(s) == _sha256(d):
            continue
        backup.save(d)
        shutil.copy2(s, d)
        changes.append(f"copiado {name}")

    data = gamejson.read(game_dir)
    args = gamejson.vm_args(data)
    if not any(_is_arg(a, arg) for a in args):
        data["vmArgs"] = [arg] + args
        gamejson.write(game_dir, data, backup)
        changes.append(f"anadido {arg} a {gamejson.JSON_NAME}")

    bat = os.path.join(game_dir, BAT_NAME)
    if os.path.isfile(bat):
        with open(bat, "rb") as f:
            raw = f.read()
        text = raw.decode("utf-8", errors="surrogateescape")
        new_text, changed = patch_bat_text(text, arg)
        if changed:
            backup.save(bat)
            atomic_write(bat, new_text.encode("utf-8", errors="surrogateescape"))
            changes.append(f"anadido {arg} a {BAT_NAME}")
    return changes
