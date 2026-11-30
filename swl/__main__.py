"""Consola de pruebas: `python -m swl status` (solo lectura)."""

from __future__ import annotations

import sys

from . import approvals, collection, config, modorder, ram, steam, system_info, zombiebuddy


def status() -> int:
    cfg, origin = config.load(allow_remote=False)
    print(f"Config: {origin}, temporada {cfg['season']}, coleccion {cfg['collection_id']}")

    si = system_info.collect()
    gpu = ", ".join(f"{g.name} ({g.vram_gb} GB)" for g in si.gpus) or "?"
    print(f"Equipo: {si.os} | {si.cpu} | RAM {si.ram_gb} GB | {gpu}")

    steam_path = steam.get_steam_path()
    libs = steam.get_libraries(steam_path)
    game = steam.find_game(libs)
    print(f"Steam: {steam_path} | bibliotecas: {libs}")
    print(f"Juego: {game}")
    print(f"Steam abierto: {steam.is_steam_running()} | juego abierto: {steam.is_game_running()}")
    if not game:
        return 1

    plan = ram.recommend(si.ram_gb, cfg)
    xms, xmx, n = ram.current(game)
    print(f"RAM actual: Xms={xms} MB Xmx={xmx} MB ({n} entradas) | recomendado {plan.xms_gb}-{plan.xmx_gb} GB"
          f" | tope {plan.max_allowed_gb} GB | aviso poca RAM: {plan.low_ram_warning}")

    zb = zombiebuddy.status(game, libs, cfg)
    print(f"ZombieBuddy: workshop {zb.source_workshop_id} v{zb.source_version}"
          f" (instalado v{zb.installed_version}) | ficheros {zb.files_ok}"
          f" | json {zb.json_patched} | bat {zb.bat_patched} | instalado {zb.installed}")

    try:
        ids = collection.items(cfg["collection_id"])
    except (OSError, RuntimeError) as e:
        print(f"Coleccion: error {e}")
        return 1
    ws = steam.workshop_status(libs, ids)
    by_state: dict[str, list[str]] = {}
    for it in ws.values():
        by_state.setdefault(it.state, []).append(it.workshop_id)
    print("Coleccion: " + ", ".join(f"{k}={len(v)}" for k, v in sorted(by_state.items())))
    for k in ("missing", "updating"):
        if by_state.get(k):
            print(f"  {k}: {by_state[k]}")

    dirs = {w: it.path for w, it in ws.items() if it.path}
    jars = approvals.collect_jars(dirs, set(cfg["zombiebuddy"]["workshop_ids"]))
    ap = approvals.plan(jars, cfg.get("approved_jars", {}))
    print(f"Aprobaciones ZB: {len(jars)} jar | ya aprobados {ap.already} | faltan {len(ap.to_add)}"
          f" | denegados {len(ap.denied)}")
    for j in ap.to_add:
        print(f"  falta: {j.mod_id} ({j.workshop_id})")

    if cfg["server_mods"]:
        print(f"default.txt coincide con el servidor: {modorder.matches(cfg['server_mods'])}")
    else:
        print(f"default.txt: {len(modorder.read_current())} mods (server_mods sin rellenar en la config)")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] != "status":
        print("uso: python -m swl status")
        return 2
    return status()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    raise SystemExit(main(sys.argv))
