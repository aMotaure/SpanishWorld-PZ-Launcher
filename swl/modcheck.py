"""Analisis de mods: lee mod.info, calcula el orden de carga y busca problemas.

Lo usan el launcher (instalar y Reparar) y tools/orden.py (linea Mods= de AMP).
"""

from __future__ import annotations

import hashlib
import heapq
import os
import re
from dataclasses import dataclass, field

_VERSION_DIR = re.compile(r"^(\d+)(?:\.(\d+))?(?:\.(\d+))?$")
_LUA_FUNC = re.compile(r"(?m)^function\s+([A-Za-z_][\w.:]*)\s*\(")


@dataclass
class ModInfo:
    id: str
    name: str = ""
    folder: str = ""
    workshop_id: str = ""
    require: list[str] = field(default_factory=list)
    after: list[str] = field(default_factory=list)
    before: list[str] = field(default_factory=list)
    incompatible: list[str] = field(default_factory=list)
    version_min: str = ""
    version_max: str = ""
    content_dirs: list[str] = field(default_factory=list)


@dataclass
class Rules:
    chains: list[list[str]] = field(default_factory=list)
    after: list[tuple[str, str]] = field(default_factory=list)

    @staticmethod
    def from_config(cfg: dict) -> "Rules":
        r = cfg.get("order_rules") or {}
        return Rules([list(c) for c in r.get("chains", [])], [(a, b) for a, b in r.get("after", [])])


@dataclass
class Issue:
    kind: str
    mod: str
    detail: str


def _ids(value: str) -> list[str]:
    return [x.strip().lstrip("\\").strip() for x in re.split(r"[,;]", value or "") if x.strip().lstrip("\\").strip()]


def _parse(path: str) -> dict[str, str]:
    kv: dict[str, str] = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if "=" in line:
                k, v = line.split("=", 1)
                kv.setdefault(k.strip().lower(), v.strip())
    return kv


def _version_key(name: str) -> tuple[int, int, int] | None:
    m = _VERSION_DIR.match(name)
    return tuple(int(x or 0) for x in m.groups()) if m else None  # type: ignore[return-value]


def read_mod(folder: str, game_version: tuple[int, int, int] = (42, 99, 99)) -> ModInfo | None:
    """Lee un mod de B42: la carpeta de version mas alta que admite el juego, y si no la raiz."""
    versions: list[tuple[tuple[int, int, int], str]] = []
    try:
        entries = os.listdir(folder)
    except OSError:
        return None
    for e in entries:
        key = _version_key(e)
        if key and key[0] == game_version[0] and key <= game_version and os.path.isfile(os.path.join(folder, e, "mod.info")):
            versions.append((key, e))
    vdir = os.path.join(folder, max(versions)[1]) if versions else folder
    info_path = os.path.join(vdir, "mod.info")
    if not os.path.isfile(info_path):
        info_path = os.path.join(folder, "common", "mod.info")
        if not os.path.isfile(info_path):
            return None
    kv = _parse(info_path)
    mid = kv.get("id", "").lstrip("\\").strip()
    if not mid:
        return None
    content = [vdir] + ([os.path.join(folder, "common")] if os.path.isdir(os.path.join(folder, "common")) else [])
    return ModInfo(
        id=mid, name=kv.get("name", mid), folder=folder,
        require=_ids(kv.get("require", "")),
        after=_ids(kv.get("loadmodafter", "")) + _ids(kv.get("loadafter", "")),
        before=_ids(kv.get("loadmodbefore", "")) + _ids(kv.get("loadbefore", "")),
        incompatible=_ids(kv.get("incompatible", "")),
        version_min=kv.get("versionmin", ""), version_max=kv.get("versionmax", ""),
        content_dirs=content,
    )


def scan(workshop_roots: list[str], local_mod_dirs: list[str] = ()) -> dict[str, ModInfo]:
    """id -> ModInfo. workshop_roots = .../workshop/content/108600; local_mod_dirs = carpetas con mods sueltos.
    Las carpetas locales van primero porque el juego las carga antes que Steam con el mismo id."""
    found: dict[str, ModInfo] = {}

    def add(mod_folder: str, wid: str) -> None:
        mi = read_mod(mod_folder)
        if mi and mi.id not in found:
            mi.workshop_id = wid
            found[mi.id] = mi

    for d in local_mod_dirs:
        if os.path.isdir(d):
            for e in sorted(os.listdir(d)):
                add(os.path.join(d, e), "")
    for root in workshop_roots:
        if not os.path.isdir(root):
            continue
        for wid in sorted(os.listdir(root)):
            mods = os.path.join(root, wid, "mods")
            if os.path.isdir(mods):
                for e in sorted(os.listdir(mods)):
                    add(os.path.join(mods, e), wid)
    return found


def sort(mods: list[str], infos: dict[str, ModInfo], rules: Rules) -> tuple[list[str], list[str]]:
    """Orden estable: mueve lo minimo respecto a `mods` para cumplir require/loadModAfter/loadModBefore
    de cada mod.info y las reglas propias. Devuelve (orden, mods en ciclo sin resolver)."""
    index = {m: i for i, m in enumerate(mods)}
    succ: dict[str, set[str]] = {m: set() for m in mods}

    def edge(first: str, then: str) -> None:
        if first in index and then in index and first != then:
            succ[first].add(then)

    for m in mods:
        mi = infos.get(m)
        if mi:
            for r in mi.require + mi.after:
                edge(r, m)
            for b in mi.before:
                edge(m, b)
    for chain in rules.chains:
        present = [c for c in chain if c in index]
        for a, b in zip(present, present[1:]):
            edge(a, b)
    for a, b in rules.after:
        edge(a, b)

    indeg = {m: 0 for m in mods}
    for m in mods:
        for s in succ[m]:
            indeg[s] += 1
    ready = [(index[m], m) for m in mods if indeg[m] == 0]
    heapq.heapify(ready)
    out: list[str] = []
    while ready:
        _, m = heapq.heappop(ready)
        out.append(m)
        for s in succ[m]:
            indeg[s] -= 1
            if indeg[s] == 0:
                heapq.heappush(ready, (index[s], s))
    cycle = [m for m in mods if m not in set(out)]
    return out + cycle, cycle


