"""Configuracion firmada: la incluida en el .exe y, si es valida y mas nueva, la de GitHub.

Reglas (fail closed):
- Solo se acepta una configuracion con firma Ed25519 valida (swl/trust.py).
- La remota se acepta solo si su "sequence" es >= la incluida y >= la ultima aceptada en
  este PC (anti-rollback: no se puede reenviar una configuracion antigua firmada).
- Se validan los campos criticos (host, puerto, ids) antes de usarla.
"""

from __future__ import annotations

import json
import base64
import os
import re
import sys
import urllib.request

from . import trust

USER_AGENT = "SpanishWorldLauncher"
MAX_BYTES = 512 * 1024
STATUS_URLS = {
    "https://raw.githubusercontent.com/aMotaure/SpanishWorld-PZ-Status/live/pz-status.json",
    "https://drive.usercontent.google.com/download",
}


class ConfigError(RuntimeError):
    pass


def _base() -> str:
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def bundled_path() -> str:
    return os.path.join(_base(), "launcher_config.json")


def validate(cfg: dict) -> None:
    def need(cond: bool, what: str) -> None:
        if not cond:
            raise ConfigError(f"configuracion invalida: {what}")

    need(isinstance(cfg, dict), "no es un objeto")
    need(re.fullmatch(r"\d{6,12}", str(cfg.get("collection_id", ""))) is not None, "collection_id")
    srv = cfg.get("server", {})
    need(re.fullmatch(r"[A-Za-z0-9.-]{3,253}", str(srv.get("host", ""))) is not None, "server.host")
    need(isinstance(srv.get("port"), int) and 1 <= srv["port"] <= 65535, "server.port")
    if "steam_id" in srv:
        need(isinstance(srv["steam_id"], int) and srv["steam_id"] > 0, "server.steam_id")
    zb = cfg.get("zombiebuddy", {})
    need(all(re.fullmatch(r"\d{6,12}", str(w)) for w in zb.get("workshop_ids", [])), "zombiebuddy.workshop_ids")
    need(zb.get("files") == ["zbNative.dll", "ZombieBuddy.jar"], "zombiebuddy.files")
    need(zb.get("launch_arg") == "-agentlib:zbNative", "zombiebuddy.launch_arg")
    need(isinstance(cfg.get("sequence"), int), "sequence")
    for m in cfg.get("server_mods", []):
        need(isinstance(m, str) and len(m) < 200 and not any(c in m for c in "\r\n{}"), "server_mods")
    rules = cfg.get("order_rules", {})
    need(isinstance(rules, dict), "order_rules")
    ok_id = lambda m: isinstance(m, str) and 0 < len(m) < 200 and not any(c in m for c in "\r\n{};")  # noqa: E731
    need(all(isinstance(c, list) and all(ok_id(m) for m in c) for c in rules.get("chains", [])), "order_rules.chains")
    need(all(isinstance(p, list) and len(p) == 2 and all(ok_id(m) for m in p) for p in rules.get("after", [])),
         "order_rules.after")
    need(isinstance(cfg.get("menu_mods", []), list) and all(ok_id(m) for m in cfg.get("menu_mods", [])), "menu_mods")
    for mid, v in cfg.get("approved_jars", {}).items():
        need(isinstance(v, dict) and all(re.fullmatch(r"[0-9a-f]{64}", h) for h in v.get("sha256", [])),
             f"approved_jars.{mid}")
    for k, url in cfg.get("links", {}).items():
        need(isinstance(url, str) and url.startswith("https://"), f"links.{k}")
    if "status" in cfg:
        status = cfg["status"]
        need(isinstance(status, dict), "status")
        urls = status.get("urls")
        need(isinstance(urls, list) and 0 < len(urls) <= 2 and all(u in STATUS_URLS for u in urls), "status.urls")
        keys = status.get("keys")
        need(isinstance(keys, list) and 0 < len(keys) <= 3, "status.keys")
        for key in keys:
            try:
                raw_key = base64.b64decode(key, validate=True)
            except (TypeError, ValueError):
                raw_key = b""
            need(len(raw_key) == 32, "status.keys")
        need(isinstance(status.get("max_age_s"), int) and 60 <= status["max_age_s"] <= 86400,
             "status.max_age_s")
        schedule = status.get("schedule")
        need(isinstance(schedule, dict) and schedule.get("tz") == "Europe/Madrid", "status.schedule.tz")
        hours = schedule.get("hours")
        need(isinstance(hours, list) and 0 < len(hours) <= 24 and
             all(isinstance(h, int) and 0 <= h <= 23 for h in hours), "status.schedule.hours")
    if "account_check" in cfg:
        account_check = cfg["account_check"]
        need(isinstance(account_check, dict), "account_check")
        if set(account_check) == {"url"}:
            url = account_check.get("url")
            need(isinstance(url, str) and re.fullmatch(r"https://[A-Za-z0-9.-]+(?::\d+)?/[A-Za-z0-9/_-]+", url)
                 is not None, "account_check.url")
        else:
            need(account_check == {"from_status": True}, "account_check")


def _parse_signed(data: bytes, sig: str, origin: str) -> dict:
    if not trust.verify(data, sig):
        raise ConfigError(f"firma no valida ({origin})")
    cfg = json.loads(data.decode("utf-8"))
    validate(cfg)
    return cfg


def load_bundled() -> dict:
    with open(bundled_path(), "rb") as f:
        data = f.read()
    with open(bundled_path() + ".sig", encoding="ascii") as f:
        sig = f.read()
    return _parse_signed(data, sig, "incluida")


def _fetch(url: str) -> bytes:
    if not url.startswith("https://raw.githubusercontent.com/"):
        raise ConfigError("URL remota no permitida")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=8) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ConfigError("respuesta demasiado grande")
    return data


def load(allow_remote: bool = True, last_seen: int = 0) -> tuple[dict, str]:
    """(config, origen). Origen: 'incluida' o 'remota'. Lanza ConfigError si la incluida no es valida."""
    cfg = load_bundled()
    url = cfg.get("remote_config_url")
    if not allow_remote or not url:
        return cfg, "incluida"
    try:
        data = _fetch(url)
        sig = _fetch(url + ".sig").decode("ascii", errors="strict")
        remote = _parse_signed(data, sig, "remota")
        floor = max(int(cfg["sequence"]), int(last_seen or 0))
        if remote.get("config_version") == cfg.get("config_version") and remote["sequence"] >= floor:
            return remote, "remota"
    except (OSError, ValueError, ConfigError, UnicodeDecodeError):
        pass
    return cfg, "incluida"
