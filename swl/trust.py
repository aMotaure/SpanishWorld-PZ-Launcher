"""Firma de la configuracion (Ed25519).

La configuracion remota decide que coleccion se instala, a que servidor se conecta el
jugador y que jar de ZombieBuddy se aprueban: quien la controle puede ejecutar codigo
en el PC de todos los jugadores. Por eso solo se acepta firmada con la clave privada
del mantenedor (que nunca esta en el repositorio ni en GitHub). La clave publica va
dentro del .exe.

La firma cubre los bytes exactos de launcher_config.json, precedidos de un dominio
para que no se pueda reutilizar otra firma de la misma clave para otra cosa.
"""

from __future__ import annotations

import base64

SIGNATURE_DOMAIN = b"SpanishWorldLauncher/config/v1\n"
STATUS_DOMAIN = b"SpanishWorld/status/v1\n"

# Clave publica del mantenedor (Ed25519, 32 bytes en base64). La genera tools/firma.py.
PUBLIC_KEYS: tuple[str, ...] = (
    "6FQtejRsfaPEhigDMh/SeeW/4E38wMlW2SHsIo7WqDo=",
)


EXE_DOMAIN = b"SpanishWorldLauncher/exe/v1\n"


def exe_message(version: str, sha256_hex: str) -> bytes:
    """Lo que se firma de cada .exe publicado: version (anti-downgrade) + hash del fichero."""
    return f"{version}\n{sha256_hex.lower()}\n".encode("ascii")


def verify_exe(version: str, sha256_hex: str, signature_b64: str) -> bool:
    return verify(exe_message(version, sha256_hex), signature_b64, EXE_DOMAIN)


def verify(data: bytes, signature_b64: str, domain: bytes = SIGNATURE_DOMAIN,
           keys: tuple[str, ...] | list[str] | None = None) -> bool:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    try:
        sig = base64.b64decode(signature_b64.strip().encode("ascii"), validate=True)
    except (ValueError, UnicodeEncodeError):
        return False
    if len(sig) != 64:
        return False
    for key in keys if keys is not None else PUBLIC_KEYS:
        try:
            Ed25519PublicKey.from_public_bytes(base64.b64decode(key)).verify(sig, domain + data)
            return True
        except (InvalidSignature, ValueError):
            continue
    return False


def verify_status(payload: bytes, sig_b64: str, keys: list[str]) -> bool:
    return verify(payload, sig_b64, STATUS_DOMAIN, keys)