def order_problems(mods: list[str], infos: dict[str, ModInfo], rules: Rules) -> list[Issue]:
    """Pares que la lista `mods` incumple tal como esta (para avisar, no para ordenar)."""
    pos = {m: i for i, m in enumerate(mods)}
    issues: list[Issue] = []

    def check(first: str, then: str, why: str) -> None:
        if first in pos and then in pos and pos[first] > pos[then]:
            issues.append(Issue("orden", then, f"{then} carga antes que {first} ({why})"))

    for m in mods:
        mi = infos.get(m)
        if mi:
            for r in mi.require:
                check(r, m, "lo necesita")
            for r in mi.after:
                check(r, m, "loadModAfter")
            for b in mi.before:
                check(m, b, "loadModBefore")
    for chain in rules.chains:
        present = [c for c in chain if c in pos]
        for a, b in zip(present, present[1:]):
            check(a, b, "orden de Spanish World")
    for a, b in rules.after:
        check(a, b, "orden de Spanish World")
    return issues


def problems(mods: list[str], infos: dict[str, ModInfo], game_version: tuple[int, int, int] | None = None) -> list[Issue]:
    """Dependencias que faltan, incompatibles activos a la vez, mods sin descargar y version del juego."""
    active = set(mods)
    issues: list[Issue] = []
    for m in mods:
        mi = infos.get(m)
        if not mi:
            issues.append(Issue("falta", m, f"{m} no está descargado"))
            continue
        for r in mi.require:
            if r not in active:
                where = "descargado pero no activado" if r in infos else "sin descargar"
                issues.append(Issue("dependencia", m, f"{m} necesita {r} ({where})"))
        for x in mi.incompatible:
            if x in active:
                issues.append(Issue("incompatible", m, f"{m} es incompatible con {x}"))
        if game_version and mi.version_max:
            vmax = _version_key(mi.version_max.strip())
            if vmax and game_version > vmax:
                issues.append(Issue("version", m, f"{m} es para el juego hasta {mi.version_max}"))
        if game_version and mi.version_min:
            vmin = _version_key(mi.version_min.strip())
            if vmin and game_version < vmin:
                issues.append(Issue("version", m, f"{m} necesita el juego {mi.version_min} o más nuevo"))
    return issues


def _media_files(mi: ModInfo) -> dict[str, str]:
    out: dict[str, str] = {}
    for base in mi.content_dirs:
        media = os.path.join(base, "media")
        for dp, _, fns in os.walk(media):
            for fn in fns:
                rel = os.path.relpath(os.path.join(dp, fn), base).replace("\\", "/").lower()
                out.setdefault(rel, os.path.join(dp, fn))
    return out


def overlap_summary(files: list[Issue]) -> list[tuple[tuple[str, ...], int, str]]:
    """Agrupa los choques de ficheros por grupo de mods: [(mods, ficheros, el que gana)], de mayor a menor."""
    groups: dict[tuple[str, ...], int] = {}
    for i in files:
        ms = tuple(dict.fromkeys(i.detail.split(": lo traen ", 1)[1].split("; gana ")[0].split(", ")))
        groups[ms] = groups.get(ms, 0) + 1
    return sorted(((ms, n, ms[-1]) for ms, n in groups.items()), key=lambda x: -x[1])


def _all_identical(paths: list[str]) -> bool:
    try:
        sizes = {os.path.getsize(p) for p in paths}
        if len(sizes) > 1:
            return False
        digests = set()
        for p in paths:
            with open(p, "rb") as f:
                digests.add(hashlib.sha256(f.read()).digest())
        return len(digests) == 1
    except OSError:
        return False


def overlaps(mods: list[str], infos: dict[str, ModInfo]) -> tuple[list[Issue], list[Issue]]:
    """(ficheros que traen varios mods: gana el ultimo en cargar, funciones Lua globales repetidas)."""
    owners: dict[str, list[tuple[str, str]]] = {}
    funcs: dict[str, list[str]] = {}
    for m in mods:
        mi = infos.get(m)
        if not mi:
            continue
        for rel, path in _media_files(mi).items():
            if rel.endswith(".info") or rel.endswith("/poster.png") or rel.endswith("/icon.png"):
                continue
            if not rel.startswith("media/lua/shared/translate/"):
                owners.setdefault(rel, []).append((m, path))
            if rel.endswith(".lua"):
                try:
                    with open(path, encoding="utf-8", errors="replace") as f:
                        for fn in set(_LUA_FUNC.findall(f.read())):
                            funcs.setdefault(fn, []).append(m)
                except OSError:
                    pass
    files: list[Issue] = []
    for rel, own in sorted(owners.items()):
        if len({m for m, _ in own}) < 2 or _all_identical([p for _, p in own]):
            continue
        ms = [m for m, _ in own]
        files.append(Issue("fichero", ms[-1], f"{rel}: lo traen {', '.join(ms)}; gana {ms[-1]}"))
    lua = [Issue("lua", ms[-1], f"función {fn}: la definen {', '.join(dict.fromkeys(ms))}")
           for fn, ms in sorted(funcs.items()) if len(set(ms)) > 1]
    return files, lua
