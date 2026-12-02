"""Preaprobar en ZombieBuddy los jar de los mods de la coleccion.

Formato (formatVersion 2) de %USERPROFILE%\\.zombie_buddy\\mod_approvals.json:
{"formatVersion": 2, "mods": [{"id", "workshop_id" (int), "jar_hash" (sha256), "decision"}]}
ZombieBuddy vuelve a preguntar si cambia el hash del jar (mod actualizado).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass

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


def _load(path: str) -> dict:
    if not os.path.isfile(path):
        return {"formatVersion": 2, "mods": []}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or not isinstance(data.get("mods"), list):
        raise ValueError("mod_approvals.json no tiene el formato esperado (formatVersion 2)")
    return data


@dataclass
class ApprovalPlan:
    to_add: list[JarEntry]
    denied: list[JarEntry]  # el jugador los denego antes
    already: int
    unverified: list[JarEntry]  # su hash no esta en la lista blanca firmada: ZombieBuddy preguntara


def allowlisted(j: JarEntry, allow: dict) -> bool:
    entry = allow.get(j.mod_id)
    return isinstance(entry, dict) and str(entry.get("workshop_id")) == j.workshop_id \
        and j.jar_hash in entry.get("sha256", [])


def plan(jars: list[JarEntry], allow: dict, path: str | None = None) -> ApprovalPlan:
    """Solo se preaprueban jar cuyo (mod, workshop, sha256) esta en la lista blanca FIRMADA."""
    data = _load(path or approvals_path())
    known: dict[tuple[str, str], bool] = {}
    for e in data["mods"]:
        if isinstance(e, dict):
            known[(str(e.get("id")), str(e.get("jar_hash")))] = bool(e.get("decision"))
    add, denied, already, unverified = [], [], 0, []
    for j in jars:
        d = known.get((j.mod_id, j.jar_hash))
        if d is True:
            already += 1
            continue
        if not allowlisted(j, allow):
            unverified.append(j)
            continue
        if d is None:
            add.append(j)
        else:
            denied.append(j)
    return ApprovalPlan(add, denied, already, unverified)


def undecided(p: ApprovalPlan, path: str | None = None) -> list[JarEntry]:
    """Jar sin verificar sobre los que el jugador aun no ha decidido."""
    data = _load(path or approvals_path())
    decided = {(str(e.get("id")), str(e.get("jar_hash"))) for e in data["mods"] if isinstance(e, dict)}
    return [j for j in p.unverified if (j.mod_id, j.jar_hash) not in decided]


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
            "url": "https://steamcommunity.com/sharedfiles/filedetails/?id=" + j.workshop_id}


def decide(j: JarEntry, allow: bool, backup: BackupSession, path: str | None = None) -> None:
    """Guarda la decision del jugador donde la lee ZombieBuddy."""
    path = path or approvals_path()
    data = _load(path)
    data["mods"] = [e for e in data["mods"] if not (isinstance(e, dict) and str(e.get("id")) == j.mod_id and str(e.get("jar_hash")) == j.jar_hash)]
    data["mods"].append({"id": j.mod_id, "workshop_id": int(j.workshop_id) if j.workshop_id.isdigit() else j.workshop_id,
                         "jar_hash": j.jar_hash, "decision": bool(allow)})
    os.makedirs(os.path.dirname(path), exist_ok=True)
    backup.save(path)
    atomic_write(path, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def apply(p: ApprovalPlan, backup: BackupSession, flip_denied: bool, path: str | None = None) -> int:
    """Escribe las entradas que faltan (y cambia las denegadas si flip_denied). Devuelve cuantas toca."""
    path = path or approvals_path()
    if not p.to_add and not (flip_denied and p.denied):
        return 0
    data = _load(path)
    touched = 0
    if flip_denied and p.denied:
        bad = {(j.mod_id, j.jar_hash) for j in p.denied}
        for e in data["mods"]:
            if isinstance(e, dict) and (str(e.get("id")), str(e.get("jar_hash"))) in bad:
                e["decision"] = True
                touched += 1
    for j in p.to_add:
        data["mods"].append({
            "id": j.mod_id,
            "workshop_id": int(j.workshop_id) if j.workshop_id.isdigit() else j.workshop_id,
            "jar_hash": j.jar_hash,
            "decision": True,
        })
        touched += 1
    os.makedirs(os.path.dirname(path), exist_ok=True)
    backup.save(path)
    atomic_write(path, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return touched
