"""Lector mínimo de glTF binario para las mallas estáticas de Build 42."""

from __future__ import annotations

import json
import struct


FORMATS = {5120: "b", 5121: "B", 5122: "h", 5123: "H", 5125: "I", 5126: "f"}
SIZES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def load(path: str) -> dict:
    raw = open(path, "rb").read()
    if raw[:4] != b"glTF":
        raise ValueError("GLB inválido")
    at, document, binary = 12, None, b""
    while at + 8 <= len(raw):
        length, kind = struct.unpack_from("<II", raw, at)
        chunk = raw[at + 8:at + 8 + length]
        at += 8 + length
        if kind == 0x4E4F534A:
            document = json.loads(chunk.rstrip(b" \0"))
        elif kind == 0x004E4942:
            binary = chunk
    if document is None:
        raise ValueError("GLB sin JSON")

    def accessor(index):
        acc = document["accessors"][index]
        view = document["bufferViews"][acc["bufferView"]]
        count, width = acc["count"], SIZES[acc["type"]]
        code = FORMATS[acc["componentType"]]
        item_size = struct.calcsize("<" + code * width)
        stride = view.get("byteStride", item_size)
        start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        values = [struct.unpack_from("<" + code * width, binary, start + i * stride) for i in range(count)]
        return [v[0] for v in values] if width == 1 else [list(v) for v in values]

    meshes = []
    for mesh in document.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            attrs = primitive.get("attributes", {})
            vertices = accessor(attrs["POSITION"])
            uv = accessor(attrs["TEXCOORD_0"]) if "TEXCOORD_0" in attrs else [[0.0, 0.0] for _ in vertices]
            indexes = accessor(primitive["indices"]) if "indices" in primitive else list(range(len(vertices)))
            meshes.append({"vertices": vertices, "corners": [(int(i), uv[int(i)]) for i in indexes],
                           "clusters": [], "model": None, "frame": ""})
    return {"meshes": meshes, "frames": {}, "anims": {}, "rate": 30}
