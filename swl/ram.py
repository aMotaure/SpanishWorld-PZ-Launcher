"""Recomendacion y escritura de -Xms/-Xmx en ProjectZomboid64.json."""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import gamejson
from .backup import BackupSession

_MEM = re.compile(r"^-Xm([sx])(\d+)([kKmMgG]?)$")


@dataclass
class RamPlan:
    total_gb: int
    xms_gb: int
    xmx_gb: int
    max_allowed_gb: int
    low_ram_warning: bool


def recommend(total_gb: int, cfg: dict) -> RamPlan:
    r = cfg["ram"]
    xmx = r["tiers"][0]["xmx_gb"]
    for tier in sorted(r["tiers"], key=lambda t: t["min_gb"]):
        if total_gb >= tier["min_gb"]:
            xmx = tier["xmx_gb"]
    max_allowed = max(4, total_gb - int(r["system_reserve_gb"]))
    xmx = min(xmx, max_allowed)
    xms = min(int(r["xms_gb"]), xmx)
    return RamPlan(total_gb, xms, xmx, max_allowed, total_gb < int(r["warn_below_gb"]))


def options(plan: RamPlan) -> list[int]:
    return list(range(2, plan.max_allowed_gb + 1))


def validate(xms_gb: int, xmx_gb: int, plan: RamPlan) -> str | None:
    if xms_gb > xmx_gb:
        return "El mínimo no puede ser mayor que el máximo."
    if xmx_gb > plan.max_allowed_gb:
        return f"El máximo no puede pasar de {plan.max_allowed_gb} GB en este equipo."
    if xms_gb < 1:
        return "El mínimo tiene que ser de al menos 1 GB."
    return None


def _to_mb(num: str, unit: str) -> int:
    n = int(num)
    u = unit.lower()
    return n // 1024 if u == "k" else n * 1024 if u == "g" else n // (1024 * 1024) if u == "" else n


def current(game_dir: str) -> tuple[int | None, int | None, int]:
    """(xms_mb, xmx_mb, entradas de memoria encontradas) del JSON."""
    xms = xmx = None
    count = 0
    for a in gamejson.vm_args(gamejson.read(game_dir)):
        m = _MEM.match(a)
        if not m:
            continue
        count += 1
        mb = _to_mb(m.group(2), m.group(3))
        if m.group(1) == "s":
            xms = mb
        else:
            xmx = mb
    return xms, xmx, count


def apply(game_dir: str, xms_gb: int, xmx_gb: int, backup: BackupSession) -> bool:
    """Deja exactamente un -Xms y un -Xmx (en MB, como el juego) donde estaban. True si cambia."""
    data = gamejson.read(game_dir)
    args = gamejson.vm_args(data)
    new_pair = [f"-Xms{xms_gb * 1024}m", f"-Xmx{xmx_gb * 1024}m"]
    first = next((i for i, a in enumerate(args) if _MEM.match(a)), None)
    rest = [a for a in args if not _MEM.match(a)]
    if first is None:
        insert_at = 1 if rest and rest[0].startswith("-agentlib:") else 0
    else:
        insert_at = sum(1 for a in args[:first] if not _MEM.match(a))
    new_args = rest[:insert_at] + new_pair + rest[insert_at:]
    if new_args == args:
        return False
    data["vmArgs"] = new_args
    gamejson.write(game_dir, data, backup)
    return True
