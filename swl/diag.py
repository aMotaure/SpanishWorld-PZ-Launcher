"""Diagnostico del juego: registro del recolector, grabacion JFR y volcado al quedarse sin memoria."""

from __future__ import annotations

import os
import shutil

from . import gamejson
from .backup import BackupSession

# Rutas relativas a la carpeta del juego: una ruta con "C:" rompe la sintaxis de -Xlog.
GC_LOG = "swl_gc.log"
HEAP_DUMP = "swl_heap.hprof"
JFR = "swl.jfr"
JFR_DIR = "swl_jfr"
ARGS = [
    f"-Xlog:gc*,safepoint:file={GC_LOG}:time,uptime,level,tags:filecount=5,filesize=10m",
    "-XX:+HeapDumpOnOutOfMemoryError",
    f"-XX:HeapDumpPath={HEAP_DUMP}",
    f"-XX:StartFlightRecording=name=sw,settings=default,disk=true,maxsize=250m,dumponexit=true,filename={JFR}",
    f"-XX:FlightRecorderOptions=repository={JFR_DIR}",
]


def previous(name: str) -> str:
    stem, ext = os.path.splitext(name)
    return f"{stem}_anterior{ext}"


def _rotate(game_dir: str) -> None:
    """Aparta lo de la partida anterior: Java no pisa un volcado y asi no se pierde al volver a jugar."""
    for name in (HEAP_DUMP, JFR, JFR_DIR):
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
    args = gamejson.vm_args(data)
    new = [a for a in args if a not in ARGS] + ARGS
    if new == args:
        return False
    data["vmArgs"] = new
    gamejson.write(game_dir, data, backup)
    return True


def session_files(game_dir: str) -> dict[str, str]:
    """Ficheros pequenos y grandes de la ultima partida que los genero: nombre en el zip -> ruta."""
    found: dict[str, str] = {}
    for entry in os.listdir(game_dir):
        if entry.startswith(GC_LOG):
            found[entry] = os.path.join(game_dir, entry)
    for name in (HEAP_DUMP, JFR):
        for candidate in (name, previous(name)):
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
