"""Decisiones del jugador sobre los jar de los mods de la coleccion. Nada se aprueba solo.

Formato (formatVersion 2) de %USERPROFILE%\\.zombie_buddy\\mod_approvals.json:
{"formatVersion": 2, "mods": [{"id", "workshop_id" (int), "jar_hash" (sha256), "decision"}]}
ZombieBuddy vuelve a preguntar si cambia el hash del jar (mod actualizado).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, replace

from .backup import BackupSession, atomic_write


def approvals_path() -> str:
    return os.path.join(os.path.expanduser("~"), ".zombie_buddy", "mod_approvals.json")


@dataclass(frozen=True)
class JarEntry:
    mod_id: str
    workshop_id: str
    jar_hash: str
    jar_path: str


def _field(text: str, name: str) -> str | None:
    m = re.search(rf"(?im)^\s*{name}\s*=\s*(.+?)\s*$", text)
    return m.group(1) if m else None


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_jars(item_dirs: dict[str, str], exclude_workshop_ids: set[str]) -> list[JarEntry]:
    """item_dirs: workshop_id -> carpeta content/108600/<id>. Devuelve un JarEntry por mod con jar."""
    out: dict[tuple[str, str, str], JarEntry] = {}
    for wid, item in item_dirs.items():
        if wid in exclude_workshop_ids:
            continue
        mods_dir = os.path.join(item, "mods")
        if not os.path.isdir(mods_dir):
            continue
        for mod_name in os.listdir(mods_dir):
            mod_root = os.path.join(mods_dir, mod_name)
            for sub in ("42", "common", ""):
                info = os.path.join(mod_root, sub, "mod.info")
                if not os.path.isfile(info):
                    continue
                with open(info, encoding="utf-8", errors="replace") as f:
                    text = f.read()
                mod_id, jar_rel = _field(text, "id"), _field(text, "javaJarFile")
                if not mod_id or not jar_rel:
                    continue
                jar_rel = jar_rel.replace("/", os.sep)
                for base in (os.path.dirname(info), os.path.join(mod_root, "42"),
                             os.path.join(mod_root, "common"), mod_root):
                    jar = os.path.normpath(os.path.join(base, jar_rel))
                    if os.path.isfile(jar):
                        e = JarEntry(mod_id, wid, _sha256(jar), jar)
                        out[(e.mod_id, e.workshop_id, e.jar_hash)] = e
                        break
    return sorted(out.values(), key=lambda e: (e.workshop_id, e.mod_id))


def prefer_local(jars: list[JarEntry], zomboid_dir: str) -> list[JarEntry]:
    """Una copia en Zomboid/mods o Zomboid/Workshop se carga antes que la de Steam: es la que hay que aprobar."""
    roots = [zomboid_dir]
    workshop = os.path.join(zomboid_dir, "Workshop")
    if os.path.isdir(workshop):
        roots += [os.path.join(workshop, name, "Contents") for name in os.listdir(workshop)]
    local = collect_jars({f"local{i}": root for i, root in enumerate(roots)}, set())
    known = {j.mod_id for j in jars}
    mine = [replace(j, workshop_id="") for j in local if j.mod_id in known]
    over = {j.mod_id for j in mine}
    return [j for j in jars if j.mod_id not in over] + mine


def active_jars(libs: list[str], active: list[str], known: list[JarEntry], zomboid_dir: str) -> list[JarEntry]:
    """Jar de los mods activados que no están en la colección (primera persona y extras del jugador)."""
    wanted = set(active) - {j.mod_id for j in known} - {"ZombieBuddy"}
    if not wanted:
        return []
    dirs = {}
    for lib in libs:
        content = os.path.join(lib, "steamapps", "workshop", "content", "108600")
        if os.path.isdir(content):
            dirs.update({w: os.path.join(content, w) for w in os.listdir(content)})
    local = [replace(j, workshop_id="") for j in collect_jars({"local": zomboid_dir}, set())]
    over = {j.mod_id for j in local}
    found = [j for j in collect_jars(dirs, set()) if j.mod_id not in over] + local
    return [j for j in found if j.mod_id in wanted]


def _load(path: str) -> dict:
    if not os.path.isfile(path):
        return {"formatVersion": 2, "mods": []}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or not isinstance(data.get("mods"), list):
        raise ValueError("mod_approvals.json no tiene el formato esperado (formatVersion 2)")
    return data


def allowlisted(j: JarEntry, allow: dict) -> bool:
    entry = allow.get(j.mod_id)
    return isinstance(entry, dict) and str(entry.get("workshop_id")) == j.workshop_id \
        and j.jar_hash in entry.get("sha256", [])


def decisions(path: str | None = None) -> dict[tuple[str, str], bool]:
    """(mod, sha256) -> permitido o denegado."""
    data = _load(path or approvals_path())
    return {(str(e.get("id")), str(e.get("jar_hash"))): bool(e.get("decision")) for e in data["mods"] if isinstance(e, dict)}


def undecided(jars: list[JarEntry], path: str | None = None) -> list[JarEntry]:
    known = decisions(path)
    return [j for j in jars if (j.mod_id, j.jar_hash) not in known]


def denied(jars: list[JarEntry], path: str | None = None) -> list[JarEntry]:
    known = decisions(path)
    return [j for j in jars if known.get((j.mod_id, j.jar_hash)) is False]


def forget_denied(keep: list[JarEntry], backup: BackupSession, path: str | None = None) -> int:
    """Borra las denegaciones de jar que no estan en keep, para que ZombieBuddy vuelva a preguntar en el juego."""
    path = path or approvals_path()
    data = _load(path)
    ours = {(j.mod_id, j.jar_hash) for j in keep}
    left = [e for e in data["mods"] if not (isinstance(e, dict) and not e.get("decision")
                                            and (str(e.get("id")), str(e.get("jar_hash"))) not in ours)]
    gone = len(data["mods"]) - len(left)
    if gone:
        data["mods"] = left
        backup.save(path)
        atomic_write(path, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return gone


def info(j: JarEntry) -> dict:
    """Datos para que el jugador decida: nombre y autor del mod.info y fecha del jar."""
    name, author = j.mod_id, ""
    folder = os.path.dirname(j.jar_path)
    for _ in range(6):
        candidate = os.path.join(folder, "mod.info")
        if os.path.isfile(candidate):
            with open(candidate, encoding="utf-8", errors="replace") as f:
                text = f.read()
            name, author = _field(text, "name") or name, _field(text, "author") or ""
            break
        folder = os.path.dirname(folder)
    return {"mod_id": j.mod_id, "workshop_id": j.workshop_id, "hash": j.jar_hash, "name": name[:80], "author": author[:60],
            "changed": int(os.path.getmtime(j.jar_path)), "file": os.path.basename(j.jar_path)[:60],
            "url": "https://steamcommunity.com/sharedfiles/filedetails/?id=" + j.workshop_id if j.workshop_id else ""}


def decide(j: JarEntry, allow: bool, backup: BackupSession, path: str | None = None) -> None:
    """Guarda la decision del jugador donde la lee ZombieBuddy."""
    path = path or approvals_path()
    data = _load(path)
    data["mods"] = [e for e in data["mods"] if not (isinstance(e, dict) and str(e.get("id")) == j.mod_id and str(e.get("jar_hash")) == j.jar_hash)]
    entry: dict = {"id": j.mod_id, "jar_hash": j.jar_hash, "decision": bool(allow)}
    if j.workshop_id:
        entry["workshop_id"] = int(j.workshop_id) if j.workshop_id.isdigit() else j.workshop_id
    data["mods"].append(entry)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    backup.save(path)
    atomic_write(path, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
