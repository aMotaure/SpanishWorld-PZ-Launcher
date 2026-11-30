"""Lectura y escritura de ProjectZomboid64.json conservando todas sus claves."""

from __future__ import annotations

import json
import os
from typing import Any

from .backup import BackupSession, atomic_write

JSON_NAME = "ProjectZomboid64.json"


def path_of(game_dir: str) -> str:
    return os.path.join(game_dir, JSON_NAME)


def read(game_dir: str) -> dict[str, Any]:
    with open(path_of(game_dir), encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{JSON_NAME} no tiene el formato esperado")
    return data


def vm_args(data: dict[str, Any]) -> list[str]:
    args = data.get("vmArgs")
    return [a for a in args if isinstance(a, str)] if isinstance(args, list) else []


def write(game_dir: str, data: dict[str, Any], backup: BackupSession) -> None:
    path = path_of(game_dir)
    backup.save(path)
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    atomic_write(path, text.encode("utf-8"))
