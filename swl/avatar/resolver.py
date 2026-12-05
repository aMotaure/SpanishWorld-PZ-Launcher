"""Item puesto -> modelo y texturas, leyendo el juego y los mods instalados (prototipo del personaje 3D)."""

from __future__ import annotations

import os
import re
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from .. import modorder, steam


def media_roots(cfg: dict) -> list[str]:
    """Carpetas media de menor a mayor prioridad: el juego y los mods en el orden de carga del servidor.
    De cada mod, common y encima la carpeta de version que usa el juego."""
    libs = steam.get_libraries(steam.get_steam_path())
    game = next(p for p in (os.path.join(lib, "steamapps", "common", "ProjectZomboid") for lib in libs)
                if os.path.isdir(os.path.join(p, "media", "scripts")))
    order, _cycle, infos = modorder.ordered(cfg.get("server_mods") or [], cfg, libs)
    roots = [os.path.join(game, "media")]
    for mod_id in order:
        info = infos.get(mod_id)
        for folder in reversed(info.content_dirs if info else []):
            media = os.path.join(folder, "media")
            if os.path.isdir(media):
                roots.append(media)
    return roots


class Index:
    def __init__(self, roots: list[str]):
        self.files: dict[str, str] = {}
        self.items: dict[str, dict[str, str]] = {}
        self.models: dict[str, dict] = {}
        self.hair_styles: dict[str, list[dict[str, str]]] = {"hair": [], "beard": []}
        self.attached_locations: dict[str, str] = {}
        self.names: dict[str, str] = {}
        self.names_es: dict[str, str] = {}
        self._build(roots)

    def _build(self, roots: list[str]) -> None:
        for media in roots:
            for sub in ("models_x", "textures", "clothing", "anims_x", "hairstyles"):
                top = os.path.join(media, sub)
                for folder, _, files in os.walk(top):
                    for f in files:
                        full = os.path.join(folder, f)
                        self.files[os.path.relpath(full, media).replace("\\", "/").lower()] = full
            self._scripts(os.path.join(media, "scripts"))
            self._hair_styles(os.path.join(media, "hairStyles"))
            self._attached_locations(os.path.join(media, "lua"))
            self._names(os.path.join(media, "lua", "shared", "Translate", "EN"))
            self._names(os.path.join(media, "lua", "shared", "Translate", "ES"), "ES", self.names_es)

    @staticmethod
    def _signature(roots: list[str]) -> list[list[object]]:
        signature = []
        for root in roots:
            path = os.path.normcase(os.path.abspath(root))
            try:
                stamp = os.stat(path).st_mtime_ns
            except OSError:
                stamp = 0
            signature.append([path, stamp])
        return signature

    @classmethod
    def cached(cls, roots: list[str], cache_path: str | Path) -> "Index":
        cache = Path(cache_path)
        signature = cls._signature(roots)
        try:
            saved = json.loads(cache.read_text(encoding="utf-8"))
            if saved.get("version") == 3 and saved.get("signature") == signature:
                result = cls.__new__(cls)
                result.files = saved["files"]
                result.items = saved["items"]
                result.models = saved["models"]
                result.hair_styles = saved["hair_styles"]
                result.attached_locations = saved["attached_locations"]
                result.names = saved["names"]
                result.names_es = saved["names_es"]
                return result
        except (OSError, ValueError, KeyError, TypeError):
            pass
        result = cls(roots)
        payload = {"version": 3, "signature": signature, "files": result.files,
                   "items": result.items, "models": result.models, "hair_styles": result.hair_styles,
                   "attached_locations": result.attached_locations, "names": result.names,
                   "names_es": result.names_es}
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            temporary = cache.with_suffix(cache.suffix + ".tmp")
            temporary.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            os.replace(temporary, cache)
        except OSError:
            pass
        return result

    def _scripts(self, top: str) -> None:
        for folder, _, files in os.walk(top):
            for f in files:
                if not f.endswith(".txt"):
                    continue
                with open(os.path.join(folder, f), encoding="utf-8", errors="replace") as fh:
                    text = re.sub(r"/\*.*?\*/", "", fh.read(), flags=re.S)
                found_module = re.search(r"\bmodule\s+([\w.]+)", text)
                module = found_module[1] if found_module else "Base"
                for kind, name, body in self._blocks(text, ("item", "model")):
                    props = dict((a.strip(), b.strip()) for a, b in re.findall(
                        r"(?m)^[ \t]*(\w+)[ \t]*=[ \t]*([^,\r\n]+)", body))
                    full = name if "." in name else f"{module}.{name}"
                    if kind == "item":
                        self.items[full] = props
                        continue
                    attachments = {}
                    for _, attach_name, attach_body in self._blocks(body, ("attachment",)):
                        values = dict((a, b.strip()) for a, b in re.findall(
                            r"(?m)^[ \t]*(\w+)[ \t]*=[ \t]*([^,\r\n]+)", attach_body))
                        def vector(key, default):
                            try:
                                return [float(v) for v in values.get(key, "").split()]
                            except ValueError:
                                return default
                        try:
                            scale = float(values.get("scale", 1) or 1)
                        except ValueError:
                            scale = 1.0
                        attachments[attach_name] = {"offset": vector("offset", [0.0, 0.0, 0.0]),
                                                    "rotate": vector("rotate", [0.0, 0.0, 0.0]),
                                                    "scale": scale, "bone": values.get("bone", "")}
                    previous = self.models.get(full, {})
                    previous.update(props)
                    previous.setdefault("attachments", {}).update(attachments)
                    self.models[full] = previous

    @staticmethod
    def _blocks(text: str, kinds: tuple[str, ...]):
        pattern = r"(?m)^[ \t]*(" + "|".join(map(re.escape, kinds)) + r")[ \t]+([^\s{]+)\s*\{"
        for match in re.finditer(pattern, text):
            depth, end = 1, match.end()
            while end < len(text) and depth:
                depth += {"{": 1, "}": -1}.get(text[end], 0)
                end += 1
            yield match[1], match[2], text[match.end():end - 1]

    def _hair_styles(self, top: str) -> None:
        for kind in ("hair", "beard"):
            path = os.path.join(top, f"{kind}Styles.xml")
            if not os.path.isfile(path):
                continue
            try:
                root = ET.parse(path).getroot()
            except ET.ParseError:
                continue
            for node in root.iter():
                name = (node.findtext("name") or "").strip()
                if name:
                    self.hair_styles[kind].append({"name": name, "sex": node.tag.lower(),
                                                   "model": (node.findtext("model") or "").strip(),
                                                   "texture": (node.findtext("texture") or "").strip(),
                                                   "alternates": {e.get("category", "default"): e.get("style", "")
                                                                  for e in node.findall("alternate")}})

    def _attached_locations(self, top: str) -> None:
        pattern = re.compile(r'''getOrCreateLocation\s*\(\s*["']([^"']+)["']\s*\)\s*:\s*setAttachmentName\s*\(\s*["']([^"']+)''')
        for folder, _, files in os.walk(top):
            for filename in files:
                if not filename.lower().endswith(".lua"):
                    continue
                try:
                    text = Path(folder, filename).read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                for label, attachment in pattern.findall(text):
                    self.attached_locations[label] = attachment

    def _names(self, top: str, lang: str = "EN", into: dict[str, str] | None = None) -> None:
        into = self.names if into is None else into
        for f in ("ItemName.json", f"ItemName_{lang}.txt"):
            path = os.path.join(top, f)
            if not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            for full, name in re.findall(r'"?(?:ItemName_)?([\w]+\.[\w\-]+)"?\s*[=:]\s*"([^"]*)"', text):
                into[full] = name

    def display_name(self, full: str) -> str:
        name = self.names_es.get(full) or self.names.get(full) or self.items.get(full, {}).get("DisplayName")
        return name or full.split(".", 1)[-1].replace("_", " ")

    def full_type(self, label: str) -> str | None:
        if label in self.items:
            return label
        for full, name in self.names.items():
            if name == label and full in self.items:
                return full
        return None

    def asset(self, kind: str, ref: str, exts: tuple[str, ...]) -> str | None:
        ref = ref.replace("\\", "/").strip().lower()
        ref = re.sub(r"^media/", "", ref)
        bases = [ref] if ref.startswith(kind + "/") else [f"{kind}/{ref}"]
        for base in bases:
            stem = os.path.splitext(base)[0] if os.path.splitext(base)[1] in exts else base
            for ext in exts:
                if stem + ext in self.files:
                    return self.files[stem + ext]
        leaf = os.path.basename(os.path.splitext(ref)[0])
        for key, path in reversed(self.files.items()):
            if key.startswith(kind + "/") and any(key.endswith("/" + leaf + ext) for ext in exts):
                return path
        return None

    def clothing(self, name: str) -> dict | None:
        path = self.files.get(f"clothing/clothingitems/{name.lower()}.xml")
        if not path:
            return None
        root = ET.parse(path).getroot()
        one = lambda tag: (root.findtext(tag) or "").strip()
        many = lambda tag: [e.text.strip() for e in root.findall(tag) if e.text]
        return {"xml": path, "male": one("m_MaleModel"), "female": one("m_FemaleModel"), "textures": many("textureChoices"),
                "base": many("m_BaseTextures"), "masks": [int(x) for x in many("m_Masks")], "bone": one("m_AttachBone"),
                "static": one("m_Static") == "true", "tint": one("m_AllowRandomTint") == "true",
                "hat": one("m_HatCategory")}

    def resolve(self, label: str, female: bool = False) -> dict:
        full = self.full_type(label)
        if not full:
            return {"label": label, "error": "sin script"}
        data = self.clothing(self.items[full]["ClothingItem"])
        if not data:
            return {"label": label, "type": full, "error": "sin xml"}
        ref = data["female" if female else "male"]
        model = self.asset("models_x", ref, (".fbx", ".x", ".glb")) if ref else None
        choices, bases = ([self.asset("textures", r, (".png",)) for r in data[key]] for key in ("textures", "base"))
        textures = [t for t in choices + bases if t]
        return {"label": label, "type": full, "model": model, "textures": textures, "choices": choices, "bases": bases, "masks": data["masks"],
                "bone": data["bone"], "static": data["static"], "tint": data["tint"], "hat": data["hat"]}
