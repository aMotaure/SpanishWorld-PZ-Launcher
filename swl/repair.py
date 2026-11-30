"""Reparar instalacion: revisa todo, arregla lo que puede y devuelve un informe."""

from __future__ import annotations

import glob
import os
import re
import shutil
from dataclasses import dataclass
from typing import Callable

from . import account, approvals, collection, modorder, ram, steam, system_info, vdf, zombiebuddy
from .backup import BackupSession


@dataclass
class Item:
    check: str
    status: str  # "ok" | "fixed" | "error"
    detail: str


def steam_launch_options(steam_path: str | None) -> list[str]:
    """Opciones de lanzamiento de PZ de cada usuario de Steam (localconfig.vdf)."""
    out: list[str] = []
    if not steam_path:
        return out
    for cfg in glob.glob(os.path.join(steam_path, "userdata", "*", "config", "localconfig.vdf")):
        try:
            root = vdf.load(cfg)
        except OSError:
            continue
        node: object = root
        for key in ("UserLocalConfigStore", "Software", "Valve", "Steam", "apps", "108600"):
            node = vdf.get_ci(node, key) if isinstance(node, dict) else None
        if isinstance(node, dict):
            lo = vdf.get_ci(node, "LaunchOptions")
            if isinstance(lo, str) and lo.strip():
                out.append(lo.strip())
    return out


def _last_console_problem() -> str | None:
    path = os.path.join(os.path.expanduser("~"), "Zomboid", "console.txt")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as f:
        f.seek(max(0, os.path.getsize(path) - 2_000_000))
        text = f.read()
    if "OutOfMemoryError" in text:
        return "La última partida se quedó sin memoria (OutOfMemoryError)."
    if re.search(r"Java mods are not allowed", text):
        return "El servidor rechazó la conexión por mods Java."
    return None


def run(cfg: dict, xms_gb: int | None, xmx_gb: int | None,
        on_item: Callable[[Item], None] = lambda i: None) -> list[Item]:
    items: list[Item] = []
    bk = BackupSession()

    def add(check: str, status: str, detail: str) -> None:
        it = Item(check, status, detail)
        items.append(it)
        on_item(it)

    steam_path = steam.get_steam_path()
    libs = steam.get_libraries(steam_path)
    game = steam.find_game(libs)
    if not game:
        add("Juego", "error", "No encuentro Project Zomboid. Instálalo desde Steam.")
        return items
    add("Juego", "ok", game)
    if steam.is_game_running():
        add("Juego cerrado", "error", "Cierra Project Zomboid y vuelve a pulsar Reparar.")
        return items

    try:
        ids = collection.items(cfg["collection_id"])
        ws = steam.workshop_status(libs, ids)
        missing = [w for w, s in ws.items() if s.state != "ok"]
        if missing:
            collection.open_in_steam(cfg["collection_id"])
            add("Mods de la colección", "error",
                f"Faltan o se están actualizando {len(missing)} mods. Se ha abierto la colección: pulsa "
                f"'Suscribirse a todo' y espera a que Steam termine.")
        else:
            add("Mods de la colección", "ok", f"{len(ids)} mods descargados y al día.")
    except (OSError, RuntimeError) as e:
        ws, ids = {}, []
        add("Mods de la colección", "error", f"No se pudo consultar Steam: {e}")

    try:
        before = zombiebuddy.status(game, libs, cfg)
        changes = zombiebuddy.install(game, libs, cfg, bk)
        if changes:
            add("ZombieBuddy", "fixed", "; ".join(changes))
        else:
            add("ZombieBuddy", "ok", f"Versión {before.installed_version or '?'} bien instalada.")
    except (OSError, RuntimeError, ValueError) as e:
        add("ZombieBuddy", "error", str(e))

    try:
        plan = ram.recommend(system_info.installed_ram_gb(), cfg)
        cur_xms, cur_xmx, n = ram.current(game)
        want_xms = xms_gb or plan.xms_gb
        want_xmx = xmx_gb or plan.xmx_gb
        valid = n == 2 and cur_xmx is not None and cur_xms is not None and cur_xms <= cur_xmx \
            and cur_xmx <= plan.max_allowed_gb * 1024
        if valid and not (xms_gb or xmx_gb):
            add("Memoria RAM", "ok", f"{cur_xms // 1024}-{cur_xmx // 1024} GB")
        elif ram.apply(game, want_xms, want_xmx, bk):
            add("Memoria RAM", "fixed", f"Ajustada a {want_xms}-{want_xmx} GB.")
        else:
            add("Memoria RAM", "ok", f"{want_xms}-{want_xmx} GB")
    except (OSError, ValueError) as e:
        add("Memoria RAM", "error", str(e))

    opts = steam_launch_options(steam_path)
    bad = [o for o in opts if re.search(r"-Xm[sx]\d", o)]
    if bad:
        add("Opciones de lanzamiento de Steam", "error",
            "Tienes memoria puesta en las opciones de lanzamiento de Steam y pisa la del launcher. "
            "En Steam: Project Zomboid > Propiedades > Opciones de lanzamiento, y borra lo que ponga -Xms o -Xmx.")
    else:
        add("Opciones de lanzamiento de Steam", "ok", "Sin conflictos.")

    if ws:
        dirs = {w: s.path for w, s in ws.items() if s.path}
        jars = approvals.collect_jars(dirs, set(cfg["zombiebuddy"]["workshop_ids"]))
        p = approvals.plan(jars, cfg.get("approved_jars", {}))
        n = approvals.apply(p, bk, flip_denied=True)
        if n:
            add("Aprobaciones de ZombieBuddy", "fixed",
                f"{len(p.to_add)} aprobadas y {len(p.denied)} que habías denegado, corregidas.")
        else:
            add("Aprobaciones de ZombieBuddy", "ok", f"{p.already} mods Java aprobados.")
        if p.unverified:
            add("Mods Java sin verificar", "error",
                f"{len(p.unverified)} mods Java han cambiado y aún no los ha validado el equipo de "
                f"Spanish World ({', '.join(j.mod_id for j in p.unverified[:4])}). No se aprueban solos: "
                "ZombieBuddy te preguntará al abrir el juego. Si dudas, pregunta en Discord antes de aceptar.")

    mods = cfg.get("server_mods") or []
    if mods:
        if modorder.write(mods, bk):
            add("Orden de mods", "fixed", "Mods del servidor puestos en su orden (tus mods extra se conservan).")
        else:
            add("Orden de mods", "ok", "Igual que el servidor.")

    st = account.load_settings()
    srv = cfg["server"]
    user, h = st.get("username"), account.get_pwd_hash(st)
    if user and h:
        if account.game_account_present(srv["host"], int(srv["port"]), user):
            add("Cuenta", "ok", f"Usuario {user} guardado.")
        else:
            account.write_game_account(srv["name"], srv["host"], int(srv["port"]), user, h,
                                       bool(st.get("remember", True)))
            add("Cuenta", "fixed", f"Usuario {user} guardado otra vez en el juego.")
    else:
        add("Cuenta", "error", "Aún no has puesto tu usuario y contraseña en la pestaña Cuenta.")

    free_gb = shutil.disk_usage(game).free / 1024 ** 3
    if free_gb < 5:
        add("Espacio en disco", "error", f"Solo quedan {free_gb:.1f} GB libres en el disco del juego. Libera espacio.")
    else:
        add("Espacio en disco", "ok", f"{free_gb:.0f} GB libres.")

    problem = _last_console_problem()
    if problem:
        add("Última partida", "error", problem + " Si vuelve a pasar, usa 'Archivos para soporte'.")
    return items
