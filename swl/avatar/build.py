"""Escena del personaje: mallas posadas y capas de textura, lista para el visor WebGL."""

from __future__ import annotations

import base64
import math
import os

from . import fbx, rig, xfile
from .resolver import Index

MIRROR = rig.scaling((1.0, 1.0, -1.0))
SKIP = ("detail_scar",)
SKIN_ORDER = ("charcustom", "muscle", "face", "scar", "hair", "beard", "stubble", "makeup", "tattoo")


class Builder:
    def __init__(self, index: Index):
        self.index = index
        self.cache: dict[str, object] = {}

    def _load(self, path: str):
        if path not in self.cache:
            self.cache[path] = (fbx if path.lower().endswith(".fbx") else xfile).load(path)
        return self.cache[path]

    def _file(self, rel: str) -> str | None:
        return self.index.files.get(rel.lower())

    def _offsets(self, sex: str) -> dict:
        """Matrices inversas de bind del cuerpo vanilla: valen para toda malla del mismo esqueleto."""
        path = self._file(f"models_x/skinned/{sex}body.x")
        out: dict = {}
        if path:
            for mesh in self._load(path)["meshes"]:
                for c in mesh["clusters"]:
                    out[c["bone"]] = c["offset"]
        return out

    def _meshes(self, path: str, world: dict, offsets: dict, bone: str):
        data = self._load(path)
        is_fbx = path.lower().endswith(".fbx")
        for mesh in data["meshes"]:
            clusters = [c for c in mesh["clusters"] if c["bone"] in world and c["bone"] in offsets]
            if is_fbx:
                model = mesh["model"]
                m = rig.identity()
                if model:
                    for part in (rig.translation(model["t"]), rig.euler(model["pre"]), rig.euler(model["r"]), rig.scaling(model["s"]),
                                 rig.translation(model["gt"]), rig.euler(model["gr"]), rig.scaling(model["gs"])):
                        m = rig.mul(m, part)
                vertices = [rig.apply(rig.mul(MIRROR, m), v) for v in mesh["vertices"]]
            else:
                frames = data["frames"]
                m = rig.identity()
                name = mesh["frame"]
                while name and not clusters:
                    m = rig.mul(frames[name]["local"], m)
                    name = frames[name]["parent"]
                vertices = [rig.apply(m, v) for v in mesh["vertices"]]
            if clusters:
                total = [0.0] * len(vertices)
                posed = [[0.0, 0.0, 0.0] for _ in vertices]
                for c in clusters:
                    skin = rig.mul(world[c["bone"]], offsets[c["bone"]])
                    for i, w in zip(c["indexes"], c["weights"]):
                        p = rig.apply(skin, vertices[i])
                        total[i] += w
                        for k in range(3):
                            posed[i][k] += w * p[k]
                vertices = [[q / t for q in p] if t > 1e-6 else v for p, t, v in zip(posed, total, vertices)]
            elif bone and bone in world:
                if is_fbx:
                    vertices = [rig.apply(MIRROR, v) for v in vertices]
                vertices = [rig.apply(world[bone], v) for v in vertices]
            yield [rig.apply(MIRROR, v) for v in vertices], mesh["corners"]

    @staticmethod
    def _part(vertices, corners, layers) -> dict:
        normals = [[0.0, 0.0, 0.0] for _ in vertices]
        for i in range(0, len(corners), 3):
            a, b, c = (vertices[corners[i + k][0]] for k in range(3))
            u = [b[k] - a[k] for k in range(3)]
            v = [c[k] - a[k] for k in range(3)]
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            for k in range(3):
                for axis in range(3):
                    normals[corners[i + k][0]][axis] += n[axis]
        pos, nor, uvs = [], [], []
        for vertex, uv in corners:
            n = normals[vertex]
            length = math.sqrt(sum(x * x for x in n)) or 1.0
            pos += [round(x, 4) for x in vertices[vertex]]
            nor += [round(x / length, 3) for x in n]
            uvs += [round(uv[0], 4), round(uv[1], 4)]
        return {"pos": pos, "nor": nor, "uv": uvs, "layers": layers}

    @staticmethod
    def _png(path: str) -> str:
        with open(path, "rb") as f:
            return "data:image/png;base64," + base64.b64encode(f.read()).decode("ascii")

    def scene(self, labels: list[str], female: bool = False, skin: int = 1, anim: str = "Bob_Idle", frame: int = 0) -> dict:
        sex = "female" if female else "male"
        anim_path = self._file(f"anims_x/bob/{anim.lower()}.x") or self._file("anims_x/bob/bob_idle.x")
        world = rig.pose(self._load(anim_path), frame)
        offsets = self._offsets(sex)
        parts, missing, painted = [], [], []
        for label in dict.fromkeys(labels):
            item = self.index.resolve(label, female)
            if item.get("error"):
                missing.append(label)
            elif item["model"]:
                layers = [self._png(item["textures"][0])] if item["textures"] else []
                for vertices, corners in self._meshes(item["model"], world, offsets, item["bone"]):
                    parts.append(self._part(vertices, corners, layers))
            elif item["textures"]:
                name = item["type"].lower()
                rank = next((i for i, key in enumerate(SKIN_ORDER) if key in name), len(SKIN_ORDER))
                painted.append((rank, item["textures"][0]))
        base = self._file(f"textures/body/{sex}body{skin:02d}.png")
        layers = ([self._png(base)] if base else []) + [self._png(p) for _, p in sorted(painted, key=lambda x: x[0])]
        body = self._file(f"models_x/skinned/{sex}body.fbx") or self._file(f"models_x/skinned/{sex}body.x")
        if not body:
            raise FileNotFoundError("No encuentro el modelo del cuerpo")
        for vertices, corners in self._meshes(body, world, offsets, ""):
            parts.insert(0, self._part(vertices, corners, layers))
        return {"parts": parts, "missing": missing}
