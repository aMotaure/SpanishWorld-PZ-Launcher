"""Lector minimo de DirectX .x en texto: jerarquia, mallas, pesos y animaciones."""

from __future__ import annotations

import re

TOKEN = re.compile(r'\{|\}|"[^"]*"|[^\s{};,]+')


class Block:
    __slots__ = ("kind", "name", "data", "children")

    def __init__(self, kind, name):
        self.kind, self.name, self.data, self.children = kind, name, [], []

    def all(self, kind):
        return [c for c in self.children if c.kind == kind]


def parse(path: str) -> Block:
    with open(path, "rb") as f:
        raw = f.read()
    if not raw.startswith(b"xof ") or raw[8:12] != b"txt ":
        raise ValueError(".x no es de texto")
    text = re.sub(r"(//|#)[^\n]*", "", raw[16:].decode("latin-1"))
    tokens = TOKEN.findall(text)
    root = Block("", "")
    stack, i, n = [root], 0, len(tokens)
    while i < n:
        tok = tokens[i]
        if tok == "}":
            stack.pop()
            i += 1
        elif tok == "{":
            # referencia { Nombre }
            stack[-1].children.append(Block("ref", tokens[i + 1]))
            i += 3
        elif i + 1 < n and tokens[i + 1] == "{" and (tok[0].isalpha()):
            block = Block(tok, "")
            if tok == "template":
                depth, i = 1, i + 2
                while depth:
                    depth += {"{": 1, "}": -1}.get(tokens[i], 0)
                    i += 1
                continue
            stack[-1].children.append(block)
            stack.append(block)
            i += 2
        elif i + 2 < n and tokens[i + 2] == "{" and tok[0].isalpha():
            if tok == "template":
                depth, i = 1, i + 3
                while depth:
                    depth += {"{": 1, "}": -1}.get(tokens[i], 0)
                    i += 1
                continue
            block = Block(tok, tokens[i + 1])
            stack[-1].children.append(block)
            stack.append(block)
            i += 3
        else:
            stack[-1].data.append(tok)
            i += 1
    return root


def _matrix(values):
    """16 numeros en convenio de fila (D3D) -> matriz 4x4 en convenio de columna."""
    return [[float(values[c * 4 + r]) for c in range(4)] for r in range(4)]


def load(path: str) -> dict:
    root = parse(path)
    frames: dict[str, dict] = {}
    meshes = []
    anims: dict[str, dict] = {}
    rate = next((float(c.data[0]) for c in root.children if c.kind == "AnimTicksPerSecond" and c.data), 4800.0)

    def walk(block, parent):
        for child in block.children:
            if child.kind == "Frame":
                tm = child.all("FrameTransformMatrix")
                local = _matrix(tm[0].data[:16]) if tm else [[float(r == c) for c in range(4)] for r in range(4)]
                frames[child.name] = {"parent": parent, "local": local}
                walk(child, child.name)
            elif child.kind == "Mesh":
                meshes.append(_mesh(child, parent))
            elif child.kind == "AnimationSet":
                tracks = {}
                for anim in child.all("Animation"):
                    refs = anim.all("ref")
                    if not refs:
                        continue
                    keys = {}
                    for key in anim.all("AnimationKey"):
                        d = key.data
                        kind, count, pos, series = int(d[0]), int(d[1]), 2, []
                        for _ in range(count):
                            time, size = int(d[pos]), int(d[pos + 1])
                            series.append((time, [float(x) for x in d[pos + 2:pos + 2 + size]]))
                            pos += 2 + size
                        keys[kind] = series
                    tracks[refs[0].name] = keys
                anims[child.name] = tracks

    walk(root, None)
    return {"frames": frames, "meshes": meshes, "anims": anims, "rate": rate}


def _mesh(block: Block, frame) -> dict:
    d = block.data
    count = int(d[0])
    vertices = [[float(d[1 + 3 * i + k]) for k in range(3)] for i in range(count)]
    pos = 1 + 3 * count
    faces = int(d[pos])
    pos += 1
    polys = []
    for _ in range(faces):
        size = int(d[pos])
        polys.append([int(x) for x in d[pos + 1:pos + 1 + size]])
        pos += 1 + size
    uvs = [(0.0, 0.0)] * count
    for t in block.all("MeshTextureCoords"):
        uvs = [(float(t.data[1 + 2 * i]), float(t.data[2 + 2 * i])) for i in range(int(t.data[0]))]
    clusters = []
    for s in block.all("SkinWeights"):
        sd = s.data
        bone, n = sd[0].strip('"'), int(sd[1])
        clusters.append({"bone": bone, "indexes": [int(x) for x in sd[2:2 + n]],
                         "weights": [float(x) for x in sd[2 + n:2 + 2 * n]], "offset": _matrix(sd[2 + 2 * n:18 + 2 * n])})
    corners = []
    for p in polys:
        for k in range(1, len(p) - 1):
            for v in (p[0], p[k], p[k + 1]):
                corners.append((v, (uvs[v][0], 1.0 - uvs[v][1])))
    return {"vertices": vertices, "corners": corners, "clusters": clusters, "frame": frame}
