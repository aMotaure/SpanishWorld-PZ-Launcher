"""Configuracion: la copia incluida en el launcher y, si hay red, la publicada en GitHub."""

from __future__ import annotations

import json
import os
import sys
import urllib.request

USER_AGENT = "SpanishWorldLauncher"


def bundled_path() -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, "launcher_config.json")


def load_bundled() -> dict:
    with open(bundled_path(), encoding="utf-8") as f:
        return json.load(f)


def load(allow_remote: bool = True) -> tuple[dict, str]:
    """(config, origen). Usa la remota solo si es valida y de una version de formato conocida."""
    cfg = load_bundled()
    url = cfg.get("remote_config_url")
    if not allow_remote or not url:
        return cfg, "incluida"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=8) as r:
            remote = json.load(r)
        if isinstance(remote, dict) and remote.get("config_version") == cfg.get("config_version") \
                and remote.get("collection_id"):
            return remote, "remota"
    except (OSError, ValueError):
        pass
    return cfg, "incluida"
