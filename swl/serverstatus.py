"""Estado publico del servidor y horario de reinicios."""

from __future__ import annotations

import calendar
import datetime as dt
import json
import os
import re
import tempfile
import urllib.request
from dataclasses import dataclass

from . import trust


UTC = dt.timezone.utc
_FETCH_ERROR: str | None = None
MAX_BYTES = 256 * 1024
STATUS_URL = "https://raw.githubusercontent.com/aMotaure/SpanishWorld-PZ-Status/live/pz-status.json"
USER_AGENT = "SpanishWorldLauncher"


@dataclass
class Status:
    data: dict
    received_at: dt.datetime

    @property
    def seq(self) -> int:
        return self.data["seq"]

    @property
    def age_s(self) -> int:
        issued = _timestamp(self.data["issued_at"])
        return max(0, int((dt.datetime.now(UTC) - issued).total_seconds()))


def _last_sunday(year: int, month: int) -> int:
    return max(week[calendar.SUNDAY] for week in calendar.monthcalendar(year, month))


def madrid_offset(value: dt.datetime) -> dt.timedelta:
    value = value.astimezone(UTC)
    start = dt.datetime(value.year, 3, _last_sunday(value.year, 3), 1, tzinfo=UTC)
    end = dt.datetime(value.year, 10, _last_sunday(value.year, 10), 1, tzinfo=UTC)
    return dt.timedelta(hours=2 if start <= value < end else 1)


def next_restart(now_utc: dt.datetime, hours: list[int]) -> dt.datetime:
    now_utc = now_utc.astimezone(UTC)
    local_now = (now_utc + madrid_offset(now_utc)).replace(tzinfo=None)
    for day_delta in range(3):
        day = local_now.date() + dt.timedelta(days=day_delta)
        for hour in sorted(set(hours)):
            local_target = dt.datetime.combine(day, dt.time(hour))
            for offset_hours in (1, 2):
                candidate = (local_target - dt.timedelta(hours=offset_hours)).replace(tzinfo=UTC)
                if candidate > now_utc and candidate + madrid_offset(candidate) == local_target.replace(tzinfo=UTC):
                    return candidate
    raise ValueError("horario de reinicios vacio")


def _timestamp(value: object) -> dt.datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("fecha invalida")
    parsed = dt.datetime.fromisoformat(value[:-1] + "+00:00")
    if parsed.tzinfo is None:
        raise ValueError("fecha sin zona")
    return parsed.astimezone(UTC)


def _text(value: object, maximum: int, nullable: bool = False) -> None:
    if value is None and nullable:
        return
    if not isinstance(value, str) or len(value) > maximum or any(ord(char) < 32 for char in value):
        raise ValueError("texto invalido")


def _validate_payload(data: object, links: dict) -> dict:
    if not isinstance(data, dict) or data.get("schema") != 1 or not isinstance(data.get("seq"), int):
        raise ValueError("esquema invalido")
    _timestamp(data.get("issued_at"))
    server = data.get("server")
    if not isinstance(server, dict) or server.get("state") not in {
            "up", "starting", "restarting", "down", "maintenance"}:
        raise ValueError("server invalido")
    _timestamp(server.get("since"))
    for field in ("players", "max_players", "mod_count"):
        if not isinstance(server.get(field), int) or server[field] < 0:
            raise ValueError(f"server.{field} invalido")
    _text(server.get("game_version"), 40)
    if not isinstance(server.get("open"), bool):
        raise ValueError("server.open invalido")
    if server.get("last_wipe") is not None:
        _timestamp(server["last_wipe"])
    restart = data.get("restart")
    if not isinstance(restart, dict) or restart.get("kind") not in {"scheduled", "update", "manual"}:
        raise ValueError("restart invalido")
    _timestamp(restart.get("next_at"))
    _text(restart.get("reason"), 500, True)
    schedule = restart.get("schedule")
    if not isinstance(schedule, dict) or schedule.get("tz") != "Europe/Madrid" or not isinstance(schedule.get("hours"), list):
        raise ValueError("restart.schedule invalido")
    if not schedule["hours"] or any(not isinstance(h, int) or not 0 <= h <= 23 for h in schedule["hours"]):
        raise ValueError("restart.schedule.hours invalido")
    maintenance = data.get("maintenance")
    if not isinstance(maintenance, dict) or not isinstance(maintenance.get("active"), bool):
        raise ValueError("maintenance invalido")
    if maintenance.get("until") is not None:
        _timestamp(maintenance["until"])
    _text(maintenance.get("message"), 500, True)
    mods = data.get("mods")
    if not isinstance(mods, dict):
        raise ValueError("mods invalido")
    _timestamp(mods.get("checked_at"))
    _timestamp(mods.get("loaded_at"))
    pending = mods.get("pending")
    items = mods.get("items")
    if not isinstance(pending, list) or not all(isinstance(i, str) and i.isdigit() for i in pending):
        raise ValueError("mods.pending invalido")
    if not isinstance(items, dict) or not all(isinstance(k, str) and k.isdigit() and isinstance(v, list) and
                                               len(v) == 2 and all(isinstance(n, int) and n >= 0 for n in v)
                                               for k, v in items.items()):
        raise ValueError("mods.items invalido")
    notices = data.get("notices")
    if not isinstance(notices, list) or len(notices) > 5:
        raise ValueError("notices invalido")
    for notice in notices:
        if not isinstance(notice, dict) or notice.get("level") not in {"info", "warn", "critical"}:
            raise ValueError("notice invalido")
        _text(notice.get("id"), 80)
        _text(notice.get("title"), 80)
        _text(notice.get("body"), 500)
        if notice.get("until") is not None:
            _timestamp(notice["until"])
        link = notice.get("link")
        if link is not None and link not in links:
            raise ValueError("notice.link invalido")
    account_url = data.get("account_url")
    if account_url is not None and (not isinstance(account_url, str) or
                                    re.fullmatch(r"https://[a-z0-9-]+\.trycloudflare\.com", account_url) is None):
        data.pop("account_url", None)
    return data


