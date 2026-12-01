"""Version real de cada mod en el Workshop, para saber si el Steam del jugador va retrasado.

Steam puede tardar horas en enterarse de que un pack se ha actualizado (`NeedsUpdate 0` en el .acf, visto el
01/12/2026); entonces el juego se queda parado al conectar o el servidor rechaza la version. La fecha buena:
- mods publicos: ISteamRemoteStorage/GetPublishedFileDetails (`time_updated`), en un solo envio;
- packs sin listar (los de Spanish World): la Web API los oculta (`result 9`); su pagina publica si dice
  «Updated <fecha>», en hora del Pacifico para visitas anonimas.
"""

from __future__ import annotations

import datetime
import json
import re
import urllib.parse
import urllib.request

from . import steam, vdf

API = "https://api.steampowered.com/ISteamRemoteStorage/GetPublishedFileDetails/v1/"
PAGE = "https://steamcommunity.com/sharedfiles/filedetails/?id={}"
UA = "SpanishWorldLauncher"
MONTHS = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
TOLERANCE_S = 120


def _pacific_offset(d: datetime.datetime) -> int:
    """Horas de diferencia con UTC en Los Angeles (PDT -7 del 2.º domingo de marzo al 1.º de noviembre, si no PST -8)."""
    def nth_sunday(year: int, month: int, n: int) -> datetime.datetime:
        first = datetime.datetime(year, month, 1)
        return first + datetime.timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))
    start = nth_sunday(d.year, 3, 2).replace(hour=2)
    end = nth_sunday(d.year, 11, 1).replace(hour=2)
    return -7 if start <= d < end else -8


def parse_page_date(text: str, now: datetime.datetime | None = None) -> int | None:
    """«1 Dec @ 2:40am» o «6 Nov, 2025 @ 7:41pm» (hora del Pacifico) -> unix."""
    m = re.match(r"\s*(\d{1,2}) ([A-Z][a-z]{2})(?:, (\d{4}))? @ (\d{1,2}):(\d{2})(am|pm)\s*$", text)
    if not m or m.group(2) not in MONTHS:
        return None
    now = now or datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    year = int(m.group(3)) if m.group(3) else now.year
    hour = int(m.group(4)) % 12 + (12 if m.group(6) == "pm" else 0)
    local = datetime.datetime(year, MONTHS[m.group(2)], int(m.group(1)), hour, int(m.group(5)))
    utc = local - datetime.timedelta(hours=_pacific_offset(local))
    if not m.group(3) and utc > now + datetime.timedelta(days=2):  # «31 Dec» visto el 1 de enero
        utc = utc.replace(year=utc.year - 1)
    return int(utc.replace(tzinfo=datetime.timezone.utc).timestamp())


def _get(url: str, data: bytes | None = None, limit: int = 3 * 1024 * 1024) -> bytes:
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept-Language": "en-US"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read(limit)


def page_updated(wid: str) -> int | None:
    html = _get(PAGE.format(wid)).decode("utf-8", "replace")
    stats = re.findall(r'detailsStatRight">([^<]+)<', html)
    # Orden en la pagina: tamano, publicado, actualizado (si nunca se actualizo solo hay dos).
    dates = [s for s in stats if "@" in s]
    return parse_page_date(dates[-1]) if dates else None


def workshop_updated(ids: list[str]) -> dict[str, int]:
    """id -> time_updated real en el Workshop (los que no se puedan saber no aparecen)."""
    out: dict[str, int] = {}
    hidden: list[str] = []
    for i in range(0, len(ids), 100):
        chunk = ids[i:i + 100]
        body = urllib.parse.urlencode({"itemcount": len(chunk), **{f"publishedfileids[{k}]": w for k, w in enumerate(chunk)}})
        data = json.loads(_get(API, body.encode()).decode("utf-8"))
        for d in data.get("response", {}).get("publishedfiledetails", []):
            wid = str(d.get("publishedfileid"))
            if d.get("result") == 1 and d.get("time_updated"):
                out[wid] = int(d["time_updated"])
            else:
                hidden.append(wid)
    for wid in hidden:
        try:
            t = page_updated(wid)
            if t:
                out[wid] = t
        except Exception:  # noqa: BLE001 - sin pagina: no se puede saber, no bloquea
            pass
    return out


def installed_times(libs: list[str]) -> dict[str, int]:
    """id -> timeupdated de la version que tiene instalada el Steam del jugador."""
    out: dict[str, int] = {}
    for root in steam.workshop_roots(libs):
        acf = root.replace("\\content\\108600", "").replace("/content/108600", "")
        acf = acf.rstrip("\\/") + "/appworkshop_108600.acf"
        try:
            installed = vdf.get_ci(vdf.get_ci(vdf.load(acf), "AppWorkshop"), "WorkshopItemsInstalled")
        except Exception:  # noqa: BLE001
            continue
        if isinstance(installed, dict):
            for wid, v in installed.items():
                if isinstance(v, dict) and str(v.get("timeupdated", "")).isdigit():
                    out[wid] = max(out.get(wid, 0), int(v["timeupdated"]))
    return out


def outdated(ids: list[str], libs: list[str]) -> list[str]:
    """Mods cuya version instalada es anterior a la del Workshop."""
    real = workshop_updated(ids)
    have = installed_times(libs)
    return [w for w in ids if w in real and w in have and real[w] - have[w] > TOLERANCE_S]
