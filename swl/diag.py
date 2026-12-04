"""Diagnostico de memoria del juego: registro del recolector y volcado al quedarse sin memoria."""

from __future__ import annotations

import os
import shutil
import time

from . import gamejson
from .backup import BackupSession

# Rutas relativas a la carpeta del juego: una ruta con "C:" rompe la sintaxis de -Xlog.
GC_LOG = "swl_gc.log"
HEAP_DUMP = "swl_heap.hprof"
GC_ARG = f"-Xlog:gc*,safepoint:file={GC_LOG}:time,uptime,level,tags:filecount=5,filesize=10m"
DUMP_ARGS = ["-XX:+HeapDumpOnOutOfMemoryError", f"-XX:HeapDumpPath={HEAP_DUMP}"]
DUMP_MIN_FREE_GB = 25
DUMP_KEEP_S = 14 * 24 * 3600


def apply(game_dir: str, backup: BackupSession) -> bool:
    """Deja los parametros en ProjectZomboid64.json. True si cambia."""
    dump = os.path.join(game_dir, HEAP_DUMP)
    # Java no pisa un volcado existente: el viejo se quita para que quepa el de la proxima caida.
    if os.path.isfile(dump) and time.time() - os.path.getmtime(dump) > DUMP_KEEP_S:
        os.remove(dump)
    wanted = [GC_ARG]
    if shutil.disk_usage(game_dir).free >= DUMP_MIN_FREE_GB * 1024 ** 3:
        wanted += DUMP_ARGS
    data = gamejson.read(game_dir)
    args = gamejson.vm_args(data)
    ours = {GC_ARG, *DUMP_ARGS}
    new = [a for a in args if a not in ours] + wanted
    if new == args:
        return False
    data["vmArgs"] = new
    gamejson.write(game_dir, data, backup)
    return True