def parse(raw: bytes, cfg: dict, received_at: dt.datetime | None = None) -> Status:
    if len(raw) > MAX_BYTES:
        raise ValueError("estado demasiado grande")
    envelope = json.loads(raw.decode("utf-8"))
    if not isinstance(envelope, dict) or envelope.get("format") != "sw-status/1":
        raise ValueError("formato invalido")
    payload_text = envelope.get("payload")
    signature = envelope.get("sig")
    if not isinstance(payload_text, str) or not isinstance(signature, str):
        raise ValueError("envoltorio invalido")
    payload = payload_text.encode("utf-8")
    keys = cfg.get("status", {}).get("keys", [])
    if not trust.verify_status(payload, signature, keys):
        raise ValueError("firma de estado invalida")
    data = _validate_payload(json.loads(payload_text), cfg.get("links", {}))
    return Status(data, (received_at or dt.datetime.now(UTC)).astimezone(UTC))


def cache_path() -> str:
    base = os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
    return os.path.join(base, "SpanishWorldLauncher", "estado_servidor.json")


def _save_cache(raw: bytes, received_at: dt.datetime) -> None:
    path = cache_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    record = {"received_at": received_at.isoformat(), "raw": raw.decode("utf-8")}
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(record, handle, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def load_cache(cfg: dict, now: dt.datetime | None = None) -> Status | None:
    try:
        with open(cache_path(), encoding="utf-8") as handle:
            record = json.load(handle)
        received = dt.datetime.fromisoformat(record["received_at"]).astimezone(UTC)
        now = (now or dt.datetime.now(UTC)).astimezone(UTC)
        if (now - received).total_seconds() > cfg["status"]["max_age_s"]:
            return None
        return parse(record["raw"].encode("utf-8"), cfg, received)
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None


def fetch(cfg: dict) -> tuple[Status | None, str]:
    global _FETCH_ERROR
    status_cfg = cfg.get("status")
    if not isinstance(status_cfg, dict):
        _FETCH_ERROR = None
        return None, "local"
    cached = load_cache(cfg)
    floor = cached.seq if cached else 0
    error: str | None = None
    for url in status_cfg.get("urls", []):
        try:
            fresh = f"{url}{'&' if '?' in url else '?'}t={int(dt.datetime.now(UTC).timestamp()) // 60}"
            request = urllib.request.Request(fresh, headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache"})
            with urllib.request.urlopen(request, timeout=4) as response:
                raw = response.read(MAX_BYTES + 1)
            current = parse(raw, cfg)
            if current.seq < floor:
                error = f"secuencia antigua ({current.seq} < {floor})"
                continue
            _save_cache(raw, current.received_at)
            _FETCH_ERROR = None
            return current, "api"
        except (OSError, ValueError, TypeError, KeyError, UnicodeError, json.JSONDecodeError) as exc:
            error = str(exc) or type(exc).__name__
            continue
    _FETCH_ERROR = error or "sin respuesta de las URL de estado"
    return (cached, "cache") if cached else (None, "local")


def fetch_error() -> str | None:
    return _FETCH_ERROR


def precheck(status: Status | None, now: dt.datetime | None = None) -> dict | None:
    if status is None:
        return None
    now = (now or dt.datetime.now(UTC)).astimezone(UTC)
    maintenance = status.data["maintenance"]
    if maintenance["active"]:
        return {"error": "maintenance", "message": maintenance.get("message"), "until": maintenance.get("until")}
    restart_at = _timestamp(status.data["restart"]["next_at"])
    seconds = (restart_at - now).total_seconds()
    if 0 <= seconds <= 15 * 60:
        return {"error": "restart_soon", "next_restart_at": status.data["restart"]["next_at"]}
    return None
