"""Archivos para soporte: copia los logs del ultimo cierre a una carpeta del launcher."""

from __future__ import annotations

import datetime
import glob
import os
import shutil
import zipfile

from . import diag


HS_ERR_WINDOW_S = 30 * 60


def support_root() -> str:
    # Fuera de Documentos: OneDrive y el acceso controlado a carpetas de Defender dan WinError 2 alli.
    return os.path.join(os.path.expanduser("~"), "SpanishWorld Launcher", "Soporte")


def _newest(paths: list[str]) -> str | None:
    paths = [p for p in paths if os.path.isfile(p)]
    return max(paths, key=os.path.getmtime) if paths else None


def last_crash(game_dir: str | None, seen: float = 0.0, max_age_s: float = 3 * 86400) -> float | None:
    """Fecha del hs_err_pid mas reciente (cierre de golpe del juego) si es posterior a `seen` y de los ultimos dias."""
    import time

    zomboid = os.path.join(os.path.expanduser("~"), "Zomboid")
    dirs = [zomboid] + ([game_dir] if game_dir else [])
    hs = _newest([p for d in dirs for p in glob.glob(os.path.join(d, "hs_err_pid*.log"))])
    if not hs:
        return None
    t = os.path.getmtime(hs)
    return t if t > seen and time.time() - t < max_age_s else None


def candidate_files(game_dir: str | None) -> dict[str, str]:
    """nombre en el paquete -> ruta real. Solo lo que existe."""
    zomboid = os.path.join(os.path.expanduser("~"), "Zomboid")
    found: dict[str, str] = {}
    console = os.path.join(zomboid, "console.txt")
    if os.path.isfile(console):
        found["console.txt"] = console
    debug = _newest(glob.glob(os.path.join(zomboid, "Logs", "*DebugLog*.txt"))
                    + glob.glob(os.path.join(zomboid, "Logs", "*", "*DebugLog*.txt")))
    if debug:
        found[os.path.basename(debug)] = debug
    hs_dirs = [zomboid] + ([game_dir] if game_dir else [])
    hs = _newest([p for d in hs_dirs for p in glob.glob(os.path.join(d, "hs_err_pid*.log"))])
    last_session = max((os.path.getmtime(p) for p in found.values()), default=None)
    # Solo el informe de caida de la ultima partida: uno de dias atras confunde al revisar.
    if hs and (last_session is None or abs(os.path.getmtime(hs) - last_session) <= HS_ERR_WINDOW_S):
        found[os.path.basename(hs)] = hs
    if game_dir:
        js = os.path.join(game_dir, "ProjectZomboid64.json")
        if os.path.isfile(js):
            found["ProjectZomboid64.json"] = js
    options = os.path.join(zomboid, "options.ini")
    if os.path.isfile(options):
        found["options.ini"] = options
    default_txt = os.path.join(zomboid, "mods", "default.txt")
    if os.path.isfile(default_txt):
        found["default.txt"] = default_txt
    return found


def build_package(game_dir: str | None, report_text: str = "") -> tuple[str, list[str]]:
    """Crea Soporte/<fecha>/ con las copias y un .zip al lado. Devuelve (carpeta, ficheros)."""
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    folder = os.path.join(support_root(), stamp)
    os.makedirs(folder, exist_ok=True)
    copied: list[str] = []
    skipped: list[str] = []
    dated: list[str] = []
    for name, src in candidate_files(game_dir).items():
        try:
            shutil.copy2(src, os.path.join(folder, name))
            copied.append(name)
            dated.append(f"{name}: {datetime.datetime.fromtimestamp(os.path.getmtime(src)):%d/%m/%Y %H:%M}")
        except OSError as exc:
            skipped.append(f"{name}: {exc}")
    header = [f"Paquete creado: {datetime.datetime.now():%d/%m/%Y %H:%M}", "Ficheros (última modificación):"] + dated
    if skipped:
        header += ["", "No se pudieron copiar:"] + skipped
    # Registro de memoria, JFR y volcado van del juego al zip directamente: pueden pesar varios GB.
    big = diag.session_files(game_dir) if game_dir and os.path.isdir(game_dir) else {}
    for name, src in big.items():
        header.append(f"{name}: {datetime.datetime.fromtimestamp(os.path.getmtime(src)):%d/%m/%Y %H:%M}")
    report_text = "\n".join(header) + ("\n\n" + report_text if report_text else "")
    if report_text:
        with open(os.path.join(folder, "informe_launcher.txt"), "w", encoding="utf-8") as f:
            f.write(report_text)
        copied.append("informe_launcher.txt")
    with zipfile.ZipFile(folder + ".zip", "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for name in copied:
            z.write(os.path.join(folder, name), name)
        for name, src in big.items():
            try:
                z.write(src, name)
                copied.append(name)
            except OSError:
                skipped.append(name)
    return folder, copied
