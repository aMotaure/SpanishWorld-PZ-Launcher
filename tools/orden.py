"""Calcula el orden de carga de los mods del servidor con swl.modcheck (el mismo motor que el launcher).

Uso (mantenedor):
  python tools/orden.py [--mods FICHERO] [--workshop RUTA ...] [--anadir ID ...] [--quitar ID ...] [--salida DIR] [--choques]

--mods: fichero con la linea Mods= de AMP (o un id por linea). Sin el, usa server_mods de launcher_config.json.
Escribe en --salida: mods_ordenados.txt (linea Mods= lista para AMP) e informe_orden.md.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from swl import modcheck  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_mods(path: str | None, cfg: dict) -> list[str]:
    if not path:
        raw = cfg.get("server_mods", [])
    else:
        with open(path, encoding="utf-8") as f:
            text = f.read().strip()
        if text.lower().startswith("mods="):
            text = text[5:]
        raw = [x for line in text.splitlines() for x in line.split(";")]
    out: list[str] = []
    for m in raw:
        m = m.strip().lstrip("\\").strip()
        if m and m not in out:
            out.append(m)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mods")
    ap.add_argument("--workshop", nargs="*", default=[r"E:\SteamLibrary\steamapps\workshop\content\108600"])
    ap.add_argument("--anadir", nargs="*", default=[])
    ap.add_argument("--quitar", nargs="*", default=[])
    ap.add_argument("--salida", default=os.path.join(BASE, "_orden"))
    ap.add_argument("--choques", action="store_true", help="incluye choques de ficheros y funciones Lua (lento)")
    a = ap.parse_args()

    with open(os.path.join(BASE, "launcher_config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    rules = modcheck.Rules.from_config(cfg)
    mods = read_mods(a.mods, cfg) + [m for m in a.anadir if m]
    mods = [m for m in dict.fromkeys(mods) if m not in set(a.quitar)]
    infos = modcheck.scan(a.workshop)

    antes = modcheck.order_problems(mods, infos, rules)
    orden, ciclo = modcheck.sort(mods, infos, rules)
    despues = modcheck.order_problems(orden, infos, rules)
    otros = modcheck.problems(orden, infos)
    movidos = sum(1 for i, m in enumerate(orden) if mods.index(m) != i)

    os.makedirs(a.salida, exist_ok=True)
    with open(os.path.join(a.salida, "mods_ordenados.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("Mods=" + ";".join("\\" + m for m in orden) + "\n")
    lines = [f"# Orden de mods ({len(orden)} mods)", "",
             f"- Problemas de orden antes: {len(antes)}; despues: {len(despues)}",
             f"- Mods que cambian de posicion: {movidos}",
             f"- Ciclos sin resolver: {', '.join(ciclo) or 'ninguno'}", "",
             "## Problemas de orden en la lista original", ""] + [f"- {i.detail}" for i in antes]
    lines += ["", "## Otros avisos", ""] + [f"- [{i.kind}] {i.detail}" for i in otros]
    if a.choques:
        files, lua = modcheck.overlaps(orden, infos)
        lines += ["", f"## Ficheros que traen varios mods ({len(files)})", ""] + [f"- {i.detail}" for i in files]
        lines += ["", f"## Funciones Lua repetidas ({len(lua)})", ""] + [f"- {i.detail}" for i in lua]
    with open(os.path.join(a.salida, "informe_orden.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"{len(orden)} mods | orden antes {len(antes)} problemas, despues {len(despues)} | "
          f"movidos {movidos} | ciclos {len(ciclo)} | otros avisos {len(otros)}")
    print("salida:", a.salida)
    return 0 if not despues and not ciclo else 1


if __name__ == "__main__":
    raise SystemExit(main())
