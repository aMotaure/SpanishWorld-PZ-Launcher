"""Coleccion del Workshop del servidor: lista de mods y apertura en Steam."""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
import webbrowser

API = "https://api.steampowered.com/ISteamRemoteStorage/GetCollectionDetails/v1/"
USER_AGENT = "SpanishWorldLauncher"


def page_url(collection_id: str) -> str:
    return f"https://steamcommunity.com/sharedfiles/filedetails/?id={collection_id}"


def _children(collection_id: str) -> list[dict]:
    body = urllib.parse.urlencode({"collectioncount": 1, "publishedfileids[0]": collection_id}).encode()
    req = urllib.request.Request(API, data=body, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as r:
        res = json.load(r)
    details = res.get("response", {}).get("collectiondetails", [])
    if not details or details[0].get("result") != 1:
        raise RuntimeError(f"Steam no devuelve la coleccion {collection_id}")
    return details[0].get("children", [])


def items(collection_id: str) -> list[str]:
    """Ids de todos los mods, expandiendo subcolecciones (filetype 2)."""
    seen: set[str] = {collection_id}
    out: list[str] = []

    def walk(cid: str) -> None:
        for c in _children(cid):
            fid = str(c["publishedfileid"])
            if fid in seen:
                continue
            seen.add(fid)
            if c.get("filetype") == 2:
                walk(fid)
            else:
                out.append(fid)

    walk(collection_id)
    return out


def titles(ids: list[str]) -> dict[str, str]:
    """Nombre de cada mod del Workshop (GetPublishedFileDetails, sin clave)."""
    if not ids:
        return {}
    form: dict[str, str] = {"itemcount": str(len(ids))}
    for i, w in enumerate(ids):
        form[f"publishedfileids[{i}]"] = w
    req = urllib.request.Request(
        "https://api.steampowered.com/ISteamRemoteStorage/GetPublishedFileDetails/v1/",
        data=urllib.parse.urlencode(form).encode(), headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            res = json.load(r)
    except (OSError, ValueError):
        return {}
    return {str(d.get("publishedfileid")): str(d.get("title") or d.get("publishedfileid"))
            for d in res.get("response", {}).get("publishedfiledetails", [])}


def open_in_steam(collection_id: str) -> None:
    try:
        os.startfile(f"steam://url/CommunityFilePage/{collection_id}")  # type: ignore[attr-defined]
    except OSError:
        webbrowser.open(page_url(collection_id))
