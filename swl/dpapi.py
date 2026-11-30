"""Cifrado ligado a la cuenta de Windows del usuario (DPAPI, CryptProtectData).

Lo que se cifra aqui solo lo puede descifrar el mismo usuario de Windows en el mismo
equipo: copiar settings.json a otro PC o a un paquete de soporte no filtra nada.
"""

from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes

_ENTROPY = b"SpanishWorldLauncher/v1"
CRYPTPROTECT_UI_FORBIDDEN = 0x1


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _blob(data: bytes) -> _Blob:
    buf = ctypes.create_string_buffer(data, len(data))
    return _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))


def _take(blob: _Blob) -> bytes:
    try:
        return ctypes.string_at(blob.pbData, blob.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob.pbData)


def protect(data: bytes) -> str:
    out = _Blob()
    ok = ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(_blob(data)), "SpanishWorldLauncher", ctypes.byref(_blob(_ENTROPY)),
        None, None, CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(out))
    if not ok:
        raise OSError("CryptProtectData fallo")
    return base64.b64encode(_take(out)).decode("ascii")


def unprotect(token: str) -> bytes:
    out = _Blob()
    raw = base64.b64decode(token.encode("ascii"))
    ok = ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(_blob(raw)), None, ctypes.byref(_blob(_ENTROPY)),
        None, None, CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(out))
    if not ok:
        raise OSError("CryptUnprotectData fallo (otro usuario u otro equipo)")
    return _take(out)
