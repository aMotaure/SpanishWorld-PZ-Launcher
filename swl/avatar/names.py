"""Nombres en español de la ropa y los rasgos de una ficha, sacados del juego y los mods instalados."""

from __future__ import annotations

import os
import re

# Piezas del cuerpo, maquillaje, heridas y vainas: no son ropa que merezca listarse.
NOT_CLOTHES = re.compile(r"spncharcustom|_blank|muscle|slopface|hair|beard|stubble|detail_|tattoo|tatuaje|deadink|bodygrime|"
                         r"makeup|bandage|saya|scabbard|zeddmg|wound|scar|athleticcup", re.IGNORECASE)
_TRAIT = re.compile(r'"?(UI_[Tt]rait_[A-Za-z0-9_-]+)"?\s*[=:]\s*"([^"]*)"')


# Lo que es el propio cuerpo y se sigue viendo al ocultar la ropa.
BODY = re.compile(r"spncharcustom|muscle|slopface|hair|beard|stubble|detail_|tattoo|tatuaje|deadink|bodygrime|makeup|bandage|zeddmg|wound|scar(?!f)|^toc\.", re.I)


def hide_clothes(ficha: dict) -> None:
    for key in ("ropa", "prendas"):
        if ficha.get(key):
            ficha[key] = [x for x in ficha[key] if BODY.search(str(x.get("id", "") if isinstance(x, dict) else x))]
    ficha.pop("equipo", None)


# Mods que no traen traducción al español.
MISSING_ES = {"Burglar": "Ladrón", "Artistic Eye": "Ojo artístico", "Grave-Hardened": "Curtido entre tumbas",
              "Gravedigger": "Sepulturero", "Short Leather Trench Coat": "Gabardina corta de cuero"}


def _read(path: str) -> str:
    with open(path, "rb") as fh:
        raw = fh.read()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def trait_tables(roots: list[str]) -> tuple[dict[str, str], dict[str, str]]:
    """({clave en minúsculas: nombre ES}, {nombre EN en minúsculas: clave})."""
    es: dict[str, str] = {}
    en: dict[str, str] = {}
    for media in roots:
        for lang in ("EN", "ES"):
            top = os.path.join(media, "lua", "shared", "Translate", lang)
            for name in ("UI.json", f"UI_{lang}.txt"):
                path = os.path.join(top, name)
                if not os.path.isfile(path):
                    continue
                for key, value in _TRAIT.findall(_read(path)):
                    if key.lower().endswith("desc") or not value:
                        continue
                    if lang == "ES":
                        es[key.lower()] = value
                    else:
                        en[value.lower()] = key.lower()
                        es.setdefault(key.lower(), value)
    return es, en


def traits(values: list[str], tables: tuple[dict[str, str], dict[str, str]]) -> list[str]:
    es, en = tables
    out: list[str] = []
    for value in values:
        key = value.lower() if value.lower().startswith("ui_trait_") else en.get(value.lower(), "")
        name = es.get(key) or ("" if value.lower().startswith("ui_") else value)
        name = MISSING_ES.get(name, name)
        if name and name not in out:
            out.append(name)
    return out


def clothes(worn: list, index) -> list[str]:
    """worn: nombres o {id, n}. Devuelve solo prendas, con su nombre en español y sin repetir."""
    out: list[str] = []
    for entry in worn:
        item = entry if isinstance(entry, dict) else {"id": str(entry), "n": str(entry)}
        label = str(item.get("id") or item.get("n") or "")
        if NOT_CLOTHES.search(label) or NOT_CLOTHES.search(str(item.get("n", ""))):
            continue
        full = index.full_type(label) or label
        name = index.names_es.get(full) or index.names.get(full) or index.items.get(full, {}).get("DisplayName")
        if not name:
            shown = str(item.get("n") or "")
            name = shown if shown and "." not in shown else ""
        name = MISSING_ES.get(name or "", name or "")
        if name and not NOT_CLOTHES.search(name) and name not in out:
            out.append(name)
    return out
