"""Escena del personaje: mallas posadas y capas de textura, lista para el visor WebGL."""

from __future__ import annotations

import base64
import math
import os

from . import fbx, glb, rig, xfile
from .resolver import Index

MIRROR = rig.scaling((1.0, 1.0, -1.0))
ANIMS = {"quieto": ("Bob_Idle", 0.35, True), "saludar": ("Bob_EmoteWaveHi", 0.8, False), "militar": ("Bob_EmoteSalute_Formal", 0.8, False),
         "aplaudir": ("Bob_EmoteClap", 0.8, False), "sentado": ("Bob_SitGround_Idle", 0.35, True)}
# CharacterMask.Part del juego; 1 y 2 son grupos
MASKS = {0: ("head",), 1: ("chest", "waist"), 2: ("belt", "crotch"), 3: ("leftarm",), 4: ("lefthand",), 5: ("rightarm",),
         6: ("righthand",), 7: ("leftleg",), 8: ("leftfoot",), 9: ("rightleg",), 10: ("rightfoot",), 12: ("chest",),
         13: ("waist",), 14: ("belt",), 15: ("crotch",)}
SKIP = ("detail_scar",)
SKIN_ORDER = ("charcustom", "muscle", "tattoo", "scar", "hair", "beard", "stubble", "face", "makeup")


