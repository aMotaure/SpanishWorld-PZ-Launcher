"""Flujo de instalacion en el orden logico (cada paso depende del anterior).

1 comprobaciones -> 2 coleccion (suscribirse y esperar) -> 3 ZombieBuddy (copiar del
Workshop + parchear) -> 4 RAM (despues de ZB para no pisar su -agentlib) ->
5 aprobaciones ZB (necesitan los jar bajados) -> 6 default.txt -> 7 cuenta -> 8 verificacion.
Si un paso falla se restauran todas las copias de seguridad de la ejecucion.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable

from . import approvals, collection, modorder, ram, steam, zombiebuddy
from .backup import BackupSession

STEPS: list[tuple[str, str]] = [
    ("checks", "Comprobaciones previas"),
    ("collection", "Mods de la colección"),
    ("zombiebuddy", "ZombieBuddy"),
    ("ram", "Memoria RAM"),
    ("approvals", "Aprobaciones de ZombieBuddy"),
    ("modorder", "Orden de mods"),
    ("account", "Cuenta del servidor"),
    ("verify", "Verificacion final"),
]


@dataclass
class Options:
    xms_gb: int
    xmx_gb: int
    game_dir: str | None = None
    open_collection: bool = True
    wait_timeout_s: int = 3 * 3600


@dataclass
class Context:
    cfg: dict
    opts: Options
    progress: Callable[[str, str, str], None]  # (paso, estado, detalle)
    cancelled: Callable[[], bool] = lambda: False
    confirmed_subscribed: Callable[[], bool] = lambda: False
    mods_progress: Callable[[int, int, list[str]], None] = lambda done, total, missing: None
    libs: list[str] = field(default_factory=list)
    game: str | None = None
    ids: list[str] = field(default_factory=list)
    log: list[str] = field(default_factory=list)


class StepError(RuntimeError):
    pass


def _checks(ctx: Context) -> None:
    ctx.libs = steam.get_libraries(steam.get_steam_path())
    ctx.game = ctx.opts.game_dir or steam.find_game(ctx.libs)
    if not ctx.game or not steam.is_valid_game_dir(ctx.game):
        raise StepError("No encuentro Project Zomboid. Instálalo desde Steam o elige su carpeta.")
    if steam.is_game_running():
        raise StepError("Cierra Project Zomboid antes de continuar.")
    if not steam.is_steam_running():
        raise StepError("Abre Steam e inicia sesión antes de continuar.")
    ctx.log.append(f"juego: {ctx.game}")


def _collection(ctx: Context) -> None:
    ctx.ids = collection.items(ctx.cfg["collection_id"])
    status = steam.workshop_status(ctx.libs, ctx.ids)
    if all(s.state == "ok" for s in status.values()):
        ctx.log.append(f"coleccion: {len(ctx.ids)} mods ya al día")
        return
    if ctx.opts.open_collection:
        collection.open_in_steam(ctx.cfg["collection_id"])
    start = time.monotonic()
    while True:
        status = steam.workshop_status(ctx.libs, ctx.ids)
        missing = [w for w, s in status.items() if s.state != "ok"]
        ctx.mods_progress(len(ctx.ids) - len(missing), len(ctx.ids), missing)
        if not missing:
            ctx.log.append(f"coleccion: {len(ctx.ids)} mods descargados")
            return
        if ctx.cancelled():
            raise StepError("Instalación cancelada.")
        if ctx.confirmed_subscribed() and not any(
                w in missing for w in ctx.cfg["zombiebuddy"]["workshop_ids"][:1]):
            ctx.log.append(f"coleccion: el jugador sigue con {len(missing)} mods pendientes")
            return
        if time.monotonic() - start > ctx.opts.wait_timeout_s:
            raise StepError(f"Steam no ha terminado de descargar {len(missing)} mods.")
        time.sleep(5)


def _zombiebuddy(ctx: Context, bk: BackupSession) -> None:
    assert ctx.game
    changes = zombiebuddy.install(ctx.game, ctx.libs, ctx.cfg, bk)
    ctx.log.append("zombiebuddy: " + (", ".join(changes) if changes else "ya estaba bien"))


def _ram(ctx: Context, bk: BackupSession) -> None:
    assert ctx.game
    changed = ram.apply(ctx.game, ctx.opts.xms_gb, ctx.opts.xmx_gb, bk)
    ctx.log.append(f"ram: {ctx.opts.xms_gb}-{ctx.opts.xmx_gb} GB" + ("" if changed else " (ya estaba)"))


def _approvals(ctx: Context, bk: BackupSession) -> None:
    status = steam.workshop_status(ctx.libs, ctx.ids)
    dirs = {w: s.path for w, s in status.items() if s.path}
    jars = approvals.collect_jars(dirs, set(ctx.cfg["zombiebuddy"]["workshop_ids"]))
    p = approvals.plan(jars, ctx.cfg.get("approved_jars", {}))
    n = approvals.apply(p, bk, flip_denied=False)
    msg = f"aprobaciones: {n} nuevas, {p.already} ya estaban"
    if p.unverified:
        msg += (f"; {len(p.unverified)} sin verificar (" + ", ".join(j.mod_id for j in p.unverified[:5])
                + "): ZombieBuddy te preguntara al abrir el juego")
    ctx.log.append(msg)


def _modorder(ctx: Context, bk: BackupSession) -> None:
    mods = ctx.cfg.get("server_mods") or []
    if not mods:
        ctx.log.append("orden de mods: sin lista en la configuración, no se toca")
        return
    menu, drop, cycle, infos = modorder.plan_menu(mods, ctx.cfg, ctx.libs)
    bad = modorder.conflicting_extras(menu, modorder.read_current(), infos)
    changed = modorder.write(menu, bk, drop=drop)
    ctx.log.append(f"mods del menú: {len(menu)} (el resto los carga el juego al conectar)" + ("" if changed else " (ya estaba)")
                   + (f"; reglas contradictorias en {', '.join(cycle[:5])}" if cycle else "")
                   + (f"; desactivados por incompatibles: {', '.join(bad)}" if bad else ""))


def _account(ctx: Context) -> None:
    from . import account

    st = account.load_settings()
    user, h = st.get("username"), account.get_pwd_hash(st)
    if not (user and h):
        ctx.log.append("cuenta: pendiente (se pide en la pestaña Cuenta antes de jugar)")
        return
    srv = ctx.cfg["server"]
    account.write_game_account(srv["name"], srv["host"], int(srv["port"]), user, h, bool(st.get("remember", True)))
    ctx.log.append(f"cuenta: {user} guardada en el juego")


def _verify(ctx: Context) -> None:
    assert ctx.game
    zb = zombiebuddy.status(ctx.game, ctx.libs, ctx.cfg)
    if not zb.installed:
        raise StepError("ZombieBuddy no ha quedado bien instalado.")
    xms, xmx, n = ram.current(ctx.game)
    if n != 2 or xmx != ctx.opts.xmx_gb * 1024:
        raise StepError("La memoria del juego no ha quedado como se pidió.")
    ctx.log.append("verificación: correcta")


def run(ctx: Context) -> bool:
    bk = BackupSession()
    actions: dict[str, Callable[[], None]] = {
        "checks": lambda: _checks(ctx),
        "collection": lambda: _collection(ctx),
        "zombiebuddy": lambda: _zombiebuddy(ctx, bk),
        "ram": lambda: _ram(ctx, bk),
        "approvals": lambda: _approvals(ctx, bk),
        "modorder": lambda: _modorder(ctx, bk),
        "account": lambda: _account(ctx),
        "verify": lambda: _verify(ctx),
    }
    for key, _label in STEPS:
        ctx.progress(key, "running", "")
        try:
            actions[key]()
        except Exception as e:  # noqa: BLE001 - se informa al jugador y se restaura
            restored = bk.restore_all()
            ctx.log.append(f"ERROR en {key}: {e}; restaurados {len(restored)} ficheros")
            ctx.progress(key, "error", str(e))
            return False
        ctx.progress(key, "done", ctx.log[-1] if ctx.log else "")
    return True
