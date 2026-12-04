"""Recolector comun para todos, su registro y la grabacion JFR."""

from __future__ import annotations

import copy
import os
import re
import shutil

from . import gamejson
from .backup import BackupSession

# Rutas relativas a la carpeta del juego: una ruta con "C:" rompe la sintaxis de -Xlog.
GC_LOG = "swl_gc.log"
JFR = "swl.jfr"
JFR_DIR = "swl_jfr"
ARGS = [
    f"-Xlog:gc*,safepoint:file={GC_LOG}:time,uptime,level,tags:filecount=5,filesize=10m",
    f"-XX:StartFlightRecording=name=sw,settings=default,disk=true,maxsize=20m,dumponexit=true,filename={JFR}",
    f"-XX:FlightRecorderOptions=repository={JFR_DIR}",
]


# El mismo para todos: asi las medidas de distintos jugadores se pueden comparar.
GC = ["-XX:+UseShenandoahGC", "-XX:ShenandoahGCMode=generational"]
_GC_ARG = re.compile(r"^-XX:([+-]Use\w+GC|ShenandoahGCMode=.*|[+-]ZGenerational)$")
WINDOWS_10 = "10.0.17134"


def _set_collector(data: dict) -> None:
    """Solo la seccion de Windows 10/11; las versiones antiguas conservan el suyo."""
    section = (data.get("windows") or {}).get(WINDOWS_10)
    if not isinstance(section, dict):
        return
    section["vmArgs"] = [a for a in gamejson.vm_args(section) if not _GC_ARG.match(a)] + GC
    data["vmArgs"] = [a for a in gamejson.vm_args(data) if not _GC_ARG.match(a)]


def previous(name: str) -> str:
    stem, ext = os.path.splitext(name)
    return f"{stem}_anterior{ext}"


def _rotate(game_dir: str) -> None:
    """Aparta lo de la partida anterior: asi no se pierde al volver a jugar."""
    for name in (JFR, JFR_DIR):
        path = os.path.join(game_dir, name)
        if not os.path.exists(path):
            continue
        old = os.path.join(game_dir, previous(name))
        if os.path.isdir(old):
            shutil.rmtree(old)
        os.replace(path, old)


def apply(game_dir: str, backup: BackupSession) -> bool:
    """Prepara la partida y deja los parametros en ProjectZomboid64.json. True si el JSON cambia."""
    _rotate(game_dir)
    data = gamejson.read(game_dir)
    before = copy.deepcopy(data)
    _set_collector(data)
    data["vmArgs"] = [a for a in gamejson.vm_args(data) if a not in ARGS] + ARGS
    if data == before:
        return False
    gamejson.write(game_dir, data, backup)
    return True


def session_files(game_dir: str) -> dict[str, str]:
    """Ficheros de la ultima partida que los genero: nombre en el zip -> ruta."""
    found: dict[str, str] = {}
    for entry in os.listdir(game_dir):
        if entry.startswith(GC_LOG):
            found[entry] = os.path.join(game_dir, entry)
    for candidate in (JFR, previous(JFR)):
        if os.path.isfile(os.path.join(game_dir, candidate)):
            found[candidate] = os.path.join(game_dir, candidate)
            break
    # Si el juego se mato sin cerrar no hay swl.jfr: quedan los trozos de la grabacion.
    if JFR not in found:
        for root, _dirs, files in os.walk(os.path.join(game_dir, JFR_DIR)):
            for entry in files:
                path = os.path.join(root, entry)
                found[os.path.relpath(path, game_dir).replace(os.sep, "/")] = path
    return found
