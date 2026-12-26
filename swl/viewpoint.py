"""Primera persona: mods de Viewpoint que solo necesita el jugador (nada de esto va en el servidor)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import subprocess
import urllib.request
import zipfile

from . import modorder, steam
from .backup import BackupSession

COLLECTION_ID = "3827719916"
ZOMBIEBUDDY = "ZombieBuddy"


@dataclass(frozen=True)
class Mod:
    mod_id: str
    workshop_id: str
    name: str
    mb: float
    recommended: bool = False
    partial: bool = False  # algunas funciones compartidas necesitan el servidor
    requires: tuple[str, ...] = ("Viewpoint",)


CATALOG: tuple[Mod, ...] = (
    Mod("Viewpoint", "3809306528", "Project Viewpoint", 36, True, requires=()),
    Mod("PZVoxelStudioViewpoint", "3810302175", "Modelos 3D (6282)", 288, True),
    Mod("DGVWindows3D", "3820833348", "Ventanas 3D", 86, True),
    Mod("DGVCurtains", "3818873810", "Cortinas y persianas 3D", 17, True),
    Mod("CeilingLights", "3823979843", "Luces de techo", 14, True),
    Mod("Railings3D", "3825682908", "Barandillas 3D", 21, True),
    Mod("ViewpointRightClick", "3819018807", "Arreglo del clic derecho", 1, True),
    Mod("ViewpointGpuMemoryFix", "3828842183", "Arreglo de memoria gráfica", 1, True),
    Mod("ProjectViewpointQOL", "3811256204", "Mejoras de uso (QOL)", 2, True),
    Mod("vpfix", "3842155294", "Arreglo de texturas", 1, True),
    Mod("ProjectViewpointKI5VehiclePartsFix", "3815019204", "Arreglo de piezas de coches KI5", 1, True),
    Mod("SWViewpointModTiles", "3835687117", "Muebles de mods en 3D (Spanish World)", 1, True),
    Mod("BasileDoors3D_v42.22", "3840033079", "Puertas y garajes 3D", 66),
    Mod("ViewpointFences", "3813723091", "Vallas y portones 3D", 172, requires=("Viewpoint", "PZVoxelStudioViewpoint")),
    Mod("ViewpointRoofs", "3817294484", "Tejados (en pruebas)", 85),
    Mod("ViewpointThickerWalls", "3846255100", "Paredes gruesas", 1),
    Mod("ViewpointZones", "3846396703", "Zonas 3D", 1),
    Mod("ViewpointLivingProps", "3840916373", "Objetos con vida", 78),
    Mod("RoadHeadlightsLocal", "3825697513", "Luces de carretera", 1),
    Mod("VisceralViewpoint", "3845984307", "Gore", 1),
    Mod("ViewpointClassicCamera", "3812702301", "Cámara clásica", 54),
    Mod("ProjectViewpointQOLControllerSupport", "3811256204", "Soporte de mando", 2),
    Mod("ViewpointAdvancedMovement", "3812702301", "Movimiento avanzado", 54, partial=True),
    Mod("ViewpointInteriors", "3826550325", "Interiores de vehículos", 97, partial=True),
    Mod("ImmersiveDriving", "3817413313", "Conducción inmersiva", 1, partial=True),
    Mod("ProjectViewpointADS", "3812612054", "Retroceso y apuntado", 1, partial=True),
    Mod("ViewpointTrueBallistics", "3812864848", "Balística real", 1, partial=True),
    Mod("ViewpointLineOfSight", "3838190691", "Línea de visión", 1, requires=("Viewpoint", "ViewpointTrueBallistics")),
    Mod("ViewpointAdvancedThrowables", "3813194971", "Lanzables avanzados", 1, partial=True),
    Mod("ShelfContents3D", "3828905319", "Contenido de estanterías", 1, partial=True),
)

_BY_ID = {m.mod_id: m for m in CATALOG}


def resolve(selected: list[str]) -> list[str]:
    """Ids elegidos más sus dependencias, en orden de carga (cada dependencia antes que quien la usa)."""
    out: list[str] = []

    def add(mod_id: str) -> None:
        mod = _BY_ID.get(mod_id)
        if mod is None or mod_id in out:
            return
        for dep in mod.requires:
            add(dep)
        out.append(mod_id)

    for mod in CATALOG:
        if mod.mod_id in selected:
            add(mod.mod_id)
    return out


def local_mod_ids(local_root: str | None = None) -> set[str]:
    root = Path(local_root or Path.home() / "Zomboid" / "mods")
    found: set[str] = set()
    if not root.is_dir():
        return found
    for info in root.glob("*/mod.info"):
        try:
            found.update(re.findall(r"(?m)^id=(.+?)\s*$", info.read_text(encoding="utf-8", errors="replace")))
        except OSError:
            continue
    return found


def missing(libs: list[str], mod_ids: list[str], local_root: str | None = None) -> list[str]:
    """Ids del Workshop elegidos que Steam aún no ha descargado."""
    wids = list(dict.fromkeys(_BY_ID[m].workshop_id for m in mod_ids))
    status = steam.workshop_status(libs, wids)
    local = local_mod_ids(local_root)
    return [w for w in wids if status[w].path is None and
            any(_BY_ID[m].workshop_id == w and m not in local for m in mod_ids)]


def state(libs: list[str], path: str | None = None, local_root: str | None = None, data_dir: str | None = None) -> list[dict]:
    active = set(modorder.read_current(path))
    local = local_mod_ids(local_root)
    ours = local_workshop(data_dir, local_root) if data_dir else {}
    status = steam.workshop_status(libs, list(dict.fromkeys(m.workshop_id for m in CATALOG)))
    return [{"id": m.mod_id, "workshop_id": m.workshop_id, "name": m.name, "mb": m.mb,
             "recommended": m.recommended, "partial": m.partial, "requires": list(m.requires),
             "downloaded": status[m.workshop_id].path is not None or m.mod_id in local, "active": m.mod_id in active,
             "removable": m.workshop_id in ours and status[m.workshop_id].path is None}
            for m in CATALOG]


def downloaded_mod_folders(install_dir: str, workshop_ids: list[str]) -> dict[str, list[str]]:
    root = Path(install_dir) / "steamapps" / "workshop" / "content" / "108600"
    found: dict[str, list[str]] = {}
    for workshop_id in dict.fromkeys(workshop_ids):
        folders = [str(p.parent) for p in (root / workshop_id / "mods").glob("*/mod.info")]
        if folders:
            found[workshop_id] = folders
    return found


def ensure_steamcmd(data_dir: str) -> str:
    folder = Path(data_dir) / "steamcmd"
    executable = folder / "steamcmd.exe"
    if executable.is_file():
        return str(executable)
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / "steamcmd.zip"
    try:
        urllib.request.urlretrieve("https://steamcdn-a.akamaihd.net/client/installer/steamcmd.zip", archive)
        with zipfile.ZipFile(archive) as packed:
            packed.extractall(folder)
    except (OSError, urllib.error.URLError, zipfile.BadZipFile) as exc:
        raise RuntimeError("steamcmd_download") from exc
    if not executable.is_file():
        raise RuntimeError("steamcmd_download")
    return str(executable)


def download(executable: str, install_dir: str, workshop_ids: list[str], progress) -> None:  # type: ignore[no-untyped-def]
    ids = list(dict.fromkeys(workshop_ids))
    args = [executable, "+force_install_dir", install_dir, "+login", "anonymous"]
    for workshop_id in ids:
        args.extend(["+workshop_download_item", "108600", workshop_id])
    args.append("+quit")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                               encoding="utf-8", errors="replace", creationflags=flags)
    done: set[str] = set()
    assert process.stdout is not None
    for line in process.stdout:
        match = re.search(r"Success\. Downloaded item (\d+)", line)
        if match and match.group(1) not in done:
            done.add(match.group(1))
            progress(len(done), len(ids))
    if process.wait() != 0:
        raise RuntimeError("steamcmd_failed")


def install_local(download_root: str, workshop_ids: list[str], local_root: str | None = None) -> dict[str, list[str]]:
    """Copia lo descargado a Zomboid/mods y devuelve {workshop_id: [carpetas copiadas]}."""
    target = Path(local_root or Path.home() / "Zomboid" / "mods")
    target.mkdir(parents=True, exist_ok=True)
    folders = downloaded_mod_folders(download_root, workshop_ids)
    if any(workshop_id not in folders for workshop_id in workshop_ids):
        raise RuntimeError("steamcmd_missing")
    done: dict[str, list[str]] = {}
    for workshop_id, source_dirs in folders.items():
        for source in source_dirs:
            name = Path(source).name
            shutil.copytree(source, target / name, dirs_exist_ok=True)
            done.setdefault(workshop_id, []).append(name)
    return done


def _manifest(data_dir: str) -> Path:
    return Path(data_dir) / "local_workshop.json"


def remember_local(data_dir: str, done: dict[str, list[str]]) -> None:
    import json
    known = local_workshop(data_dir, check=False)
    known.update(done)
    _manifest(data_dir).write_text(json.dumps(known), encoding="utf-8")


def local_workshop(data_dir: str, local_root: str | None = None, check: bool = True) -> dict[str, list[str]]:
    """Mods del Workshop que el launcher instaló en Zomboid/mods; con check, solo los que siguen en disco."""
    import json
    try:
        known = json.loads(_manifest(data_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(known, dict):
        return {}
    if not check:
        return known
    root = Path(local_root or Path.home() / "Zomboid" / "mods")
    return {w: f for w, f in known.items()
            if isinstance(f, list) and f and all((root / n / "mod.info").is_file() for n in f)}


def only_needed(jars: list, server: set[str], active: list[str]) -> list:
    """Los mods de primera persona que no pide el servidor solo se preguntan a quien los tiene activados."""
    skip = set(_BY_ID) - server - set(active)
    return [j for j in jars if j.mod_id not in skip]


def write(mod_ids: list[str], backup: BackupSession, path: str | None = None) -> None:
    """Deja en default.txt exactamente estos mods del catálogo; el resto de la lista no se toca."""
    current = modorder.read_current(path)
    keep = [m for m in current if m not in _BY_ID]
    if mod_ids and ZOMBIEBUDDY not in keep:
        keep.insert(0, ZOMBIEBUDDY)
    drop = [m for m in current if m in _BY_ID]
    if keep + mod_ids != current:
        modorder.write(keep + mod_ids, backup, path, drop=drop)



def remove_local(data_dir: str, workshop_id: str, local_root: str | None = None) -> list[str]:
    """Borra de Zomboid/mods lo que instaló el launcher para este workshop_id; devuelve los mod ids del catálogo afectados."""
    import json
    known = local_workshop(data_dir, check=False)
    root = Path(local_root or Path.home() / "Zomboid" / "mods")
    for name in known.get(workshop_id, []):
        target = root / name
        if target.is_dir() and (target / "mod.info").is_file():
            shutil.rmtree(target, ignore_errors=True)
    known.pop(workshop_id, None)
    _manifest(data_dir).write_text(json.dumps(known), encoding="utf-8")
    return [m.mod_id for m in CATALOG if m.workshop_id == workshop_id]
