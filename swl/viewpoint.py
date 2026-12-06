"""Primera persona: mods de Viewpoint que solo necesita el jugador (nada de esto va en el servidor)."""

from __future__ import annotations

from dataclasses import dataclass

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


def missing(libs: list[str], mod_ids: list[str]) -> list[str]:
    """Ids del Workshop elegidos que Steam aún no ha descargado."""
    wids = list(dict.fromkeys(_BY_ID[m].workshop_id for m in mod_ids))
    status = steam.workshop_status(libs, wids)
    return [w for w in wids if status[w].path is None]


def state(libs: list[str], path: str | None = None) -> list[dict]:
    active = set(modorder.read_current(path))
    status = steam.workshop_status(libs, list(dict.fromkeys(m.workshop_id for m in CATALOG)))
    return [{"id": m.mod_id, "workshop_id": m.workshop_id, "name": m.name, "mb": m.mb,
             "recommended": m.recommended, "partial": m.partial, "requires": list(m.requires),
             "downloaded": status[m.workshop_id].path is not None, "active": m.mod_id in active}
            for m in CATALOG]


def write(mod_ids: list[str], backup: BackupSession, path: str | None = None) -> None:
    """Deja en default.txt exactamente estos mods del catálogo; el resto de la lista no se toca."""
    current = modorder.read_current(path)
    keep = [m for m in current if m not in _BY_ID]
    if mod_ids and ZOMBIEBUDDY not in keep:
        keep.insert(0, ZOMBIEBUDDY)
    drop = [m for m in current if m in _BY_ID]
    if keep + mod_ids != current:
        modorder.write(keep + mod_ids, backup, path, drop=drop)
