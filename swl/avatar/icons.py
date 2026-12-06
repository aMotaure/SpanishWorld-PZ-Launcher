"""Icono de inventario de un objeto: PNG suelto (mods) o recorte de un .pack (vanilla)."""

from __future__ import annotations

import base64
import os
import struct

PACKS = ("UI2.pack", "UI.pack")


def _data_url(data: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def _from_pack(path: str, wanted: str) -> dict | None:
    with open(path, "rb") as f:
        data = f.read()
    pos = 0

    def number() -> int:
        nonlocal pos
        value = struct.unpack_from("<i", data, pos)[0]
        pos += 4
        return value

    def text() -> str:
        nonlocal pos
        size = number()
        value = data[pos:pos + size].decode("latin-1")
        pos += size
        return value

    versioned = data[:4] == b"PZPK"
    if versioned:
        pos = 4
        number()
    for _ in range(number()):
        text()
        count = number()
        number()
        box = None
        for _ in range(count):
            name = text()
            values = [number() for _ in range(8)]
            if name.lower() == wanted:
                box = values[:4]
        if versioned:
            size = number()
            start, pos = pos, pos + size
        else:
            start = pos
            end = data.index(b"\xef\xbe\xad\xde", start)
            size, pos = end - start, end + 4
        if box:
            return {"src": _data_url(data[start:start + size]), "box": box}
    return None


def item_icon(index, roots: list[str], full: str) -> dict | None:
    props = index.items.get(full, {})
    icon = props.get("Icon") or props.get("IconsForTexture", "").split(";")[0].strip()
    if not icon:
        return None
    name = f"item_{icon}".lower()
    loose = index.files.get(f"textures/{name}.png")
    if loose:
        with open(loose, "rb") as f:
            return {"src": _data_url(f.read()), "box": None}
    for media in roots:
        for pack in PACKS:
            path = os.path.join(media, "texturepacks", pack)
            if os.path.isfile(path):
                found = _from_pack(path, name)
                if found:
                    return found
    return None
