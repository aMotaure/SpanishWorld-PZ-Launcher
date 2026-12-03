"""Lector minimo de FBX binario: malla, UV, pesos y matrices de bind."""

from __future__ import annotations

import struct
import zlib

ARRAYS = {"f": "f", "d": "d", "l": "q", "i": "i", "b": "b"}
SCALARS = {"Y": "<h", "C": "<?", "I": "<i", "F": "<f", "D": "<d", "L": "<q"}


class Node:
    __slots__ = ("name", "props", "children")

    def __init__(self, name, props, children):
        self.name, self.props, self.children = name, props, children

    def all(self, name):
        return [c for c in self.children if c.name == name]

    def one(self, name):
        return next((c for c in self.children if c.name == name), None)


def parse(path: str) -> Node:
    with open(path, "rb") as f:
        data = f.read()
    if not data.startswith(b"Kaydara FBX Binary"):
        raise ValueError("FBX no binario")
    wide = struct.unpack_from("<I", data, 23)[0] >= 7500
    head = "<QQQ" if wide else "<III"
    size = struct.calcsize(head)

    def node(pos):
        end, nprops, _ = struct.unpack_from(head, data, pos)
        pos += size
        length = data[pos]
        name = data[pos + 1:pos + 1 + length].decode("ascii", "replace")
        pos += 1 + length
        if end == 0:
            return None, pos
        props = []
        for _ in range(nprops):
            kind = chr(data[pos])
            pos += 1
            if kind in SCALARS:
                props.append(struct.unpack_from(SCALARS[kind], data, pos)[0])
                pos += struct.calcsize(SCALARS[kind])
            elif kind in ARRAYS:
                count, encoding, packed = struct.unpack_from("<III", data, pos)
                pos += 12
                raw = data[pos:pos + packed]
                pos += packed
                if encoding:
                    raw = zlib.decompress(raw)
                props.append(list(struct.unpack(f"<{count}{ARRAYS[kind]}", raw)))
            else:
                n = struct.unpack_from("<I", data, pos)[0]
                pos += 4
                raw = data[pos:pos + n]
                pos += n
                props.append(raw.split(b"\x00\x01")[0].decode("utf-8", "replace") if kind == "S" else raw)
        children = []
        while pos < end:
            child, pos = node(pos)
            if child is None:
                break
            children.append(child)
        return Node(name, props, children), end

    pos, top = 27, []
    while pos < len(data) - size:
        child, pos = node(pos)
        if child is None:
            break
        top.append(child)
    return Node("", [], top)


def _props70(node: Node) -> dict:
    block = node.one("Properties70")
    return {} if block is None else {p.props[0]: p.props[4:] for p in block.children}


def load(path: str) -> dict:
    root = parse(path)
    objects = {c.props[0]: c for c in root.one("Objects").children}
    links = [c.props[1:3] for c in root.one("Connections").children]
    parents: dict[int, list[int]] = {}
    kids: dict[int, list[int]] = {}
    for child, parent in links:
        parents.setdefault(child, []).append(parent)
        kids.setdefault(parent, []).append(child)

    models = {}
    for oid, o in objects.items():
        if o.name != "Model":
            continue
        p = _props70(o)
        parent = next((x for x in parents.get(oid, []) if x in objects and objects[x].name == "Model"), None)
        models[oid] = {"name": o.props[1], "type": o.props[2], "parent": parent,
                       "t": p.get("Lcl Translation", [0, 0, 0]), "r": p.get("Lcl Rotation", [0, 0, 0]),
                       "s": p.get("Lcl Scaling", [1, 1, 1]), "pre": p.get("PreRotation", [0, 0, 0]),
                       "gt": p.get("GeometricTranslation", [0, 0, 0]), "gr": p.get("GeometricRotation", [0, 0, 0]),
                       "gs": p.get("GeometricScaling", [1, 1, 1])}

    meshes = []
    for gid, g in objects.items():
        if g.name != "Geometry" or g.one("Vertices") is None:
            continue
        verts = g.one("Vertices").props[0]
        index = g.one("PolygonVertexIndex").props[0]
        uv_layer = g.one("LayerElementUV")
        uv, uv_index, by_vertex = None, None, False
        if uv_layer is not None:
            uv = uv_layer.one("UV").props[0]
            idx = uv_layer.one("UVIndex")
            uv_index = idx.props[0] if idx is not None else None
            by_vertex = uv_layer.one("MappingInformationType").props[0] in ("ByVertice", "ByVertex")
        model = next((x for x in parents.get(gid, []) if x in models), None)
        clusters = []
        for skin in (k for k in kids.get(gid, []) if k in objects and objects[k].name == "Deformer"):
            for cid in kids.get(skin, []):
                c = objects.get(cid)
                if c is None or c.name != "Deformer" or c.one("Indexes") is None:
                    continue
                bone = next((models[x]["name"] for x in kids.get(cid, []) if x in models), None)
                clusters.append({"bone": bone, "indexes": c.one("Indexes").props[0], "weights": c.one("Weights").props[0],
                                 "transform": c.one("Transform").props[0], "link": c.one("TransformLink").props[0]})
        corners, polygon = [], []
        for corner, value in enumerate(index):
            end = value < 0
            vertex = ~value if end else value
            if uv is None:
                tex = (0.0, 0.0)
            else:
                i = vertex if by_vertex else corner
                i = uv_index[i] if uv_index else i
                tex = (uv[2 * i], uv[2 * i + 1])
            polygon.append((vertex, tex))
            if end:
                for k in range(1, len(polygon) - 1):
                    corners += [polygon[0], polygon[k], polygon[k + 1]]
                polygon = []
        meshes.append({"vertices": [verts[i:i + 3] for i in range(0, len(verts), 3)], "corners": corners,
                       "clusters": clusters, "model": models.get(model)})
    settings = _props70(root.one("GlobalSettings")) if root.one("GlobalSettings") else {}
    return {"meshes": meshes, "models": models, "settings": {k: v for k, v in settings.items()}}
