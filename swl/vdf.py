"""Lector minimo del formato KeyValues (VDF) de Valve, en texto."""

from __future__ import annotations

from typing import Union

VdfValue = Union[str, "VdfDict"]
VdfDict = dict[str, VdfValue]


def _tokens(text: str) -> list[str]:
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in " \t\r\n":
            i += 1
        elif c == "/" and text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j + 1
        elif c in "{}":
            out.append(c)
            i += 1
        elif c == '"':
            j = i + 1
            buf: list[str] = []
            while j < n and text[j] != '"':
                if text[j] == "\\" and j + 1 < n:
                    nxt = text[j + 1]
                    buf.append({"n": "\n", "t": "\t", "\\": "\\", '"': '"'}.get(nxt, "\\" + nxt))
                    j += 2
                    continue
                buf.append(text[j])
                j += 1
            out.append('"' + "".join(buf))
            i = j + 1
        else:
            j = i
            while j < n and text[j] not in ' \t\r\n{}"':
                j += 1
            out.append('"' + text[i:j])
            i = j
    return out


def loads(text: str) -> VdfDict:
    toks = _tokens(text)
    pos = 0

    def parse_map() -> VdfDict:
        nonlocal pos
        result: VdfDict = {}
        while pos < len(toks):
            tok = toks[pos]
            if tok == "}":
                pos += 1
                return result
            key = tok[1:]
            pos += 1
            if pos >= len(toks):
                break
            if toks[pos] == "{":
                pos += 1
                result[key] = parse_map()
            else:
                result[key] = toks[pos][1:]
                pos += 1
        return result

    return parse_map()


def load(path: str) -> VdfDict:
    with open(path, encoding="utf-8", errors="replace") as f:
        return loads(f.read())


def get_ci(d: VdfDict, key: str) -> VdfValue | None:
    """Busca una clave sin distinguir mayusculas (Steam no es consistente)."""
    if key in d:
        return d[key]
    low = key.lower()
    for k, v in d.items():
        if k.lower() == low:
            return v
    return None