class Builder:
    def __init__(self, index: Index):
        self.index = index
        self.cache: dict[str, object] = {}

    def _load(self, path: str):
        if path not in self.cache:
            loader = glb if path.lower().endswith(".glb") else fbx if path.lower().endswith(".fbx") else xfile
            self.cache[path] = loader.load(path)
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

    def _meshes(self, path: str, offsets: dict, bone: str, palette: dict, local=None):
        """Vertices en reposo, huesos y pesos de cada malla. palette: (hueso, con_offset) -> indice."""
        data = self._load(path)
        is_fbx = path.lower().endswith(".fbx")
        is_glb = path.lower().endswith(".glb")

        def slot(name, skinned):
            return palette.setdefault((name, skinned), len(palette))

        for mesh in data["meshes"]:
            clusters = [c for c in mesh["clusters"] if c["bone"] in offsets]
            single_fbx_bind = is_fbx and len(clusters) == 1
            if is_fbx or is_glb:
                model = mesh["model"]
                m = rig.identity()
                if model and is_fbx:
                    for part in (rig.translation(model["t"]), rig.euler(model["pre"]), rig.euler(model["r"]), rig.scaling(model["s"]),
                                 rig.translation(model["gt"]), rig.euler(model["gr"]), rig.scaling(model["gs"])):
                        m = rig.mul(m, part)
                if clusters:
                    column = lambda x: [[x[k * 4 + i] for k in range(4)] for i in range(4)]
                    # FBX: offset de piel = inverse(TransformLink) * Transform.
                    # El offset lo aporta el cuerpo; aquí solo va Transform (espacio de la malla).
                    # Pelo/barba modded suelen ser una malla ligada solo a Head. Su
                    # Transform ya expresa los vértices en el espacio local del hueso.
                    m = column(clusters[0]["transform"]) if single_fbx_bind else rig.mul(
                        column(clusters[0]["link"]), column(clusters[0]["transform"]))
                vertices = [rig.apply(rig.mul(MIRROR, m), v) for v in mesh["vertices"]]
                # La paleta ya convierte los ejes de los props rígidos; no los reflejes dos veces.
                if not clusters and bone:
                    vertices = [rig.apply(MIRROR, v) for v in vertices]
            else:
                frames = data["frames"]
                m = rig.identity()
                name = mesh["frame"]
                while name and not clusters:
                    m = rig.mul(frames[name]["local"], m)
                    name = frames[name]["parent"]
                vertices = [rig.apply(m, v) for v in mesh["vertices"]]
            influences = [[] for _ in vertices]
            for c in clusters:
                index = slot(c["bone"], not single_fbx_bind)
                for i, w in zip(c["indexes"], c["weights"]):
                    influences[i].append((w, index))
            if local is not None:
                vertices = [rig.apply(local, v) for v in vertices]
            fallback = slot(bone, False) if bone else slot("", False)
            bones = []
            for found in influences:
                best = sorted(found, reverse=True)[:4]
                total = sum(w for w, _ in best)
                if total <= 1e-6:
                    best, total = [(1.0, fallback)], 1.0
                best += [(0.0, 0)] * (4 - len(best))
                bones.append(([i for _, i in best], [round(w / total, 3) for w, _ in best]))
            yield vertices, mesh["corners"], bones

    @staticmethod
    def _part(vertices, corners, bones, layers, erase=(), tag="") -> dict:
        normals = [[0.0, 0.0, 0.0] for _ in vertices]
        for i in range(0, len(corners), 3):
            a, b, c = (vertices[corners[i + k][0]] for k in range(3))
            u = [b[k] - a[k] for k in range(3)]
            v = [c[k] - a[k] for k in range(3)]
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            for k in range(3):
                for axis in range(3):
                    normals[corners[i + k][0]][axis] += n[axis]
        out = {"pos": [], "nor": [], "uv": [], "bi": [], "bw": [], "layers": layers, "erase": list(erase)}
        if tag:
            out["tag"] = tag
        for vertex, uv in corners:
            n = normals[vertex]
            length = math.sqrt(sum(x * x for x in n)) or 1.0
            out["pos"] += [round(x, 4) for x in vertices[vertex]]
            out["nor"] += [round(x / length, 3) for x in n]
            out["uv"] += [round(uv[0], 4), round(uv[1], 4)]
            out["bi"] += bones[vertex][0]
            out["bw"] += bones[vertex][1]
        return out

    def _animation(self, name: str, palette: list, offsets: dict, speed: float, loop: bool) -> dict | None:
        path = self._file(f"anims_x/bob/{name.lower()}.x")
        if not path:
            return None
        anim = self._load(path)
        end = rig.duration(anim)
        seconds = end / anim["rate"] / speed
        count = max(1, min(90, int(seconds * 15) + 1))
        frames = []
        for k in range(count):
            world = rig.pose(anim, end * k / max(1, count - 1))
            values = []
            for bone, skinned in palette:
                m = world.get(bone, rig.identity())
                if skinned:
                    m = rig.mul(m, offsets[bone])
                m = rig.mul(MIRROR, m)
                values += [round(m[r][c], 4) for r in range(3) for c in range(4)]
            frames.append(values)
        return {"seconds": round(seconds, 3), "loop": loop, "frames": frames}

    @staticmethod
    def _png(path: str) -> str:
        with open(path, "rb") as f:
            return "data:image/png;base64," + base64.b64encode(f.read()).decode("ascii")

    @staticmethod
    def _chosen(item: dict, entry: dict) -> str | None:
        for key, index in (("choices", entry.get("tc", -1)), ("bases", entry.get("bt", -1))):
            if 0 <= index < len(item[key]) and item[key][index]:
                return item[key][index]
        return item["textures"][0] if item["textures"] else None

    def _layer(self, path: str, tint=None, tintable: bool = False):
        src = self._png(path)
        return {"src": src, "tint": tint} if tint and min(tint) < 0.98 else src

    def _hair(self, kind: str, style: str, sex: str) -> tuple[str, str] | None:
        """(modelo, textura) de un peinado o barba por su nombre."""
        for node in reversed(self.index.hair_styles[kind]):
            if node["name"] != style or node["sex"] not in (sex, "style"):
                continue
            model = self.index.asset("models_x", node["model"], (".fbx", ".x"))
            texture = self.index.asset("textures", node["texture"], (".png",))
            return (model, texture) if model and texture else None
        return None

    def _model(self, item_type: str, props: dict) -> dict | None:
        ref = props.get("StaticModel") or props.get("WeaponSprite") or props.get("WorldStaticModel")
        if not ref and props.get("WeaponSpritesByIndex"):
            ref = props["WeaponSpritesByIndex"].split(";")[0]
        ref = ref or item_type.rsplit(".", 1)[-1]
        module = item_type.split(".", 1)[0]
        candidates = [ref, f"{module}.{ref}", f"Base.{ref}"] if "." in ref else [f"{module}.{ref}", f"Base.{ref}"]
        return next((self.index.models[full] for full in candidates if full in self.index.models), None)

    @staticmethod
    def _transform(attachment: dict, inverse=False):
        matrix = rig.identity()
        for part in (rig.translation(attachment.get("offset", [0, 0, 0])),
                     rig.euler_xyz(attachment.get("rotate", [0, 0, 0])),
                     rig.scaling([attachment.get("scale", 1)] * 3)):
            matrix = rig.mul(matrix, part)
        return rig.inverse(matrix) if inverse else matrix

    @classmethod
    def _attachment_pair(cls, parent: dict, own: dict | None = None):
        matrix = cls._transform(parent)
        return rig.mul(matrix, cls._transform(own)) if own else matrix

    def _equipment(self, entries: list, sex: str, offsets: dict, palette: dict):
        parts, missing = [], []
        body_attachments = self.index.models.get(f"Base.{sex.title()}Body", {}).get("attachments", {})

        def append_model(model, target, tag, direct=False):
            mesh = self.index.asset("models_x", model.get("mesh", ""), (".fbx", ".x", ".glb"))
            texture = self.index.asset("textures", model.get("texture") or model.get("mesh", ""), (".png",))
            if not (mesh and texture):
                return False
            # Algunos modelos vanilla afinan cada ranura con un attachment homónimo.
            # ``world`` es la pose de inventario y ``Prop2`` la pose en mano; no pertenecen al hotbar.
            source = model.get("attachments", {}).get(attachment_name or "")
            local = None if direct else self._attachment_pair(target, source)
            try:
                scale = float(model.get("scale", 1) or 1)
            except ValueError:
                scale = 1.0
            if scale != 1:
                local = rig.scaling([scale] * 3) if local is None else rig.mul(local, rig.scaling([scale] * 3))
            for vertices, corners, bones in self._meshes(mesh, offsets, target.get("bone", ""), palette, local):
                parts.append(self._part(vertices, corners, bones, [self._layer(texture)], tag=tag))
            return True

        for entry in entries:
            item_type = self.index.full_type(entry.get("id", ""))
            props = self.index.items.get(item_type or "")
            attachment_name = self.index.attached_locations.get(entry.get("donde", ""))
            target = body_attachments.get(attachment_name or "")
            model = self._model(item_type or "", props or {}) if props else None
            if not (item_type and target and model):
                missing.append(entry.get("id", ""))
                continue
            if not append_model(model, target, item_type):
                missing.append(entry.get("id", ""))
                continue
            # Nihonto separa hoja y saya: la ranura Scabbard implica que ambas siguen el mismo attachment.
            leaf = item_type.rsplit(".", 1)[-1]
            saya = None
            if "Wakizashi" in leaf:
                saya = ("objects/WakizashiSayaHip", "Saya" + leaf.removeprefix("NihontoWakizashi"))
            if saya and "Scabbard" in entry.get("donde", ""):
                # Nihonto viste vainas estáticas ya colocadas en el hueso; no son el
                # modelo genérico de inventario transformado por el attachment.
                append_model({"mesh": saya[0], "texture": saya[1]}, target,
                             f"{item_type}:scabbard", direct=True)
        return parts, missing

    def scene(self, worn: list, look: dict | None = None, equipment: list | None = None) -> dict:
        """worn: nombres o {id, tc, bt, tinte}. look: {f, piel, pelo, barba, tinte}."""
        look = look or {}
        female = bool(look.get("f"))
        sex = "female" if female else "male"
        palette: dict = {}
        hidden: set[str] = set()
        offsets = self._offsets(sex)
        parts, missing, painted, seen = [], [], [], set()
        hat_category = "default"
        for entry in worn:
            entry = entry if isinstance(entry, dict) else {"id": entry}
            label = entry.get("id") or entry.get("n") or ""
            if label in seen:
                continue
            seen.add(label)
            item = self.index.resolve(label, female)
            if item.get("error"):
                missing.append(entry.get("n") or label)
                continue
            texture = self._chosen(item, entry)
            if item.get("hat"):
                hat_category = item["hat"]
            if item["model"]:
                layers = [self._layer(texture, entry.get("tinte"), item["tint"])] if texture else []
                hidden.update(name for index in item["masks"] for name in MASKS.get(index, ()))
                for vertices, corners, bones in self._meshes(item["model"], offsets, item["bone"], palette):
                    parts.append(self._part(vertices, corners, bones, layers))
            elif texture:
                name = item["type"].lower()
                rank = next((i for i, key in enumerate(SKIN_ORDER) if key in name), len(SKIN_ORDER))
                painted.append((rank, self._layer(texture, entry.get("tinte"), item["tint"])))
        for kind, key in (("hair", "pelo"), ("beard", "barba")):
            style = look.get(key, "")
            if kind == "hair" and hat_category != "default":
                original = next((node for node in reversed(self.index.hair_styles[kind])
                                 if node["name"] == style and node["sex"] in (sex, "style")), None)
                if original:
                    style = original.get("alternates", {}).get(hat_category, style)
            found = self._hair(kind, style, sex)
            if found:
                for vertices, corners, bones in self._meshes(found[0], offsets, "Bip01_Head", palette):
                    parts.append(self._part(vertices, corners, bones, [self._layer(found[1], look.get("tinte"), True)], tag=kind))
        skin = int(look.get("piel", 0)) + 1
        base = self._file(f"textures/body/{sex}body{skin:02d}.png") or self._file(f"textures/body/{sex}body01.png")
        layers = ([self._png(base)] if base else []) + [layer for _, layer in sorted(painted, key=lambda x: x[0])]
        body = self._file(f"models_x/skinned/{sex}body.fbx") or self._file(f"models_x/skinned/{sex}body.x")
        if not body:
            raise FileNotFoundError("No encuentro el modelo del cuerpo")
        erase = [self._png(p) for p in (self._file(f"textures/body/masks/{name}.png") for name in sorted(hidden)) if p]
        for vertices, corners, bones in self._meshes(body, offsets, "", palette):
            parts.insert(0, self._part(vertices, corners, bones, layers, erase))
        equipment_parts, equipment_missing = self._equipment(equipment or [], sex, offsets, palette)
        parts.extend(equipment_parts)
        missing.extend(equipment_missing)
        keys = list(palette)
        anims = {label: self._animation(name, keys, offsets, speed, loop) for label, (name, speed, loop) in ANIMS.items()}
        return {"parts": parts, "missing": missing, "anims": {k: v for k, v in anims.items() if v}}
